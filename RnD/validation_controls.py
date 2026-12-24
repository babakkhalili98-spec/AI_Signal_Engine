"""Research validation controls for point-in-time and historical/live parity.

These helpers validate signal/feature calculations only. They never place or
simulate orders. Production integration must call them from the relevant
research and replay pipelines before accepting performance claims.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, Mapping, Optional, Sequence

import numpy as np
import pandas as pd


class ValidationControlError(AssertionError):
    """Raised when a validation control detects a reproducibility failure."""


class LookAheadBiasError(ValidationControlError):
    """Raised when adding future rows changes an earlier feature value."""


@dataclass(frozen=True)
class ReconciliationReport:
    matched: int
    missing_from_observed: tuple[str, ...]
    missing_from_replay: tuple[str, ...]
    mismatched: Mapping[str, tuple[str, ...]]

    @property
    def passed(self) -> bool:
        return not (
            self.missing_from_observed
            or self.missing_from_replay
            or self.mismatched
        )


def _as_frame(value: Any, label: str) -> pd.DataFrame:
    if isinstance(value, pd.Series):
        return value.to_frame(name=value.name or "value")
    if not isinstance(value, pd.DataFrame):
        raise TypeError(f"{label} must return a pandas Series or DataFrame")
    return value


def assert_prefix_invariance(
    candles: pd.DataFrame,
    feature_builder: Callable[[pd.DataFrame], Any],
    *,
    columns: Optional[Sequence[str]] = None,
    min_prefix: int = 2,
    rtol: float = 1e-9,
    atol: float = 1e-12,
) -> Dict[str, Any]:
    """Prove that future rows do not alter features at earlier timestamps.

    The builder is rerun on every historical prefix and on the complete frame.
    At each timestamp, its prefix result must equal the corresponding full-run
    result. This detects common negative-shift, centered-window and
    future-dependent normalization leaks.
    """
    if not isinstance(candles, pd.DataFrame) or candles.empty:
        raise ValueError("candles must be a non-empty DataFrame")
    if min_prefix < 1:
        raise ValueError("min_prefix must be positive")

    full = _as_frame(feature_builder(candles.copy()), "feature_builder")
    if not full.index.is_unique:
        raise ValueError("feature output index must be unique")
    selected = list(columns) if columns is not None else list(full.columns)
    missing = set(selected) - set(full.columns)
    if missing:
        raise ValueError(f"requested feature columns missing: {sorted(missing)}")

    checked = 0
    for end in range(min_prefix, len(candles) + 1):
        prefix = candles.iloc[:end].copy()
        prefix_result = _as_frame(feature_builder(prefix), "feature_builder")
        timestamp = candles.index[end - 1]
        if timestamp not in full.index or timestamp not in prefix_result.index:
            raise ValidationControlError(
                f"feature output missing decision timestamp: {timestamp}"
            )
        expected = full.loc[timestamp, selected]
        actual = prefix_result.loc[timestamp, selected]
        expected_values = pd.to_numeric(expected, errors="coerce").to_numpy(dtype=float)
        actual_values = pd.to_numeric(actual, errors="coerce").to_numpy(dtype=float)
        equal = np.isclose(
            expected_values, actual_values, rtol=rtol, atol=atol, equal_nan=True
        )
        if not bool(np.all(equal)):
            bad = [selected[i] for i, same in enumerate(equal) if not same]
            raise LookAheadBiasError(
                f"future data changed earlier features at {timestamp}: {bad}"
            )
        checked += 1

    return {"passed": True, "timestamps_checked": checked, "features": selected}


def assert_indicator_parity(
    candles: pd.DataFrame,
    batch_calculator: Callable[[pd.DataFrame], Any],
    incremental_calculator: Callable[[pd.DataFrame], Any],
    *,
    columns: Optional[Sequence[str]] = None,
    rtol: float = 1e-8,
    atol: float = 1e-10,
) -> Dict[str, Any]:
    """Compare batch-history and incremental/live calculations on same bars.

    Both calculators must return a Series/DataFrame indexed by candle close
    time. Only identical, closed-candle inputs should be supplied.
    """
    if not isinstance(candles, pd.DataFrame) or candles.empty:
        raise ValueError("candles must be a non-empty DataFrame")
    batch = _as_frame(batch_calculator(candles.copy()), "batch_calculator")
    live = _as_frame(incremental_calculator(candles.copy()), "incremental_calculator")
    if not batch.index.is_unique or not live.index.is_unique:
        raise ValueError("indicator output indexes must be unique")
    selected = list(columns) if columns is not None else list(batch.columns)
    if set(selected) - set(batch.columns) or set(selected) - set(live.columns):
        raise ValidationControlError("batch/live indicator columns do not match")
    common = batch.index.intersection(live.index)
    if len(common) != len(candles):
        raise ValidationControlError(
            "batch/live outputs must cover every supplied closed candle"
        )
    for timestamp in common:
        left = pd.to_numeric(batch.loc[timestamp, selected], errors="coerce").to_numpy(dtype=float)
        right = pd.to_numeric(live.loc[timestamp, selected], errors="coerce").to_numpy(dtype=float)
        if not bool(np.all(np.isclose(left, right, rtol=rtol, atol=atol, equal_nan=True))):
            raise ValidationControlError(
                f"historical/live indicator mismatch at {timestamp}"
            )
    return {"passed": True, "timestamps_compared": len(common), "indicators": selected}


def reconcile_signal_records(
    replay_records: Iterable[Mapping[str, Any]],
    observed_records: Iterable[Mapping[str, Any]],
    *,
    identity_fields: Sequence[str] = ("symbol", "timeframe", "side"),
    timestamp_field: str = "signal_timestamp",
    timestamp_tolerance_seconds: float = 0.0,
) -> ReconciliationReport:
    """Compare replayed and observed signal records by stable signal_id.

    Records are signal observations, not orders or fills. Timestamps are
    compared as UTC-aware instants; naive timestamps are interpreted as UTC.
    """
    def index_records(records: Iterable[Mapping[str, Any]], source: str):
        indexed: Dict[str, Mapping[str, Any]] = {}
        for record in records:
            signal_id = str(record.get("signal_id", "")).strip()
            if not signal_id:
                raise ValueError(f"{source} record is missing signal_id")
            if signal_id in indexed:
                raise ValueError(f"duplicate {source} signal_id: {signal_id}")
            indexed[signal_id] = record
        return indexed

    replay = index_records(replay_records, "replay")
    observed = index_records(observed_records, "observed")
    replay_ids, observed_ids = set(replay), set(observed)
    mismatches: Dict[str, tuple[str, ...]] = {}

    for signal_id in sorted(replay_ids & observed_ids):
        differences = []
        for field in identity_fields:
            if replay[signal_id].get(field) != observed[signal_id].get(field):
                differences.append(field)
        replay_time = replay[signal_id].get(timestamp_field)
        observed_time = observed[signal_id].get(timestamp_field)
        if replay_time is None or observed_time is None:
            differences.append(timestamp_field)
        else:
            left = pd.Timestamp(replay_time)
            right = pd.Timestamp(observed_time)
            left = left.tz_localize("UTC") if left.tzinfo is None else left.tz_convert("UTC")
            right = right.tz_localize("UTC") if right.tzinfo is None else right.tz_convert("UTC")
            delta = abs((left - right).total_seconds())
            if delta > timestamp_tolerance_seconds:
                differences.append(timestamp_field)
        if differences:
            mismatches[signal_id] = tuple(differences)

    return ReconciliationReport(
        matched=len(replay_ids & observed_ids),
        missing_from_observed=tuple(sorted(replay_ids - observed_ids)),
        missing_from_replay=tuple(sorted(observed_ids - replay_ids)),
        mismatched=mismatches,
    )
