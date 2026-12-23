from signal_engine.rsi_engine import (
    RSIValidationEngine,
    RSITrendEngine,
    RSICalculationEngine,
    RSIMomentumEngine,
    RSIEngine,
)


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


def test_rsi_calculation_handles_zero_loss_and_flat_series():
    calculator = RSICalculationEngine()

    rising = calculator.calculate_rsi(
        [float(index) for index in range(30)],
        period=14,
    )
    falling = calculator.calculate_rsi(
        [float(30 - index) for index in range(30)],
        period=14,
    )
    flat = calculator.calculate_rsi(
        [100.0] * 30,
        period=14,
    )

    assert rising.iloc[-1] == 100.0
    assert falling.iloc[-1] == 0.0
    assert flat.iloc[-1] == 50.0


def test_rsi_momentum_component_returns_expected_direction():
    momentum = RSIMomentumEngine()

    bullish = momentum.analyze_momentum(
        closes=[100 + index for index in range(5)],
        rsi_values=[40, 43, 46, 49, 53],
    )
    bearish = momentum.analyze_momentum(
        closes=[105 - index for index in range(5)],
        rsi_values=[60, 57, 54, 51, 47],
    )

    assert bullish["positive"] is True
    assert bearish["negative"] is True


def test_rsi_engine_analyze_uses_connected_sub_engines():
    engine = RSIEngine()
    candles = [
        {
            "open": 100.0 + index,
            "high": 101.0 + index,
            "low": 99.0 + index,
            "close": 100.5 + index,
            "volume": 10.0,
        }
        for index in range(40)
    ]

    result = engine.analyze("BTCUSDT", "1h", candles)

    assert result["engine"] == "RSI"
    assert result["direction"] in {"BUY", "SELL", "NONE", None}
    assert "Engine error" not in result["reason"]
