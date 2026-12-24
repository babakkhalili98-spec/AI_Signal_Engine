import pytest

from core.database import _validate_sql_identifier


@pytest.mark.parametrize("identifier", ["signals", "signal_journal", "_internal", "table2"])
def test_accepts_simple_sql_identifiers(identifier):
    assert _validate_sql_identifier(identifier) == identifier


@pytest.mark.parametrize(
    "identifier",
    ["signals; DROP TABLE users", "x y", "name--", "a.b", "", None, 1],
)
def test_rejects_untrusted_sql_identifiers(identifier):
    with pytest.raises(ValueError, match="Invalid SQL identifier"):
        _validate_sql_identifier(identifier)
