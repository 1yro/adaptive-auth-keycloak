import itertools
import json
import tempfile
import unittest
from pathlib import Path

from simulator import calibrate, generate
from risk_engine.policy import load_policy


def counts(credentialed=1000, alerted=50, blocked=1, opportunities=200, succeeded=20, detected=180):
    return {"credentialed": credentialed, "alerted": alerted, "blocked": blocked,
            "opportunities": opportunities, "succeeded": succeeded, "detected": detected}


class Grid(unittest.TestCase):
    def test_scaling_rounds_half_up_and_caps_at_100(self):
        self.assertEqual(calibrate.scaled(30, 1), 30)
        self.assertEqual(calibrate.scaled(5, 0.5), 3)
        self.assertEqual(calibrate.scaled(5, 1.5), 8)
        self.assertEqual(calibrate.scaled(40, 0), 0)
        self.assertEqual(calibrate.scaled(70, 2), 100)

    def test_every_threshold_combination_is_ordered(self):
        grid = calibrate.THRESHOLD_GRID
        for moderate, high, critical in itertools.product(grid["moderate"], grid["high"], grid["critical"]):
            self.assertLess(moderate, high)
            self.assertLess(high, critical)

    def test_the_default_policy_is_a_point_of_the_grid(self):
        for name, weight in calibrate.DEFAULT_WEIGHTS.items():
            self.assertIn(weight, [calibrate.scaled(weight, m) for m in calibrate.MULTIPLIERS], name)
        for name, value in calibrate.DEFAULT_THRESHOLDS.items():
            self.assertIn(value, calibrate.THRESHOLD_GRID[name])

    def test_only_calibration_seeds_are_used(self):
        seeds = json.loads((Path(calibrate.__file__).parent / "seeds.json").read_text(encoding="utf-8"))
        self.assertEqual(list(calibrate.SEEDS), seeds["calibration"])
        self.assertFalse(set(calibrate.SEEDS) & set(seeds["evaluation"]))
        self.assertFalse(set(calibrate.SEEDS) & set(seeds["developpement"]))


class Rules(unittest.TestCase):
    def test_feasibility_boundaries_are_inclusive(self):
        self.assertTrue(calibrate.feasible(counts(alerted=80, blocked=5)))
        self.assertFalse(calibrate.feasible(counts(alerted=81)))
        self.assertFalse(calibrate.feasible(counts(blocked=6)))

    def test_ranking_prefers_fewer_successful_attacks_in_half_point_bins(self):
        weights = calibrate.DEFAULT_WEIGHTS
        better = calibrate.ranking_key(counts(succeeded=10), weights)
        worse = calibrate.ranking_key(counts(succeeded=12), weights)
        self.assertLess(better, worse)

    def test_ties_go_to_fewer_prompts_then_closer_to_the_default(self):
        same_bin = {"succeeded": 20}  # 10,0 % pour tous
        fewer_alerts = calibrate.ranking_key(counts(alerted=40, **same_bin), calibrate.DEFAULT_WEIGHTS)
        more_alerts = calibrate.ranking_key(counts(alerted=60, **same_bin), calibrate.DEFAULT_WEIGHTS)
        self.assertLess(fewer_alerts, more_alerts)
        farther = {**calibrate.DEFAULT_WEIGHTS, "S1": 60}
        self.assertLess(calibrate.ranking_key(counts(), calibrate.DEFAULT_WEIGHTS), calibrate.ranking_key(counts(), farther))

    def test_a_policy_is_built_from_weights_and_thresholds(self):
        policy = calibrate.build_policy({**calibrate.DEFAULT_WEIGHTS, "S1": 12}, {"moderate": 20, "high": 50, "critical": 75}, "x")
        self.assertEqual((policy.weights["S1"], policy.moderate, policy.high, policy.critical, policy.version), (12, 20, 50, 75, "x"))


class Journal(unittest.TestCase):
    def search(self, folder):
        events, _ = generate.build_dataset(0, users=30, warmup_days=14, test_days=5, attacks={"C3": 4, "C4a": 3})
        return calibrate.Search([events], Path(folder) / "trials.jsonl")

    def test_every_trial_is_logged_and_the_best_is_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            search = self.search(folder)
            self.assertTrue(search.trial("default", calibrate.DEFAULT_WEIGHTS, calibrate.DEFAULT_THRESHOLDS) in (True, False))
            silent = {**calibrate.DEFAULT_WEIGHTS, **{name: 0 for name in calibrate.DEFAULT_WEIGHTS}}
            search.trial("random", silent, calibrate.DEFAULT_THRESHOLDS)  # plus aucun signal : les attaques passent
            search.log.close()
            rows = [json.loads(line) for line in (Path(folder) / "trials.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([r["trial"] for r in rows], [0, 1])
        self.assertEqual([r["kind"] for r in rows], ["default", "random"])
        self.assertTrue(all({"weights", "thresholds", "counts", "rates", "feasible", "key", "became_best"} <= set(r) for r in rows))
        self.assertGreater(rows[1]["rates"]["attack_success"], rows[0]["rates"]["attack_success"])

    def test_an_infeasible_trial_never_becomes_the_best(self):
        with tempfile.TemporaryDirectory() as folder:
            search = self.search(folder)
            heavy = {name: 100 for name in calibrate.DEFAULT_WEIGHTS}  # tout le monde est sollicité
            search.trial("random", heavy, {"moderate": 20, "high": 50, "critical": 75})
            search.log.close()
        self.assertIsNone(search.best)


class PolicyFile(unittest.TestCase):
    def test_the_written_policy_loads_and_carries_the_selection(self):
        summary = {"best_trial": 17, "trials": 105, "weights": {**calibrate.DEFAULT_WEIGHTS, "S4": 50},
                   "thresholds": {"moderate": 25, "high": 60, "critical": 85}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.json"
            calibrate.write_policy(summary, path)
            policy = load_policy(path)
        self.assertEqual((policy.version, policy.weights["S4"], policy.moderate), ("2026-12-01-c1", 50, 25))

    def test_an_invalid_policy_is_never_written(self):
        summary = {"best_trial": 1, "trials": 2, "weights": {**calibrate.DEFAULT_WEIGHTS},
                   "thresholds": {"moderate": 70, "high": 60, "critical": 85}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.json"
            with self.assertRaises(ValueError):
                calibrate.write_policy(summary, path)
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
