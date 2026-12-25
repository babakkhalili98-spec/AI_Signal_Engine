import json
from pathlib import Path

from RnD.dna_conflict_checker import compare_candidate


def _record(proposal_id, mean):
    return {
        "record_type": "APPROVED_RESEARCH_DNA_EVIDENCE",
        "proposal_id": proposal_id,
        "scope": {"symbol": "BTCUSDT", "timeframe": "1h", "direction": "BUY",
                  "tool": "ema_cross_fast_5_slow_20", "horizon_bars": 3},
        "metrics": {"oos": {"mean_forward_return": mean}},
    }


def test_same_scope_same_direction_is_reported_as_duplicate(tmp_path):
    (tmp_path / "old.json").write_text(json.dumps(_record("old", 0.02)))
    result = compare_candidate(_record("new", 0.01), tmp_path)
    assert result[0]["status"] == "DUPLICATE_SCOPE_SAME_DIRECTION"


def test_same_scope_opposite_directional_evidence_is_conflict(tmp_path):
    (tmp_path / "old.json").write_text(json.dumps(_record("old", -0.02)))
    result = compare_candidate(_record("new", 0.01), tmp_path)
    assert result[0]["status"] == "CONFLICTING_EVIDENCE"


def test_different_scope_is_not_flagged(tmp_path):
    (tmp_path / "old.json").write_text(json.dumps(_record("old", 0.02)))
    candidate = _record("new", -0.01)
    candidate["scope"]["timeframe"] = "4h"
    assert compare_candidate(candidate, tmp_path) == []



def test_same_topic_different_horizon_is_reported_for_human_review(tmp_path):
    (tmp_path / "old.json").write_text(json.dumps(_record("old", 0.02)))
    candidate = _record("new", 0.01)
    candidate["scope"]["horizon_bars"] = 6
    result = compare_candidate(candidate, tmp_path)
    assert result[0]["status"] == "RELATED_SCOPE_DIFFERENT_HORIZON"
