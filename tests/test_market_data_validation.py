from core.market_data import MarketData


def candle(timestamp=1):
    return {
        "timestamp": timestamp,
        "open": 100.0,
        "high": 102.0,
        "low": 99.0,
        "close": 101.0,
        "volume": 10.0,
    }


def test_market_data_accepts_valid_ohlcv_rows():
    market = MarketData()
    assert market.validate_data([candle(1), candle(2)]) is True


def test_market_data_rejects_non_finite_ohlcv_values():
    market = MarketData()
    row = candle()
    row["high"] = float("nan")
    assert market.validate_data([row]) is False


def test_market_data_rejects_inconsistent_ohlc_ranges():
    market = MarketData()
    row = candle()
    row["high"] = 100.5  # below open/close
    assert market.validate_data([row]) is False


def test_market_data_rejects_negative_volume():
    market = MarketData()
    row = candle()
    row["volume"] = -1
    assert market.validate_data([row]) is False


def test_market_data_rejects_duplicate_or_unsorted_timestamps():
    market = MarketData()
    assert market.validate_data([candle(1), candle(1)]) is False
    assert market.validate_data([candle(2), candle(1)]) is False
