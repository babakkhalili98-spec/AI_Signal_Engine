"""Resumable Gate.io Spot history collector: up to 1000 x 15m candles per API request.

Public market-data endpoint only. No account keys, trading, or order endpoints.
Each invocation saves immutable compressed chunks and a cursor so GitHub Actions
can resume safely on its next scheduled run.
"""
from __future__ import annotations

import argparse
import gzip
import json
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://api.gateio.ws/api/v4/spot/candlesticks"
SYMBOLS = ["BTC_USDT", "ETH_USDT", "BNB_USDT", "XRP_USDT", "SOL_USDT",
           "DOGE_USDT", "ADA_USDT", "TRX_USDT", "LINK_USDT", "LTC_USDT"]
SOURCE_INTERVAL = "15m"
STEP_SECONDS = 900
BATCH_CANDLES = 1000
TARGET_INTERVALS = {
    "15m": "15min", "30m": "30min", "1h": "1h", "2h": "2h",
    "4h": "4h", "6h": "6h", "8h": "8h", "12h": "12h", "1d": "1D",
}
COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]


def utc_start(day: str) -> int:
    return int(datetime.combine(date.fromisoformat(day), datetime.min.time(),
                                tzinfo=timezone.utc).timestamp())


def effective_end(end_day: str) -> int:
    requested = utc_start(end_day) + 86400
    now = int(datetime.now(timezone.utc).timestamp())
    return min(requested, (now // STEP_SECONDS) * STEP_SECONDS)


def make_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(total=5, connect=5, read=5, backoff_factor=1,
                  status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=frozenset(["GET"]))
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = "AI-Signal-Engine-RnD/1.0"
    session.headers["Accept"] = "application/json"
    return session


def fetch_batch(session: requests.Session, symbol: str, left: int, right: int) -> pd.DataFrame:
    params = {"currency_pair": symbol, "interval": SOURCE_INTERVAL,
              "from": left, "to": right, "limit": BATCH_CANDLES}
    response = session.get(BASE_URL, params=params, timeout=40)
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list):
        raise RuntimeError(f"Unexpected Gate response for {symbol}: {str(payload)[:300]}")
    rows = []
    for item in payload:
        if len(item) < 7:
            raise RuntimeError(f"Unexpected candle shape for {symbol}: {item}")
        ts = int(item[0])
        if left <= ts < right + 1 and ts % STEP_SECONDS == 0:
            # Gate order: timestamp, quote volume, close, high, low, open, base volume.
            rows.append([ts, float(item[5]), float(item[3]), float(item[4]),
                         float(item[2]), float(item[6])])
    frame = pd.DataFrame(rows, columns=COLUMNS)
    if not frame.empty:
        frame = frame.drop_duplicates("timestamp").sort_values("timestamp")
    return frame


def load_manifest(root: Path, start_day: str, end_day: str, start_ts: int, end_ts: int, symbols: list[str], batch_candles: int) -> dict:
    path = root / "progress.json"
    if path.exists():
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if (manifest.get("start_date") != start_day or manifest.get("end_date_inclusive") != end_day
                or manifest.get("symbols") != symbols or manifest.get("batch_size_candles") != batch_candles):
            raise RuntimeError("Existing Gate dataset has different date bounds; refusing to mix datasets.")
        return manifest
    return {
        "provider": "Gate.io public Spot API v4",
        "market": "spot",
        "source_interval": SOURCE_INTERVAL,
        "batch_size_candles": batch_candles,
        "start_date": start_day,
        "end_date_inclusive": end_day,
        "requested_start_utc": start_ts,
        "effective_end_utc": end_ts,
        "symbols": symbols,
        "timeframes": list(TARGET_INTERVALS),
        "data_only_no_orders": True,
        "status": "COLLECTING",
        "symbols_progress": {
            symbol: {"cursor_to_utc": end_ts, "complete": False,
                     "batches": 0, "candles": 0, "error": None}
            for symbol in symbols
        },
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def save_manifest(root: Path, manifest: dict) -> None:
    manifest["updated_at"] = datetime.now(timezone.utc).isoformat()
    (root / "progress.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def collect_cycle(root: Path, start_day: str, end_day: str,
                  batches_per_symbol: int, pause: float, symbols: list[str], batch_candles: int) -> dict:
    start_ts = utc_start(start_day)
    end_ts = effective_end(end_day)
    if end_ts <= start_ts:
        raise ValueError("No complete 15m candles exist in the requested date range.")
    root.mkdir(parents=True, exist_ok=True)
    chunks_root = root / "chunks"
    chunks_root.mkdir(exist_ok=True)
    manifest = load_manifest(root, start_day, end_day, start_ts, end_ts, symbols, batch_candles)
    # Keep the original effective end stable across resumed runs.
    end_ts = int(manifest["effective_end_utc"])
    session = make_session()

    for symbol in symbols:
        state = manifest["symbols_progress"][symbol]
        if state["complete"] or state.get("error"):
            continue
        symbol_dir = chunks_root / symbol
        symbol_dir.mkdir(parents=True, exist_ok=True)
        for _ in range(batches_per_symbol):
            cursor = int(state["cursor_to_utc"])
            if cursor <= start_ts:
                state["complete"] = True
                break
            left = max(start_ts, cursor - batch_candles * STEP_SECONDS)
            right = cursor - 1
            try:
                frame = fetch_batch(session, symbol, left, right)
                if frame.empty:
                    state["error"] = f"EMPTY_BATCH at [{left}, {right}]"
                    break
                first_ts = int(frame["timestamp"].min())
                last_ts = int(frame["timestamp"].max())
                # The API window must not silently truncate or skip its requested edge.
                if last_ts < cursor - STEP_SECONDS:
                    state["error"] = f"RIGHT_EDGE_GAP expected {cursor - STEP_SECONDS}, got {last_ts}"
                    break
                chunk_path = symbol_dir / f"{first_ts}_{last_ts}.csv.gz"
                if not chunk_path.exists():
                    with gzip.open(chunk_path, "wt", encoding="utf-8", newline="") as stream:
                        frame.to_csv(stream, index=False)
                state["cursor_to_utc"] = first_ts
                state["batches"] += 1
                state["candles"] += len(frame)
                if first_ts <= start_ts:
                    state["complete"] = True
                print(f"{symbol}: batch {state['batches']} | {len(frame)} candles | "
                      f"cursor={state['cursor_to_utc']} | complete={state['complete']}", flush=True)
                save_manifest(root, manifest)
                time.sleep(pause)
            except Exception as exc:
                state["error"] = f"{type(exc).__name__}: {exc}"
                print(f"{symbol}: ERROR {state['error']}", flush=True)
                break
        save_manifest(root, manifest)

    all_complete = all(v["complete"] for v in manifest["symbols_progress"].values())
    any_errors = any(v.get("error") for v in manifest["symbols_progress"].values())
    manifest["status"] = "RAW_COLLECTION_COMPLETE" if all_complete else (
        "BLOCKED_REVIEW_REQUIRED" if any_errors else "COLLECTING")
    if all_complete:
        build_timeframes(root, manifest)
        manifest["status"] = "VALIDATION_REQUIRED"
    save_manifest(root, manifest)
    return manifest


def build_timeframes(root: Path, manifest: dict) -> None:
    final_root = root / "datasets"
    final_root.mkdir(exist_ok=True)
    quality = {}
    start_ts = int(manifest["requested_start_utc"])
    end_ts = int(manifest["effective_end_utc"])
    for symbol in manifest["symbols"]:
        files = sorted((root / "chunks" / symbol).glob("*.csv.gz"))
        frames = [pd.read_csv(path, compression="gzip") for path in files]
        base = pd.concat(frames, ignore_index=True).drop_duplicates("timestamp").sort_values("timestamp")
        base["timestamp"] = pd.to_datetime(base["timestamp"], unit="s", utc=True)
        base = base.set_index("timestamp")
        delta = base.index.to_series().diff().dropna()
        gaps = int((delta > pd.Timedelta(minutes=15)).sum())
        bad = (base[["open", "high", "low", "close", "volume"]].isna().any().any()
               or (base["high"] < base["low"]).any() or (base["volume"] < 0).any())
        for tf, rule in TARGET_INTERVALS.items():
            if tf == "15m":
                result = base.copy()
            else:
                result = base.resample(rule, origin="epoch", label="left", closed="left").agg(
                    {"open": "first", "high": "max", "low": "min",
                     "close": "last", "volume": "sum"}).dropna()
                step = pd.Timedelta(rule)
                result = result[(result.index >= pd.to_datetime(start_ts, unit="s", utc=True))
                                & ((result.index + step) <= pd.to_datetime(end_ts, unit="s", utc=True))]
            key = f"{symbol}_{tf}"
            output = result.copy()
            output.insert(0, "timestamp", output.index)
            target = final_root / f"{key}.csv.gz"
            with gzip.open(target, "wt", encoding="utf-8", newline="") as stream:
                output.to_csv(stream, index=False)
            quality[key] = {"rows": int(len(result)), "gaps_in_15m_source": gaps,
                            "invalid_ohlcv": bool(bad), "file": str(target.relative_to(root))}
    manifest["datasets"] = quality
    manifest["quality_status"] = (
        "REVIEW_REQUIRED" if any(x["invalid_ohlcv"] or x["gaps_in_15m_source"] for x in quality.values())
        else "STRUCTURAL_CHECKS_PASSED")
    manifest["note"] = "Structural checks only; research anti-lookahead and coverage review remain required."


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default="2024-01-01")
    parser.add_argument("--end", default="2026-12-24")
    parser.add_argument("--output", default="data/historical/gate")
    parser.add_argument("--batches-per-symbol", type=int, default=4)
    parser.add_argument("--pause", type=float, default=0.15)
    parser.add_argument("--batch-candles", type=int, default=1000)
    parser.add_argument("--symbols", default=",".join(SYMBOLS))
    args = parser.parse_args()
    if not 1 <= args.batches_per_symbol <= 20:
        raise ValueError("batches-per-symbol must be between 1 and 20")
    result = collect_cycle(Path(args.output), args.start, args.end,
                           args.batches_per_symbol, args.pause)
    print("Gate history status:", result["status"])
    if result["status"] == "BLOCKED_REVIEW_REQUIRED":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
