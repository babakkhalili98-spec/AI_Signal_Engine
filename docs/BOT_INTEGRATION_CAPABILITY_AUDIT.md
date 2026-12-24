# Capability audit — bot integration readiness
Date: 2026-12-24
Branch audited: development
Scope: AI_Signal_Engine only. No changes to main. No exchange orders or simulated orders.

Status meanings: IMPLEMENTED = code and tests exist; PARTIAL = some code exists but requested behavior is incomplete or not wired end-to-end; MISSING = no operational implementation found; BLOCKED = implementation depends on an external prerequisite.

| Capability | Status | Evidence / gap |
|---|---|---|
| Signal lifecycle journal, permanent ID, event history and invalidation reason | IMPLEMENTED / PARTIAL | core/signal_lifecycle.py now generates opaque permanent IDs when omitted, preserves caller IDs, records idempotent lifecycle events and supports explicit invalidation with a required reason code, explanation and evidence. End-to-end publication idempotency and integration with all signal producers still require verification. |
| Signal performance counts, win/loss/breakeven/invalid, per symbol/timeframe | PARTIAL | UTC calendar cohorts exist for daily/weekly/monthly/quarterly/semiannual/annual reports; invalid and expired/cancelled outcomes are now separated from open/closed. Indicator/regime statistical reporting and journal-service/API wiring remain incomplete. |
| Gross fixed-size and compounded gross capital scenarios | IMPLEMENTED / PARTIAL | $1,000 baseline, separate fixed gross and compounded gross scenarios, and peak-to-trough drawdown in USD/percent are now exposed by core/journal_performance.py and calendar-period reports. Dollar output correctly remains unavailable without recorded stop-risk/position size. End-to-end journal integration and period export remain partial. |
| Net P&L with configurable commission/spread/slippage/funding | PARTIAL | RnD/RESUMABLE_BACKTEST_PLAN.md specifies cost model; live journal report clearly excludes costs. Need implemented cost scenarios and assumptions, not an implied net value. |
| Maximum drawdown in R and USD/equity terms | PARTIAL | Fixed-size and compounded gross equity peak-to-trough drawdown in USD/percent are implemented in the capital-scenario primitive. Weekly journal R drawdown and unified report/export integration still need reconciliation and regression coverage. |
| Walk-forward and untouched OOS gate | IMPLEMENTED / PARTIAL | RnD/walk_forward_validator.py and tests exist; resumable historical runner and leakage/purging integration remain incomplete. |
| Resumable historical backtest scheduler/ledger | MISSING | RnD/RESUMABLE_BACKTEST_PLAN.md explicitly says prepared, not scheduled or executed. |
| Signal-to-signal comparison | PARTIAL (first service added) | `core/signal_comparison.py` now compares normalized snapshots and reports observed field/tool differences separately from explicitly untested hypotheses. It is not yet wired to the shared API or backed by matched-cohort causal tests. |
| Indicator effectiveness by symbol/timeframe/regime with statistical uncertainty | PARTIAL | journal aggregates indicator evidence and DNA tracks sample sizes; no complete calibrated significance/uncertainty report by regime was verified. |
| Asset DNA, per instrument/timeframe, sample confidence | PARTIAL | RnD/dna_engine.py, external registry and knowledge files exist. Version history, completeness score, directional bias and regime-conditioned behavior require end-to-end verification. |
| R&D hypotheses, cross-asset correlation and lead/lag | PARTIAL | research database/engine and recurring-pattern policy exist; automated validated research pipeline and bot-ready evidence reports remain incomplete. |
| Dynamic scoring infrastructure | PARTIAL | canonical score engine and DNA selection exist; dynamic adaptation must remain disabled until evidence gates and OOS acceptance are satisfied. Analytical score is not win probability. |
| Versioned shared bot API | MISSING (transport) / PARTIAL (specification) | docs/SHARED_CLIENT_API_CONTRACT.md defines read-only v1 resources, but explicitly states there is no deployed HTTP API or clients. |
| AI-assisted R&D | PARTIAL | core/ai_assistance.py and tests exist; provider is optional and outputs cannot authorize execution/publication. Hypothesis-to-experiment-to-evidence workflow needs wiring. |
| No-order safety boundary | IMPLEMENTED | lifecycle and AI-assistance tests/documentation prohibit order execution; retain this boundary in all new interfaces.

## Work completed in this audit pass
- Reviewed the existing shared API contract, lifecycle journal, performance report, capital scenarios, backtest engine, walk-forward validator, DNA engine, research engine/database/reporting, recurring-pattern research policy and their tests.
- Preserved existing implementations; added gross equity drawdown, explicit invalid/expired/cancelled classification, permanent signal ID generation and auditable invalidation events, with regression tests. No replacement engine or order-capable API was added.
- Identified the next implementation gates below.

## Ordered implementation gates
1. Data integrity and resumable backtest foundation: complete source-specific history, immutable run manifest, atomic chunk checkpoints, unique chunk ledger, candle closure/gap checks, no-lookahead tests.
2. Reporting contract: calendar periods (daily, weekly, monthly, quarterly, semiannual, annual), explicit invalid/unknown/breakeven classification, gross fixed and gross compounded scenarios, configurable net cost scenarios, equity curve and max drawdown; breakdown by asset/timeframe.
3. Signal comparison and indicator effectiveness: observed facts separated from hypotheses; minimum sample thresholds, confidence intervals and multiple-comparison caution.
4. DNA versioning/completeness and regime-conditioned profiles; no automatic production promotion.
5. R&D hypothesis lifecycle and cross-asset lead/lag tests; evidence for and against; only validated findings exported.
6. Read-only API v1 facade and transport adapter, contract tests, auth/TLS/rate limiting before remote exposure.
7. AI R&D orchestration that proposes experiments but cannot promote rules or publish signals.

## Acceptance and safety rules
- Preserve existing working code; change only the smallest relevant surface and add regression tests.
- Work only on development.
- All timestamps UTC and all source/venue provenance explicit; never mix providers into one candle series.
- Historical tests are chronological, use only information available at decision time, and retain an untouched OOS segment.
- Scores are analytical scores, never presented as calibrated win probabilities unless separately calibrated and validated.
- No live or simulated order creation, submission, modification or cancellation.
- Do not claim a capability is complete until implementation, tests and data-backed verification pass.
