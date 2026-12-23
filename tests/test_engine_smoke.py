from datetime import datetime, timedelta, timezone

from core.exchange_client import ExchangeClient
from providers.tabdeal_provider import TabdealProvider
from signal_engine.signal_engine import SignalEngine


def synthetic_market_data(count=160):
    candles = []
    base_time = datetime(2026, 1, 1, tzinfo=timezone.utc)

    for index in range(count):
        close = 100.0 + index * 0.08 + ((index % 9) - 4) * 0.12
        open_price = close - 0.05
        high = max(open_price, close) + 0.35
        low = min(open_price, close) - 0.35
        timestamp = base_time + timedelta(hours=index)

        candles.append(
            {
                "timestamp": timestamp.isoformat(),
                "time": timestamp.isoformat(),
                "open": open_price,
                "high": high,
                "low": low,
                "close": close,
                "volume": 1000.0 + index,
            }
        )

    return {
        "symbol": "BTCUSDT",
        "timeframe": "1h",
        "candles": candles,
        "open": [item["open"] for item in candles],
        "high": [item["high"] for item in candles],
        "low": [item["low"] for item in candles],
        "close": [item["close"] for item in candles],
        "volume": [item["volume"] for item in candles],
        "time": [item["time"] for item in candles],
        "last_price": candles[-1]["close"],
    }


def test_default_exchange_is_tabdeal_without_network_access():
    client = ExchangeClient()
    assert client.provider.__class__.__name__ == "TabdealProvider"
    assert client.exchange_name == "TABDEAL"


def test_signal_engine_accepts_standard_market_data():
    engine = SignalEngine()
    result = engine.analyze(
        symbol="BTCUSDT",
        timeframe="1h",
        data=synthetic_market_data(),
    )

    assert isinstance(result, dict)
    assert result["symbol"] == "BTCUSDT"
    assert result["timeframe"] == "1h"
    assert "signal" in result
    assert "score" in result
    assert isinstance(result.get("engines"), list)


def test_tabdeal_ohlcv_exposes_time_alias_for_market_data():
    rows = [
        [1767225600000, "100", "102", "99", "101", "12"],
    ]

    candles = TabdealProvider._normalize_klines(rows)

    assert len(candles) == 1
    assert candles[0]["timestamp"] == 1767225600000
    assert candles[0]["time"] == 1767225600000
    assert candles[0]["close"] == 101.0


def test_scanner_reuses_shared_market_and_signal_engine():
    import logging

    from core.scanner import Scanner

    shared_market = object()
    shared_signal_engine = object()

    scanner = Scanner(
        logger=logging.getLogger("test.scanner"),
        exchange=object(),
        database=object(),
        score_engine=object(),
        risk_manager=object(),
        market=shared_market,
        signal_engine=shared_signal_engine,
    )

    assert scanner.market is shared_market
    assert scanner.signal_engine is shared_signal_engine
