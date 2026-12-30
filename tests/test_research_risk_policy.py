import unittest
from RnD.research_risk_policy import structural_exit, size_position, RISK_FRACTIONS, LEVERAGES, INITIAL_EQUITY


class ResearchRiskPolicyTests(unittest.TestCase):
    def test_grid(self):
        self.assertEqual(INITIAL_EQUITY, 100000)
        self.assertEqual(max(RISK_FRACTIONS), .02)
        self.assertEqual(LEVERAGES, tuple(range(4, 11)))

    def test_structure(self):
        self.assertEqual(structural_exit("BUY", 100, 95, 110)["rr"], 2)
        self.assertEqual(structural_exit("SELL", 100, 90, 105)["rr"], 2)
        self.assertIsNone(structural_exit("BUY", 100, 90, 105))
        self.assertIsNone(structural_exit("SELL", 100, 95, 110))

    def test_margin_cap(self):
        p = size_position(100000, 100, 99.99, .02, 4)
        self.assertLessEqual(p["margin"], 100000)
        self.assertLessEqual(p["planned_risk"], 2000)
