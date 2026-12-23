import math
from datetime import datetime, timedelta, timezone

from risk.risk_management_engine import RiskManagementEngine


def oscillating_market_data(count=120):
    candles = []
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)

    for index in range(count):
        close = 100.0 + 2.0 * math.sin(index * 0.25)
        timestamp = start + timedelta(hours=index)
        candles.append(
            {
                "timestamp": timestamp.isoformat(),
                "time": timestamp.isoformat(),
                "open": close - 0.05,
                "high": close + 0.4,
                "low": close - 0.4,
                "close": close,
                "volume": 1000.0 + index,
            }
        )

    return {"candles": candles}


def test_risk_engine_derives_structural_levels_without_dna():
    data = oscillating_market_data()
    engine = RiskManagementEngine()

    result = engine.calculate(
        symbol="BTCUSDT",
        signal={"signal": "BUY", "timeframe": "1h"},
        data=data,
    )

    assert result is not None
    assert result["valid"] is True
    assert result["status"] == "RESEARCH_ONLY"
    assert result["position_eligible"] is False
    assert result["execution_allowed"] is False
    assert result["levels_source"] == "confirmed_recent_swing_structure"
    assert result["entry"] > result["sl"]
    assert result["tp1"] > result["entry"]
    assert result["rr1"] >= 1.0
    assert result["capital_percent"] == 0.0
    assert result["leverage"] == 1.0


def test_risk_engine_rejects_missing_or_insufficient_structure():
    engine = RiskManagementEngine()
    result = engine.calculate(
        symbol="BTCUSDT",
        signal={"signal": "BUY", "timeframe": "1h"},
        data={"candles": []},
    )
    assert result is None
