"""Stage-2 research: cross-family indicator pairs plus independent helper filters.
Research only. Validation ranks candidates; OOS is held out and never used to select.
"""
import argparse
import gzip
import json
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from RnD.canonical_candle_reader import CanonicalCandleReader
from RnD.research_events import _event_sets, TIMEFRAMES, HORIZONS, MIN_EVENTS
from RnD.research_catalog import EVENT_PREFIX_TO_FAMILY, family_for_event

FAMILY_PREFIXES = tuple(EVENT_PREFIX_TO_FAMILY)
TOP_PER_FAMILY = 5
TOP_PAIRS_FOR_HELPERS = 20


def family(name):
    return family_for_event(name)

def metrics(values):
    values = values.dropna()
    if len(values) == 0:
        return {"samples": 0, "mean_forward_return": None,
                "median_forward_return": None, "hit_rate": None}
    return {
        "samples": int(len(values)),
        "mean_forward_return": float(values.mean()),
        "median_forward_return": float(values.median()),
        "hit_rate": float((values > 0).mean()),
    }


def split_metrics(mask, signed, bounds):
    result = {}
    for split, (left, right) in bounds.items():
        result[split] = metrics(signed.iloc[left:right][mask.iloc[left:right]])
    return result


def helper_masks(frame):
    close, high, low, volume = (
        frame["close"], frame["high"], frame["low"], frame["volume"]
    )
    typical = (high + low + close) / 3
    vol_mean = volume.rolling(20, min_periods=20).mean()
    volume_ratio = volume / vol_mean.replace(0, np.nan)

    prev_close = close.shift(1)
    tr = pd.concat([
        high - low, (high - prev_close).abs(), (low - prev_close).abs()
    ], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    atr_pct = atr / close
    atr_rank = atr_pct.rolling(100, min_periods=50).rank(pct=True)

    ema50 = close.ewm(span=50, adjust=False, min_periods=50).mean()
    ema50_slope = ema50.pct_change(5)
    adx_period = 14
    up, down = high.diff(), -low.diff()
    plus_dm = up.where((up > down) & (up > 0), 0.0)
    minus_dm = down.where((down > up) & (down > 0), 0.0)
    plus_di = 100 * plus_dm.ewm(alpha=1/adx_period, adjust=False, min_periods=adx_period).mean() / atr
    minus_di = 100 * minus_dm.ewm(alpha=1/adx_period, adjust=False, min_periods=adx_period).mean() / atr
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    adx = dx.ewm(alpha=1/adx_period, adjust=False, min_periods=adx_period).mean()

    stoch_low = low.rolling(14, min_periods=14).min()
    stoch_high = high.rolling(14, min_periods=14).max()
    stoch_k = 100 * (close - stoch_low) / (stoch_high - stoch_low).replace(0, np.nan)
    stoch_d = stoch_k.rolling(3, min_periods=3).mean()
    # Elliott remains an explicitly labelled directional wave proxy, not a
    # subjective five-wave count; it is evaluated as a helper filter only.
    wave_up = (close > close.shift(5)) & (close.shift(5) > close.shift(10)) & (close.shift(10) > close.shift(15))
    wave_down = (close < close.shift(5)) & (close.shift(5) < close.shift(10)) & (close.shift(10) < close.shift(15))

    variants = {}
    for multiplier in (1.25, 1.5, 2.0, 2.5, 3.0):
        variants[f"volume_surge_{str(multiplier).replace('.', 'p')}x"] = volume_ratio >= multiplier
    for period in (5, 9, 14, 21, 30):
        ema = close.ewm(span=period, adjust=False, min_periods=period).mean()
        slope = ema.pct_change(max(2, period//5))
        variants[f"ema_{period}_uptrend"] = (close > ema) & (slope > 0)
        variants[f"ema_{period}_downtrend"] = (close < ema) & (slope < 0)
    for period in (10, 20, 30, 50):
        sma = close.rolling(period, min_periods=period).mean()
        variants[f"sma_{period}_uptrend"] = (close > sma) & (sma > sma.shift(3))
        variants[f"sma_{period}_downtrend"] = (close < sma) & (sma < sma.shift(3))
    for period in (7, 10, 14, 20, 28):
        up, down = high.diff(), -low.diff()
        plus_dm = up.where((up > down) & (up > 0), 0.0)
        minus_dm = down.where((down > up) & (down > 0), 0.0)
        plus_di = 100 * plus_dm.ewm(alpha=1/period, adjust=False, min_periods=period).mean() / atr
        minus_di = 100 * minus_dm.ewm(alpha=1/period, adjust=False, min_periods=period).mean() / atr
        dx = 100 * (plus_di-minus_di).abs() / (plus_di+minus_di).replace(0, np.nan)
        adx = dx.ewm(alpha=1/period, adjust=False, min_periods=period).mean()
        for threshold in (15, 20, 25, 30, 35):
            variants[f"adx{period}_strength{threshold}_buy"] = (adx >= threshold) & (plus_di > minus_di)
            variants[f"adx{period}_strength{threshold}_sell"] = (adx >= threshold) & (minus_di > plus_di)
    for period in (5, 9, 14, 21):
        stoch_low = low.rolling(period, min_periods=period).min()
        stoch_high = high.rolling(period, min_periods=period).max()
        k = 100*(close-stoch_low)/(stoch_high-stoch_low).replace(0, np.nan)
        for smooth in (3, 5):
            d = k.rolling(smooth, min_periods=smooth).mean()
            variants[f"stochastic_{period}_{smooth}_buy"] = (k > d) & (k < 60)
            variants[f"stochastic_{period}_{smooth}_sell"] = (k < d) & (k > 40)
    for period in (5, 10, 14, 20, 30):
        roc = close.pct_change(period)
        variants[f"momentum_{period}_buy"] = roc > 0
        variants[f"momentum_{period}_sell"] = roc < 0
    for period in (10, 14, 20, 30, 40):
        mean = typical.rolling(period, min_periods=period).mean()
        mad = typical.rolling(period, min_periods=period).apply(lambda x: float(np.mean(np.abs(x-np.mean(x)))), raw=True)
        cci = (typical-mean)/(0.015*mad.replace(0, np.nan))
        variants[f"cci_{period}_buy"] = cci < -100
        variants[f"cci_{period}_sell"] = cci > 100
    # Directional Elliott-wave proxy is explicitly labelled as a mechanical trend proxy.
    for lag in (3, 5, 8, 13):
        variants[f"elliott_proxy_{lag}_buy"] = close > close.shift(lag)
        variants[f"elliott_proxy_{lag}_sell"] = close < close.shift(lag)
    return variants

def screen(reader, symbol, tf):
    frame = pd.DataFrame(reader.load_candles(symbol, tf, validate_gaps=True))
    frame = frame.sort_values("timestamp", kind="stable").reset_index(drop=True)
    if len(frame) < 250:
        return {"status": "INSUFFICIENT_CANDLES"}
    n = len(frame)
    a, b = int(n * .6), int(n * .8)
    events = _event_sets(frame)
    helpers = helper_masks(frame)
    close = frame["close"]
    output = {}

    for direction in ("BUY", "SELL"):
        masks = {
            name: dirs[direction].fillna(False).astype(bool)
            for name, dirs in events.items()
        }
        for horizon in HORIZONS:
            signed = close.shift(-horizon) / close - 1
            if direction == "SELL":
                signed = -signed
            bounds = {
                "train": (0, max(0, a-horizon)),
                "validation": (a, max(a, b-horizon)),
                "oos": (b, max(b, n-horizon)),
            }

            # Select at most five variants from each family using train+validation only.
            selected_by_family = {}
            single_stats = {}
            for name, mask in masks.items():
                m = split_metrics(mask, signed, bounds)
                single_stats[name] = m
                tr, va = m["train"], m["validation"]
                if min(tr["samples"], va["samples"]) < MIN_EVENTS:
                    continue
                if tr["median_forward_return"] is None or va["median_forward_return"] is None:
                    continue
                if tr["median_forward_return"] <= 0 or va["median_forward_return"] <= 0:
                    continue
                selected_by_family.setdefault(family(name), []).append(
                    (va["median_forward_return"], name)
                )
            selected = {}
            for fam, candidates in selected_by_family.items():
                selected[fam] = [
                    name for _, name in sorted(candidates, reverse=True)[:TOP_PER_FAMILY]
                ]

            pair_rows = []
            families = sorted(selected)
            for fam_a, fam_b in combinations(families, 2):
                for name_a in selected[fam_a]:
                    for name_b in selected[fam_b]:
                        pair_mask = masks[name_a] & masks[name_b]
                        m = split_metrics(pair_mask, signed, bounds)
                        if min(m["train"]["samples"], m["validation"]["samples"]) < MIN_EVENTS:
                            continue
                        pair_rows.append({
                            "indicators": [name_a, name_b],
                            "families": [fam_a, fam_b],
                            "logic": "AND",
                            "metrics": m,
                        })

            # Rank pairs on validation only; OOS remains untouched for final reporting.
            pair_rows.sort(
                key=lambda x: (
                    x["metrics"]["validation"]["median_forward_return"] is not None,
                    x["metrics"]["validation"]["median_forward_return"] or -1,
                    x["metrics"]["validation"]["samples"],
                ), reverse=True
            )
            helper_rows = []
            for pair in pair_rows[:TOP_PAIRS_FOR_HELPERS]:
                base_mask = masks[pair["indicators"][0]] & masks[pair["indicators"][1]]
                for helper_name, helper in helpers.items():
                    helper_mask = base_mask & helper.fillna(False).astype(bool)
                    m = split_metrics(helper_mask, signed, bounds)
                    if min(m["train"]["samples"], m["validation"]["samples"]) < MIN_EVENTS:
                        continue
                    helper_rows.append({
                        "indicators": pair["indicators"],
                        "helper_filter": helper_name,
                        "logic": "INDICATOR_A_AND_INDICATOR_B_AND_HELPER",
                        "metrics": m,
                    })
            helper_rows.sort(
                key=lambda x: (
                    x["metrics"]["validation"]["median_forward_return"] is not None,
                    x["metrics"]["validation"]["median_forward_return"] or -1,
                    x["metrics"]["validation"]["samples"],
                ), reverse=True
            )
            output[f"{direction}_{horizon}"] = {
                "selected_single_variants_by_family": selected,
                "single_variant_metrics": single_stats,
                "pair_count": len(pair_rows),
                "pairs": pair_rows,
                "pair_plus_helper_count": len(helper_rows),
                "pair_plus_helpers": helper_rows,
                "selection_policy": "TRAIN_AND_VALIDATION_ONLY; OOS_HELD_OUT",
            }
    return {
        "status": "DONE", "symbol": symbol, "timeframe": tf,
        "candle_count": n,
        "first_timestamp": int(frame["timestamp"].iloc[0]),
        "last_timestamp": int(frame["timestamp"].iloc[-1]),
        "results": output,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="data/historical/binance_vision_100_all")
    parser.add_argument("--output", default="data/research/unified/stage_2")
    parser.add_argument("--symbols", nargs="*")
    parser.add_argument("--timeframes", nargs="*", default=TIMEFRAMES)
    args = parser.parse_args()
    manifest = json.loads(Path("RnD/binance_vision_universe_100.json").read_text())
    symbols = [str(x).upper() for x in (args.symbols or manifest["symbols"])]
    reader = CanonicalCandleReader(
        args.root, market="CRYPTO", asset_class="CRYPTO", provider="BINANCE_SPOT"
    )
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    status = []
    for symbol in symbols:
        for tf in args.timeframes:
            try:
                result = screen(reader, symbol, tf)
            except Exception as exc:
                result = {"status": "ERROR", "error": f"{type(exc).__name__}: {exc}"}
            with gzip.open(out / f"{symbol}_{tf}.json.gz", "wt", encoding="utf-8") as f:
                json.dump(result, f, allow_nan=False)
            status.append({
                "symbol": symbol, "timeframe": tf, "status": result["status"],
                "candles": result.get("candle_count", 0),
                "first_timestamp": result.get("first_timestamp"),
                "last_timestamp": result.get("last_timestamp"),
            })
    (out / "status.json").write_text(json.dumps(status, indent=2))
    summary = {
        "stage": "TWO_INDICATORS_PLUS_HELPERS",
        "scope": {"symbols": symbols, "timeframes": args.timeframes,
                  "directions": ["BUY", "SELL"], "horizons_bars": HORIZONS},
        "valid_pairs": sum(x["status"] == "DONE" for x in status),
        "rejected_pairs": sum(x["status"] != "DONE" for x in status),
        "selection_policy": "Per family top five; train and validation only; OOS held out.",
        "helper_filters": list(helper_masks(pd.DataFrame({
            "close": pd.Series([1.0]*200), "high": pd.Series([1.0]*200),
            "low": pd.Series([1.0]*200), "volume": pd.Series([1.0]*200)
        })).keys()),
        "research_only": True,
        "orders_or_production_changes": False,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
