"""Audit historical Binance USD-M perpetual archive coverage without geo-restricted REST metadata.

For historical R&D, the official Vision futures/um archive is the source of truth.
Canonical USDT symbols (without a dated-contract expiry suffix) are checked directly
against every required 15m archive. This deliberately verifies historical archive
availability, not whether a contract is currently listed/tradable today.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

VISION = "https://data.binance.vision/data/futures/um"
DEFAULT_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT",
    "TRXUSDT", "HYPEUSDT", "ZECUSDT", "LEOUSDT", "XMRUSDT",
]
CANONICAL_USDT_PERPETUAL = re.compile(r"^[A-Z0-9]+USDT$")


def expected_archives(year: int, today: date | None = None) -> list[tuple[str, str]]:
    today = today or datetime.now(timezone.utc).date()
    if year < 2024 or year > 2026:
        raise ValueError("supported research years are 2024-2026")
    if year > today.year:
        return []
    end = date(year + 1, 1, 1)
    if year == today.year:
        # Exclude the current UTC day; only fully completed UTC days are eligible.
        end = today
    if end <= date(year, 1, 1):
        return []
    result = []
    month = date(year, 1, 1)
    while month < end:
        next_month = date(month.year + (month.month == 12),
                          1 if month.month == 12 else month.month + 1, 1)
        if next_month <= end:
            result.append(("monthly", month.strftime("%Y-%m")))
        else:
            day = month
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
    retry = Retry(total=3, connect=3, read=3, backoff_factor=0.5,
                  status_forcelist=(408, 429, 500, 502, 503, 504),
                  allowed_methods=frozenset(["HEAD"]),
                  respect_retry_after_header=True)
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = "AI-Signal-Engine-USD-M-Futures-RnD/1.1"
    try:
        response = session.head(url, timeout=30, allow_redirects=True)
        return url, response.status_code, None
    except requests.RequestException as exc:
        return url, 0, str(exc)


def audit(symbols: list[str], years: list[int], today: date | None = None) -> dict:
    checks = []
    work = []
    for symbol in symbols:
        canonical = bool(CANONICAL_USDT_PERPETUAL.fullmatch(symbol))
        for year in years:
            periods = expected_archives(year, today)
            if canonical:
                for kind, period in periods:
                    work.append((symbol, year, kind, period,
                                 archive_url(symbol, kind, period)))
            else:
                checks.append({
                    "symbol": symbol, "year": year,
                    "contract_status": "INVALID_NON_CANONICAL_USDT_PERPETUAL_SYMBOL",
                    "archive_status": "NOT_CHECKED",
                    "expected_archive_count": len(periods),
                    "available_archive_count": 0,
                    "missing_archives": [], "error_archives": [],
                })

    found = {}
    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = {pool.submit(_head, item[4]): item for item in work}
        for future in as_completed(futures):
            item = futures[future]
            url, status, error = future.result()
            found[(item[0], item[1], item[2], item[3])] = (status, error, url)

    for symbol in symbols:
        if not CANONICAL_USDT_PERPETUAL.fullmatch(symbol):
            continue
        for year in years:
            periods = expected_archives(year, today)
            missing, errors = [], []
            for kind, period in periods:
                status, error, url = found[(symbol, year, kind, period)]
                entry = {"period": period, "kind": kind, "url": url,
                         "status_code": status}
                if status == 404:
                    missing.append(entry)
                elif status != 200:
                    entry["error"] = error or f"HTTP {status}"
                    errors.append(entry)
            archive_status = ("COMPLETE" if not missing and not errors else
                              ("INCOMPLETE" if missing else "ERROR"))
            checks.append({
                "symbol": symbol, "year": year,
                # The futures/um namespace plus canonical non-expiry symbol confirms
                # the historical USD-M perpetual archive, not current listing status.
                "contract_status": "CANONICAL_USDT_PERPETUAL_ARCHIVE_SYMBOL",
                "contract_validation_source": "OFFICIAL_BINANCE_VISION_FUTURES_UM_ARCHIVE",
                "archive_status": archive_status,
                "expected_archive_count": len(periods),
                "available_archive_count": len(periods) - len(missing) - len(errors),
                "missing_archives": missing, "error_archives": errors,
            })

    eligible = [f"{x['symbol']}:{x['year']}" for x in checks
                if x["contract_status"] == "CANONICAL_USDT_PERPETUAL_ARCHIVE_SYMBOL"
                and x["archive_status"] == "COMPLETE"]
    ineligible = [f"{x['symbol']}:{x['year']}" for x in checks
                  if f"{x['symbol']}:{x['year']}" not in eligible]
    return {
        "schema_version": 2,
        "market": "BINANCE_USDM_FUTURES",
        "validation_scope": "HISTORICAL_USDM_PERPETUAL_ARCHIVE_COVERAGE_NOT_CURRENT_LISTING_STATUS",
        "timestamp_unit": "unix_seconds",
        "checks": checks,
        "eligible_tasks": eligible,
        "ineligible_tasks": ineligible,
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
    print(json.dumps({
        "output": str(path),
        "eligible_tasks": len(result["eligible_tasks"]),
        "ineligible_tasks": result["ineligible_tasks"],
        "validation_scope": result["validation_scope"],
    }, indent=2))


if __name__ == "__main__":
    main()
