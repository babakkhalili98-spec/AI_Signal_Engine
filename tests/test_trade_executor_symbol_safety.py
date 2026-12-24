from trading.trade_executor import TradeExecutor
import config.settings as Settings


class FakeLogger:
    def __init__(self):
        self.messages = []

    def warning(self, message, *args):
        self.messages.append(message % args if args else message)

    def error(self, message, *args):
        self.messages.append(message % args if args else message)

    def info(self, message, *args):
        self.messages.append(message % args if args else message)

    def exception(self, message, *args):
        self.messages.append(message % args if args else message)


class FakeExchange:
    def __init__(self):
        self.orders = []

    def symbols(self):
        return ["BTCUSDT"]

    def market_order(self, **kwargs):
        self.orders.append(kwargs)
        return {"order_id": "test-order"}


def make_executor(exchange):
    return TradeExecutor(
        exchange=exchange,
        database=None,
        position_manager=None,
        risk_manager=None,
        reporter=None,
        logger=FakeLogger(),
        live_trading_enabled=True,
    )


def test_executor_rejects_symbols_not_listed_on_tabdeal(monkeypatch):
    monkeypatch.setattr(Settings, "TRADE_EXECUTION_ENABLED", True)
    monkeypatch.setattr(Settings, "LIVE_TRADING_ENABLED", True)
    exchange = FakeExchange()
    executor = make_executor(exchange)

    result = executor.execute_market_order({
        "symbol": "ETHUSDT",
        "side": "BUY",
        "quantity": 1.0,
    })

    assert result is None
    assert exchange.orders == []


def test_executor_accepts_supported_symbol_alias(monkeypatch):
    monkeypatch.setattr(Settings, "TRADE_EXECUTION_ENABLED", True)
    monkeypatch.setattr(Settings, "LIVE_TRADING_ENABLED", True)
    exchange = FakeExchange()
    executor = make_executor(exchange)

    result = executor.execute_market_order({
        "symbol": "BTC/USDT",
        "side": "BUY",
        "quantity": 1.0,
    })

    assert result == {"order_id": "test-order"}
    assert exchange.orders[0]["symbol"] == "BTC/USDT"
