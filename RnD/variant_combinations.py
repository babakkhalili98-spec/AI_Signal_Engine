"""Variant-level exhaustive enumeration helpers for research-only runs.

Each indicator parameterization remains an independent candidate. No OR reduction
is performed across variants. Family conditions are ANDed only after one variant
has been selected independently from every selected family.
"""
from __future__ import annotations

from itertools import product
from math import prod


def normalize_variant_masks(grouped, *, length):
    """Return {family: {variant_id: bool ndarray}} with stable sorted IDs."""
    import numpy as np
    result = {}
    for family, variants in grouped.items():
        clean = {}
        for variant_id, mask in sorted(variants.items()):
            arr = np.asarray(mask, dtype=bool)
            if arr.ndim != 1 or len(arr) != length:
                raise ValueError(f"invalid mask for {family}:{variant_id}")
            clean[str(variant_id)] = arr
        if clean:
            result[str(family)] = clean
    return result


def apply_causal_age(variant_masks, max_age):
    """Apply a causal current/prior-bar window independently to each variant."""
    import pandas as pd
    if not isinstance(max_age, int) or max_age < 0:
        raise ValueError("max_age must be a non-negative integer")
    return {
        family: {
            variant_id: pd.Series(mask).rolling(max_age + 1, min_periods=1)
                .max().fillna(0).to_numpy(dtype=bool)
            for variant_id, mask in variants.items()
        }
        for family, variants in variant_masks.items()
    }


def variant_combination_count(family_sets, variant_masks):
    """Exact count of parameter-level candidates across family selections."""
    total = 0
    for main_set, helper_set in family_sets:
        selected = (*main_set, *helper_set)
        counts = [len(variant_masks.get(family, {})) for family in selected]
        if not counts or any(count == 0 for count in counts):
            continue
        total += prod(counts)
    return total


def iter_variant_candidates(family_sets, variant_masks, *, length):
    """Lazily yield every independent variant selection and its AND mask."""
    import numpy as np
    for main_set, helper_set in family_sets:
        families = (*main_set, *helper_set)
        choices = [tuple(variant_masks.get(family, {}).items()) for family in families]
        if not choices or any(not choice for choice in choices):
            continue
        for selected in product(*choices):
            variant_ids = {
                family: variant_id
                for family, (variant_id, _mask) in zip(families, selected)
            }
            combined = np.ones(length, dtype=bool)
            for _variant_id, mask in selected:
                combined &= mask
            yield {
                "main_families": tuple(main_set),
                "helper_families": tuple(helper_set),
                "variant_ids": variant_ids,
                "mask": combined,
            }


def iter_variant_search(family_sets, variant_masks, *, length, train_mask,
                        validation_mask, min_events):
    """Exact branch-and-bound enumeration.

    A partial AND-mask with fewer than min_events completed trades in either
    selection split cannot become eligible after adding more AND conditions.
    Such a whole descendant branch is emitted as one auditable PRUNED_BRANCH
    record with its exact descendant count; no arbitrary top-K or sampling is used.
    """
    import numpy as np
    train_mask = np.asarray(train_mask, dtype=bool)
    validation_mask = np.asarray(validation_mask, dtype=bool)
    if train_mask.shape != (length,) or validation_mask.shape != (length,):
        raise ValueError("split masks must match the candle count")
    if min_events < 1:
        raise ValueError("min_events must be positive")
    for main_set, helper_set in family_sets:
        families = (*main_set, *helper_set)
        choices = [tuple(variant_masks.get(family, {}).items()) for family in families]
        if not choices or any(not choice for choice in choices):
            continue

        def walk(depth, combined, selected):
            family = families[depth]
            for variant_id, variant_mask in choices[depth]:
                mask = np.asarray(variant_mask, dtype=bool)
                next_mask = mask.copy() if combined is None else (combined & mask)
                next_selected = (*selected, (family, variant_id))
                train_count = int(np.count_nonzero(next_mask & train_mask))
                validation_count = int(np.count_nonzero(next_mask & validation_mask))
                descendants = 1
                for remaining in choices[depth + 1:]:
                    descendants *= len(remaining)
                if train_count < min_events or validation_count < min_events:
                    yield {
                        "kind": "PRUNED_BRANCH",
                        "main_families": tuple(main_set),
                        "helper_families": tuple(helper_set),
                        "variant_prefix": dict(next_selected),
                        "pruned_descendant_count": descendants,
                        "train_completed_upper_bound": train_count,
                        "validation_completed_upper_bound": validation_count,
                        "reason": "AND_CANNOT_INCREASE_COMPLETED_TRADE_COUNTS",
                    }
                    continue
                if depth == len(families) - 1:
                    yield {
                        "kind": "CANDIDATE",
                        "main_families": tuple(main_set),
                        "helper_families": tuple(helper_set),
                        "variant_ids": dict(next_selected),
                        "mask": next_mask,
                    }
                else:
                    yield from walk(depth + 1, next_mask, next_selected)

        yield from walk(0, None, ())
