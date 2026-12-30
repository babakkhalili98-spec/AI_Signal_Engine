"""Canonical combination-size policy for research runs.

The full research catalogue remains 1-8 main families. The next focused
experiment uses 4-7 main families. Smaller and larger sizes remain available
for separate studies; they are not silently discarded.
"""
from __future__ import annotations

ALL_MAIN_FAMILY_SIZES = tuple(range(1, 9))
CURRENT_TEST_MAIN_FAMILY_SIZES = (4, 5, 6, 7)
HELPER_FAMILY_SIZES = tuple(range(0, 6))


def validate_main_family_sizes(sizes: tuple[int, ...] | list[int]) -> tuple[int, ...]:
    values = tuple(sizes)
    if not values or len(set(values)) != len(values):
        raise ValueError("main-family sizes must be nonempty and unique")
    if any(type(value) is not int or value not in ALL_MAIN_FAMILY_SIZES for value in values):
        raise ValueError("main-family sizes must be between 1 and 8")
    return values


def validate_helper_family_sizes(sizes: tuple[int, ...] | list[int]) -> tuple[int, ...]:
    values = tuple(sizes)
    if not values or len(set(values)) != len(values):
        raise ValueError("helper-family sizes must be nonempty and unique")
    if any(type(value) is not int or value not in HELPER_FAMILY_SIZES for value in values):
        raise ValueError("helper-family sizes must be between 0 and 5")
    return values
