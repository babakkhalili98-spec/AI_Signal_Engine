from datetime import datetime, timedelta, timezone
import logging

import pytest

from core.scanner import Scanner
from risk.risk_management_engine import RiskManagementEngine


class ValidDNA:
    def get_dna(self, **kwargs):
        return {
            "status": "VALIDATED",
            "capital_percent": 2.0,
            "leverage": 1.0,
        }


def make_risk_engine():
    return RiskManagementEngine(dna_selector=ValidDNA())


def make_signal(direction, stop_loss, tp1, tp2=None, tp3=None):
    return {
        "signal": direction,
        "timeframe": "1h",
        "entry": 100.0,
        "stop_loss": stop_loss,
        "tp1": tp1,
        "tp2": tp2,
        "tp3": tp3,
    }


def test_risk_accepts_valid_buy_and_sell_geometry():
    engine = make_risk_engine()
    buy = engine.calculate("BTCUSDT", make_signal("BUY", 95, 105, 110, 115))
    sell = engine.calculate("BTCUSDT", make_signal("SELL", 105, 95, 90, 85))
    assert buy is not None and buy["rr1"] >= 1.0
    assert sell is not None and sell["rr1"] >= 1.0


@pytest.mark.parametrize("signal", [
    make_signal("BUY", 105, 110),
    make_signal("BUY", 95, 95),
    make_signal("BUY", 95, 110, 105),
    make_signal("SELL", 95, 90),
    make_signal("SELL", 105, 105),
    make_signal("SELL", 105, 90, 95),
])
def test_risk_rejects_invalid_directional_geometry(signal):
    assert make_risk_engine().calculate("BTCUSDT", signal) is None


def make_scanner():
    scanner = Scanner.__new__(Scanner)
    scanner.logger = logging.getLogger("test.scanner")
    return scanner


def test_scanner_rejects_malformed_and_future_timestamps():
    scanner = make_scanner()
    future = datetime.now(timezone.utc) + timedelta(minutes=10)
    assert scanner._is_fresh({"created_at": "not-a-date"}) is False
    assert scanner._is_fresh({"created_at": future.isoformat()}) is False


def test_scanner_accepts_recent_iso_and_unix_timestamps():
    scanner = make_scanner()
    recent = datetime.now(timezone.utc) - timedelta(minutes=5)
    assert scanner._is_fresh({"created_at": recent.isoformat()}) is True
    now = datetime.now(timezone.utc).timestamp()
    assert scanner._is_fresh({"timestamp": now}) is True
    assert scanner._is_fresh({"timestamp": now * 1000}) is True


def test_scanner_fails_closed_when_database_is_unavailable():
    scanner = make_scanner()
    scanner.database = None
    with pytest.raises(RuntimeError, match="database is unavailable"):
        scanner.get_open_positions()


def test_scanner_fails_closed_when_open_trade_query_fails():
    class BrokenDatabase:
        def get_open_trades(self):
            raise OSError("database unavailable")

    scanner = make_scanner()
    scanner.database = BrokenDatabase()
    with pytest.raises(RuntimeError, match="open trades could not be read"):
        scanner.get_open_positions()
