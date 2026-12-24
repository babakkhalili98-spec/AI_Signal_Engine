"""Compare locally aggregated OHLCV with official Binance Spot archives.

The local datasets store timestamps as UTC ISO strings; Binance archive timestamps
are numeric milliseconds (or microseconds in newer archive formats). Normalize
both representations to UTC epoch milliseconds before joining.
"""
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path("data/historical/binance_vision_100_all")
TFS = ["30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d"]
SYMS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
START = pd.Timestamp("2025-01-01T00:00:00Z")
END = pd.Timestamp("2025-02-01T00:00:00Z")
VALUE_COLS = ["open", "high", "low", "close", "volume"]


def normalize_timestamp(series: pd.Series, label: str) -> pd.Series:
    """Return UTC epoch milliseconds from numeric or ISO-8601 timestamps."""
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().all():
        median = float(numeric.abs().median())
        if median >= 1e17:       # nanoseconds
            numeric = numeric // 1_000_000
        elif median >= 1e14:     # microseconds
            numeric = numeric // 1_000
        elif median >= 1e11:     # milliseconds
            pass
        elif median >= 1e8:      # seconds
            numeric = numeric * 1_000
        else:
            raise ValueError(f"{label}: unrecognized numeric timestamp unit (median={median})")
        return numeric.astype("int64")

    parsed = pd.to_datetime(series, utc=True, errors="coerce")
    if parsed.isna().any():
        bad = series[parsed.isna()].head(3).astype(str).tolist()
        raise ValueError(f"{label}: invalid timestamps, examples={bad}")
    return parsed.astype("int64") // 1_000_000


def load_official(symbol: str, timeframe: str) -> pd.DataFrame:
    url = (
        "https://data.binance.vision/data/spot/monthly/klines/"
        f"{symbol}/{timeframe}/{symbol}-{timeframe}-2025-01.zip"
    )
    response = requests.get(url, timeout=90)
    response.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        csv_names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if not csv_names:
            raise ValueError(f"official archive contains no CSV: {url}")
        raw = pd.read_csv(archive.open(csv_names[0]), header=None)
    if raw.shape[1] < 6:
        raise ValueError(f"official archive has fewer than six columns: {raw.shape}")
    official = raw.iloc[:, :6].copy()
    official.columns = ["timestamp", *VALUE_COLS]
    official["timestamp"] = normalize_timestamp(official["timestamp"], "Binance")
    for col in VALUE_COLS:
        official[col] = pd.to_numeric(official[col], errors="coerce")
    if official[VALUE_COLS].isna().any().any():
        raise ValueError("official archive contains non-numeric OHLCV values")
    return official


def load_local(symbol: str, timeframe: str) -> pd.DataFrame:
    path = ROOT / "datasets" / f"{symbol}_{timeframe}.csv.gz"
    if not path.exists():
        raise FileNotFoundError(f"local dataset missing: {path}")
    local = pd.read_csv(path)
    required = {"timestamp", *VALUE_COLS}
    missing = required - set(local.columns)
    if missing:
        raise ValueError(f"{path}: missing columns {sorted(missing)}")
    local = local[["timestamp", *VALUE_COLS]].copy()
    local["timestamp"] = normalize_timestamp(local["timestamp"], "local")
    for col in VALUE_COLS:
        local[col] = pd.to_numeric(local[col], errors="coerce")
    if local[VALUE_COLS].isna().any().any():
        raise ValueError(f"{path}: contains non-numeric OHLCV values")
    return local


def compare(symbol: str, timeframe: str) -> dict:
    row = {"symbol": symbol, "timeframe": timeframe}
    try:
        local = load_local(symbol, timeframe)
        official = load_official(symbol, timeframe)
        # Guard against legacy datasets whose timestamp column is epoch seconds.
        # All comparisons below use epoch milliseconds, matching Binance archives.
        if len(local) and float(local["timestamp"].abs().median()) < 100_000_000_000:
            local["timestamp"] = local["timestamp"] * 1_000
        if len(official) and float(official["timestamp"].abs().median()) < 100_000_000_000:
            official["timestamp"] = official["timestamp"] * 1_000
        start_ms = int(START.timestamp() * 1_000)
        end_ms = int(END.timestamp() * 1_000)
        print(f'{symbol} {timeframe}: local timestamp range {local.timestamp.min() if len(local) else "EMPTY"}..{local.timestamp.max() if len(local) else "EMPTY"}; requested {start_ms}..{end_ms}', flush=True)
        local = local[(local.timestamp >= start_ms) & (local.timestamp < end_ms)]
        official = official[(official.timestamp >= start_ms) & (official.timestamp < end_ms)]

        if local.timestamp.duplicated().any():
            raise ValueError("local dataset has duplicate candle timestamps")
        if official.timestamp.duplicated().any():
            raise ValueError("official archive has duplicate candle timestamps")

        merged = local.merge(
            official,
            on="timestamp",
            suffixes=("_local", "_official"),
            how="outer",
            indicator=True,
            validate="one_to_one",
        )
        mismatch = merged["_merge"].ne("both")
        for col in VALUE_COLS:
            mismatch |= ~np.isclose(
                merged[f"{col}_local"],
                merged[f"{col}_official"],
                rtol=1e-8,
                atol=1e-8,
                equal_nan=False,
            )
        row.update(
            local_rows=len(local),
            official_rows=len(official),
            matched_rows=int((merged["_merge"] == "both").sum()),
            mismatches=int(mismatch.sum()),
            pass_test=bool(len(official) > 0 and len(local) > 0 and not mismatch.any()),
        )
    except Exception as exc:
        row.update(pass_test=False, error=f"{type(exc).__name__}: {exc}")
    return row


results = [compare(symbol, timeframe) for symbol in SYMS for timeframe in TFS]
out = Path("data/historical/binance_aggregation_validation.json")
report = {
    "period": "2025-01",
    "source": "Binance Spot monthly klines archives",
    "symbols": SYMS,
    "timeframes": TFS,
    "comparison": "UTC candle-open timestamp and exact OHLCV parity",
    "results": results,
    "passed": all(item["pass_test"] for item in results),
}
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print(out.read_text(encoding="utf-8"))
if not report["passed"]:
    raise SystemExit(1)
