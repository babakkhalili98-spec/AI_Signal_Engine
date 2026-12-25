# R&D → DNA → Bot approval contract

Status: required integration contract; endpoints are not yet implemented. Until the engine API and bot commands exist, no report/approval round-trip is considered operational.

## Non-negotiable safety boundary

- R&D may calculate and persist candidate findings in research-only storage.
- A candidate must never be copied into operational DNA, loaded by production scoring, or change signal ranking before an authenticated explicit user approval.
- Silence, timeout, malformed reply, bot restart, or delivery failure means **pending**, never approved.
- Approval is scoped to an immutable candidate version/hash. Any change to evidence, parameters, scope, or proposed effect creates a new candidate requiring a new approval.
- Reject and request-more-research are terminal decisions for that candidate version; revised evidence gets a new version.
- No live or paper orders are part of this pipeline.

## Candidate report

Each candidate includes: candidate_id, immutable version/hash, market/asset_class/provider, symbol(s), timeframe(s), BUY/SELL scope, tool/indicator and exact parameters, regime/horizon, sample size/date coverage, data-quality/provenance, chronological train/validation/OOS metrics, walk-forward/stability results, baseline comparison, uncertainty/limitations, proposed DNA change, expected scoring impact, created_at, and expiry/revalidation date.

Reports are generated only after evidence gates pass. Insufficient evidence remains research-only and is not presented as a production recommendation.

## State machine

`RESEARCH_ONLY → REVIEW_PENDING → APPROVED | REJECTED | MORE_RESEARCH`

Only an authenticated approval event can transition REVIEW_PENDING to APPROVED. Approval records include user identity, timestamp, candidate hash, bot/platform, and decision. The engine rechecks the hash and all evidence gates immediately before activation. Approval is not a blanket approval for future versions.

After activation, retain the previous DNA version and support rollback. Every activation/rollback is auditable. A failed activation must leave the previous operational DNA unchanged.

## Engine API contract (to implement)

Read-only:
- `GET /api/v1/research/candidates?status=review_pending`
- `GET /api/v1/research/candidates/{candidate_id}`
- `GET /api/v1/research/candidates/{candidate_id}/report`
- `GET /api/v1/dna/activations`

Explicit user decisions (authenticated write endpoints):
- `POST /api/v1/research/candidates/{candidate_id}/decision` with `decision=approve|reject|more_research`, `candidate_version`, `candidate_hash`, and an idempotency key.
- The engine validates authorization, pending state, version/hash, evidence gates, and duplicate requests.
- On approve, the engine creates a new operational DNA version atomically; it does not overwrite the research record.

The engine must expose API health and decision receipts. Do not expose a generic write endpoint or order-related methods.

## Bot responsibilities

Both Bale and Telegram adapters deliver the same engine-generated report, show the immutable candidate identifier/version, and require a deliberate decision command/button. The bot sends the exact candidate hash/version back to the engine and displays the engine receipt. It must not infer approval from natural-language ambiguity. A clear command such as `/dna-approve CANDIDATE_ID VERSION` is required; reject and more-research commands are separate.

The bot remains a transport, explanation, formatting, and display layer. It does not evaluate evidence, calculate DNA, or decide activation.

## Operational reporting

The bot periodically summarizes pending candidates, decision outcomes, activated versions, failed delivery/activation attempts, and stale candidates. Reports must distinguish research-only, awaiting approval, approved-but-not-activated, and active states.

## Delivery sequence

1. Merge base datasets and daily deltas through the canonical reader; validate coverage.
2. Make higher-timeframe generation and 15m ingestion schedule observable and alert on missed runs/stale status.
3. Build candle research campaigns and evidence manifests.
4. Implement engine-side candidate registry, report endpoints, and atomic approval/activation endpoint.
5. Implement bot read/report/decision transport and end-to-end contract tests.
6. Keep DNA contribution in shadow mode; production scoring remains unchanged until explicit approval and activation.
