import unittest

import numpy as np
import pandas as pd

from RnD.variant_combinations import (
    apply_causal_age,
    iter_variant_candidates,
    iter_variant_search,
    variant_combination_count,
)
from RnD.exhaustive_combination_search import combine_family_events
from RnD.research_catalog import family_for_event


class VariantCombinationTests(unittest.TestCase):
    def test_variants_remain_independent_and_are_anded(self):
        variants = {
            "main_a": {
                "rsi_7": np.array([True, False, False]),
                "rsi_14": np.array([False, True, False]),
            },
            "main_b": {"ema_9_21": np.array([True, True, False])},
            "helper": {"adx_14_20": np.array([True, True, True])},
        }
        family_sets = [(("main_a", "main_b"), ("helper",))]
        self.assertEqual(variant_combination_count(iter(family_sets), variants), 2)
        rows = list(iter_variant_candidates(iter(family_sets), variants, length=3))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["variant_ids"]["main_a"], "rsi_7")
        self.assertEqual(rows[0]["mask"].tolist(), [True, False, False])
        self.assertEqual(rows[1]["variant_ids"]["main_a"], "rsi_14")
        self.assertEqual(rows[1]["mask"].tolist(), [False, True, False])

    def test_causal_age_is_applied_per_variant(self):
        variants = {
            "rsi": {
                "rsi_7": np.array([True, False, False, False]),
                "rsi_14": np.array([False, False, True, False]),
            }
        }
        aged = apply_causal_age(variants, 1)
        self.assertEqual(aged["rsi"]["rsi_7"].tolist(), [True, True, False, False])
        self.assertEqual(aged["rsi"]["rsi_14"].tolist(), [False, False, True, True])


    def test_exact_pruning_accounts_for_every_descendant(self):
        variants = {
            "main_a": {
                "a1": np.array([True, False]),
                "a2": np.array([False, True]),
            },
            "main_b": {
                "b1": np.array([True, False]),
                "b2": np.array([False, True]),
            },
            "helper": {"h1": np.array([True, True])},
        }
        family_sets = [(("main_a", "main_b"), ("helper",))]
        rows = list(iter_variant_search(
            iter(family_sets), variants, length=2,
            train_mask=np.array([True, False]),
            validation_mask=np.array([False, True]),
            min_events=1,
        ))
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(row["kind"] == "PRUNED_BRANCH" for row in rows))
        self.assertEqual(sum(row["pruned_descendant_count"] for row in rows), 4)
        self.assertEqual(
            sum(row["pruned_descendant_count"] for row in rows),
            variant_combination_count(iter(family_sets), variants),
        )

    def test_legacy_combiner_requires_explicit_variant_selection(self):
        idx = pd.RangeIndex(3)
        events = {
            "rsi_7": {"BUY": pd.Series([True, False, False], index=idx),
                      "SELL": pd.Series([False, False, False], index=idx)},
            "rsi_14": {"BUY": pd.Series([False, True, False], index=idx),
                       "SELL": pd.Series([False, False, False], index=idx)},
            "ema_cross_9_21": {"BUY": pd.Series([True, True, False], index=idx),
                               "SELL": pd.Series([False, False, True], index=idx)},
        }
        with self.assertRaises(ValueError):
            combine_family_events(events, ("rsi",), ("ema",), family_for_event, "BUY", 0)
        mask = combine_family_events(
            events, ("rsi",), ("ema",), family_for_event, "BUY", 0,
            variant_selection={"rsi": "rsi_7", "ema": "ema_cross_9_21"},
        )
        self.assertEqual(mask.tolist(), [True, False, False])


if __name__ == "__main__":
    unittest.main()
