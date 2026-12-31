"""Exact lazy enumeration of family-level 4-8 main x 1-3 helper combinations."""
from itertools import combinations
from math import comb
from RnD.research_catalog import MAIN_FAMILIES, HELPER_FAMILIES

MAIN_SIZES = (4, 5, 6, 7, 8)
HELPER_SIZES = (1, 2, 3)

def exhaustive_family_combination_count(main=MAIN_FAMILIES, helpers=HELPER_FAMILIES, helper_sizes=HELPER_SIZES):
    return sum(comb(len(main), k) for k in MAIN_SIZES) * sum(comb(len(helpers), k) for k in helper_sizes)

def iter_exhaustive_family_combinations(main=MAIN_FAMILIES, helpers=HELPER_FAMILIES, helper_sizes=HELPER_SIZES):
    """Yield every unordered family set once, in deterministic order, without materializing."""
    if len(set(main)) != len(main) or len(set(helpers)) != len(helpers):
        raise ValueError("family catalogues must be unique")
    for main_size in MAIN_SIZES:
        for main_set in combinations(main, main_size):
            for helper_size in helper_sizes:
                for helper_set in combinations(helpers, helper_size):
                    yield main_set, helper_set

def combine_family_events(events, main_families, helper_families, family_for_event,
                          direction, max_age, variant_selection=None):
    """AND explicitly selected event variants; never OR-collapse a family.

    variant_selection must map every selected family to one exact event name.
    Each chosen event gets its own causal age window before cross-family AND.
    """
    import pandas as pd
    if direction not in ("BUY", "SELL") or max_age < 0:
        raise ValueError("invalid direction or max_age")
    required = list(main_families) + list(helper_families)
    if not isinstance(variant_selection, dict):
        raise ValueError("variant_selection is required; family-level OR is prohibited")
    if set(variant_selection) != set(required):
        raise ValueError("variant_selection must name exactly one variant for every selected family")
    by_name = {}
    for name, sides in events.items():
        by_name[name] = sides[direction].fillna(False).astype(bool)
    confirmations = []
    for family in required:
        name = variant_selection[family]
        if name not in by_name or family_for_event(name) != family:
            raise ValueError(f"unknown or mismatched event variant: {family}:{name}")
        confirmations.append(
            by_name[name].rolling(max_age + 1, min_periods=1).max().astype(bool)
        )
    return pd.concat(confirmations, axis=1).all(axis=1)
