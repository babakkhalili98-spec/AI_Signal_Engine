from signal_engine.harmonic_engine import HarmonicEngine


def bullish_gartley_candles():
    points = [
        (14, 100.0),
        (24, 120.0),
        (34, 107.64),
        (44, 115.0),
        (54, 104.28),
    ]
    closes = [106.0] * 60

    for (start_index, start_price), (end_index, end_price) in zip(points, points[1:]):
        distance = end_index - start_index
        for index in range(distance + 1):
            fraction = index / distance
            closes[start_index + index] = (
                start_price + (end_price - start_price) * fraction
            )

    # Approach the D point with a small bullish reversal.
    for index in range(55, 60):
        closes[index] = 104.28 + (104.8 - 104.28) * ((index - 54) / 5)

    candles = []
    for index, close in enumerate(closes):
        open_price = close - 0.1
        if index == 59:
            open_price = close - 0.5
        candles.append({
            "open": open_price,
            "high": close + 0.5,
            "low": close - 0.5,
            "close": close,
            "volume": 1000.0,
        })
    return candles


def test_confirmed_bullish_gartley_gets_full_harmonic_score():
    result = HarmonicEngine().analyze(
        "BTCUSDT", "1h", bullish_gartley_candles()
    )

    assert result["direction"] == "BUY"
    assert result["pattern"] == "GARTLEY"
    assert result["score"] == 100.0
    assert result["valid"] is True
    assert result["completion_age"] <= 8


def test_smooth_trend_does_not_create_harmonic_pattern():
    candles = []
    for index in range(80):
        close = 100.0 + index * 0.2
        candles.append({
            "open": close - 0.1,
            "high": close + 0.5,
            "low": close - 0.5,
            "close": close,
            "volume": 1000.0,
        })

    result = HarmonicEngine().analyze("BTCUSDT", "1h", candles)

    assert result["direction"] == "NONE"
    assert result["valid"] is False
