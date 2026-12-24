from signal_engine.smart_money_engine import SmartMoneyEngine


def candles_with_sweep(side):
    rows = [
        {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0, "volume": 1000.0}
        for _ in range(60)
    ]
    if side == "high":
        rows[-10]["high"] = 105.0
        rows[-1] = {
            "open": 104.5, "high": 106.0, "low": 103.5,
            "close": 104.0, "volume": 1500.0,
        }
    else:
        rows[-10]["low"] = 95.0
        rows[-1] = {
            "open": 95.5, "high": 97.0, "low": 94.0,
            "close": 96.0, "volume": 1500.0,
        }
    return rows


def test_smart_money_detects_buy_side_liquidity_sweep():
    result = SmartMoneyEngine().analyze("BTCUSDT", "1h", candles_with_sweep("high"))
    assert result["direction"] == "SELL"
    assert result["valid"] is True
    assert "liquidity sweep" in result["reason"].lower()


def test_smart_money_detects_sell_side_liquidity_sweep():
    result = SmartMoneyEngine().analyze("BTCUSDT", "1h", candles_with_sweep("low"))
    assert result["direction"] == "BUY"
    assert result["valid"] is True
    assert "liquidity sweep" in result["reason"].lower()


def test_smart_money_does_not_create_signal_without_break_or_sweep():
    rows = [
        {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0, "volume": 1000.0}
        for _ in range(60)
    ]
    result = SmartMoneyEngine().analyze("BTCUSDT", "1h", rows)
    assert result["direction"] == "NONE"
    assert result["valid"] is False


def test_smart_money_does_not_duplicate_a_plain_market_structure_breakout():
    rows = [
        {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0, "volume": 1000.0}
        for _ in range(60)
    ]
    rows[-1] = {
        "open": 102.0, "high": 104.0, "low": 101.0,
        "close": 103.0, "volume": 1500.0,
    }
    result = SmartMoneyEngine().analyze("BTCUSDT", "1h", rows)
    assert result["direction"] == "NONE"
    assert result["valid"] is False
