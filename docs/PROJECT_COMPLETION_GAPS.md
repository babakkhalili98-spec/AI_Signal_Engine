# Project completion gap register

This is the working completion register for AI Signal Engine. It is intentionally evidence-based: a design document, provider class, or passing unit test is not proof of live market coverage or profitability.

## Operating decisions that must remain fixed until end-stage validation

- Keep the existing provisional 100-point score table and its current thresholds unchanged.
- Do not enable dynamic score weights, automated calibration, or model-driven score changes before the final backtest and out-of-sample review.
- Keep signal generation and research separate from order execution. No real or simulated order execution is part of this repository's deliverable.
- Keep 15m candles raw/diagnostic only; candidate signal timeframes begin at 30m.
- Do not promote a research hypothesis to production DNA based on correlation, a small sample, or in-sample performance alone.
- Keep historical backtests disabled until the final data and validation gates are met. The user and project owner must each review and run the final agreed test set.

## Current state and gaps

| Area | Confirmed in repository | Still missing / acceptance gate |
|---|---|---|
| Analysis and score | One canonical 100-point score validator; legacy duplicate scoring path is deprecated | End-to-end evidence audit for every score component; verify no hidden legacy score additions; freeze current weights until final testing |
| Risk and sizing | Structural stop, DNA-gated allocation, leverage and contract multiplier handling | Verify all supported asset contract specifications, quote-to-USD conversion and sizing against real provider metadata |
| R&D | Experiment manager, research database, hypothesis generation, outcome metrics and walk-forward components | Reproducible campaign manifests, complete data lineage, multiple-testing correction and independent OOS acceptance reports |
| DNA | Per-market/symbol/timeframe profiles and resolved-outcome ingestion bridge | Stronger admission/rejection lifecycle, evidence confidence and expiry/drift controls; production DNA must remain separate from exploratory findings |
| Cross-market research | Hypothesis catalogue and research document | Actual synchronized multi-market datasets and conditional lead/lag estimates; no permanent leader assumptions |
| Live data | Tabdeal, Binance Spot and Bybit Spot adapters are present in the application path | Forex, equity, index, commodity, metals and futures providers are not connected in the active runtime; provider entitlements, sessions and symbol maps must be validated |
| $1,000 reporting | Gross and proportional compounded-gross scenarios use recorded stop risk | Current outputs explicitly exclude commission, spread, slippage, funding, FX conversion and taxes; a complete net report requires instrument-specific fills, costs and conversions |
| Publication | Signal dispatcher and periodic scan loop exist; report cadence definitions exist | Durable schedule, idempotent delivery ledger, retry policy, delivery receipts, timezone handling and report job wiring |
| Shared client interface | Internal Python modules and data models exist | No versioned shared HTTP API or web/mobile/Windows clients are present; define stable read-only contracts before building clients |
| Backtesting | Research backtest components and a resumable execution plan exist | No accepted end-to-end historical test has been completed; validate data, costs, leakage controls and checkpoint recovery first |

## Completion sequence

### Gate 1 — Correctness and stable baseline
1. Keep the 100-point score table unchanged.
2. Remove all obsolete fixed account-risk defaults and constructor arguments.
3. Make the journal's gross and compounded-gross definitions consistent across calculations, reports and tests.
4. Keep missing sizing or missing currency conversion as unavailable, never as zero or guessed USD.
5. Require Linux and Windows test suites to pass before expanding runtime behavior.

### Gate 2 — R&D and DNA evidence lifecycle
1. Store every experiment's hypothesis, frozen parameters, data/source hashes, code commit, time range, market, symbol, timeframe and costs.
2. Separate exploratory findings, candidate DNA, validated DNA and retired/drifting DNA.
3. Track sample size, uncertainty, effect size, confidence intervals, out-of-sample results and multiple-testing adjustment.
4. Ingest only resolved, quality-approved observations into research DNA.
5. Production DNA may be promoted only through an explicit validation record; no automatic score-weight change.

### Gate 3 — Real multi-market data
1. Build provider adapters against one read-only normalized market-data contract.
2. Maintain per-provider symbol maps, exchange/broker, asset class, quote currency, contract multiplier, session/calendar, timezone, timestamp precision, data delay and licensing metadata.
3. Align observations on UTC event time; distinguish closed candles from forming candles; detect gaps, duplicates, stale quotes and source disagreement.
4. Connect and verify each asset class independently. A market is not "connected" because it appears in a catalogue.
5. Do not mix spot, CFD, futures or broker-specific instruments without explicit contract mapping.

### Gate 4 — Publication and reports
1. Persist scheduled jobs and delivery attempts.
2. Use deterministic report IDs and idempotency keys to prevent duplicate sends.
3. Retry transient failures with bounded backoff; retain permanent failures and receipts.
4. Use an explicit timezone and daylight-saving policy; store all event timestamps in UTC.
5. Wire weekly, biweekly, monthly, quarterly, semiannual and annual reports to the scheduler only after a delivery adapter is selected and authorized.

### Gate 5 — Shared API and clients
1. Keep one application/service layer as the source of truth.
2. Expose versioned, read-only endpoints for health, provider coverage, instruments, candles, analysis, signals, score evidence, risk summaries, research findings, DNA status and reports.
3. Use the same schemas for browser, Windows and mobile clients; clients must not reimplement scoring, risk or DNA logic.
4. Add authentication, role permissions, rate limits, audit logs, pagination and schema versioning before exposing the API outside the local machine.
5. The API is an internal software interface, not an exchange API key and not permission to place orders.

### Gate 6 — Final validation
1. Freeze data, code commit, score table, parameters and cost assumptions in a run manifest.
2. Run chronological walk-forward tests and an untouched out-of-sample segment; never shuffle time-series data.
3. Test every relevant market/timeframe/regime separately and publish uncertainty and sample counts.
4. Stress spread, commission, slippage, funding, delayed data, missing candles and event volatility.
5. The project performs its own final test suite; the user independently repeats the agreed test pack. Only then consider dynamic score calibration.

## Definition of done

A section is complete only when its implementation, tests, operational status, known limitations and acceptance evidence agree. "Planned", "catalogued", "documented" and "connected" are distinct statuses.


## Explicit future R&D work — not yet implemented or validated

The following are planned research and acceptance tasks. Recording them here does not mean they are implemented, tested, or approved for production.

### Historical/live correctness and anti-bias validation
- Add a dedicated look-ahead-bias test pack. Replay each historical decision using only information whose event/availability timestamp is at or before that decision; detect future candle access, centered windows, negative shifts, forward-filled future values, and leakage in feature/label construction.
- Add indicator stability/parity tests. For identical closed-candle inputs, compare historical batch calculations with incremental/live calculations; test warm-up periods, recursive indicators, candle revisions, missing bars, timeframe aggregation and restart/replay behavior. Forming candles must be treated explicitly and must not silently contaminate closed-candle signals.
- Add historical-to-observed-behavior reconciliation. Compare timestamped signals and subsequent market paths from chronological replay with the same engine's recorded live observations, explaining differences caused by data source, candle closure, latency, revisions, sessions, symbol mapping and code/config versions. Do not equate signal-outcome analysis with order fills.
- These checks must be implemented and pass before broad performance backtests are accepted. They are future work, not a claim about current capability.

### Instrument × timeframe research matrix (R&D first)
Run separate, reproducible research for every supported market, instrument and timeframe across FX pairs, crypto assets, equity indices, individual equities when coverage exists, energy, metals and other supported instruments. Never assume that a result transfers between instruments or venues.

For each exact instrument + venue/provider + timeframe, and separately for BUY and SELL, R&D must evaluate:
- suitable indicators, features, pattern families and combinations; incremental value and redundancy;
- minimum entry-score threshold and threshold stability across regimes;
- position capital allocation / margin usage as a fraction of available capital;
- leverage level and leverage sensitivity, including venue/instrument limits and contract multiplier;
- structural stop distance, resulting notional exposure and cash risk; distinguish margin allocation, leverage, notional and loss-at-stop;
- sample size, uncertainty, drawdown, expectancy, adverse/favourable excursion, regime/session/event dependence and data quality;
- out-of-sample and walk-forward performance, multiple-testing correction, and degradation/drift.

Keep BUY and SELL profiles distinct. Keep each symbol and timeframe distinct. Do not prescribe a universal allocation, leverage, indicator set or score threshold. Missing contract metadata or currency conversion means sizing is unavailable, not guessed.

### Dynamic scoring (research only until final approval)
- Preserve the existing production 100-point score table and thresholds unchanged during current development and initial testing.
- R&D may test alternative per-instrument/per-timeframe/per-direction score thresholds, feature sets and candidate weights in isolated, versioned experiments.
- Select tools and thresholds only from evidence with frozen data/code/config manifests, chronological validation, untouched OOS confirmation, uncertainty reporting and independent review.
- Dynamic scoring may be considered for production only at the final validation stage after the agreed test pack; no automatic transfer from R&D to production DNA or score weights.

### Market coverage clarification
- FX coverage is a planned integration/verification task for TradingView and Alpari; catalogue entries or chart visibility do not prove an authorized automated feed is connected.
- Metals and energy symbols may be available through more than one asset-class provider (including crypto-listed or FX/broker instruments). Treat each exact contract/ticker/provider as a separate instrument; do not infer coverage or equivalence from the asset label alone.
- Equity and index coverage remains to be mapped and verified separately.

### Validation-control implementation status (2026-12-24)

- Added `RnD/validation_controls.py` with reusable point-in-time prefix-invariance checks, batch-vs-incremental indicator parity checks, and stable-ID historical-replay vs observed-signal reconciliation.
- Added focused tests in `tests/test_validation_controls.py`, including adversarial future-shift detection, timestamp normalization to UTC, mismatched/missing signal IDs and duplicate-ID rejection.
- These are implemented reusable controls, not yet wired into every production feature builder, provider stream, or live signal path. Their passing unit tests do not establish that the full engine is free of look-ahead bias or that live feeds are connected.
- Before accepting historical performance claims, integrate the controls with the actual feature/indicator pipelines and persisted live-signal snapshots; run them against each supported symbol/provider/timeframe and closed-candle stream. Keep forming candles provisional and preserve source, availability timestamp, code/config version and signal ID.
- Broad backtests remain gated until this integration, data-quality/session checks, and chronological/OOS controls are demonstrated. No order placement or simulated order execution is introduced.
