"""Conservative walk-forward and untouched-OOS evidence gate."""
from __future__ import annotations

from typing import Any, Dict

import pandas as pd


class WalkForwardValidator:
    """Validate chronological experiment metrics without promoting weak evidence.

    A result is never validated from profit factor alone. The caller must
    provide sample counts, data-quality/cost attestations and an explicit
    untouched-OOS declaration produced by the backtest runner.
    """

    def __init__(
        self,
        train_ratio: float = 0.6,
        val_ratio: float = 0.2,
        oos_ratio: float = 0.2,
        *,
        minimum_train_samples: int = 100,
        minimum_validation_samples: int = 30,
        minimum_oos_samples: int = 100,
        maximum_oos_degradation: float = 0.30,
    ):
        if any(value <= 0 for value in (train_ratio, val_ratio, oos_ratio)):
            raise ValueError("All split ratios must be positive")
        if abs((train_ratio + val_ratio + oos_ratio) - 1.0) >= 1e-6:
            raise ValueError("Ratios must sum to 1.0")
        if min(minimum_train_samples, minimum_validation_samples,
               minimum_oos_samples) < 1:
            raise ValueError("Minimum sample counts must be positive")
        if not 0 <= maximum_oos_degradation < 1:
            raise ValueError("maximum_oos_degradation must be in [0, 1)")

        self.train_ratio = train_ratio
        self.val_ratio = val_ratio
        self.oos_ratio = oos_ratio
        self.minimum_train_samples = minimum_train_samples
        self.minimum_validation_samples = minimum_validation_samples
        self.minimum_oos_samples = minimum_oos_samples
        self.maximum_oos_degradation = maximum_oos_degradation

    def split_data(self, data: pd.DataFrame) -> Dict[str, pd.DataFrame]:
        """Split in existing chronological order; never shuffle time series."""
        if not isinstance(data, pd.DataFrame):
            raise TypeError("data must be a pandas DataFrame")
        if data.empty:
            return {"train": data.copy(), "validation": data.copy(), "oos": data.copy()}
        ordered = data.copy()
        for column in ("timestamp", "timestamp_utc", "time"):
            if column in ordered.columns:
                ordered = ordered.sort_values(column, kind="stable").reset_index(drop=True)
                break
        n = len(ordered)
        train_end = int(n * self.train_ratio)
        val_end = int(n * (self.train_ratio + self.val_ratio))
        return {
            "train": ordered.iloc[:train_end].copy(),
            "validation": ordered.iloc[train_end:val_end].copy(),
            "oos": ordered.iloc[val_end:].copy(),
        }

    @staticmethod
    def _sample_count(metrics: Dict[str, Any]) -> int:
        for key in ("sample_size", "trade_count", "closed_trades", "n"):
            try:
                value = int(metrics.get(key, 0))
                return max(0, value)
            except (TypeError, ValueError, OverflowError):
                continue
        return 0

    @staticmethod
    def _finite_metric(metrics: Dict[str, Any], key: str) -> float | None:
        try:
            value = float(metrics[key])
        except (KeyError, TypeError, ValueError, OverflowError):
            return None
        if not pd.notna(value) or value in (float("inf"), float("-inf")):
            return None
        return value

    def validate(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Return CANDIDATE unless every predeclared evidence gate is satisfied."""
        results = results if isinstance(results, dict) else {}
        train = results.get("train_metrics") or {}
        validation = results.get("validation_metrics") or {}
        oos = results.get("oos_metrics") or {}
        if not all(isinstance(item, dict) for item in (train, validation, oos)):
            train, validation, oos = {}, {}, {}

        train_pf = self._finite_metric(train, "profit_factor")
        oos_pf = self._finite_metric(oos, "profit_factor")
        train_count = self._sample_count(train)
        validation_count = self._sample_count(validation)
        oos_count = self._sample_count(oos)
        degradation = (
            (train_pf - oos_pf) / train_pf
            if train_pf is not None and oos_pf is not None and train_pf > 0
            else None
        )

        checks = {
            "minimum_train_sample": train_count >= self.minimum_train_samples,
            "minimum_validation_sample": validation_count >= self.minimum_validation_samples,
            "minimum_oos_sample": oos_count >= self.minimum_oos_samples,
            "train_profit_factor_available": train_pf is not None and train_pf > 0,
            "oos_profit_factor_above_one": oos_pf is not None and oos_pf > 1.0,
            "oos_degradation_within_limit": (
                degradation is not None
                and degradation <= self.maximum_oos_degradation
            ),
            "data_quality_passed": results.get("data_quality_passed") is True,
            "costs_included": results.get("costs_included") is True,
            "oos_untouched": results.get("oos_untouched") is True,
            "chronological_validation": results.get("chronological_validation") is True,
        }
        failed = [name for name, passed in checks.items() if not passed]
        return {
            "status": "WALK_FORWARD_OOS_VALIDATED" if not failed else "CANDIDATE",
            "validated": not failed,
            "checks": checks,
            "failed_checks": failed,
            "degradation_score": degradation,
            "sample_counts": {
                "train": train_count,
                "validation": validation_count,
                "oos": oos_count,
            },
            "thresholds": {
                "minimum_train_samples": self.minimum_train_samples,
                "minimum_validation_samples": self.minimum_validation_samples,
                "minimum_oos_samples": self.minimum_oos_samples,
                "maximum_oos_degradation": self.maximum_oos_degradation,
            },
            "train_metrics": train,
            "validation_metrics": validation,
            "oos_metrics": oos,
            "note": (
                "Validation is evidence-gated; sample volume or profit factor alone "
                "cannot promote DNA or modify production scoring."
            ),
        }
