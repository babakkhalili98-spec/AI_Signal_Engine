import unittest

from RnD.research_test_scope import (
    ALL_MAIN_FAMILY_SIZES,
    CURRENT_TEST_MAIN_FAMILY_SIZES,
    HELPER_FAMILY_SIZES,
    validate_main_family_sizes,
    validate_helper_family_sizes,
)


class ResearchTestScopeTests(unittest.TestCase):
    def test_full_catalogue_retains_one_through_eight(self):
        self.assertEqual(ALL_MAIN_FAMILY_SIZES, (1, 2, 3, 4, 5, 6, 7, 8))

    def test_current_experiment_is_four_through_seven(self):
        self.assertEqual(CURRENT_TEST_MAIN_FAMILY_SIZES, (4, 5, 6, 7))
        self.assertTrue(set(CURRENT_TEST_MAIN_FAMILY_SIZES) < set(ALL_MAIN_FAMILY_SIZES))

    def test_helpers_allow_zero_through_five(self):
        self.assertEqual(HELPER_FAMILY_SIZES, (0, 1, 2, 3, 4, 5))
        self.assertEqual(validate_helper_family_sizes(HELPER_FAMILY_SIZES), HELPER_FAMILY_SIZES)

    def test_invalid_main_size_rejected(self):
        with self.assertRaises(ValueError):
            validate_main_family_sizes((0, 4))
        with self.assertRaises(ValueError):
            validate_main_family_sizes((4, 4))

    def test_invalid_helper_size_rejected(self):
        with self.assertRaises(ValueError):
            validate_helper_family_sizes((6,))


if __name__ == "__main__":
    unittest.main()
