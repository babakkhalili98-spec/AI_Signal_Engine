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

def test_position_size_respects_stop_loss_risk_budget_and_margin_cap():
    engine = RiskManagementEngine(risk_per_trade=0.02)

    summary = engine.build_trade_summary(
        capital=1000.0,
        leverage=8.0,
        risk={
            "entry": 100.0,
            "sl": 95.0,
            "tp1": 110.0,
            "capital_percent": 5.0,
            "leverage": 8.0,
            "rr1": 2.0,
            "dna_status": "VALIDATED",
        },
    )

    assert summary["risk_budget"] == 20.0
    assert summary["risk_per_trade"] == 0.02
    assert summary["quantity"] == 4.0
    assert summary["estimated_stop_loss_loss"] == 20.0
    assert summary["notional"] == 400.0
    assert summary["margin"] == 50.0


def test_position_size_is_capped_by_dna_margin_allocation():
    engine = RiskManagementEngine(risk_per_trade=0.02)

    summary = engine.build_trade_summary(
        capital=1000.0,
        leverage=8.0,
        risk={
            "entry": 100.0,
            "sl": 99.0,
            "capital_percent": 5.0,
            "leverage": 8.0,
            "rr1": 2.0,
        },
    )

    assert summary["quantity"] == 4.0
    assert summary["notional"] == 400.0
    assert summary["margin"] == 50.0
    assert summary["estimated_stop_loss_loss"] <= summary["risk_budget"]


def test_position_size_rejects_zero_stop_distance():
    engine = RiskManagementEngine(risk_per_trade=0.02)

    assert engine.calculate_position_size(
        capital=1000.0,
        entry=100.0,
        stop_loss=100.0,
        capital_percent=5.0,
        leverage=8.0,
    ) == 0.0

def test_dna_exposure_is_clamped_by_configured_caps():
    engine = RiskManagementEngine(
        risk_per_trade=0.02,
        max_capital_percent=5.0,
        max_leverage=8.0,
    )

    assert engine.get_capital_percent({"capital_percent": 25.0}) == 5.0
    assert engine.get_leverage({"leverage": 20.0}) == 8.0

