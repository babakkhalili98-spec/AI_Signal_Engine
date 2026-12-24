from datetime import datetime, timezone

from RnD.dna_observation_bridge import record_outcome_to_research_dna
from RnD.experiment_result import SignalOutcome
from RnD.research_database import ResearchDatabase


def test_resolved_backtest_observation_is_saved_to_research_dna(tmp_path):
    database = ResearchDatabase(str(tmp_path))
    outcome = SignalOutcome(
        timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
        direction="BUY",
        entry_price=100.0,
        symbol="EURUSD",
        market="FOREX",
        asset_class="forex",
        timeframe="1h",
        regime="trending",
        max_favorable_excursion=1.5,
        max_adverse_excursion=0.4,
        final_return_percent=1.2,
        final_outcome="success",
        patterns_detected=["opening_range_breakout", "momentum_pullback"],
        market_context={"session": "London", "hour_utc": 8, "data_source": "test"},
    )
    result = record_outcome_to_research_dna(outcome, database)
    assert result["stored"] is True
    assert result["research_only"] is True
    assert result["patterns_updated"] == outcome.patterns_detected
    saved = database.load_research_finding("dna_research", "FOREX_EURUSD_1h")
    assert saved["total_signals_observed"] == 1
    assert len(saved["pattern_reactions"]) == 2


def test_unresolved_outcome_does_not_pollute_research_dna(tmp_path):
    database = ResearchDatabase(str(tmp_path))
    outcome = SignalOutcome(
        timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
        direction="SELL",
        entry_price=100.0,
        symbol="BTCUSDT",
        market="CRYPTO",
        timeframe="4h",
        final_outcome="unknown",
    )
    result = record_outcome_to_research_dna(outcome, database)
    assert result == {"stored": False, "reason": "outcome_not_resolved"}
