import unittest
from RnD.research_risk_policy import (structural_exit, size_position,
    MARGIN_FRACTIONS, MAX_STOP_DISTANCE, LEVERAGES, INITIAL_EQUITY)

class ResearchRiskPolicyTests(unittest.TestCase):
    def test_grid(self):
        self.assertEqual(INITIAL_EQUITY, 100000)
        self.assertEqual(MARGIN_FRACTIONS, (.02, .03, .04, .05, .06, .07))
        self.assertEqual(MAX_STOP_DISTANCE, .02)
        self.assertEqual(LEVERAGES, tuple(range(4, 11)))

    def test_structure(self):
        self.assertEqual(structural_exit("BUY", 100, 99, 102)["rr"], 2)
        self.assertEqual(structural_exit("SELL", 100, 98, 101)["rr"], 2)
        self.assertIsNone(structural_exit("BUY", 100, 90, 120))
        self.assertIsNone(structural_exit("SELL", 100, 95, 110))
        self.assertIsNone(structural_exit("BUY", 100, 99, 100.5))

    def test_margin(self):
        p = size_position(100000, 100, 99, .07, 10)
        self.assertAlmostEqual(p["margin"], 7000)
        self.assertAlmostEqual(p["notional"], 70000)
        self.assertAlmostEqual(p["planned_risk"], 700)
        with self.assertRaises(ValueError):
            size_position(100000, 100, 97, .02, 4)
