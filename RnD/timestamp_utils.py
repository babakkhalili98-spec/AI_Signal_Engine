"""Timestamp normalization shared by historical candle validation.

This adapter deliberately delegates unit detection to the canonical seconds
contract, then exposes milliseconds for legacy consumers. Mixed epoch units
and numeric-string inputs are normalized row by row rather than guessed from
a batch median.
"""
from __future__ import annotations

import pandas as pd

from RnD.timestamp_contract import normalize_epoch_seconds


def normalize_timestamp(series: pd.Series, label: str = "timestamp") -> pd.Series:
    """Return UTC Unix milliseconds for s/ms/us/ns, numeric strings, or ISO-8601."""
    normalized = []
    for index, value in series.items():
        try:
            normalized.append(normalize_epoch_seconds(value) * 1000)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{label}: invalid timestamp at index {index}: {value!r} ({exc})") from exc
    return pd.Series(normalized, index=series.index, dtype="int64")
