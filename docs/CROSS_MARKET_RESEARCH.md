# Cross-market research programme

## Research position

Cross-market relationships are conditional, time-varying and often asymmetric.
The programme must not assume that a relationship observed in one sample,
direction, session or timeframe remains valid. Correlation is descriptive;
lead-lag is predictive association, not proof of causality. A market can be a
net transmitter of volatility while being a net receiver of returns.

## Research families

1. **Directional co-movement:** rolling positive, negative and near-zero
   correlation; conditional correlation by BUY/SELL direction, session,
   timeframe and volatility regime.
2. **Dynamic leadership:** lagged returns, volatility changes and jump
   responses; compare candidate leaders and followers with timestamp alignment,
   lead-lag stability and reverse-direction tests.
3. **Cross-market divergence:** one asset makes a new high/low while related
   assets fail to confirm; measure subsequent continuation, reversal and false
   divergence rates.
4. **Shock transmission:** scheduled macro releases, central-bank decisions,
   inflation/jobs surprises, geopolitical shocks, commodity supply events and
   exchange-specific incidents; separate event surprise from consensus and
   distinguish announcement time from the first tradable quote.
5. **Volatility and tail spillovers:** realized volatility, jump component,
   downside/upside quantiles, drawdown co-movement and tail dependence. Do not
   restrict analysis to close-to-close returns.
6. **Relative strength and rotation:** sector/index breadth, currency baskets,
   commodity exporters/importers, risk-on/risk-off proxies and safe-haven
   hypotheses. Treat labels such as safe haven as conditional hypotheses.
7. **Market microstructure propagation:** spread widening, liquidity gaps,
   order-book imbalance, funding/open-interest changes and volume shocks.
   Compare native venues and instruments; proxy markets are not interchangeable.
8. **Time-frequency structure:** test short-, medium- and long-horizon
   connectedness separately. Intraday estimates must use synchronized,
   point-in-time observations and correct trading calendars.

## Candidate relationship map (hypotheses, not rules)

- **FX and macro:** broad USD measures / EURUSD / GBPUSD / AUDUSD / USDJPY;
  rate-differential and central-bank surprise windows; AUD and NZD versus
  commodity/risk proxies; CAD versus oil; NOK versus energy; JPY and CHF under
  risk stress. Base/quote currency orientation must be normalized before
  interpreting signs.
- **Precious metals and crypto:** XAUUSD, XAGUSD, BTC and ETH; real-yield,
  USD, liquidity and risk-stress conditioning. Test gold-Bitcoin positive,
  negative and decoupled regimes rather than presuming a stable hedge.
- **Energy and FX/equities:** Brent/WTI versus CAD, NOK, energy equities,
  broad indices, inflation-sensitive assets and USD. Distinguish supply shocks
  from demand shocks.
- **Equity indices:** S&P 500, Nasdaq 100 and Dow Jones; compare index breadth,
  sector concentration, volatility and US Treasury / USD responses. Add
  European and Asian indices only when synchronized reliable data exists.
- **Rates and risk assets:** Treasury yields / bond futures / USD / equity
  indices / gold / crypto; separate nominal-yield, real-yield and policy
  information shocks where data permits.
- **Crypto internal network:** BTC, ETH and liquid altcoins; BTC dominance,
  stablecoin liquidity proxies, funding, open interest, liquidation bursts and
  venue-specific order-flow. A proxy or perpetual contract must not be labelled
  native spot flow.

## Methods and controls

- Rolling Pearson and Spearman correlation, robust correlation, partial
  correlation where common drivers are available, and conditional/quantile
  dependence.
- Lagged cross-correlation and distributed-lag regressions with multiple
  lag lengths; test both directions and account for overlapping observations.
- VAR / time-varying parameter VAR and Diebold-Yilmaz directional
  connectedness; frequency decomposition for short/long horizon transmission.
- DCC / asymmetric DCC for time-varying correlation; quantile connectedness
  and tail-dependence tests for crisis conditions.
- Event studies with pre-event baseline, consensus surprise, timestamped
  response windows and control assets. Avoid look-ahead and survivorship bias.
- Multiple-testing correction, confidence intervals, minimum sample reporting,
  walk-forward validation and untouched out-of-sample confirmation.
- Compare each relationship against a no-link baseline and a simple
  contemporaneous-correlation baseline. Include transaction costs and
  realistic venue trading hours.
- Use only closed bars for signal-time features. Keep 15m raw-only per project
  policy; signal research starts at 30m and higher. Higher-frequency event
  studies may be stored as raw research evidence, not promoted into 15m signals.
- Persist every experiment with source, timestamp, instrument pair, direction,
  timeframe, lag, session, regime, event class, sample size, estimate,
  uncertainty, validation split and conclusion.

## DNA data contract

Each resolved backtest/experiment outcome should retain its detected patterns,
normalized BUY/SELL direction, market, symbol, timeframe, regime, session,
UTC hour, volatility regime, event window and data source. The helper
`RnD.dna_observation_bridge.record_outcome_to_research_dna` stores resolved
observations under research-only DNA profiles. Unresolved outcomes are rejected.
Research DNA is separate from production DNA; it must not alter live score
weights or signal triggers without explicit validation and promotion.

For cross-market experiments, store both instruments in a shared experiment
record, including the candidate leader, candidate follower, lag, correlation
sign, stability and event context. Do not infer leader/follower status from
same-candle co-movement alone.

## Literature informing the hypotheses

- Hanif et al. (2023), *Dynamic connectedness and network in the high moments
  of cryptocurrency, stock, and commodity markets*, studies intraday
  volatility and jump connectedness across crypto, equities, gold and oil.
  It finds stronger and more persistent links in volatility/jumps than in
  skewness/kurtosis, with connectedness changing over time:
  https://link.springer.com/article/10.1186/s40854-023-00474-6
- Szafranek, Rubaszek and Salah Uddin (2024), *The role of uncertainty and
  sentiment for intraday volatility connectedness between oil and financial
  markets*, uses synchronized 5-minute data for oil, USD, S&P 500, gold and
  US Treasuries. Intraday connectedness differs materially from daily
  estimates; transmission direction is not constant:
  https://www.sciencedirect.com/science/article/pii/S0140988324004687
- Ding, Huang and Chen (2021), *Dynamic and frequency-domain risk spillovers
  among oil, gold, and foreign exchange markets*, finds time-frequency and
  event-specific spillovers; advanced-economy FX markets can be important
  transmitters in its sample:
  https://www.sciencedirect.com/science/article/pii/S0140988321003960
- Mensi et al. (2024), *Oil, gold and international stock markets: Extreme
  spillovers, connectedness and its determinants*, reports stronger return
  spillovers in bearish and bullish tails than central quantiles:
  https://www.sciencedirect.com/science/article/pii/S1062976924000279
- Gründler, Mayer and Schแrler (2023), *Monetary Policy Announcements,
  Information Shocks, and Exchange Rate Dynamics*, distinguishes pure policy
  shocks from central-bank information shocks, whose FX responses differ:
  https://link.springer.com/article/10.1007/s11079-022-09682-6
- Awartani, Maghyereh and Guermat (2016), *The connectedness between crude oil
  and financial markets*, finds oil volatility transmission to US equities,
  with more moderate spillovers to precious metals and EUR/USD:
  https://www.sciencedirect.com/science/article/pii/S2405851315301100

These papers motivate tests; their sample-specific findings are not assumed
to hold in this engine's instruments, data sources or current market regimes.
