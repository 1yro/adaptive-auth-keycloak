import random
import unittest

from simulator.rng import Rand


class Reproducibility(unittest.TestCase):
    def test_follows_the_standard_mersenne_twister_stream(self):
        # Valeur publiée de random.Random(42).random() : garde-fou contre un changement d'algorithme.
        self.assertEqual(Rand(42).u(), 0.6394267984578837)
        self.assertEqual(Rand(42).u(), random.Random(42).random())

    def test_same_seed_same_sequence(self):
        a, b = Rand(7), Rand(7)
        self.assertEqual([a.between(0, 10**6) for _ in range(50)], [b.between(0, 10**6) for _ in range(50)])

    def test_different_seeds_differ(self):
        self.assertNotEqual([Rand(1).u() for _ in range(3)][0], Rand(2).u())


class Helpers(unittest.TestCase):
    def test_between_is_inclusive_and_bounded(self):
        r = Rand(3)
        values = {r.between(3, 6) for _ in range(500)}
        self.assertEqual(values, {3, 4, 5, 6})

    def test_below_never_reaches_n(self):
        r = Rand(4)
        self.assertTrue(all(0 <= r.below(5) < 5 for _ in range(1000)))

    def test_uniform_bounds(self):
        r = Rand(5)
        self.assertTrue(all(1.5 <= r.uniform(1.5, 2.5) < 2.5 for _ in range(500)))

    def test_chance_extremes(self):
        r = Rand(6)
        self.assertFalse(any(r.chance(0.0) for _ in range(200)))
        self.assertTrue(all(r.chance(1.0) for _ in range(200)))

    def test_weighted_frequencies(self):
        r = Rand(8)
        draws = [r.weighted([("a", 3), ("b", 1)]) for _ in range(8000)]
        self.assertAlmostEqual(draws.count("a") / len(draws), 0.75, delta=0.03)

    def test_weighted_ignores_zero_weights(self):
        r = Rand(9)
        self.assertEqual({r.weighted([("a", 0), ("b", 1)]) for _ in range(100)}, {"b"})

    def test_poisson_mean(self):
        r = Rand(10)
        draws = [r.poisson(1.2) for _ in range(6000)]
        self.assertAlmostEqual(sum(draws) / len(draws), 1.2, delta=0.06)
        self.assertEqual(min(draws), 0)

    def test_shuffle_is_a_permutation_and_does_not_touch_the_input(self):
        items = list(range(20))
        shuffled = Rand(11).shuffled(items)
        self.assertEqual(sorted(shuffled), items)
        self.assertEqual(items, list(range(20)))
        self.assertNotEqual(shuffled, items)

    def test_sample_has_no_repetition(self):
        picked = Rand(12).sample(list(range(50)), 10)
        self.assertEqual(len(set(picked)), 10)

    def test_pick_covers_all_items(self):
        r = Rand(13)
        self.assertEqual({r.pick("abc") for _ in range(200)}, {"a", "b", "c"})


if __name__ == "__main__":
    unittest.main()
