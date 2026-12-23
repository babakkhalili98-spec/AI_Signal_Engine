"""Confirmed classical chart-pattern detection.

The engine deliberately emits a direction only after a structural breakout.
Potential but unconfirmed formations are reported as candidates, not signals.
"""

import math
from statistics import median


class ClassicPatternEngine:
    MIN_CANDLES = 40
    BREAKOUT_BUFFER = 0.001

    def __init__(self):
        self.last_patterns = []

    @staticmethod
    def _rows(data):
        if hasattr(data, "to_dict") and hasattr(data, "columns"):
            try:
                return data.to_dict("records")
            except Exception:
                return []
        if isinstance(data, dict):
            data = data.get("candles", [])
        return list(data) if isinstance(data, (list, tuple)) else []

    @staticmethod
    def _near(first, second, tolerance=0.012):
        base = max(abs(first), abs(second), 1e-12)
        return abs(first - second) / base <= tolerance

    @staticmethod
    def _slope(points):
        if len(points) < 2:
            return 0.0
        first, last = points[0], points[-1]
        distance = last[0] - first[0]
        return (last[1] - first[1]) / distance if distance else 0.0

    @staticmethod
    def _project(points, index):
        if len(points) < 2:
            return None
        first, last = points[0], points[-1]
        distance = last[0] - first[0]
        if distance == 0:
            return last[1]
        slope = (last[1] - first[1]) / distance
        return last[1] + slope * (index - last[0])

    @staticmethod
    def _pivots(values, find_high=True, radius=2):
        result = []
        for index in range(radius, len(values) - radius):
            window = values[index - radius:index + radius + 1]
            value = values[index]
            if find_high and value >= max(window):
                prominence = value - min(window)
                if prominence / max(abs(value), 1e-12) >= 0.003:
                    result.append((index, value))
            elif not find_high and value <= min(window):
                prominence = max(window) - value
                if prominence / max(abs(value), 1e-12) >= 0.003:
                    result.append((index, value))
        return result

    @staticmethod
    def _candidate(name, direction, score, level, reason):
        return {
            "pattern": name,
            "direction": direction,
            "score": float(score),
            "breakout_level": float(level),
            "reason": reason,
            "confirmed": True,
        }

    def _detect_reversal_patterns(self, highs, lows, close):
        candidates = []
        high_pivots = self._pivots(highs, True)[-6:]
        low_pivots = self._pivots(lows, False)[-6:]

        # Double top: search recent pivot pairs, not only the final two.
        # A small swing formed during the breakout must not hide the real pair.
        matching_top_pairs = []
        for first_index in range(len(high_pivots) - 1):
            for second_index in range(first_index + 1, len(high_pivots)):
                first = high_pivots[first_index]
                second = high_pivots[second_index]
                if (
                    second[0] - first[0] >= 5
                    and self._near(first[1], second[1])
                ):
                    matching_top_pairs.append((first, second))

        if matching_top_pairs:
            first, second = max(
                matching_top_pairs,
                key=lambda pair: pair[1][0],
            )
            neckline = min(lows[first[0]:second[0] + 1])
            if close < neckline * (1 - self.BREAKOUT_BUFFER):
                candidates.append(self._candidate(
                    "DOUBLE_TOP", "SELL", 84, neckline,
                    "Two comparable swing highs followed by a neckline break",
                ))

        if len(high_pivots) >= 3:
            first, middle, last = high_pivots[-3:]
            if (
                last[0] - first[0] >= 10
                and self._near(first[1], middle[1], 0.015)
                and self._near(middle[1], last[1], 0.015)
            ):
                neckline = min(lows[first[0]:last[0] + 1])
                if close < neckline * (1 - self.BREAKOUT_BUFFER):
                    candidates.append(self._candidate(
                        "TRIPLE_TOP", "SELL", 90, neckline,
                        "Three comparable swing highs followed by a neckline break",
                    ))

        # Double bottom: search recent pivot pairs for the same reason.
        matching_bottom_pairs = []
        for first_index in range(len(low_pivots) - 1):
            for second_index in range(first_index + 1, len(low_pivots)):
                first = low_pivots[first_index]
                second = low_pivots[second_index]
                if (
                    second[0] - first[0] >= 5
                    and self._near(first[1], second[1])
                ):
                    matching_bottom_pairs.append((first, second))

        if matching_bottom_pairs:
            first, second = max(
                matching_bottom_pairs,
                key=lambda pair: pair[1][0],
            )
            neckline = max(highs[first[0]:second[0] + 1])
            if close > neckline * (1 + self.BREAKOUT_BUFFER):
                candidates.append(self._candidate(
                    "DOUBLE_BOTTOM", "BUY", 84, neckline,
                    "Two comparable swing lows followed by a neckline break",
                ))

        if len(low_pivots) >= 3:
            first, middle, last = low_pivots[-3:]
            if (
                last[0] - first[0] >= 10
                and self._near(first[1], middle[1], 0.015)
                and self._near(middle[1], last[1], 0.015)
            ):
                neckline = max(highs[first[0]:last[0] + 1])
                if close > neckline * (1 + self.BREAKOUT_BUFFER):
                    candidates.append(self._candidate(
                        "TRIPLE_BOTTOM", "BUY", 90, neckline,
                        "Three comparable swing lows followed by a neckline break",
                    ))

        # Head and shoulders.
        if len(high_pivots) >= 3:
            left, head, right = high_pivots[-3:]
            shoulders_match = self._near(left[1], right[1], 0.02)
            head_is_higher = head[1] >= max(left[1], right[1]) * 1.015
            if shoulders_match and head_is_higher:
                left_neck = min(lows[left[0]:head[0] + 1])
                right_neck = min(lows[head[0]:right[0] + 1])
                neckline = (left_neck + right_neck) / 2
                if close < neckline * (1 - self.BREAKOUT_BUFFER):
                    candidates.append(self._candidate(
                        "HEAD_AND_SHOULDERS", "SELL", 92, neckline,
                        "Higher central peak, matched shoulders and confirmed neckline break",
                    ))

        if len(low_pivots) >= 3:
            left, head, right = low_pivots[-3:]
            shoulders_match = self._near(left[1], right[1], 0.02)
            head_is_lower = head[1] <= min(left[1], right[1]) * 0.985
            if shoulders_match and head_is_lower:
                left_neck = max(highs[left[0]:head[0] + 1])
                right_neck = max(highs[head[0]:right[0] + 1])
                neckline = (left_neck + right_neck) / 2
                if close > neckline * (1 + self.BREAKOUT_BUFFER):
                    candidates.append(self._candidate(
                        "INVERSE_HEAD_AND_SHOULDERS", "BUY", 92, neckline,
                        "Lower central trough, matched shoulders and confirmed neckline break",
                    ))

        return candidates

    def _detect_continuation_patterns(self, highs, lows, closes):
        candidates = []
        end_index = len(closes) - 1
        high_pivots = self._pivots(highs, True)[-4:]
        low_pivots = self._pivots(lows, False)[-4:]
        close = closes[-1]

        if len(high_pivots) >= 3 and len(low_pivots) >= 3:
            resistance = self._project(high_pivots[-3:], end_index)
            support = self._project(low_pivots[-3:], end_index)
            high_slope = self._slope(high_pivots[-3:])
            low_slope = self._slope(low_pivots[-3:])

            if high_slope < 0 and low_slope > 0 and support < resistance:
                if close > resistance * (1 + self.BREAKOUT_BUFFER):
                    candidates.append(self._candidate(
                        "SYMMETRICAL_TRIANGLE", "BUY", 82, resistance,
                        "Converging swing boundaries with an upside breakout",
                    ))
                elif close < support * (1 - self.BREAKOUT_BUFFER):
                    candidates.append(self._candidate(
                        "SYMMETRICAL_TRIANGLE", "SELL", 82, support,
                        "Converging swing boundaries with a downside breakout",
                    ))

            if high_slope > 0 and low_slope > 0 and low_slope > high_slope:
                if close < support * (1 - self.BREAKOUT_BUFFER):
                    candidates.append(self._candidate(
                        "RISING_WEDGE", "SELL", 83, support,
                        "Rising converging boundaries with a downside break",
                    ))

            if high_slope < 0 and low_slope < 0 and high_slope < low_slope:
                if close > resistance * (1 + self.BREAKOUT_BUFFER):
                    candidates.append(self._candidate(
                        "FALLING_WEDGE", "BUY", 83, resistance,
                        "Falling converging boundaries with an upside break",
                    ))

            slope_scale = max(abs(high_slope), abs(low_slope), 1e-12)
            if (
                high_slope * low_slope > 0
                and abs(high_slope - low_slope) / slope_scale <= 0.30
            ):
                if close > resistance * (1 + self.BREAKOUT_BUFFER):
                    candidates.append(self._candidate(
                        "CHANNEL_BREAKOUT", "BUY", 80, resistance,
                        "Parallel rising or falling channel broken upward",
                    ))
                elif close < support * (1 - self.BREAKOUT_BUFFER):
                    candidates.append(self._candidate(
                        "CHANNEL_BREAKOUT", "SELL", 80, support,
                        "Parallel rising or falling channel broken downward",
                    ))

        # Horizontal rectangle with repeated boundary tests.
        recent_highs = highs[-30:]
        recent_lows = lows[-30:]
        top = max(recent_highs)
        bottom = min(recent_lows)
        top_touches = sum(1 for value in recent_highs if self._near(value, top, 0.004))
        bottom_touches = sum(1 for value in recent_lows if self._near(value, bottom, 0.004))
        if top > bottom and top_touches >= 2 and bottom_touches >= 2:
            if close > top * (1 + self.BREAKOUT_BUFFER):
                candidates.append(self._candidate(
                    "RECTANGLE", "BUY", 80, top,
                    "Repeated horizontal resistance tests followed by an upside break",
                ))
            elif close < bottom * (1 - self.BREAKOUT_BUFFER):
                candidates.append(self._candidate(
                    "RECTANGLE", "SELL", 80, bottom,
                    "Repeated horizontal support tests followed by a downside break",
                ))

        # Impulse followed by a compact flag and a continuation breakout.
        if len(closes) >= 35:
            impulse_start = closes[-35]
            impulse_end = closes[-12]
            if impulse_start > 0:
                impulse_return = impulse_end / impulse_start - 1.0
                flag_high = max(highs[-11:-1])
                flag_low = min(lows[-11:-1])
                flag_range = (flag_high - flag_low) / impulse_start
                if abs(impulse_return) >= 0.04 and flag_range <= abs(impulse_return) * 0.65:
                    if impulse_return > 0 and close > flag_high * (1 + self.BREAKOUT_BUFFER):
                        candidates.append(self._candidate(
                            "BULL_FLAG", "BUY", 84, flag_high,
                            "Bullish impulse, compact consolidation and upside continuation",
                        ))
                    elif impulse_return < 0 and close < flag_low * (1 - self.BREAKOUT_BUFFER):
                        candidates.append(self._candidate(
                            "BEAR_FLAG", "SELL", 84, flag_low,
                            "Bearish impulse, compact consolidation and downside continuation",
                        ))

        # Cup-and-handle: rounded base, matched rims, shallow handle, then breakout.
        if len(closes) >= 60:
            left_section = highs[-60:-40]
            cup_section = lows[-40:-15]
            right_section = highs[-15:-5]
            left_rim = max(left_section)
            cup_bottom = min(cup_section)
            right_rim = max(right_section)
            bottom_position = cup_section.index(cup_bottom) / max(len(cup_section) - 1, 1)
            handle_low = min(lows[-5:])
            rim_match = self._near(left_rim, right_rim, 0.02)
            depth = (min(left_rim, right_rim) - cup_bottom) / max(left_rim, right_rim)
            handle_depth = (right_rim - handle_low) / right_rim if right_rim > 0 else 1.0
            if (
                rim_match
                and 0.25 <= bottom_position <= 0.75
                and 0.03 <= depth <= 0.20
                and 0.005 <= handle_depth <= 0.06
                and close > max(left_rim, right_rim) * (1 + self.BREAKOUT_BUFFER)
            ):
                candidates.append(self._candidate(
                    "CUP_AND_HANDLE", "BUY", 90, max(left_rim, right_rim),
                    "Rounded base, matched rims, shallow handle and confirmed breakout",
                ))

        return candidates

    def analyze(self, symbol, timeframe, data):
        rows = self._rows(data)
        candles = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            try:
                values = {
                    "open": float(row.get("open")),
                    "high": float(row.get("high")),
                    "low": float(row.get("low")),
                    "close": float(row.get("close")),
                    "volume": float(row.get("volume", 0.0)),
                }
            except (TypeError, ValueError):
                continue
            if (
                not all(math.isfinite(value) for value in values.values())
                or min(values["open"], values["high"], values["low"], values["close"]) <= 0
                or values["high"] < values["low"]
            ):
                continue
            candles.append(values)

        if len(candles) < self.MIN_CANDLES:
            return {
                "engine": "CLASSIC_PATTERN",
                "symbol": symbol,
                "timeframe": timeframe,
                "direction": "NONE",
                "score": 0.0,
                "valid": False,
                "reason": f"Need at least {self.MIN_CANDLES} valid candles",
                "patterns": [],
            }

        highs = [item["high"] for item in candles]
        lows = [item["low"] for item in candles]
        closes = [item["close"] for item in candles]

        candidates = self._detect_reversal_patterns(highs, lows, closes[-1])
        candidates.extend(self._detect_continuation_patterns(highs, lows, closes))
        self.last_patterns = candidates

        if not candidates:
            return {
                "engine": "CLASSIC_PATTERN",
                "symbol": symbol,
                "timeframe": timeframe,
                "direction": "NONE",
                "score": 0.0,
                "valid": False,
                "reason": "No confirmed classical-pattern breakout",
                "patterns": [],
            }

        directions = {item["direction"] for item in candidates}
        if len(directions) > 1:
            return {
                "engine": "CLASSIC_PATTERN",
                "symbol": symbol,
                "timeframe": timeframe,
                "direction": "NONE",
                "score": 0.0,
                "valid": False,
                "reason": "Conflicting confirmed classical patterns",
                "patterns": candidates,
            }

        selected = max(candidates, key=lambda item: item["score"])
        return {
            "engine": "CLASSIC_PATTERN",
            "symbol": symbol,
            "timeframe": timeframe,
            "direction": selected["direction"],
            "score": selected["score"],
            "confidence": selected["score"],
            "valid": selected["score"] >= 72.0,
            "reason": selected["reason"],
            "pattern": selected["pattern"],
            "breakout_level": selected["breakout_level"],
            "patterns": candidates,
        }
