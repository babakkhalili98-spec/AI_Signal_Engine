# Crypto USD-M 20-symbol R&D queue

## Activation constraint

The repository default branch is currently `main`, while this queue and its reusable task workflow are intentionally kept on `development`. GitHub only exposes a `workflow_dispatch` workflow after its workflow file is present on the default branch. Therefore the queue is prepared and CI-checked on `development`, but it will not yet appear as a runnable workflow in the Actions tab. To preserve the rule that `main` must not be changed without approval, do not attempt to start it yet. Activation requires either approval for a minimal launcher workflow on `main` (which calls the task workflow on `development`) or an explicit decision to change the repository's default branch. No PAT secret is needed for the sequential job chain itself.

## Start the queue

1. Open the repository's **Actions** tab.
2. Select **Sequential 20-crypto USD-M R&D queue**.
3. Select branch **development** in the **Run workflow** selector.
4. Click **Run workflow**.

The queue first checks Binance USD-M USDT perpetual listings and the required Binance Vision 15m archives for every symbol-year segment. It then runs only segments with a trading perpetual contract and complete archive coverage.

## Execution order

The 20-symbol queue is symbol-major: BTC 2024/2025/2026, then ETH 2024/2025/2026, and so on through BCH. Each eligible symbol-year segment runs sequentially and has its own six-hour job limit. The full queue contains 60 jobs and can span multiple days; no single six-hour job is expected to run all 60 segments.

## Recovery and evidence

- Each annual task checkpoints completed timeframe/direction scopes in its manifest.
- The task restores symbol-and-year-specific cache state on retry and saves state after failure where GitHub permits the cleanup step to run.
- Each task uploads its candle data, manifest, and research outputs as an artifact (90-day retention).
- The initial audit is uploaded as a separate artifact. It lists unsupported contracts, missing archives, request errors, and every eligible/ineligible symbol-year.
- If one task fails, later tasks remain blocked to preserve strict sequence. Re-run the failed job and its dependent skipped jobs from the Actions run page; completed scopes are resumed from saved state when available.

## Scope and safety

- Data source: Binance USD-M Futures (USDT perpetual), not Binance Spot.
- Years: 2024, 2025, and 2026. The 2026 segment is capped at the exclusive UTC boundary 2027-01-01; before that date, only completed UTC days are included.
- Timeframes: 15m, 30m, 1h, 2h, 4h, 6h, 8h, 12h, and 1d; both BUY and SELL.
- This is research/backtesting only. It does not place orders or execute trades.
- The queue pins all jobs to the same commit SHA and requires no PAT secret or workflow-dispatch token.
