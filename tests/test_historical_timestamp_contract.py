from datetime import datetime, timezone

import pytest

from RnD.historical_signal_simulator import HistoricalSignalSimulator
from RnD.experiment_result import parse_datetime


@pytest.mark.parametrize("value", [
    1704067200, "1704067200",
    1704067200000, "1704067200000",
    1704067200000000, "1704067200000000",
    1704067200000000000, "1704067200000000000",
    "2024-01-01T00:00:00Z",
])
def test_historical_simulator_uses_canonical_timestamp_units(value):
    expected = datetime(2024, 1, 1, tzinfo=timezone.utc)
    assert HistoricalSignalSimulator()._parse_timestamp(value) == expected
    assert parse_datetime(value) == expected


def test_naive_datetime_is_normalized_to_utc():
    value = datetime(2024, 1, 1)
    expected = datetime(2024, 1, 1, tzinfo=timezone.utc)
    assert HistoricalSignalSimulator()._parse_timestamp(value) == expected
    assert parse_datetime(value) == expected


def test_historical_simulator_sorts_mixed_epoch_units_chronologically():
    simulator = HistoricalSignalSimulator()
    observed = []

    def no_signal(history, current):
        observed.append(current["close"])
        return None

    candles = [
        {"timestamp": "1704068100", "close": 101},
        {"timestamp": 1704067200000, "close": 100},
    ]
    simulator.simulate(candles, "BTCUSDT", "CRYPTO", "CRYPTO", "15m", no_signal)
    assert observed == [100, 101]


def test_invalid_timestamp_is_not_silently_replaced_with_now():

    with pytest.raises(ValueError):
        HistoricalSignalSimulator()._parse_timestamp("12345")
    with pytest.raises(ValueError):
        parse_datetime("12345")
