import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from simulator import replay, spec
from simulator.replay import KeycloakLockModel

CHROME = spec.USER_AGENTS[("Chrome", "Windows")]
FIREFOX = spec.USER_AGENTS[("Firefox", "Linux")]
DAY = datetime(2026, 4, 1, 14, 0, tzinfo=timezone.utc)
PARIS, US, LISTED = "10.10.5.5", "10.20.7.7", "10.30.200.5"


class Script:
    """Construit une suite d'événements dans l'ordre du temps."""

    def __init__(self):
        self.events = []

    def add(self, when, user="alice", actor="owner", ip=PARIS, agent=CHROME, device="dev-alice-0",
            steal=None, lost=False, ok=True, scenario=None, campaign=None):
        self.events.append({
            "id": len(self.events), "t": when.isoformat(timespec="milliseconds"), "phase": "test", "username": user,
            "actor": actor, "label": "legit" if actor == "owner" else "attack",
            "scenario": scenario or ("A1" if actor == "owner" else "C3"), "campaign": campaign, "ip": ip,
            "user_agent": agent, "device_id": device if actor == "owner" else None, "steal_device_of": steal,
            "cookie_lost": lost, "password_ok": ok,
        })
        return self

    def run(self, config, **options):
        return replay.replay(self.events, config, **options)


def habitual(days=4):
    """Quatre jours de connexions habituelles : l'historique et l'appareil se mettent en place."""
    script = Script()
    for day in range(days):
        script.add(DAY + timedelta(days=day))
    return script


class Baselines(unittest.TestCase):
    def test_c0_lets_in_anyone_with_the_password(self):
        script = Script().add(DAY).add(DAY, actor="attacker", ip=US).add(DAY, actor="attacker", ok=False)
        self.assertEqual([o["success"] for o in script.run("C0")], [True, True, False])
        self.assertFalse(any(o["challenged"] or o["blocked"] for o in script.run("C0")))

    def test_c2_asks_every_credentialed_login_and_stops_attackers_without_a_second_factor(self):
        script = Script().add(DAY).add(DAY, actor="attacker").add(DAY, ok=False)
        owner, attacker, typo = script.run("C2")
        self.assertEqual((owner["challenged"], owner["success"]), (True, True))
        self.assertEqual((attacker["challenged"], attacker["success"]), (True, False))
        self.assertEqual((typo["challenged"], typo["success"], typo["reason"]), (False, False, "password_wrong"))


class BruteForceModel(unittest.TestCase):
    def failures(self, count, spacing=5.0, user="alice"):
        script = Script()
        for n in range(count):
            script.add(DAY + timedelta(seconds=n * spacing), user=user, actor="attacker", ok=False)
        return script

    def test_ten_failures_lock_the_account_even_for_the_right_password(self):
        script = self.failures(10)
        script.add(DAY + timedelta(seconds=60), actor="attacker")
        self.assertTrue(script.run("C1")[-1]["blocked"])
        self.assertEqual(script.run("C1")[-1]["reason"], "locked")

    def test_the_owner_is_collateral_damage_during_the_lock(self):
        script = self.failures(10)
        script.add(DAY + timedelta(seconds=70), actor="owner")
        last = script.run("C1")[-1]
        self.assertTrue(last["blocked"])
        self.assertFalse(last["success"])

    def test_nine_failures_do_not_lock(self):
        script = self.failures(9)
        script.add(DAY + timedelta(seconds=60))
        self.assertTrue(script.run("C1")[-1]["success"])

    def test_the_lock_expires_after_the_wait(self):
        script = self.failures(10)  # dernier échec à +45 s ; attente de 60 s
        script.add(DAY + timedelta(seconds=45 + 59))
        script.add(DAY + timedelta(seconds=45 + 61))
        results = script.run("C1")
        self.assertTrue(results[-2]["blocked"])
        self.assertTrue(results[-1]["success"])

    def test_two_fast_failures_lock_for_a_minute(self):
        script = Script().add(DAY, ok=False).add(DAY + timedelta(milliseconds=500), ok=False)
        script.add(DAY + timedelta(seconds=30)).add(DAY + timedelta(seconds=62))
        results = script.run("C1")
        self.assertTrue(results[2]["blocked"])
        self.assertTrue(results[3]["success"])

    def test_two_slow_failures_do_not_lock(self):
        script = Script().add(DAY, ok=False).add(DAY + timedelta(seconds=2), ok=False).add(DAY + timedelta(seconds=3))
        self.assertTrue(script.run("C1")[-1]["success"])

    def test_a_success_clears_the_counter(self):
        script = self.failures(9)
        script.add(DAY + timedelta(seconds=50))  # réussite : le compteur repart de zéro
        script.add(DAY + timedelta(seconds=100), actor="attacker", ok=False)
        script.add(DAY + timedelta(seconds=110), actor="attacker", ok=False)
        script.add(DAY + timedelta(seconds=120))
        results = script.run("C1")
        self.assertTrue(results[9]["success"])
        self.assertTrue(results[-1]["success"], "onze échecs en tout, mais seulement deux depuis la dernière réussite")

    def test_failures_older_than_twelve_hours_are_forgotten(self):
        script = self.failures(9)
        script.add(DAY + timedelta(hours=13), ok=False)
        script.add(DAY + timedelta(hours=13, seconds=30))
        self.assertTrue(script.run("C1")[-1]["success"])

    def test_the_wait_grows_with_the_failures(self):
        model = KeycloakLockModel()
        for n in range(30):
            model.failure("alice", DAY + timedelta(seconds=n * 5))
        self.assertTrue(model.locked("alice", DAY + timedelta(seconds=145 + 100)))
        self.assertFalse(model.locked("alice", DAY + timedelta(seconds=145 + 181)))

    def test_the_wait_is_capped(self):
        model = KeycloakLockModel()
        for n in range(500):
            model.failure("alice", DAY + timedelta(seconds=n * 5))
        last = DAY + timedelta(seconds=499 * 5)
        self.assertFalse(model.locked("alice", last + timedelta(seconds=KeycloakLockModel.MAX_WAIT + 1)))

    def test_unknown_accounts_never_lock(self):
        script = Script()
        for n in range(30):
            script.add(DAY + timedelta(seconds=n * 5), user="ghost-00-001", actor="attacker", ok=False)
        script.add(DAY + timedelta(seconds=200), user="ghost-00-001", actor="attacker")
        self.assertTrue(script.run("C1")[-1]["success"])

    def test_accounts_lock_independently(self):
        script = self.failures(10, user="alice")
        script.add(DAY + timedelta(seconds=50), user="bob", device="dev-bob-0")
        self.assertTrue(script.run("C1")[-1]["success"])


class AdaptiveFlow(unittest.TestCase):
    def last(self, script, config="C3", **options):
        return script.run(config, **options)[-1]

    def test_a_new_account_is_asked_for_a_second_factor_then_becomes_habitual(self):
        results = habitual(5).run("C3")
        self.assertEqual([o["challenged"] for o in results], [True, True, True, False, False])
        self.assertTrue(all(o["success"] for o in results))
        self.assertEqual(results[3]["level"], "low")

    def test_the_device_is_remembered_after_a_moderate_login(self):
        results = habitual(5).run("C3")
        self.assertNotIn("S1", results[3]["fired"])

    def test_a_lost_cookie_makes_the_device_unknown_again(self):
        script = habitual(5).add(DAY + timedelta(days=5), lost=True).add(DAY + timedelta(days=6))
        results = script.run("C3")
        self.assertIn("S1", results[5]["fired"])
        self.assertTrue(results[5]["challenged"])
        self.assertFalse(results[6]["challenged"], "le cookie réémis doit être reconnu ensuite")

    def test_a_stolen_password_in_a_new_context_meets_the_second_factor(self):
        script = habitual(5).add(DAY + timedelta(days=4, hours=2), actor="attacker", ip=US, agent=FIREFOX)
        attack = self.last(script)
        self.assertEqual(attack["level"], "high")
        self.assertTrue(attack["challenged"])
        self.assertFalse(attack["success"])
        self.assertEqual(attack["reason"], "mfa_failed")

    def test_the_failed_attacker_does_not_enter_the_history(self):
        script = habitual(5).add(DAY + timedelta(days=4, hours=2), actor="attacker", ip=US, agent=FIREFOX)
        script.add(DAY + timedelta(days=5))
        self.assertNotIn("S2", self.last(script)["fired"])
        self.assertEqual(self.last(script)["level"], "low")

    def test_a_stolen_device_cookie_on_the_same_address_evades_detection(self):
        """Limite assumée : un attaquant qui imite tout le contexte est invisible pour ce score."""
        script = habitual(5).add(DAY + timedelta(days=5), actor="attacker", steal="dev-alice-0")
        attack = self.last(script)
        self.assertEqual(attack["level"], "low")
        self.assertTrue(attack["success"])

    def test_a_stolen_cookie_that_was_cleared_is_useless(self):
        script = habitual(5).add(DAY + timedelta(days=5), lost=True, ok=False)
        self.assertEqual(len(script.run("C3")), 6)  # le champ lost d'un échec s'applique avant la tentative
        script.add(DAY + timedelta(days=5, minutes=1), actor="attacker", steal="dev-alice-0")
        self.assertIn("S1", self.last(script)["fired"])

    def test_a_high_risk_login_does_not_remember_a_new_device(self):
        script = habitual(5)
        script.add(DAY + timedelta(days=4, hours=1), ip=US, agent=FIREFOX, device="dev-alice-1")
        high = script.run("C3")[-1]
        self.assertEqual((high["level"], high["challenged"], high["success"]), ("high", True, True))
        script.add(DAY + timedelta(days=5), agent=FIREFOX, device="dev-alice-1")
        second = script.run("C3")[-1]
        self.assertEqual(second["level"], "moderate")
        self.assertIn("S1", second["fired"])
        script.add(DAY + timedelta(days=6), agent=FIREFOX, device="dev-alice-1")
        self.assertEqual(script.run("C3")[-1]["level"], "low")

    def test_credential_stuffing_from_a_listed_address_is_blocked(self):
        script = habitual(5)
        for n in range(5):
            script.add(DAY + timedelta(days=5, seconds=n), user=f"victim{n}", actor="attacker", ip=LISTED, ok=False)
        script.add(DAY + timedelta(days=5, seconds=10), actor="attacker", ip=LISTED)
        attack = self.last(script)
        self.assertEqual(attack["level"], "critical")
        self.assertTrue(attack["blocked"])
        self.assertFalse(attack["success"])
        self.assertTrue({"S7", "S8"} <= set(attack["fired"]))

    def test_a_blocked_owner_is_a_false_positive_and_does_not_enter_the_history(self):
        script = habitual(5)
        for n in range(5):
            script.add(DAY + timedelta(days=5, seconds=n), user=f"victim{n}", actor="attacker", ip=LISTED, ok=False)
        script.add(DAY + timedelta(days=5, seconds=10), ip=LISTED, agent=FIREFOX)
        owner = self.last(script)
        self.assertTrue(owner["blocked"])
        self.assertFalse(owner["success"])

    def test_typos_are_counted_but_do_not_challenge_a_known_context(self):
        script = habitual(5)
        script.add(DAY + timedelta(days=5), ok=False).add(DAY + timedelta(days=5, seconds=10), ok=False)
        script.add(DAY + timedelta(days=5, seconds=20))
        result = self.last(script)
        self.assertIn("S6", result["fired"])
        self.assertEqual(result["score"], 10)
        self.assertFalse(result["challenged"])

    def test_password_failures_are_never_evaluated(self):
        result = habitual(5).add(DAY + timedelta(days=5), ok=False).run("C3")[-1]
        self.assertFalse(result["evaluated"])
        self.assertEqual(result["reason"], "password_wrong")

    def test_the_policy_is_a_parameter(self):
        script = Script().add(DAY)
        default = script.run("C3")[0]
        with tempfile.TemporaryDirectory() as folder:
            policy = json.loads(replay.DEFAULT_POLICY.read_text(encoding="utf-8"))
            policy["parameters"]["cold_start_successes"] = 0
            policy["weights"]["S1"] = 0
            path = Path(folder) / "policy.json"
            path.write_text(json.dumps(policy), encoding="utf-8")
            changed = script.run("C3", policy_path=path)[0]
        self.assertEqual(default["level"], "moderate")
        self.assertEqual(changed["level"], "low")

    def test_replay_is_deterministic_and_leaves_the_events_alone(self):
        script = habitual(5).add(DAY + timedelta(days=5), actor="attacker", ip=US, agent=FIREFOX)
        before = json.dumps(script.events)
        self.assertEqual(script.run("C3"), script.run("C3"))
        self.assertEqual(json.dumps(script.events), before)

    def test_outcomes_follow_the_events(self):
        script = habitual(3).add(DAY + timedelta(days=3), ok=False)
        for config in replay.CONFIGS:
            results = script.run(config)
            self.assertEqual([o["id"] for o in results], [e["id"] for e in script.events])
            self.assertTrue(all(o["config"] == config for o in results))

    def test_unknown_configuration_is_refused(self):
        with self.assertRaises(ValueError):
            replay.replay([], "C9")


class Tokens(unittest.TestCase):
    def test_tokens_are_deterministic_and_well_formed(self):
        self.assertEqual(replay.token("dev-a-0", 1), replay.token("dev-a-0", 1))
        self.assertNotEqual(replay.token("dev-a-0", 1), replay.token("dev-a-0", 2))
        self.assertNotEqual(replay.token("dev-a-0", 1), replay.token("dev-b-0", 1))
        self.assertRegex(replay.token("dev-a-0", 1), r"^[0-9a-f]{43}$")


if __name__ == "__main__":
    unittest.main()
