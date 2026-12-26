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
