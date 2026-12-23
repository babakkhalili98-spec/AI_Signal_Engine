from trading.trade_executor import TradeExecutor


class FakeLogger:
    def __init__(self):
        self.warnings = []

    def warning(self, message):
        self.warnings.append(message)

    def info(self, message):
        pass

    def error(self, message):
        pass


class FakeExchange:
    def __init__(self):
        self.calls = []

    def market_order(self, **kwargs):
        self.calls.append(("market", kwargs))
        return {"order_id": "test-market"}

    def limit_order(self, **kwargs):
        self.calls.append(("limit", kwargs))
        return {"order_id": "test-limit"}

    def stop_order(self, **kwargs):
        self.calls.append(("stop", kwargs))
        return {"order_id": "test-stop"}


class FakeRiskManager:
    def __init__(self):
        self.calls = 0

    def request_trade(self, signal, account):
        self.calls += 1
        return {"allow_trade": True, "reason": "test", "quantity": 1}


def executor(enabled=False):
    instance = TradeExecutor.__new__(TradeExecutor)
    instance.live_trading_enabled = enabled
    instance.logger = FakeLogger()
    instance.exchange = FakeExchange()
    instance.risk_manager = FakeRiskManager()
    return instance


def test_all_order_submission_paths_are_blocked_by_default():
    instance = executor(enabled=False)
    package = {
        "symbol": "BTCUSDT",
        "side": "BUY",
        "quantity": 1.0,
        "entry": 100.0,
        "stop_loss": 95.0,
    }

    assert instance.execute_signal({"symbol": "BTCUSDT"}) is None
    assert instance.execute_market_order(package) is None
    assert instance.execute_limit_order(package) is None
    assert instance.execute_stop_order(package) is None
    assert instance.execute_order(package) is None
    assert instance.safe_execute(package) is None
    assert instance.retry_order(package, retries=1) is None

    assert instance.exchange.calls == []
    assert instance.risk_manager.calls == 0


def test_order_submission_requires_explicit_opt_in():
    instance = executor(enabled=True)
    package = {
        "symbol": "BTCUSDT",
        "side": "BUY",
        "quantity": 1.0,
    }

    result = instance.execute_market_order(package)

    assert result == {"order_id": "test-market"}
    assert len(instance.exchange.calls) == 1
