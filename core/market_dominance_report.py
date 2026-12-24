"""Daily market-regime/dominance briefings, separated by asset class.

Only supplied observations are summarized; missing breadth, volume or dominance
metrics are reported as unavailable rather than inferred.
"""
from __future__ import annotations

from datetime import datetime, time
from zoneinfo import ZoneInfo

LONDON_TZ = ZoneInfo("Europe/London")
REPORT_TIME_LOCAL = time(9, 0)  # About one hour after the 08:00 London session open.
MARKET_GROUPS = {
    "crypto": "کریپتو",
    "forex": "فارکس",
    "stocks": "سهام",
    "indices": "شاخص‌ها",
    "energy": "انرژی",
    "precious_metals": "فلزات گران‌بها",
}
WEEKDAY_MARKETS = {"forex", "stocks", "indices", "energy", "precious_metals"}


def report_due(market, now=None):
    """One local 09:00 Europe/London report per market group and calendar day."""
    if market not in MARKET_GROUPS:
        return False
    now = now or datetime.now(LONDON_TZ)
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    local = now.astimezone(LONDON_TZ)
    if market in WEEKDAY_MARKETS and local.weekday() >= 5:
        return False
    return local.time().replace(tzinfo=None) >= REPORT_TIME_LOCAL


def daily_report_id(market, now=None):
    """Stable id for one report per market group and London-local date."""
    if market not in MARKET_GROUPS:
        raise ValueError("Unknown market group")
    now = now or datetime.now(LONDON_TZ)
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    local_date = now.astimezone(LONDON_TZ).date().isoformat()
    return f"DOM-{market.upper()}-{local_date}"


def build_dominance_report(market, snapshot):
    """Format a market-specific daily regime summary from provider observations."""
    if market not in MARKET_GROUPS:
        raise ValueError("Unknown market group")
    snapshot = snapshot if isinstance(snapshot, dict) else {}
    lines = [f"گزارش روزانه وضعیت بازار: {MARKET_GROUPS[market]}"]
    if snapshot.get("as_of"):
        lines.append(f"زمان داده: {snapshot['as_of']}")
    if snapshot.get("benchmark"):
        lines.append(f"شاخص/معیار مرجع: {snapshot['benchmark']}")
    if snapshot.get("dominance") is not None:
        lines.append(f"دامیننس: {snapshot['dominance']}")
    if snapshot.get("breadth") is not None:
        lines.append(f"پهنای بازار: {snapshot['breadth']}")
    if snapshot.get("volume_state"):
        lines.append(f"وضعیت حجم: {snapshot['volume_state']}")
    if snapshot.get("trend"):
        lines.append(f"جهت غالب: {snapshot['trend']}")
    if snapshot.get("leaders"):
        lines.append("دارایی‌های پیشرو: " + ", ".join(map(str, snapshot["leaders"])))
    if snapshot.get("laggards"):
        lines.append("دارایی‌های ضعیف‌تر: " + ", ".join(map(str, snapshot["laggards"])))
    if snapshot.get("summary"):
        lines.append(str(snapshot["summary"]))
    if len(lines) == 1:
        lines.append("داده معتبر کافی برای تعیین وضعیت این بازار دریافت نشده است.")
    lines.append("این گزارش توصیفی است؛ دامیننس یا پهنای بازار به‌تنهایی سیگنال معامله نیست.")
    return "\n".join(lines)
