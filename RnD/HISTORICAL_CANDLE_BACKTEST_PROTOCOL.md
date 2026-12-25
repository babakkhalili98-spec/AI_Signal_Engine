# Historical Candle Portfolio Backtest — Research Protocol (v1)

Status: APPROVED FOR RESEARCH IMPLEMENTATION
Branch: development only
Mode: historical candle replay; simulated positions only; no exchange orders.

## Scope
- Universe: the canonical 100-symbol Binance Spot archive.
- Timeframes: 15m, 30m, 1h, 2h, 4h, 6h, 8h, 12h, 1d.
- Directions: BUY and SELL evaluated independently (1,800 symbol/timeframe/direction scopes).
- Initial equity: USD 100,000 per independent scope.
- Candidate combinations: predeclared combinations of 5–10 available tools where data/implementation supports them. Each tool's contribution, parameters, weight, total composite score, and scope-specific acceptance threshold must be recorded.
- Research outputs must remain isolated from operational scoring, production DNA, and live signal generation.

## Execution and accounting requirements
1. A signal is computed only from candles available at the signal timestamp. Entry is at the next candle open, not the signal candle close.
2. One position at a time per independent scope for the initial benchmark; no overlapping positions. This constraint must be explicit in every report.
3. Position sizing is equity-risk based and parameterized. Default benchmark risk is 1% of current equity per trade; leverage is not assumed. Any leverage experiment must be a separate research variant with liquidation modelling and explicit assumptions.
4. Stop/target distances must be determined using only information available at entry. The first implementation must clearly identify its SL/TP model; ATR-based levels are a benchmark, not a claim of structural support/resistance.
5. If stop and target are both touched within one OHLC candle and intrabar order is unknown, apply the conservative stop-first rule and count the event as intrabar-ambiguous.
6. Include entry and exit fees, slippage on both sides, funding only if applicable and sourced. Report gross profit, gross loss, compounded gross profit/loss, costs, net PnL, final equity, max drawdown, profit factor, trades, wins/losses/breakeven, win rate, and ambiguous events.
7. Chronological train/validation/OOS partitions with purge/embargo must be maintained. Thresholds, weights, and combinations are selected on train/validation only; OOS is held out for final evaluation. Do not rank solely by OOS mean return.
8. Report sample size and uncertainty. Thin samples, parameter instability, extreme-outlier dependence, and unresolved candle gaps must disqualify a candidate from strong-finding status.
9. Keep full machine-readable reports in R&D archive. The user-facing summary must be rendered directly in chat as tables; no download link is required.

## Interpretation and limitations
This is a historical simulation on archived OHLCV candles, not live/paper trading. OHLC candles do not reveal the exact intrabar price path; stop-first handling is conservative but does not remove all execution-model error. Spot archive results do not imply derivatives funding, leverage, or liquidation performance.

## Safety and change control
- No real orders, exchange credentials, paper trading, or live execution.
- No changes to production score weights, thresholds, score engine, or operational DNA.
- Research DNA remains approval-gated and research-only.
- Only development branch may be modified for this work.


## User-confirmed execution details (2026-12-26)
- Use the existing canonical candle archive only; do not generate synthetic candles or substitute invented prices.
- Exactly 18 independent scope slots per asset: nine canonical timeframes multiplied by BUY and SELL. Parameter variants are nested experiments within each slot, not extra scopes.
- Run standalone indicator/strategy parameter sweeps first, then multi-indicator composite-score experiments in the same asset/timeframe/direction scope.
- Composite score is normalized to 0–100; component weights sum to 100. Thresholds and weights are research candidates only.
- Exclude commissions/fees and slippage entirely from this experiment as requested. Label every PnL figure GROSS / FEE-EXCLUDED.
- Report gross profit, gross loss, compounded gross profit/loss, and final equity from USD 100,000. State the compounding/position-sizing convention alongside results.
- Keep results broken down by symbol, timeframe, direction, indicator family, and parameter set. Do not hide poor-performing timeframes or losing experiments.
- If one OHLC candle touches both stop and target, the intrabar sequence is unknowable from OHLC alone. Use conservative stop-first accounting and flag the trade as ambiguous; do not assume one level was necessarily reached first.
