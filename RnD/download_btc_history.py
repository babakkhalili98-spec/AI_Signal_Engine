"""Download closed Binance USD-M BTCUSDT candles; no trading or backtesting.

Run from repository root:
  python -m RnD.download_btc_history --interval 1h
  python -m RnD.download_btc_history --all-intervals
"""
import argparse
import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

INTERVALS = {
    "15m": 15, "30m": 30, "1h": 60, "2h": 120, "4h": 240,
    "6h": 360, "8h": 480, "12h": 720, "1d": 1440,
}
BASE_URL = "https://fapi.binance.com/fapi/v1/klines"
COLUMNS = [
    "open_time", "open", "high", "low", "close", "volume",
    "close_time", "quote_volume", "trades",
]


def utc_ms(date_text):
    return int(datetime.strptime(date_text, "%Y-%m-%d").replace(
        tzinfo=timezone.utc
    ).timestamp() * 1000)


def download_interval(interval, start_ms, end_ms, output_root):
    step_ms = INTERVALS[interval] * 60_000
    if start_ms % step_ms or end_ms % step_ms:
        raise ValueError(f"Date boundaries do not align with {interval}")

    folder = output_root / "binance_usdm" / "BTCUSDT"
    folder.mkdir(parents=True, exist_ok=True)
    start_label = datetime.fromtimestamp(start_ms / 1000, timezone.utc).strftime("%Y-%m-%d")
    end_label = datetime.fromtimestamp(end_ms / 1000, timezone.utc).strftime("%Y-%m-%d")
    destination = folder / f"BTCUSDT_{interval}_{start_label}_{end_label}.csv"
    partial = destination.with_suffix(".partial")

    if destination.exists() or partial.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing output: {destination} or {partial}"
        )

    cursor = start_ms
    count = 0
    expected = (end_ms - start_ms) // step_ms

    try:
        with partial.open("x", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(COLUMNS)
            while cursor < end_ms:
                params = urlencode({
                    "symbol": "BTCUSDT",
                    "interval": interval,
                    "startTime": cursor,
                    "endTime": end_ms - 1,
                    "limit": 1000,
                })
                request = Request(
                    f"{BASE_URL}?{params}",
                    headers={"User-Agent": "AI-Signal-Engine-Historical-Research/1.0"},
                )
                with urlopen(request, timeout=45) as response:
                    rows = json.load(response)
                if not isinstance(rows, list) or not rows:
                    raise RuntimeError(f"Binance returned no candles at {cursor}")

                for row in rows:
                    open_time = int(row[0])
                    if open_time != cursor:
                        raise RuntimeError(
                            f"Candle gap or unexpected timestamp: expected {cursor}, got {open_time}"
                        )
                    if open_time >= end_ms or int(row[6]) >= end_ms:
                        raise RuntimeError("Binance returned a candle outside requested range")
                    writer.writerow([
                        open_time, row[1], row[2], row[3], row[4], row[5],
                        row[6], row[7], row[8],
                    ])
                    cursor += step_ms
                    count += 1

                handle.flush()
                print(
                    f"{interval}: {count:,}/{expected:,} candles "
                    f"({100 * count / expected:.1f}%)",
                    flush=True,
                )
                time.sleep(0.25)

        partial.replace(destination)
        print(f"Saved: {destination} ({count:,} candles)", flush=True)
        return destination, count
    except Exception:
        print(
            f"Download incomplete. Partial data retained at: {partial}",
            flush=True,
        )
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval", choices=INTERVALS, default="1h")
    parser.add_argument("--all-intervals", action="store_true")
    parser.add_argument("--start", default="2024-01-01", help="UTC start date, inclusive")
    parser.add_argument("--end", default="2026-12-25", help="UTC end date, exclusive")
    parser.add_argument(
        "--output-root", default="data/historical",
        help="Output directory (default: data/historical)",
    )
    args = parser.parse_args()

    start_ms, end_ms = utc_ms(args.start), utc_ms(args.end)
    now_ms = int(time.time() * 1000)
    if start_ms >= end_ms or end_ms > now_ms:
        parser.error("Invalid date range: start must precede end and end cannot be in the future")

    root = Path(args.output_root)
    intervals = list(INTERVALS) if args.all_intervals else [args.interval]
    print(f"Symbol: BTCUSDT (Binance USD-M Futures)", flush=True)
    print(f"UTC range: {args.start} inclusive to {args.end} exclusive", flush=True)
    print(f"Output root: {root.resolve()}", flush=True)
    print("This downloads market data only; it does not backtest or place orders.", flush=True)

    for interval in intervals:
        download_interval(interval, start_ms, end_ms, root)


if __name__ == "__main__":
    main()
