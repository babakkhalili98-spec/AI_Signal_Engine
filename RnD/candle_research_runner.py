"""Forecast-only candle research sweep. No orders, simulated positions or PnL.

Evaluates simple, predeclared indicator events against future candle returns.
Results are research evidence only and never update operational DNA or scores.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from RnD.canonical_candle_reader import CanonicalCandleReader
from RnD.dna_conflict_checker import annotate_candidates
from RnD.market_regime import market_regime

TIMEFRAMES = ["15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d"]
HORIZONS = [1, 3, 6, 12]
MIN_EVENTS = 30


def _rsi(close: pd.Series, period: int) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = gain / loss.replace(0, float("nan"))
    result = 100 - (100 / (1 + rs))
    result = result.mask((loss == 0) & (gain > 0), 100.0)
    return result.mask((loss == 0) & (gain == 0), 50.0)


def _event_sets(frame: pd.DataFrame) -> dict[str, dict[str, pd.Series]]:
    close = frame["close"]
    events: dict[str, dict[str, pd.Series]] = {}
    for fast, slow in ((5, 20), (10, 30), (20, 50)):
        f = close.ewm(span=fast, adjust=False, min_periods=slow).mean()
        s = close.ewm(span=slow, adjust=False, min_periods=slow).mean()
        key = f"ema_cross_fast_{fast}_slow_{slow}"
        events[key] = {"BUY": f > s, "SELL": f < s}
    for period in (7, 9, 14, 18, 21):
        rsi = _rsi(close, period)
        for threshold in (25, 30, 35, 40):
            events[f"rsi_{period}_oversold_{threshold}"] = {
                "BUY": rsi < threshold, "SELL": pd.Series(False, index=frame.index)
            }
        for threshold in (60, 65, 70, 75):
            events[f"rsi_{period}_overbought_{threshold}"] = {
                "BUY": pd.Series(False, index=frame.index), "SELL": rsi > threshold
            }
    # Simple moving-average crossovers: standalone parameter variants.
    for fast, slow in ((5, 20), (10, 30), (20, 50), (50, 100)):
        f = close.rolling(fast, min_periods=fast).mean()
        s = close.rolling(slow, min_periods=slow).mean()
        events[f"sma_cross_fast_{fast}_slow_{slow}"] = {
            "BUY": f > s, "SELL": f < s
        }

    # MACD line/signal crossovers with explicitly varied parameter sets.
    for fast, slow, signal in ((8, 21, 5), (12, 26, 9), (19, 39, 9)):
        macd = (close.ewm(span=fast, adjust=False, min_periods=slow).mean()
                - close.ewm(span=slow, adjust=False, min_periods=slow).mean())
        sig = macd.ewm(span=signal, adjust=False, min_periods=signal).mean()
        events[f"macd_{fast}_{slow}_{signal}"] = {
            "BUY": (macd > sig) & (macd.shift(1) <= sig.shift(1)),
            "SELL": (macd < sig) & (macd.shift(1) >= sig.shift(1))
        }

    # Momentum: rate-of-change threshold variants, evaluated directionally.
    for period in (5, 10, 20):
        roc = close.pct_change(periods=period) * 100
        for threshold in (0.0, 0.5, 1.0):
            events[f"momentum_roc_{period}_threshold_{threshold}"] = {
                "BUY": roc > threshold, "SELL": roc < -threshold
            }

    # CCI variants. Conventional +/-100 and wider +/-150 thresholds.
    typical = (frame["high"] + frame["low"] + close) / 3
    for period in (14, 20, 30):
        mean = typical.rolling(period, min_periods=period).mean()
        mad = typical.rolling(period, min_periods=period).apply(
            lambda x: float(abs(x - x.mean()).mean()), raw=True
        )
        cci = (typical - mean) / (0.015 * mad.replace(0, float("nan")))
        for threshold in (100, 150):
            events[f"cci_{period}_{threshold}"] = {
                "BUY": cci < -threshold, "SELL": cci > threshold
            }

    # ADX/DMI: trend direction and strength are separate parameter variants.
    high, low = frame["high"], frame["low"]
    up = high.diff()
    down = -low.diff()
    plus_dm = up.where((up > down) & (up > 0), 0.0)
    minus_dm = down.where((down > up) & (down > 0), 0.0)
    tr = pd.concat([
        high - low, (high - frame["close"].shift()).abs(),
        (low - frame["close"].shift()).abs()
    ], axis=1).max(axis=1)
    for period in (14, 20):
        atr = tr.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
        plus_di = 100 * plus_dm.ewm(alpha=1 / period, adjust=False, min_periods=period).mean() / atr
        minus_di = 100 * minus_dm.ewm(alpha=1 / period, adjust=False, min_periods=period).mean() / atr
        dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, float("nan"))
        adx = dx.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
        for threshold in (15, 20, 25):
            strong = adx > threshold
            events[f"adx_dmi_{period}_strength_{threshold}"] = {
                "BUY": strong & (plus_di > minus_di),
                "SELL": strong & (minus_di > plus_di)
            }

    for period in (20, 50):
        mean = close.rolling(period, min_periods=period).mean()
        std = close.rolling(period, min_periods=period).std(ddof=0)
        z = (close - mean) / std.replace(0, float("nan"))
        for threshold in (1.5, 2.0):
            events[f"bollinger_{period}_z_{threshold}"] = {
                "BUY": z < -threshold, "SELL": z > threshold
            }
    return events


def _metric(values: pd.Series) -> dict[str, Any]:
    values = values.dropna()
    n = int(len(values))
    if not n:
        return {"samples": 0, "mean_forward_return": None,
                "median_forward_return": None, "directional_hit_rate": None}
    return {
        "samples": n,
        "mean_forward_return": float(values.mean()),
        "median_forward_return": float(values.median()),
        "directional_hit_rate": float((values > 0).mean()),
    }


def evaluate_symbol(reader: CanonicalCandleReader, symbol: str, timeframe: str) -> list[dict]:
    rows = reader.load_candles(symbol, timeframe, validate_gaps=True)
    frame = pd.DataFrame(rows)
    if len(frame) < 250:
        return []
    frame = frame.sort_values("timestamp", kind="stable").reset_index(drop=True)
    n = len(frame)
    train_end, validation_end = int(n * 0.6), int(n * 0.8)
    events = _event_sets(frame)
    regime = market_regime(frame['close'])
    results = []
    close = frame["close"]
    for tool, directions in events.items():
        for direction, event in directions.items():
            selected = event.fillna(False)
            regimes = ("BULL", "BEAR", "RANGE") if tool.startswith("rsi_") else ("ALL",)
            for regime_name in regimes:
                regime_selected = selected if regime_name == "ALL" else selected & regime.eq(regime_name)
                for horizon in HORIZONS:
                    # Forward returns are labels only; they are never used to place trades.
                    forward = close.shift(-horizon) / close - 1
                    signed = forward if direction == "BUY" else -forward
                    valid = regime_selected & signed.notna()
                    # Purge the final horizon bars from each split so labels
                    # never consume prices from the following chronological split.
                    for split, left, right in (
                        ("train", 0, max(0, train_end - horizon)),
                        ("validation", train_end, max(train_end, validation_end - horizon)),
                        ("oos", validation_end, max(validation_end, n - horizon)),
                    ):
                        values = signed.iloc[left:right][valid.iloc[left:right]]
                        metrics = _metric(values)
                        results.append({
                            "symbol": symbol, "timeframe": timeframe,
                            "direction": direction, "tool": tool, "regime": regime_name,
                            "horizon_bars": horizon, "split": split, **metrics,
                            "evidence_status": "INSUFFICIENT_SAMPLE" if metrics["samples"] < MIN_EVENTS else "RESEARCH_ONLY",
                        })
    return results



def build_research_scope_matrix(symbols: list[str], timeframes: list[str]) -> list[dict]:
    """Create independent research slots; this is NOT a live scoring configuration."""
    return [
        {
            "symbol": symbol,
            "timeframe": timeframe,
            "direction": direction,
            "research_status": "PENDING_RESEARCH",
            "minimum_score_candidate": None,
            "candidate_weights": None,
            "live_score_affected": False,
        }
        for symbol in symbols
        for timeframe in timeframes
        for direction in ("BUY", "SELL")
    ]

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="data/historical/binance_vision_100_all")
    parser.add_argument("--symbols", nargs="*", default=None)
    parser.add_argument("--timeframes", nargs="*", default=TIMEFRAMES)
    parser.add_argument("--output", default="data/research/candle_baseline")
    args = parser.parse_args()
    manifest = json.loads(Path("RnD/binance_vision_universe_100.json").read_text())
    symbols = [str(x).upper() for x in (args.symbols or manifest["symbols"])]
    reader = CanonicalCandleReader(
        args.root, market="CRYPTO", asset_class="CRYPTO", provider="BINANCE_SPOT"
    )
    all_results = []
    coverage = []
    for symbol in symbols:
        for timeframe in args.timeframes:
            try:
                rows = reader.load_candles(symbol, timeframe, validate_gaps=True)
                coverage.append({"symbol": symbol, "timeframe": timeframe,
                                 "candles": len(rows), "status": "VALID"})
                all_results.extend(evaluate_symbol(reader, symbol, timeframe))
            except Exception as exc:
                coverage.append({"symbol": symbol, "timeframe": timeframe,
                                 "candles": 0, "status": "REJECTED",
                                 "error": f"{type(exc).__name__}: {exc}"})
    # Build reviewable evidence candidates. These are NOT conclusions and are
    # never inserted into DNA automatically. The same candidate is identified
    # by its scope and measured split metrics so approvals cannot drift silently.
    grouped: dict[tuple, dict] = {}
    for row in all_results:
        key = (row["symbol"], row["timeframe"], row["direction"],
               row["tool"], row["horizon_bars"], row.get("regime", "ALL"))
        grouped.setdefault(key, {})[row["split"]] = row
    review_candidates = []
    for key, splits in grouped.items():
        train, validation, oos = (splits.get(name) for name in
                                  ("train", "validation", "oos"))
        if not train or not validation or not oos:
            continue
        if min(train["samples"], validation["samples"], oos["samples"]) < MIN_EVENTS:
            continue
        scope = {
            "symbol": key[0], "timeframe": key[1], "direction": key[2],
            "tool": key[3], "horizon_bars": key[4], "regime": key[5],
        }
        metrics = {
            name: {metric: splits[name].get(metric) for metric in
                   ("samples", "mean_forward_return", "median_forward_return",
                    "directional_hit_rate")}
            for name in ("train", "validation", "oos")
        }
        fingerprint_source = json.dumps(
            {"scope": scope, "metrics": metrics}, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        )
        proposal_id = hashlib.sha256(fingerprint_source.encode()).hexdigest()[:16]
        review_candidates.append({
            "proposal_id": proposal_id, "scope": scope, "metrics": metrics,
            "review_status": "CANDIDATE_FOR_USER_REVIEW",
            "dna_status": "NOT_TRANSFERRED",
            "interpretation": (
                "Candidate only: split metrics are descriptive forward-return "
                "statistics, not proof of predictive edge or a trading rule."
            ),
        })
    dna_conflict_report = annotate_candidates(
        review_candidates, Path("data/research/dna_evidence")
    )
    review_candidates.sort(
        key=lambda item: (
            item["metrics"]["oos"]["mean_forward_return"] is not None,
            item["metrics"]["oos"]["mean_forward_return"] or float("-inf"),
        ), reverse=True,
    )

    evidence_dir = Path("data/research/dna_evidence")
    research_dna_registry = []
    if evidence_dir.exists():
        for evidence_path in sorted(evidence_dir.glob("*.json")):
            try:
                evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if evidence.get("record_type") == "APPROVED_RESEARCH_DNA_EVIDENCE":
                research_dna_registry.append({
                    "proposal_id": evidence.get("proposal_id", evidence_path.stem),
                    "approved_by": evidence.get("approved_by"),
                    "approved_at": evidence.get("approved_at"),
                    "imported_at": evidence.get("imported_at"),
                    "scope": evidence.get("scope", {}),
                    "metrics": evidence.get("metrics", {}),
                    "dna_status": evidence.get("dna_status", "ACTIVE"),
                    "supersedes_proposal_id": evidence.get("supersedes_proposal_id"),
                    "production_activation": evidence.get(
                        "production_activation",
                        "PROHIBITED_WITHOUT_SEPARATE_EXPLICIT_APPROVAL",
                    ),
                })

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    # Research-only matrix: independent slots, not a dynamic/live score model.
    score_scopes = build_research_scope_matrix(symbols, args.timeframes)
    payload = {
        "run_id": f"candle-baseline-{stamp}",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "scope": {"symbols": symbols, "timeframes": args.timeframes,
                  "directions": ["BUY", "SELL"], "horizons_bars": HORIZONS},
        "method": "standalone single-indicator parameter screening per symbol/timeframe/direction; forward-return labels; chronological 60/20/20 split",
        "score_policy": "RESEARCH_ONLY; operational fixed scoring remains unchanged",
        "execution_mode": "SINGLE_INDICATOR_SCREENING_ONLY_NO_COMBINATIONS_NO_ORDERS_NO_SIMULATED_POSITIONS",
        "dna_state": "RESEARCH_ONLY_AWAITING_USER_APPROVAL",
        "dna_transfer_policy": "EACH_FINDING_REQUIRES_EXPLICIT_USER_APPROVAL",
        "coverage": coverage,
        "score_research_scopes": score_scopes,
        "results": all_results,
        "summary": {
            "asset_timeframe_pairs": len(coverage),
            "valid_pairs": sum(x["status"] == "VALID" for x in coverage),
            "rejected_pairs": sum(x["status"] == "REJECTED" for x in coverage),
            "evaluations": len(all_results),
        },
    }
    path = output / f"{payload['run_id']}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, allow_nan=False)
    summary_path = output / "latest_summary.json"
    summary_path.write_text(json.dumps({
        "run_id": payload["run_id"],
        "created_at": payload["created_at"],
        "scope": payload["scope"],
        "method": payload["method"],
        "execution_mode": payload["execution_mode"],
        "dna_state": payload["dna_state"],
        "dna_transfer_policy": payload["dna_transfer_policy"],
        "summary": payload["summary"],
        "coverage": coverage,
        "score_policy": "RESEARCH_ONLY; operational fixed scoring remains unchanged",
        "score_research_scope_count": len(score_scopes),
        "score_research_scopes": score_scopes,
        "review_candidate_count": len(review_candidates),
        "dna_conflict_report": dna_conflict_report,
        "research_dna_registry_count": len(research_dna_registry),
        "research_dna_registry": research_dna_registry,
        "review_candidates": review_candidates[:50],
        "review_notice": (
            "These are candidates for human review, not confirmed conclusions. "
            "No candidate enters research DNA until its proposal_id is explicitly "
            "approved by the owner. Approval transfers evidence to research DNA only; "
            "it never activates production DNA or changes live scores."
        ),
        "report_artifact": path.name,
    }, indent=2), encoding="utf-8")
    print(json.dumps({**payload["summary"], "report": str(path),
                      "summary_file": str(summary_path)}, indent=2))


if __name__ == "__main__":
    main()
