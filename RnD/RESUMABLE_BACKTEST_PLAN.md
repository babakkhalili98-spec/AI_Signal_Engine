# Resumable Historical Backtest — Implementation Plan

## Status
Prepared for implementation; **not scheduled or executed yet**. This document defines the required behavior before any historical backtest is launched.

## Required behavior
- Backtest is signal-analysis only. It must never create, submit, modify, or cancel exchange orders.
- Stop-loss is structural and may be tighter than 2%; the maximum entry-to-stop distance is 2%. Candidates requiring a wider stop are rejected, never force-fitted.
- Net results include entry and exit fees, bid/ask spread, slippage, and (where applicable) funding costs.
- Persist progress locally after each completed work unit (symbol/timeframe/date chunk), not only at the end.
- On restart, load the same run manifest and continue from the last committed checkpoint. Never repeat a completed chunk or silently skip an incomplete one.
- When offline, pause data-dependent work without losing progress. Resume automatically on the next application start once connectivity and providers are available.
- Use atomic checkpoint writes (temporary file + replace) and a SQLite run ledger with unique chunk keys to prevent duplicate work.
- Preserve raw downloaded candles locally with source, symbol, timeframe, date range, retrieval time, and content hash. Validate ordering, uniqueness, gaps, and candle closure before analysis.
- Store configuration, code version/commit, fee assumptions, slippage assumptions, data-source identity, and random seeds in an immutable run manifest.
- A changed configuration or data hash creates a new run; it must not overwrite an existing run's results.
- Support graceful pause/shutdown and recover safely after power loss. A partially written chunk is rerun; only transactionally committed chunks count as complete.

## Proposed components
1. `BacktestRunManager`: create/load runs, validate manifests, list resumable runs, pause/resume/cancel.
2. `HistoricalDataStore`: local candle cache and integrity metadata; read-only market-data providers for missing ranges.
3. `BacktestScheduler`: deterministic chunk queue across symbols, timeframes, and date ranges; bounded concurrency and provider rate limits.
4. `CheckpointStore`: SQLite tables for runs, chunks, checkpoints, and errors; atomic commit per chunk.
5. `BacktestWorker`: run the existing signal pipeline against historical candles without live exchange clients or message dispatch.
6. `CostModel`: maker/taker fees, spread, slippage, and funding; report gross and net results separately.
7. `ValidationPipeline`: chronological train/validation/test splits, walk-forward evaluation, and untouched out-of-sample evaluation.

## Resume lifecycle
`load manifest -> verify data/config/code fingerprints -> find first incomplete chunk -> check connectivity -> fetch/cache missing data -> validate -> backtest -> atomically persist chunk results + checkpoint -> repeat`.

If connectivity fails, pause and retain the last committed checkpoint. On the next launch, revalidate the run and continue. No background internet monitoring is assumed while the computer is off.

## Required tests before first real run
- Restart after a completed chunk resumes at the next chunk.
- Simulated power loss during a chunk reruns only that chunk.
- Offline startup preserves state and resumes after connectivity returns.
- Duplicate chunk execution is rejected by a unique database constraint.
- Manifest/config/data changes cannot mix results from different runs.
- Fees, spread, slippage, and funding reduce net P&L correctly.
- Stop distance above 2% is rejected; distances below or equal to 2% remain eligible.
- No exchange execution or messenger components are instantiated.

## Rollout
Implement and test the persistence layer first, then scheduler and worker, then cost model and walk-forward/OOS reporting. Keep all backtests opt-in and disabled by default until the user explicitly starts one.
