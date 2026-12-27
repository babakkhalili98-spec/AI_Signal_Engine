"""Download Binance USD-M Futures historical klines into a GitHub Actions artifact.

Research data only. No API keys, account access, or order endpoints are used.
"""
from __future__ import annotations

import argparse
import io
import json
import time
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

BASE = "https://data.binance.vision/data/futures/um"
TIMEFRAMES = ("15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d")
INTERVAL_MS = {
    "15m": 900_000, "30m": 1_800_000, "1h": 3_600_000,
    "2h": 7_200_000, "4h": 14_400_000, "6h": 21_600_000,
    "8h": 28_800_000, "12h": 43_200_000, "1d": 86_400_000,
}
COLUMNS = [
    "open_time", "open", "high", "low", "close", "volume",
    "close_time", "quote_volume", "trades", "taker_buy_base",
    "taker_buy_quote", "ignore",
]


def month_starts(start: date, end: date):
    cur = date(start.year, start.month, 1)
    last = date(end.year, end.month, 1)
    while cur <= last:
        yield cur
        cur = date(cur.year + (cur.month == 12), 1 if cur.month == 12 else cur.month + 1, 1)


def read_zip(session: requests.Session, url: str):
    response = session.get(url, timeout=90)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        csv_names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if not csv_names:
            raise RuntimeError(f"Archive contains no CSV: {url}")
        with archive.open(csv_names[0]) as stream:
            frame = pd.read_csv(stream, header=None)
    if frame.shape[1] < 6:
        raise RuntimeError(f"Unexpected kline column count in {url}: {frame.shape[1]}")
    if frame.shape[1] < len(COLUMNS):
        frame = frame.iloc[:, :6].copy()
        frame.columns = COLUMNS[:6]
    else:
        frame = frame.iloc[:, :len(COLUMNS)].copy()
        frame.columns = COLUMNS
    return frame


def fetch_daily_fallback(session, symbol, interval, month, end_exclusive):
    month_end = (pd.Timestamp(month) + pd.offsets.MonthBegin(1)).date()
    last_day = min(month_end - timedelta(days=1), end_exclusive - timedelta(days=1),
                   datetime.now(timezone.utc).date())
    pieces = []
    day = month
    while day <= last_day:
        url = f"{BASE}/daily/klines/{symbol}/{interval}/{symbol}-{interval}-{day:%Y-%m-%d}.zip"
        frame = read_zip(session, url)
        if frame is None:
            # A missing current/future daily file may simply not have been published yet.
            if day < datetime.now(timezone.utc).date():
                raise RuntimeError(f"Missing daily archive for historical date: {url}")
        else:
            pieces.append(frame)
        day += timedelta(days=1)
    return pieces


def download_one(session, symbol, interval, start, end_exclusive, out_dir):
    chunks = []
    for month in month_starts(start, end_exclusive):
        month_end = (pd.Timestamp(month) + pd.offsets.MonthBegin(1)).date()
        if month == datetime.now(timezone.utc).date().replace(day=1):
            chunks.extend(fetch_daily_fallback(session, symbol, interval, month, end_exclusive))
            continue
        url = f"{BASE}/monthly/klines/{symbol}/{interval}/{symbol}-{interval}-{month:%Y-%m}.zip"
        frame = read_zip(session, url)
        if frame is not None:
            chunks.append(frame)
        else:
            chunks.extend(fetch_daily_fallback(session, symbol, interval, month, end_exclusive))

    if not chunks:
        raise RuntimeError(f"No archive data downloaded for {symbol} {interval}")
    data = pd.concat(chunks, ignore_index=True)
    for col in ("open_time", "close_time", "trades"):
        if col in data:
            data[col] = pd.to_numeric(data[col], errors="coerce")
    for col in ("open", "high", "low", "close", "volume"):
        data[col] = pd.to_numeric(data[col], errors="coerce")

    start_ms = int(pd.Timestamp(start, tz="UTC").timestamp() * 1000)
    end_ms = int(pd.Timestamp(end_exclusive, tz="UTC").timestamp() * 1000)
    now_ms = int(time.time() * 1000)
    data = data.dropna(subset=["open_time", "open", "high", "low", "close"])
    data = data.drop_duplicates("open_time").sort_values("open_time")
    data = data[(data.open_time >= start_ms) & (data.open_time < end_ms)]
    if "close_time" in data:
        data = data[data.close_time < now_ms]
    data = data.reset_index(drop=True)

    if data.empty:
        raise RuntimeError(f"Empty filtered data for {symbol} {interval}")
    gaps = pd.Series(data.open_time).diff().dropna()
    irregular = int((gaps != INTERVAL_MS[interval]).sum())
    if irregular:
        raise RuntimeError(
            f"{symbol} {interval}: {irregular} missing/irregular candle intervals. "
            "Data is not silently gap-filled."
        )

    target = out_dir / symbol / f"{interval}.csv"
    target.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(target, index=False)
    first = pd.to_datetime(data.open_time.iloc[0], unit="ms", utc=True).isoformat()
    last = pd.to_datetime(data.open_time.iloc[-1], unit="ms", utc=True).isoformat()
    print(f"OK {symbol} {interval}: {len(data)} candles | {first} -> {last}", flush=True)
    return {"symbol": symbol, "timeframe": interval, "candles": len(data),
            "first_open_utc": first, "last_open_utc": last, "file": str(target)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbols", default="",
                        help="Comma-separated override; blank uses the checked-in top-100 universe")
    parser.add_argument("--start", default="2024-01-01")
    parser.add_argument("--end", default=None, help="Exclusive UTC date; defaults to tomorrow")
    parser.add_argument("--out", default="data/binance_usdm_klines")
    args = parser.parse_args()

    start = date.fromisoformat(args.start)
    end_exclusive = date.fromisoformat(args.end) if args.end else (
        datetime.now(timezone.utc).date() + timedelta(days=1)
    )
    if end_exclusive <= start:
        raise SystemExit("--end must be later than --start")

    if args.symbols.strip():
        symbols = sorted({item.strip().upper() for item in args.symbols.split(",") if item.strip()})
    else:
        universe_path = Path("RnD/config/usdm_top100_symbols.json")
        if not universe_path.exists():
            raise SystemExit(f"Missing symbol universe file: {universe_path}")
        universe = json.loads(universe_path.read_text(encoding="utf-8"))
        symbols = [item["symbol"] for item in universe["symbols"]]
        if len(symbols) != 100:
            raise SystemExit(f"Expected 100 symbols in default universe, found {len(symbols)}")
    if not symbols:
        raise SystemExit("At least one symbol is required")

    out_dir = Path(args.out)
    session = requests.Session()
    session.headers.update({"User-Agent": "AI-Signal-Engine-RnD-Downloader/1.0"})
    manifest = []
    total = len(symbols) * len(TIMEFRAMES)
    completed = 0
    for symbol in symbols:
        for interval in TIMEFRAMES:
            manifest.append(download_one(session, symbol, interval, start, end_exclusive, out_dir))
            completed += 1
            print(f"PROGRESS {completed}/{total}", flush=True)

    pd.DataFrame(manifest).to_csv(out_dir / "manifest.csv", index=False)
    print(f"DOWNLOAD COMPLETE: {completed} symbol/timeframe datasets", flush=True)


if __name__ == "__main__":
    main()
