"""Download BTCUSDT Binance USD-M Futures history from official Binance Vision archives.

Monthly archives are used for complete months and daily archives for the final
partial month. The 15m source is checked for missing/duplicate timestamps, then
resampled into the nine research timeframes. No spot candles or orders are used.
"""
import argparse
import csv
import gzip
import io
import json
import time
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

TIMEFRAMES = {
    "15m": 1, "30m": 2, "1h": 4, "2h": 8, "4h": 16,
    "6h": 24, "8h": 32, "12h": 48, "1d": 96,
}
BASE_URL = "https://data.binance.vision/data/futures/um"
COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]
SYMBOL = "BTCUSDT"


def utc_ms(day):
    return int(datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc).timestamp() * 1000)


def make_session():
    session = requests.Session()
    retry = Retry(total=6, connect=6, read=6, backoff_factor=1,
                  status_forcelist=(408, 429, 500, 502, 503, 504),
                  allowed_methods=frozenset(["GET"]), respect_retry_after_header=True)
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = "AI-Signal-Engine-USD-M-Futures-RnD/1.0"
    return session


def periods(start_day, end_day):
    """Yield complete monthly archives and daily files for the partial final month."""
    current = date(start_day.year, start_day.month, 1)
    final_month = date(end_day.year, end_day.month, 1)
    while current < final_month:
        next_month = date(current.year + (current.month == 12),
                          1 if current.month == 12 else current.month + 1, 1)
        if current >= start_day and next_month <= end_day:
            yield "monthly", current.strftime("%Y-%m")
        else:
            day = max(current, start_day)
            while day < min(next_month, end_day):
                yield "daily", day.isoformat()
                day += timedelta(days=1)
        current = next_month
    day = max(final_month, start_day)
    while day < end_day:
        yield "daily", day.isoformat()
        day += timedelta(days=1)


def archive_url(kind, period):
    if kind == "monthly":
        name = f"{SYMBOL}-15m-{period}.zip"
        return f"{BASE_URL}/monthly/klines/{SYMBOL}/15m/{name}"
    name = f"{SYMBOL}-15m-{period}.zip"
    return f"{BASE_URL}/daily/klines/{SYMBOL}/15m/{name}"


def parse_archive(payload):
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        bad = archive.testzip()
        if bad:
            raise RuntimeError(f"Corrupt archive member: {bad}")
        names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if len(names) != 1:
            raise RuntimeError(f"Unexpected CSV members in archive: {names}")
        rows = []
        reader = csv.reader(io.StringIO(archive.read(names[0]).decode("utf-8-sig")))
        for raw in reader:
            if len(raw) < 6:
                continue
            try:
                stamp = int(float(raw[0]))
                if stamp >= 100_000_000_000_000:
                    stamp //= 1_000_000
                elif stamp >= 100_000_000_000:
                    stamp //= 1_000
                rows.append([stamp, *[float(x) for x in raw[1:6]]])
            except (ValueError, IndexError):
                continue
    return rows


def save_gzip(frame, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".partial")
    with gzip.open(temp, "wt", encoding="utf-8", newline="") as stream:
        frame.to_csv(stream, index=False)
    temp.replace(path)


def download(start_text, end_text, output_root):
    start_day = date.fromisoformat(start_text)
    end_day = date.fromisoformat(end_text)
    if start_day >= end_day:
        raise ValueError("start must precede exclusive end")
    start_ms, end_ms = utc_ms(start_day), utc_ms(end_day)
    if end_ms > int(time.time() * 1000):
        raise ValueError("exclusive end cannot be in the future")
    root = Path(output_root) / "datasets"
    root.mkdir(parents=True, exist_ok=True)
    source_path = root / f"{SYMBOL}_15m.csv.gz"
    if source_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing dataset: {source_path}")

    session = make_session()
    all_rows = []
    manifest = {"symbol": SYMBOL, "market": "BINANCE_USDM_FUTURES",
                "start_utc_inclusive": start_text, "end_utc_exclusive": end_text,
                "source": "official Binance Vision futures/um archives",
                "archive_files": [], "status": "DOWNLOADING"}
    manifest_path = Path(output_root) / "BTCUSDT_download_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    tasks = list(periods(start_day, end_day))
    for index, (kind, period) in enumerate(tasks, 1):
        url = archive_url(kind, period)
        response = session.get(url, timeout=90)
        response.raise_for_status()
        rows = parse_archive(response.content)
        if not rows:
            raise RuntimeError(f"No valid rows in {kind} archive {period}")
        all_rows.extend(row for row in rows if start_ms // 1000 <= row[0] < end_ms // 1000)
        manifest["archive_files"].append({"kind": kind, "period": period,
                                          "url": url, "rows": len(rows)})
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"Downloaded {index}/{len(tasks)} archives: {kind} {period}; "
              f"rows_in_archive={len(rows):,}", flush=True)

    frame = pd.DataFrame(all_rows, columns=COLUMNS)
    frame = frame.drop_duplicates("timestamp", keep="last").sort_values("timestamp").reset_index(drop=True)
    if frame.empty:
        raise RuntimeError("No candles returned for the requested period")
    expected = (end_ms - start_ms) // 900_000
    if start_ms % 900_000 or end_ms % 900_000:
        raise ValueError("date boundaries must align to 15-minute candles")
    expected_timestamps = range(start_ms // 1000, end_ms // 1000, 900)
    actual = frame["timestamp"].astype("int64").tolist()
    if len(actual) != expected or actual != list(expected_timestamps):
        missing = expected - len(actual)
        raise RuntimeError(f"15m archive coverage incomplete: expected={expected}, actual={len(actual)}, missing={missing}")
    prices = frame[["open", "high", "low", "close"]]
    if (prices <= 0).any().any() or (frame["volume"] < 0).any():
        raise RuntimeError("Invalid OHLCV values in archive data")
    if (frame["high"] < frame[["open", "low", "close"]].max(axis=1)).any():
        raise RuntimeError("Invalid high values in archive data")
    if (frame["low"] > frame[["open", "high", "close"]].min(axis=1)).any():
        raise RuntimeError("Invalid low values in archive data")

    save_gzip(frame, source_path)
    indexed = frame.copy()
    indexed.index = pd.to_datetime(indexed.pop("timestamp"), unit="s", utc=True)
    for timeframe, factor in TIMEFRAMES.items():
        if timeframe == "15m":
            continue
        rule = f"{15 * factor}min" if timeframe != "1d" else "1D"
        counts = indexed["close"].resample(rule, origin="epoch", label="left", closed="left").count()
        aggregated = indexed.resample(rule, origin="epoch", label="left", closed="left").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
        interval = pd.Timedelta(minutes=15 * factor)
        eligible = counts[(counts.index >= pd.to_datetime(start_ms, unit="ms", utc=True)) &
                          ((counts.index + interval) <= pd.to_datetime(end_ms, unit="ms", utc=True))]
        complete = aggregated.loc[eligible[eligible == factor].index].dropna()
        out = complete.copy()
        out.insert(0, "timestamp", (out.index.astype("int64") // 1_000_000_000))
        save_gzip(out.reset_index(drop=True), root / f"{SYMBOL}_{timeframe}.csv.gz")
    manifest["status"] = "COMPLETE"
    manifest["candles_15m"] = len(frame)
    manifest["first_timestamp"] = int(frame.timestamp.iloc[0])
    manifest["last_timestamp"] = int(frame.timestamp.iloc[-1])
    manifest["expected_candles_15m"] = expected
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"status": "COMPLETE", "candles_15m": len(frame),
                      "first_timestamp": manifest["first_timestamp"],
                      "last_timestamp": manifest["last_timestamp"],
                      "datasets": [f"{SYMBOL}_{tf}.csv.gz" for tf in TIMEFRAMES]}, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default="2024-01-01", help="UTC inclusive start date")
    parser.add_argument("--end", default="2026-12-30", help="UTC exclusive end date")
    parser.add_argument("--output-root", default="data/historical/binance_vision_100_all")
    args = parser.parse_args()
    print("Source: Binance USD-M Futures official Vision archives", flush=True)
    print(f"UTC range: {args.start} inclusive to {args.end} exclusive", flush=True)
    download(args.start, args.end, args.output_root)


if __name__ == "__main__":
    main()
