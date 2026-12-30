import unittest
from RnD.research_scope import research_variants, validate_registry
from RnD.combination_plan import MAIN, HELPERS, SIZES, combination_count

class ResearchScopeTests(unittest.TestCase):
    def test_sizes(self):
        self.assertEqual(SIZES, tuple(range(1, 9)))
        self.assertGreater(combination_count(sizes=(8,), helper_sizes=(0,)), 0)

    def test_single_helpers(self):
        rows = list(research_variants(main_sizes=(1,), helper_sizes=(0,)))
        self.assertEqual(len(rows), len(MAIN) + len(HELPERS))
        self.assertEqual({h[0] for m, h in rows if not m}, set(HELPERS))

    def test_registry_fails_closed(self):
        with self.assertRaises(ValueError):
            validate_registry({})
        self.assertTrue(validate_registry(dict.fromkeys(MAIN + HELPERS)))

if __name__ == "__main__":
    unittest.main()
