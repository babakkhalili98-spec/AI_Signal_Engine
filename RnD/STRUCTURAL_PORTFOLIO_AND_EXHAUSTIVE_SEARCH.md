# Structural portfolio and exhaustive family search

## Implemented research modules

- `RnD/structural_portfolio_simulator.py`: entry at the next candle open; structural levels derived only from candles through the signal candle; max stop distance 2%; minimum RR 1:1; no valid structure means rejected setup; stop-first on same-candle ambiguity; one open position per scope.
- PnL is gross and fee-excluded, consistent with the currently approved historical-candle protocol. The current benchmark uses 100% of equity as unleveraged spot notional per trade, compounds equity trade by trade, and starts at USD 100,000. It does not claim futures leverage performance.
- `RnD/exhaustive_combination_search.py`: lazy deterministic enumeration of every family-level combination with 4-8 main families and 0-5 helper families.
- `RnD/exhaustive_combo_runner.py`: evaluates one symbol/timeframe/direction scope, ranks only on validation after a train sample gate, reports OOS separately, and runs structural portfolio PnL for finalists.

## Search-space size

With 15 main families and 9 helper families:
- Main-family sets (sizes 4-8): 22,243.
- Helper-family sets (sizes 0-5): 382.
- Combined family-level sets per scope: 8,496,826.

The search is streamed and does not materialize all candidates in memory. It is exact at the family-set level. Event/parameter variants inside each family are aggregated as an OR-family event in this runner; this is not an exhaustive Cartesian search over every indicator parameter variant. Parameter-level screening remains a separate stage.

## BTC command (do not launch without user approval)

Run one scope at a time, for example:

```powershell
python -m RnD.exhaustive_combo_runner --symbol BTCUSDT --timeframe 1h --direction BUY
```

Repeat for each requested timeframe and direction after confirming data coverage. Historical archive currently describes a 2024-01-01 through 2026-12-24 source range; verify actual BTC coverage/gaps per timeframe before treating it as a complete three-year sample.

## Test status

GitHub Actions workflow includes compile and pytest steps for these modules. A GitHub commit is not evidence that CI ran. As of the latest repository check, no workflow run or commit status was returned for the latest development commit. Run the workflow manually from GitHub Actions if it does not start on push.
