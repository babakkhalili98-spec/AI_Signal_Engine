# Unified R&D research catalogue and result archive

## One catalogue
All main and helper family definitions, the focused 4–8 main-family scope, and event-to-family routing are defined in RnD/research_catalog.py. Combination planners and screeners must import this catalogue rather than maintain parallel lists. Event masks for all 15 main families are generated in RnD/research_events.py.

The focused experiment means choosing 4, 5, 6, 7, or 8 distinct families from the complete 15-family main catalogue. It does not mean the catalogue contains only 8 or 12 tools. Helper filters are independently selectable from 0 through 5. The current multi-stage runner uses a bounded beam search and a 2-family seed stage; it is not an exhaustive enumeration of every possible 4–8-family set.

## One archive for new runs
New staged outputs are stored under data/research/unified/:
- stage_2/: standalone variant metrics/shortlisting plus pair candidates and helper-filter results (the current stage-2 script performs both)
- stage_3/ through stage_8/: progressively expanded composite candidates
- portfolio/: reserved for position-level simulation, SL/TP, and PnL; the structural policy exists but is not yet wired into the combination-stage runner
- reports/: scope summaries, diagnostics, and final OOS reports
- manifests/: run configuration, data coverage, and search-budget declarations

Target archive schema: each artifact should record run_id, code revision, data source, symbol, timeframe, direction, parameter set, and train/validation/OOS boundaries. The existing stage scripts do not yet implement every field or a common run manifest; this is still an integration item. Errors are currently retained in per-scope status files, but a uniform rejection-reason schema is not yet complete.

## Historical results are preserved
Existing outputs such as data/research/candle_baseline, data/research/pair_screen, and prior stage folders are legacy archives. Do not delete, rename, overwrite, or silently migrate them. New results go to the unified archive. A future read-only index can reference legacy paths without modifying their contents.

## Meaning of validation
Validation is a chronological middle slice of historical data, after training and before the untouched out-of-sample (OOS) slice. It is used to compare candidates and choose parameters without looking at OOS. It is not an automatic rerun, not a retest of old results, and not a promise that a candidate will work live. OOS is used once for final unbiased reporting.

## Stop/target policy for this research plan
Entry is at the next candle open after the signal candle closes. SL is derived from the nearest confirmed swing structure available before entry, with an ATR buffer. Reject a candidate if the stop is over 2% from entry or the next structural target gives less than 1:1 reward/risk. Never move a stop using future candles. If no valid support/resistance structure exists, mark the candidate NO_VALID_STRUCTURAL_EXIT; do not substitute an ATR stop silently. The sizing grid remains a separate research dimension: margin 2–7% and leverage 4–10 only where a derivatives/liquidation model is explicitly enabled. The current canonical historical archive is spot data, so leverage and liquidation conclusions cannot be inferred from it.
