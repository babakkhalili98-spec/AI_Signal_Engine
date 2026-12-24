from core.risk_management_engine import RiskManagementEngine as LegacyRiskEngine
from risk.risk_management_engine import RiskManagementEngine
from scanner.signal_score_engine import SignalScoreEngine
from score.score_engine import ScoreEngine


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
