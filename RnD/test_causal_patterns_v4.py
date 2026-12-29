"""Local synthetic checks; run manually after review."""
import unittest
import numpy as np
import pandas as pd
from RnD.causal_patterns_v4 import harmonic, classic, fan, smc
from RnD.chart_pullback_rules import eligible_pullback

class PatternTests(unittest.TestCase):
    def test_pullback_boundary(self):
        for tf in ("1h","2h","4h"):
            self.assertFalse(eligible_pullback(tf,10,15))
            self.assertTrue(eligible_pullback(tf,10,16))

    def test_prefix_stability(self):
        rng=np.random.default_rng(42)
        c=100+np.cumsum(rng.normal(size=400))
        d=pd.DataFrame({"open":c,"close":c,"high":c+1,"low":c-1})
        for detector in (harmonic,classic,fan,smc):
            full=detector(d)
            for stop in (100,200,300):
                prefix=detector(d.iloc[:stop].copy())
                for key in prefix:
                    for side in (0,1):
                        np.testing.assert_array_equal(prefix[key][side],full[key][side][:stop],
                            err_msg=f"{detector.__name__} {key} {stop}")

if __name__=="__main__":
    unittest.main()
