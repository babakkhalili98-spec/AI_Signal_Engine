from core.scanner import Scanner


def test_normalize_score_rejects_nonfinite_values():
    for value in (float("nan"), float("inf"), float("-inf")):
        assert Scanner._normalize_score(value) == 0.0
        assert Scanner._normalize_score({"final_score": value}) == 0.0
    assert Scanner._normalize_score({"final_score": 75}) == 75.0
