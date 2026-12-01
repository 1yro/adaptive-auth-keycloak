"""Décision : niveaux, seuils, plafond, condition de blocage, démarrage à froid, explicabilité."""

import unittest
from dataclasses import replace

from risk_engine.engine import evaluate
from risk_engine.policy import SIGNAL_IDS
from tests.helpers import NEW_YORK, NOW, POLICY, TOKYO, ctx, history, success, usual, weights


def quiet_history(**overrides):
    return history(usual(5), device_known=True, **overrides)


def quiet_context(**overrides):
    return ctx(ip_hash="ip-old", device_hash="d", **overrides)


class Levels(unittest.TestCase):
    def test_nothing_unusual_is_low_with_score_zero(self):
        decision = evaluate(quiet_context(), quiet_history(), POLICY)
        self.assertEqual((decision.level, decision.score), ("low", 0))
        self.assertFalse(decision.cold_start)

    def test_all_nine_signals_are_reported_in_order(self):
        decision = evaluate(quiet_context(), quiet_history(), POLICY)
        self.assertEqual([r.id for r in decision.signals], list(SIGNAL_IDS))
        self.assertTrue(all(r.reason for r in decision.signals))

    def test_thresholds_are_inclusive_at_the_lower_bound(self):
        cases = [(29, "low"), (30, "moderate"), (59, "moderate"), (60, "high"), (84, "high")]
        for points, expected in cases:
            # Seul S1 se déclenche : le score est exactement son poids.
            decision = evaluate(ctx(device_hash=None, ip_hash="ip-old"), history(usual(5)), weights(S1=points))
            self.assertEqual(decision.level, expected, f"{points} points")
            self.assertEqual(decision.score, points)

    def test_a_new_device_alone_asks_for_a_second_factor(self):
        decision = evaluate(ctx(ip_hash="ip-old", device_hash="d"), history(usual(5), device_known=False), POLICY)
        self.assertEqual((decision.level, decision.score), ("moderate", 30))

    def test_a_new_ip_alone_stays_low(self):
        decision = evaluate(ctx(ip_hash="ip-new", device_hash="d"), quiet_history(), POLICY)
        self.assertEqual((decision.level, decision.score), ("low", 10))

    def test_score_is_capped_at_one_hundred(self):
        decision = evaluate(
            ctx(country="JP", lat=TOKYO[0], lon=TOKYO[1], reputation_listed=True),
            history(usual(5), account_failures=9, failed_accounts_for_ip=9), POLICY)
        self.assertEqual(decision.score, 100)


class Critical(unittest.TestCase):
    def traveller(self, **extra):
        """Nouvel appareil, nouvelle IP, nouveau pays, déplacement impossible, heure inhabituelle."""
        return evaluate(
            ctx(country="JP", lat=TOKYO[0], lon=TOKYO[1], at=NOW.replace(hour=3), **extra),
            history([success(at=NOW.replace(hour=1), ip_hash="ip-old")] + usual(5)), POLICY)

    def test_a_travelling_user_is_never_blocked(self):
        decision = self.traveller()
        self.assertGreaterEqual(decision.score, POLICY.critical)
        self.assertEqual(decision.level, "high")

    def test_a_listed_ip_turns_the_same_score_into_critical(self):
        self.assertEqual(self.traveller(reputation_listed=True).level, "critical")

    def test_credential_stuffing_signature_is_critical(self):
        decision = evaluate(ctx(reputation_listed=False, device_hash=None),
                            history(usual(5), failed_accounts_for_ip=12, account_failures=5), weights(S7=60))
        self.assertEqual(decision.level, "critical")

    def test_s7_alone_below_the_critical_score_is_not_critical(self):
        decision = evaluate(quiet_context(), history(usual(5), failed_accounts_for_ip=9, device_known=True), POLICY)
        self.assertEqual(decision.score, 40)
        self.assertEqual(decision.level, "moderate")


class ColdStart(unittest.TestCase):
    def test_new_account_gets_a_second_factor_even_with_a_known_device(self):
        decision = evaluate(ctx(device_hash="d"), history((), device_known=True), POLICY)
        self.assertTrue(decision.cold_start)
        self.assertEqual(decision.score, 0)
        self.assertEqual(decision.level, "moderate")
        self.assertTrue(decision.floor_applied)

    def test_floor_does_not_lower_a_higher_level(self):
        decision = evaluate(ctx(), history((), device_known=False), weights(S1=60))
        self.assertEqual((decision.score, decision.level), (60, "high"))
        self.assertFalse(decision.floor_applied)

    def test_only_history_signals_are_neutralized(self):
        decision = evaluate(ctx(country="JP", browser="Firefox"), history((), account_failures=2, failed_accounts_for_ip=6), POLICY)
        fired = {r.id for r in decision.signals if r.fired}
        self.assertTrue({"S1", "S6", "S7"} <= fired)
        self.assertFalse(fired & {"S2", "S3", "S5", "S9"})

    def test_cold_start_ends_after_the_configured_number_of_successes(self):
        self.assertTrue(evaluate(ctx(), history(usual(2)), POLICY).cold_start)
        self.assertFalse(evaluate(ctx(), history(usual(3)), POLICY).cold_start)

    def test_cold_start_can_be_disabled(self):
        decision = evaluate(ctx(device_hash="d"), history((), device_known=True), replace(POLICY, cold_start_successes=0))
        self.assertEqual(decision.level, "low")


class Honesty(unittest.TestCase):
    def test_missing_data_is_listed_and_never_counted(self):
        decision = evaluate(ctx(ip_hash=None, country=None, lat=None, lon=None, reputation_listed=None, device_hash="d"),
                            history(usual(5), failed_accounts_for_ip=None, device_known=True), POLICY)
        unavailable = {r.id for r in decision.signals if not r.available}
        self.assertEqual(unavailable, {"S2", "S3", "S4", "S7", "S8"})
        self.assertTrue(all(r.points == 0 for r in decision.signals if not r.available))

    def test_same_inputs_give_the_same_decision(self):
        arguments = (ctx(country="US", lat=NEW_YORK[0], lon=NEW_YORK[1]), history(usual(5), account_failures=2), POLICY)
        self.assertEqual(evaluate(*arguments), evaluate(*arguments))

    def test_decision_carries_the_policy_version(self):
        self.assertEqual(evaluate(ctx(), history(usual(5)), POLICY).policy_version, POLICY.version)

    def test_serialisation_exposes_every_signal_with_its_reason(self):
        payload = evaluate(ctx(), history(usual(5)), POLICY).as_dict()
        self.assertEqual(set(payload), {"level", "score", "signals", "cold_start", "floor_applied", "policy_version"})
        self.assertEqual(len(payload["signals"]), 9)
        self.assertTrue(all({"id", "name", "fired", "points", "available", "reason"} == set(s) for s in payload["signals"]))


if __name__ == "__main__":
    unittest.main()
