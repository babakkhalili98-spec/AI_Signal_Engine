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
