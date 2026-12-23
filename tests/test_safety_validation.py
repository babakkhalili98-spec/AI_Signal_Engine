from datetime import datetime, timedelta, timezone
import logging

import pytest

from core.scanner import Scanner
from core.dna_selector import DNASelector
from risk.risk_management_engine import RiskManagementEngine
from score.score_engine import ScoreEngine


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


def test_dna_selector_loads_legacy_1h_profile(tmp_path):
    import json

    dna_dir = tmp_path / "knowledge" / "dna"
    dna_dir.mkdir(parents=True)
    profile = {
        "market": "CRYPTO",
        "symbol": "BTCUSDT",
        "timeframe": "1H",
        "total_signals_observed": 180,
        "overall_success_rate": 0.38,
    }
    (dna_dir / "CRYPTO_BTCUSDT_1H_dna.json").write_text(
        json.dumps(profile),
        encoding="utf-8",
    )

    dna = DNASelector(base_path=str(tmp_path)).get_dna(
        symbol="BTCUSDT",
        direction="BUY",
        timeframe="1h",
    )

    assert dna["dna_status"] == "UNVALIDATED"
    assert dna["sample_size"] == 180
    assert dna["_dna_source"] == "legacy_asset_timeframe"
    # Historical profile has no approved allocation parameters.
    assert dna["capital_percent"] == 0.0


def test_structural_levels_do_not_use_latest_candle_extreme():
    from risk.risk_management_engine import RiskManagementEngine

    candles = [
        {"open": 98.0, "high": 99.0, "low": 95.0, "close": 98.0, "volume": 1.0}
        for _ in range(11)
    ]
    candles.append(
        {"open": 98.0, "high": 120.0, "low": 97.0, "close": 98.0, "volume": 1.0}
    )

    levels = RiskManagementEngine.derive_structural_levels(
        {"candles": candles},
        direction="BUY",
    )

    assert levels == {}


def test_score_engine_does_not_reward_unvalidated_dna():
    score = ScoreEngine().calculate_dna_score(
        {
            "dna_status": "UNVALIDATED",
            "sample_size": 5000,
            "win_rate": 0.95,
            "best_timeframe": "H1",
        },
        timeframe="1h",
    )
    assert score == 0.0


def test_score_engine_normalizes_validated_dna_timeframes():
    score = ScoreEngine().calculate_dna_score(
        {
            "dna_status": "VALIDATED",
            "sample_size": 500,
            "win_rate": 0.65,
            "best_timeframe": "H1",
        },
        timeframe="1h",
    )
    assert score == 22.0


def test_score_engine_scales_percentage_and_ratio_confluence_consistently():
    engine = ScoreEngine()
    percentage_result = engine.calculate({
        "signal": "BUY",
        "symbol": "BTCUSDT",
        "timeframe": "1h",
        "confluence": 25,
        "risk": {"rr1": 1.0},
    })
    ratio_result = engine.calculate({
        "signal": "BUY",
        "symbol": "BTCUSDT",
        "timeframe": "1h",
        "confluence": 0.25,
        "risk": {"rr1": 1.0},
    })

    assert percentage_result["confluence_score"] == 10.0
    assert ratio_result["confluence_score"] == 10.0
    assert percentage_result["final_score"] == ratio_result["final_score"]


@pytest.mark.parametrize("field,value", [
    ("entry", float("nan")),
    ("stop_loss", float("inf")),
    ("tp1", float("-inf")),
])
def test_risk_rejects_non_finite_price_levels(field, value):
    signal = make_signal("BUY", 95, 105)
    signal[field] = value
    assert make_risk_engine().calculate("BTCUSDT", signal) is None


def test_score_engine_rejects_non_finite_inputs_and_clamps_confluence():
    engine = ScoreEngine()
    assert engine._number(float("nan"), 7.0) == 7.0
    assert engine._number(float("inf"), 7.0) == 7.0

    result = engine.calculate({
        "signal": "BUY",
        "symbol": "BTCUSDT",
        "timeframe": "1h",
        "confluence": 150.0,
        "risk": {"rr1": 1.0},
    })
    assert result["confluence_score"] == 40.0

    rejected = engine.calculate({
        "signal": "BUY",
        "symbol": "BTCUSDT",
        "timeframe": "1h",
        "confluence": float("nan"),
        "risk": {"rr1": float("nan")},
    })
    assert rejected == 0


def test_score_engine_requires_explicit_validated_dna_status():
    score = ScoreEngine().calculate_dna_score(
        {
            "sample_size": 5000,
            "win_rate": 0.95,
            "best_timeframe": "H1",
        },
        timeframe="1h",
    )
    assert score == 0.0


def test_scanner_uses_market_timestamp_not_new_created_at():
    scanner = make_scanner()
    now = datetime.now(timezone.utc)
    stale_market_data = (now - timedelta(hours=3)).timestamp()

    assert scanner._is_fresh({
        "created_at": now.isoformat(),
        "market_timestamp": stale_market_data,
        "timeframe": "1h",
    }) is False


def test_scanner_allows_older_open_time_for_higher_timeframes():
    scanner = make_scanner()
    twelve_hours_ago = (
        datetime.now(timezone.utc) - timedelta(hours=12)
    ).timestamp()

    assert scanner._is_fresh({
        "market_timestamp": twelve_hours_ago,
        "timeframe": "1d",
    }) is True


def test_scanner_parses_timeframe_durations():
    assert Scanner._timeframe_seconds("30m") == 1800
    assert Scanner._timeframe_seconds("4h") == 14400
    assert Scanner._timeframe_seconds("1d") == 86400
    assert Scanner._timeframe_seconds("1M") == 30 * 86400
