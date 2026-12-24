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


## Expanded research modules requested for R&D

### 1. News and macro catalyst transmission chains

Do not model a headline as a direct BUY/SELL instruction. Represent each event as a timestamped chain of hypotheses and test every link independently:

`release / decision -> surprise vs expectations -> policy-path repricing -> nominal and real yields -> FX / USD -> risk appetite and liquidity -> gold, equities, crypto and commodities`

The chain is not fixed. Some links can be absent, delayed, reversed or dominated by another shock. Record:
- event identity, publisher, scheduled and actual publication timestamps, timezone and revision history;
- consensus, actual value, prior value and standardized surprise (where comparable);
- whether the shock is a policy shock, central-bank information shock, growth shock, inflation shock, supply shock or risk shock;
- changes in front-end rates, nominal yields, real yields, breakeven inflation and broad USD measures where reliable data exists;
- asset-specific response windows (seconds/minutes as raw event evidence; 30m+ for signal research), direction, magnitude, realized volatility and liquidity;
- direct response versus mediated response through rates, USD, yields or risk appetite;
- pre-event drift, announcement jump, post-event continuation/reversal and second-round effects.

**Example — Federal Reserve and gold/USD:** a more hawkish-than-expected Fed decision or rate-path repricing often supports the USD and can pressure USD-denominated gold, especially when real yields rise. This is a conditional macro mechanism, not a mechanical rule. The market may already have priced the decision; the statement may be less hawkish than feared; the Fed may reveal negative growth information; real yields may fall; or geopolitical/safe-haven demand may dominate. Therefore compare the actual policy surprise with expectations, inspect nominal and real yields separately, normalize FX quote direction (EURUSD down is USD strength; USDJPY up can also be USD strength), and test gold's response by event type and regime. Never encode "Fed rate up => gold down" as unconditional DNA.

### 2. Correlation regime changes

Store correlation as a state that can evolve, not a permanent pair property:
- positive, negative, near-zero and unstable states;
- magnitude changes without sign change;
- sign flips and decoupling/re-coupling;
- rolling and exponentially weighted estimates, robust rank correlation, conditional/partial correlation and quantile dependence;
- break detection and persistence tests so one noisy window does not create a new regime;
- transition timestamp, confidence interval, effective sample size, window length and affected timeframe/session.

Condition on policy regime, inflation/growth regime, risk-on/risk-off state, volatility, liquidity, session and event proximity. Require a minimum persistence period and independent validation before a regime transition is stored as a stable DNA fact. A correlation change is descriptive; it does not by itself identify the cause.

### 3. Cross-market divergence and failed confirmation

Detect cases where a historically related market fails to confirm:
- one instrument makes a new high/low while its peer, basket or driver does not;
- a breakout in one market lacks breadth, volume, volatility or related-market confirmation;
- relative strength widens beyond a volatility-normalized threshold;
- one market reverses while the related market continues;
- a historically negative pair moves together, or a positive pair moves in opposite directions.

For each event store the prior relationship state, each instrument's normalized return and volatility, the extreme/breakout definition, time alignment, event context and subsequent continuation/reversal. Divergence may signal delayed adjustment, a changing regime, different market hours, a common third driver or simply noise. It is an alert/hypothesis, never an automatic contrarian trade.

### 4. Volatility leadership — separate from price leadership

Measure whether stress appears in one market before another, even when signed returns do not lead:
- realized variance/volatility and range expansion;
- jump arrival/intensity and upside/downside semivariance;
- spread widening, depth deterioration and order-book imbalance;
- volume/turnover shocks, funding and open-interest changes where the instrument supports them;
- volatility-of-volatility and tail-risk measures.

Test whether market A's volatility innovation predicts market B's later volatility or price discovery, and test the reverse direction. Use synchronized event time, several predeclared lags and frequency bands. A market can transmit volatility while receiving returns, or lead in volatility but not direction. Do not label it the price leader from volatility evidence alone.

### 5. Shared event calendar and false relationships

Build one canonical event calendar for all markets and map each event to affected instruments and their local trading sessions. Capture central-bank decisions/speeches, inflation and labor releases, GDP/PMI, auctions and yields, inventory/supply reports, index rebalances/earnings where relevant, holidays, market opens/closes and daylight-saving transitions.

For each apparent pairwise relationship:
1. test the normal baseline outside event windows;
2. test both assets around the same event;
3. include the event as a common-driver/control variable;
4. compare the relationship before, during and after the event;
5. remove or separately model overlapping announcements;
6. test control assets and placebo event times.

If two assets move together because both respond to the same Fed release, this is common-cause co-movement, not proof that one leads or causes the other. Avoid look-ahead: use the calendar version and consensus actually available before the release, not revised or later-known values.

### 6. Required common event and relationship record

Every cross-market study should preserve a single experiment ID and both instrument identities, plus:
- source/provider and point-in-time data hashes;
- UTC event timestamp, scheduled timestamp, actual publication timestamp and local session state;
- event ID, event class, consensus/actual/prior and surprise calculation;
- pair direction, base/quote normalization and instrument type;
- return, realized-volatility, jump, spread and liquidity features separately;
- correlation state before/during/after, lag direction, lag length and uncertainty;
- candidate common causes, control assets, placebo windows and alternative explanations;
- sample count, missingness, overlapping-event policy, validation folds and conclusion.

No relationship becomes production DNA merely because it appears repeatedly in literature or in a few charts. External evidence can seed a prior; instrument-specific applicability still requires data and validation.


## Monetary-policy / FX reference evidence added to external DNA

The following sources are now seeded into `RnD.dna_reference` as literature priors, not as instrument outcomes:
- Curcuru (Federal Reserve, 2017): unexpected changes in relative U.S. monetary-policy expectations can move the dollar; anticipated decisions should have less announcement effect.
- Gründler, Mayer and Scharler (2023): pure policy shocks and central-bank information shocks can have different FX response timing and persistence.
- Yoldas (Federal Reserve, 2024): the average relationship between survey-based rate surprises and currencies was not uniform across a broad sample; advanced-economy currencies showed stronger directional consistency.
- *Review of Financial Studies* (10 Dec 2026), “U.S. Interest Rate Surprises and Currency Returns”: currency exposure to U.S. policy and information shocks varies across currencies and time.

This evidence supports a conditional reference mechanism, not the shortcut “Fed raises rates, USD always rises, gold always falls.” The gold leg must be separately tested against real yields, USD, inflation compensation, risk stress and the market's pre-event pricing. The literature records above are stored with their scope and limitations and contribute zero to instrument sample counts.



## Historical recurrence, calendar analogues and crisis similarity

Historical analogue retrieval is a research and confirmation layer, not a standalone directional signal. For each instrument and synchronized cross-market group, compare the current feature window with prior observations at multiple horizons:
- same calendar month and adjacent weeks in prior years;
- same weekday/session and comparable trading-day position;
- rolling 1-day, 1-week and 1-month windows, matched by realized-volatility and liquidity regime;
- historically documented stress, crash, recovery and policy-transition episodes;
- cross-asset analogues only after normalizing returns, volatility, trading hours, currency denomination and instrument structure.

Do not assume that the same date or month implies the same market state. Calendar effects are conditional on volatility regime, exchange calendar, holidays, daylight-saving rules and market structure. Use calendar matches as candidate retrieval filters, then rank analogues by normalized multivariate distance and regime compatibility. Include price returns, realized volatility, jump intensity, range, spread/liquidity, trend state, correlation network and relevant event context. Compare both same-scale and time-warped/time-scale analogues; preserve the original timestamps and scale transformation.

For every retrieved analogue, record the subsequent forward path over predefined horizons, including favorable/adverse excursion, direction, volatility and cross-asset response. Report the full analogue set, number of matches, dispersion, failed analogues and confidence interval; never show only the best historical match. Require chronological walk-forward evaluation, untouched out-of-sample periods, multiple-testing correction and point-in-time data. Crisis similarity is not a forecast that a crisis will recur.

### Recovery after an outage: strict one-hour publication window

Persist durable UTC watermarks for last successfully processed market timestamp, last successful scan, and last publication/journal commit. After connectivity or process recovery:
1. Reconcile the latest provider timestamp and detect gaps; do not assume the local clock proves data completeness.
2. Fetch/replay missing bars or events only when the provider supports it, validate ordering, duplicates, revisions and completeness, then process in chronological order.
3. Consider catch-up publication only for candidate events whose market-event timestamp is no older than 60 minutes at recovery time. Older candidates may be archived for research but must never be sent as late signals.
4. Re-run current validity checks before publication: the setup must still be actionable, entry must not be stale or already crossed, the structural stop/targets must remain valid, and market/session/event risk gates must pass.
5. Enforce idempotency with a deterministic signal identity derived from instrument, timeframe, setup/event identity and source-bar timestamps, backed by a durable unique constraint and a transactional outbox/delivery record. Retries reuse the same identity; an acknowledged or previously published identity is never published again.
6. If data are incomplete, timestamps disagree, or publication status is uncertain, fail closed: do not publish; record the reason and continue research-only reconciliation.

The 60-minute limit is a maximum age for recovery publication, not permission to publish every signal found in that interval. A signal already invalidated by price movement or lifecycle state must be suppressed. The system must not execute trades or submit orders during recovery.

### Historical recurrence references

- Bruni et al. (2026), wavelet/time-scale similarity and Earth Mover's Distance for comparing crisis segments across different durations, tested on S&P 500, gold and crude oil: https://doi.org/10.1016/j.matcom.2025.08.022
- Recurrence measures and transitions in stock-market dynamics (2022), sliding-window recurrence analysis around the Global Financial Crisis and COVID-era transition: https://www.sciencedirect.com/science/article/pii/S0378437122007981
- Ang and Timmermann (2012), regime changes in financial markets and time-varying means, volatilities, autocorrelations and cross-covariances: https://doi.org/10.1146/annurev-financial-110311-101808
- Floros and Salvador (2014), calendar anomalies in cash and index futures vary by market state and volatility regime: https://doi.org/10.1016/j.econmod.2013.10.036
- Gresnigt, Kole and Franses (2016), cross-excitation/spillovers can improve out-of-sample crash-risk forecasts: https://doi.org/10.1002/for.2434

These references are literature priors only. They do not prove that a particular asset, calendar date or crisis analogue has predictive value in this project. They must be recorded with scope, limitations and evidence class in external reference DNA; instrument DNA requires independent project data and validation.
