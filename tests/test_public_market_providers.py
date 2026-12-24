from providers.binance_public_provider import BinancePublicProvider
from providers.bybit_public_provider import BybitPublicProvider
from providers.market_cap_provider import CoinGeckoMarketCapProvider


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, payloads):
        self.payloads = list(payloads)
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append({"url": url, "params": params, "timeout": timeout})
        return FakeResponse(self.payloads.pop(0))

    def close(self):
        return None


def test_binance_provider_filters_spot_usdt_symbols():
    session = FakeSession([{
        "symbols": [
            {
                "symbol": "BTCUSDT",
                "status": "TRADING",
                "quoteAsset": "USDT",
                "isSpotTradingAllowed": True,
            },
            {
                "symbol": "BTCUSDC",
                "status": "TRADING",
                "quoteAsset": "USDC",
                "isSpotTradingAllowed": True,
            },
            {
                "symbol": "OLDUSDT",
                "status": "BREAK",
                "quoteAsset": "USDT",
                "isSpotTradingAllowed": True,
            },
        ]
    }])
    provider = BinancePublicProvider(session=session)

    assert provider.get_symbols() == ["BTCUSDT"]


def test_binance_provider_normalizes_ohlcv_rows():
    session = FakeSession([[
        [1700000000000, "100", "105", "99", "103", "250"],
    ]])
    provider = BinancePublicProvider(session=session)

    candles = provider.get_ohlcv("BTC/USDT", "H1", limit=10)

    assert len(candles) == 1
    assert candles[0]["open"] == 100.0
    assert candles[0]["close"] == 103.0
    assert candles[0]["volume"] == 250.0
    assert candles[0]["timestamp"].endswith("+00:00")


def test_bybit_provider_filters_symbols_and_sorts_klines():
    session = FakeSession([
        {
            "retCode": 0,
            "result": {
                "list": [
                    {"symbol": "BTCUSDT", "status": "Trading", "quoteCoin": "USDT"},
                    {"symbol": "BTCUSDC", "status": "Trading", "quoteCoin": "USDC"},
                ],
                "nextPageCursor": "",
            },
        },
        {
            "retCode": 0,
            "result": {
                "list": [
                    ["1700003600000", "103", "106", "102", "105", "20", "2000"],
                    ["1700000000000", "100", "104", "99", "103", "15", "1500"],
                ]
            },
        },
    ])
    provider = BybitPublicProvider(session=session)

    symbols = provider.get_symbols()
    candles = provider.get_ohlcv("BTCUSDT", "H1", limit=10)

    assert symbols == ["BTCUSDT"]
    assert candles[0]["open"] == 100.0
    assert candles[1]["open"] == 103.0
    assert candles[0]["timestamp"] < candles[1]["timestamp"]


def test_coingecko_provider_returns_symbols_in_market_cap_order():
    session = FakeSession([[
        {"id": "bitcoin", "symbol": "btc", "market_cap": 1000},
        {"id": "ethereum", "symbol": "eth", "market_cap": 500},
        {"id": "tether", "symbol": "usdt", "market_cap": 100},
        {"id": "solana", "symbol": "sol", "market_cap": 80},
        {"id": "bitcoin-cash-fork", "symbol": "btc", "market_cap": 1},
    ]])
    provider = CoinGeckoMarketCapProvider(session=session)

    assert provider.get_top_symbols(limit=4) == ["BTC", "ETH", "USDT", "SOL"]
    assert session.calls[0]["params"]["order"] == "market_cap_desc"
    assert session.calls[0]["params"]["per_page"] == 4
