"""Timestamp normalization shared by historical candle validation."""
from __future__ import annotations

import pandas as pd


def normalize_timestamp(series: pd.Series, label: str = "timestamp") -> pd.Series:
    """Return UTC Unix milliseconds from epoch s/ms/us/ns or ISO-8601 values."""
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().all():
        if numeric.empty:
            return numeric.astype("int64")
        median = float(numeric.abs().median())
        if median >= 1e17:
            normalized = numeric // 1_000_000
        elif median >= 1e14:
            normalized = numeric // 1_000
        elif median >= 1e11:
            normalized = numeric
        elif median >= 1e8:
            normalized = numeric * 1_000
        else:
            raise ValueError(f"{label}: unrecognized timestamp unit (median={median})")
        return normalized.astype("int64")

    parsed = pd.to_datetime(series, utc=True, errors="coerce")
    if parsed.isna().any():
        invalid = series[parsed.isna()].head(3).tolist()
        raise ValueError(f"{label}: invalid timestamps {invalid}")
    # Pandas may store parsed datetimes at second, millisecond, or nanosecond
    # resolution depending on input and version. Convert the dtype itself to
    # milliseconds before reading the integer representation.
    return parsed.dt.as_unit("ms").astype("int64")
