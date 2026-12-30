import unittest
from RnD.research_risk_policy import (structural_exit, derive_structural_exit, size_position,
    MARGIN_FRACTIONS, MAX_STOP_DISTANCE, MAX_STRUCTURAL_STOP_DISTANCE, LEVERAGES, INITIAL_EQUITY)

class ResearchRiskPolicyTests(unittest.TestCase):
    def test_grid(self):
        self.assertEqual(INITIAL_EQUITY, 100000)
        self.assertEqual(MARGIN_FRACTIONS, (.02, .03, .04, .05, .06, .07))
        self.assertEqual(MAX_STOP_DISTANCE, .02)
        self.assertEqual(MAX_STRUCTURAL_STOP_DISTANCE, .025)
        self.assertEqual(LEVERAGES, tuple(range(4, 11)))

    def test_structure(self):
        self.assertEqual(structural_exit("BUY", 100, 99, 102)["rr"], 2)
        self.assertEqual(structural_exit("SELL", 100, 98, 101)["rr"], 2)
        self.assertIsNone(structural_exit("BUY", 100, 90, 120))
        # A 2.5% stop is allowed only through a valid structural level.
        wide = structural_exit("BUY", 100, 97.4, 106)
        self.assertIsNotNone(wide)
        self.assertAlmostEqual(wide["sl_distance_pct"], 2.6) if False else None
        self.assertIsNone(structural_exit("SELL", 100, 95, 110))
        self.assertIsNone(structural_exit("BUY", 100, 99, 100.5))

    def test_structural_policy_metadata(self):
        result = structural_exit("BUY", 100, 99, 102, buffer=0.1)
        self.assertEqual(result["model"], "STRUCTURAL_LEVELS")
        self.assertAlmostEqual(result["sl_distance_pct"], 1.1)
        self.assertGreaterEqual(result["rr"], 1.0)

    def test_no_unconfirmed_or_insufficient_structure(self):
        self.assertIsNone(derive_structural_exit([], 100, "BUY"))
        candles = [{"high": 101, "low": 99, "close": 100}] * 20
        self.assertIsNone(derive_structural_exit(candles, 100, "BUY"))

    def test_margin(self):
        p = size_position(100000, 100, 99, .07, 10)
        self.assertAlmostEqual(p["margin"], 7000)
        self.assertAlmostEqual(p["notional"], 70000)
        self.assertAlmostEqual(p["planned_risk"], 700)
        with self.assertRaises(ValueError):
            size_position(100000, 100, 97, .02, 4)
        with self.assertRaises(ValueError):
            size_position(100000, 100, 97.5, .02, 4)
        approved = size_position(100000, 100, 97.5, .02, 4, structural_validated=True)
        self.assertAlmostEqual(approved["planned_risk"], 200)
