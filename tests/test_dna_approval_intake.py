import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from RnD.dna_approval_intake import main


class DNAApprovalIntakeTests(unittest.TestCase):
    def test_only_explicitly_approved_current_candidate_enters_research_dna(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            baseline = root / "data/research/candle_baseline"
            approvals = root / "data/research/dna_approvals"
            baseline.mkdir(parents=True)
            approvals.mkdir(parents=True)
            candidate = {
                "proposal_id": "0123456789abcdef",
                "scope": {"symbol": "BTCUSDT", "timeframe": "1h"},
                "metrics": {"train": {"samples": 50}, "validation": {"samples": 40},
                            "oos": {"samples": 35}},
            }
            (baseline / "latest_summary.json").write_text(json.dumps({
                "run_id": "test-run", "review_candidates": [candidate]
            }))
            (approvals / "0123456789abcdef.json").write_text(json.dumps({
                "proposal_id": "0123456789abcdef",
                "decision": "APPROVE_RESEARCH_DNA",
                "approved_by": "bale:authorized_owner",
                "approved_at": "2026-12-26T00:00:00Z",
            }))
            with patch("os.getcwd", return_value=temp):
                old = os.getcwd()
                try:
                    os.chdir(temp)
                    main()
                finally:
                    os.chdir(old)
            evidence = root / "data/research/dna_evidence/0123456789abcdef.json"
            record = json.loads(evidence.read_text())
            self.assertEqual(record["record_type"], "APPROVED_RESEARCH_DNA_EVIDENCE")
            self.assertEqual(record["production_activation"],
                             "PROHIBITED_WITHOUT_SEPARATE_EXPLICIT_APPROVAL")

    def test_stale_approval_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            baseline = root / "data/research/candle_baseline"
            approvals = root / "data/research/dna_approvals"
            baseline.mkdir(parents=True)
            approvals.mkdir(parents=True)
            (baseline / "latest_summary.json").write_text(json.dumps({
                "run_id": "new-run", "review_candidates": []
            }))
            (approvals / "0123456789abcdef.json").write_text(json.dumps({
                "proposal_id": "0123456789abcdef",
                "decision": "APPROVE_RESEARCH_DNA",
            }))
            old = os.getcwd()
            try:
                os.chdir(temp)
                with self.assertRaises(RuntimeError):
                    main()
            finally:
                os.chdir(old)


if __name__ == "__main__":
    unittest.main()
