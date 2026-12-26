# ChatGPT read-only signal access v1

**Status:** Available through the connected GitHub repository reader; on-demand only.

## Canonical source

ChatGPT can read the same public publication artifacts used by Bot_Bale:

- Latest snapshot: `published/latest_signals.json`
- Daily signal publication history: `published/history/YYYY-MM-DD.jsonl`

Repository: `babakkhalili98-spec/AI_Signal_Engine`, branch: `development`.

## Intended interaction

When the user asks for new or latest signals, the assistant must fetch the current snapshot from the repository at request time, verify:

- `schema_version == 1`
- `engine == "AI_Signal_Engine"`
- `mode == "signal_only"`
- `execution_allowed == false`
- `signal_count == len(signals)`
- `generated_at_utc` is parseable and sufficiently recent

The assistant must display the source generation timestamp and must not describe a stale snapshot as current. A zero-signal snapshot means only that no signal is present in that published file; it is not proof that no market setup exists or that the engine is healthy.

For a recent-history request, read the corresponding daily JSONL file and filter by its `generated_at_utc` field. Do not infer missing events or lifecycle changes.

## Shared signal presentation

The assistant and Bot_Bale should display the same source fields:

- permanent `signal_id`
- market classification and `symbol`
- `timeframe`
- `signal` / `direction` (BUY or SELL)
- `created_at`
- Entry, SL, TP1, TP2, TP3
- analysis score and confluence, clearly distinguished from win probability
- `analysis_text` and the engine's supporting/opposing evidence
- current source status and publication timestamp

Missing values must be labelled unavailable; never calculate or invent entry, stop, targets, rationale, status, or results in the presentation layer.

## Boundaries and limitations

- Read-only; no signal mutation, DNA mutation, approval decisions, or order execution.
- This is a GitHub file read at the time of the user's request, not a persistent connection, push notification, or live market feed.
- The publisher currently runs on an hourly GitHub Actions schedule and its scan database uses an ephemeral workspace.
- The daily JSONL file is a publication history, not a canonical durable lifecycle journal. Duplicate signal IDs are currently written once per day; status-event history requires a separate durable engine journal/API.
- The repository being public means published signal data is publicly readable. Do not put credentials, private user data, or secrets in publication artifacts.
- The assistant must disclose source age and publication cadence when reporting signals.
## Frozen scoring policy during indicator R&D

Until the currently planned indicator experiments are completed, reviewed out of sample, and the user explicitly approves a scoring change:

- Keep the existing provisional 100-point scoring model and its current acceptance threshold unchanged.
- The current configured minimum score is 70/100. Do not silently raise, lower, or replace it in the scanner, publisher, Bot_Bale, or ChatGPT screening.
- Do not tune scoring weights, confirmation requirements, confluence thresholds, or BUY/SELL score limits as a side effect of indicator experiments.
- Indicator experiments may produce research results, but those results must remain isolated from operational scoring and signal eligibility until the validation and approval gate is passed.
- Preserve the engine-provided score exactly in reports. It is an analysis-quality score, not a win probability.
- ChatGPT must not invent a second numerical cutoff. Its screening may flag missing/stale data, incomplete levels, weak or absent evidence, and uncertain status, while clearly separating those checks from the engine's score and eligibility decision.

A scoring change requires a documented before/after comparison, experiment completion evidence, out-of-sample validation, and explicit user approval. Until then, the current 70/100 minimum and current scoring configuration are frozen.

## Interval-based signal review

Every cloud scan now appends one record to `published/scans/YYYY-MM-DD.jsonl`, including scans that return zero candidates and scans that fail. Each record contains a stable GitHub run/attempt identifier (or a local fallback), UTC generation time, scan status, signal count, signal IDs, source commit, mode, and the execution-disabled flag. Repeated persistence of the same run/attempt is idempotent.

When the user asks for new signals, the assistant should:

1. Use the timestamp of the last reported review as the interval start; if no prior checkpoint is available, state the actual history coverage rather than inventing one.
2. Fetch the latest snapshot and scan-history JSONL files covering the interval, plus daily signal-history JSONL files for emitted signals.
3. Count unique newly published signal IDs in the interval. Report scan totals separately: successful scans, zero-candidate scans, and failed scans.
4. Match signal-history entries to the interval and deduplicate by permanent signal ID. Do not treat repeated appearances of an existing signal as a new signal.
5. Assess candidate quality using only published engine fields and explicit validation checks. Missing evidence, stale market data, invalid schema, missing entry/SL/targets, or uncertain current status must be disclosed and must not be silently filled in.
6. Separate engine-produced signal fields from the assistant's screening assessment. Screening is not a new engine signal and must never be represented as a proven win probability.
7. If scan-history coverage has a gap, report the gap. A successful latest snapshot does not prove that every hourly scan in the interval succeeded.

## Availability boundary

The hourly GitHub Actions publisher is the source's scan cadence, not a guarantee of exact hourly completion. ChatGPT reads these public artifacts only when the user asks; it does not continuously poll or send unsolicited messages. The repository and publication artifacts are public, and all published records must remain free of secrets and private user data.
