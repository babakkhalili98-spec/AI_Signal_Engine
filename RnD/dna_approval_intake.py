"""Import individually approved R&D candidates into research-only DNA evidence.

This module never writes operational DNA, production scores, or trading settings.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from RnD.dna_conflict_checker import compare_candidate


def main() -> None:
    root = Path("data/research")
    summary_path = root / "candle_baseline" / "latest_summary.json"
    approvals_dir = root / "dna_approvals"
    evidence_dir = root / "dna_evidence"
    if not approvals_dir.exists():
        print("No DNA approvals submitted; nothing to import.")
        return
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    candidates = {
        row["proposal_id"]: row
        for row in summary.get("review_candidates", [])
        if isinstance(row, dict) and row.get("proposal_id")
    }
    evidence_dir.mkdir(parents=True, exist_ok=True)
    imported = []
    stale = []
    for approval_path in sorted(approvals_dir.glob("*.json")):
        approval = json.loads(approval_path.read_text(encoding="utf-8"))
        proposal_id = str(approval.get("proposal_id", ""))
        decision = approval.get("decision")
        if decision not in {"APPROVE_RESEARCH_DNA", "REPLACE_RESEARCH_DNA"}:
            continue
        if approval_path.stem != proposal_id or proposal_id not in candidates:
            stale.append(approval_path.name)
            print(f"STALE_APPROVAL_SKIPPED: {approval_path.name}")
            continue
        candidate = candidates[proposal_id]
        matches = compare_candidate(candidate, evidence_dir)
        if decision == "APPROVE_RESEARCH_DNA" and matches:
            print(json.dumps({"DNA_MATCH_REQUIRES_REVIEW": proposal_id, "matches": matches}, indent=2))
            continue
        if decision == "REPLACE_RESEARCH_DNA":
            supersedes_id = str(approval.get("supersedes_proposal_id", ""))
            matched_ids = {str(item.get("existing_proposal_id")) for item in matches}
            if not supersedes_id or supersedes_id not in matched_ids:
                print(json.dumps({"DNA_REPLACEMENT_REJECTED": proposal_id,
                                  "reason": "The specified existing proposal is not an active match.",
                                  "matches": matches}, indent=2))
                continue
            old_path = evidence_dir / f"{supersedes_id}.json"
            old_record = json.loads(old_path.read_text(encoding="utf-8"))
            old_record["dna_status"] = "SUPERSEDED"
            old_record["superseded_by"] = proposal_id
            old_record["superseded_at"] = datetime.now(timezone.utc).isoformat()
            old_path.write_text(json.dumps(old_record, indent=2, allow_nan=False), encoding="utf-8")
        destination = evidence_dir / f"{proposal_id}.json"
        record = {
            "schema_version": 1,
            "record_type": "APPROVED_RESEARCH_DNA_EVIDENCE",
            "proposal_id": proposal_id,
            "dna_status": "ACTIVE",
            "supersedes_proposal_id": approval.get("supersedes_proposal_id") if decision == "REPLACE_RESEARCH_DNA" else None,
            "approved_by": approval.get("approved_by", "owner"),
            "approved_at": approval.get("approved_at"),
            "imported_at": datetime.now(timezone.utc).isoformat(),
            "source_run_id": summary.get("run_id"),
            "scope": candidate["scope"],
            "metrics": candidate["metrics"],
            "limitations": [
                "Descriptive forward-return evaluation; not a full execution backtest.",
                "Approval authorizes research-DNA evidence storage only.",
                "This record must not alter operational DNA, production scores, or orders.",
                "Further robustness, regime, costs, and independent OOS checks may still be required.",
            ],
            "production_activation": "PROHIBITED_WITHOUT_SEPARATE_EXPLICIT_APPROVAL",
        }
        if destination.exists():
            existing = json.loads(destination.read_text(encoding="utf-8"))
            if existing.get("proposal_id") != proposal_id:
                raise RuntimeError(f"Evidence path collision: {destination}")
            continue
        destination.write_text(
            json.dumps(record, indent=2, allow_nan=False), encoding="utf-8"
        )
        imported.append(proposal_id)
    print(json.dumps({"research_dna_imported": imported, "count": len(imported), "stale_approvals_skipped": stale}, indent=2))


if __name__ == "__main__":
    main()
