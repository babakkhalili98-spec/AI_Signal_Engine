"""
==========================================================
AI SIGNAL ENGINE
Score Engine
Version : 4.0
==========================================================
"""

from __future__ import annotations

import logging
import math
from typing import Any, Dict, Optional


class ScoreEngine:

    def __init__(self, dna_selector=None):

        self.logger = logging.getLogger("ScoreEngine")

        self.dna_selector = dna_selector

        self.base_signal_score = 10.0
        self.max_confluence_score = 40.0

        self.minimum_rr = 1.0
        self.minimum_signal_score = 72.0
        self.maximum_score = 100.0

    # =====================================================
    # DNA
    # =====================================================

    def get_dna(
        self,
        symbol: str,
        direction: str,
        timeframe: str,
        signal: Optional[Dict] = None,
    ) -> Dict:

        if self.dna_selector is None:
            return {}

        try:

            if hasattr(self.dna_selector, "get_dna"):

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

        return {}

    # =====================================================
    # SAFE NUMBER
    # =====================================================

    @staticmethod
    def _number(
        value: Any,
        default: float = 0.0,
    ) -> float:

        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return default

        return number if math.isfinite(number) else default

    # =====================================================
    # CONFIDENCE NORMALIZATION
    # =====================================================

    def normalize_confidence(
        self,
        confidence: Any,
    ) -> float:

        value = self._number(confidence)

        if value <= 1:
            value *= 100

        return max(
            0.0,
            min(value, 100.0),
        )

    # =====================================================
    # RR SCORE
    # =====================================================

    def calculate_rr_score(
        self,
        rr: float,
    ) -> float:

        if rr < self.minimum_rr:
            return 0.0

        if rr >= 3.0:
            return 30.0

        if rr >= 2.0:
            return 20.0

        return 10.0

    # =====================================================
    # DNA SCORE
    # =====================================================

    def calculate_dna_score(
        self,
        dna: Dict,
        timeframe: str,
    ) -> float:

        if not dna:
            return 0.0

        status = str(
            dna.get(
                "status",
                dna.get("dna_status", ""),
            )
        ).upper()

        if status in {
            "DATA_NOT_ENOUGH",
            "INSUFFICIENT_DATA",
            "UNVALIDATED",
            "SAMPLE_SUFFICIENT",
        }:
            return 0.0

        score = 0.0

        win_rate = self._number(
            dna.get("win_rate", 0)
        )

        if win_rate <= 1:
            win_rate *= 100

        if win_rate >= 70:
            score += 15

        elif win_rate >= 60:
            score += 10

        elif win_rate >= 55:
            score += 5

        # -------------------------------------------------
        # Sample size
        # -------------------------------------------------

        sample_size = self._number(
            dna.get(
                "sample_size",
                dna.get("samples", 0),
            )
        )

        if sample_size >= 1000:
            score += 10

        elif sample_size >= 300:
            score += 7

        elif sample_size >= 100:
            score += 4

        # -------------------------------------------------
        # Best timeframe
        # -------------------------------------------------

        best_timeframe = str(
            dna.get(
                "best_timeframe",
                "",
            )
        ).upper()

        requested_timeframe = str(timeframe).upper()

        timeframe_aliases = {
            "5M": "M5",
            "15M": "M15",
            "30M": "M30",
            "1H": "H1",
            "2H": "H2",
            "4H": "H4",
            "6H": "H6",
            "8H": "H8",
            "12H": "H12",
            "1D": "D1",
        }

        best_timeframe = timeframe_aliases.get(
            best_timeframe,
            best_timeframe,
        )
        requested_timeframe = timeframe_aliases.get(
            requested_timeframe,
            requested_timeframe,
        )

        if best_timeframe and best_timeframe == requested_timeframe:
            score += 5

        return min(score, 30.0)

    # =====================================================
    # MINIMUM SCORE
    # =====================================================

    def get_minimum_score(
        self,
        dna: Dict,
    ) -> float:

        value = dna.get(
            "minimum_score",
            dna.get(
                "min_score",
                self.minimum_signal_score,
            ),
        )

        return max(
            self.minimum_signal_score,
            min(
                self._number(value, self.minimum_signal_score),
                self.maximum_score,
            ),
        )

    # =====================================================
    # MAIN CALCULATE
    # =====================================================

    def calculate(
        self,
        signal: Optional[Dict],
    ):

        if not signal:
            return 0

        direction = str(
            signal.get(
                "signal",
                signal.get(
                    "direction",
                    "",
                ),
            )
        ).upper()

        if direction not in {
            "BUY",
            "SELL",
        }:
            return 0

        symbol = str(
            signal.get(
                "symbol",
                "",
            )
        )

        timeframe = str(
            signal.get(
                "timeframe",
                "",
            )
        )

        if not symbol or not timeframe:
            return 0

        # =================================================
        # BASE
        # =================================================

        score = self.base_signal_score

        # =================================================
        # CONFLUENCE
        # =================================================

        confluence = self._number(
            signal.get(
                "confluence",
                0,
            )
        )

        # SignalEngine reports confluence as a percentage (0..100).
        # Accept legacy ratios (0..1) without saturating the score.
        if 0.0 <= confluence <= 1.0:
            confluence *= 100.0

        confluence = max(0.0, min(confluence, 100.0))
        confluence_score = (
            confluence / 100.0
        ) * self.max_confluence_score

        score += confluence_score

        # =================================================
        # RISK / RR
        # =================================================

        risk = signal.get("risk")

        rr = 0.0

        if isinstance(risk, dict):

            rr = self._number(
                risk.get(
                    "rr1",
                    risk.get(
                        "rr",
                        0,
                    ),
                )
            )

        else:

            rr = self._number(
                signal.get(
                    "rr",
                    0,
                )
            )

        if rr < self.minimum_rr:
            return 0

        score += self.calculate_rr_score(
            rr
        )

        # =================================================
        # CONFIDENCE
        # =================================================

        confidence = self.normalize_confidence(
            signal.get(
                "confidence",
                0,
            )
        )

        # Confidence contributes up to 20 points.
        score += min(
            confidence * 0.20,
            20.0,
        )

        # =================================================
        # DNA
        # =================================================

        dna = self.get_dna(
            symbol=symbol,
            direction=direction,
            timeframe=timeframe,
            signal=signal,
        )

        dna_score = self.calculate_dna_score(
            dna=dna,
            timeframe=timeframe,
        )

        score += dna_score

        # =================================================
        # FINAL
        # =================================================

        score = max(
            0.0,
            min(
                score,
                self.maximum_score,
            ),
        )

        minimum_score = self.get_minimum_score(
            dna
        )

        # If DNA explicitly defines a threshold,
        # attach the information for Scanner.
        result = {
            "final_score": round(score, 2),
            "score": round(score, 2),

            "base_score": round(
                self.base_signal_score,
                2,
            ),

            "confluence_score": round(
                confluence_score,
                2,
            ),

            "rr_score": round(
                self.calculate_rr_score(rr),
                2,
            ),

            "confidence_score": round(
                min(
                    confidence * 0.20,
                    20.0,
                ),
                2,
            ),

            "dna_score": round(
                dna_score,
                2,
            ),

            "rr": rr,

            "minimum_score": minimum_score,
            "dna_minimum_score": minimum_score,

            "dna_status": str(
                dna.get(
                    "status",
                    dna.get("dna_status", "DATA_NOT_ENOUGH"),
                )
            ).upper(),

            "symbol": symbol,
            "direction": direction,
            "timeframe": timeframe,
        }

        # Keep compatibility with old Scanner:
        # old code expects a numeric result.
        #
        # Scanner can use:
        # result["final_score"]
        #
        # New architecture can use the full dict.
        return result

    # =====================================================
    # VALIDATE
    # =====================================================

    def validate(
        self,
        signal: Dict,
    ) -> bool:

        result = self.calculate(
            signal
        )

        if not isinstance(
            result,
            dict,
        ):
            return False

        score = self._number(
            result.get(
                "final_score",
                0,
            )
        )

        minimum_score = self._number(
            result.get(
                "minimum_score",
                result.get("dna_minimum_score", self.minimum_signal_score),
            )
        )

        if score < minimum_score:
            return False

        if self._number(
            result.get(
                "rr",
                0,
            )
        ) < self.minimum_rr:
            return False

        return True
