"""Final validation for the provisional 100-point signal-analysis score.

Technical evidence is scored by SignalEngine. This layer must not add legacy
base/confluence/RR/confidence/DNA points on top of that table.
"""
import logging
import math
from typing import Any, Dict, Optional

from config.settings import MIN_SIGNAL_SCORE as CONFIG_MIN_SIGNAL_SCORE


class ScoreEngine:
    MINIMUM_SIGNAL_SCORE = float(CONFIG_MIN_SIGNAL_SCORE)
    MAXIMUM_SCORE = 100.0

    def __init__(self, dna_selector=None):
        self.logger = logging.getLogger("ScoreEngine")
        self.dna_selector = dna_selector

    @staticmethod
    def _number(value, default=0.0):
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return default
        return number if math.isfinite(number) else default

    def get_dna(self, symbol, direction, timeframe, signal=None):
        if self.dna_selector is None:
            return {}
        try:
            dna = self.dna_selector.get_dna(
                symbol=symbol, direction=direction, timeframe=timeframe
            )
            return dna if isinstance(dna, dict) else {}
        except Exception:
            self.logger.exception("DNA lookup failed: %s %s %s", symbol, direction, timeframe)
            return {}

    def calculate(self, signal: Optional[Dict]):
        if not isinstance(signal, dict):
            return 0
        direction = str(signal.get("signal", signal.get("direction", ""))).upper()
        if direction not in {"BUY", "SELL"}:
            return 0
        symbol = str(signal.get("symbol", ""))
        timeframe = str(signal.get("timeframe", ""))
        if not symbol or not timeframe:
            return 0

        # SignalEngine owns all technical category calculations.
        # No fallback to the retired 10+40+30+20 legacy model.
        score = self._number(signal.get("score", signal.get("final_score", 0)))
        score = max(0.0, min(self.MAXIMUM_SCORE, score))
        breakdown = signal.get("score_breakdown", {})
        if not isinstance(breakdown, dict):
            breakdown = {}
        breakdown = {
            str(key): round(max(0.0, min(100.0, self._number(value))), 2)
            for key, value in breakdown.items()
        }
        rr_data = signal.get("risk")
        if isinstance(rr_data, dict):
            rr = self._number(rr_data.get("rr", rr_data.get("rr1", rr_data.get("risk_reward", 0))))
        else:
            rr = self._number(signal.get("rr", 0))
        dna = self.get_dna(symbol, direction, timeframe, signal)
        dna_status = str(dna.get("status", dna.get("dna_status", "DATA_NOT_ENOUGH"))).upper()
        research_evidence = []
        if self.dna_selector is not None and hasattr(self.dna_selector, "get_research_evidence"):
            try:
                research_evidence = self.dna_selector.get_research_evidence(
                    symbol=symbol, direction=direction, timeframe=timeframe
                )
            except Exception:
                self.logger.exception("Research DNA evidence lookup failed: %s %s %s", symbol, direction, timeframe)
        return {
            "final_score": round(score, 2),
            "score": round(score, 2),
            "score_breakdown": breakdown,
            "minimum_score": self.MINIMUM_SIGNAL_SCORE,
            "rr": rr,
            "dna_status": dna_status,
            "dna_score": 0.0,\n            "dna_research_evidence": research_evidence,\n            "dna_research_note": "Approved research evidence is explanatory only and does not affect score or signal eligibility.",
            "scoring_model": signal.get("scoring_model", "PROVISIONAL_100_POINT_TABLE"),
            "symbol": symbol,
            "direction": direction,
            "timeframe": timeframe,
        }

    def validate(self, signal: Dict) -> bool:
        result = self.calculate(signal)
        if not isinstance(result, dict):
            return False
        return (
            result["final_score"] >= result["minimum_score"]
            and result["rr"] >= 1.0
        )
