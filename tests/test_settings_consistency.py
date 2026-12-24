import re
from pathlib import Path


def test_settings_file_has_no_duplicate_top_level_assignments():
    settings_path = (
        Path(__file__).resolve().parents[1]
        / "config"
        / "settings.py"
    )

    assignments = {}
    for line_number, line in enumerate(
        settings_path.read_text(encoding="utf-8").splitlines(),
        start=1,
    ):
        match = re.match(r"^([A-Z][A-Z0-9_]*)\s*=", line)
        if match:
            assignments.setdefault(match.group(1), []).append(line_number)

    duplicates = {
        name: locations
        for name, locations in assignments.items()
        if len(locations) > 1
    }

    assert duplicates == {}, f"Duplicate settings: {duplicates}"


def test_live_trading_default_is_explicitly_disabled():
    settings_text = (
        Path(__file__).resolve().parents[1]
        / "config"
        / "settings.py"
    ).read_text(encoding="utf-8")

    assert "LIVE_TRADING_ENABLED = False" in settings_text


def test_signal_threshold_uses_one_central_setting():
    from config import settings
    from score.score_engine import ScoreEngine
    from signal_engine.signal_engine import SignalEngine

    assert settings.MIN_SIGNAL_SCORE == 70
    assert settings.MIN_CORE_CONFIRMATIONS == 1
    assert SignalEngine.MIN_CORE_CONFIRMATIONS == settings.MIN_CORE_CONFIRMATIONS
    assert settings.SIGNAL_GRADE['C'] == settings.MIN_SIGNAL_SCORE
    assert SignalEngine.MIN_SIGNAL_SCORE == settings.MIN_SIGNAL_SCORE
    assert ScoreEngine.MINIMUM_SIGNAL_SCORE == settings.MIN_SIGNAL_SCORE


def test_signal_only_policy_and_provisional_weights_are_centralized():
    from config import settings
    from signal_engine.signal_engine import SignalEngine

    assert settings.SIGNAL_GENERATION_ENABLED is True
    assert settings.TRADE_EXECUTION_ENABLED is False
    assert settings.LIVE_TRADING_ENABLED is False
    assert settings.TRADE_JOURNAL_ENABLED is False
    assert settings.MARKET_DATA_PRIMARY == "TABDEAL"
    assert settings.MARKET_DATA_FALLBACKS == ("BINANCE", "BYBIT")
    assert sum(settings.PROVISIONAL_SCORING_WEIGHTS.values()) == 100.0
    assert SignalEngine.COMPONENT_WEIGHTS == settings.PROVISIONAL_SCORING_WEIGHTS
    assert "RSI" in settings.PROVISIONAL_SCORING_WEIGHTS
    assert "DIVERGENCE" not in settings.PROVISIONAL_SCORING_WEIGHTS
    provider_names = {
        item.stem
        for item in (Path(__file__).resolve().parents[1] / "providers").glob("*_provider.py")
    }
    assert provider_names == {
        "base_provider", "binance_public_provider", "bybit_public_provider",
        "market_cap_provider", "tabdeal_provider",
    }
