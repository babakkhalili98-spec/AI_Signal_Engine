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
from RnD.timestamp_contract import normalize_epoch_seconds as _normalize_epoch_seconds
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

TIMEFRAMES = {
    "15m": 1, "30m": 2, "1h": 4, "2h": 8, "4h": 16,
    "6h": 24, "8h": 32, "12h": 48, "1d": 96,
}
BASE_URL = "https://data.binance.vision/data/futures/um"
COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]
DEFAULT_SYMBOL = "BTCUSDT"


def utc_seconds(day):
    return int(datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc).timestamp())


def normalize_epoch_seconds(value):
    return _normalize_epoch_seconds(value)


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


def archive_url(kind, period, symbol):
    name = f"{symbol}-15m-{period}.zip"
    return f"{BASE_URL}/{kind}/klines/{symbol}/15m/{name}"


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


def save_resampled_datasets(frame, root, start_s, end_s, symbol=DEFAULT_SYMBOL):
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
        save_gzip(out.reset_index(drop=True), root / f"{symbol}_{timeframe}.csv.gz")



def download(start_text, end_text, output_root, symbol=DEFAULT_SYMBOL, refresh=False):
    symbol = symbol.upper()
    if not symbol.endswith("USDT") or not symbol[:-4].isalnum():
        raise ValueError(f"Unsupported USD-M symbol format: {symbol}")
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
    source_path = root / f"{symbol}_15m.csv.gz"
    if source_path.exists() and not refresh:
        raise FileExistsError(f"Refusing to overwrite existing dataset without --refresh: {source_path}")

    session, all_rows = make_session(), []
    manifest = {"symbol": symbol, "market": "BINANCE_USDM_FUTURES",
                "timestamp_unit": "unix_seconds",
                "start_utc_inclusive": start_text, "end_utc_exclusive": end_text,
                "source": "official Binance Vision futures/um archives",
                "archive_files": [], "status": "DOWNLOADING"}
    manifest_path = Path(output_root) / f"{symbol}_download_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    tasks = list(periods(start_day, end_day))
    completed_archives = 0
    archive_cache = Path(output_root) / "archive_cache"
    archive_cache.mkdir(parents=True, exist_ok=True)
    # Rebuild the manifest from the archives actually read in this attempt.
    manifest["archive_files"] = []

    def ingest_archive(kind, period):
        nonlocal completed_archives
        url = archive_url(kind, period, symbol)
        cached_archive = archive_cache / f"{kind}_{period}.zip"
        cache_hit = cached_archive.exists()
        if cache_hit:
            payload = cached_archive.read_bytes()
        else:
            response = session.get(url, timeout=90)
            response.raise_for_status()
            payload = response.content
        try:
            rows = parse_archive(payload)
        except (zipfile.BadZipFile, RuntimeError):
            if cache_hit:
                cached_archive.unlink(missing_ok=True)
                response = session.get(url, timeout=90)
                response.raise_for_status()
                payload = response.content
                rows = parse_archive(payload)
            else:
                raise
        if not cache_hit:
            temp_archive = cached_archive.with_suffix(".zip.partial")
            temp_archive.write_bytes(payload)
            temp_archive.replace(cached_archive)
        if not rows:
            raise RuntimeError(f"No valid rows in {kind} archive {period}")
        in_range = [row for row in rows if start_s <= row[0] < end_s]
        all_rows.extend(in_range)
        manifest["archive_files"].append({"kind": kind, "period": period,
                                          "url": url, "rows": len(rows),
                                          "rows_in_requested_range": len(in_range),
                                          "cache_hit": cache_hit})
        completed_archives += 1
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"Downloaded {completed_archives} archives (planned groups: {len(tasks)}): "
              f"{kind} {period}; rows_in_archive={len(rows):,}; "
              f"rows_in_range={len(in_range):,}", flush=True)

    for kind, period in tasks:
        if kind != "monthly":
            ingest_archive(kind, period)
            continue

        try:
            ingest_archive(kind, period)
        except requests.HTTPError as exc:
            if exc.response is None or exc.response.status_code != 404:
                raise
            # Binance Vision may publish the completed month's daily files before
            # its consolidated monthly ZIP. Fall back to daily archives only for
            # that missing monthly ZIP; all candles still pass the same coverage check.
            month_start = date.fromisoformat(f"{period}-01")
            next_month = date(month_start.year + (month_start.month == 12),
                              1 if month_start.month == 12 else month_start.month + 1, 1)
            print(f"Monthly archive {period} is not published (404); "
                  "trying official daily archives for that month.", flush=True)
            day = max(month_start, start_day)
            while day < min(next_month, end_day):
                ingest_archive("daily", day.isoformat())
                day += timedelta(days=1)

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
    save_resampled_datasets(frame, root, start_s, end_s, symbol)

    manifest.update({"status": "COMPLETE", "candles_15m": len(frame),
                     "first_timestamp": int(frame.timestamp.iloc[0]),
                     "last_timestamp": int(frame.timestamp.iloc[-1]),
                     "expected_candles_15m": expected})
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"status": "COMPLETE", "timestamp_unit": "unix_seconds",
                      "candles_15m": len(frame),
                      "first_timestamp": manifest["first_timestamp"],
                      "last_timestamp": manifest["last_timestamp"],
                      "datasets": [f"{symbol}_{tf}.csv.gz" for tf in TIMEFRAMES]}, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", required=True, help="UTC inclusive start date")
    parser.add_argument("--end", required=True, help="UTC exclusive end date")
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--symbol", default=DEFAULT_SYMBOL)
    parser.add_argument("--refresh", action="store_true",
                        help="Rebuild datasets from cached/downloaded official archives")
    args = parser.parse_args()
    print("Source: Binance USD-M Futures official Vision archives")
    print("Timestamp contract: Unix seconds only")
    print(f"UTC range: {args.start} inclusive to {args.end} exclusive", flush=True)
    download(args.start, args.end, args.output_root, args.symbol, args.refresh)


if __name__ == "__main__":
    main()
