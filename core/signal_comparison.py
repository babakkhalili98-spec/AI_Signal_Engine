"""Evidence-first comparison of two historical/published signal snapshots.

This module reports observed field differences only. It deliberately does not
infer causal explanations or treat analytical scores as win probabilities.
"""
from __future__ import annotations

from typing import Any


_FIELDS = (
    "market", "symbol", "timeframe", "direction", "market_regime",
    "volatility_regime", "trend_regime", "entry", "stop_loss", "tp1",
    "tp2", "tp3", "score", "score_model_version", "created_at",
    "outcome", "realized_r_multiple",
)


def _normal(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _normal(v) for k, v in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [_normal(v) for v in value]
    return value


def compare_signal_snapshots(left: dict, right: dict) -> dict:
    """Compare two signal records and keep facts distinct from hypotheses."""
    if not isinstance(left, dict) or not isinstance(right, dict):
        raise TypeError("Both signal snapshots must be dictionaries")
    left_id = left.get("signal_id")
    right_id = right.get("signal_id")
    facts = []
    for field in _FIELDS:
        a, b = _normal(left.get(field)), _normal(right.get(field))
        if a != b:
            facts.append({
                "field": field,
                "left_value": a,
                "right_value": b,
                "evidence_type": "observed_snapshot_difference",
            })

    def evidence_names(item):
        evidence = item.get("evidence") or {}
        names = set()
        for key in ("supporting_evidence", "unconfirmed_evidence", "opposing_evidence"):
            entries = evidence.get(key, [])
            if isinstance(entries, list):
                for entry in entries:
                    if isinstance(entry, dict):
                        name = entry.get("tool") or entry.get("label") or entry.get("name")
                        if name:
                            names.add(str(name))
        indicators = item.get("indicators_used") or []
        if isinstance(indicators, list):
            names.update(str(value) for value in indicators)
        return names

    left_tools, right_tools = evidence_names(left), evidence_names(right)
    tool_diff = {
        "only_left": sorted(left_tools - right_tools),
        "only_right": sorted(right_tools - left_tools),
        "shared": sorted(left_tools & right_tools),
    }
    if any(tool_diff.values()):
        facts.append({
            "field": "analytical_tools_and_evidence",
            **tool_diff,
            "evidence_type": "observed_snapshot_difference",
        })

    hypotheses = []
    if left.get("outcome") != right.get("outcome"):
        hypotheses.append({
            "question": "Did differences in market regime, entry/stop geometry, or analytical evidence contribute to the different outcomes?",
            "status": "UNTESTED_HYPOTHESIS",
            "required_test": "Matched chronological cohort with controls for symbol, timeframe, volatility and signal overlap.",
        })
    if left.get("score") != right.get("score"):
        hypotheses.append({
            "question": "Does the score difference explain any outcome difference?",
            "status": "UNTESTED_HYPOTHESIS",
            "required_test": "Out-of-sample calibration and incremental predictive-value test; score is not win probability.",
        })
    return {
        "schema_version": "1.0",
        "comparison_type": "descriptive_not_causal",
        "signals": {"left": left_id, "right": right_id},
        "observed_differences": facts,
        "hypotheses_for_research_only": hypotheses,
        "limitations": [
            "Snapshot differences are descriptive and do not establish causality.",
            "Missing fields remain null; null is not interpreted as zero.",
            "Outcome comparisons require matched samples and chronological out-of-sample validation.",
            "Analytical score is not a calibrated probability of winning.",
        ],
    }
