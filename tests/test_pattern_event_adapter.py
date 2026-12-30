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

def _bullish_gartley_fixture():
    points = [(14, 100.0), (24, 120.0), (34, 107.64), (44, 115.0), (54, 104.28)]
    closes = [106.0] * 60
    for (start_i, start_p), (end_i, end_p) in zip(points, points[1:]):
        for offset in range(end_i - start_i + 1):
            fraction = offset / (end_i - start_i)
            closes[start_i + offset] = start_p + (end_p - start_p) * fraction
    for index in range(55, 60):
        closes[index] = 104.28 + (104.8 - 104.28) * ((index - 54) / 5)
    return [
        {"timestamp": index, "open": close - (0.5 if index == 59 else 0.1),
         "high": close + 0.5, "low": close - 0.5, "close": close,
         "volume": 1000.0}
        for index, close in enumerate(closes)
    ]


def test_confirmed_harmonic_completion_is_connected_as_buy_event():
    events = pattern_event_sets(pd.DataFrame(_bullish_gartley_fixture()))
    assert bool(events["harmonic_pattern_gartley"]["BUY"].iloc[-1])


def test_confirmed_bullish_engulfing_is_connected_as_buy_event():
    candles = [
        {"open": 105.0, "high": 105.5, "low": 104.5, "close": 104.8, "volume": 1000},
        {"open": 104.5, "high": 104.8, "low": 103.5, "close": 104.0, "volume": 1000},
        {"open": 103.8, "high": 104.0, "low": 102.8, "close": 103.0, "volume": 1000},
        {"open": 103.0, "high": 103.2, "low": 101.8, "close": 102.0, "volume": 1000},
        {"open": 101.5, "high": 104.5, "low": 101.3, "close": 104.0, "volume": 1000},
    ]
    events = pattern_event_sets(pd.DataFrame(candles))
    assert bool(events["candlestick_pattern_bullish_engulfing"]["BUY"].iloc[-1])


def test_harmonic_events_remain_prefix_causal():
    candles = _bullish_gartley_fixture()
    full = pd.DataFrame(candles)
    prefix = full.iloc[:59].copy()
    full_events = pattern_event_sets(full)
    prefix_events = pattern_event_sets(prefix)
    for name in prefix_events:
        if not name.startswith("harmonic_pattern_"):
            continue
        for direction in ("BUY", "SELL"):
            assert bool(prefix_events[name][direction].iloc[-1]) == bool(
                full_events[name][direction].iloc[58]
            )
