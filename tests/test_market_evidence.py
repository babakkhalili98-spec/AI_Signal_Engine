import unittest
from dataclasses import replace
from RnD.market_evidence import Evidence, rejection_reason, evidence_gate


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.e = Evidence("exchange", 100, 105, 12.0, True, True)

    def test_available(self):
        self.assertIsNone(rejection_reason(self.e, 110, 10))

    def test_future_and_stale(self):
        self.assertEqual(rejection_reason(self.e, 104, 10), "NOT_YET_AVAILABLE")
        self.assertEqual(rejection_reason(self.e, 111, 10), "STALE")

    def test_quarantine(self):
        for changes, reason in [
            ({"verified": False}, "UNVERIFIED_SOURCE"),
            ({"complete": False}, "INCOMPLETE"),
            ({"conflict": True}, "UNRESOLVED_CONFLICT"),
            ({"value": float("nan")}, "NONFINITE"),
            ({"available_at": 99}, "INVALID_TIMESTAMPS"),
        ]:
            item = replace(self.e, **changes)
            result = evidence_gate([item], 110, 10)
            self.assertEqual(result["status"], "INSUFFICIENT_EVIDENCE")
            self.assertEqual(result["quarantined"][0][1], reason)

    def test_no_automatic_signal(self):
        self.assertEqual(evidence_gate([self.e], 110, 10)["status"],
                         "REQUIRES_STRATEGY_VALIDATION")


if __name__ == "__main__":
    unittest.main()
