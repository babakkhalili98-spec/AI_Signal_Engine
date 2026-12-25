import json
import os
import tempfile
import unittest
from pathlib import Path

from RnD.dna_approval_intake import main


class DNAApprovalIntakeTests(unittest.TestCase):
    def test_only_explicitly_approved_current_candidate_enters_research_dna(self):
        old = os.getcwd()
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
        old = os.getcwd()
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
            try:
                os.chdir(temp)
                main()
            finally:
                os.chdir(old)
            evidence_dir = root / "data/research/dna_evidence"
            self.assertFalse(evidence_dir.exists() and list(evidence_dir.glob("*.json")))


if __name__ == "__main__":
    unittest.main()



def test_replacement_approval_supersedes_old_evidence_without_deleting_it(tmp_path, monkeypatch):
    import json
    from RnD.dna_approval_intake import main

    root = tmp_path / "data" / "research"
    approvals = root / "dna_approvals"
    evidence = root / "dna_evidence"
    summary = root / "candle_baseline"
    approvals.mkdir(parents=True)
    evidence.mkdir(parents=True)
    summary.mkdir(parents=True)
    old = {
        "record_type": "APPROVED_RESEARCH_DNA_EVIDENCE", "proposal_id": "old",
        "dna_status": "ACTIVE",
        "scope": {"symbol": "BTCUSDT", "timeframe": "1h", "direction": "BUY",
                  "tool": "ema", "horizon_bars": 3},
        "metrics": {"oos": {"mean_forward_return": -0.01}},
    }
    (evidence / "old.json").write_text(json.dumps(old))
    candidate = {
        "proposal_id": "new",
        "scope": old["scope"],
        "metrics": {"oos": {"mean_forward_return": 0.02}},
    }
    (summary / "latest_summary.json").write_text(json.dumps({
        "run_id": "test", "review_candidates": [candidate]
    }))
    (approvals / "new.json").write_text(json.dumps({
        "proposal_id": "new", "decision": "REPLACE_RESEARCH_DNA",
        "supersedes_proposal_id": "old", "approved_by": "owner",
        "approved_at": "2026-12-26T00:00:00Z",
    }))
    monkeypatch.chdir(tmp_path)
    main()
    old_after = json.loads((evidence / "old.json").read_text())
    new_after = json.loads((evidence / "new.json").read_text())
    assert old_after["dna_status"] == "SUPERSEDED"
    assert old_after["superseded_by"] == "new"
    assert new_after["dna_status"] == "ACTIVE"
