"""
==========================================================
AI SIGNAL ENGINE
Risk Management Engine
Version : 9.0
==========================================================
"""

from __future__ import annotations

import logging
import math
from typing import Dict, Optional


class RiskManagementEngine:

    def __init__(
        self,
        dna_selector=None,
        max_capital_percent=5.0,
        max_leverage=8.0,
        target_priority_weights=(3.0, 2.0, 1.0),
    ):

        self.logger = logging.getLogger("RiskManagementEngine")
        self.target_priority_weights = tuple(target_priority_weights)

        # Position risk is determined by the published structural stop and
        # the DNA-approved position size; no fixed account-risk percentage.
        self.dna_selector = dna_selector

        self.default_capital_percent = 0.0
        self.default_leverage = 1.0

        self.minimum_rr = 1.0
        try:
            max_capital_percent = float(max_capital_percent)
            max_leverage = float(max_leverage)
        except (TypeError, ValueError):
            max_capital_percent, max_leverage = 5.0, 8.0
        if not math.isfinite(max_capital_percent) or max_capital_percent <= 0:
            max_capital_percent = 5.0
        if not math.isfinite(max_leverage) or max_leverage < 1.0:
            max_leverage = 8.0
        self.max_leverage = max_leverage
        self.max_capital_percent = max_capital_percent

        self.logger.info("RiskManagementEngine Loaded - DNA Based")

    # =====================================================
    # DNA
    # =====================================================

    def get_dna(self, symbol: str, direction: str, timeframe: str) -> Dict:

        if self.dna_selector is None:
            return {
                "status": "DATA_NOT_ENOUGH",
                "capital_percent": 0.0,
                "leverage": 1.0,
            }

        try:
            dna = self.dna_selector.get_dna(
                symbol=symbol,
                direction=direction,
                timeframe=timeframe,
            )

            if isinstance(dna, dict):
                return dna

        except Exception:
            self.logger.exception(
                "DNA lookup failed: %s %s %s",
                symbol,
                direction,
                timeframe,
            )

        return {
            "status": "DATA_NOT_ENOUGH",
            "capital_percent": 0.0,
            "leverage": 1.0,
        }

    # =====================================================
    # NORMALIZE DNA PARAMETERS
    # =====================================================

    def get_capital_percent(self, dna: Dict) -> float:

        value = dna.get(
            "capital_percent",
            dna.get("position_percent", 0.0),
        )

        try:
            value = float(value)
        except (TypeError, ValueError):
            value = 0.0

        if not math.isfinite(value):
            return 0.0

        return max(
            0.0,
            min(value, self.max_capital_percent),
        )

    def get_leverage(self, dna: Dict) -> float:

        value = dna.get(
            "leverage",
            self.default_leverage,
        )

        try:
            value = float(value)
        except (TypeError, ValueError):
            value = self.default_leverage

        if not math.isfinite(value):
            return self.default_leverage

        return max(
            1.0,
            min(value, self.max_leverage),
        )

    @staticmethod
    def _extract_candles(data):
        """Accept the normalized market-data payload, a DataFrame, or candle rows."""
        if data is None:
            return []

        if hasattr(data, "to_dict") and hasattr(data, "columns"):
            try:
                return data.to_dict("records")
            except Exception:
                return []

        if isinstance(data, dict):
            rows = data.get("candles")
            if isinstance(rows, (list, tuple)):
                return list(rows)

            keys = ("open", "high", "low", "close", "volume")
            arrays = {key: data.get(key) for key in keys}
            if all(isinstance(value, (list, tuple)) for value in arrays.values()):
                length = min(len(value) for value in arrays.values())
                times = data.get("time") or [None] * length
                return [
                    {
                        "time": times[index] if index < len(times) else None,
                        **{key: arrays[key][index] for key in keys},
                    }
                    for index in range(length)
                ]
            return []

        if isinstance(data, (list, tuple)):
            return list(data)

        return []

    @classmethod
    def derive_structural_levels(cls, data, direction, entry=None):
        """
        Derive entry, stop and targets from confirmed recent swing structure.

        Only completed candles are used for swing detection. If no target
        provides at least 1:1 reward/risk, the candidate is rejected instead
        of inventing a fixed-distance target.
        """
        rows = cls._extract_candles(data)
        candles = []

        for row in rows:
            if not isinstance(row, dict):
                continue
            try:
                high = float(row.get("high", row.get("High")))
                low = float(row.get("low", row.get("Low")))
                close = float(row.get("close", row.get("Close")))
            except (TypeError, ValueError):
                continue

            if (
                not all(math.isfinite(value) for value in (high, low, close))
                or high <= 0
                or low <= 0
                or close <= 0
                or high < low
            ):
                continue

            candles.append({"high": high, "low": low, "close": close})

        # Keep the latest candle as the reference entry only. It may
        # still be forming, so never use its high/low to define structure.
        if len(candles) < 11:
            return {}

        if entry is None:
            entry = candles[-1]["close"]

        try:
            entry = float(entry)
        except (TypeError, ValueError):
            return {}

        if entry <= 0 or not math.isfinite(entry):
            return {}

        window = candles[-81:-1]
        if len(window) < 10:
            return {}

        ranges = [item["high"] - item["low"] for item in window[-14:]]
        average_range = sum(ranges) / len(ranges) if ranges else 0.0
        buffer = average_range * 0.10

        swing_highs = []
        swing_lows = []

        # A swing is confirmed only after two candles have closed to its right.
        for index in range(2, len(window) - 2):
            segment = window[index - 2:index + 3]
            current = window[index]

            if current["high"] >= max(item["high"] for item in segment):
                swing_highs.append(current["high"])

            if current["low"] <= min(item["low"] for item in segment):
                swing_lows.append(current["low"])

        direction = str(direction).upper()

        if direction == "BUY":
            supports = [level for level in swing_lows if level < entry]
            stop_base = max(supports) if supports else min(
                item["low"] for item in window[-20:]
            )
            stop_loss = stop_base - buffer
            risk_distance = entry - stop_loss
            if risk_distance <= 0:
                return {}

            targets = [level for level in swing_highs if level > entry]
            recent_high = max(item["high"] for item in window)
            if recent_high > entry:
                targets.append(recent_high)

            targets = sorted(set(targets))
            qualifying = [
                level for level in targets
                if (level - entry) / risk_distance >= 1.0
            ]

        elif direction == "SELL":
            resistances = [level for level in swing_highs if level > entry]
            stop_base = min(resistances) if resistances else max(
                item["high"] for item in window[-20:]
            )
            stop_loss = stop_base + buffer
            risk_distance = stop_loss - entry
            if risk_distance <= 0:
                return {}

            targets = [level for level in swing_lows if level < entry]
            recent_low = min(item["low"] for item in window)
            if recent_low < entry:
                targets.append(recent_low)

            targets = sorted(set(targets), reverse=True)
            qualifying = [
                level for level in targets
                if (entry - level) / risk_distance >= 1.0
            ]

        else:
            return {}

        if not qualifying:
            return {}

        # Publish at most three nearest qualifying structural levels.
        qualifying = qualifying[:3]
        structural_targets = [
            {"name": f"tp{index}", "price": round(level, 12)}
            for index, level in enumerate(qualifying, start=1)
        ]
        return {
            "entry": round(entry, 12),
            "stop_loss": round(stop_loss, 12),
            "tp1": round(qualifying[0], 12),
            "tp2": round(qualifying[1], 12) if len(qualifying) > 1 else None,
            "tp3": round(qualifying[2], 12) if len(qualifying) > 2 else None,
            "targets": structural_targets,
            "risk_distance": round(risk_distance, 12),
            "levels_source": "confirmed_recent_swing_structure",
        }

    # =====================================================
    # MAIN CALCULATE
    # =====================================================

    def calculate(
        self,
        symbol: str,
        signal: Dict,
        data=None,
    ) -> Optional[Dict]:

        if not signal:
            return None

        direction = str(
            signal.get(
                "signal",
                signal.get("direction", ""),
            )
        ).upper()

        timeframe = str(
            signal.get("timeframe", "")
        )

        if direction not in {"BUY", "SELL"}:
            return None

        if not timeframe:
            return None

        entry = signal.get("entry")

        stop_loss = signal.get(
            "stop_loss",
            signal.get("sl"),
        )

        tp1 = signal.get(
            "take_profit_1",
            signal.get("tp1"),
        )

        tp2 = signal.get(
            "take_profit_2",
            signal.get("tp2"),
        )

        tp3 = signal.get(
            "take_profit_3",
            signal.get("tp3"),
        )
        target_levels = signal.get("targets")
        if isinstance(target_levels, (list, tuple)) and target_levels:
            first_targets = [
                item.get("price") for item in target_levels
                if isinstance(item, dict) and item.get("price") is not None
            ]
            if first_targets:
                tp1 = first_targets[0]
                tp2 = first_targets[1] if len(first_targets) > 1 else None
                tp3 = first_targets[2] if len(first_targets) > 2 else None
        elif target_levels == []:
            target_levels = None

        levels_source = signal.get("levels_source", "signal_provided")

        if entry is None or stop_loss is None or tp1 is None:
            derived = self.derive_structural_levels(
                data=data,
                direction=direction,
                entry=entry,
            )
            if not derived:
                return None

            if entry is None:
                entry = derived["entry"]
            if stop_loss is None:
                stop_loss = derived["stop_loss"]
            if tp1 is None:
                tp1 = derived["tp1"]
            if tp2 is None:
                tp2 = derived.get("tp2")
            if tp3 is None:
                tp3 = derived.get("tp3")
            if target_levels is None:
                target_levels = derived.get("targets")

            if levels_source == "signal_provided":
                levels_source = derived.get(
                    "levels_source",
                    "confirmed_recent_swing_structure",
                )

        try:
            entry = float(entry)
            stop_loss = float(stop_loss)

            if tp1 is not None:
                tp1 = float(tp1)

            if tp2 is not None:
                tp2 = float(tp2)

            if tp3 is not None:
                tp3 = float(tp3)

        except (TypeError, ValueError):
            return None

        if target_levels is None:
            target_levels = [
                {"name": f"tp{index}", "price": value}
                for index, value in enumerate(
                    [item for item in (tp1, tp2, tp3) if item is not None], start=1
                )
            ]
        if not isinstance(target_levels, (list, tuple)):
            return None
        if len(target_levels) > 3:
            return None
        normalized_targets = []
        for index, item in enumerate(target_levels, start=1):
            if not isinstance(item, dict):
                return None
            try:
                target_price = float(item["price"])
            except (KeyError, TypeError, ValueError):
                return None
            if not math.isfinite(target_price) or target_price <= 0:
                return None
            target_name = str(item.get("name") or f"tp{index}").lower()
            if target_name != f"tp{index}":
                return None
            normalized_targets.append({
                "name": target_name,
                "price": target_price,
                "allocation_percent": item.get("allocation_percent"),
            })

        allocation_values = [item["allocation_percent"] for item in normalized_targets]
        if any(value is not None for value in allocation_values):
            if any(value is None for value in allocation_values):
                return None
            try:
                from core.target_allocation import allocation_percentages
                allocation_percentages(len(normalized_targets), allocation_values, self.target_priority_weights)
            except (TypeError, ValueError):
                return None
        else:
            from core.target_allocation import allocation_percentages
            for item, allocation in zip(
                normalized_targets, allocation_percentages(len(normalized_targets), priority_weights=self.target_priority_weights)
            ):
                item["allocation_percent"] = allocation

        numeric_levels = [entry, stop_loss, *[item["price"] for item in normalized_targets]]
        if (
            not all(math.isfinite(value) for value in numeric_levels)
            or entry <= 0
            or stop_loss <= 0
        ):
            return None

        # Enforce directional price geometry. Absolute-distance RR
        # alone would incorrectly accept stops/targets on the wrong side.
        if direction == "BUY":
            if stop_loss >= entry:
                return None
            target_prices = [item["price"] for item in normalized_targets]
            if any(value <= entry for value in target_prices):
                return None
            if target_prices != sorted(target_prices):
                return None
        else:  # SELL
            if stop_loss <= entry:
                return None
            target_prices = [item["price"] for item in normalized_targets]
            if any(value >= entry for value in target_prices):
                return None
            if target_prices != sorted(target_prices, reverse=True):
                return None

        risk_distance = abs(entry - stop_loss)

        if risk_distance <= 0:
            return None

        # A structural stop must fit within 2% of entry; never force it closer.
        if risk_distance / entry > 0.02 and not math.isclose(
            risk_distance / entry, 0.02, rel_tol=1e-12, abs_tol=0.0
        ):
            return None

        dna = self.get_dna(
            symbol=symbol,
            direction=direction,
            timeframe=timeframe,
        )

        dna_status = str(
            dna.get("status", dna.get("dna_status", "DATA_NOT_ENOUGH"))
        ).upper()

        # Until the DNA sample is validated, keep the signal in
        # research-only mode. Do not assign capital or leverage.
        dna_validated = dna_status == "VALIDATED"
        capital_percent = (
            self.get_capital_percent(dna)
            if dna_validated
            else 0.0
        )
        leverage = (
            self.get_leverage(dna)
            if dna_validated
            else 1.0
        )
        position_eligible = dna_validated and capital_percent > 0
        risk_status = "VALIDATED" if position_eligible else "RESEARCH_ONLY"

        rr1 = self.calculate_rr(
            entry=entry,
            target=tp1,
            stop_loss=stop_loss,
        )

        rr2 = self.calculate_rr(
            entry=entry,
            target=tp2,
            stop_loss=stop_loss,
        )

        rr3 = self.calculate_rr(
            entry=entry,
            target=tp3,
            stop_loss=stop_loss,
        )

        # TP1 is the production minimum.
        if rr1 < self.minimum_rr:
            return None

        return {
            "entry": entry,
            "sl": stop_loss,
            "stop_loss": stop_loss,
            "tp1": tp1,
            "tp2": tp2,
            "tp3": tp3,
            "targets": normalized_targets,
            "risk_distance": risk_distance,
            "stop_loss_percent": round(risk_distance / entry * 100.0, 10),

            "rr": rr1,
            "rr1": rr1,
            "rr2": rr2,
            "rr3": rr3,

            "capital_percent": capital_percent,
            "position_percent": capital_percent,

            "leverage": leverage,

            "dna_status": dna_status,
            "status": risk_status,
            "valid": True,
            "position_eligible": position_eligible,
            "execution_allowed": False,
            "levels_source": levels_source,
            "dna": dna,
        }

    # =====================================================
    # RR
    # =====================================================

    def calculate_rr(
        self,
        entry: float,
        target: Optional[float],
        stop_loss: float,
    ) -> float:

        if target is None:
            return 0.0

        distance = abs(entry - stop_loss)

        if distance <= 0:
            return 0.0

        return round(
            abs(target - entry) / distance,
            4,
        )

    def validate_rr(self, rr: float) -> bool:

        try:
            return float(rr) >= self.minimum_rr
        except (TypeError, ValueError):
            return False

    # =====================================================
    # POSITION SIZE
    # =====================================================

    def calculate_position_size(
        self,
        capital: float,
        entry: float,
        stop_loss: float,
        capital_percent: float,
        leverage: float,
        contract_multiplier: float = 1.0,
    ) -> float:

        try:
            capital, entry, stop_loss, capital_percent, leverage, contract_multiplier = (
                float(value)
                for value in (capital, entry, stop_loss, capital_percent, leverage, contract_multiplier)
            )
        except (TypeError, ValueError, OverflowError):
            return 0.0

        values = (capital, entry, stop_loss, capital_percent, leverage, contract_multiplier)
        if not all(math.isfinite(value) for value in values):
            return 0.0

        if capital <= 0 or entry <= 0 or stop_loss <= 0 or contract_multiplier <= 0:
            return 0.0
        if capital_percent <= 0 or leverage <= 0:
            return 0.0

        capital_percent = min(capital_percent, self.max_capital_percent)
        leverage = min(leverage, self.max_leverage)

        stop_distance = abs(entry - stop_loss)
        if stop_distance <= 0:
            return 0.0

        # Position quantity follows the DNA-approved margin allocation.
        # Cash risk is then derived from quantity and the actual stop distance.
        maximum_margin = capital * (capital_percent / 100.0)
        maximum_notional = maximum_margin * leverage
        maximum_quantity = maximum_notional / (entry * contract_multiplier)

        return round(maximum_quantity, 12)

    # =====================================================
    # EXPOSURE
    # =====================================================

    def calculate_exposure(
        self,
        capital: float,
        capital_percent: float,
        leverage: float,
    ) -> Dict:

        if capital <= 0:
            return {
                "margin": 0.0,
                "notional": 0.0,
            }

        margin = capital * (
            capital_percent / 100.0
        )

        notional = margin * leverage

        return {
            "margin": round(margin, 8),
            "notional": round(notional, 8),
        }

    # =====================================================
    # ESTIMATED STOP LOSS LOSS
    # =====================================================

    def calculate_stop_loss_loss(
        self,
        quantity: float,
        entry: float,
        stop_loss: float,
    ) -> float:

        if quantity <= 0:
            return 0.0

        distance = abs(
            entry - stop_loss
        )

        return round(
            quantity * distance,
            8,
        )

    # =====================================================
    # TRADE SUMMARY
    # =====================================================

    def build_trade_summary(
        self,
        capital: float,
        leverage: float,
        risk: Dict,
    ) -> Dict:

        capital_percent = float(
            risk.get(
                "capital_percent",
                risk.get("position_percent", 0.0),
            )
        )

        leverage = float(
            risk.get("leverage", leverage)
        )

        quantity = self.calculate_position_size(
            capital=capital,
            entry=risk["entry"],
            stop_loss=risk["sl"],
            capital_percent=capital_percent,
            leverage=leverage,
            contract_multiplier=float(risk.get("contract_multiplier", 1.0)),
        )

        entry = float(risk["entry"])
        stop_loss = float(risk["sl"])
        contract_multiplier = float(risk.get("contract_multiplier", 1.0))
        notional = quantity * entry * contract_multiplier
        margin = notional / leverage if leverage > 0 else 0.0
        exposure = {
            "margin": round(margin, 8),
            "notional": round(notional, 8),
        }

        stop_loss_loss = (
            self.calculate_stop_loss_loss(
                quantity=quantity,
                entry=risk["entry"],
                stop_loss=risk["sl"],
            ) * contract_multiplier
        )
        quote_currency = str(risk.get("quote_currency") or "").upper()
        quote_to_usd = risk.get("quote_to_usd_rate")
        if quote_currency == "USD":
            quote_to_usd = 1.0
        try:
            quote_to_usd = float(quote_to_usd) if quote_to_usd is not None else None
        except (TypeError, ValueError):
            quote_to_usd = None
        risk_amount_usd = (
            stop_loss_loss * quote_to_usd
            if quote_to_usd is not None and math.isfinite(quote_to_usd) and quote_to_usd > 0
            else None
        )

        return {
            "capital": capital,

            "capital_percent": capital_percent,
            "position_percent": capital_percent,

            "margin": exposure["margin"],
            "notional": exposure["notional"],

            "leverage": leverage,
            "quantity": quantity,

            "entry": risk["entry"],
            "sl": risk["sl"],
            "tp1": risk.get("tp1"),
            "tp2": risk.get("tp2"),
            "tp3": risk.get("tp3"),

            "rr": risk.get("rr", 0),
            "rr1": risk.get("rr1", 0),
            "rr2": risk.get("rr2", 0),
            "rr3": risk.get("rr3", 0),

            "estimated_stop_loss_loss": stop_loss_loss,
            "risk_amount_native": stop_loss_loss,
            "risk_amount_currency": quote_currency or "QUOTE_CURRENCY_UNKNOWN",
            "risk_amount_usd": risk_amount_usd,
            "risk_amount_percent_of_capital": (
                round(risk_amount_usd / capital * 100.0, 8)
                if capital > 0 and risk_amount_usd is not None else None
            ),

            "dna_status": risk.get(
                "dna_status",
                "UNKNOWN",
            ),

            "valid_rr": self.validate_rr(
                risk.get("rr1", 0)
            ),
        }

    # =====================================================
    # TAKE PROFITS
    # =====================================================

    def calculate_take_profits(
        self,
        entry: float,
        stop_loss: float,
        signal: str,
    ) -> Dict:

        if entry <= 0 or stop_loss <= 0:
            return {}

        risk = abs(
            entry - stop_loss
        )

        if risk <= 0:
            return {}

        direction = str(signal).upper()

        if direction == "BUY":

            tp1 = entry + risk
            tp2 = entry + risk * 2
            tp3 = entry + risk * 3

        elif direction == "SELL":

            tp1 = entry - risk
            tp2 = entry - risk * 2
            tp3 = entry - risk * 3

        else:
            return {}

        return {
            "tp1": round(tp1, 12),
            "tp2": round(tp2, 12),
            "tp3": round(tp3, 12),
        }

    # =====================================================
    # BREAK EVEN
    # =====================================================

    def break_even_price(
        self,
        entry: float,
    ) -> float:

        return round(float(entry), 12)

    # =====================================================
    # TRAILING STOP
    # =====================================================

    def trailing_stop(
        self,
        current_price: float,
        current_stop: float,
        signal: str,
        distance: float,
    ) -> float:

        if distance <= 0:
            return current_stop

        direction = str(signal).upper()

        if direction == "BUY":

            new_stop = (
                current_price - distance
            )

            if new_stop > current_stop:
                return round(new_stop, 12)

            return current_stop

        if direction == "SELL":

            new_stop = (
                current_price + distance
            )

            if new_stop < current_stop:
                return round(new_stop, 12)

            return current_stop

        return current_stop

    # =====================================================
    # UPDATE TRADE
    # =====================================================

    def update_trade(
        self,
        risk: Dict,
        current_price: float,
        signal: str,
    ) -> Dict:

        distance = float(
            risk.get("risk_distance", 0)
        )

        risk["sl"] = self.trailing_stop(
            current_price=current_price,
            current_stop=risk["sl"],
            signal=signal,
            distance=distance,
        )

        return risk

    # =====================================================
    # STOP LOSS
    # =====================================================

    def stop_hit(
        self,
        signal: str,
        current_price: float,
        stop_loss: float,
    ) -> bool:

        direction = str(signal).upper()

        if direction == "BUY":
            return current_price <= stop_loss

        if direction == "SELL":
            return current_price >= stop_loss

        return False

    # =====================================================
    # TARGET
    # =====================================================

    def target_hit(
        self,
        signal: str,
        current_price: float,
        target: float,
    ) -> bool:

        direction = str(signal).upper()

        if direction == "BUY":
            return current_price >= target

        if direction == "SELL":
            return current_price <= target

        return False

    # =====================================================
    # PARTIAL CLOSE
    # =====================================================

    def partial_close_plan(self, trade=None):
        """Return a read-only allocation plan that prioritizes nearer targets.

        The default uses relative priority weights, not fixed user-prescribed
        percentages. Explicit allocations are accepted only when complete,
        descending by target priority, and sum to exactly 100%.
        """
        from core.target_allocation import allocation_percentages

        if not isinstance(trade, dict):
            available = ["tp1", "tp2", "tp3"]
            explicit = None
        elif isinstance(trade.get("targets"), (list, tuple)):
            raw_targets = trade["targets"]
            if len(raw_targets) > 3:
                return []
            available = []
            explicit_values = []
            for index, item in enumerate(raw_targets, start=1):
                if not isinstance(item, dict) or item.get("price") is None:
                    return []
                name = str(item.get("name") or f"tp{index}").lower()
                if name != f"tp{index}":
                    return []
                available.append(name)
                explicit_values.append(item.get("allocation_percent"))
            explicit = explicit_values if any(value is not None for value in explicit_values) else None
        else:
            available = []
            for index in range(1, 4):
                if trade.get(f"tp{index}") is not None:
                    available.append(f"tp{index}")
            explicit = None

        if not available or len(available) > 3:
            return []
        try:
            allocations = allocation_percentages(len(available), explicit, self.target_priority_weights)
        except (TypeError, ValueError):
            return []
        return [
            {"target": target, "close_percent": round(percent, 6)}
            for target, percent in zip(available, allocations)
        ]

    # =====================================================
    # NEXT TARGET
    # =====================================================

    def next_target(self, trade):
        """Return the next unhit target, among TP1, TP2 and TP3."""
        plan = self.partial_close_plan(trade)
        for item in plan:
            name = item["target"]
            if trade.get(name + "_done", False):
                continue
            price = trade.get(name)
            if price is None and isinstance(trade.get("targets"), (list, tuple)):
                price = next(
                    (target.get("price") for target in trade["targets"]
                     if isinstance(target, dict)
                     and str(target.get("name", "")).lower() == name),
                    None,
                )
            if price is not None:
                return price
        return None

    # =====================================================
    # MARK TARGET
    # =====================================================

    def mark_target(
        self,
        trade,
        target_name: str,
    ):

        trade[
            target_name + "_done"
        ] = True

        return trade

    # =====================================================
    # CLOSE PERCENT
    # =====================================================

    def close_percent(
        self,
        target_name: str,
    ) -> float:

        priorities = {"tp1": 3, "tp2": 2, "tp3": 1}
        weight = priorities.get(str(target_name).lower(), 0)
        return round(weight / sum(priorities.values()) * 100.0, 6) if weight else 0.0

    # =====================================================
    # CHECK TARGETS
    # =====================================================

    def check_targets(
        self,
        trade,
        current_price,
        signal,
    ):

        closed = []

        for plan in self.partial_close_plan(trade):

            target = plan["target"]

            if trade.get(
                target + "_done",
                False,
            ):
                continue

            price = trade.get(target)
            if price is None and isinstance(trade.get("targets"), (list, tuple)):
                price = next(
                    (item.get("price") for item in trade["targets"]
                     if isinstance(item, dict)
                     and str(item.get("name", "")).lower() == target),
                    None,
                )

            if price is None:
                continue

            if self.target_hit(
                signal=signal,
                current_price=current_price,
                target=price,
            ):

                trade[
                    target + "_done"
                ] = True

                closed.append(
                    {
                        "target": target,
                        "percent": plan[
                            "close_percent"
                        ],
                        "price": price,
                    }
                )

        return closed

    # =====================================================
    # RESET TRADE FLAGS
    # =====================================================

    def reset_trade_flags(self, trade):
        names = [item["target"] for item in self.partial_close_plan(trade)]
        for name in names:
            trade[name + "_done"] = False
        return trade

    # =====================================================
    # SUMMARY
    # =====================================================

    def summary(
        self,
        risk,
    ):

        return {
            "entry": risk.get("entry"),
            "sl": risk.get("sl"),
            "tp1": risk.get("tp1"),
            "tp2": risk.get("tp2"),
            "tp3": risk.get("tp3"),

            "rr": risk.get("rr"),
            "rr1": risk.get("rr1"),
            "rr2": risk.get("rr2"),
            "rr3": risk.get("rr3"),

            "risk_distance": risk.get(
                "risk_distance"
            ),

            "capital_percent": risk.get(
                "capital_percent",
                0,
            ),

            "leverage": risk.get(
                "leverage",
                1,
            ),

            "dna_status": risk.get(
                "dna_status",
                "UNKNOWN",
            ),
        }
