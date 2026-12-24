"""Relative target-priority allocation policy.

Weights express ordering preference (TP1 > TP2 > TP3), not fixed
percentages. Normalize to 100 only when a journal or plan needs quantities.
"""
from __future__ import annotations

DEFAULT_TARGET_PRIORITY_WEIGHTS = (3.0, 2.0, 1.0)


def allocation_percentages(target_count: int, explicit=None) -> list[float]:
    if not isinstance(target_count, int) or not 1 <= target_count <= 3:
        raise ValueError("target_count must be between one and three")
    if explicit is not None:
        values = [float(value) for value in explicit]
        if len(values) != target_count:
            raise ValueError("Provide one allocation for every target")
        if any(value <= 0 for value in values):
            raise ValueError("Allocations must be positive")
        if any(values[i] <= values[i + 1] for i in range(len(values) - 1)):
            raise ValueError("Earlier targets must receive a larger allocation")
        if abs(sum(values) - 100.0) > 1e-6:
            raise ValueError("Explicit allocations must sum to 100%")
        return values
    weights = DEFAULT_TARGET_PRIORITY_WEIGHTS[:target_count]
    total = sum(weights)
    values = [weight / total * 100.0 for weight in weights]
    values[-1] = 100.0 - sum(values[:-1])
    return values
