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
    assert settings.SIGNAL_GRADE['C'] == settings.MIN_SIGNAL_SCORE
    assert SignalEngine.MIN_SIGNAL_SCORE == settings.MIN_SIGNAL_SCORE
    assert ScoreEngine.MINIMUM_SIGNAL_SCORE == settings.MIN_SIGNAL_SCORE
