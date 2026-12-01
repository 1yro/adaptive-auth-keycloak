import copy
import json
import tempfile
import unittest
from pathlib import Path

from risk_engine.policy import SIGNAL_IDS, PolicyError, load_policy, parse_policy
from tests.helpers import POLICY, ROOT

VALID = json.loads((ROOT / "policy" / "default.json").read_text(encoding="utf-8"))


def broken(mutate):
    data = copy.deepcopy(VALID)
    mutate(data)
    return data


class PolicyFile(unittest.TestCase):
    def test_default_policy_is_valid_and_documented(self):
        self.assertEqual(set(POLICY.weights), set(SIGNAL_IDS))
        self.assertLess(POLICY.moderate, POLICY.high)
        self.assertLess(POLICY.high, POLICY.critical)
        self.assertTrue(POLICY.version)

    def test_weights_match_the_documented_hypotheses(self):
        self.assertEqual(POLICY.weights, {"S1": 30, "S2": 10, "S3": 25, "S4": 40, "S5": 10, "S6": 5, "S7": 40, "S8": 35, "S9": 10})
        self.assertEqual((POLICY.moderate, POLICY.high, POLICY.critical), (30, 60, 85))

    def test_round_trip(self):
        self.assertEqual(parse_policy(POLICY.as_dict()), POLICY)

    def test_loading_a_missing_or_malformed_file_is_a_policy_error(self):
        with self.assertRaises(PolicyError):
            load_policy("/nonexistent/policy.json")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.json"
            path.write_text("{not json", encoding="utf-8")
            with self.assertRaises(PolicyError):
                load_policy(path)


class Validation(unittest.TestCase):
    def assertRejected(self, mutate):
        with self.assertRaises(PolicyError):
            parse_policy(broken(mutate))

    def test_rejects_non_objects(self):
        for value in (None, [], "x", 3):
            with self.assertRaises(PolicyError):
                parse_policy(value)

    def test_rejects_missing_version(self):
        self.assertRejected(lambda d: d.pop("version"))
        self.assertRejected(lambda d: d.update(version="  "))

    def test_rejects_missing_or_extra_weights(self):
        self.assertRejected(lambda d: d["weights"].pop("S4"))
        self.assertRejected(lambda d: d["weights"].update(S10=5))

    def test_rejects_out_of_range_weights(self):
        self.assertRejected(lambda d: d["weights"].update(S1=-1))
        self.assertRejected(lambda d: d["weights"].update(S1=101))

    def test_rejects_wrong_types(self):
        self.assertRejected(lambda d: d["weights"].update(S1="30"))
        self.assertRejected(lambda d: d["weights"].update(S1=True))
        self.assertRejected(lambda d: d["weights"].update(S1=30.5))
        self.assertRejected(lambda d: d["windows"].update(history_days=None))

    def test_rejects_unordered_or_out_of_range_thresholds(self):
        self.assertRejected(lambda d: d["thresholds"].update(moderate=60))
        self.assertRejected(lambda d: d["thresholds"].update(high=85))
        self.assertRejected(lambda d: d["thresholds"].update(critical=101))
        self.assertRejected(lambda d: d["thresholds"].update(moderate=0))

    def test_rejects_missing_sections_and_non_positive_windows(self):
        self.assertRejected(lambda d: d.pop("windows"))
        self.assertRejected(lambda d: d.pop("parameters"))
        self.assertRejected(lambda d: d["windows"].update(failures_ip_minutes=0))
        self.assertRejected(lambda d: d["parameters"].update(velocity_min_accounts=0))


if __name__ == "__main__":
    unittest.main()
