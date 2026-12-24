# Cloud and desktop deployment contract

## Deployment model

- The development branch remains the only development branch. Do not modify main.
- Existing Windows desktop/local execution remains the default when APP_DATA_DIR is not set.
- GitHub Actions runs one bounded, signal-only scan each hour (cron at minute 17) and on manual dispatch.
- Each cloud run receives a separate writable data root through APP_DATA_DIR. It does not share the Windows SQLite database, cache, logs, or reports.
- The scheduled worker never starts the desktop infinite scheduler and forcibly disables outbound Telegram/Bale dispatch. The Bale bot remains a separate project.

## Publication interface for the separate Bale bot

The cloud worker writes:

- published/latest_signals.json: latest scan snapshot, including an explicit UTC generation time and scan status.
- published/history/YYYY-MM-DD.jsonl: append-only daily signal history, deduplicated by signal ID.

The latest snapshot uses schema version 1. It always includes execution_allowed: false; each published signal is marked publication_status: RESEARCH_ONLY and execution_allowed: false.

A consumer should:
1. Read the latest snapshot once per hour (or on user request).
2. Check generated_at_utc and scan_status before displaying anything.
3. Never treat no_candidates_returned or error as an active signal.
4. Never infer freshness from the Git commit time.
5. Keep its own cache; do not write into published/.

Repository visibility determines how the bot accesses the JSON. For a private repository, the bot needs a narrowly scoped read-only GitHub credential stored only in the bot host's secret manager. Do not place that credential in this repository.

## Data ownership and conflict prevention

- Windows runtime data remains in the existing project-local folders by default.
- Cloud runtime data is redirected outside the checkout via APP_DATA_DIR.
- Only the cloud publisher writes to published/; the bot is read-only.
- Cloud runs are serialized with a single Actions concurrency group.
- Historical research downloads remain in their own workflow/artifact paths and do not write into published/.
- No database, cache, or log files are committed by the publisher.

## Operational limitations

GitHub Actions is scheduled compute, not a guaranteed always-on service. Cron starts may be delayed, and GitHub-hosted runner storage is ephemeral. The committed JSON snapshot/history provides durable publication storage in the repository, but it is not a transactional database or a 24/7 API server. A later move to a persistent cloud host can keep the same JSON contract.

## Safety boundary

This project produces market analysis and research signals only. It does not place, simulate, cancel, or manage exchange orders. Signal scoring remains provisional until historical and out-of-sample validation.
