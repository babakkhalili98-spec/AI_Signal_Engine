"""Adapters for the implemented classic, harmonic and candlestick engines.

The adapters emit causal boolean events for the R&D combination pipeline.
They do not place orders or modify operational signal scores.
"""
from __future__ import annotations

import pandas as pd

from signal_engine.classic_pattern_engine import ClassicPatternEngine
from signal_engine.harmonic_engine import HarmonicEngine
from signal_engine.candlestick_engine import CandlestickEngine

CLASSIC_NAMES = (
    "DOUBLE_TOP", "TRIPLE_TOP", "DOUBLE_BOTTOM", "TRIPLE_BOTTOM",
    "HEAD_AND_SHOULDERS", "INVERSE_HEAD_AND_SHOULDERS",
    "SYMMETRICAL_TRIANGLE", "RISING_WEDGE", "FALLING_WEDGE",
    "CHANNEL_BREAKOUT", "RECTANGLE", "BULL_FLAG", "BEAR_FLAG",
    "CUP_AND_HANDLE",
)
HARMONIC_NAMES = ("GARTLEY", "BAT", "BUTTERFLY", "CRAB", "DEEP_CRAB", "CYPHER", "SHARK")
CANDLE_NAMES = (
    "HAMMER", "SHOOTING_STAR", "BULLISH_ENGULFING", "BEARISH_ENGULFING",
    "MORNING_STAR", "EVENING_STAR", "PIERCING_LINE", "DARK_CLOUD_COVER",
    "THREE_WHITE_SOLDIERS", "THREE_BLACK_CROWS",
)


def _series(index, values):
    return pd.Series(values, index=index, dtype=bool)


def pattern_event_sets(frame: pd.DataFrame, *, window: int = 180) -> dict[str, dict[str, pd.Series]]:
    """Evaluate confirmed pattern engines on trailing data ending at each bar."""
    if window < 60:
        raise ValueError("window must be at least 60 candles")
    required = ("open", "high", "low", "close")
    if any(column not in frame for column in required):
        raise ValueError("OHLC columns are required")
    ordered = frame.sort_values("timestamp", kind="stable") if "timestamp" in frame else frame
    index = ordered.index
    data = ordered[list(required) + (["volume"] if "volume" in ordered else [])].to_dict("records")
    classic_engine, harmonic_engine, candle_engine = ClassicPatternEngine(), HarmonicEngine(), CandlestickEngine()

    names = {
        **{f"classic_pattern_{name.lower()}": ("classic_patterns", name) for name in CLASSIC_NAMES},
        **{f"harmonic_pattern_{name.lower()}": ("harmonics", name) for name in HARMONIC_NAMES},
        **{f"candlestick_pattern_{name.lower()}": ("candlesticks", name) for name in CANDLE_NAMES},
    }
    signals = {key: {"BUY": [False]*len(data), "SELL": [False]*len(data)} for key in names}

    for i in range(len(data)):
        prefix = data[max(0, i-window+1):i+1]
        if len(prefix) >= classic_engine.MIN_CANDLES:
            result = classic_engine.analyze("", "", prefix)
            if result and result.get("valid") and result.get("direction") in ("BUY", "SELL"):
                for item in result.get("patterns", []):
                    key = f"classic_pattern_{str(item.get('pattern', '')).lower()}"
                    if key in signals:
                        signals[key][result["direction"]][i] = True
                selected = result.get("pattern")
                key = f"classic_pattern_{str(selected or '').lower()}"
                if key in signals:
                    signals[key][result["direction"]][i] = True

        if len(prefix) >= harmonic_engine.MIN_CANDLES:
            result = harmonic_engine.analyze("", "", prefix)
            if result and result.get("valid") and result.get("direction") in ("BUY", "SELL"):
                for pattern in result.get("patterns", []):
                    key = f"harmonic_pattern_{str(pattern).lower()}"
                    if key in signals:
                        signals[key][result["direction"]][i] = True

        if len(prefix) >= 5:
            result = candle_engine.analyze("", "", prefix)
            if result and result.get("direction") in ("BUY", "SELL"):
                pattern_names = result.get("patterns") or [result.get("pattern", result.get("reason", ""))]
                aliases = {
                    "HAMMER": "hammer", "SHOOTING_STAR": "shooting_star",
                    "BULLISH_ENGULFING": "bullish_engulfing",
                    "BEARISH_ENGULFING": "bearish_engulfing",
                    "MORNING_STAR": "morning_star", "EVENING_STAR": "evening_star",
                    "PIERCING_LINE": "piercing_line", "DARK_CLOUD_COVER": "dark_cloud_cover",
                    "THREE_WHITE_SOLDIERS": "three_white_soldiers",
                    "THREE_BLACK_CROWS": "three_black_crows",
                }
                for pattern_name in pattern_names:
                    pattern = str(pattern_name).upper().replace(" ", "_")
                    key = f"candlestick_pattern_{aliases.get(pattern, '')}"
                    if key in signals:
                        signals[key][result["direction"]][i] = True

    return {
        key: {"BUY": _series(index, values["BUY"]), "SELL": _series(index, values["SELL"])}
        for key, values in signals.items()
    }
