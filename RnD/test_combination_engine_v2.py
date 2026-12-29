"""Fast deterministic checks for combination-engine research primitives."""
import unittest
import numpy as np
import pandas as pd

from RnD.btc_fourplus_3y import swings
from RnD.research_quality_v3 import deduplicate


class CombinationEngineTests(unittest.TestCase):
    def test_swings_confirm_only_after_right_bars(self):
        d = pd.DataFrame({
            "high": [1., 2., 5., 3., 2., 1.],
            "low":  [0., 1., 2., 1., 0., -1.],
        })
        sh, sl = swings(d, 2, 2)
        self.assertTrue(np.isnan(sh.iloc[3]))
        self.assertEqual(sh.iloc[4], 5.)
        self.assertTrue(np.isnan(sl.iloc[3]))
        self.assertEqual(sl.iloc[4], 0.)

    def test_alias_detection_never_deletes_masks(self):
        a = np.array([0, 1, 0, 0, 1, 0], dtype=bool)
        b = np.array([0, 1, 0, 0, 1, 1], dtype=bool)
        kept, aliases = deduplicate({
            "A": ("FamilyA", a, a),
            "B": ("FamilyB", b, b),
        }, train_end=5)
        self.assertIn(("B", "BUY"), aliases)
        self.assertTrue(np.array_equal(kept["B"][1], b))
        self.assertTrue(np.array_equal(kept["B"][2], b))

    def test_distinct_direction_masks_are_not_aliases(self):
        buy = np.array([0, 1, 0, 0, 1], dtype=bool)
        sell = np.array([1, 0, 1, 0, 0], dtype=bool)
        kept, aliases = deduplicate({"X": ("F", buy, sell)}, train_end=5)
        self.assertEqual(aliases, {})
        self.assertTrue(np.array_equal(kept["X"][1], buy))
        self.assertTrue(np.array_equal(kept["X"][2], sell))


if __name__ == "__main__":
    unittest.main()
