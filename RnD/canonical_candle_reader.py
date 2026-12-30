"""Provider-neutral reader for immutable base OHLCV datasets plus live deltas.

The first adapter targets the repository's existing <symbol>_<timeframe>.csv.gz
layout. Callers receive one timestamp-sorted series with duplicate and gap checks.
"""
from __future__ import annotations

import csv
import gzip
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TIMEFRAME_SECONDS = {
    "15m": 900, "30m": 1800, "1h": 3600, "2h": 7200,
    "4h": 14400, "6h": 21600, "8h": 28800, "12h": 43200, "1d": 86400,
}
OHLCV = ("open", "high", "low", "close", "volume")


class CandleDataError(ValueError):
    """Raised when source candles cannot safely be used for research."""


def normalize_timestamp(value: Any) -> int:
    text = str(value).strip()
    if not text:
        raise CandleDataError("empty timestamp")
    try:
        number = float(text)
        if not math.isfinite(number):
            raise ValueError
        # Normalize every numeric epoch representation to Unix seconds.
        magnitude = abs(number)
        if magnitude >= 100_000_000_000_000_000:  # nanoseconds
            return int(number / 1_000_000_000)
        if magnitude >= 100_000_000_000_000:      # microseconds
            return int(number / 1_000_000)
        if magnitude >= 100_000_000_000:          # milliseconds
            return int(number / 1_000)
        if magnitude < 1_000_000_000:
            raise ValueError
        return int(number)
    except ValueError:
        pass
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise CandleDataError(f"unsupported timestamp: {text}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return int(parsed.astimezone(timezone.utc).timestamp())


def _read_file(path: Path) -> list[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    rows = []
    with opener(path, "rt", encoding="utf-8", newline="") as stream:
        for line, raw in enumerate(csv.DictReader(stream), start=2):
            if not raw:
                continue
            timestamp_key = "timestamp" if "timestamp" in raw else "open_time"
            if timestamp_key not in raw:
                raise CandleDataError(f"{path}:{line}: missing timestamp column")
            row = {"timestamp": normalize_timestamp(raw[timestamp_key])}
            for key in OHLCV:
                try:
                    row[key] = float(raw[key])
                except (KeyError, TypeError, ValueError) as exc:
                    raise CandleDataError(f"{path}:{line}: invalid {key}") from exc
                if not math.isfinite(row[key]):
                    raise CandleDataError(f"{path}:{line}: non-finite {key}")
            rows.append(row)
    return rows


def _validate(row: dict, symbol: str) -> None:
    o, h, low, c, volume = (row[k] for k in OHLCV)
    if min(o, h, low, c) <= 0 or volume < 0:
        raise CandleDataError(f"{symbol} {row['timestamp']}: non-positive price or negative volume")
    if h < max(o, low, c) or low > min(o, h, c):
        raise CandleDataError(f"{symbol} {row['timestamp']}: inconsistent OHLC range")


class CanonicalCandleReader:
    """Merge a base dataset and date-partitioned live deltas deterministically."""

    def __init__(self, root: str | Path, *, market: str = "CRYPTO",
                 asset_class: str = "CRYPTO", provider: str = "BINANCE") -> None:
        self.root = Path(root)
        self.market = market.upper()
        self.asset_class = asset_class.upper()
        self.provider = provider.upper()

    def load_candles(self, symbol: str, timeframe: str, *,
                     start: int | str | None = None,
                     end: int | str | None = None,
                     validate_gaps: bool = True) -> list[dict]:
        symbol, timeframe = symbol.upper(), timeframe.lower()
        if timeframe not in TIMEFRAME_SECONDS:
            raise CandleDataError(f"unsupported timeframe: {timeframe}")
        base = self.root / "datasets" / f"{symbol}_{timeframe}.csv.gz"
        paths = [base] if base.exists() else []
        delta_root = self.root / "datasets_live"
        if delta_root.exists():
            paths.extend(sorted(delta_root.glob(f"*/{symbol}_{timeframe}.csv.gz")))
        if not paths:
            raise FileNotFoundError(f"no base or delta data for {symbol} {timeframe}")

        merged: dict[int, dict] = {}
        for path in paths:
            for row in _read_file(path):
                _validate(row, symbol)
                ts = row["timestamp"]
                previous = merged.get(ts)
                if previous is not None and previous != row:
                    raise CandleDataError(f"conflicting duplicate candle: {symbol} {timeframe} {ts}")
                merged[ts] = row

        rows = [merged[ts] for ts in sorted(merged)]
        if start is not None:
            start_ts = normalize_timestamp(start) if isinstance(start, str) else int(start)
            rows = [r for r in rows if r["timestamp"] >= start_ts]
        if end is not None:
            end_ts = normalize_timestamp(end) if isinstance(end, str) else int(end)
            rows = [r for r in rows if r["timestamp"] < end_ts]
        if validate_gaps and len(rows) > 1:
            interval = TIMEFRAME_SECONDS[timeframe]
            for left, right in zip(rows, rows[1:]):
                delta = right["timestamp"] - left["timestamp"]
                if delta <= 0:
                    raise CandleDataError(f"non-monotonic timestamps: {symbol} {timeframe}")
                if delta != interval:
                    raise CandleDataError(
                        f"gap or misalignment: {symbol} {timeframe} "
                        f"{left['timestamp']} -> {right['timestamp']} ({delta}s)"
                    )
        return rows

    def contiguous_segments(self, symbol: str, timeframe: str) -> list[list[dict]]:
        """Split at missing/misaligned timestamps; never synthesize or remove price jumps.

        Indicators and trades must be restarted independently in each segment.
        """
        rows = self.load_candles(symbol, timeframe, validate_gaps=False)
        interval = TIMEFRAME_SECONDS[timeframe.lower()]
        segments: list[list[dict]] = []
        for row in rows:
            if not segments or row["timestamp"] - segments[-1][-1]["timestamp"] != interval:
                segments.append([])
            segments[-1].append(row)
        return segments

    def coverage(self, symbol: str, timeframe: str) -> dict:
        """Audit available history without silently filling gaps or deleting jumps.

        A price jump is not a missing candle. Gap counts are based solely on
        timestamps; large close-to-open moves are informational, not filtered.
        """
        rows = self.load_candles(symbol, timeframe, validate_gaps=False)
        interval = TIMEFRAME_SECONDS[timeframe.lower()]
        gaps, misaligned, jumps = [], [], []
        missing = 0
        for left, right in zip(rows, rows[1:]):
            delta = right["timestamp"] - left["timestamp"]
            if delta != interval:
                item = {"previous": left["timestamp"], "next": right["timestamp"],
                        "delta_seconds": delta}
                if delta > interval and delta % interval == 0:
                    item["missing_candles"] = delta // interval - 1
                    missing += item["missing_candles"]
                    gaps.append(item)
                else:
                    misaligned.append(item)
            # Only compare adjacent, regularly spaced candles.
            if delta == interval:
                change = right["open"] / left["close"] - 1
                if abs(change) >= 0.05:
                    jumps.append({"timestamp": right["timestamp"],
                                  "open_vs_previous_close_pct": change * 100})
        return {
            "market": self.market, "asset_class": self.asset_class,
            "provider": self.provider, "symbol": symbol.upper(),
            "timeframe": timeframe.lower(), "count": len(rows),
            "first_timestamp": rows[0]["timestamp"] if rows else None,
            "last_timestamp": rows[-1]["timestamp"] if rows else None,
            "missing_candles": missing, "gap_count": len(gaps),
            "gaps": gaps, "misalignment_count": len(misaligned),
            "misalignments": misaligned, "jump_threshold_pct": 5.0,
            "jump_count": len(jumps), "jumps": jumps,
            "jump_policy": "flag_only_no_price_filter",
        }
