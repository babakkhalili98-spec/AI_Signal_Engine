# Recurring market-pattern research

Initial literature scan (24 December 2026) found several testable effects, but no
universal pattern that should be promoted directly into a signal rule.

## Candidates to test

1. **Intraday time-series momentum:** a multi-market study reports continuation
   across 16 developed markets, with stronger effects under lower liquidity,
   higher volatility and discrete information arrival:
   https://www.sciencedirect.com/science/article/pii/S138641812100001X
2. **Open-to-close continuation:** an S&P 500 ETF study found that the first
   half-hour return predicted the final half-hour return in its historical sample;
   the effect strengthened on high-volatility/high-volume and macro-news days.
   This is a market-specific result, not a universal rule:
   https://www.sciencedirect.com/science/article/pii/S0304405X18301351
3. **Volume-conditioned momentum/reversal:** research reports momentum or
   reversal changing with abnormal turnover and return dispersion. Test relative
   volume and liquidity regime rather than treating raw volume as a direction:
   https://scispace.com/pdf/momentum-and-reversals-in-equity-index-returns-during-8mn5j6l7jp.pdf
4. **Forex candle patterns:** a study of 24 currency pairs and daily data from
   2000–2018 reports results for piercing-line and dark-cloud-cover patterns, but
   transaction costs, especially spread, are substantial:
   https://www.tandfonline.com/doi/abs/10.1080/23322039.2020.1768648
5. **Crypto calendar effects:** published findings are mixed. A 2024 revisit finds
   weak/non-robust return seasonality and more persistent lower weekend activity:
   https://ideas.repec.org/a/eee/finlet/v64y2024ics1544612324004598.html
6. **FX clock-time periodicity:** high-frequency data for 25 currency pairs shows
   activity spikes at minute beginnings, accompanied by lower liquidity. This is
   microstructure research, not a directional signal, and does not justify using
   15-minute candles as a signal timeframe:
   https://onlinelibrary.wiley.com/doi/abs/10.1111/jfir.12280

## Project test policy

The code catalogue in `core/recurring_pattern_research.py` stores these as
hypotheses only. Tests must be instrument-specific and timeframe-specific, using
the project's 30m and higher signal timeframes. The 15m timeframe remains raw-data
only.

For every asset/timeframe pair, record sample size, source, timestamp alignment,
market regime, session, event proximity, relative volume, volatility, and
spread/commission/slippage. Compare against a simple baseline. Use walk-forward
and untouched out-of-sample evaluation, confidence intervals, and correction for
multiple testing/data snooping. A pattern with insufficient observations is
reported as inconclusive, not as a discovered edge.

Do not infer a pattern from a general web article and apply it to all pairs or
assets. The historical tests must determine whether the effect exists now for
each instrument, timeframe and regime.


## Expanded per-instrument discovery matrix

The research catalogue now also covers trend continuation/pullbacks, mean
reversion and overextension, opening-range and session effects, breakout/retest
and failed-breakout behaviour, support/resistance rejection, candle structures,
range compression and volatility expansion, relative-volume anomalies,
volume/price divergence, liquidity sweeps and absorption (only where reliable
data exists), OI/funding extremes, weekday/hour/month effects, and cross-asset
relative strength/breadth/lead-lag.

Every candidate is split by symbol, timeframe, BUY versus SELL, UTC hour,
trading session, weekday, volatility and trend regime, relative-volume bucket,
news proximity, spread bucket and source. These are discovery dimensions, not
promises that every combination has enough observations. Sparse groups remain
"inconclusive". DNA records contextual pattern outcomes separately so a BUY
pattern in the London session is not blended with a SELL pattern in another
regime. Dynamic leader/follower relationships are recalculated on rolling
windows; they may reverse and must pass lag-stability and out-of-sample tests.

The current DNA schema can store context-tagged pattern reactions. This does not
activate any candidate as a signal rule or alter signal scoring by itself.
