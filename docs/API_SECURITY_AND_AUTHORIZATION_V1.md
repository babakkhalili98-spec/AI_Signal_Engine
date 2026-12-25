# Engine API Security and Authorization Baseline v1

**Status:** Required design baseline; the HTTP API and DNA approval routes are not yet implemented.
**Applies to:** Future read-only client API and the narrowly scoped DNA approval decision endpoint.

## Trust boundaries

- AI_Signal_Engine is the source of truth for market data, signals, research findings, DNA versions, approval decisions and activation.
- Bot_Bale is an untrusted client. A bot-side owner allowlist improves access control but never replaces server-side authentication and authorization.
- Model-provider output, user messages, webhook/polling payloads and bot callbacks are untrusted input.
- GitHub Actions is CI, not a trusted permanent API host or durable database.

## Authentication and authorization

- Require authenticated credentials for every non-public API route. Do not silently accept missing or invalid tokens.
- Use TLS for remote transport. Keep credentials in environment/secret storage, never source control or logs.
- Define least-privilege roles: read-only client; DNA proposal reviewer/approver; engine operator. The bot's read-only credential must not have approval permission.
- Use a separate narrowly scoped credential for approval decisions, restricted to the approval endpoint and authorized principal.
- Resolve the actor from the authenticated credential/session. Never accept actor identity from a request-body field.
- Bind owner identity to verified platform user IDs through explicit configuration and engine-side principal mapping. Display names/usernames are not identity proof.
- Deny by default when identity, role, scope or credential is missing or ambiguous.

## DNA approval safeguards

- Approval applies only to one immutable proposal hash, target scope and base DNA version.
- Require explicit human confirmation; natural-language chat, assistant tool calls, or an AI-generated summary cannot approve.
- Use idempotency keys, expiry, replay protection, compare-and-swap on DNA version, and append-only audit events.
- Keep approval decision and activation state separate. Only a successful engine activation transaction may mark a proposal active.
- Failed validation or activation leaves the prior operational DNA unchanged.
- Rejection, no response, research-requested, expired, superseded or blocked requests cannot activate.
- Do not provide generic DNA write/update endpoints to the bot.
- Rollback must be explicit, versioned and audited.

## API and transport hardening

- Enforce request body and response size limits, bounded timeouts, rate limits, pagination and strict schema validation.
- Reject redirects for authenticated API requests unless a carefully controlled same-origin policy is explicitly implemented.
- Validate path parameters and enum values; use parameterized database operations.
- Return safe error codes/messages without stack traces, SQL details, secrets or internal filesystem paths.
- Apply CORS only where browser clients require it; CORS is not authentication.
- Protect against CSRF if cookie-based browser sessions are used. Prefer bearer credentials for machine-to-machine bot requests.
- Store hashed/rotatable credentials where feasible; support revocation and key rotation.
- Keep security-relevant audit events append-only and timestamped in UTC.

## Operational controls

- Persistent database with restricted filesystem/database permissions, encrypted backups and tested restore.
- Separate development, staging and production credentials and data.
- Dependency vulnerability scanning, pinned/reviewed dependencies and CI security checks.
- Structured logs with request IDs; redact Authorization headers, API keys, bot tokens and sensitive user content.
- Health endpoint must not disclose secrets, internal paths or detailed infrastructure metadata.
- Monitor repeated authentication failures, rate-limit events, approval attempts and unexpected state transitions.

## Acceptance tests

- Missing, invalid, expired and revoked credentials are denied.
- Read-only credentials cannot submit decisions or invoke any mutation route.
- A non-owner cannot approve even if the bot UI exposes a forged callback.
- Forged actor IDs, changed proposal hashes, stale base versions and replayed conflicting decisions are rejected.
- Duplicate identical decision requests are idempotent.
- No-response, rejection, expiry and failed activation leave operational DNA unchanged.
- Audit records capture actor, proposal hash, decision, request ID, result and timestamps without secrets.
- API contract tests prove no order, broker, position, or execution endpoints are exposed.

Until these controls and tests exist, the API must not be exposed publicly and DNA approval must remain disabled.
