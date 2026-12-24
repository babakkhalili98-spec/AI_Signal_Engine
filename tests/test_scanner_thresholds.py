from core.scanner import Scanner


def test_invalid_thresholds_fail_closed():
    scanner = Scanner.__new__(Scanner)
    for value in (float("nan"), float("inf"), -1, 101, "bad", None):
        assert scanner._minimum_score({"score_result": {"minimum_score": value}}) == float("inf")
    assert scanner._minimum_score({"score_result": {"minimum_score": 70}}) == 70
    assert scanner._minimum_score({}) == scanner.DEFAULT_MIN_SCORE
