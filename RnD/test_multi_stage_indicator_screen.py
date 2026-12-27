import unittest

from RnD.multi_stage_indicator_screen import eligible, rank_key


class SelectionProtocolTests(unittest.TestCase):
    def metrics(self, train_samples=40, validation_samples=0,
                train_median=0.01, validation_median=-0.01):
        return {
            "train": {"samples": train_samples, "median_forward_return": train_median},
            "validation": {"samples": validation_samples, "median_forward_return": validation_median},
        }

    def test_intermediate_stages_do_not_gate_on_validation(self):
        self.assertTrue(eligible(self.metrics(validation_samples=0), 3))
        self.assertTrue(eligible(self.metrics(validation_samples=0), 7))

    def test_final_stage_requires_validation_minimum(self):
        self.assertFalse(eligible(self.metrics(validation_samples=29), 8))
        self.assertTrue(eligible(self.metrics(validation_samples=30), 8))

    def test_validation_is_used_only_for_final_ranking(self):
        row_a = {"metrics": self.metrics(train_median=0.02, validation_median=-0.02)}
        row_b = {"metrics": self.metrics(train_median=0.01, validation_median=0.03)}
        self.assertGreater(rank_key(row_a, 7), rank_key(row_b, 7))
        self.assertLess(rank_key(row_a, 8), rank_key(row_b, 8))


if __name__ == "__main__":
    unittest.main()
