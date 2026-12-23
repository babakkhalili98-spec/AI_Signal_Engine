from core.asset_universe import AssetUniverse


class FakeExchange:
    def symbols(self):
        return [
            "BTCUSDT",
            "ETHUSDT",
            "USDCUSDT",
            "BTCUPUSDT",
            "ADA-USDT",
            "ADAUSDT",
            "BNBUSDT",
        ]

    def tickers(self):
        return [
            {"symbol": "BTCUSDT", "quote_volume": "1000"},
            {"symbol": "ETHUSDT", "quote_volume": "700"},
            {"symbol": "ADAUSDT", "quote_volume": "800"},
            {"symbol": "BNBUSDT", "quote_volume": "600"},
        ]


def test_asset_universe_ranks_active_usdt_symbols_by_quote_volume():
    symbols = AssetUniverse(FakeExchange()).load_crypto_symbols(limit=3)

    assert symbols == ["BTCUSDT", "ADA-USDT", "ETHUSDT"]


def test_asset_universe_excludes_stable_and_leveraged_tokens():
    symbols = AssetUniverse(FakeExchange()).load_crypto_symbols(limit=20)

    assert "USDCUSDT" not in symbols
    assert "BTCUPUSDT" not in symbols


class EmptyExchange:
    def symbols(self):
        return []


def test_asset_universe_uses_fallback_when_exchange_has_no_symbols():
    fallback = ["BTCUSDT", "ETHUSDT"]
    symbols = AssetUniverse(EmptyExchange()).load_crypto_symbols(
        limit=100,
        fallback=fallback,
    )

    assert symbols == fallback


class SecondExchange:
    def symbols(self):
        return ["SOLUSDT", "ETHUSDT"]

    def get_all_tickers(self):
        return [
            {"symbol": "SOLUSDT", "quote_volume": "1500"},
            {"symbol": "ETHUSDT", "quote_volume": "2000"},
        ]


def test_asset_universe_merges_sources_and_uses_highest_reported_turnover():
    symbols = AssetUniverse(
        FakeExchange(),
        additional_sources=[SecondExchange()],
    ).load_crypto_symbols(limit=3)

    assert symbols == ["ETHUSDT", "SOLUSDT", "BTCUSDT"]
