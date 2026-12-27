# USD-M Futures R&D execution diagnostic — 2026-12-27

## Status

The first isolated BTCUSDT USD-M Futures Actions run did **not** produce research results.

- Workflow run: https://github.com/babakkhalili98-spec/AI_Signal_Engine/actions/runs/52120909110
- Branch: `research-diagnostic-first10`
- Commit: `97ad6dbdea23052e26cd6da3df5b87d0e0e2bf7a`
- Outcome: failed before any candle data was downloaded or any indicator candidate was evaluated.
- Exact failure: Binance USD-M REST request to `https://fapi.binance.com/fapi/v1/klines` returned HTTP 451 from the GitHub-hosted runner on the first 15m request.
- No output artifact was produced. Therefore this run has zero valid stage-2 results and must not be interpreted as a negative or positive market finding.

## Code audit findings

The initial runner also has a stage-orchestration defect independent of the HTTP 451:

1. `--stage 2` generates 2-indicator pairs, then immediately expands them to 3-indicator combinations in the same function.
2. Those expanded combinations are written under the stage-2 label, so the stage label and candidate contents do not match.
3. `prev` is local to `run_scope` and is recreated for each invocation; there is no persisted or passed parent beam for a later stage. Consequently, simply invoking stages 3–7 as separate processes would not create a valid sequential pipeline.
4. Return construction currently uses close-to-future-close, rather than signal-at-close / next-open entry. This must be made explicit and corrected before results are compared with the prior baseline.

These are reasons to repair and test the runner before any large experiment. The initial script is not approved as a source of research conclusions.

## Data-source correction

The Binance USDⓈ-M Kline endpoint is documented as `GET /fapi/v1/klines`, with a maximum `limit` of 1,500 rows per request. The runner must not assume this REST host is reachable from GitHub-hosted runners in every region.

The next implementation should use Binance's official public-data archive for USD-M Futures klines (monthly ZIP files) as the primary CI data path, validate downloaded files and candle timestamps, and retain the REST endpoint only as an optional fallback where reachable. The official Binance public-data repository documents that USD-M Futures Kline archive data corresponds to the `/fapi/v1/klines` endpoint.

## Required acceptance tests before full run

- Verify archive retrieval and checksum/file integrity on a small date range.
- Verify exactly one row per open timestamp, sorted and gap-checked for each timeframe.
- Exclude the currently forming candle.
- Test signal timestamp, next-open entry, horizon exit, fees/slippage, and split-boundary purging with synthetic fixtures.
- Stage 2 must emit only 2-indicator candidates.
- Each later stage must consume the prior stage's saved, Train-ranked beam and add exactly one new indicator family.
- Helper filters must be separately represented variants, not silently merged into a different candidate.
- Deduplicate canonical indicator sets plus helper identity.
- Train-only ranking for candidate generation; Validation used only for final qualification; OOS not used for selection.
- Run a short CI smoke test before the full nine-timeframe BTCUSDT run.

## Research interpretation

No positive or negative market-performance conclusion can be drawn from this failed run. No candidate is qualified. No production code, DNA, signal distribution, or order logic was changed.
