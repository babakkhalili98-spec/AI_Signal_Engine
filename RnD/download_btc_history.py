"""Download Binance USD-M Futures candles with Unix seconds as the sole internal time unit.

Binance Vision archive timestamps are normalized at ingestion (seconds, milliseconds,
microseconds, or nanoseconds). Every stored timestamp, comparison, and reader input
is Unix seconds. The 15m source is gap-checked before resampling.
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


def utc_seconds(day):
    return int(datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc).timestamp())


def normalize_epoch_seconds(value):
    """Normalize epoch seconds/ms/us/ns to integer seconds, rejecting unknown scales."""
    stamp = int(float(value))
    magnitude = abs(stamp)
    if magnitude >= 100_000_000_000_000_000:  # nanoseconds
        stamp //= 1_000_000_000
    elif magnitude >= 100_000_000_000_000:    # microseconds
        stamp //= 1_000_000
    elif magnitude >= 100_000_000_000:        # milliseconds
        stamp //= 1_000
    elif magnitude < 1_000_000_000:           # not a modern epoch timestamp
        raise ValueError(f"unrecognized epoch timestamp: {value}")
    return stamp


def make_session():
    session = requests.Session()
    retry = Retry(total=6, connect=6, read=6, backoff_factor=1,
                  status_forcelist=(408, 429, 500, 502, 503, 504),
                  allowed_methods=frozenset(["GET"]), respect_retry_after_header=True)
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = "AI-Signal-Engine-USD-M-Futures-RnD/1.0"
    return session


def periods(start_day, end_day):
    """Yield monthly archives for complete months and daily archives for partial months."""
    current = date(start_day.year, start_day.month, 1)
    while current < end_day:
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


def archive_url(kind, period):
    name = f"{SYMBOL}-15m-{period}.zip"
    return f"{BASE_URL}/{kind}/klines/{SYMBOL}/15m/{name}"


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
                stamp = normalize_epoch_seconds(raw[0])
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


def save_resampled_datasets(frame, root, start_s, end_s):
    """Write complete higher-timeframe candles with unit-independent Unix seconds."""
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
        eligible = counts[(counts.index >= pd.to_datetime(start_s, unit="s", utc=True)) &
                          ((counts.index + interval) <= pd.to_datetime(end_s, unit="s", utc=True))]
        complete = aggregated.loc[eligible[eligible == factor].index].dropna()
        out = complete.copy()
        out.insert(0, "timestamp", (out.index - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1))
        save_gzip(out.reset_index(drop=True), root / f"{SYMBOL}_{timeframe}.csv.gz")



def download(start_text, end_text, output_root):
    start_day, end_day = date.fromisoformat(start_text), date.fromisoformat(end_text)
    if start_day >= end_day:
        raise ValueError("start must precede exclusive end")
    start_s, end_s = utc_seconds(start_day), utc_seconds(end_day)
    if end_s > int(time.time()):
        raise ValueError("exclusive end cannot be in the future")
    if start_s % 900 or end_s % 900:
        raise ValueError("date boundaries must align to 15-minute candles")

    root = Path(output_root) / "datasets"
    root.mkdir(parents=True, exist_ok=True)
    source_path = root / f"{SYMBOL}_15m.csv.gz"
    if source_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing dataset: {source_path}")

    session, all_rows = make_session(), []
    manifest = {"symbol": SYMBOL, "market": "BINANCE_USDM_FUTURES",
                "timestamp_unit": "unix_seconds",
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
        in_range = [row for row in rows if start_s <= row[0] < end_s]
        all_rows.extend(in_range)
        manifest["archive_files"].append({"kind": kind, "period": period,
                                          "url": url, "rows": len(rows),
                                          "rows_in_requested_range": len(in_range)})
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"Downloaded {index}/{len(tasks)} archives: {kind} {period}; "
              f"rows_in_archive={len(rows):,}; rows_in_range={len(in_range):,}", flush=True)

    frame = pd.DataFrame(all_rows, columns=COLUMNS)
    if frame.empty:
        raise RuntimeError("No candles returned: archive timestamps did not overlap requested Unix-seconds range")
    frame = frame.drop_duplicates("timestamp", keep="last").sort_values("timestamp").reset_index(drop=True)
    expected = (end_s - start_s) // 900
    expected_timestamps = list(range(start_s, end_s, 900))
    actual = frame["timestamp"].astype("int64").tolist()
    if len(actual) != expected or actual != expected_timestamps:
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
    save_resampled_datasets(frame, root, start_s, end_s)

    manifest.update({"status": "COMPLETE", "candles_15m": len(frame),
                     "first_timestamp": int(frame.timestamp.iloc[0]),
                     "last_timestamp": int(frame.timestamp.iloc[-1]),
                     "expected_candles_15m": expected})
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"status": "COMPLETE", "timestamp_unit": "unix_seconds",
                      "candles_15m": len(frame),
                      "first_timestamp": manifest["first_timestamp"],
                      "last_timestamp": manifest["last_timestamp"],
                      "datasets": [f"{SYMBOL}_{tf}.csv.gz" for tf in TIMEFRAMES]}, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", required=True, help="UTC inclusive start date")
    parser.add_argument("--end", required=True, help="UTC exclusive end date")
    parser.add_argument("--output-root", required=True)
    args = parser.parse_args()
    print("Source: Binance USD-M Futures official Vision archives")
    print("Timestamp contract: Unix seconds only")
    print(f"UTC range: {args.start} inclusive to {args.end} exclusive", flush=True)
    download(args.start, args.end, args.output_root)


if __name__ == "__main__":
    main()
