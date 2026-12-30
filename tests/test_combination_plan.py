import unittest
import pandas as pd
from RnD.combination_plan import MAIN, HELPERS, combination_count, iter_combinations, aligned_events

class CombinationPlanTests(unittest.TestCase):
    def test_count(self):
        self.assertEqual(combination_count(), 1896960)

    def test_unique(self):
        main = tuple("abcde")
        helpers = tuple("xy")
        rows = list(iter_combinations(main, helpers, (2,), sizes=(4, 5)))
        self.assertEqual(len(rows), 6)
        self.assertEqual(len(set(rows)), 6)

    def test_single_and_no_helpers(self):
        rows = list(iter_combinations(helper_sizes=(0,), sizes=(1,)))
        self.assertEqual(len(rows), len(MAIN))
        self.assertTrue(all(len(a) == 1 and not b for a, b in rows))
        self.assertEqual(combination_count(helper_sizes=(0,), sizes=(1,)), len(MAIN))

    def test_helper_range(self):
        rows = list(iter_combinations(main=('a',), helpers=tuple('abcdef'), sizes=(1,)))
        self.assertEqual(len(rows), sum(__import__('math').comb(6, k) for k in range(6)))
        self.assertEqual({len(h) for _, h in rows}, set(range(6)))
        with self.assertRaises(ValueError):
            list(iter_combinations(helper_sizes=(10,)))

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
