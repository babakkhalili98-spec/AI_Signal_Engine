from providers.tabdeal_provider import TabdealProvider


def test_tabdeal_ticker_normalizes_binance_compatible_fields():
    provider = TabdealProvider()
    captured = {}

    def fake_request(method, endpoint, params=None, signed=False):
        captured.update({
            "method": method,
            "endpoint": endpoint,
            "params": params,
            "signed": signed,
        })
        return {
            "symbol": "BTCUSDT",
            "lastPrice": "65000.5",
            "volume": "120.0",
            "quoteVolume": "7800000.0",
            "highPrice": "66000.0",
            "lowPrice": "64000.0",
            "openPrice": "64500.0",
            "bidPrice": "65000.0",
            "askPrice": "65001.0",
        }

    provider._request = fake_request
    ticker = provider.get_ticker("BTC/USDT")

    assert captured["params"]["symbol"] == "BTCUSDT"
    assert ticker["last"] == "65000.5"
    assert ticker["volume"] == "120.0"
    assert ticker["quote_volume"] == "7800000.0"
    assert ticker["high"] == "66000.0"
    assert ticker["low"] == "64000.0"
    assert ticker["open"] == "64500.0"
    assert ticker["bid"] == "65000.0"
    assert ticker["ask"] == "65001.0"


def test_tabdeal_ticker_handles_empty_and_non_dict_payloads():
    provider = TabdealProvider()
    provider._request = lambda *args, **kwargs: []
    assert provider.get_ticker("BTCUSDT") == {}

    provider._request = lambda *args, **kwargs: "unexpected"
    assert provider.get_ticker("BTCUSDT") == {}


def test_tabdeal_all_tickers_normalizes_market_snapshot():
    provider = TabdealProvider()
    captured = {}

    def fake_request(method, endpoint, params=None, signed=False):
        captured.update({"method": method, "endpoint": endpoint, "params": params})
        return [
            {
                "symbol": "BTCUSDT",
                "lastPrice": "65000",
                "quoteVolume": "9000000",
            },
            {
                "symbol": "ETHUSDT",
                "lastPrice": "3000",
                "quoteVolume": "5000000",
            },
        ]

    provider._request = fake_request
    tickers = provider.get_all_tickers()

    assert captured["endpoint"] == "/r/api/v1/ticker/24hr"
    assert captured["params"] == {}
    assert len(tickers) == 2
    assert tickers[0]["last"] == "65000"
    assert tickers[0]["quote_volume"] == "9000000"
