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
