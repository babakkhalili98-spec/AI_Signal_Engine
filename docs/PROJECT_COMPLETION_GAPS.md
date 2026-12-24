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
