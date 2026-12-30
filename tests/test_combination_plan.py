import unittest
import pandas as pd
from RnD.combination_plan import MAIN, HELPERS, combination_count, iter_combinations, aligned_events

class CombinationPlanTests(unittest.TestCase):
    def test_count(self):
        self.assertEqual(combination_count(), 1132560)

    def test_unique(self):
        main = tuple("abcde")
        helpers = tuple("xy")
        rows = list(iter_combinations(main, helpers, (2,)))
        self.assertEqual(len(rows), 6)
        self.assertEqual(len(set(rows)), 6)

    def test_causal(self):
        a = pd.Series([False, True, False, False])
        b = pd.Series([False, False, True, False])
        self.assertEqual(aligned_events({"a": a, "b": b}, 1).tolist(),
                         [False, False, True, False])

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            list(iter_combinations(tuple("aabcd"), tuple("xy")))

if __name__ == "__main__":
    unittest.main()
