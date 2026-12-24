# Application Security Baseline

This project produces market analysis and signals only. It must not place live orders or simulate order execution.

## Implemented baseline controls

- Application debug mode is disabled by default. Enable it only in a controlled local development environment with `AI_SIGNAL_DEBUG=true`; never enable it in a deployed/live environment.
- Environment files, token files, credentials directories and common local secret files are excluded by `.gitignore`. This is a safeguard, not proof that no secret was ever committed.
- The GitHub diagnostics workflow requests read-only `contents` permission.
- SQL values must use parameter binding. The legacy SQLite `Database.insert` helper now validates table and column identifiers against a strict allowlist-shaped syntax before interpolating identifiers.

## Security issues still requiring integration work

- Audit all historical commits for accidentally committed credentials; rotate any exposed token or key. Do not paste secrets into chat or source code.
- Replace broad wildcard imports from settings with explicit configuration imports where practical.
- Review Telegram/Bale request exception handling so request URLs containing bot tokens can never appear in logs or tracebacks; never log raw provider response bodies without redaction.
- Verify file permissions for databases, backups, logs and runtime configuration on the deployment host.
- Add dependency vulnerability scanning and secret scanning to CI, with pinned and reviewed tooling.
- Review every SQL construction path, not only the legacy insert helper; keep user-controlled values parameterized.
- Add authentication, authorization, rate limits and audit logging before exposing any network API.
- Validate outbound destinations and provider URLs to prevent SSRF; restrict file paths accepted for document/chart publication.
- Test backup restoration, credential rotation and incident recovery.

## Release gate

No production/live deployment until the outstanding items above are reviewed and tested. These controls do not certify the application as secure. No real or simulated order execution is permitted.
