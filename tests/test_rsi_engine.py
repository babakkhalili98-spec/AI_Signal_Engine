from signal_engine.rsi_engine import RSIValidationEngine, RSITrendEngine


def test_rsi_validation_classifies_oversold_and_overbought_levels():
    validator = RSIValidationEngine()

    assert validator.validate_levels(29.9) == {
        "oversold": True,
        "overbought": False,
        "valid": True,
    }
    assert validator.validate_levels(70.1) == {
        "oversold": False,
        "overbought": True,
        "valid": True,
    }
    assert validator.validate_levels(50.0) == {
        "oversold": False,
        "overbought": False,
        "valid": True,
    }


def test_rsi_validation_rejects_non_finite_and_out_of_range_values():
    validator = RSIValidationEngine()

    assert validator.validate_levels(float("nan"))["valid"] is False
    assert validator.validate_levels(float("inf"))["valid"] is False
    assert validator.validate_levels(-1)["valid"] is False
    assert validator.validate_levels(101)["valid"] is False


def test_rsi_trend_engine_returns_bullish_and_bearish_states():
    trend = RSITrendEngine()

    bullish = trend.analyze_trend(
        closes=[100 + index for index in range(10)],
        rsi_values=[45 + index for index in range(10)],
    )
    bearish = trend.analyze_trend(
        closes=[110 - index for index in range(10)],
        rsi_values=[58 - index for index in range(10)],
    )

    assert bullish["bullish"] is True
    assert bullish["bearish"] is False
    assert bearish["bearish"] is True
    assert bearish["bullish"] is False


def test_rsi_trend_engine_handles_insufficient_history():
    result = RSITrendEngine().analyze_trend(
        closes=[100, 101],
        rsi_values=[50, 51],
    )
    assert result["bullish"] is False
    assert result["bearish"] is False


def test_rsi_engine_fails_safely_when_rsi_calculation_raises():
    from signal_engine.rsi_engine import RSIEngine

    engine = RSIEngine()

    def fail_calculation(*args, **kwargs):
        raise ValueError("invalid input")

    engine.calculation.calculate_rsi = fail_calculation
    candles = [
        {
            "open": 100.0,
            "high": 101.0,
            "low": 99.0,
            "close": 100.0 + index,
            "volume": 10.0,
        }
        for index in range(20)
    ]

    result = engine.analyze("BTCUSDT", "1h", candles)

    assert result["direction"] == "NONE"
    assert result["signal"] == "NONE"
    assert result["score"] == 0.0
    assert result["valid"] is False
