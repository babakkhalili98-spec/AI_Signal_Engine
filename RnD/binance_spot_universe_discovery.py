"""Discover liquid Binance Spot USDT pairs and probe 3-year archive availability.

This writes candidates only. It never changes the production collector universe.
"""
from __future__ import annotations

import concurrent.futures
import json
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE = "https://data-api.binance.vision"
VISION = "https://data.binance.vision"
OUT = Path("RnD/binance_spot_universe_candidates.json")
EXCLUDED_BASES = {
    "USDC", "FDUSD", "TUSD", "USDP", "DAI", "BUSD", "USDE", "USDS",
    "EUR", "TRY", "BRL", "GBP", "AUD", "BIDR", "IDRT", "UAH", "RUB",
}
LEVERAGED_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR")
EXCLUDED_PREFIXES = ("WBTC", "WETH")


def session() -> requests.Session:
    s = requests.Session()
    retry = Retry(total=4, connect=4, read=4, backoff_factor=0.8,
                  status_forcelist=(408, 429, 500, 502, 503, 504),
                  allowed_methods=frozenset(["GET"]))
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.headers["User-Agent"] = "AI-Signal-Engine-Research/1.0"
    return s


def archive_probe(symbol: str) -> dict:
    s = session()
    checks = {}
    for period in ("2024-01", "2026-11"):
        url = f"{VISION}/data/spot/monthly/klines/{symbol}/15m/{symbol}-15m-{period}.zip"
        try:
            r = s.head(url, timeout=20, allow_redirects=True)
            checks[period] = {"http_status": r.status_code,
                              "content_length": int(r.headers.get("Content-Length", 0))}
        except requests.RequestException as exc:
            checks[period] = {"error": f"{type(exc).__name__}: {exc}"}
    return checks


def main() -> None:
    s = session()
    info = s.get(f"{BASE}/api/v3/exchangeInfo", timeout=45)
    info.raise_for_status()
    ticker = s.get(f"{BASE}/api/v3/ticker/24hr", timeout=45)
    ticker.raise_for_status()
    tickers = {x["symbol"]: x for x in ticker.json() if isinstance(x, dict) and "symbol" in x}

    candidates = []
    for item in info.json().get("symbols", []):
        symbol = item.get("symbol", "")
        base = item.get("baseAsset", "")
        if item.get("status") != "TRADING" or item.get("quoteAsset") != "USDT":
            continue
        if item.get("isSpotTradingAllowed") is False:
            continue
        if base in EXCLUDED_BASES or base.startswith(EXCLUDED_PREFIXES):
            continue
        if base.endswith(LEVERAGED_SUFFIXES):
            continue
        t = tickers.get(symbol)
        if not t:
            continue
        try:
            quote_volume = float(t.get("quoteVolume", 0))
            trade_count = int(t.get("count", 0))
        except (TypeError, ValueError):
            continue
        if quote_volume <= 0:
            continue
        candidates.append({
            "symbol": symbol,
            "base_asset": base,
            "quote_asset": "USDT",
            "quote_volume_24h_usdt": quote_volume,
            "trade_count_24h": trade_count,
        })

    candidates.sort(key=lambda x: x["quote_volume_24h_usdt"], reverse=True)
    candidates = candidates[:100]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        probes = list(pool.map(lambda x: archive_probe(x["symbol"]), candidates))
    for item, probe in zip(candidates, probes):
        item["archive_probe"] = probe
        item["full_start_candidate"] = probe.get("2024-01", {}).get("http_status") == 200
        item["recent_archive_available"] = probe.get("2026-11", {}).get("http_status") == 200

    result = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "Binance public Spot exchangeInfo + 24h ticker; archive checks via data.binance.vision",
        "selection": "Top 100 by 24h USDT quote volume after active Spot and basic stablecoin/leveraged/wrapped filters. Candidate list only; manual quality review required.",
        "production_universe_changed": False,
        "candidate_count": len(candidates),
        "full_start_candidates": sum(x["full_start_candidate"] for x in candidates),
        "recent_archive_candidates": sum(x["recent_archive_available"] for x in candidates),
        "candidates": candidates,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("generated_at", "candidate_count", "full_start_candidates", "recent_archive_candidates")}, indent=2))
    if len(candidates) < 80:
        raise SystemExit("Insufficient candidate symbols returned; production universe unchanged.")


if __name__ == "__main__":
    main()
