from datetime import datetime, timezone

from RnD.experiment_manager import ExperimentManager
from RnD.experiment_result import SignalOutcome
from RnD.research_database import ResearchDatabase


def test_completed_experiment_feeds_resolved_observations_into_research_dna(tmp_path):
    database = ResearchDatabase(str(tmp_path))
    manager = ExperimentManager(database=database)
    experiment = manager.create_experiment(
        hypothesis="London opening momentum on EURUSD",
        market="FOREX",
        symbol="EURUSD",
        timeframe="1h",
        asset_class="forex",
    )
    assert manager.start_experiment(experiment.experiment_id)
    outcome = SignalOutcome(
        timestamp=datetime(2026, 1, 2, tzinfo=timezone.utc),
        direction="BUY",
        entry_price=1.1,
        final_return_percent=0.25,
        final_outcome="success",
        patterns_detected=["opening_momentum"],
        market_context={"session": "London", "volatility_regime": "normal"},
    )
    assert manager.add_signal_outcome(experiment.experiment_id, outcome)
    assert manager.complete_experiment(experiment.experiment_id, "resolved sample")
    saved = database.load_research_finding("dna_research", "FOREX_EURUSD_1h")
    assert saved is not None
    assert saved["total_signals_observed"] == 1
    assert len(saved["pattern_reactions"]) == 1
