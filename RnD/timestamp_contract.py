"""Canonical timestamp contract for all R&D candle pipelines.

Internal representation: integer Unix seconds in UTC.
Accepted inputs: epoch seconds/milliseconds/microseconds/nanoseconds (numeric
or numeric strings) and ISO-8601 strings. Unknown/ambiguous values fail closed.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any


def normalize_epoch_seconds(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError("boolean is not a valid timestamp")
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        text = str(value).strip()
        if not text:
            raise ValueError("empty timestamp")
        try:
            number = float(text)
        except ValueError:
            number = None
    if number is not None:
        if not math.isfinite(number):
            raise ValueError(f"non-finite timestamp: {value!r}")
        magnitude = abs(number)
        if magnitude >= 1e17:
            number /= 1e9
        elif magnitude >= 1e14:
            number /= 1e6
        elif magnitude >= 1e11:
            number /= 1e3
        elif magnitude < 1e9:
            raise ValueError(f"unrecognized epoch timestamp unit: {value!r}")
        return int(number)
    text = str(value).strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"unsupported timestamp: {value!r}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return int(parsed.astimezone(timezone.utc).timestamp())


def utc_iso(value: Any) -> str:
    return datetime.fromtimestamp(normalize_epoch_seconds(value), timezone.utc).isoformat()
