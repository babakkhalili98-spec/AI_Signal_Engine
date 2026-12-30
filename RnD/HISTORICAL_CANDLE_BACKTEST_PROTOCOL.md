# Historical Candle Portfolio Backtest — Research Protocol (v1)

Status: APPROVED FOR RESEARCH IMPLEMENTATION
Branch: development only
Mode: historical candle replay; simulated positions only; no exchange orders.

## Scope
- Universe: the canonical 100-symbol Binance Spot archive.
- Timeframes: 15m, 30m, 1h, 2h, 4h, 6h, 8h, 12h, 1d.
- Directions: BUY and SELL evaluated independently (1,800 symbol/timeframe/direction scopes).
- Initial equity: USD 100,000 per independent scope.
- Candidate combinations: predeclared combinations of 4, 5, 6, 7, or 8 distinct main families selected from the complete main-family catalogue; 0–5 helper families may be tested separately where supported. Each tool's contribution, parameters, weight, total composite score, and scope-specific acceptance threshold must be recorded.
- Research outputs must remain isolated from operational scoring, production DNA, and live signal generation.

## Execution and accounting requirements
1. A signal is computed only from candles available at the signal timestamp. Entry is at the next candle open, not the signal candle close.
2. One position at a time per independent scope for the initial benchmark; no overlapping positions. This constraint must be explicit in every report.
3. Position sizing is a separate experiment from stop placement. The requested derivatives sizing grid is margin allocation of 2–7% of current equity and leverage 4–10x; each pair is a distinct variant and notional equals margin multiplied by leverage. This grid must not be applied to spot candles as if they were futures results. Any leveraged result requires a USD-M Futures data/fee/funding/liquidation model. Until that model exists, report spot-only unleveraged outcomes and do not claim leveraged performance.
4. Entry is at the next candle open after the signal candle closes. SL is placed beyond the nearest confirmed swing support/resistance available before entry, with a 0.10 ATR buffer. Reject the setup if SL distance exceeds 2% of entry or the next opposing structural target gives less than 1:1 reward/risk. If no valid structure exists, mark NO_VALID_STRUCTURAL_EXIT; do not silently substitute ATR-only SL/TP. No future candle may participate in level detection.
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

## Required staged experiment sequence (user clarification, 2026-12-26)
1. The 18 scopes per asset are scope identifiers only (9 timeframes x BUY/SELL). Each scope contains many independent experiments because indicator parameters, thresholds, and strategy settings are varied. Do not describe 18 as the total experiment count.
2. Phase A must finish standalone tool/indicator/strategy screening for each scope before any composite search begins. Preserve every tested parameter variant and its result, including negative and rejected results.
3. For each exact symbol/timeframe/direction scope, select a bounded shortlist of standalone candidates using chronological train/validation evidence, sample sufficiency, stability, median outcome, hit rate, and outlier robustness. Do not use OOS to select candidates, weights, or thresholds.
4. Phase B combines only that same scope's shortlisted candidates. Explore useful composites of 5, 6, 7, 8, and where supported up to 10 distinct tools. Do not mix candidates across symbols, timeframes, or directions. Search must be bounded (e.g. staged beam/greedy search) and report its search budget and omitted search space.
5. Each composite stores component parameterization, component score, normalized weight (0–100), total score (0–100), scope-specific acceptance threshold, and the fact that weights sum to exactly 100 (within numeric tolerance). Report the best and poor-performing composites by scope, not a single global winner.
6. Phase C runs the historical position/PnL simulation only on shortlisted standalone candidates and composites selected without OOS leakage. Keep train, validation, and untouched OOS results separate. Every scope and every failed/insufficient-data outcome remains represented in the archive.
7. Do not launch the previously committed v0 portfolio script as-is: its Cartesian SL/TP/ATR loop over all individual and pair/triple variants is computationally unbounded for the full universe and it does not implement the required staged 5–10-tool composite workflow. Replace/optimize and test it before full execution.


## Unified catalogue and archive (2026-12-30)
- The complete main/helper family list and event routing live in RnD/research_catalog.py; other stages must import this single source.
- New research outputs belong under data/research/unified/ by stage and portfolio/report category.
- Existing historical result directories are preserved as read-only legacy archives. No migration or deletion is performed as part of this change.
- "Validation" is the chronological middle data partition used to select/rank candidates. It is not automatic retesting. OOS is a later untouched partition used only for final reporting.
- The 4–8 setting is the number of main families per tested combination, not the number of available families in the catalogue.
