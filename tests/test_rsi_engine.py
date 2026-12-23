from signal_engine.rsi_engine import RSIValidationEngine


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
