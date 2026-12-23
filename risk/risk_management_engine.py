"""
==========================================================
AI SIGNAL ENGINE
Risk Management Engine
Version : 9.0
==========================================================
"""

from __future__ import annotations

import logging
from typing import Dict, Optional


class RiskManagementEngine:

    def __init__(self, dna_selector=None):

        self.logger = logging.getLogger("RiskManagementEngine")

        # DNA determines capital engagement and leverage.
        # These are only safety fallbacks, not production defaults.
        self.dna_selector = dna_selector

        self.default_capital_percent = 0.0
        self.default_leverage = 1.0

        self.minimum_rr = 1.0
        self.max_leverage = 50.0
        self.max_capital_percent = 100.0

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

        return max(
            1.0,
            min(value, self.max_leverage),
        )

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

        if entry is None or stop_loss is None:
            return None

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

        if entry <= 0 or stop_loss <= 0:
            return None

        # Enforce directional price geometry. Absolute-distance RR
        # alone would incorrectly accept stops/targets on the wrong side.
        if direction == "BUY":
            if stop_loss >= entry:
                return None
            targets = [value for value in (tp1, tp2, tp3) if value is not None]
            if any(value <= entry for value in targets):
                return None
            if tp2 is not None and tp1 is not None and tp2 < tp1:
                return None
            if tp3 is not None and tp2 is not None and tp3 < tp2:
                return None
        else:  # SELL
            if stop_loss <= entry:
                return None
            targets = [value for value in (tp1, tp2, tp3) if value is not None]
            if any(value >= entry for value in targets):
                return None
            if tp2 is not None and tp1 is not None and tp2 > tp1:
                return None
            if tp3 is not None and tp2 is not None and tp3 > tp2:
                return None

        risk_distance = abs(entry - stop_loss)

        if risk_distance <= 0:
            return None

        dna = self.get_dna(
            symbol=symbol,
            direction=direction,
            timeframe=timeframe,
        )

        dna_status = str(
            dna.get("status", "DATA_NOT_ENOUGH")
        ).upper()

        # Do not invent production risk parameters
        # when DNA is not validated.
        if dna_status in {
            "DATA_NOT_ENOUGH",
            "INSUFFICIENT_DATA",
            "UNVALIDATED",
        }:
            return None

        capital_percent = self.get_capital_percent(dna)
        leverage = self.get_leverage(dna)

        if capital_percent <= 0:
            return None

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
            "tp1": tp1,
            "tp2": tp2,
            "tp3": tp3,
            "risk_distance": risk_distance,

            "rr": rr3,
            "rr1": rr1,
            "rr2": rr2,
            "rr3": rr3,

            "capital_percent": capital_percent,
            "position_percent": capital_percent,

            "leverage": leverage,

            "dna_status": dna_status,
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
    ) -> float:

        if capital <= 0:
            return 0.0

        if entry <= 0:
            return 0.0

        if stop_loss <= 0:
            return 0.0

        if capital_percent <= 0:
            return 0.0

        if leverage <= 0:
            return 0.0

        margin = capital * (
            capital_percent / 100.0
        )

        notional = margin * leverage

        quantity = notional / entry

        return round(quantity, 12)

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
        )

        exposure = self.calculate_exposure(
            capital=capital,
            capital_percent=capital_percent,
            leverage=leverage,
        )

        stop_loss_loss = (
            self.calculate_stop_loss_loss(
                quantity=quantity,
                entry=risk["entry"],
                stop_loss=risk["sl"],
            )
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

    def partial_close_plan(self):

        return [
            {
                "target": "tp1",
                "close_percent": 25,
            },
            {
                "target": "tp2",
                "close_percent": 35,
            },
            {
                "target": "tp3",
                "close_percent": 40,
            },
        ]

    # =====================================================
    # NEXT TARGET
    # =====================================================

    def next_target(self, trade):

        if not trade.get("tp1_done", False):
            return trade.get("tp1")

        if not trade.get("tp2_done", False):
            return trade.get("tp2")

        if not trade.get("tp3_done", False):
            return trade.get("tp3")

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

        table = {
            "tp1": 25,
            "tp2": 35,
            "tp3": 40,
        }

        return table.get(
            target_name,
            0,
        )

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

        for plan in self.partial_close_plan():

            target = plan["target"]

            if trade.get(
                target + "_done",
                False,
            ):
                continue

            price = trade.get(target)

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

    def reset_trade_flags(
        self,
        trade,
    ):

        trade["tp1_done"] = False
        trade["tp2_done"] = False
        trade["tp3_done"] = False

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
