# Structural portfolio and exhaustive family search

## Implemented research modules

- `RnD/structural_portfolio_simulator.py`: entry at the next candle open; structural levels derived only from candles through the signal candle; max stop distance 2%; minimum RR 1:1; no valid structure means rejected setup; stop-first on same-candle ambiguity; one open position per scope.
- PnL is gross and fee-excluded, consistent with the currently approved historical-candle protocol. The current benchmark uses 100% of equity as unleveraged spot notional per trade, compounds equity trade by trade, and starts at USD 100,000. It does not claim futures leverage performance.
- `RnD/exhaustive_combination_search.py`: lazy deterministic enumeration of every family-level combination with 4-8 main families and 2-3 helper families.
- `RnD/exhaustive_combo_runner.py`: evaluates one symbol/timeframe/direction scope, ranks only on validation after a train sample gate, reports OOS separately, and runs structural portfolio PnL for finalists.

## Search-space size

With 15 main families and 9 helper families:
- Main-family sets (sizes 4-8): 22,243.
- Helper-family sets (sizes 2-3): 120.
- Combined family-level sets per scope: 2,669,160.

The search is streamed and does not materialize all candidates in memory. It is exact at the family-set level. Event/parameter variants inside each family are aggregated as an OR-family event in this runner; this is not an exhaustive Cartesian search over every indicator parameter variant. Parameter-level screening remains a separate stage.

## BTC research orchestration

`RnD/download_btc_history.py` downloads Binance USD-M Futures 15m candles from official Binance Vision monthly/daily archives for 2024-01-01 inclusive through 2026-12-30 exclusive, verifies complete 15m timestamp coverage, and derives the other eight timeframes from the same futures source.

`RnD/btc_exhaustive_orchestrator.py` runs all 9 timeframes x BUY/SELL (18 scopes) sequentially. Each completed scope is written atomically to a separate compressed result file; `--resume` skips completed scopes. Each scope evaluates both 3- and 6-candle forward horizons and applies the structural portfolio simulator to finalists.

Example:

```powershell
python -m RnD.btc_exhaustive_orchestrator
```

The GitHub Actions workflow `btc-exhaustive-research.yml` automates data acquisition and all 18 scopes with a six-hour job limit, cache restoration, and artifact upload. The checkpoint granularity is one completed timeframe/direction scope, not an individual combination inside a running scope.

## Test status

The R&D integration workflow passed on commit `15a541ccd93869e8a71edd98cd67ada78beb49d3`. The BTC historical workflow first encountered HTTP 451 when using the Binance Futures REST endpoint; it has been changed to official Binance Vision Futures archives and a new workflow run is queued. Historical results must not be reported until that run completes and the output coverage manifest confirms all 18 scopes.
