"""Deterministic OHLC chart-pattern research.

Outputs are candidate annotations for a chart overlay, not trade signals.
All pivots are confirmed only after right-hand candles have closed.
"""
from __future__ import annotations

from math import isfinite


def _candles(rows):
    clean = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        try:
            high = float(row.get("high", row.get("High")))
            low = float(row.get("low", row.get("Low")))
            close = float(row.get("close", row.get("Close")))
        except (TypeError, ValueError):
            continue
        if not all(isfinite(x) for x in (high, low, close)) or low <= 0 or high < low:
            continue
        clean.append({"high": high, "low": low, "close": close})
    return clean


def confirmed_pivots(rows, left=2, right=2):
    """Return confirmed swing points with zero-based candle indexes."""
    candles = _candles(rows)
    if left < 1 or right < 1:
        raise ValueError("left and right must be positive")
    pivots = []
    for i in range(left, len(candles) - right):
        window = candles[i-left:i+right+1]
        current = candles[i]
        if current["high"] >= max(x["high"] for x in window):
            pivots.append({"index": i, "kind": "high", "price": current["high"]})
        if current["low"] <= min(x["low"] for x in window):
            pivots.append({"index": i, "kind": "low", "price": current["low"]})
    return sorted(pivots, key=lambda x: (x["index"], x["kind"]))


def _near(a, b, tolerance):
    midpoint = (abs(a) + abs(b)) / 2
    return midpoint > 0 and abs(a - b) / midpoint <= tolerance


def detect_chart_patterns(rows, *, tolerance=0.015, left=2, right=2):
    """Detect basic reversal structures and return chart-ready annotations."""
    if not 0 < tolerance <= 0.1:
        raise ValueError("tolerance must be in (0, 0.1]")
    candles = _candles(rows)
    pivots = confirmed_pivots(candles, left=left, right=right)
    found = []

    highs = [p for p in pivots if p["kind"] == "high"]
    lows = [p for p in pivots if p["kind"] == "low"]

    for first, second in zip(highs, highs[1:]):
        if second["index"] - first["index"] < 3 or not _near(first["price"], second["price"], tolerance):
            continue
        between = [p for p in lows if first["index"] < p["index"] < second["index"]]
        if between:
            neckline = min(between, key=lambda p: p["price"])
            found.append({
                "pattern": "double_top", "bias": "bearish",
                "points": [first, neckline, second],
                "neckline": neckline["price"],
                "invalidation": max(first["price"], second["price"]),
                "confidence": "candidate",
                "evidence": "two confirmed swing highs at similar prices",
            })

    for first, second in zip(lows, lows[1:]):
        if second["index"] - first["index"] < 4 or not _near(first["price"], second["price"], tolerance):
            continue
        between = [p for p in highs if first["index"] < p["index"] < second["index"]]
        if between:
            neckline = max(between, key=lambda p: p["price"])
            found.append({
                "pattern": "double_bottom", "bias": "bullish",
                "points": [first, neckline, second],
                "neckline": neckline["price"],
                "invalidation": min(first["price"], second["price"]),
                "confidence": "candidate",
                "evidence": "two confirmed swing lows at similar prices",
            })

    alternating = []
    for pivot in pivots:
        if alternating and alternating[-1]["kind"] == pivot["kind"]:
            if (pivot["price"] > alternating[-1]["price"] if pivot["kind"] == "high"
                    else pivot["price"] < alternating[-1]["price"]):
                alternating[-1] = pivot
        else:
            alternating.append(pivot)
    for i in range(len(alternating) - 4):
        seq = alternating[i:i+5]
        if [p["kind"] for p in seq] == ["high", "low", "high", "low", "high"]:
            left_shoulder, head, right_shoulder = seq[0], seq[2], seq[4]
            if head["price"] > left_shoulder["price"] and head["price"] > right_shoulder["price"] and _near(left_shoulder["price"], right_shoulder["price"], tolerance):
                found.append({
                    "pattern": "head_and_shoulders", "bias": "bearish",
                    "points": seq, "invalidation": head["price"],
                    "confidence": "candidate",
                    "evidence": "higher central swing high with similar shoulders",
                })
        if [p["kind"] for p in seq] == ["low", "high", "low", "high", "low"]:
            left_shoulder, head, right_shoulder = seq[0], seq[2], seq[4]
            if head["price"] < left_shoulder["price"] and head["price"] < right_shoulder["price"] and _near(left_shoulder["price"], right_shoulder["price"], tolerance):
                found.append({
                    "pattern": "inverse_head_and_shoulders", "bias": "bullish",
                    "points": seq, "invalidation": head["price"],
                    "confidence": "candidate",
                    "evidence": "lower central swing low with similar shoulders",
                })
    return found


def elliott_wave_candidates(rows, *, left=2, right=2):
    """Return tentative five-wave pivot sequences; never assert a unique count.

    Candidates failing the elementary wave-2/wave-3/wave-4 rules are omitted.
    This intentionally does not claim to resolve complex corrections,
    diagonals, alternate degrees or competing counts.
    """
    candles = _candles(rows)
    pivots = confirmed_pivots(candles, left=left, right=right)
    alternating = []
    for pivot in pivots:
        if alternating and alternating[-1]["kind"] == pivot["kind"]:
            if (pivot["price"] > alternating[-1]["price"] if pivot["kind"] == "high"
                    else pivot["price"] < alternating[-1]["price"]):
                alternating[-1] = pivot
        else:
            alternating.append(pivot)

    candidates = []
    for i in range(len(alternating) - 5):
        seq = alternating[i:i+6]
        prices = [p["price"] for p in seq]
        kinds = [p["kind"] for p in seq]
        bullish = kinds == ["low", "high", "low", "high", "low", "high"]
        bearish = kinds == ["high", "low", "high", "low", "high", "low"]
        if not (bullish or bearish):
            continue
        moves = [prices[j+1] - prices[j] for j in range(5)]
        if bullish:
            wave1, wave2, wave3, wave4, wave5 = (
                moves[0], -moves[1], moves[2], -moves[3], moves[4]
            )
        else:
            wave1, wave2, wave3, wave4, wave5 = (
                -moves[0], moves[1], -moves[2], moves[3], -moves[4]
            )
        if min(wave1, wave2, wave3, wave4, wave5) <= 0:
            continue
        # Wave 2 may not retrace beyond wave 1 origin; wave 3 cannot be shortest.
        if (bullish and prices[2] <= prices[0]) or (bearish and prices[2] >= prices[0]):
            continue
        if wave3 <= min(wave1, wave5):
            continue
        # Standard impulse non-overlap rule (diagonals are not classified here).
        if (bullish and prices[4] <= prices[1]) or (bearish and prices[4] >= prices[1]):
            continue
        candidates.append({
            "pattern": "elliott_impulse_candidate",
            "bias": "bullish" if bullish else "bearish",
            "wave_points": [{"wave": str(n), **point} for n, point in enumerate(seq)],
            "confidence": "low",
            "count_status": "provisional_not_unique",
            "rules_checked": ["wave_2_origin", "wave_3_not_shortest", "wave_4_non_overlap"],
            "warning": "Alternative counts and corrective structures may exist.",
        })
    return candidates
