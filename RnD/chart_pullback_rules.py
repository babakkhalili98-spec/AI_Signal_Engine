"""Research-only chart pullback rule; not approved for operational DNA."""
MIN_PULLBACK_BARS = {"1h": 5, "2h": 5, "4h": 5}
# Count elapsed completed bars from breakout to first valid retest.
# No upper limit specified by user. A close through the level invalidates it.
def eligible_pullback(timeframe, breakout_index, retest_index):
    minimum = MIN_PULLBACK_BARS.get(timeframe)
    return minimum is not None and retest_index - breakout_index >= minimum
