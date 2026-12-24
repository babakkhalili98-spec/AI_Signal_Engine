"""Validate all 100 locally aggregated Binance Spot datasets against official archives.

The test compares January 2025 candle-open timestamps and OHLCV values for every
symbol/timeframe. A missing official archive is an expected pre-listing condition
only when the local dataset also has no candles in that month.
"""
import concurrent.futures
import io
import json
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path("data/historical/binance_vision_100_all")
MANIFEST = ROOT / "progress.json"
START = pd.Timestamp("2025-01-01T00:00:00Z")
END = pd.Timestamp("2025-02-01T00:00:00Z")
VALUE_COLS = ["open", "high", "low", "close", "volume"]
MAX_WORKERS = 8


def normalize_timestamp(series: pd.Series, label: str) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().all():
        median = float(numeric.abs().median())
        if median >= 1e17:
            numeric = numeric // 1_000_000
        elif median >= 1e14:
            numeric = numeric // 1_000
        elif median >= 1e11:
            pass
        elif median >= 1e8:
            numeric = numeric * 1_000
        else:
            raise ValueError(f"{label}: unrecognized timestamp unit (median={median})")
        normalized = numeric.astype("int64")
        # Enforce the validator's canonical unit (Unix milliseconds).
        # The local archive contains epoch-second timestamps in some files;
        # never let a 10-digit seconds value reach the millisecond date filter.
        if float(normalized.abs().median()) < 100_000_000_000:
            normalized = normalized * 1_000
        return normalized
    parsed = pd.to_datetime(series, utc=True, errors="coerce")
    if parsed.isna().any():
        raise ValueError(f"{label}: invalid timestamps {series[parsed.isna()].head(3).tolist()}")
    return parsed.astype("int64") // 1_000_000


def load_local(symbol: str, timeframe: str) -> pd.DataFrame:
    path = ROOT / "datasets" / f"{symbol}_{timeframe}.csv.gz"
    if not path.is_file():
        raise FileNotFoundError(f"missing local dataset: {path}")
    df = pd.read_csv(path)
    required = {"timestamp", *VALUE_COLS}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"{path}: missing columns {sorted(missing)}")
    df = df[["timestamp", *VALUE_COLS]].copy()
    df["timestamp"] = normalize_timestamp(df["timestamp"], "local")
    # Preserve the full-file range before selecting the validation month.
    full_min_ms = int(df["timestamp"].min()) if len(df) else None
    full_max_ms = int(df["timestamp"].max()) if len(df) else None
    for col in VALUE_COLS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    if df[VALUE_COLS].isna().any().any():
        raise ValueError(f"{path}: non-numeric OHLCV")
    start_ms, end_ms = int(START.timestamp() * 1000), int(END.timestamp() * 1000)
    df = df[(df.timestamp >= start_ms) & (df.timestamp < end_ms)]
    df.attrs["full_min_timestamp_ms"] = full_min_ms
    df.attrs["full_max_timestamp_ms"] = full_max_ms
    if df.timestamp.duplicated().any():
        raise ValueError(f"{path}: duplicate timestamps")
    return df


def load_official(symbol: str, timeframe: str):
    url = ("https://data.binance.vision/data/spot/monthly/klines/"
           f"{symbol}/{timeframe}/{symbol}-{timeframe}-2025-01.zip")
    last_error = None
    for attempt in range(3):
        try:
            response = requests.get(url, timeout=60)
            if response.status_code == 404:
                return None
            response.raise_for_status()
            with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                csvs = [n for n in archive.namelist() if n.lower().endswith(".csv")]
                if not csvs:
                    raise ValueError(f"official archive has no CSV: {url}")
                raw = pd.read_csv(archive.open(csvs[0]), header=None)
            if raw.shape[1] < 6:
                raise ValueError(f"official archive has invalid shape: {raw.shape}")
            df = raw.iloc[:, :6].copy()
            df.columns = ["timestamp", *VALUE_COLS]
            df["timestamp"] = normalize_timestamp(df.timestamp, "Binance")
            for col in VALUE_COLS:
                df[col] = pd.to_numeric(df[col], errors="coerce")
            if df[VALUE_COLS].isna().any().any():
                raise ValueError("official archive contains invalid OHLCV")
            start_ms, end_ms = int(START.timestamp() * 1000), int(END.timestamp() * 1000)
            df = df[(df.timestamp >= start_ms) & (df.timestamp < end_ms)]
            if df.timestamp.duplicated().any():
                raise ValueError("official archive has duplicate timestamps")
            return df
        except Exception as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"official download failed after retries: {last_error}")


def compare(task):
    symbol, timeframe = task
    result = {"symbol": symbol, "timeframe": timeframe}
    try:
        local = load_local(symbol, timeframe)
        local_min = local.attrs.get("full_min_timestamp_ms")
        local_max = local.attrs.get("full_max_timestamp_ms")
        if len(local) == 0:
            result.update(local_full_min_timestamp_ms=local_min,
                          local_full_max_timestamp_ms=local_max)
        official = load_official(symbol, timeframe)
        if official is None:
            if len(local) == 0:
                result.update(status="skipped_pre_listing", local_rows=0, official_rows=0,
                              mismatches=0, pass_test=True)
            else:
                result.update(status="failed", local_rows=len(local), official_rows=0,
                              mismatches=len(local), pass_test=False,
                              error="Binance archive returned 404 but local January candles exist")
            return result
        merged = local.merge(official, on="timestamp", suffixes=("_local", "_official"),
                             how="outer", indicator=True, validate="one_to_one")
        mismatch = merged["_merge"].ne("both")
        for col in VALUE_COLS:
            mismatch |= ~np.isclose(merged[f"{col}_local"], merged[f"{col}_official"],
                                    rtol=1e-8, atol=1e-8, equal_nan=False)
        count = int(mismatch.sum())
        passed = len(local) > 0 and len(official) > 0 and count == 0
        result.update(status="passed" if passed else "failed",
                      local_rows=len(local), official_rows=len(official),
                      local_full_min_timestamp_ms=local_min,
                      local_full_max_timestamp_ms=local_max,
                      matched_rows=int((merged["_merge"] == "both").sum()),
                      mismatches=count, pass_test=passed)
    except Exception as exc:
        result.update(status="failed", pass_test=False,
                      error=f"{type(exc).__name__}: {exc}")
    return result


manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
symbols = manifest.get("symbols", [])
timeframes = manifest.get("timeframes", [])
if len(symbols) != 100:
    raise SystemExit(f"Expected exactly 100 symbols in manifest; found {len(symbols)}")
if len(timeframes) != 8:
    raise SystemExit(f"Expected 8 derived timeframes; found {len(timeframes)}")

tasks = [(symbol, tf) for symbol in symbols for tf in timeframes]
results = []
with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
    futures = [pool.submit(compare, task) for task in tasks]
    for index, future in enumerate(concurrent.futures.as_completed(futures), 1):
        item = future.result()
        results.append(item)
        if index % 40 == 0 or index == len(tasks):
            print(f"Validated {index}/{len(tasks)} datasets", flush=True)

results.sort(key=lambda x: (x["symbol"], x["timeframe"]))
failed = [r for r in results if not r["pass_test"]]
passed = [r for r in results if r["status"] == "passed"]
skipped = [r for r in results if r["status"] == "skipped_pre_listing"]
report = {
    "period": "2025-01",
    "source": "Binance Spot monthly klines archives",
    "symbols_count": len(symbols),
    "symbols": symbols,
    "timeframes": timeframes,
    "datasets_tested": len(results),
    "datasets_passed": len(passed),
    "datasets_skipped_pre_listing": len(skipped),
    "datasets_failed": len(failed),
    "comparison": "UTC candle-open timestamp and OHLCV parity",
    "results": results,
    "passed": len(results) == len(tasks) and not failed,
}
out = Path("data/historical/binance_aggregation_validation.json")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print(json.dumps({k: report[k] for k in (
    "symbols_count", "timeframes", "datasets_tested", "datasets_passed",
    "datasets_skipped_pre_listing", "datasets_failed", "passed"
)}, indent=2), flush=True)
if not report["passed"]:
    print("Failed comparisons:", json.dumps(failed[:30], indent=2), flush=True)
    raise SystemExit(1)
