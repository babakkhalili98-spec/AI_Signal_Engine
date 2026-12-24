"""Bridge resolved backtest/experiment observations into research-only DNA.

Research observations are stored separately from production DNA so unvalidated
backtests can accumulate evidence without changing live signal decisions.
"""
from __future__ import annotations

import re
from typing import Any

from .dna_engine import MarketDNA
from .research_database import ResearchDatabase


def _safe_key(value: Any) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value or "UNKNOWN")).strip("_")


def record_outcome_to_research_dna(
    outcome,
    database: ResearchDatabase,
) -> dict:
    """Persist one resolved SignalOutcome in an instrument/timeframe research DNA.

    Call only after the outcome window has closed. Each pattern is split by
    direction, regime, session, timeframe and available event context.
    """
    if getattr(outcome, "final_return_percent", None) is None and (
        getattr(outcome, "final_outcome", "unknown") in {"", "unknown", "pending"}
    ):
        return {"stored": False, "reason": "outcome_not_resolved"}

    market = _safe_key(getattr(outcome, "market", "UNKNOWN")).upper()
    symbol = _safe_key(getattr(outcome, "symbol", "UNKNOWN")).upper()
    timeframe = _safe_key(getattr(outcome, "timeframe", "UNKNOWN")).lower()
    asset_class = str(getattr(outcome, "asset_class", "") or "UNKNOWN")
    finding_id = f"{market}_{symbol}_{timeframe}"
    existing = database.load_research_finding("dna_research", finding_id)
    dna = MarketDNA.from_dict(existing) if existing else MarketDNA(
        market=market, symbol=symbol, timeframe=timeframe, asset_class=asset_class
    )

    raw_outcome = str(getattr(outcome, "final_outcome", "unknown") or "unknown").lower()
    if raw_outcome in {"success", "win", "target", "tp", "profitable"}:
        normalized = "success"
    elif raw_outcome in {"failure", "loss", "stop_loss", "sl", "unprofitable"}:
        normalized = "failure"
    else:
        normalized = "neutral"

    market_context = dict(getattr(outcome, "market_context", {}) or {})
    context = {
        "direction": outcome.normalized_direction(),
        "timeframe": timeframe,
        "regime": str(getattr(outcome, "regime", "UNKNOWN") or "UNKNOWN"),
        "session": market_context.get("session", "UNKNOWN"),
        "hour_utc": market_context.get("hour_utc", "UNKNOWN"),
        "volatility_regime": market_context.get("volatility_regime", "UNKNOWN"),
        "event_window": market_context.get("event_window", "UNKNOWN"),
        "data_source": market_context.get("data_source", "UNKNOWN"),
    }
    favorable = abs(float(getattr(outcome, "max_favorable_excursion", 0.0) or 0.0))
    adverse = abs(float(getattr(outcome, "max_adverse_excursion", 0.0) or 0.0))
    final_move = float(getattr(outcome, "final_return_percent", 0.0) or 0.0)

    patterns = list(getattr(outcome, "patterns_detected", []) or [])
    for pattern in patterns:
        dna.update_pattern_reaction(
            str(pattern), "backtest_observation", normalized,
            favorable, final_move, context=context,
        )
    dna.update_general_stats(normalized, favorable, adverse, 0.0)
    database.save_research_finding("dna_research", finding_id, dna.to_dict())
    return {
        "stored": True,
        "profile": finding_id,
        "patterns_updated": patterns,
        "sample_size": dna.total_signals_observed,
        "research_only": True,
    }
