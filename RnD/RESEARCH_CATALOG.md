# Unified R&D research catalogue and result archive

## One catalogue
All main and helper family definitions, the focused 4–8 main-family scope, and event-to-family routing are defined in RnD/research_catalog.py. Combination planners and screeners must import this catalogue rather than maintain parallel lists. Event masks for all 15 main families are generated in RnD/research_events.py.

The focused experiment means choosing 4, 5, 6, 7, or 8 distinct families from the complete 15-family main catalogue. It does not mean the catalogue contains only 8 or 12 tools. Helper filters are independently selected in groups of 1, 2, or 3. The exhaustive runner enumerates every 4–8 main-family by 1–3 helper-family set, then the Cartesian product of the exact event/parameter variants available in each selected family. No event variants may be OR-collapsed for candidate evaluation. OR may be used only as a conservative prefilter that cannot determine candidate membership. The search uses exact branch-and-bound: if a partial AND-mask already has fewer than 30 completed trades in train or validation, every descendant is mathematically ineligible because further AND conditions can only reduce the count. The append-only archive records the selected prefix, exact number of descendants accounted for, split counts, and prune reason. Every surviving candidate is scored individually; no random sampling or arbitrary top-K cutoff is used.

## One archive for new runs
New staged outputs are stored under data/research/unified/:
- stage_2/: standalone variant metrics/shortlisting plus pair candidates and helper-filter results (the current stage-2 script performs both)
- stage_3/ through stage_8/: progressively expanded composite candidates
- portfolio/: position-level simulation, SL/TP, PnL, overlapping-position diagnostics, and unresolved/open-at-end records
- exhaustive/: append-only `.all.jsonl` outcome archive for every variant-level candidate, including weak and rejected outcomes, plus resumable checkpoints
- reports/: scope summaries, diagnostics, and final OOS reports
- manifests/: run configuration, data coverage, and search-budget declarations

Target archive schema: each artifact should record run_id, code revision, data source, symbol, timeframe, direction, parameter set, and train/validation/OOS boundaries. Every individually scored outcome includes exact family and variant IDs, train/validation/OOS metrics, and overlap/open-trade diagnostics. Safely pruned branches retain exact descendant counts and their variant prefix. The exhaustive runner uses resumable checkpoints and an append-only per-scope JSONL archive; top-K is only a finalist view and must never be treated as the complete result archive. Errors are currently retained in per-scope status files, but a uniform rejection-reason schema is not yet complete.

## Historical results are preserved
Existing outputs such as data/research/candle_baseline, data/research/pair_screen, and prior stage folders are legacy archives. Do not delete, rename, overwrite, or silently migrate them. New results go to the unified archive. A future read-only index can reference legacy paths without modifying their contents.

## Meaning of validation
Validation is a chronological middle slice of historical data, after training and before the untouched out-of-sample (OOS) slice. It is used to compare candidates and choose parameters without looking at OOS. It is not an automatic rerun, not a retest of old results, and not a promise that a candidate will work live. OOS is used once for final unbiased reporting.

## Stop/target policy for this research plan
Entry is allowed only after price retests the signal candle body zone and a directionally confirming candle closes beyond the far edge of that zone; the confirmation close is the entry. The cross-margin simulator is excluded from candidate ranking until it uses this same entry model. SL is derived from the nearest confirmed swing structure available before entry, with an ATR buffer. Reject a candidate if the stop is over 2% from entry or the next structural target gives less than 1:1 reward/risk. Never move a stop using future candles. Overlapping signals and positions are allowed, including multiple entries on one candle; report concurrency rather than rejecting overlaps. Positions still open at the final candle are retained as censored/open and are never force-closed. If no valid support/resistance structure exists, mark the candidate NO_VALID_STRUCTURAL_EXIT; do not substitute an ATR stop silently. The sizing grid remains a separate research dimension: margin 2–7% and leverage 4–10 only where a derivatives/liquidation model is explicitly enabled. The older Binance Vision canonical archive is spot data; it is not used for this USD-M futures experiment. The separate BTCUSDT USD-M futures source file and its coverage metadata are stored under data/historical/binance_usdm_futures/datasets/.


## Parameter sweeps and current execution scope
Any numeric parameter exposed by an indicator/event implementation is a research dimension, not a fixed default. Current independent sweeps include RSI periods and thresholds; EMA/SMA periods and cross pairs; MACD fast/slow/signal periods; ADX/DMI periods and strength thresholds; Ichimoku tenkan/kijun/span-B sets; AO fast/slow periods; momentum/ROC lookbacks; CCI periods; stochastic lookbacks/smoothing; volume multipliers; trend and structure lookbacks; support/resistance ATR tolerances; pivot lookbacks; pullback EMA pairs; SMC liquidity-sweep lookbacks; Fibonacci swing lookbacks and levels 23.6, 38.2, 50, 61.8, 78.6, 88.8, 100, 127.2, 144, and 161.8 percent; and Fibonacci-fan regression windows. Exact variant identifiers must remain attached to every result. Mechanically defined Elliott proxies must be labelled as proxies, not subjective wave counts.

The current focused run is BTCUSDT, 4h, calendar year 2026, BUY and SELL, Binance USD-M Futures candles only. The runner must refuse to start if the complete 2,190-candle 4h year is not present and contiguous. Spot candles must never be labelled or substituted as futures data. This scope is R&D only; OOS is report-only and never used for candidate selection.
