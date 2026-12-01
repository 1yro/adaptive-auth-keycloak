import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from simulator import evaluate, generate, metrics
from simulator.replay import DEFAULT_POLICY, replay

SMALL = dict(users=40, warmup_days=14, test_days=7, attacks={"C1": 2, "C2": 1, "C3": 5, "C4a": 3, "C4b": 2})


class Campaign(unittest.TestCase):
    """Essais techniques sur de petits jeux de la graine de développement : aucune graine de
    calibration ni d'évaluation n'est lue, et la politique « calibrée » est ici une simple copie."""

    @classmethod
    def setUpClass(cls):
        cls.folder = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.folder, True)
        policy = json.loads(DEFAULT_POLICY.read_text(encoding="utf-8"))
        policy["version"] = "essai-technique"
        cls.calibrated = cls.folder / "calibrated.json"
        cls.calibrated.write_text(json.dumps(policy), encoding="utf-8")
        original = generate.build_dataset
        small = lambda seed, users=200, warmup_days=30, test_days=14, listed_fraction=0.3, attacks=None, overrides=None: \
            original(seed, listed_fraction=listed_fraction, overrides=overrides, **SMALL)
        with mock.patch.object(evaluate, "CALIBRATED_POLICY", cls.calibrated), \
                mock.patch.object(evaluate.generate, "build_dataset", small):
            cls.report = evaluate.run(cls.folder / "out", seeds=(0,), do_sensitivity=True)

    def test_files_are_written(self):
        self.assertTrue((self.folder / "out" / "evaluation.json").exists())
        self.assertIn("### reference|listed=0.3", (self.folder / "out" / "evaluation.md").read_text(encoding="utf-8"))

    def test_every_population_has_the_five_configurations(self):
        self.assertEqual(set(self.report["populations"]), {"reference|listed=0.3", "reference|listed=0.0",
                                                         "nomades|listed=0.3", "nomades|listed=0.0"})
        for population in self.report["populations"].values():
            self.assertEqual(list(population["pooled"]), ["C0", "C1", "C2", "C3 départ", "C3 calibrée"])

    def test_a_copy_of_the_default_policy_gives_the_same_adaptive_results(self):
        for population in self.report["populations"].values():
            self.assertEqual(population["pooled"]["C3 départ"], population["pooled"]["C3 calibrée"])

    def test_pooling_one_seed_matches_a_direct_summary(self):
        events, _ = small_dataset_for(0)
        direct = metrics.summarize(events, replay(events, "C0"))
        pooled = self.report["populations"]["reference|listed=0.3"]["pooled"]["C0"]
        self.assertEqual(pooled["attack"]["opportunities"], direct["attack"]["opportunities"])
        self.assertEqual(pooled["legit"]["credentialed"], direct["legit"]["credentialed"])

    def test_the_report_carries_the_provenance(self):
        self.assertEqual(self.report["seeds"], [0])
        for name in ("generator", "engine_core", "policy_default", "policy_calibrated", "geo_reputation"):
            self.assertRegex(self.report["fingerprints"][name], r"^[0-9a-f]{64}$")
        self.assertEqual(self.report["policies"]["calibrated"]["version"], "essai-technique")
        for hashes in (p["dataset_sha256"] for p in self.report["populations"].values()):
            self.assertEqual(list(hashes), ["0"] if isinstance(next(iter(hashes)), str) else [0])

    def test_sensitivity_lists_every_variant_once(self):
        variants = [row["variant"] for row in self.report["sensitivity"]]
        self.assertEqual(len(variants), len(set(variants)))
        self.assertEqual(variants[0], "politique calibrée")
        self.assertEqual(len(variants), 1 + 2 * 9 + 2 * 3)
        base = self.report["sensitivity"][0]
        same = [r for r in self.report["sensitivity"] if "skipped" not in r and r["variant"].startswith("poids S6 × 1.5")]
        self.assertTrue(same)  # S6 : une variante est bien mesurée
        self.assertIn("attack_succeeded", base)

    def test_nomads_have_more_legitimate_alerts_than_the_reference_population(self):
        reference = self.report["populations"]["reference|listed=0.3"]["pooled"]["C3 départ"]["legit"]["false_positive_challenged"]["rate"]
        nomads = self.report["populations"]["nomades|listed=0.3"]["pooled"]["C3 départ"]["legit"]["false_positive_challenged"]["rate"]
        self.assertGreater(nomads, reference)

    def test_percent_formatting(self):
        self.assertEqual(evaluate.pct({"rate": None, "ci95": [None, None], "k": 0, "n": 0}), "n/a")
        self.assertIn("(1/4)", evaluate.pct(metrics.rate(1, 4)))


def small_dataset_for(seed):
    return generate.build_dataset(seed, listed_fraction=0.3, **SMALL)


if __name__ == "__main__":
    unittest.main()
