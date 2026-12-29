"""Fast deterministic checks for combination-engine research primitives."""
import unittest
import numpy as np
import pandas as pd

from RnD.btc_fourplus_3y import swings, combine_family_masks
from RnD.research_quality_v3 import deduplicate


class CombinationEngineTests(unittest.TestCase):
    def test_swings_confirm_only_after_right_bars(self):
        d = pd.DataFrame({
            "high": [1., 2., 5., 3., 2., 1.],
            "low":  [3., 2., 0., 2., 3., 4.],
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


    def test_staggered_family_signals_combine_inside_shared_window(self):
        a = np.array([0, 1, 0, 0, 0, 0], dtype=bool)
        b = np.array([0, 0, 1, 0, 0, 0], dtype=bool)
        c = np.array([0, 0, 0, 1, 0, 0], dtype=bool)
        combined = combine_family_masks([a, b, c], window=3)
        self.assertFalse(combined[1])
        self.assertFalse(combined[2])
        self.assertTrue(combined[3])

    def test_family_signal_outside_window_does_not_combine(self):
        a = np.array([0, 1, 0, 0, 0, 0], dtype=bool)
        b = np.array([0, 0, 0, 0, 1, 0], dtype=bool)
        combined = combine_family_masks([a, b], window=3)
        self.assertFalse(combined.any())

    def test_all_selected_families_are_required(self):
        a = np.array([0, 1, 0, 0], dtype=bool)
        b = np.array([0, 1, 0, 0], dtype=bool)
        c = np.array([0, 0, 0, 0], dtype=bool)
        combined = combine_family_masks([a, b, c], window=3)
        self.assertFalse(combined.any())

    def test_distinct_direction_masks_are_not_aliases(self):
        buy = np.array([0, 1, 0, 0, 1], dtype=bool)
        sell = np.array([1, 0, 1, 0, 0], dtype=bool)
        kept, aliases = deduplicate({"X": ("F", buy, sell)}, train_end=5)
        self.assertEqual(aliases, {})
        self.assertTrue(np.array_equal(kept["X"][1], buy))
        self.assertTrue(np.array_equal(kept["X"][2], sell))


if __name__ == "__main__":
    unittest.main()
