import logging
from datetime import datetime, timedelta, timezone

from core.scanner import Scanner
from core.message_dispatcher import MessageDispatcher
from messengers.telegram_sender import TelegramSender
from messengers.bale_sender import BaleSender


class FakeMarket:
    def get_market_data(self, **kwargs):
        start = datetime.now(timezone.utc) - timedelta(hours=160)
        return {"candles": [
            {"timestamp": (start + timedelta(hours=index)).isoformat(),
             "open": 100.0, "high": 101.0, "low": 99.0,
             "close": 100.0, "volume": 1000.0}
            for index in range(160)
        ]}


class FakeSignalEngine:
    def analyze(self, **kwargs):
        return {
            "symbol": kwargs["symbol"],
            "timeframe": kwargs["timeframe"],
            "signal": "BUY",
            "confluence": 90.0,
            "score": 80.0,
            "valid": True,
            "analysis_report": {"decision": "ISSUE_SIGNAL", "direction": "BUY", "data_quality": {"valid": True}, "supporting_evidence": [], "opposing_evidence": [], "unconfirmed_evidence": []},
            "analysis_text": "تحلیل آزمایشی: دو تأیید مستقل همسو.",
            "data_quality": {"valid": True, "candle_count": 160},
        }


class FakeRiskManager:
    def calculate(self, **kwargs):
        return {
            "entry": 100.0,
            "sl": 95.0,
            "tp1": 105.0,
            "tp2": 110.0,
            "tp3": 115.0,
            "rr": 1.0,
            "rr1": 1.0,
            "valid": True,
            "status": "RESEARCH_ONLY",
            "execution_allowed": False,
        }


class FakeScoreEngine:
    def calculate(self, signal):
        return {
            "final_score": 80.0,
            "score": 80.0,
            "minimum_score": 70.0,
        }


def test_scanner_promotes_risk_levels_and_final_score():
    scanner = Scanner(
        logger=logging.getLogger("test.scanner.delivery"),
        exchange=None,
        database=None,
        score_engine=FakeScoreEngine(),
        risk_manager=FakeRiskManager(),
        market=FakeMarket(),
        signal_engine=FakeSignalEngine(),
        max_workers=1,
    )

    signal = scanner.scan_symbol("BTCUSDT", "1h")

    assert signal is not None
    assert signal["entry"] == 100.0
    assert signal["stop_loss"] == 95.0
    assert signal["sl"] == 95.0
    assert signal["tp1"] == 105.0
    assert signal["score"] == 80.0
    assert signal["final_score"] == 80.0
    assert signal["metadata"]["stop_loss"] == 95.0


def test_telegram_sender_labels_research_only_and_handles_missing_confidence():
    sender = TelegramSender.__new__(TelegramSender)
    captured = {}

    def fake_send_message(report_id, text):
        captured["report_id"] = report_id
        captured["text"] = text
        return True

    sender.send_message = fake_send_message

    result = sender.send_signal(
        "SIG-TEST-1",
        {
            "symbol": "BTCUSDT",
            "signal": "BUY",
            "timeframe": "1h",
            "risk": {
                "entry": 100.0,
                "sl": 95.0,
                "tp1": 105.0,
                "execution_allowed": False,
                "status": "RESEARCH_ONLY",
            },
            "final_score": 80.0,
            "created_at": "2026-12-24T00:00:00+00:00",
            "analysis_text": "شواهد موافق: RSI و ساختار بازار همسو هستند.",
            "analysis_report": {"decision": "ISSUE_SIGNAL", "data_quality": {"valid": True}, "risk": {"entry": 100.0, "stop_loss": 95.0, "targets": [105.0], "rr": 1.0}},
        },
    )

    assert result is True
    assert "RESEARCH ONLY" in captured["text"]
    assert "LIVE EXECUTION DISABLED" in captured["text"]
    assert "Confidence : N/A" in captured["text"]
    assert "Stop : 95.0" in captured["text"]
    assert "Why this signal?" in captured["text"]
    assert "Pre-issuance analysis" in captured["text"]
    assert "RSI" in captured["text"]


def test_dispatcher_uses_the_signal_report_id_for_deduplication():
    dispatcher = MessageDispatcher.__new__(MessageDispatcher)
    captured = {}

    def fake_send_message(message):
        captured.update(message)
        return True

    dispatcher.send_message = fake_send_message

    result = dispatcher.send_signal({
        "report_id": "SIG-UNIQUE-123",
        "symbol": "BTCUSDT",
        "timeframe": "1h",
        "signal": "BUY",
        "risk": {"execution_allowed": False},
        "analysis_report": {"decision": "ISSUE_SIGNAL", "data_quality": {"valid": True}, "risk": {"entry": 100.0, "stop_loss": 95.0, "targets": [105.0], "rr": 1.0}},
        "analysis_text": "تحلیل: RSI و ساختار بازار همسو هستند.",
    })

    assert result is True
    assert captured["report_id"] == "SIG-UNIQUE-123"

 
def test_bale_signal_delivery_includes_analysis_and_optional_targets():
    sender = BaleSender.__new__(BaleSender)
    captured = {}

    def fake_send_message(report_id, text):
        captured["report_id"] = report_id
        captured["text"] = text
        return True

    sender.send_message = fake_send_message
    result = sender.send_signal("SIG-BALE-1", {
        "symbol": "BTCUSDT",
        "signal": "BUY",
        "timeframe": "1h",
        "entry": 100.0,
        "stop_loss": 95.0,
        "tp1": 105.0,
        "final_score": 82.0,
        "analysis_text": "شواهد موافق: RSI و ساختار بازار همسو هستند.",
        "risk": {"execution_allowed": False},
        "analysis_report": {"decision": "ISSUE_SIGNAL", "data_quality": {"valid": True}, "risk": {"entry": 100.0, "stop_loss": 95.0, "targets": [105.0], "rr": 1.0}},
    })

    assert result is True
    assert "RESEARCH ONLY" in captured["text"]
    assert "WHY THIS SIGNAL?" in captured["text"]
    assert "PRE-ISSUANCE ANALYSIS" in captured["text"]
    assert "RSI" in captured["text"]

 
def test_scanner_rejects_direction_only_output_without_analysis_report():
    class DirectionOnlyEngine:
        def analyze(self, **kwargs):
            return {
                "symbol": kwargs["symbol"],
                "timeframe": kwargs["timeframe"],
                "signal": "BUY",
                "score": 99.0,
                "valid": True,
            }

    scanner = Scanner(
        logger=logging.getLogger("test.scanner.no_analysis"),
        exchange=None,
        database=None,
        score_engine=None,
        risk_manager=None,
        market=FakeMarket(),
        signal_engine=DirectionOnlyEngine(),
        max_workers=1,
    )

    assert scanner.scan_symbol("BTCUSDT", "1h") is None
