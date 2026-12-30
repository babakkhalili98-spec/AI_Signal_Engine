import unittest
import pandas as pd
from RnD.market_regime import market_regime, split_by_regime

class RegimeTests(unittest.TestCase):
    def test_regimes(self):
        for prices, expected in (([100, 101, 103], "BULL"),
                                 ([100, 99, 97], "BEAR"),
                                 ([100, 100, 100], "RANGE")):
            s = pd.Series(prices, dtype=float)
            labels = market_regime(s, period=2, threshold=.01)
            self.assertEqual(labels.iloc[0], "UNKNOWN")
            self.assertEqual(labels.iloc[-1], expected)

    def test_no_future(self):
        s = pd.Series([100., 101., 102., 80., 120.])
        pd.testing.assert_series_equal(market_regime(s, 2).iloc[:3],
                                       market_regime(s.iloc[:3], 2))

    def test_split(self):
        s = pd.Series([100., 100., 103.])
        masks = split_by_regime(pd.Series(True, index=s.index), s, 2)
        self.assertTrue(masks["BULL"].iloc[-1])
        self.assertFalse(masks["RANGE"].iloc[-1])

if __name__ == "__main__":
    unittest.main()
