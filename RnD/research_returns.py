"""Return summaries for completed trades; sequential compounding is not overlap-aware."""
from collections import defaultdict
from datetime import datetime
from math import isfinite


def summarize(trades, initial=1000.0):
    """Each trade: exit_time ISO-8601 UTC and return_fraction. No implicit fees."""
    if not isfinite(initial) or initial <= 0:
        raise ValueError("invalid initial equity")
    rows = []
    for trade in trades:
        dt = datetime.fromisoformat(trade["exit_time"].replace("Z", "+00:00"))
        if dt.tzinfo is None or dt.utcoffset().total_seconds() != 0:
            raise ValueError("exit_time must be UTC")
        r = float(trade["return_fraction"])
        if not isfinite(r) or r < -1:
            raise ValueError("invalid return")
        rows.append((dt, r))
    rows.sort(key=lambda x: x[0])
    def stats(values):
        equity = peak = initial
        drawdown = 0.0
        for r in values:
            equity *= 1 + r
            peak = max(peak, equity)
            drawdown = max(drawdown, (peak - equity) / peak)
        n = len(values)
        return {"trades": n, "win_pct": 100 * sum(r > 0 for r in values) / n if n else 0,
                "loss_pct": 100 * sum(r < 0 for r in values) / n if n else 0,
                "simple_pct": 100 * sum(values), "compound_pct": 100 * (equity / initial - 1),
                "initial": initial, "simple_end": initial * (1 + sum(values)),
                "compound_end": equity, "max_drawdown_pct": 100 * drawdown}
    monthly, yearly = defaultdict(list), defaultdict(list)
    for dt, r in rows:
        monthly[dt.strftime("%Y-%m")].append(r)
        yearly[dt.strftime("%Y")].append(r)
    return {"total": stats([r for _, r in rows]),
            "monthly": {k: stats(v) for k, v in sorted(monthly.items())},
            "yearly": {k: stats(v) for k, v in sorted(yearly.items())}}
