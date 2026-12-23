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


def test_market_data_payload_supports_timestamp_only_provider_candles():
    class TimestampOnlyClient:
        def ohlcv(self, symbol, timeframe, limit):
            return [candle(1000), candle(2000)]

    market = MarketData(client=TimestampOnlyClient())
    payload = market.get_market_data(
        symbol="BTCUSDT",
        timeframe="1h",
        limit=2,
    )

    assert payload is not None
    assert payload["time"] == [1000, 2000]
    assert payload["candles"][0]["timestamp"] == 1000


def test_safe_ohlcv_clears_invalid_cache_before_retry(monkeypatch):
    class FlakyClient:
        def __init__(self):
            self.calls = 0

        def ohlcv(self, symbol, timeframe, limit):
            self.calls += 1
            row = candle(self.calls)
            if self.calls == 1:
                row["high"] = 100.5  # invalid: below close
            return [row]

    client = FlakyClient()
    market = MarketData(client=client)
    monkeypatch.setattr("core.market_data.time.sleep", lambda _: None)

    result = market.safe_ohlcv(
        symbol="BTCUSDT",
        timeframe="1h",
        limit=1,
        retry=2,
    )

    assert result is not None
    assert client.calls == 2
    assert result[0]["high"] == 102.0
