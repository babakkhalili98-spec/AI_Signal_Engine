"""Fixed-age follow-up review for published signals, not strategy hypotheses."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

SIGNAL_EVALUATION_HORIZONS = {
    "one_week": {"days": 7, "label_fa": "یک‌هفته‌ای"},
    "one_month": {"days": 30, "label_fa": "یک‌ماهه"},
    "three_months": {"days": 90, "label_fa": "سه‌ماهه"},
    "one_year": {"days": 365, "label_fa": "یک‌ساله"},
}


def _dt(value):
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed


def _r(direction, entry, stop, exit_price):
    risk = abs(float(entry) - float(stop))
    if risk <= 0:
        return 0.0
    move = float(exit_price) - float(entry) if direction == "BUY" else float(entry) - float(exit_price)
    return move / risk


def evaluate_signal_horizons(signals, *, as_of=None):
    """Review published signals at +7/+30/+90/+365 days, using only data by deadline."""
    now = _dt(as_of or datetime.now(timezone.utc).isoformat())
    reviewed = []
    for signal in signals:
        issued = _dt(signal["created_at"])
        targets = json.loads(signal["targets_json"]) if isinstance(signal.get("targets_json"), str) else signal.get("targets", [])
        events = signal.get("events", [])
        observations = signal.get("observations", [])
        for key, spec in SIGNAL_EVALUATION_HORIZONS.items():
            deadline = issued + timedelta(days=spec["days"])
            if deadline > now:
                continue
            eligible = [e for e in events if _dt(e["occurred_at"]) <= deadline]
            eligible.sort(key=lambda e: _dt(e["occurred_at"]))
            hits, terminal = {}, None
            for event in eligible:
                details = json.loads(event["details_json"]) if isinstance(event.get("details_json"), str) else event.get("details", {})
                if event["event_type"] == "TAKE_PROFIT":
                    hits[details.get("target_name")] = details.get("target_price")
                elif event["event_type"] in {"STOP_LOSS", "TREND_REVERSAL_EXIT", "TARGETS_COMPLETED"} and terminal is None:
                    terminal = (event, details)
            hit_alloc, partial_r = 0.0, 0.0
            for target in targets:
                if target["name"] in hits:
                    allocation = float(target["allocation_percent"])
                    hit_alloc += allocation
                    partial_r += allocation / 100.0 * _r(
                        signal["direction"], signal["entry"], signal["stop_loss"], hits[target["name"]]
                    )
            remaining = max(0.0, 100.0 - hit_alloc)
            observation_candidates = [o for o in observations if _dt(o["observed_at"]) <= deadline]
            last_observation = max(observation_candidates, key=lambda o: _dt(o["observed_at"])) if observation_candidates else None
            if terminal:
                event, details = terminal
                if event["event_type"] == "STOP_LOSS":
                    total_r, status = partial_r - remaining / 100.0, "STOPPED"
                elif event["event_type"] == "TREND_REVERSAL_EXIT":
                    total_r, status = float(details["realized_r_multiple"]), "MANUAL_EXIT"
                else:
                    total_r, status = partial_r, "TARGETS_COMPLETED"
                realized_r, unrealized_r = total_r, 0.0
                outcome_time = event["occurred_at"]
            else:
                status, realized_r = "OPEN_AT_HORIZON", partial_r
                mark_price = float(last_observation["price"]) if last_observation else None
                unrealized_r = (
                    remaining / 100.0 * _r(signal["direction"], signal["entry"], signal["stop_loss"], mark_price)
                    if mark_price is not None else None
                )
                total_r = partial_r + unrealized_r if unrealized_r is not None else None
                outcome_time = last_observation["observed_at"] if last_observation else None
            reviewed.append({
                "signal_id": signal["signal_id"], "symbol": signal["symbol"],
                "market": signal.get("market"), "direction": signal["direction"],
                "timeframe": signal.get("timeframe"), "issued_at": signal["created_at"],
                "horizon": key, "horizon_deadline": deadline.isoformat(),
                "status_at_horizon": status, "hit_targets": list(hits),
                "stop_hit": status == "STOPPED", "realized_r_multiple": realized_r,
                "unrealized_r_multiple": unrealized_r, "total_r_multiple": total_r,
                "mark_price": float(last_observation["price"]) if last_observation else None,
                "last_observation_at": last_observation["observed_at"] if last_observation else None,
                "outcome_time": outcome_time,
                "quality_score": _score(signal.get("evidence_json") or signal.get("evidence")),
                "risk_amount_usd": _risk_amount(signal.get("evidence_json") or signal.get("evidence")),
            })
    return reviewed


def _risk_amount(raw):
    if not raw:
        return None
    data = json.loads(raw) if isinstance(raw, str) else raw
    sizing = (data.get("position_sizing") or data.get("risk_snapshot") or {}) if isinstance(data, dict) else {}
    value = sizing.get("risk_amount_usd") if isinstance(sizing, dict) else None
    try:
        return float(value) if value is not None and float(value) > 0 else None
    except (TypeError, ValueError):
        return None


def _score(raw):
    if not raw:
        return None
    data = json.loads(raw) if isinstance(raw, str) else raw
    score = data.get("score_snapshot") if isinstance(data, dict) else None
    if isinstance(score, dict):
        score = score.get("total", score.get("score"))
    try:
        return float(score)
    except (TypeError, ValueError):
        return None


def summarize_horizon_performance(reviews, *, initial_capital=1000.0):
    """Separate realized closed-signal win rate from open mark-to-market portfolio value."""
    from core.journal_performance import capital_scenarios

    output = {}
    for horizon in SIGNAL_EVALUATION_HORIZONS:
        items = [x for x in reviews if x["horizon"] == horizon]
        measured = [x for x in items if x["total_r_multiple"] is not None]
        closed = [x for x in items if x["status_at_horizon"] != "OPEN_AT_HORIZON"]
        closed_wins = [x for x in closed if x["realized_r_multiple"] > 0]
        closed_losses = [x for x in closed if x["realized_r_multiple"] < 0]
        positive_total = [x for x in measured if x["total_r_multiple"] > 0]
        negative_total = [x for x in measured if x["total_r_multiple"] < 0]
        capital_input = [
            {"signal_id": x["signal_id"], "realized_r_multiple": x["total_r_multiple"],
             "risk_amount_usd": x.get("risk_amount_usd"), "updated_at": x["issued_at"]}
            for x in measured
        ]
        output[horizon] = {
            "signals_due": len(items), "measured": len(measured),
            "still_open_at_horizon": sum(x["status_at_horizon"] == "OPEN_AT_HORIZON" for x in items),
            "closed_by_horizon": len(closed),
            "closed_winners": len(closed_wins), "closed_losers": len(closed_losses),
            "closed_breakeven": len(closed) - len(closed_wins) - len(closed_losses),
            "closed_win_rate_percent": 100.0 * len(closed_wins) / len(closed) if closed else None,
            "positive_total_r_including_open_marks": len(positive_total),
            "negative_total_r_including_open_marks": len(negative_total),
            "net_r_including_open_mark_to_market": sum(x["total_r_multiple"] for x in measured),
            "capital_scenarios": capital_scenarios(capital_input, initial_capital=initial_capital),
            "capital_scenario_includes_open_mark_to_market": True,
        }
    return output
