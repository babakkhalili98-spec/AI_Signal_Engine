"""London-session daily Forex research brief; formats supplied analysis only."""
from __future__ import annotations

from datetime import datetime, time
from zoneinfo import ZoneInfo

LONDON_TZ = ZoneInfo("Europe/London")
FOREX_BRIEF_TIME = time(9, 15)  # 75 minutes after the usual 08:00 London FX session start.
MIN_CANDIDATE_SCORE = 70.0


def forex_brief_due(now=None):
    now = now or datetime.now(LONDON_TZ)
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    local = now.astimezone(LONDON_TZ)
    return local.weekday() < 5 and local.time().replace(tzinfo=None) >= FOREX_BRIEF_TIME


def build_forex_daily_brief(candidates, as_of=None, data_status="VALID"):
    """Build a directional watchlist; missing evidence never becomes a recommendation."""
    if data_status != "VALID":
        return {
            "status": "DATA_UNAVAILABLE",
            "as_of": as_of,
            "buy": [],
            "sell": [],
            "message": "داده معتبر و به‌روز فارکس موجود نیست؛ امروز توصیه خرید/فروش صادر نمی‌شود.",
        }
    buy, sell = [], []
    for raw in candidates or []:
        if not isinstance(raw, dict):
            continue
        symbol = str(raw.get("symbol", "")).upper().strip()
        direction = str(raw.get("direction", "")).upper()
        try:
            score = float(raw.get("score"))
        except (TypeError, ValueError, OverflowError):
            continue
        reasons = raw.get("reasons")
        if not symbol or direction not in {"BUY", "SELL"} or score < MIN_CANDIDATE_SCORE:
            continue
        if not isinstance(reasons, list) or not any(str(item).strip() for item in reasons):
            continue
        if raw.get("data_valid") is not True or raw.get("execution_allowed") is not False:
            continue
        item = {
            "symbol": symbol,
            "direction": direction,
            "score": score,
            "reasons": [str(item) for item in reasons[:3] if str(item).strip()],
            "opposing_reason": str(raw.get("opposing_reason") or "داده مخالف مشخص نشده است."),
            "timeframes": list(raw.get("timeframes") or []),
            "event_risk": str(raw.get("event_risk") or "بررسی تقویم اقتصادی لازم است."),
            "entry_zone": raw.get("entry_zone"),
            "invalidation": raw.get("invalidation"),
        }
        (buy if direction == "BUY" else sell).append(item)
    buy.sort(key=lambda item: (-item["score"], item["symbol"]))
    sell.sort(key=lambda item: (-item["score"], item["symbol"]))
    return {
        "status": "READY" if buy or sell else "NO_QUALIFIED_CANDIDATES",
        "as_of": as_of,
        "buy": buy,
        "sell": sell,
        "message": "فهرست زیر واچ‌لیست تحلیلی است؛ نه تضمین حرکت قیمت و نه دستور معامله.",
    }


def format_forex_daily_brief(report):
    if report.get("status") == "DATA_UNAVAILABLE":
        return report.get("message", "داده معتبر فارکس موجود نیست.")
    lines = ["پیش‌بینی روزانه فارکس — جلسه لندن"]
    if report.get("as_of"):
        lines.append(f"زمان تحلیل: {report['as_of']}")
    for title, key in (("گزینه‌های بررسی خرید", "buy"), ("گزینه‌های بررسی فروش", "sell")):
        lines.append(title + ":")
        items = report.get(key) or []
        if not items:
            lines.append("مورد واجد شرایطی یافت نشد.")
            continue
        for item in items:
            lines.append(f"{item['symbol']} | امتیاز {item['score']:.1f}")
            lines.extend(f"- {reason}" for reason in item["reasons"])
            lines.append(f"- عامل مخالف: {item['opposing_reason']}")
            lines.append(f"- ریسک رویداد: {item['event_risk']}")
            if item.get("entry_zone") is not None:
                lines.append(f"- ناحیه ورود تحلیلی: {item['entry_zone']}")
            if item.get("invalidation") is not None:
                lines.append(f"- ابطال تحلیل: {item['invalidation']}")
    lines.append(report.get("message", ""))
    return "\n".join(lines)
