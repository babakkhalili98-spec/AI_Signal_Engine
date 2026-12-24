"""Download and validate public Binance spot OHLCV history for R&D.

Data acquisition only: this module never creates signals or places orders.
All timestamps are UTC candle-open times. The requested end date is inclusive.
"""
from __future__ import annotations
import argparse
import gzip
import hashlib
import io
import zipfile
import json
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://api.binance.com/api/v3/klines"
DEFAULT_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT", "DOGEUSDT", "ADAUSDT", "TRXUSDT", "LINKUSDT", "LTCUSDT"]
DEFAULT_INTERVALS = ["15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d"]
COLUMNS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume", "trade_count", "taker_buy_base", "taker_buy_quote", "ignore"]
INTERVAL_MS = {"15m": 900000, "30m": 1800000, "1h": 3600000, "2h": 7200000, "4h": 14400000, "6h": 21600000, "8h": 28800000, "12h": 43200000, "1d": 86400000}

def _utc_ms(value: str, *, end_exclusive: bool = False) -> int:
    parsed = date.fromisoformat(value)
    dt = datetime.combine(parsed + (timedelta(days=1) if end_exclusive else timedelta()), datetime.min.time(), tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)

def make_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(total=5, connect=5, read=5, backoff_factor=0.7, status_forcelist=(429, 500, 502, 503, 504), allowed_methods=frozenset(["GET"]))
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.headers.update({"User-Agent": "AI-Signal-Engine-RnD/1.0"})
    return session

def download_archive(session: requests.Session, relative_path: str) -> bytes:
    """Try Binance Vision's canonical host and its documented S3 endpoint."""
    hosts = ["https://data.binance.vision", "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"]
    errors = []
    last_http_error = None
    for host in hosts:
        url = f"{host}/{relative_path}"
        try:
            response = session.get(url, timeout=90)
            response.raise_for_status()
            checksum = session.get(url + ".CHECKSUM", timeout=30)
            checksum.raise_for_status()
            expected = checksum.text.split()[0].lower()
            if hashlib.sha256(response.content).hexdigest() != expected:
                raise ValueError(f"Checksum mismatch for {relative_path} via {host}")
            return response.content
        except requests.HTTPError as exc:
            last_http_error = exc
            errors.append(f"{host}: {exc}")
        except requests.RequestException as exc:
            errors.append(f"{host}: {exc}")
    if last_http_error is not None and all("404" in item for item in errors if "HTTP" in item or "404" in item):
        raise last_http_error
    raise RuntimeError("All Binance archive hosts failed: " + " | ".join(errors))

def fetch_klines(session: requests.Session, symbol: str, interval: str, start_ms: int, end_ms: int, pause: float = 0.12) -> pd.DataFrame:
    """Read official monthly archives, then daily archives for partial months.
    Missing archives fail explicitly; today's incomplete UTC candle is excluded.
    """
    if interval not in INTERVAL_MS:
        raise ValueError(f"Unsupported interval: {interval}")
    step = INTERVAL_MS[interval]
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    end_ms = min(end_ms, now_ms // 86400000 * 86400000)
    cursor = start_ms
    rows = []
    while cursor < end_ms:
        dt = datetime.fromtimestamp(cursor / 1000, timezone.utc)
        next_month = datetime(dt.year + (dt.month == 12), dt.month % 12 + 1, 1, tzinfo=timezone.utc)
        month_end = int(next_month.timestamp() * 1000)
        monthly = dt.day == 1 and cursor % 86400000 == 0 and month_end <= end_ms
        if monthly:
            kind, stamp, stop = "monthly", dt.strftime("%Y-%m"), month_end
        else:
            kind, stamp, stop = "daily", dt.strftime("%Y-%m-%d"), min((cursor // 86400000 + 1) * 86400000, end_ms)
        name = f"{symbol}-{interval}-{stamp}.zip"
        relative = f"data/spot/{kind}/klines/{symbol}/{interval}/{name}"
        try:
            payload = download_archive(session, relative)
        except requests.HTTPError as exc:
            if not monthly or getattr(exc.response, "status_code", None) != 404:
                raise
            # Monthly publication may be delayed; use daily files instead.
            kind, stamp, stop = "daily", dt.strftime("%Y-%m-%d"), min((cursor // 86400000 + 1) * 86400000, end_ms)
            name = f"{symbol}-{interval}-{stamp}.zip"
            relative = f"data/spot/{kind}/klines/{symbol}/{interval}/{name}"
            payload = download_archive(session, relative)
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            members = [n for n in archive.namelist() if n.endswith(".csv")]
            if len(members) != 1:
                raise ValueError(f"Unexpected archive contents: {name}")
            with archive.open(members[0]) as stream:
                part = pd.read_csv(stream, header=None, names=COLUMNS)
        for row in part.itertuples(index=False, name=None):
            try:
                ts = int(row[0])
            except (ValueError, TypeError):
                if str(row[0]).lower() in ("open_time", "open time"):
                    continue
                raise
            if ts >= 100000000000000:
                ts //= 1000
            if cursor <= ts < stop:
                rows.append([ts, *row[1:]])
        cursor = stop
        time.sleep(pause)
    if not rows:
        return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])
    frame = pd.DataFrame(rows, columns=COLUMNS).sort_values("open_time")
    for col in ("open", "high", "low", "close", "volume"):
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    frame["timestamp"] = pd.to_datetime(frame["open_time"], unit="ms", utc=True)
    return frame[["timestamp", "open", "high", "low", "close", "volume"]].reset_index(drop=True)

def validate_frame(frame: pd.DataFrame, interval: str) -> dict[str, Any]:
    if frame.empty:
        return {"status": "FAILED", "reason": "EMPTY_DATA", "rows": 0, "gaps": 0}
    invalid = (frame[["open", "high", "low", "close", "volume"]].isna().any().any()
        or (frame["high"] < frame["low"]).any() or (frame["open"] > frame["high"]).any()
        or (frame["open"] < frame["low"]).any() or (frame["close"] > frame["high"]).any()
        or (frame["close"] < frame["low"]).any() or (frame["volume"] < 0).any())
    delta = frame["timestamp"].diff().dropna()
    gaps = int((delta > pd.Timedelta(milliseconds=INTERVAL_MS[interval])).sum())
    duplicates = int(frame["timestamp"].duplicated().sum())
    return {"status": "FAILED" if invalid or gaps or duplicates else "VALID",
        "reason": "INVALID_OHLCV" if invalid else ("TIME_GAPS" if gaps else ("DUPLICATES" if duplicates else None)),
        "rows": int(len(frame)), "gaps": gaps, "duplicates": duplicates,
        "first_timestamp": frame["timestamp"].iloc[0].isoformat(), "last_timestamp": frame["timestamp"].iloc[-1].isoformat()}

def collect(output: Path, start_date: str, end_date: str, symbols: list[str] | None = None, intervals: list[str] | None = None) -> dict[str, Any]:
    symbols = symbols or DEFAULT_SYMBOLS
    intervals = intervals or DEFAULT_INTERVALS
    start_ms, end_ms = _utc_ms(start_date), _utc_ms(end_date, end_exclusive=True)
    if start_ms >= end_ms:
        raise ValueError("start_date must be earlier than end_date")
    output.mkdir(parents=True, exist_ok=True)
    session = make_session()
    manifest: dict[str, Any] = {"provider": "Binance Spot public archive", "market": "spot", "start_date": start_date, "end_date_inclusive": end_date, "symbols": symbols, "timeframes": intervals, "retrieved_at": datetime.now(timezone.utc).isoformat(), "data_only_no_orders": True, "datasets": {}}
    for symbol in symbols:
        for interval in intervals:
            key = f"{symbol}_{interval}"
            try:
                frame = fetch_klines(session, symbol, interval, start_ms, end_ms)
                quality = validate_frame(frame, interval)
                expected_end = min(end_ms, int(datetime.now(timezone.utc).timestamp() * 1000) // 86400000 * 86400000)
                if not frame.empty:
                    first = int(frame["timestamp"].iloc[0].timestamp() * 1000)
                    last = int(frame["timestamp"].iloc[-1].timestamp() * 1000)
                    if first != start_ms or last + INTERVAL_MS[interval] != expected_end:
                        quality.update(status="FAILED", reason="INCOMPLETE_BOUNDARIES")
            except Exception as exc:
                frame = pd.DataFrame()
                quality = {"status": "FAILED", "reason": str(exc), "rows": 0, "gaps": 0}
            target = output / f"{key}.csv.gz"
            if not frame.empty:
                with gzip.open(target, "wt", encoding="utf-8", newline="") as stream:
                    frame.to_csv(stream, index=False)
                quality["file"] = target.name
            manifest["datasets"][key] = quality
            (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            print(f"{key}: {quality['status']} ({quality['rows']} candles, {quality['gaps']} gaps)", flush=True)
    manifest["overall_status"] = "VALID" if manifest["datasets"] and all(x["status"] == "VALID" for x in manifest["datasets"].values()) else "REVIEW_REQUIRED"
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default="2024-01-01")
    parser.add_argument("--end", default=date.today().isoformat(), help="Inclusive UTC calendar date")
    parser.add_argument("--output", default="artifacts/binance_history")
    args = parser.parse_args()
    result = collect(Path(args.output), args.start, args.end)
    print(f"Dataset status: {result['overall_status']}")
    if result["overall_status"] != "VALID":
        raise SystemExit(2)

if __name__ == "__main__":
    main()
