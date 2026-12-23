from core.market_data import MarketData


class UnavailableSource:
    def connect(self):
        return False

    def get_ohlcv(self, symbol, timeframe, limit):
        raise ConnectionError("source offline")


class ResearchSource:
    def __init__(self):
        self.connected = False

    def connect(self):
        self.connected = True
        return True

    def get_ohlcv(self, symbol, timeframe, limit):
        return [
            {
                "timestamp": "2026-12-24T00:00:00+00:00",
                "time": "2026-12-24T00:00:00+00:00",
                "open": 100.0,
                "high": 102.0,
                "low": 99.0,
                "close": 101.0,
                "volume": 1000.0,
            },
            {
                "timestamp": "2026-12-24T01:00:00+00:00",
                "time": "2026-12-24T01:00:00+00:00",
                "open": 101.0,
                "high": 103.0,
                "low": 100.0,
                "close": 102.0,
                "volume": 1100.0,
            },
        ]

    def disconnect(self):
        self.connected = False

    def health_check(self):
        return {"provider": "RESEARCH_TEST", "connected": self.connected}


def test_market_data_falls_back_to_second_source_and_tracks_origin():
    unavailable = UnavailableSource()
    research = ResearchSource()
    market = MarketData(
        client=unavailable,
        sources=[unavailable, research],
    )

    market.initialize()
    result = market.get_market_data("BTCUSDT", "H1", limit=2)

    assert market.initialized is True
    assert result is not None
    assert result["source"] == "ResearchSource"
    assert result["last_price"] == 102.0
    assert len(result["candles"]) == 2

    market.close()
    assert research.connected is False
