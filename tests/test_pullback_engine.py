from signal_engine.pullback_engine import PullbackEngine


def bullish_pullback_candles():
    closes = []

    for index in range(55):
        closes.append(100.0 + index * 0.55)

    # Confirmed local swing low.
    closes.extend([129.0, 128.0, 127.0, 128.0, 129.0, 130.0])

    # Strong upward impulse to a confirmed swing high.
    closes.extend([132.0, 134.0, 136.0, 138.0, 140.0, 139.5, 139.0, 138.5, 138.0])

    # Pullback into the rising EMA zone followed by a bullish rejection candle.
    closes.extend([137.8, 137.5, 137.2, 137.0, 137.5])

    candles = []
    for index, close in enumerate(closes):
        open_price = close - 0.2
        if index == len(closes) - 1:
            open_price = close - 0.5
        candles.append({
            "open": open_price,
            "high": close + 1.5,
            "low": close - 1.5,
            "close": close,
            "volume": 1000.0 + index,
        })
    return candles


def test_bullish_trend_pullback_is_detected():
    result = PullbackEngine().analyze(
        "BTCUSDT", "1h", bullish_pullback_candles()
    )

    assert result["direction"] == "BUY"
    assert result["valid"] is True
    assert 0.25 <= result["details"]["retracement"] <= 0.70


def test_flat_market_does_not_create_pullback_signal():
    candles = [
        {
            "open": 100.0,
            "high": 101.0,
            "low": 99.0,
            "close": 100.0,
            "volume": 1000.0,
        }
        for _ in range(80)
    ]
    result = PullbackEngine().analyze("BTCUSDT", "1h", candles)

    assert result["direction"] == "NONE"
    assert result["valid"] is False
