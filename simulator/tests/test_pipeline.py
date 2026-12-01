"""Propriétés que doit toujours avoir la chaîne complète (génération, rejeu, mesures), vraies quelle
que soit la politique : elles ne dépendent d'aucun réglage de poids ou de seuil."""

import unittest

from simulator import generate, metrics
from simulator.replay import CONFIGS, replay

PARAMS = dict(users=60, warmup_days=20, test_days=7, attacks={"C1": 4, "C2": 2, "C3": 10, "C4a": 6, "C4b": 4})


class Invariants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events, _ = generate.build_dataset(0, **PARAMS)
        cls.results = {c: replay(cls.events, c) for c in CONFIGS}
        cls.summary = {c: metrics.summarize(cls.events, cls.results[c]) for c in CONFIGS}

    def test_c0_stops_nobody(self):
        s = self.summary["C0"]
        self.assertEqual(s["attack"]["succeeded"], s["attack"]["opportunities"])
        self.assertEqual(s["legit"]["challenged"] + s["legit"]["blocked"], 0)

    def test_c2_stops_every_attacker_who_lacks_the_second_factor_and_asks_everyone(self):
        s = self.summary["C2"]
        self.assertEqual(s["attack"]["succeeded"], 0)
        self.assertEqual(s["legit"]["challenged"], s["legit"]["credentialed"])
        self.assertEqual(s["legit"]["blocked"], 0)

    def test_c1_never_challenges(self):
        self.assertEqual(self.summary["C1"]["legit"]["challenged"], 0)

    def test_no_configuration_lets_through_more_attacks_than_no_protection(self):
        baseline = self.summary["C0"]["attack"]["succeeded"]
        for config in ("C1", "C2", "C3"):
            self.assertLessEqual(self.summary[config]["attack"]["succeeded"], baseline)

    def test_the_adaptive_flow_asks_less_than_systematic_mfa(self):
        self.assertLess(self.summary["C3"]["legit"]["challenged"], self.summary["C2"]["legit"]["challenged"])

    def test_every_attempt_has_one_outcome_per_configuration(self):
        for config in CONFIGS:
            self.assertEqual([o["id"] for o in self.results[config]], [e["id"] for e in self.events])

    def test_outcomes_are_internally_consistent(self):
        for config in CONFIGS:
            for item in self.results[config]:
                self.assertFalse(item["success"] and item["blocked"])
                if item["success"]:
                    self.assertTrue(item["password_ok"])
                if not item["password_ok"]:
                    self.assertFalse(item["challenged"] or item["blocked"] and config != "C1")

    def test_only_the_adaptive_flow_evaluates_risk(self):
        for config in ("C0", "C1", "C2"):
            self.assertFalse(any(o["evaluated"] for o in self.results[config]))
        self.assertTrue(any(o["evaluated"] for o in self.results["C3"]))

    def test_attackers_never_succeed_through_a_second_factor(self):
        by_id = {e["id"]: e for e in self.events}
        for config in ("C2", "C3"):
            for item in self.results[config]:
                if by_id[item["id"]]["actor"] == "attacker" and item["challenged"]:
                    self.assertFalse(item["success"])

    def test_replays_are_reproducible(self):
        again = replay(self.events, "C3")
        self.assertEqual(again, self.results["C3"])


if __name__ == "__main__":
    unittest.main()
