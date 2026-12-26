# Bot publication snapshot contract v1

**Status:** Implemented publication format consumed by Bot_Bale as an interim, read-only bridge. It is not a deployed HTTP API.

## Canonical source

`published/latest_signals.json` is written by `cloud/run_signal_cycle.py` and persisted to the `development` branch by the Cloud signal publisher workflow.

The current workflow schedule is hourly at minute 17, with selected push and manual triggers. The file is therefore a periodic snapshot, not a live feed.

## Required envelope

- `schema_version: 1`
- `engine: "AI_Signal_Engine"`
- `generated_at_utc`: UTC timestamp
- `mode: "signal_only"`
- `execution_allowed: false`
- `scan_status`
- `signal_count`
- `signals`: published signal records only

Each signal record includes only allowlisted presentation fields. Market classification is included when present in the source signal. No missing field may be inferred by the bot.

## Scope

The snapshot can support publication status and latest published signal listing/lookup. It does not expose complete lifecycle events, historical signal lookup, candle data, prepared analyses, DNA, R&D, scores or performance reports.

## Integrity limitations

The current cloud scan uses a GitHub Actions temporary workspace for its database. The committed snapshot is durable as a file, but the scan's lifecycle database is not durable across workflow runs. The snapshot must not be presented as a durable lifecycle journal or a live monitoring service.

## Safety boundary

The snapshot is read-only. It does not enable signal mutation, DNA mutation, approval decisions, orders, simulated orders or trade execution. A separate authenticated API and durable application-service layer are required before expanding the bot integration.
