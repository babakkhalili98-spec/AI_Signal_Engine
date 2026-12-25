"""Deterministic duplicate/conflict detection for research-DNA candidates.

Only exact research scope matches are compared. This is a review gate, not an
automatic selector: no existing DNA record is overwritten or deactivated.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SCOPE_FIELDS = ("symbol", "timeframe", "direction", "tool")


def scope_key(scope: dict[str, Any]) -> tuple:
    return tuple(str(scope.get(key, "")).strip().upper() if key in {"symbol", "direction"}
                 else str(scope.get(key, "")).strip().lower() for key in SCOPE_FIELDS)


def _oos_mean(record: dict[str, Any]) -> float | None:
    try:
        value = record["metrics"]["oos"]["mean_forward_return"]
        return float(value) if value is not None else None
    except (KeyError, TypeError, ValueError):
        return None


def compare_candidate(candidate: dict[str, Any], evidence_dir: str | Path) -> list[dict]:
    """Return exact-scope duplicates/conflicts against already admitted evidence."""
    root = Path(evidence_dir)
    if not root.exists():
        return []
    candidate_key = scope_key(candidate.get("scope") or {})
    candidate_mean = _oos_mean(candidate)
    matches = []
    for path in sorted(root.glob("*.json")):
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if existing.get("record_type") != "APPROVED_RESEARCH_DNA_EVIDENCE":
            continue
        if existing.get("dna_status") == "SUPERSEDED":
            continue
        if scope_key(existing.get("scope") or {}) != candidate_key:
            continue
        existing_mean = _oos_mean(existing)
        if candidate_mean is None or existing_mean is None or candidate_mean == 0 or existing_mean == 0:
            status = "DUPLICATE_SCOPE_REQUIRES_COMPARISON"
        elif (candidate_mean > 0) != (existing_mean > 0):
            status = "CONFLICTING_EVIDENCE"
        elif str((candidate.get("scope") or {}).get("horizon_bars")) != str((existing.get("scope") or {}).get("horizon_bars")):
            status = "RELATED_SCOPE_DIFFERENT_HORIZON"
        else:
            status = "DUPLICATE_SCOPE_SAME_DIRECTION"
        matches.append({
            "status": status,
            "existing_proposal_id": existing.get("proposal_id", path.stem),
            "existing_oos_mean_forward_return": existing_mean,
            "candidate_oos_mean_forward_return": candidate_mean,
            "scope": candidate.get("scope"),
        })
    return matches


def annotate_candidates(candidates: list[dict], evidence_dir: str | Path) -> dict:
    report = []
    for candidate in candidates:
        matches = compare_candidate(candidate, evidence_dir)
        if matches:
            candidate["dna_match_status"] = "REVIEW_REQUIRED"
            candidate["dna_matches"] = matches
            report.extend([{"proposal_id": candidate.get("proposal_id"), **match} for match in matches])
        else:
            candidate["dna_match_status"] = "NO_EXACT_SCOPE_MATCH"
    return {
        "checked_candidates": len(candidates),
        "matched_candidates": sum(bool(c.get("dna_matches")) for c in candidates),
        "matches": report,
        "policy": "No automatic overwrite, selection, or production activation.",
    }
