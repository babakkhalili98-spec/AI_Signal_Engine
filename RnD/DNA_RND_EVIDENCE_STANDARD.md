# R&D and DNA evidence standard

## Distinct responsibilities

- **R&D** discovers, records and challenges hypotheses. A finding is provisional and may be false, regime-specific or non-repeatable.
- **Research DNA** stores instrument-specific observations and conditional pattern reactions. It is an evidence store, not a declaration that a pattern is profitable.
- **Validated DNA** contains findings that passed the declared data-quality and validation gates for the exact market, symbol, timeframe and context.
- **Production DNA** is the restricted subset explicitly approved for use by live analysis/risk selection. It is not automatically rewritten by new observations.

"DNA confidence" means strength of evidence under stated conditions, not certainty or a guarantee.

## Required identity and context

Every finding must identify:
- market, canonical symbol, venue/provider and instrument type;
- timeframe (30m or higher for signal research), direction and UTC event time;
- session, weekday, UTC hour, trend/volatility/liquidity regime;
- event proximity, related assets and cross-market context where relevant;
- hypothesis ID/version, experiment ID, code commit, data hash and source quality.

Do not pool BUY and SELL, spot and futures, different venues, or materially different regimes without an explicit hierarchical model and a reported pooling decision.

## Evidence lifecycle

1. **OBSERVED** — raw event or outcome passed basic parsing.
2. **RESEARCH_ONLY** — normalized observation saved; no production effect.
3. **CANDIDATE** — enough quality-controlled observations exist to evaluate a hypothesis.
4. **WALK_FORWARD_VALIDATED** — predeclared chronological folds pass.
5. **OOS_CONFIRMED** — untouched out-of-sample data confirms the declared acceptance criteria.
6. **PRODUCTION_APPROVED** — explicit approval record identifies exact scope and effective version.
7. **DEGRADED / RETIRED** — drift, poor performance, stale evidence or changed market structure invalidates prior status.

Transitions must be auditable and reversible. A newly resolved outcome may update research statistics, but cannot silently promote or rewrite production DNA.

## Required evidence metrics

Store at minimum:
- total observations, independent events and effective sample size;
- win/loss/breakeven counts and realized R distribution;
- expectancy, profit factor, drawdown and adverse/favorable excursion;
- confidence interval and uncertainty method;
- walk-forward fold results and untouched OOS result;
- costs, slippage, funding and quote conversion assumptions;
- missingness, source conflicts and timestamp quality;
- multiple-testing family, number of hypotheses and adjusted significance/effect-size criteria;
- last observation, last validation and drift status.

A raw win rate or Pearson correlation alone is insufficient. Report sample size and uncertainty alongside every summary.

## Cross-market DNA

Store directional co-movement, negative correlation, conditional correlation, rolling stability, lag direction, lag duration and uncertainty separately. A leader may change by timeframe, session, event, volatility regime and liquidity. Related-market confirmation is not an independent signal and must never manufacture a BUY/SELL trigger.

## Score-table freeze

The current 100-point scoring table remains unchanged throughout exploration and initial validation. R&D may record alternative weight sets as isolated experiments, but cannot change production weights. Dynamic scoring is considered only after the user and project complete the final agreed backtest pack and independently review the results.


## External research and the gradual path into DNA

The project uses two complementary DNA layers. Do not mix them:

### A. Reference DNA — established external knowledge

A finding from reputable, traceable research may be recorded in the reference DNA library when its mechanism is well-supported or replicated. It must include the exact source, publication date, scope, method, finding, limitations and confidence class. This is the project's accumulated reference knowledge.

Examples of mechanisms that can be stored as conditional reference knowledge:
- unexpected hawkish monetary-policy repricing can support the currency and pressure gold when real yields rise;
- the response depends on the surprise relative to market expectations, not simply on the announced rate level;
- common macro announcements can move several assets simultaneously and create apparent pairwise lead-lag;
- volatility spillovers and return spillovers are distinct;
- cross-asset correlations can change across policy, liquidity and risk regimes.

These are not unconditional trading rules. Preserve counterexamples and scope limitations alongside the finding.

### B. Instrument DNA — evidence learned from this engine's own data

The reference finding becomes an instrument-specific candidate only when the engine tests it on the relevant symbol, venue, timeframe, event class and regime. For example, a literature finding about USD and gold does not prove that every XAUUSD feed, timeframe or event window behaves the same way.

The gradual workflow is:
1. **Discover:** R&D finds a new mechanism, paper, dataset or recurring behavior.
2. **Verify:** check source quality, independent replication, method, sample, publication date and limitations.
3. **Record reference DNA:** if sufficiently established, store the sourced mechanism as external reference knowledge with a confidence class and scope.
4. **Create a testable hypothesis:** define the expected variables, sign, lag, event window, controls and conditions under which it should fail.
5. **Observe slowly:** accumulate point-in-time observations and resolved outcomes. Keep uncertain findings in R&D; no need to rush.
6. **Build instrument DNA:** after sufficient quality-controlled evidence, record the relationship for the exact instrument/context, with sample size and uncertainty.
7. **Validate:** walk-forward and untouched out-of-sample tests, costs and independent review.
8. **Promote carefully:** only explicitly approved, scoped evidence can influence production DNA. No automatic score-table change.

### Evidence labels

- **ESTABLISHED_MECHANISM:** strong theoretical basis and/or convergent evidence across reputable independent sources; safe to preserve as a conditional reference, not as a trading rule.
- **REPLICATED_EMPIRICAL:** independently replicated empirical finding with documented scope and limitations.
- **SINGLE_STUDY:** one credible study; useful research input, not a confirmed general fact.
- **PRELIMINARY:** weak, indirect, non-peer-reviewed or not independently checked; keep in the R&D queue.
- **CONTRADICTED_OR_MIXED:** credible evidence conflicts; store both sides and conditions, do not collapse into one rule.

The source's reputation alone is not enough. Check identification strategy, sample period, market coverage, data frequency, publication/revision date, robustness and conflicts of interest. An internet claim without a traceable source is not DNA evidence.

The external reference registry is separate from the instrument outcome bridge. Reference records must never inflate instrument sample counts or be treated as backtest trades.
