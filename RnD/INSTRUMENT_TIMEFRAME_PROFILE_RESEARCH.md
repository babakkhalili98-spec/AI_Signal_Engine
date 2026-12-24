# Instrument- and timeframe-specific R&D research plan

## Status and scope

**Status: PLANNED — NOT YET IMPLEMENTED OR VALIDATED.** This document defines research work for the R&D layer. It does not authorize live execution, simulated order execution, production DNA promotion, or changes to the production score table.

The research universe covers every instrument actually supported by validated data: FX pairs, crypto assets, equity indices, individual equities when data coverage is established, energy, metals and other supported markets. A label such as gold, oil or crypto is not a sufficient instrument identity. Record the exact canonical ticker, venue/provider, instrument type (spot/CFD/future/etc.), quote currency, contract multiplier, session/calendar and data lineage.

## Experimental unit

The minimum independent profile key is market/asset class, canonical instrument and venue/provider, timeframe (30m and higher for candidate signal research; 15m remains raw/diagnostic only), direction (BUY and SELL separately), strategy/feature/indicator set and version, plus regime, session and event context.

Do not pool different symbols, venues, timeframes or BUY/SELL observations without an explicit hierarchical model and a documented pooling test.

## Questions R&D must answer for each profile

1. Which indicators, price/volume features, structure patterns and combinations add repeatable predictive information? Which are redundant or unstable?
2. What is the minimum entry-score threshold that survives chronological validation and untouched out-of-sample testing? How sensitive is it to regime and sample period?
3. What capital allocation / margin usage is supportable? Evaluate it as a fraction of available capital, separately from notional exposure and cash loss at the structural stop.
4. What leverage range is supportable for this exact instrument and venue? Evaluate leverage sensitivity, liquidation/margin constraints, contract multiplier and quote-currency conversion. Do not assume one leverage fits all assets.
5. How do structural stop distance, notional exposure, margin requirement and loss-at-stop interact? Report each separately; never confuse margin used with capital at risk.
6. Are BUY and SELL behavior materially different? If so, preserve separate profiles and thresholds.
7. Does the profile remain stable across sessions, volatility/trend regimes, event windows and data providers? Where does it fail or weaken?

## Mandatory experiment controls

Every experiment must freeze and record hypothesis, parameters, indicator definitions, symbol mapping, provider, timeframe, direction, date range, data hash, code commit, configuration version, event-time/availability-time policy, contract metadata, currency conversion, and cost assumptions. Record all tried variants and the multiple-testing family.

Report observation count and effective sample size, expectancy, profit factor, drawdown, realized R distribution, MAE/MFE, confidence intervals, missingness, source conflicts and timestamp quality. Include chronological walk-forward folds, an untouched OOS segment and multiple-testing adjustment. An inconclusive result remains inconclusive; do not force a winner.

## Correctness test packs required before accepted historical performance claims

### Look-ahead bias

Replay decisions point-in-time. At each decision timestamp, the feature pipeline may consume only data whose event time and availability time are no later than that timestamp. Test future candle access, negative shifts, centered rolling windows, future-dependent normalization, label leakage, inappropriate forward-fill, and train/test contamination. Include adversarial fixtures where future values are changed; past features and decisions must remain unchanged.

### Indicator historical/live parity and stability

For the same sequence of closed candles, compare batch historical calculations with incremental live calculations at every step. Cover warm-up, recursive indicators, missing/duplicate bars, revised candles, restart/replay, timeframe aggregation and session boundaries. Define explicitly whether a forming candle is excluded or separately provisional. A closed-candle historical value must match the value produced when that candle closed in live processing, within declared numeric tolerance.

### Historical-to-observed reconciliation

Persist signal timestamp, signal ID, code/config version, source, candle state and feature snapshot. Compare chronological replay with observed live signals and subsequent price paths. Attribute discrepancies to source differences, latency, candle revisions, session/timezone, symbol/contract mapping, missing data or implementation changes. This is signal/outcome reconciliation, not order-fill simulation.

## Path from R&D to DNA

1. R&D discovers a candidate indicator, pattern, threshold or sizing relationship.
2. It remains RESEARCH_ONLY while samples and quality checks accumulate.
3. Candidate profiles are evaluated separately by instrument, timeframe and direction.
4. Walk-forward and untouched OOS tests assess robustness; statistical uncertainty and multiple-testing are reported.
5. Only explicitly reviewed and approved, precisely scoped findings can be promoted to validated/production DNA.
6. Production DNA records strength, scope, last validation and degradation/expiry state. New contradictory evidence can mark it weakening/degraded; it must not be silently erased.

R&D may study alternative score thresholds and candidate weight sets, but the existing production 100-point table remains frozen until the final agreed validation and independent review. No automatic score-weight change is allowed.

## Risk and sizing research boundaries

Capital allocation, margin usage, leverage, notional exposure, structural stop distance and loss-at-stop are distinct quantities and must be reported separately. Use verified venue contract specifications and valid quote-to-account-currency conversion. If metadata is absent, mark the relevant calculation unavailable. Do not infer a recommended leverage or capital percentage from a small historical sample. No order placement or simulated order execution is in scope.

## Acceptance criteria

A profile is not accepted because it has the highest in-sample return. It must pass data-quality, anti-bias, indicator-parity, walk-forward and untouched OOS checks; disclose uncertainty, sample size and failure regimes; and have reproducible manifests. Results remain research evidence until explicit DNA approval.