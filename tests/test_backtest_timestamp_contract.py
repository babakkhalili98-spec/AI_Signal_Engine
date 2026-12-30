from datetime import datetime, timezone

import pytest

from RnD.backtest_engine import BacktestEngine


@pytest.mark.parametrize("value", [
    1704067200,
    "1704067200",
    1704067200000,
    "1704067200000",
    1704067200000000,
    "1704067200000000",
    1704067200000000000,
    "1704067200000000000",
    "2024-01-01T00:00:00Z",
    "2024-01-01T03:30:00+03:30",
])
def test_backtest_engine_normalizes_all_supported_timestamp_units(value):
    assert BacktestEngine._timestamp(value) == datetime(2024, 1, 1, tzinfo=timezone.utc)


def test_backtest_engine_rejects_ambiguous_epoch():
    with pytest.raises(ValueError):
        BacktestEngine._timestamp("12345")
