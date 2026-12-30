"""Audit Binance USD-M perpetual listings and complete 15m Vision archive coverage."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta
import json
from pathlib import Path
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

EXCHANGE_INFO = "https://fapi.binance.com/fapi/v1/exchangeInfo"
VISION = "https://data.binance.vision/data/futures/um"
DEFAULT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "ZECUSDT",
    "BNBUSDT", "DOGEUSDT", "NEARUSDT", "TRXUSDT", "UNIUSDT",
    "ADAUSDT", "LTCUSDT", "SUIUSDT", "LINKUSDT", "ARBUSDT",
    "ZILUSDT", "INJUSDT", "AVAXUSDT", "AAVEUSDT", "BCHUSDT",
]


def expected_archives(year: int, today: date | None = None) -> list[tuple[str, str]]:
    today = today or date.today()
    if year < 2024 or year > 2026:
        raise ValueError("supported research years are 2024-2026")
    if year > today.year:
        return []
    end = date(year + 1, 1, 1)
    if year == today.year:
        end = today
    if end <= date(year, 1, 1):
        return []
    result = []
    month = date(year, 1, 1)
    while month < end:
        next_month = date(month.year + (month.month == 12),
                          1 if month.month == 12 else month.month + 1, 1)
        if month >= date(year, 1, 1) and next_month <= end:
            result.append(("monthly", month.strftime("%Y-%m")))
        else:
            day = max(month, date(year, 1, 1))
            while day < min(next_month, end):
                result.append(("daily", day.isoformat()))
                day += timedelta(days=1)
        month = next_month
    return result


def archive_url(symbol: str, kind: str, period: str) -> str:
    filename = f"{symbol}-15m-{period}.zip"
    return f"{VISION}/{kind}/klines/{symbol}/15m/{filename}"


def _head(url: str) -> tuple[str, int, str | None]:
    session = requests.Session()
    retry = Retry(total=3, connect=3, read=3, backoff_factor=0.3,
                  status_forcelist=(408, 429, 500, 502, 503, 504),
                  allowed_methods=frozenset(["HEAD"]))
    session.mount("https://", HTTPAdapter(max_retries=retry))
    try:
        response = session.head(url, timeout=25, allow_redirects=True)
        return url, response.status_code, None
    except requests.RequestException as exc:
        return url, 0, str(exc)


def audit(symbols: list[str], years: list[int], today: date | None = None) -> dict:
    response = requests.get(EXCHANGE_INFO, timeout=30)
    response.raise_for_status()
    contracts = {
        item["symbol"]: item for item in response.json().get("symbols", [])
        if item.get("contractType") == "PERPETUAL"
        and item.get("quoteAsset") == "USDT"
        and item.get("status") == "TRADING"
    }
    checks = []
    work = []
    for symbol in symbols:
        contract = contracts.get(symbol)
        for year in years:
            periods = expected_archives(year, today)
            if contract:
                for kind, period in periods:
                    work.append((symbol, year, kind, period,
                                 archive_url(symbol, kind, period)))
            else:
                checks.append({"symbol": symbol, "year": year,
                               "contract_status": "NOT_TRADING_USDT_PERPETUAL",
                               "archive_status": "NOT_CHECKED",
                               "missing_archives": [], "error_archives": []})
    found = {}
    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = {pool.submit(_head, item[4]): item for item in work}
        for future in as_completed(futures):
            item = futures[future]
            url, status, error = future.result()
            found[(item[0], item[1], item[2], item[3])] = (status, error, url)

    for symbol in symbols:
        contract = contracts.get(symbol)
        if not contract:
            continue
        for year in years:
            periods = expected_archives(year, today)
            missing, errors = [], []
            for kind, period in periods:
                status, error, url = found[(symbol, year, kind, period)]
                entry = {"period": period, "kind": kind, "url": url, "status_code": status}
                if status == 404:
                    missing.append(entry)
                elif status != 200:
                    entry["error"] = error or f"HTTP {status}"
                    errors.append(entry)
            checks.append({
                "symbol": symbol, "year": year,
                "contract_status": "TRADING_USDT_PERPETUAL",
                "contract_onboard_date": contract.get("onboardDate"),
                "archive_status": "COMPLETE" if not missing and not errors else
                                  ("INCOMPLETE" if missing else "ERROR"),
                "expected_archive_count": len(periods),
                "available_archive_count": len(periods) - len(missing) - len(errors),
                "missing_archives": missing, "error_archives": errors,
            })
    eligible = [f"{x['symbol']}:{x['year']}" for x in checks
                if x["contract_status"] == "TRADING_USDT_PERPETUAL"
                and x["archive_status"] == "COMPLETE"]
    return {
        "schema_version": 1, "market": "BINANCE_USDM_FUTURES",
        "timestamp_unit": "unix_seconds", "checks": checks,
        "eligible_tasks": eligible,
        "ineligible_tasks": [f"{x['symbol']}:{x['year']}" for x in checks
                             if f"{x['symbol']}:{x['year']}" not in eligible],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--symbols", nargs="+", default=DEFAULT_SYMBOLS)
    parser.add_argument("--years", nargs="+", type=int, default=[2024, 2025, 2026])
    parser.add_argument("--output", default="usdm_universe_coverage_audit.json")
    args = parser.parse_args()
    result = audit(args.symbols, args.years)
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(path),
                      "eligible_tasks": len(result["eligible_tasks"]),
                      "ineligible_tasks": result["ineligible_tasks"]}, indent=2))


if __name__ == "__main__":
    main()
