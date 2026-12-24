import math
from datetime import datetime, timedelta, timezone

from core.scanner import Scanner
from risk.risk_management_engine import RiskManagementEngine
from score.score_engine import ScoreEngine


class EmptyDNA:
    def get_dna(self, **kwargs):
        return {
            "dna_status": "DATA_NOT_ENOUGH",
            "sample_size": 0,
            "win_rate": 0.0,
            "minimum_score": 70.0,
            "capital_percent": 0.0,
            "leverage": 1.0,
        }


class FakeMarketData:
    def get_market_data(self, symbol, timeframe, limit=300):
        candles = []
        start = datetime.now(timezone.utc) - timedelta(hours=160)
        for index in range(160):
            close = 100.0 + 2.0 * math.sin(index * 0.25)
            timestamp = start + timedelta(hours=index)
            candles.append({
                "timestamp": timestamp.isoformat(),
                "time": timestamp.isoformat(),
                "open": close - 0.05,
                "high": close + 0.4,
                "low": close - 0.4,
                "close": close,
                "volume": 1000.0 + index,
            })
        return {"candles": candles}


class FakeSignalEngine:
    def analyze(self, symbol, timeframe, data):
        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "signal": "BUY",
            "direction": "BUY",
            "entry": data["candles"][-1]["close"],
            "stop_loss": data["candles"][-1]["close"] - 1.0,
            "tp1": data["candles"][-1]["close"] + 1.0,
            "tp2": data["candles"][-1]["close"] + 2.0,
            "tp3": data["candles"][-1]["close"] + 3.0,
            "score": 85.0,
            "confidence": 85.0,
            "confluence": 100.0,
            "reasons": ["Test confirmation"],
            "engines": [],
            "analysis_report": {"decision": "ISSUE_SIGNAL", "direction": "BUY", "data_quality": {"valid": True}, "supporting_evidence": [], "opposing_evidence": [], "unconfirmed_evidence": []},
            "analysis_text": "تحلیل آزمایشی: شواهد فنی همسو تأیید شد.",
            "data_quality": {"valid": True, "reason": "test", "candle_count": 160},
        }


def test_scanner_builds_research_only_signal_with_structural_levels():
    dna = EmptyDNA()
    scanner = Scanner(
        logger=None,
        exchange=object(),
        database=object(),
        score_engine=ScoreEngine(dna_selector=dna),
        risk_manager=RiskManagementEngine(dna_selector=dna),
        dna_selector=dna,
        max_workers=1,
        market=FakeMarketData(),
        signal_engine=FakeSignalEngine(),
    )

    result = scanner.scan_symbol("BTCUSDT", "1h")

    assert result is not None
    assert result["signal"] == "BUY"
    assert result["risk"]["status"] == "RESEARCH_ONLY"
    assert result["risk"]["position_eligible"] is False
    assert result["risk"]["execution_allowed"] is False
    assert result["risk"]["rr1"] >= 1.0
    assert result["score_result"]["final_score"] >= 70.0
    assert result["created_at"]
