"""
AI Signal Engine
DNA Selector
Version: 1.0

Resolves DNA independently for:

    Asset × Direction × Timeframe

Example:

    BTCUSDT × BUY  × H1
    BTCUSDT × SELL × H1
    BTCUSDT × BUY  × H4
    BTCUSDT × SELL × H4

Direction-specific DNA is preferred.
Legacy Asset × Timeframe DNA is supported as fallback.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional


class DNASelector:

    DIRECTIONS = ("BUY", "SELL")

    TIMEFRAMES = (
        "M5",
        "M15",
        "M30",
        "H1",
        "H2",
        "H4",
        "H6",
        "H8",
        "H12",
        "D1",
    )

    def __init__(
        self,
        research_database=None,
        base_path: Optional[str] = None,
    ):
        self.logger = logging.getLogger("DNASelector")
        self.research_database = research_database

        if base_path:
            self.base_path = Path(base_path)
        else:
            self.base_path = (
                Path(__file__).resolve().parent.parent
                / "RnD"
            )

        self.default_min_score = 70.0

    # ---------------------------------------------------------
    # NORMALIZATION
    # ---------------------------------------------------------

    @staticmethod
    def normalize_direction(direction: Any) -> str:
        value = str(direction or "").upper().strip()

        if value in {"BUY", "LONG"}:
            return "BUY"

        if value in {"SELL", "SHORT"}:
            return "SELL"

        return ""

    @staticmethod
    def normalize_timeframe(timeframe: Any) -> str:
        value = str(timeframe or "").upper().strip()

        aliases = {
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
            "D": "D1",
        }

        return aliases.get(value, value)

    # ---------------------------------------------------------
    # LOAD DNA
    # ---------------------------------------------------------

    def get_dna(
        self,
        symbol: str,
        direction: str,
        timeframe: str,
        market: str = "CRYPTO",
    ) -> Dict[str, Any]:

        symbol = str(symbol).upper()
        direction = self.normalize_direction(direction)
        timeframe = self.normalize_timeframe(timeframe)

        # -----------------------------------------------------
        # 1. NEW DIRECTION-SPECIFIC DNA
        # -----------------------------------------------------

        candidates = [
            f"{market}_{symbol}_{direction}_{timeframe}_dna.json",
            f"{market}_{symbol}_{timeframe}_{direction}_dna.json",
        ]

        dna_dir = self.base_path / "knowledge" / "dna"

        for filename in candidates:
            filepath = dna_dir / filename

            if filepath.exists():
                try:
                    import json

                    with open(
                        filepath,
                        "r",
                        encoding="utf-8",
                    ) as file:
                        data = json.load(file)

                    data["_dna_source"] = "direction_specific"
                    data["_dna_key"] = (
                        f"{symbol}:{direction}:{timeframe}"
                    )

                    return self._normalize_dna(
                        data,
                        direction,
                        timeframe,
                    )

                except Exception:
                    self.logger.exception(
                        "Failed loading DNA: %s",
                        filepath,
                    )

        # -----------------------------------------------------
        # 2. LEGACY ASSET × TIMEFRAME FILES
        # -----------------------------------------------------

        legacy_timeframes = {
            "M5": ("5m",),
            "M15": ("15m",),
            "M30": ("30m",),
            "H1": ("1H",),
            "H2": ("2H",),
            "H4": ("4H",),
            "H6": ("6H",),
            "H8": ("8H",),
            "H12": ("12H",),
            "D1": ("1D", "1d"),
        }

        for legacy_timeframe in legacy_timeframes.get(timeframe, ()):
            filepath = dna_dir / (
                f"{market}_{symbol}_{legacy_timeframe}_dna.json"
            )

            if filepath.exists():
                try:
                    import json

                    with open(filepath, "r", encoding="utf-8") as file:
                        data = json.load(file)

                    data["_dna_source"] = "legacy_asset_timeframe"
                    data["_dna_key"] = (
                        f"{symbol}:{direction}:{timeframe}"
                    )

                    return self._normalize_dna(
                        data,
                        direction,
                        timeframe,
                    )

                except Exception:
                    self.logger.exception(
                        "Failed loading legacy DNA: %s",
                        filepath,
                    )

        # -----------------------------------------------------
        # 3. DATABASE API
        # -----------------------------------------------------

        if self.research_database is not None:

            try:
                data = self.research_database.load_dna_profile(
                    market=market,
                    symbol=symbol,
                    timeframe=timeframe,
                )

                if data:
                    data["_dna_source"] = "legacy_asset_timeframe"
                    data["_dna_key"] = (
                        f"{symbol}:{direction}:{timeframe}"
                    )

                    return self._normalize_dna(
                        data,
                        direction,
                        timeframe,
                    )

            except Exception:
                self.logger.exception(
                    "ResearchDatabase DNA lookup failed"
                )

        # -----------------------------------------------------
        # 4. NO DNA
        # -----------------------------------------------------

        return self._empty_dna(
            symbol=symbol,
            direction=direction,
            timeframe=timeframe,
        )

    # ---------------------------------------------------------
    # NORMALIZE
    # ---------------------------------------------------------


    def get_research_evidence(self, symbol: str, direction: str, timeframe: str) -> list[Dict[str, Any]]:
        """Return approved research-only evidence for this exact asset context.

        This data is explanatory only; it is not merged into operational DNA
        and must never affect signal scoring or eligibility.
        """
        import json

        symbol = str(symbol or "").upper().strip()
        direction = self.normalize_direction(direction)
        timeframe = self.normalize_timeframe(timeframe)
        timeframe_alias = {
            "M15": "15m", "M30": "30m", "H1": "1h", "H2": "2h",
            "H4": "4h", "H6": "6h", "H8": "8h", "H12": "12h", "D1": "1d",
        }.get(timeframe, timeframe.lower())
        evidence_dir = self.base_path.parent / "data" / "research" / "dna_evidence"
        matches = []
        if not evidence_dir.exists():
            return matches
        for path in sorted(evidence_dir.glob("*.json")):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.logger.warning("Skipping invalid research DNA evidence: %s", path)
                continue
            scope = record.get("scope") or {}
            if (
                record.get("record_type") == "APPROVED_RESEARCH_DNA_EVIDENCE"
                and record.get("dna_status", "ACTIVE") != "SUPERSEDED"
                and str(scope.get("symbol", "")).upper() == symbol
                and str(scope.get("direction", "")).upper() == direction
                and str(scope.get("timeframe", "")).lower() == timeframe_alias
            ):
                matches.append({
                    "proposal_id": record.get("proposal_id"),
                    "scope": scope,
                    "metrics": record.get("metrics", {}),
                    "research_only": True,
                    "production_activation": record.get(
                        "production_activation",
                        "PROHIBITED_WITHOUT_SEPARATE_EXPLICIT_APPROVAL",
                    ),
                })
        return matches

    def _normalize_dna(
        self,
        dna: Dict[str, Any],
        direction: str,
        timeframe: str,
    ) -> Dict[str, Any]:

        result = dict(dna)

        result["direction"] = direction
        result["timeframe"] = timeframe

        result["dna_status"] = self._status(dna)

        result["minimum_score"] = self._number(
            dna.get(
                "minimum_score",
                dna.get(
                    "min_score",
                    dna.get(
                        "minimum_signal_score",
                        self.default_min_score,
                    ),
                ),
            ),
            self.default_min_score,
        )

        result["win_rate"] = self._number(
            dna.get(
                "win_rate",
                dna.get(
                    "overall_success_rate",
                    0.0,
                ),
            )
        )

        result["sample_size"] = int(
            self._number(
                dna.get(
                    "sample_size",
                    dna.get(
                        "total_signals_observed",
                        0,
                    ),
                )
            )
        )

        result["best_timeframe"] = self.normalize_timeframe(
            dna.get(
                "best_timeframe",
                timeframe,
            )
        )

        result["capital_percent"] = self._number(
            dna.get(
                "capital_percent",
                dna.get(
                    "position_percent",
                    0.0,
                ),
            )
        )

        result["leverage"] = self._number(
            dna.get(
                "leverage",
                0.0,
            )
        )

        return result

    # ---------------------------------------------------------
    # EMPTY DNA
    # ---------------------------------------------------------

    def _empty_dna(
        self,
        symbol: str,
        direction: str,
        timeframe: str,
    ) -> Dict[str, Any]:

        return {
            "symbol": symbol,
            "direction": direction,
            "timeframe": timeframe,
            "dna_status": "DATA_NOT_ENOUGH",
            "sample_size": 0,
            "win_rate": 0.0,
            "minimum_score": self.default_min_score,
            "best_timeframe": timeframe,
            "capital_percent": 0.0,
            "leverage": 0.0,
            "indicator_reactions": {},
            "pattern_reactions": {},
            "support_resistance_reactions": {},
            "_dna_source": "none",
            "_dna_key": (
                f"{symbol}:{direction}:{timeframe}"
            ),
        }

    # ---------------------------------------------------------
    # STATUS
    # ---------------------------------------------------------

    @staticmethod
    def _status(dna: Dict[str, Any]) -> str:

        status = str(
            dna.get(
                "dna_status",
                dna.get(
                    "status",
                    "",
                ),
            )
        ).upper()

        if status:
            return status

        sample = int(
            dna.get(
                "sample_size",
                dna.get(
                    "total_signals_observed",
                    0,
                ),
            )
            or 0
        )

        if sample < 30:
            return "DATA_NOT_ENOUGH"

        # Sample count alone does not validate predictive quality.
        # Production eligibility requires an explicit validation result
        # from a separate out-of-sample / walk-forward process.
        return "UNVALIDATED"

    @staticmethod
    def _number(value: Any, default: float = 0.0) -> float:

        try:
            return float(value)
        except (
            TypeError,
            ValueError,
        ):
            return default