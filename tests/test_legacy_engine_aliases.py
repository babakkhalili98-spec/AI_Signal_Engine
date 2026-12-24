from core.risk_management_engine import RiskManagementEngine as LegacyRiskEngine
from core.signal_engine import SignalEngine as LegacySignalEngine
from core.scanner import Scanner
from scanner.scanner_engine import ScannerEngine
from scanner.signal_validator import SignalValidator
from risk.risk_management_engine import RiskManagementEngine
from scanner.signal_score_engine import SignalScoreEngine
from score.score_engine import ScoreEngine
from signal_engine.signal_engine import SignalEngine as CanonicalSignalEngine


def test_legacy_risk_import_uses_canonical_engine():
    assert LegacyRiskEngine is RiskManagementEngine


def test_legacy_score_import_uses_the_canonical_100_point_model():
    engine = SignalScoreEngine(config=object(), logger=None)
    assert isinstance(engine, ScoreEngine)
    assert engine.calculate({
        "symbol": "BTCUSDT",
        "timeframe": "1h",
        "signal": "BUY",
        "score": 74.0,
        "risk": {"rr": 1.2},
    })["final_score"] == 74.0


def test_legacy_raw_indicator_payload_is_not_scored_separately():
    engine = SignalScoreEngine(config=object())
    assert engine.calculate({
        "symbol": "BTCUSDT",
        "indicator": {"rsi": {"signal": True}},
        "pattern": {},
    }) == 0


def test_legacy_scanner_import_uses_canonical_scanner():
    assert ScannerEngine is Scanner


def test_legacy_validator_requires_full_analysis_and_risk_contract():
    validator = SignalValidator()
    valid = {
        "symbol": "BTCUSDT",
        "timeframe": "1h",
        "signal": "BUY",
        "score": 75.0,
        "risk": {"rr": 1.2, "execution_allowed": False},
        "analysis_text": "تحلیل معتبر",
        "analysis_report": {
            "decision": "ISSUE_SIGNAL",
            "data_quality": {"valid": True},
            "risk": {
                "entry": 100.0,
                "stop_loss": 95.0,
                "targets": [105.0],
                "rr": 1.0,
                "execution_allowed": False,
            },
        },
    }
    assert validator.validate(valid) is True
    invalid = dict(valid)
    invalid.pop("analysis_text")
    assert validator.validate(invalid) is False


def test_legacy_signal_engine_import_uses_canonical_engine():
    assert LegacySignalEngine is CanonicalSignalEngine
