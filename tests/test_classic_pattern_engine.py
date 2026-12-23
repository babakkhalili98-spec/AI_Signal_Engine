from signal_engine.classic_pattern_engine import ClassicPatternEngine


def make_candles(pattern, breakout=True):
    candles = []
    for index in range(60):
        price = 100.0 + 0.02 * (index % 3)
        high = price + 1.0
        low = price - 1.0
        close = price

        if pattern == "double_top":
            if index == 20:
                high = 110.0
                low = 109.0
                close = 109.5
            elif index == 40:
                high = 110.5
                low = 109.2
                close = 109.8
            if index >= 57 and breakout:
                high = 98.5
                low = 96.5
                close = 97.0
            elif index >= 57:
                high = 101.0
                low = 99.0
                close = 100.0

        elif pattern == "double_bottom":
            if index == 20:
                low = 90.0
                high = 91.0
                close = 90.5
            elif index == 40:
                low = 90.5
                high = 91.2
                close = 90.8
            if index >= 57 and breakout:
                high = 104.0
                low = 102.0
                close = 103.0
            elif index >= 57:
                high = 101.0
                low = 99.0
                close = 100.0

        candles.append({
            "open": close - 0.1,
            "high": high,
            "low": low,
            "close": close,
            "volume": 1000.0,
        })
    return candles


def test_confirmed_double_top_produces_sell():
    result = ClassicPatternEngine().analyze(
        "BTCUSDT", "1h", make_candles("double_top")
    )
    assert result["pattern"] == "DOUBLE_TOP"
    assert result["direction"] == "SELL"
    assert result["valid"] is True


def test_confirmed_double_bottom_produces_buy():
    result = ClassicPatternEngine().analyze(
        "BTCUSDT", "1h", make_candles("double_bottom")
    )
    assert result["pattern"] == "DOUBLE_BOTTOM"
    assert result["direction"] == "BUY"
    assert result["valid"] is True


def test_unbroken_double_top_is_not_a_signal():
    result = ClassicPatternEngine().analyze(
        "BTCUSDT", "1h", make_candles("double_top", breakout=False)
    )
    assert result["direction"] == "NONE"
    assert result["valid"] is False
