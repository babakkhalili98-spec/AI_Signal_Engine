# Binance USD-M Top-100 Indicator Combination Research Plan

Status: PREPARED — NOT YET EXECUTED
Branch: `research-diagnostic-first10`
Data source: Binance USD-M Futures public historical klines
Research only. No production/DNA changes, no exchange credentials, and no orders.

## 1. Scope

- Universe: the pinned 100-symbol list in `RnD/config/usdm_top100_symbols.json`.
- Market: USD-M USDT-margined perpetual futures.
- Timeframes: 15m, 30m, 1h, 2h, 4h, 6h, 8h, 12h, 1d.
- Directions: BUY and SELL tested independently.
- Independent scopes: 100 × 9 × 2 = 1,800.
- Expected base datasets: 100 × 9 = 900.
- Date range: 2024-01-01 through the latest fully closed candle available at download time.
- All results remain R&D-only.

## 2. Core tool families

The initial registry contains exactly the requested families; each must have a documented, deterministic, causal definition before it is eligible for testing:

1. Market Trend
2. Pivot Points
3. RSI
4. Awesome Oscillator (AO)
5. Ichimoku
6. Support & Resistance
7. Fibonacci Retracement
8. Fibonacci Fan
9. Smart Money Concepts (SMC)
10. Market Structure
11. Classic Chart Patterns
12. Harmonic Patterns
13. Pullback
14. Candlestick Patterns

No vague visual/manual labels are allowed. Pattern families must specify pivot confirmation, tolerances, minimum/maximum bar distances, invalidation, and signal timestamp. A pattern is unavailable until its rule is coded and tested for look-ahead bias. Fibonacci Retracement/Fan may use only these levels: 23.6, 38.2, 50, 61.8, 78.6, 88.8, 100, 127.2, 144, 161.8.

## 3. Helper filters — separate experiment axis

Helper filters are not core tools and must never be silently counted as another core indicator:
- Volume / relative-volume conditions
- ATR or normalized volatility regimes
- ADX trend-strength regime
- Other filters only after being separately specified and approved for this research plan

For each candidate, record:
A) core-only result;
B) each helper applied individually to that same core candidate;
C) combinations of helpers only in a separate, bounded experiment.
This makes the incremental contribution of each helper measurable.

## 4. Staged research sequence

### Phase 0 — data gate
Before any indicator calculation:
- Require all expected symbol/timeframe files and a manifest.
- Check file count, row count, schema, timestamp ordering, duplicates, OHLC validity, finite values, closed-candle cutoff, and interval continuity.
- Produce a per-scope status: READY, MISSING, GAP, INVALID, or INSUFFICIENT_HISTORY.
- Never silently fill missing candles or fabricate prices.
- A symbol listed after 2024-01-01 may legitimately have a later first candle; record its actual coverage.

### Phase A — standalone core-family screening
For every eligible symbol × timeframe × direction:
1. Run a predeclared baseline for each of the 14 core families.
2. Save every tested parameter set and every result, including negative and rejected results.
3. Change one parameter at a time while all others remain fixed.
4. Then test controlled two-parameter combinations; only proceed to three-parameter combinations where justified.
5. Do not use OOS to select parameters.
6. Keep helper-filter experiments separate from the core-only leaderboard.

Standalone event screening must be causal. The signal is known at candle close; entry is the next candle open. If an event-return horizon is used, specify it in candles and report all predeclared horizons consistently. Do not use close-to-future-close returns as a substitute for next-open execution.

### Phase B — bounded multi-tool combinations
Run only after Phase A is complete for the relevant scope.
- Combine 2, 3, 4, 5, 6, 7, and 8 distinct core families.
- Never combine different symbols, timeframes, or directions in one candidate.
- Only use each scope's own Phase-A shortlist; no cross-scope seed borrowing.
- Require distinct families, canonical sorted IDs, and deduplicate permutations.
- Use a bounded beam/forward-selection process, not an unrestricted Cartesian product.
- At every depth, retain both promising and diverse candidates so a narrow early ranking does not eliminate useful families.
- Record the beam width, evaluation budget, candidates omitted, and pruning reason.
- Test strict conjunction and score-based aggregation as separate model classes. For score aggregation, normalize component scores to 0–100, store each weight, and require weights to sum to 100.
- Evaluate core-only combinations first. Apply helper filters in separately labeled branches afterwards.

### Phase C — trade-level replay of shortlisted candidates
Only candidates selected using train/validation evidence enter this phase.
- Compute signal from information available at candle close.
- Enter at the next candle open.
- One position at a time per independent scope; no overlapping positions in the initial benchmark.
- Define stop/target from entry-time information only. Use a documented ATR-based benchmark unless a tested structural rule is explicitly defined.
- If both stop and target are touched in one OHLC candle and intrabar order is unknown, use conservative stop-first accounting and flag ambiguity.
- Report gross PnL and label it FEE-EXCLUDED, consistent with the current research instruction. Do not imply that gross results are deployable net returns.
- Do not assume leverage. Funding, liquidation, spread, market impact, and realistic fee-tier modelling are outside this first comparison unless added as a separately specified extension.

## 5. Chronological validation and anti-overfitting

- Chronological split per dataset: first 60% train, next 20% validation, final 20% untouched OOS.
- Apply purge/embargo around split boundaries at least as long as the maximum forward outcome horizon used by that experiment.
- Train is for initial fitting/screening; validation is for candidate selection and ranking.
- OOS is opened once for final reporting only. It must not change parameters, weights, thresholds, beam seeds, or candidate selection.
- All candidate variants, including failed and insufficient-sample variants, remain archived.
- Minimum event counts and uncertainty requirements must be fixed before the run. A thin sample cannot be called a winner.
- Report median and mean outcome, hit rate, sample size, dispersion/uncertainty, profit factor where applicable, drawdown, and sensitivity across time periods.
- A positive OOS result alone is not sufficient. Prefer repeatability across train/validation/OOS, stability across subperiods, and breadth across assets. Report scope-specific winners; do not force one global winner.

## 6. Required outputs

Machine-readable files, partitioned by symbol/timeframe/direction:
- data-quality report and immutable dataset manifest
- standalone parameter results
- helper-filter incremental results
- combination search trace (including pruned candidates and budget)
- shortlisted candidate definitions with exact parameters/weights/thresholds
- trade replay ledger and metrics
- final OOS report
- explicit NO_ELIGIBLE_CANDIDATE / INSUFFICIENT_DATA / ERROR outcomes

Human-readable reports:
- best validated candidates per symbol/timeframe/direction
- poor-performing candidates and failed scopes
- aggregate comparison by family and combination size
- helper-filter contribution table
- robustness and limitations report

## 7. Candidate selection criteria

Do not rank by raw return alone. Use a predeclared validation ranking that considers:
- sufficient event/trade count;
- median outcome and mean outcome;
- hit rate and profit factor;
- drawdown and loss-tail behaviour;
- stability across chronological subperiods;
- sensitivity to nearby parameter values;
- consistency between train and validation;
- diversity across market regimes.

Keep the exact metric values visible; do not hide losing scopes. A candidate that fails any hard gate is rejected regardless of its composite rank.

## 8. Execution controls

- Heavy download and computation run on GitHub Actions runners, not the user's laptop.
- The research workflow is manually dispatched only after the download artifact passes Phase 0.
- Use resumable, scope-partitioned jobs and persist intermediate artifacts so a failed runner does not require restarting all 1,800 scopes.
- Limit parallelism to avoid exhausting runner storage, memory, or artifact quotas.
- The workflow must never write to production strategy files or operational DNA.
- Findings are presented to the user through a research report/Bot Bale review. No finding is transferred into operational DNA without explicit user approval.

## 9. Current status and next gate

The downloader is configured for 100 symbols × 9 timeframes (900 datasets), but its latest observed GitHub Actions run was still in progress when this plan was prepared. This plan is not evidence that data download or any backtest has completed.

Next steps:
1. Confirm downloader completion and retrieve its artifact.
2. Run Phase 0 against the artifact and publish the data-quality manifest.
3. Implement and test the causal indicator registry and standalone Phase A runner.
4. Only after Phase A outputs are complete, enable bounded Phase B combination search.
5. Only after candidate definitions are frozen, run Phase C replay and open the OOS results.

No production/DNA transfer is authorized by this document.
