from core.asset_universe import AssetUniverse


class FakeExchange:
    def symbols(self):
        return ["BTCUSDT", "ETHUSDT", "SOLUSDT", "DOGEUSDT"]

    def tickers(self):
        # Deliberately make DOGE the most liquid: market-cap rank must win.
        return [
            {"symbol": "DOGEUSDT", "quote_volume": "9000000"},
            {"symbol": "SOLUSDT", "quote_volume": "7000000"},
            {"symbol": "ETHUSDT", "quote_volume": "5000000"},
            {"symbol": "BTCUSDT", "quote_volume": "1000000"},
        ]


class FakeMarketCap:
    def get_top_symbols(self, limit=100):
        return ["BTC", "ETH", "SOL", "DOGE"][:limit]


def test_production_universe_uses_market_cap_rank_not_turnover():
    symbols = AssetUniverse(
        FakeExchange(),
        market_cap_provider=FakeMarketCap(),
    ).load_crypto_symbols(limit=3)

    assert symbols == ["BTCUSDT", "ETHUSDT", "SOLUSDT"]


class FailingMarketCap:
    def get_top_symbols(self, limit=100):
        raise ConnectionError("ranking API unavailable")


def test_market_cap_failure_does_not_silently_switch_to_volume_ranking():
    fallback = ["BTCUSDT", "ETHUSDT"]
    symbols = AssetUniverse(
        FakeExchange(),
        market_cap_provider=FailingMarketCap(),
    ).load_crypto_symbols(limit=3, fallback=fallback)

    assert symbols == fallback
