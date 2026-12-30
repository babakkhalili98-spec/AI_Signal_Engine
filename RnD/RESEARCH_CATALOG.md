# Unified R&D research catalogue and result archive

## One catalogue
All main and helper family definitions, the focused 4–8 main-family scope, and event-to-family routing are defined in RnD/research_catalog.py. Combination planners and screeners must import this catalogue rather than maintain parallel lists.

The focused experiment means choosing 4, 5, 6, 7, or 8 distinct families from the complete 15-family main catalogue. It does not mean the catalogue contains only 8 or 12 tools. Helper filters are independently selectable from 0 through 5.

## One archive for new runs
New staged outputs are stored under data/research/unified/:
- stage_1/: standalone tool and parameter results
- stage_2/: pair candidates and helper-filter results
- stage_3/ through stage_8/: progressively expanded composite candidates
- portfolio/: position-level simulation, SL/TP, and PnL
- reports/: scope summaries, diagnostics, and final OOS reports
- manifests/: run configuration, data coverage, and search-budget declarations

Every artifact records run_id, code revision, data source, symbol, timeframe, direction, parameter set, and train/validation/OOS boundaries. Failed and rejected candidates remain archived with reason codes.

## Historical results are preserved
Existing outputs such as data/research/candle_baseline, data/research/pair_screen, and prior stage folders are legacy archives. Do not delete, rename, overwrite, or silently migrate them. New results go to the unified archive. A future read-only index can reference legacy paths without modifying their contents.

## Meaning of validation
Validation is a chronological middle slice of historical data, after training and before the untouched out-of-sample (OOS) slice. It is used to compare candidates and choose parameters without looking at OOS. It is not an automatic rerun, not a retest of old results, and not a promise that a candidate will work live. OOS is used once for final unbiased reporting.

## Stop/target policy for this research plan
Entry is at the next candle open after the signal candle closes. SL is derived from the nearest confirmed swing structure available before entry, with an ATR buffer. Reject a candidate if the stop is over 2% from entry or the next structural target gives less than 1:1 reward/risk. Never move a stop using future candles. If no valid support/resistance structure exists, mark the candidate NO_VALID_STRUCTURAL_EXIT; do not substitute an ATR stop silently. The sizing grid remains a separate research dimension: margin 2–7% and leverage 4–10 only where a derivatives/liquidation model is explicitly enabled. The current canonical historical archive is spot data, so leverage and liquidation conclusions cannot be inferred from it.
