import unittest
from RnD.research_catalog import (
    MAIN_FAMILIES, HELPER_FAMILIES, CURRENT_MAIN_SIZES,
    EVENT_PREFIX_TO_FAMILY, family_for_event,
)

class ResearchCatalogTests(unittest.TestCase):
    def test_complete_family_catalogue(self):
        self.assertEqual(len(MAIN_FAMILIES), 15)
        self.assertEqual(len(HELPER_FAMILIES), 9)
        self.assertEqual(CURRENT_MAIN_SIZES, (4, 5, 6, 7, 8))
        self.assertEqual(len(set(MAIN_FAMILIES)), len(MAIN_FAMILIES))
        self.assertEqual(len(set(HELPER_FAMILIES)), len(HELPER_FAMILIES))
        self.assertFalse(set(MAIN_FAMILIES) & set(HELPER_FAMILIES))

    def test_every_main_family_has_event_routing(self):
        routed = set(EVENT_PREFIX_TO_FAMILY.values())
        self.assertTrue(set(MAIN_FAMILIES).issubset(routed))
        for prefix, family in EVENT_PREFIX_TO_FAMILY.items():
            self.assertEqual(family_for_event(prefix + "sample"), family)

if __name__ == "__main__":
    unittest.main()
