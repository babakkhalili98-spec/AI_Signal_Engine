# Engine and Bot Readiness Audit

- Audit branch: `development`
- Audited commit: `934a4ae398b7fdb782075af214005a52ade24b41`
- Scope: signal creation/persistence, identifiers, lifecycle/events, results/performance, recovery, publication, DNA/R&D, and read-only Bot_Bale integration.
- This is a source-code audit. Runtime behavior remains subject to the integration tests listed below.

## Executive summary

The repository already contains substantial signal journaling, lifecycle tracking, performance reporting, DNA/R&D modules, and a bot-oriented JSON publication snapshot. These capabilities must be reused rather than duplicated.

The engine is **not yet ready for a real Bot_Bale connection**. The principal blockers are the split persistence paths and the lack of durable lifecycle storage in the current GitHub Actions publisher. There is no deployed HTTP API in this branch; the shared-client API document is a design contract only.

## Confirmed architecture

| Concern | Existing implementation | Audit observation |
|---|---|---|
| Signal analysis | `signal_engine/signal_engine.py`, scanner path in `core/scanner.py` | Main analysis implementation exists; `core/signal_engine.py` is a compatibility import. |
| Main signal persistence | `core/database_manager.py`, `signals` and `signal_journal` | `save_signal_v2` validates the pre-issuance report, data-quality flag, rationale, identity and risk levels. |
| Lifecycle identity/events | `core/signal_lifecycle.py` | Separate SQLite journal supports opaque IDs, price observations, lifecycle events, invalidation, reversal close, horizon review and summaries. |
| Integration facade | `core/signal_journal_service.py` | Facade exists and has focused unit tests; its use by the active scanner/publication path is not established by the current source path. |
| Recovery | `core/signal_recovery_engine.py` | Legacy recovery engine is oriented around open trades and must not be assumed equivalent to analytical signal lifecycle recovery. |
| Performance | `core/journal_performance.py`, lifecycle summary methods | Reporting primitives and tests exist; source-of-truth consistency with the primary signal journal is not yet demonstrated. |
| Publication | `cloud/run_signal_cycle.py`, `published/latest_signals.json`, `published/history/*.jsonl` | Produces a bot-friendly read-only snapshot and daily append-only signal history. |
| Bot API | `docs/SHARED_CLIENT_API_CONTRACT.md` | Design only. The document explicitly says no deployed HTTP API exists. |
| DNA/R&D | `RnD/dna_engine.py`, `RnD/research_engine.py`, `RnD/research_database.py`, `RnD/research_report.py` | Existing research components and evidence standards are present; not all are yet proven to be exposed through a single read-only service. |

## Findings and priorities

### Critical — resolve before Bot_Bale integration

1. **Split signal source of truth.** The primary `DatabaseManager.signal_journal` is keyed by `report_id` and stores a compact outcome state. `SignalLifecycleJournal.signal_journal` is a different schema keyed by `signal_id`, with separate `signal_events` and `signal_price_observations`. The two stores are not shown to be synchronized. A bot could otherwise see a signal from one store while its events/results live in another.
2. **Ephemeral cloud database.** `.github/workflows/cloud-signal-publisher.yml` sets `APP_DATA_DIR` under `${{ runner.temp }}`. Each GitHub-hosted run receives a temporary workspace. The publisher commits JSON snapshots/history, but the lifecycle SQLite database is not persisted between runs by this workflow. Consequently, durable cross-run lifecycle events, observations, recovery and performance cannot be assumed.
3. **No operational read-only API.** `docs/SHARED_CLIENT_API_CONTRACT.md` explicitly describes the API as not yet deployed. Its route examples must not be represented to Bot_Bale as working endpoints.
4. **Outcome/event integration is unproven.** Existing unit tests exercise the standalone lifecycle journal and the primary database outcome updater separately. An end-to-end test must prove that a published signal retains one identity and that subsequent observations/events/results are visible through the same authoritative read path.
5. **Out-of-order observations can mutate lifecycle state.** `SignalLifecycleJournal.process_price` stores a timestamped observation but does not compare it with the latest accepted observation before evaluating TP/SL transitions. A delayed/older quote can therefore be evaluated after a newer quote and create a late event against stale market state.
6. **Idempotency checks do not compare the complete immutable signal.** `record_signal` uses `INSERT OR IGNORE` and checks only symbol, direction, entry and stop when an ID already exists. Reuse of the same ID with a changed timeframe, target set, source or evidence can be silently treated as the original record.

### Important — required for reliable operation

1. **Publication history is not a full lifecycle journal.** `published/history/*.jsonl` deduplicates signal IDs within a daily file and stores publication snapshots. It does not replace durable price observations or event records.
2. **Recovery semantics need separation.** `SignalRecoveryEngine` contains trade-oriented terminology and legacy trade state. It must not be used as proof that analytical signal recovery is correct.
3. **Performance provenance needs an integration gate.** Existing calculations distinguish R-multiples from dollar results and document excluded costs; integration tests must verify cohort membership, unknown/missing sizing, invalid/expired states, and no fabricated zero values against the canonical journal.
4. **Signal identity propagation needs end-to-end coverage.** The scanner, database persistence, publisher, and future API must preserve one immutable ID; `report_id` and `signal_id` must not silently diverge or be regenerated by adapters.
5. **Immutable signal payload comparison is incomplete.** Duplicate-ID tests currently cover a changed entry, but not changed targets, timeframe, source attribution or analytical evidence.

### Complementary — may follow Bot_Bale connection

1. Broader DNA coverage, confidence calibration and sample-size sufficiency.
2. Expanded R&D experiments, cross-asset/lead-lag research, tool effectiveness and signal comparisons.
3. Additional report types and client presentation conveniences beyond the minimum read-only contract.

## Required remediation sequence

1. Choose and implement one authoritative persisted analytical signal/lifecycle record, reusing existing components where possible; provide a migration/compatibility plan rather than creating a parallel journal.
2. Make the active signal publication path persist the signal identity and complete evidence to that source of truth.
3. Ensure lifecycle price observations, events, invalidation and outcomes update the same record family transactionally and idempotently.
4. Establish durable storage for the actual deployment. A temporary GitHub Actions runner directory is not durable storage; do not claim continuous lifecycle monitoring from scheduled CI alone.
5. Add read-only application-service methods over the authoritative store, with stable schemas and pagination.
6. Finalize the Bot_Bale contract from implemented service methods and verified response fixtures. Only then add an HTTP transport if required by the bot deployment.
7. Keep order placement, test orders, broker mutations and trade execution outside the engine-to-bot contract. Bot_Bale is a presentation/client layer only.

## Validation gates

- One signal ID survives analysis -> persistence -> publication -> lookup without change.
- Repeated publication is idempotent and does not create duplicate signals/events.
- Repeated or out-of-order price observations cannot rewrite earlier outcomes or create duplicate events.
- TP/SL/reversal/invalidation transitions preserve a complete event trail and correct terminal status.
- Restart/recovery reconstructs open analytical signals from durable storage.
- Performance summaries reconcile exactly to the canonical signal/event records; missing data remains unknown.
- API contract tests prove read-only behavior and reject any mutation/order route.
- GitHub Actions must run focused tests and the full relevant suite; no feature is marked verified on source inspection alone.

## Safety boundary

The engine and Bot_Bale exchange only analytical/read-only information. No real orders, test orders, position mutations, or execution endpoints are part of this plan. Work is limited to `development`; `main` and repository settings are out of scope.
