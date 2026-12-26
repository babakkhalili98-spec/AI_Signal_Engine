# Shared internal API contract for Windows, web and mobile clients

## Purpose

The Windows application, browser panel and mobile client must use the same application service and response schemas. The clients are presentation layers; they must not implement independent copies of signal scoring, DNA selection, risk sizing or research rules.

This is an internal project API. It is not an exchange API, does not require an exchange API key for public read-only market data, and does not authorize order execution.

## Interim Bot publication bridge

A limited snapshot file is now consumed by Bot_Bale:
- Source: `published/latest_signals.json`
- Contract: `docs/BOT_PUBLICATION_SNAPSHOT_V1.md`
- Scope: publication status and latest published signal records only.
- Refresh: scheduled GitHub Actions publisher, hourly at minute 17, plus selected push/manual runs.

This does **not** change the status of the operational API described below: there is still no deployed HTTP API, no durable lifecycle read service, and no Bot access to full analysis, DNA, R&D or performance endpoints. The snapshot is not a real-time feed and its GitHub Actions scan uses temporary database storage.

## Architecture

`Market providers -> normalized market data -> analysis/scoring/risk -> application services -> versioned API -> Windows/web/mobile clients`

The API layer must call existing domain services. It must not import UI code into the analysis engine or let clients write directly to SQLite tables.

## Initial read-only resource groups

| Resource | Purpose |
|---|---|
| `GET /api/v1/health` | Application, database, scheduler and provider health |
| `GET /api/v1/coverage` | Connected/disconnected asset classes, sources, delay and last update |
| `GET /api/v1/instruments` | Canonical instruments and venue-specific mappings |
| `GET /api/v1/market/{symbol}/candles` | Normalized historical/recent OHLCV with source metadata |
| `GET /api/v1/analysis/{symbol}` | Analysis snapshot and evidence |
| `GET /api/v1/signals` | Published/research signals with pagination and filters |
| `GET /api/v1/signals/{signal_id}` | Signal lifecycle, score breakdown and risk snapshot |
| `GET /api/v1/research/experiments` | Research campaign and experiment summaries |
| `GET /api/v1/research/dna/{market}/{symbol}/{timeframe}` | Research DNA and validation state |
| `GET /api/v1/reports/{report_id}` | Generated report and provenance |

No order, position mutation, exchange account or trade execution endpoints are in scope.

## Response envelope

Every response should include:
- `schema_version`;
- `request_id`;
- `generated_at_utc`;
- `data`;
- `warnings` and `errors` where relevant.

Market values must include source and timestamp. Scores must include the current scoring-model identifier and component evidence. Missing values remain null with a reason; they must not be silently defaulted to zero.

## Cross-client rules

- UTC timestamps in transport; clients localize only for display.
- Stable canonical IDs for signals, experiments, reports and instruments.
- Pagination, filtering and deterministic ordering for collections.
- Explicit schema versioning and backward-compatible deprecation windows.
- Authentication and role-based permissions before remote exposure.
- Audit logging for every non-read operation if any are ever introduced.
- TLS, secret storage, request limits and safe error messages.
- API health must report partial provider availability rather than a single misleading green status.

## Implementation boundary

The repository does not yet contain a deployed HTTP API or Windows/web/mobile clients. First implement and test the application-service facade and schemas; then select an HTTP framework and transport adapter. Do not claim that a shared API is operational until an endpoint is running and contract tests pass.


## DNA approval and security references

The initial shared-client API remains read-only. The narrowly scoped DNA approval decision API is specified separately in:
- `docs/DNA_HUMAN_APPROVAL_GATE.md`
- `docs/API_SECURITY_AND_AUTHORIZATION_V1.md`

Do not add generic DNA mutation routes to the shared client API. Any approval endpoint must use separate least-privilege authentication, server-derived actor identity, immutable proposal-hash and base-version binding, expiry, idempotency, compare-and-swap, and append-only audit events. The approval decision and activation result are separate states. The bot must not claim activation without an engine-issued activation receipt.

These are design requirements only. No operational HTTP API or approval endpoint is claimed by this document.
