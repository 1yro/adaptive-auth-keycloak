import unittest

from simulator import metrics


def event(identifier, label, scenario, ok=True, phase="test", campaign=None):
    return {"id": identifier, "label": label, "scenario": scenario, "password_ok": ok, "phase": phase, "campaign": campaign}


def outcome(identifier, challenged=False, blocked=False, success=False):
    return {"id": identifier, "challenged": challenged, "blocked": blocked, "success": success}


class Intervals(unittest.TestCase):
    def test_wilson_reference_values(self):
        low, high = metrics.wilson(5, 10)
        self.assertAlmostEqual(low, 0.2366, places=3)
        self.assertAlmostEqual(high, 0.7634, places=3)
        low, high = metrics.wilson(0, 10)
        self.assertEqual(low, 0.0)
        self.assertAlmostEqual(high, 0.2775, places=3)
        low, high = metrics.wilson(10, 10)
        self.assertAlmostEqual(low, 0.7225, places=3)
        self.assertEqual(high, 1.0)

    def test_empty_sample_has_no_interval(self):
        self.assertEqual(metrics.wilson(0, 0), (None, None))
        self.assertIsNone(metrics.rate(0, 0)["rate"])

    def test_interval_narrows_with_more_data(self):
        small = metrics.wilson(5, 10)
        large = metrics.wilson(500, 1000)
        self.assertLess(large[1] - large[0], small[1] - small[0])

    def test_rate_carries_counts(self):
        self.assertEqual(metrics.rate(3, 12)["k"], 3)
        self.assertEqual(metrics.rate(3, 12)["n"], 12)
        self.assertAlmostEqual(metrics.rate(3, 12)["rate"], 0.25)


class Summary(unittest.TestCase):
    def setUp(self):
        # 6 légitimes avec mot de passe correct : 3 laissés passer, 2 sollicités, 1 bloqué ;
        # 4 occasions d'attaque : 1 réussie, 2 sollicitées, 1 bloquée.
        self.events = [
            event(0, "legit", "A1"), event(1, "legit", "A1"), event(2, "legit", "A1"),
            event(3, "legit", "B1"), event(4, "legit", "B1"), event(5, "legit", "B3b"),
            event(6, "attack", "C3", campaign="C3-00"), event(7, "attack", "C3", campaign="C3-01"),
            event(8, "attack", "C4a", campaign="C4a-00"), event(9, "attack", "C1", campaign="C1-00"),
        ]
        self.outcomes = [
            outcome(0, success=True), outcome(1, success=True), outcome(2, success=True),
            outcome(3, challenged=True, success=True), outcome(4, challenged=True, success=True),
            outcome(5, blocked=True),
            outcome(6, challenged=True), outcome(7, challenged=True),
            outcome(8, success=True), outcome(9, blocked=True),
        ]
        self.result = metrics.summarize(self.events, self.outcomes)

    def test_legitimate_side(self):
        legit = self.result["legit"]
        self.assertEqual((legit["credentialed"], legit["challenged"], legit["blocked"], legit["lost"]), (6, 2, 1, 1))
        self.assertAlmostEqual(legit["false_positive_challenged"]["rate"], 3 / 6)
        self.assertAlmostEqual(legit["false_positive_blocked"]["rate"], 1 / 6)
        self.assertAlmostEqual(legit["prompts_per_100_logins"], 2 / 6 * 100)

    def test_attack_side(self):
        attack = self.result["attack"]
        self.assertEqual((attack["opportunities"], attack["succeeded"], attack["detected"], attack["blocked"]), (4, 1, 3, 1))
        self.assertAlmostEqual(attack["false_negative"]["rate"], 1 / 4)
        self.assertAlmostEqual(attack["detection"]["rate"], 3 / 4)

    def test_precision_recall_and_prevalence(self):
        self.assertAlmostEqual(self.result["precision"]["rate"], 3 / (3 + 3))
        self.assertAlmostEqual(self.result["recall"]["rate"], 3 / 4)
        self.assertAlmostEqual(self.result["prevalence"]["rate"], 4 / 10)

    def test_recall_and_detection_are_the_same_number(self):
        self.assertEqual(self.result["recall"]["rate"], self.result["attack"]["detection"]["rate"])

    def test_campaigns(self):
        self.assertAlmostEqual(self.result["attack"]["campaigns_compromised"]["rate"], 1 / 4)

    def test_per_scenario(self):
        table = self.result["per_scenario"]
        self.assertEqual(table["A1"]["n"], 3)
        self.assertEqual(table["B1"]["alerted"], 2)
        self.assertEqual(table["B3b"]["blocked"], 1)
        self.assertEqual(table["C4a"]["succeeded"], 1)

    def test_assumed_cost_is_labelled_as_assumed(self):
        self.assertEqual(self.result["legit"]["assumed_extra_seconds_per_100_logins"],
                         self.result["legit"]["prompts_per_100_logins"] * metrics.PROMPT_SECONDS)

    def test_wrong_passwords_and_warmup_are_ignored(self):
        events = self.events + [event(10, "legit", "A1", ok=False), event(11, "legit", "A1", phase="warmup"),
                                event(12, "attack", "C1", ok=False, campaign="C1-00")]
        outcomes = self.outcomes + [outcome(10), outcome(11, challenged=True), outcome(12)]
        again = metrics.summarize(events, outcomes)
        self.assertEqual(again["legit"]["credentialed"], 6)
        self.assertEqual(again["attack"]["opportunities"], 4)

    def test_a_warmup_summary_is_available_on_request(self):
        events = [event(0, "legit", "A1", phase="warmup")]
        self.assertEqual(metrics.summarize(events, [outcome(0, success=True)], phase="warmup")["legit"]["credentialed"], 1)

    def test_no_attack_means_no_rate(self):
        result = metrics.summarize([event(0, "legit", "A1")], [outcome(0, success=True)])
        self.assertIsNone(result["attack"]["false_negative"]["rate"])
        self.assertIsNone(result["precision"]["rate"] if result["precision"]["n"] == 0 else None)


class Pooling(unittest.TestCase):
    def test_pooling_two_seeds_equals_summarizing_their_union(self):
        first = ([event(0, "legit", "A1"), event(1, "legit", "B1"), event(2, "attack", "C3", campaign="C3-00")],
                 [outcome(0, success=True), outcome(1, challenged=True, success=True), outcome(2, challenged=True)])
        second = ([event(0, "legit", "A1"), event(1, "attack", "C4b", campaign="C4b-00"), event(2, "attack", "C3", campaign="C3-01")],
                  [outcome(0, blocked=True), outcome(1, success=True), outcome(2, challenged=True)])
        pooled = metrics.pool([metrics.summarize(*first), metrics.summarize(*second)])
        union_events = first[0] + [{**e, "id": e["id"] + 10, "campaign": e["campaign"] and "2-" + e["campaign"]} for e in second[0]]
        union_outcomes = first[1] + [{**o, "id": o["id"] + 10} for o in second[1]]
        direct = metrics.summarize(union_events, union_outcomes)
        for key in ("credentialed", "challenged", "blocked", "alerted", "lost"):
            self.assertEqual(pooled["legit"][key], direct["legit"][key], key)
        for key in ("opportunities", "succeeded", "detected", "blocked"):
            self.assertEqual(pooled["attack"][key], direct["attack"][key], key)
        self.assertEqual(pooled["attack"]["campaigns_compromised"]["k"], direct["attack"]["campaigns_compromised"]["k"])
        self.assertEqual(pooled["attack"]["campaigns_compromised"]["n"], direct["attack"]["campaigns_compromised"]["n"])
        self.assertEqual(pooled["per_scenario"], direct["per_scenario"])
        self.assertAlmostEqual(pooled["precision"]["rate"], direct["precision"]["rate"])
        self.assertAlmostEqual(pooled["legit"]["prompts_per_100_logins"], direct["legit"]["prompts_per_100_logins"])

    def test_pooling_a_single_summary_changes_nothing(self):
        events = [event(0, "legit", "A1"), event(1, "attack", "C3", campaign="C3-00")]
        summary = metrics.summarize(events, [outcome(0, success=True), outcome(1, challenged=True)])
        self.assertEqual(metrics.pool([summary])["attack"], summary["attack"])
        self.assertEqual(metrics.pool([summary])["legit"], summary["legit"])


class Table(unittest.TestCase):
    def test_table_has_one_column_per_configuration(self):
        events = [event(0, "legit", "A1"), event(1, "attack", "C3", campaign="C3-00")]
        outcomes = [outcome(0, success=True), outcome(1, success=True)]
        summary = metrics.summarize(events, outcomes)
        text = metrics.format_table({"C0": summary, "C3": summary})
        header = text.splitlines()[0]
        self.assertIn("C0", header)
        self.assertIn("C3", header)
        self.assertIn("Attaques réussies", text)
        self.assertIn("100.0 %", text)


if __name__ == "__main__":
    unittest.main()
