import pandas as pd

from RnD.pattern_event_adapter import pattern_event_sets


def _double_top_fixture():
    candles = []
    for index in range(60):
        price = 100.0 + 0.02 * (index % 3)
        high, low, close = price + 1.0, price - 1.0, price
        if index == 20:
            high, low, close = 110.0, 109.0, 109.5
        elif index == 40:
            high, low, close = 110.5, 109.2, 109.8
        if index >= 57:
            high, low, close = 98.5, 96.5, 97.0
        candles.append({"open": close - 0.1, "high": high, "low": low,
                        "close": close, "volume": 1000.0, "timestamp": index})
    return candles


def test_event_matrix_exposes_all_three_pattern_families():
    close = [100.0 + i * 0.1 for i in range(80)]
    frame = pd.DataFrame({
        "timestamp": range(80), "open": [x - 0.05 for x in close],
        "high": [x + 0.5 for x in close], "low": [x - 0.5 for x in close],
        "close": close, "volume": [1000.0] * 80,
    })
    events = pattern_event_sets(frame)
    assert any(name.startswith("classic_pattern_") for name in events)
    assert any(name.startswith("harmonic_pattern_") for name in events)
    assert any(name.startswith("candlestick_pattern_") for name in events)
    assert all(set(value) == {"BUY", "SELL"} for value in events.values())


def test_confirmed_classic_breakout_is_connected_as_sell_event():
    frame = pd.DataFrame(_double_top_fixture())
    events = pattern_event_sets(frame)
    event = events["classic_pattern_double_top"]["SELL"]
    assert bool(event.iloc[-1])


def test_pattern_events_are_prefix_causal():
    candles = _double_top_fixture()
    full = pd.DataFrame(candles)
    prefix = full.iloc[:59].copy()
    full_events = pattern_event_sets(full)
    prefix_events = pattern_event_sets(prefix)
    for name in prefix_events:
        for direction in ("BUY", "SELL"):
            assert bool(prefix_events[name][direction].iloc[-1]) == bool(
                full_events[name][direction].iloc[58]
            )
