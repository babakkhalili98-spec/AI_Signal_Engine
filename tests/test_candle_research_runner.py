import unittest
import pandas as pd

from RnD.candle_research_runner import TIMEFRAMES, _event_sets, _metric


class CandleResearchRunnerTests(unittest.TestCase):
    def test_research_covers_all_nine_canonical_timeframes(self):
        self.assertEqual(TIMEFRAMES, ["15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d"])
    def test_event_matrix_contains_buy_and_sell_for_tools(self):
        close = pd.Series([100 + i * 0.1 for i in range(300)])
        frame = pd.DataFrame({
            "close": close,
            "high": close + 1,
            "low": close - 1,
            "open": close,
            "volume": 10,
        })
        events = _event_sets(frame)
        self.assertTrue(events)
        self.assertTrue(all(set(v) == {"BUY", "SELL"} for v in events.values()))

    def test_metric_is_forecast_directional_not_trade_pnl(self):
        result = _metric(pd.Series([0.1, -0.02, 0.03]))
        self.assertEqual(result["samples"], 3)
        self.assertAlmostEqual(result["directional_hit_rate"], 2 / 3)
        self.assertAlmostEqual(result["mean_forward_return"], (0.1 - 0.02 + 0.03) / 3)

    def test_empty_metric(self):
        self.assertEqual(_metric(pd.Series(dtype=float))["samples"], 0)


if __name__ == "__main__":
    unittest.main()
