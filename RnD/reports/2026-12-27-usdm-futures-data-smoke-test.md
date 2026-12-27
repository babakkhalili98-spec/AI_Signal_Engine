# Binance USDT-M Futures R&D — data smoke test
Date: 2026-12-27
Branch: research-diagnostic-first10
Status: DATA ACCESS VERIFIED; STRATEGY BACKTEST NOT YET RUN

## Scope
- Market: Binance USDⓈ-M perpetual futures
- Symbol checked: BTCUSDT
- Requested history start: 2024-01-01 00:00:00 UTC
- Endpoint: Binance USDⓈ-M klines via the connected Binance data source
- Intervals checked: 1h and 1d
- No orders, simulated live positions, DNA edits, or production changes.

## Observed candle coverage
| Symbol | Interval | Rows returned | First open (UTC) | Last returned open (UTC) |
|---|---:|---:|---|---|
| BTCUSDT | 1d | 1,092 | 2024-01-01 00:00 | 2026-12-27 00:00 |
| BTCUSDT | 1h | 26,199 | 2024-01-01 00:00 | 2026-12-27 14:00 |

Pagination completed without a non-advancing cursor. At the retrieval time (2026-12-27 14:00 UTC), the 2026-12-27 daily candle and the 14:00 hourly candle were still forming and must be excluded from closed-candle backtests. The last completed daily candle opened 2026-12-26 00:00 UTC; the last completed hourly candle opened 2026-12-27 13:00 UTC.

## Critical pipeline audit
The existing `RnD/pair_indicator_screen.py` and `RnD/multi_stage_indicator_screen.py` instantiate `CanonicalCandleReader` with `provider="BINANCE_SPOT"` and the default root `data/historical/binance_vision_100_all`. They therefore cannot be treated as a Futures backtest. The current stage-2 pair sort key also uses validation median return, despite nearby comments and summary text saying intermediate screening/ranking is Train-only. This is a selection-protocol defect that must be corrected before any candidate ranking.

## Decision
Do not reuse Spot artifacts as Futures results. Build an isolated USDⓈ-M Futures data adapter and dataset namespace, verify continuous coverage per symbol/interval from each contract's actual first available candle, and record listing gaps separately. Exclude open candles. Before ranking candidates, correct and unit-test the stage-2 selection leak.

## Required next checks before performance claims
1. Fetch/validate the ten-symbol universe across all requested intervals from 2024-01-01, recording actual first/last closed candle and missing months.
2. Add realistic taker/maker fee assumptions, slippage sensitivity, and funding-rate treatment; candle close-to-close labels alone are not net trading PnL.
3. Run the predeclared Train → Validation → untouched OOS protocol, with minimum sample counts and duplicate canonicalization.
4. Publish only candidates that pass Validation and then report OOS once; no DNA transfer without explicit user approval.

## Integrity statement
This file records a successful BTCUSDT data-access smoke test and a code audit only. It does not claim profitable indicators, valid trading signals, or a completed Futures strategy backtest.
