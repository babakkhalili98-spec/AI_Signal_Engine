import logging

from core.scanner import Scanner


def make_scanner():
    scanner = Scanner.__new__(Scanner)
    scanner.logger = logging.getLogger("test.signal-only-scanner")
    scanner.database = None
    scanner.max_open_positions = 1
    return scanner


def test_signal_selection_does_not_require_database_or_open_positions():
    scanner = make_scanner()
    signals = [
        {
            "symbol": "BTCUSDT",
            "signal": "BUY",
            "timeframe": "1h",
            "final_score": 90,
            "score_result": 90,
            "risk": {"rr": 2.0},
        },
        {
            "symbol": "ETHUSDT",
            "signal": "SELL",
            "timeframe": "4h",
            "final_score": 82,
            "score_result": 82,
            "risk": {"rr": 1.8},
        },
        {
            "symbol": "SOLUSDT",
            "signal": "BUY",
            "timeframe": "2h",
            "final_score": 75,
            "score_result": 75,
            "risk": {"rr": 1.5},
        },
    ]

    selected = scanner.select_signals(signals)

    assert len(selected) == 3
    assert selected[0]["symbol"] == "BTCUSDT"


def test_legacy_select_positions_alias_is_signal_only():
    scanner = make_scanner()
    signals = [
        {
            "symbol": "BTCUSDT",
            "signal": "BUY",
            "timeframe": "1h",
            "final_score": 80,
            "score_result": 80,
            "risk": {"rr": 2.0},
        },
        {
            "symbol": "ETHUSDT",
            "signal": "BUY",
            "timeframe": "1h",
            "final_score": 70,
            "score_result": 70,
            "risk": {"rr": 1.5},
        },
    ]

    assert len(scanner.select_positions(signals)) == 2
