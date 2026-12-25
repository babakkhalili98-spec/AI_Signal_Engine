# DNA Human Approval Gate — Design v1

**Status:** Proposed architecture; not an implemented or operational API.
**Owner of truth:** AI_Signal_Engine.
**Human authority:** An explicitly authenticated owner/administrator.
**Client:** Bot_Bale (Bale and Telegram adapters share the same workflow).

## 1. Purpose and non-negotiable rule

R&D may discover and validate a research finding. DNA may convert an eligible validated finding into a proposed DNA change. A proposal MUST NOT alter operational DNA, live scoring, signal generation, publication, or any production behavior until an authorized human approves that exact immutable proposal and the engine successfully activates it.

The bot is a notification and decision interface only. It must not calculate, edit, or directly activate DNA. The engine remains the sole authority for validation, approval recording, activation, versioning, and rollback.

This gate authorizes DNA configuration/feature changes only. It does not authorize orders, positions, exchange actions, signal edits, or trade execution. Those remain out of scope.

## 2. Lifecycle

1. R&D creates a hypothesis and tests it using reproducible methodology.
2. Only a finding meeting the engine's configured validation criteria can be marked validated. Hypotheses, incomplete tests, and exploratory correlations are ineligible.
3. DNA creates a change proposal referencing the validated finding, evidence bundle, target asset/market/timeframe/scope, current DNA version, proposed DNA version/diff, and validation metadata.
4. The engine stores an immutable proposal snapshot and creates a unique approval request ID.
5. The bot retrieves the request and presents the proposal and evidence to the authorized owner.
6. The owner chooses Approve, Reject, or Request more research. No response means Pending; it never implies approval.
7. The engine authenticates and authorizes the decision, checks proposal integrity, current DNA version, evidence validity, expiry and idempotency, then records the decision.
8. Only after an explicit approval and successful activation checks may the engine activate the proposed DNA version. It returns an activation receipt and effective timestamp.
9. If any check fails, the change remains inactive and the engine returns a clear blocked/conflict status. The bot must not report success until it receives the engine's successful activation result.

## 3. Proposal evidence shown to the human

Each proposal must include, where applicable:
- proposal ID, creation time, expiry, status, target asset/market/timeframe and exact scope;
- source validated-finding ID, R&D experiment/run IDs, code/config version and reproducibility references;
- hypothesis originally tested, methodology, in-sample and out-of-sample periods, sample count and data-quality/completeness;
- effect size and uncertainty/confidence intervals, statistical tests and multiple-testing controls where applicable;
- supporting and contradicting evidence, known limitations, regime dependence and failure cases;
- current DNA version and proposed version, machine-readable diff plus human-readable explanation;
- expected operational impact, affected features/rules and rollback target;
- validation status and explicit warnings for missing or weak evidence.

Do not reduce the decision to a single confidence score. Do not equate research confidence with probability of a winning trade. If required evidence is absent, mark it unavailable and prevent proposal eligibility where the validation policy requires it.

## 4. State model

Suggested states:
- `draft`: proposal is being assembled; not visible for approval.
- `pending`: immutable proposal is awaiting a decision.
- `approved`: human approval recorded; activation may still be pending.
- `rejected`: rejected; cannot be activated.
- `research_requested`: returned to R&D; no activation.
- `activating`: engine is applying validated change.
- `active`: activation completed successfully.
- `blocked`: integrity, version, policy, evidence, or activation check failed.
- `expired`: decision window elapsed without approval.
- `superseded`: replaced by a newer proposal.

Keep human decision state separate from activation state. Approval is not proof of activation. A changed proposal must receive a new proposal/request ID and new approval.

## 5. API boundary (proposed; not yet implemented)

Under the versioned authenticated API, propose:
- `GET /api/v1/approval-requests?status=pending&cursor=...` — list bounded requests for the authorized principal.
- `GET /api/v1/approval-requests/{request_id}` — fetch immutable proposal and evidence.
- `POST /api/v1/approval-requests/{request_id}/decision` — submit exactly one decision: `approve`, `reject`, or `request_research`, plus an optional bounded comment and an idempotency key.
- `GET /api/v1/approval-requests/{request_id}/status` — retrieve decision and activation status/receipt.

The POST endpoint is a narrowly scoped exception to the bot's otherwise GET-only engine access. It must not expose generic DNA update, arbitrary configuration write, signal mutation, or execution endpoints. The server must derive the actor from authenticated credentials; never trust a user ID supplied in the request body.

For approval, require strong owner authentication, a role/permission check, request binding to the exact proposal hash and DNA base version, and an explicit confirmation action. Consider a second confirmation step for high-impact/global changes. Use TLS, secret storage, rate limits, request-size limits and safe errors.

## 6. Concurrency, replay and integrity

- Every request has an opaque, permanent ID and immutable proposal hash.
- Every decision includes an idempotency key. Repeated identical submissions return the original result; conflicting replays are rejected.
- Use compare-and-swap on the current DNA version. If it changed after proposal creation, mark the request blocked/superseded and require a refreshed proposal and new approval.
- Expired, rejected, superseded, already-consumed, or hash-mismatched requests cannot activate.
- Activation must be atomic or recoverable. A partial failure must leave the previous operational DNA intact.
- Keep the previous known-good version and provide an audited rollback mechanism. Rollback itself must follow a defined authorization policy; never silently rewrite history.

## 7. Audit and notification

Append-only audit events must record proposal creation, evidence/version hash, delivery attempts, actor identity, decision, timestamp, comments, authorization result, activation checks, activation receipt, failure reason, and rollback. Never log API keys or bot tokens.

Notify the bot on new pending requests and state changes where delivery infrastructure supports it. Also provide bounded polling/reconciliation so missed notifications do not lose requests. Duplicate notifications are acceptable; duplicate activation is not. The bot should show pending, approved-but-not-active, active, rejected, research-requested, expired and blocked distinctly.

## 8. Safety and acceptance tests

Required tests include:
- unvalidated hypothesis cannot create an eligible approval request;
- pending/no-response/rejected/research-requested/expired proposals never activate;
- only the authorized owner can decide;
- unauthorized user, forged actor, stale DNA version, altered proposal hash and expired request are rejected;
- repeated approval is idempotent and cannot activate twice;
- concurrent decisions cannot both win;
- activation failure preserves the previous operational DNA;
- successful activation creates a new immutable version and receipt;
- audit events are append-only and complete;
- Bot_Bale cannot call generic DNA mutation or trade/execution routes;
- end-to-end test covers R&D finding → DNA proposal → bot decision → engine activation receipt.

## 9. Rollout order

1. Define validated-finding eligibility and immutable proposal/evidence schema.
2. Implement engine-side proposal store, state machine, authorization, audit and version compare-and-swap.
3. Add engine-side tests and a dry-run/sandbox activation path.
4. Publish and test the versioned API contract.
5. Add Bot_Bale notification, review display and the single scoped decision action.
6. Run a staged test on a non-production DNA profile before allowing production activation.

Until these steps are implemented and verified, this document is a design specification only. No live approval or DNA activation capability is implied.
