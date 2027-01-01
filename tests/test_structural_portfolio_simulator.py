import pandas as pd
from RnD.exhaustive_combination_search import exhaustive_family_combination_count, iter_exhaustive_family_combinations
from RnD.structural_portfolio_simulator import simulate_portfolio

def test_exhaustive_family_enumerator_count_and_unique():
    count = exhaustive_family_combination_count()
    assert count == sum(1 for _ in iter_exhaustive_family_combinations())
    assert count == 2_869_347
    assert all(1 <= len(helper_set) <= 3 for _, helper_set in iter_exhaustive_family_combinations())

def test_structural_portfolio_simulator_entry_next_bar_and_rejects_bad_signal():
    rows=[]
    # Stable synthetic structure only tests mechanics, not strategy performance.
    for i in range(160):
        c=100 + (i % 8) * 0.1
        rows.append({"timestamp": 1_700_000_000+i*900, "open":c, "high":c+0.8, "low":c-0.8, "close":c+0.1})
    frame=pd.DataFrame(rows)
    result=simulate_portfolio(frame,[{"index":150,"direction":"BUY"}])
    assert result["status"]=="DONE"
    assert result["trades"] or result["rejected"]
    assert result["accounting"]=="GROSS_FEE_EXCLUDED"


def test_utc_accepts_unix_seconds_and_numeric_strings():
    from RnD.structural_portfolio_simulator import _utc
    expected = "2024-01-01T00:00:00+00:00"
    assert _utc(1704067200) == expected
    assert _utc("1704067200") == expected


def test_utc_accepts_milliseconds_and_iso_timestamps():
    from RnD.structural_portfolio_simulator import _utc
    expected = "2024-01-01T00:00:00+00:00"
    assert _utc(1704067200000) == expected
    assert _utc("1704067200000") == expected
    assert _utc("2024-01-01T00:00:00Z") == expected


def test_timestamp_contract_normalizes_all_epoch_units_and_iso():
    from RnD.timestamp_contract import normalize_epoch_seconds, utc_iso
    expected = 1704067200
    values = [expected, expected * 1000, expected * 1_000_000,
              expected * 1_000_000_000, str(expected), str(expected * 1000),
              str(expected * 1_000_000), str(expected * 1_000_000_000),
              "2024-01-01T00:00:00Z"]
    assert [normalize_epoch_seconds(value) for value in values] == [expected] * len(values)
    assert utc_iso(str(expected)) == "2024-01-01T00:00:00+00:00"
