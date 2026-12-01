import tempfile
import unittest
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from simulator import generate, spec

SMALL = dict(users=40, warmup_days=14, test_days=7, attacks={"C1": 3, "C2": 2, "C3": 8, "C4a": 5, "C4b": 3})
# Empreinte du jeu SMALL, graine 0 : change si, et seulement si, le générateur ou la spécification change.
GOLDEN_SMALL_SEED_0 = "fb026936a3192a7ae0a144c735aa98f88c70d44dfb040c5bb989fe1ddabf2ca1"


def build(seed=0, **overrides):
    return generate.build_dataset(seed, **{**SMALL, **overrides})


def when(event):
    return datetime.fromisoformat(event["t"])


def mains(events):
    return [e for e in events if e["password_ok"]]


class Reproducibility(unittest.TestCase):
    def test_same_seed_same_bytes(self):
        a, ma = build(5)
        b, mb = build(5)
        self.assertEqual(generate.digest(a), generate.digest(b))
        self.assertEqual(ma, mb)

    def test_different_seeds_differ(self):
        self.assertNotEqual(build(1)[1]["events_sha256"], build(2)[1]["events_sha256"])

    def test_parameters_change_the_dataset(self):
        self.assertNotEqual(build(1)[1]["events_sha256"], build(1, users=41)[1]["events_sha256"])

    def test_golden_digest_guards_against_silent_changes(self):
        self.assertEqual(build(0)[1]["events_sha256"], GOLDEN_SMALL_SEED_0,
                         "le générateur a changé : nouvelle version de scénarios et résultats antérieurs invalidés")

    def test_files_round_trip(self):
        events, _ = build(3)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "events.jsonl"
            generate.write_events(path, events)
            self.assertEqual(generate.read_events(path), events)
            self.assertEqual(path.read_bytes().count(b"\r"), 0, "fins de ligne non portables")

    def test_manifest_fingerprints_the_generator(self):
        _, manifest = build(4)
        self.assertEqual(manifest["generator_sha256"], generate.generator_fingerprint())
        self.assertRegex(manifest["generator_sha256"], r"^[0-9a-f]{64}$")

    def test_manifest_describes_the_dataset(self):
        events, manifest = build(4)
        self.assertEqual(manifest["version"], spec.VERSION)
        self.assertEqual(manifest["events"], len(events))
        self.assertEqual(sum(manifest["by_scenario"].values()), len(events))
        self.assertFalse(manifest["attacker_has_second_factor"])


class Structure(unittest.TestCase):
    def setUp(self):
        self.events, self.manifest = build(0)
        self.test_start = spec.START + timedelta(days=SMALL["warmup_days"])

    def test_ids_are_sequential_and_time_is_ordered(self):
        self.assertEqual([e["id"] for e in self.events], list(range(len(self.events))))
        times = [when(e) for e in self.events]
        self.assertEqual(times, sorted(times))

    def test_every_event_has_the_expected_fields(self):
        fields = {"id", "t", "phase", "username", "actor", "label", "scenario", "campaign", "ip", "user_agent",
                  "device_id", "steal_device_of", "cookie_lost", "password_ok"}
        for e in self.events:
            self.assertEqual(set(e), fields)
            self.assertIn(e["actor"], ("owner", "attacker"))
            self.assertEqual(e["label"], "legit" if e["actor"] == "owner" else "attack")

    def test_phase_matches_the_clock(self):
        for e in self.events:
            self.assertEqual(e["phase"], "test" if when(e) >= self.test_start else "warmup")

    def test_attacks_only_happen_in_the_test_phase(self):
        self.assertTrue(all(e["phase"] == "test" for e in self.events if e["label"] == "attack"))

    def test_nothing_is_far_outside_the_window(self):
        end = spec.START + timedelta(days=SMALL["warmup_days"] + SMALL["test_days"])
        self.assertTrue(all(spec.START <= when(e) < end + timedelta(days=1) for e in self.events))

    def test_scenarios_are_the_documented_ones(self):
        self.assertTrue(set(self.manifest["by_scenario"]) <= {"A1", "B1", "B2", "B3a", "B3b", "B4", "C1", "C2", "C3", "C4a", "C4b"})

    def test_legitimate_traffic_never_uses_a_listed_address(self):
        for e in self.events:
            if e["label"] == "legit":
                third = int(e["ip"].split(".")[2])
                self.assertLessEqual(third, spec.UNLISTED_RANGE[1], e)

    def test_every_legitimate_attempt_has_a_device_and_a_matching_agent(self):
        for e in self.events:
            if e["label"] == "legit":
                self.assertTrue(e["device_id"].startswith(f"dev-{e['username']}-"))
                self.assertIn(e["user_agent"], spec.USER_AGENTS.values())

    def test_typos_come_just_before_a_successful_attempt_of_the_same_user(self):
        by_user = defaultdict(list)
        for e in self.events:
            if e["label"] == "legit":
                by_user[e["username"]].append(e)
        for attempts in by_user.values():
            for index, e in enumerate(attempts):
                if not e["password_ok"]:
                    following = next(x for x in attempts[index + 1:] if x["password_ok"])
                    self.assertLess((when(following) - when(e)).total_seconds(), 60)
                    self.assertEqual(following["scenario"], e["scenario"])

    def test_scenario_specific_time_rules(self):
        last = {}
        for e in self.events:
            if e["label"] != "legit" or not e["password_ok"]:
                continue
            previous = last.get(e["username"])
            hours = None if previous is None else (when(e) - when(previous)).total_seconds() / 3600
            if e["scenario"] == "B3b":
                self.assertTrue(spec.VPN_GAP_HOURS[0] <= hours <= spec.VPN_GAP_HOURS[1], hours)
            if e["scenario"] == "B3a" and previous is not None and previous["scenario"] != "B3a":
                self.assertGreaterEqual(hours, spec.MIN_TRAVEL_GAP_HOURS)
            if e["scenario"] == "B4":
                offset = next(o for _, s, o, _ in spec.COUNTRIES if s == int(self.home_second(e["username"])))
                local = (when(e) + timedelta(hours=offset)).hour
                self.assertIn(local, spec.NIGHT_HOURS)
            last[e["username"]] = e

    def home_second(self, username):
        counts = Counter(e["ip"].split(".")[1] for e in self.events if e["username"] == username and e["scenario"] == "A1")
        return counts.most_common(1)[0][0]


class Attacks(unittest.TestCase):
    def setUp(self):
        self.events, _ = build(0)
        self.campaigns = defaultdict(list)
        for e in self.events:
            if e["label"] == "attack":
                self.campaigns[e["campaign"]].append(e)

    def of(self, scenario):
        return {c: v for c, v in self.campaigns.items() if v[0]["scenario"] == scenario}

    def test_campaign_counts_follow_the_parameters(self):
        for scenario, expected in SMALL["attacks"].items():
            self.assertEqual(len(self.of(scenario)), expected, scenario)

    def test_attackers_never_hold_a_device(self):
        self.assertTrue(all(e["device_id"] is None for e in self.events if e["label"] == "attack"))

    def test_brute_force_guesses_right_only_on_the_last_attempt(self):
        for attempts in self.of("C1").values():
            self.assertTrue(spec.BRUTE_FORCE_ATTEMPTS[0] <= len(attempts) <= spec.BRUTE_FORCE_ATTEMPTS[1])
            self.assertEqual([e["password_ok"] for e in attempts], [False] * (len(attempts) - 1) + [True])
            self.assertEqual(len({e["username"] for e in attempts}), 1)
            self.assertEqual(len({e["ip"] for e in attempts}), 1)
            gaps = [(when(b) - when(a)).total_seconds() for a, b in zip(attempts, attempts[1:])]
            self.assertTrue(all(0.49 <= g <= 3.01 for g in gaps), gaps)

    def test_stuffing_tries_each_account_once_with_a_share_of_ghosts(self):
        for attempts in self.of("C2").values():
            names = [e["username"] for e in attempts]
            self.assertEqual(len(names), spec.STUFFING_TARGETS)
            self.assertEqual(len(set(names)), spec.STUFFING_TARGETS)
            ghosts = [n for n in names if n.startswith("ghost-")]
            existing = min(SMALL["users"], round(spec.STUFFING_TARGETS * (1 - spec.STUFFING_GHOST_SHARE)))
            self.assertEqual(len(ghosts), spec.STUFFING_TARGETS - existing)
            self.assertTrue(all(not e["password_ok"] for e in attempts if e["username"].startswith("ghost-")))
            self.assertEqual(len({e["ip"] for e in attempts}), 1)

    def test_stolen_password_scenarios_hold_the_right_password_once(self):
        for scenario in ("C3", "C4a", "C4b"):
            for attempts in self.of(scenario).values():
                self.assertEqual(len(attempts), 1)
                self.assertTrue(attempts[0]["password_ok"])

    def test_imitated_context_matches_the_victims_habits(self):
        legit = defaultdict(set)
        agents = defaultdict(Counter)
        for e in self.events:
            if e["label"] == "legit":
                legit[e["username"]].add(e["ip"])
                agents[e["username"]][e["user_agent"]] += 1
        for scenario in ("C4a", "C4b"):
            for attempts in self.of(scenario).values():
                e = attempts[0]
                self.assertIn(e["user_agent"], agents[e["username"]], "agent inconnu de la victime")
        for attempts in self.of("C4b").values():
            e = attempts[0]
            self.assertIn(e["ip"], legit[e["username"]], "adresse inconnue de la victime")
            self.assertEqual(e["steal_device_of"], f"dev-{e['username']}-0")
        for attempts in self.of("C4a").values():
            e = attempts[0]
            self.assertEqual(e["ip"].split(".")[1], self.home_second(e["username"]))
            self.assertNotIn(e["ip"], legit[e["username"]])

    def home_second(self, username):
        counts = Counter(e["ip"].split(".")[1] for e in self.events if e["username"] == username and e["scenario"] == "A1")
        return counts.most_common(1)[0][0]

    def test_victims_have_enough_history(self):
        successes = Counter(e["username"] for e in self.events if e["phase"] == "warmup" and e["password_ok"])
        for scenario in ("C1", "C3", "C4a", "C4b"):
            for attempts in self.of(scenario).values():
                self.assertGreaterEqual(successes[attempts[0]["username"]], spec.MIN_VICTIM_HISTORY)

    def test_listed_fraction_controls_the_attacker_addresses(self):
        def listed(events):
            return [int(e["ip"].split(".")[2]) >= spec.LISTED_RANGE[0] for e in events
                    if e["label"] == "attack" and e["scenario"] in ("C1", "C2", "C3")]

        none = listed(build(0, listed_fraction=0.0)[0])
        everyone = listed(build(0, listed_fraction=1.0)[0])
        self.assertFalse(any(none))
        self.assertTrue(all(everyone))

    def test_attacker_addresses_are_japanese_for_listed_ones(self):
        for e in build(0, listed_fraction=1.0)[0]:
            if e["label"] == "attack" and e["scenario"] in ("C1", "C2", "C3"):
                self.assertTrue(e["ip"].startswith("10.30."))


class AttackTiming(unittest.TestCase):
    """Le décalage horaire ne doit jamais faire sortir une attaque de la fenêtre de test."""

    class Scripted:
        def __init__(self, day):
            self.day, self.calls = day, 0

        def below(self, n):
            self.calls += 1
            return self.day if self.calls == 1 else 0

        def pick(self, items):
            return items[0]

    def profile(self, hour, offset):
        return generate.Profile("u0000", "JP", 30, offset, "10.30.1.1", "10.30.1.2", [], [hour], 1.0)

    def test_an_early_local_hour_is_pushed_back_into_the_window(self):
        when = generate.habit_time(self.Scripted(0), self.profile(8, 9), 14, 7)  # 8 h locales = veille, 23 h UTC
        self.assertGreaterEqual(when, spec.START + timedelta(days=14))

    def test_a_late_local_hour_stays_before_the_end(self):
        when = generate.habit_time(self.Scripted(6), self.profile(21, -5), 14, 7)  # 21 h locales = lendemain
        self.assertLess(when, spec.START + timedelta(days=21))


class Overrides(unittest.TestCase):
    def test_overrides_are_applied_then_restored(self):
        before = spec.COOKIE_LOSS_RATE
        _, manifest = build(0, overrides={"COOKIE_LOSS_RATE": 0.5})
        self.assertEqual(spec.COOKIE_LOSS_RATE, before)
        self.assertEqual(manifest["overrides"], {"COOKIE_LOSS_RATE": 0.5})

    def test_overrides_are_restored_even_after_an_error(self):
        before = spec.NIGHT_RATE
        with self.assertRaises(ValueError):
            generate.build_dataset(0, users=5, warmup_days=1, test_days=1, attacks={"C3": 1}, overrides={"NIGHT_RATE": 0.9})
        self.assertEqual(spec.NIGHT_RATE, before)

    def test_unknown_constants_are_refused(self):
        with self.assertRaises(ValueError):
            build(0, overrides={"NOT_A_CONSTANT": 1})

    def test_reference_dataset_is_unchanged_by_the_mechanism(self):
        self.assertEqual(build(0, overrides={})[1]["events_sha256"], GOLDEN_SMALL_SEED_0)
        self.assertEqual(build(0, overrides=None)[1]["events_sha256"], GOLDEN_SMALL_SEED_0)

    def test_the_nomad_profile_has_more_legitimate_anomalies(self):
        from simulator import profiles

        def anomalies(overrides):
            events, _ = generate.build_dataset(3, users=80, warmup_days=20, test_days=7, attacks={}, overrides=overrides)
            main = [e for e in events if e["password_ok"]]
            return (sum(e["cookie_lost"] for e in main), sum(e["scenario"] in ("B1", "B3b", "B4") for e in main))

        reference, nomads = anomalies(profiles.PROFILES["reference"]), anomalies(profiles.PROFILES["nomades"])
        self.assertGreater(nomads[0], reference[0])
        self.assertGreater(nomads[1], reference[1])

    def test_profile_changes_the_digest_not_the_generator_fingerprint(self):
        from simulator import profiles

        reference = build(0)[1]
        nomads = build(0, overrides=profiles.PROFILES["nomades"])[1]
        self.assertNotEqual(reference["events_sha256"], nomads["events_sha256"])
        self.assertEqual(reference["generator_sha256"], nomads["generator_sha256"])


class Failures(unittest.TestCase):
    def test_without_history_there_is_no_victim(self):
        r = generate.Rand(0)
        profiles = [generate.make_profile(r, index) for index in range(3)]  # history = 0 : aucune victime possible
        with self.assertRaises(ValueError):
            generate.attack_events(r, profiles, generate.Builder(), 14, 7, 0.3, {"C3": 2})

    def test_a_dataset_without_attacks_is_legitimate_only(self):
        events, manifest = generate.build_dataset(0, users=20, warmup_days=10, test_days=5, attacks={})
        self.assertTrue(all(e["label"] == "legit" for e in events))
        self.assertEqual(manifest["attacks"], {})


class SizeAndMix(unittest.TestCase):
    """Au format par défaut, assez d'événements par scénario pour que les taux aient un sens."""

    def test_default_dataset_has_enough_of_each_scenario(self):
        events, _ = generate.build_dataset(0)
        counts = Counter(e["scenario"] for e in events if e["phase"] == "test" and e["password_ok"])
        for scenario, minimum in (("A1", 1500), ("B1", 25), ("B2", 100), ("B3a", 15), ("B3b", 8), ("B4", 40),
                                  ("C1", 20), ("C3", 60), ("C4a", 30), ("C4b", 15)):
            self.assertGreaterEqual(counts[scenario], minimum, scenario)
        self.assertGreaterEqual(counts["C2"], 10)


if __name__ == "__main__":
    unittest.main()
