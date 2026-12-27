# Binance USDT-M Futures — BTCUSDT preliminary baseline results
Date: 2026-12-27
Branch: research-diagnostic-first10
Status: PRELIMINARY BASELINE ONLY — NO QUALIFIED POSITIVE CANDIDATE

## Data
Source: Binance USDⓈ-M Futures klines.
Symbol: BTCUSDT.
Start: 2024-01-01 00:00 UTC.
Closed candles only.
- 1h: 26,198 closed candles; 2024-01-01 00:00 through 2026-12-27 13:00 UTC; 18 pages of 1,500 maximum (last page partial).
- 4h: 6,549 closed candles; 2024-01-01 00:00 through 2026-12-27 08:00 UTC; 5 pages.
- 1d: 1,091 closed candles; 2024-01-01 through 2026-12-26; 1 page.
The open daily candle and any still-forming interval were excluded.

## Preliminary test protocol
Chronological 60% Train / 20% Validation / 20% OOS.
Signal evaluated at candle close; entry assumed at next candle open; exit at close after 1, 3, 6, or 12 bars.
Net directional return estimate deducts 0.12 percentage points per completed round trip (illustrative 0.10% round-trip taker fee + 0.02% round-trip slippage). This is a fixed sensitivity assumption, not a verified fee tier or observed execution.
Funding payments, liquidation, leverage, maintenance margin, spread variation, market impact, and stop/target intrabar ordering are not modeled.
Indicators tested: EMA(10/30) cross, RSI(14) cross above 30 (BUY), RSI(14) cross below 70 (SELL).
This is an event-return screening test, not a complete leveraged futures strategy backtest.

## 1h results
### EMA(10/30) crossover
| Split | Horizon | N | Mean net % | Win rate |
|---|---:|---:|---:|---:|
| Train | 1 | 6,904 | -0.1099 | 36.6% |
| Train | 3 | 6,903 | -0.0883 | 42.9% |
| Train | 6 | 6,900 | -0.0520 | 46.1% |
| Train | 12 | 6,899 | -0.0070 | 49.1% |
| Validation | 1 | 2,307 | -0.1045 | 35.8% |
| Validation | 3 | 2,306 | -0.1192 | 41.8% |
| Validation | 6 | 2,305 | -0.1267 | 44.2% |
| Validation | 12 | 2,305 | -0.1367 | 45.7% |
| OOS | 1 | 2,206 | -0.1409 | 31.3% |
| OOS | 3 | 2,206 | -0.1579 | 38.0% |
| OOS | 6 | 2,206 | -0.1902 | 41.4% |
| OOS | 12 | 2,206 | -0.2097 | 44.6% |

### RSI(14) cross above 30 — BUY
| Split | Horizon | N | Mean net % | Win rate |
|---|---:|---:|---:|---:|
| Train | 1 | 224 | -0.1134 | 37.5% |
| Train | 3 | 224 | -0.0968 | 46.0% |
| Train | 6 | 223 | -0.0423 | 44.8% |
| Train | 12 | 223 | -0.1709 | 49.3% |
| Validation | 1 | 90 | -0.0927 | 34.4% |
| Validation | 3 | 89 | -0.1117 | 44.9% |
| Validation | 6 | 89 | -0.0830 | 42.7% |
| Validation | 12 | 89 | -0.0640 | 47.2% |
| OOS | 1 | 90 | -0.0924 | 42.2% |
| OOS | 3 | 90 | -0.2208 | 38.9% |
| OOS | 6 | 90 | -0.4143 | 38.9% |
| OOS | 12 | 90 | -0.3983 | 38.9% |

### RSI(14) cross below 70 — SELL
| Split | Horizon | N | Mean net % | Win rate |
|---|---:|---:|---:|---:|
| Train | 1 | 255 | -0.1558 | 32.9% |
| Train | 3 | 255 | -0.2254 | 38.4% |
| Train | 6 | 255 | -0.2797 | 39.2% |
| Train | 12 | 255 | -0.3173 | 41.2% |
| Validation | 1 | 73 | -0.0816 | 39.7% |
| Validation | 3 | 73 | -0.1441 | 43.8% |
| Validation | 6 | 73 | -0.0377 | 46.6% |
| Validation | 12 | 73 | -0.0723 | 46.6% |
| OOS | 1 | 64 | -0.0053 | 40.6% |
| OOS | 3 | 64 | +0.0653 | 54.7% |
| OOS | 6 | 64 | +0.3132 | 62.5% |
| OOS | 12 | 64 | +0.5813 | 62.5% |

Important: RSI cross-below-70 SELL is positive in OOS for horizons 3/6/12, but negative in both Train and Validation for every horizon. It fails the required consistency gate and is NOT promoted as a candidate. This is a useful diagnostic discrepancy, not an approved positive result.

## 4h and 1d checks
EMA(10/30) crossover was negative across every Validation and OOS horizon on both 4h and 1d.
- 4h EMA OOS mean net return: -0.2346%, -0.3355%, -0.3892%, -0.5756% for horizons 1/3/6/12 (N=573 each).
- 1d EMA OOS mean net return: -0.3203%, -1.1644%, -2.0684%, -3.5385% for horizons 1/3/6/12 (N=82 each).
RSI reversal events on 4h/1d were too sparse in OOS to support a positive claim (N=12–19 on 4h and N=2–4 on 1d in the shown directions/horizons).

## Conclusion
No indicator passes Train + Validation + OOS consistency in this preliminary BTC-only sample. The only positive OOS observation (RSI cross-below-70 SELL on 1h, horizons 3/6/12) is contradicted by Train and Validation and is rejected as a candidate. No positive result is being manufactured or promoted.

## Next controlled research step
1. Add independent indicator variants and simple regime filters on BTCUSDT 1h first, preserving the chronological split and fixing all selection on Train/Validation only.
2. Validate candidates on additional symbols and 4h/1d only after they pass BTC 1h screening.
3. Expand to the requested ten-symbol × nine-timeframe matrix only after the data adapter and execution model are reproducible.
4. Add funding-rate history and verified fee/slippage scenarios before any profitability statement.
5. Keep all findings in R&D; no DNA or operational changes without explicit approval.
