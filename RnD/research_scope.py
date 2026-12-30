"""Research scope definitions; no live DNA or execution changes."""
from itertools import combinations
from RnD.combination_plan import MAIN, HELPERS, SIZES, iter_combinations

TIMEFRAMES = ("15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d")
DIRECTIONS = ("BUY", "SELL")


def research_variants(main_sizes=SIZES, helper_sizes=(0, 1, 2, 3, 4, 5),
                      include_helper_only=True):
    """Include standalone helpers as well as main/helper combinations.
    Family identifiers are not parameter variants. No implicit live signals.
    """
    yield from iter_combinations(helper_sizes=helper_sizes, sizes=main_sizes)
    if include_helper_only:
        for helper in HELPERS:
            yield (), (helper,)


def validate_registry(registry):
    """Fail closed if a requested family has no implementation."""
    missing = sorted((set(MAIN) | set(HELPERS)) - set(registry))
    if missing:
        raise ValueError("Missing research families: " + ", ".join(missing))
    return True
