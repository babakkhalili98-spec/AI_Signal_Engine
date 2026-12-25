# Multi-Asset Research, DNA, and Dynamic Scoring Architecture

Status: implementation contract and delivery sequence. This document does not claim that the pipeline is already active.

## 1. Objectives

Build a market-agnostic research pipeline that can expand beyond the initial 100 Binance Spot crypto symbols to Forex, indices, metals, energy (including crude oil and natural gas), and additional instruments without redesigning the research core.

The canonical research unit is:

`market / asset_class / venue / symbol / timeframe / direction / regime / tool / parameter_set / evaluation_horizon`

Every observation and result must preserve these dimensions where applicable. Do not mix samples from different assets, timeframes, directions, regimes, venues, or parameter sets unless a separately identified pooled experiment explicitly tests that hypothesis.

## 2. Data foundation — first priority

- Keep one canonical OHLCV schema and UTC timestamps, independent of source provider.
- Keep raw source data immutable and retain source/provider, retrieval time, timezone, symbol mapping, adjustment/roll methodology, and quality metadata.
- Expose one logical canonical archive through `RnD.canonical_candle_reader.CanonicalCandleReader`. The immutable historical base and date-partitioned live deltas may remain in two physical subdirectories for efficient incremental writes, but no consumer may read them independently. `CANONICAL_DATA_CATALOG.json` is the discovery index for both layers. The reader merges them by timestamp, deduplicates identical overlaps, and rejects conflicting duplicates.
- A dataset is research-ready only after completeness, monotonic timestamps, duplicate, OHLCV consistency, interval alignment, and gap checks pass.
- Do not silently forward-fill missing market candles. Market calendars and sessions must be instrument-class aware (e.g. 24/7 crypto versus FX sessions and exchange-traded instruments).
- The current Binance 100-symbol archive is the first adapter, not the permanent universe definition. Future providers must implement the same adapter contract.
- Higher timeframes must be derived only from complete source intervals. The current 15m source and 30m/1h/2h/4h/6h/8h/12h/1d outputs remain the initial crypto implementation.

## 3. Research execution

R&D consumes only validated, closed candles. It must run incrementally after new data arrives and support resumable full-history campaigns.

Research dimensions:
- Each indicator and tool independently, then explicitly registered combinations.
- Parameter grids and bounded optimization ranges with versioned definitions.
- BUY/LONG and SELL/SHORT evaluated separately.
- Each timeframe and asset independently.
- Market regimes and volatility/liquidity/session contexts.
- Multiple forward horizons; report distributions, not only a single aggregate score.

Initial tool families to cover:
- Trend and moving-average tools (EMA/SMA and crossover/gradient variants).
- Momentum (RSI, MACD, stochastic and related oscillators).
- Volatility (ATR, Bollinger/Keltner and realized volatility).
- Volume/flow (volume ratios, OBV and available venue-specific flow measures).
- Price structure (swing highs/lows, support/resistance, pivots, breakouts and false breakouts).
- Candlestick and recurring price patterns.
- Market structure and regime classification.

The parameter optimizer must not select settings on the same observations used for final claims. Use chronological train/validation/untouched-OOS partitions, walk-forward tests, minimum sample rules, and stability checks. Record all tried configurations to make selection bias auditable. Never describe a parameter set as "best" solely because it maximizes in-sample return or hit rate.

This is candle/forecast research, not order execution or simulated trading. No live or paper orders are permitted.

## 4. DNA evidence model

DNA is an evidence store, not a source of invented rules. It receives only completed, quality-gated research results and resolved observations with provenance.

Required DNA scopes:
- Asset × timeframe × direction.
- Indicator/tool × parameter set within that scope.
- Regime/session/liquidity context where supported by sample size.
- Cross-asset relationship and lead/lag hypothesis, with source and target assets, lag window, regime, and stability period.

Every DNA record must include:
- Sample count and date coverage.
- Data-quality status and source provenance.
- Train/validation/OOS metrics separately.
- Effect size and uncertainty/stability measures.
- Parameter version and experiment identifier.
- Confidence state; insufficient evidence must remain explicitly insufficient.
- Last observation and expiry/revalidation policy.

Do not merge research-only evidence into production DNA unless the explicit out-of-sample approval gate passes. Avoid double-counting correlated indicators as independent evidence.

## 5. Dynamic score integration

Dynamic DNA evidence may first operate in a shadow/research score alongside the current production score. The shadow score must expose its components and reason codes and must not silently change production signal ranking or thresholds.

A production integration gate requires:
1. Untouched OOS evidence across more than one chronological window.
2. Sufficient samples for the exact asset/timeframe/direction scope.
3. Robustness across regimes and nearby parameter values.
4. Comparison against the current baseline and simple benchmarks.
5. No look-ahead, leakage, survivorship, or timestamp alignment defects.
6. Reproducible results and explicit versioned approval.

When evidence is absent or stale, the DNA contribution is neutral/disabled, never guessed. Keep the existing technical score ownership and do not add a second legacy score model.

## 6. Cross-market and macro research

Create a separate relationship-research layer for:
- Within-family crypto leadership/followership.
- Forex pair and currency-factor relationships.
- Crypto ↔ FX, crypto ↔ indices, FX ↔ indices, commodities ↔ currencies, metals/energy ↔ indices and other registered cross-market pairs.
- Directional agreement, inverse relationship, divergence, lead/lag, regime dependence, and relationship decay.
- Macro event and policy variables, including central-bank decisions, policy rates, inflation, employment, yields, liquidity and scheduled announcements.

Cross-market studies must align timestamps to actual market sessions and publication/availability times. Macro observations must use point-in-time release timestamps and, where relevant, vintage data; never backdate revised economic data. Correlation alone does not establish leadership or causation. Require rolling stability, lag significance checks, multiple-testing controls, and out-of-sample confirmation.

## 7. Extensible data-provider contract

Each future market adapter must declare:
- Market and asset class.
- Provider/venue and canonical symbol mapping.
- Trading calendar/session and timezone.
- Supported intervals and source granularity.
- Historical coverage and live update method.
- Corporate-action, contract-roll, or adjustment policy where applicable.
- Quality/completeness checks and provenance fields.

The research engine must not contain Binance-specific assumptions. Binance is an adapter; Forex, indices, metals, and energy are additional adapters.

## 8. Delivery sequence and acceptance gates

### Phase A — archive completion and canonical reader
- Verify all 100 current crypto symbols and all eight derived timeframes.
- Verify scheduled 15m synchronization actually runs, not merely that a cron declaration exists.
- Implement and test a reader that merges base plus live deltas without gaps or duplicate timestamps.
- Produce per-symbol/per-timeframe freshness and quality coverage reports.
- Acceptance: every expected current dataset is readable through one canonical interface, with explicit exceptions and no silent gaps; the catalog identifies base and live storage paths and their per-timeframe file counts.

### Phase B — R&D candle ingestion and baseline experiments
- Feed canonical validated candles into R&D.
- Run a small, reproducible baseline indicator/tool campaign on a pilot subset, then scale to the full universe.
- Persist resumable experiment manifests and results; do not rewrite raw archives.
- Acceptance: reproducible per-asset/per-timeframe results, tests for no-lookahead and data alignment, measurable campaign coverage, detailed human-readable review candidates, and per-finding owner approval before any research-DNA import.

### Phase C — parameter research and tool coverage
- Add versioned indicator/tool registry and parameter search spaces.
- Evaluate directions, regimes, and horizons independently.
- Add walk-forward and untouched-OOS selection gates.
- Acceptance: complete trial ledger and no parameter promotion from in-sample-only results.

### Phase D — DNA evidence ingestion
- Convert only validated experiment outcomes into scoped research DNA.
- Add provenance, confidence, sample thresholds, staleness and versioning.
- Acceptance: each DNA fact traces to experiment IDs and OOS evidence.

### Phase E — dynamic scoring
- Connect research DNA to a shadow score first.
- Add diagnostics for contribution, missing evidence, stale evidence, and scope mismatch.
- Promote only after the production gate in section 5.
- Acceptance: existing score behavior remains unchanged until approval; shadow scoring is independently tested.

### Phase F — cross-market and macro research
- Add market adapters and point-in-time macro data.
- Run lead/lag, co-movement, inverse relationship and divergence studies with session alignment and multiple-testing controls.
- Acceptance: relationships are stable out of sample and represented as hypotheses with evidence, not hard-coded trading rules.

## 9. Operational constraints

- All repository work targets the `development` branch only.
- Heavy historical research runs on GitHub Actions or another suitable compute runner, not the user's low-resource laptop.
- Persist experiment outputs and manifests in durable storage; GitHub-hosted runner local files are ephemeral.
- Never put credentials or API keys in the repository or logs.
- No live or simulated trade orders.
- The messaging bot remains read-only and must not calculate trading outcomes itself.
