"""Weekly analytics for issued signals; never treats signals as executed trades."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timezone


RESOLVED_WINS = {"TP1_HIT", "TP2_HIT", "TP3_HIT"}
RESOLVED_LOSSES = {"STOP_LOSS_HIT"}
TERMINAL_OUTCOMES = RESOLVED_WINS | RESOLVED_LOSSES | {"EXPIRED", "CANCELLED"}


def _number(value):
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if result == result and abs(result) != float("inf") else None


def _payload(row):
    raw = row.get("analysis_json") or "{}"
    try:
        value = json.loads(raw) if isinstance(raw, str) else raw
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _movement_percent(row):
    entry = _number(row.get("entry"))
    exit_price = _number(row.get("outcome_price"))
    if not entry or not exit_price or entry <= 0:
        return None
    direction = str(row.get("direction", "")).upper()
    if direction == "BUY":
        return (exit_price - entry) / entry * 100.0
    if direction == "SELL":
        return (entry - exit_price) / entry * 100.0
    return None


def build_weekly_signal_summary(rows, start_date=None, end_date=None):
    """Summarize persisted signal outcomes, not account P&L or executed trades."""
    rows = [dict(row) for row in (rows or [])]
    if start_date:
        rows = [r for r in rows if str(r.get("local_date", "")) >= str(start_date)]
    if end_date:
        rows = [r for r in rows if str(r.get("local_date", "")) <= str(end_date)]

    outcomes = Counter(str(r.get("outcome", "PENDING")).upper() for r in rows)
    wins = sum(outcomes[key] for key in RESOLVED_WINS)
    losses = sum(outcomes[key] for key in RESOLVED_LOSSES)
    expired = outcomes["EXPIRED"] + outcomes["CANCELLED"]
    resolved = wins + losses
    moves = [value for value in (_movement_percent(r) for r in rows) if value is not None]

    by_symbol = defaultdict(Counter)
    by_timeframe = defaultdict(Counter)
    by_direction = defaultdict(Counter)
    evidence = Counter()
    for row in rows:
        outcome = str(row.get("outcome", "PENDING")).upper()
        symbol = str(row.get("symbol", "UNKNOWN"))
        timeframe = str(row.get("timeframe", "UNKNOWN"))
        direction = str(row.get("direction", "UNKNOWN"))
        by_symbol[symbol][outcome] += 1
        by_timeframe[timeframe][outcome] += 1
        by_direction[direction][outcome] += 1
        report = _payload(row)
        for key in ("supporting_evidence", "unconfirmed_evidence", "opposing_evidence"):
            for item in report.get(key, []) if isinstance(report.get(key), list) else []:
                if isinstance(item, dict):
                    label = item.get("label") or item.get("tool") or item.get("name")
                    if label:
                        evidence[str(label)] += 1

    return {
        "period": {"start": start_date, "end": end_date},
        "signal_count": len(rows),
        "resolved_count": resolved,
        "pending_count": outcomes["PENDING"],
        "expired_or_cancelled_count": expired,
        "wins": wins,
        "losses": losses,
        "win_rate_percent": round(wins / resolved * 100.0, 2) if resolved else None,
        "loss_rate_percent": round(losses / resolved * 100.0, 2) if resolved else None,
        "average_directional_price_move_percent": round(sum(moves) / len(moves), 4) if moves else None,
        "movement_sample_count": len(moves),
        "by_symbol": {key: dict(value) for key, value in sorted(by_symbol.items())},
        "by_timeframe": {key: dict(value) for key, value in sorted(by_timeframe.items())},
        "by_direction": {key: dict(value) for key, value in sorted(by_direction.items())},
        "evidence_frequency": dict(evidence.most_common()),
        "pnl_status": "NOT_CALCULABLE_FROM_SIGNAL_JOURNAL",
        "note": "این آمار عملکرد تحلیلی سیگنال‌هاست، نه سود و زیان حساب یا معاملات اجراشده. برای PnL واقعی، داده اجرای دستی/کارگزاری و کارمزد لازم است.",
    }


def format_weekly_signal_summary(summary):
    """Create a concise Persian report from a weekly summary dictionary."""
    lines = [
        "گزارش هفتگی ژورنال سیگنال‌ها",
        f"تعداد سیگنال: {summary.get('signal_count', 0)}",
        f"نتیجه‌دار: {summary.get('resolved_count', 0)} | در انتظار: {summary.get('pending_count', 0)}",
        f"موفق: {summary.get('wins', 0)} | ناموفق: {summary.get('losses', 0)}",
    ]
    win_rate = summary.get("win_rate_percent")
    loss_rate = summary.get("loss_rate_percent")
    lines.append(f"درصد برد: {win_rate if win_rate is not None else 'نامشخص'}٪ | درصد باخت: {loss_rate if loss_rate is not None else 'نامشخص'}٪")
    movement = summary.get("average_directional_price_move_percent")
    lines.append(f"میانگین حرکت جهت‌دار قیمت: {movement if movement is not None else 'نامشخص'}٪")
    lines.append("سود و زیان پولی واقعی: قابل محاسبه نیست؛ این ژورنال ثبت سیگنال است، نه دفتر معاملات اجراشده.")
    for symbol, values in summary.get("by_symbol", {}).items():
        lines.append(f"{symbol}: " + "، ".join(f"{key}={value}" for key, value in sorted(values.items())))
    if summary.get("evidence_frequency"):
        lines.append("ابزارها/شواهد پرتکرار: " + "، ".join(
            f"{name} ({count})" for name, count in summary["evidence_frequency"].items()
        ))
    return "\n".join(lines)
