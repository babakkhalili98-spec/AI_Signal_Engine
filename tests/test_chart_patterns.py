from core.chart_patterns import confirmed_pivots, detect_chart_patterns, elliott_wave_candidates


def test_confirmed_pivots_ignore_unconfirmed_right_edge():
    rows = [
        {"high": 10, "low": 8, "close": 9},
        {"high": 12, "low": 9, "close": 11},
        {"high": 11, "low": 8, "close": 9},
        {"high": 10, "low": 7, "close": 8},
    ]
    pivots = confirmed_pivots(rows, left=1, right=1)
    assert any(p["index"] == 1 and p["kind"] == "high" for p in pivots)
    assert not any(p["index"] == 3 for p in pivots)


def test_double_top_is_candidate_with_chart_points():
    rows = []
    highs = [10, 12, 10, 9, 12.05, 10, 8, 9, 10]
    lows = [8, 9, 8, 7, 9, 8, 6, 7, 8]
    for high, low in zip(highs, lows):
        rows.append({"high": high, "low": low, "close": (high+low)/2})
    found = detect_chart_patterns(rows, tolerance=0.02, left=1, right=1)
    assert any(item["pattern"] == "double_top" for item in found)


def test_elliott_output_is_explicitly_provisional():
    rows = [
        {"high": h, "low": l, "close": (h+l)/2}
        for h, l in [
            (10, 9), (11, 8), (13, 10), (12, 11), (12, 10),
            (17, 12), (16, 15), (16, 14), (22, 15), (20, 17), (19, 18),
        ]
    ]
    candidates = elliott_wave_candidates(rows, left=1, right=1)
    assert candidates
    assert candidates[0]["bias"] == "bullish"
    assert candidates[0]["count_status"] == "provisional_not_unique"
    assert candidates[0]["confidence"] == "low"
