# Signal lifecycle, journal and market sentiment

## Architecture boundary

The signal engine owns signal creation, source attribution, structural levels,
lifecycle monitoring, persistence and report generation. Telegram/Bale are
separate future applications/adapters. This repository exposes data and report
interfaces; it does not contain the bot user interface or credentials.

No broker execution is permitted. Lifecycle events are analytical observations
of published signal levels, not real fills.

## Structural targets

A signal may have TP1, TP2 and TP3 only; fewer targets are valid. Targets
must be drawn from confirmed, relevant support/resistance structure in the
trade direction, ordered from nearest to farthest. Never invent fixed-distance
or percentage targets to fill missing levels. If fewer than three valid
structural levels exist, publish only those available. If no valid target
exists, reject the candidate. The provisional allocation for three targets
is 40/35/25; one target receives 100%, two receive 50/50. These weights are
configurable and require empirical validation.

## Journal requirements

Each signal record stores: stable signal ID, timestamp, market/symbol, BUY/SELL,
timeframe, entry, stop, all target prices and allocation weights, provider/source
identifiers and timestamps, indicator/score evidence, and status. Lifecycle
events store target hits, stop hits, trend-reversal/manual exits, observed price,
time and evidence. Final reports should include outcome in R-multiples, hit rate,
loss rate, expectancy, profit factor, max drawdown, target distribution, asset,
direction, timeframe, source and indicator/parameter cohorts. Monetary P&L must
not be claimed unless actual account size, quantity, fees and fills are known.

## Market sentiment

Alternative.me supplies a public crypto Fear & Greed index. It is not a general
official index for FX, equities, indices, oil or gold. For those markets the
engine may compute clearly labelled internal sentiment proxies from sourced
inputs (breadth, volatility, momentum, volume, credit/rates or positioning).
Never label a composite as an official index or publish it if its required
inputs are missing.

## Print-ready reports

The journal exports Markdown suitable for printing. A later report renderer may
convert the same structured weekly report to PDF/CSV; the source data remains
the SQLite journal.

## Deployment and scheduling

A continuously running process and persistent writable database are required
for reliable lifecycle tracking. GitHub source control or scheduled CI alone is
not a market-data monitor and must not be presented as one. Provider adapters,
scheduler and outbound bot delivery are separate deployment tasks.

## Public sentiment references

- Crypto: Alternative.me publishes a daily Bitcoin/large-crypto Fear & Greed reading and a public API. The index currently represents Bitcoin sentiment rather than a separate official score for every coin; the source attribution must accompany the value.
- U.S. equities: CNN Business publishes a stock-market Fear & Greed Index based on seven market indicators. Automated ingestion is not enabled in this code yet.
- Equity/index volatility: Cboe VIX (S&P 500), VXN (Nasdaq-100) and VXD (Dow) are implied-volatility measures, not direct fear/greed scores.
- Gold and crude: Cboe GVZ and OVX are volatility benchmarks for gold and crude-oil ETFs, not standalone sentiment indices.
- FX: Cboe EVZ is a EuroCurrency volatility index, not a universal forex fear/greed measure. Other FX sentiment should be a labelled internal proxy built from documented inputs such as options risk reversals, positioning and risk-on/risk-off measures.

Only Alternative.me crypto data is currently fetched by this module. The other entries are source references/proxy definitions; provider adapters and scheduled collection remain to be implemented.


## Cross-platform application readiness

The analysis core must remain UI- and vendor-independent. `core/platform_config.py` resolves writable paths and runtime mode from environment variables for local Windows and cloud deployments. The same service layer can later be consumed by a desktop UI, web app or mobile app; those presentation applications must not duplicate scoring, risk or journal logic. Cloud deployment requires persistent storage for SQLite (or a later managed database) and secure secret injection. No API credentials are required by the core itself; optional provider adapters may use public pages, RSS/Atom feeds and unauthenticated public endpoints. A source is enabled only after its terms, reliability, timestamp quality and coverage are checked.

## Chart pattern research

`core/chart_patterns.py` provides confirmed swing pivots, basic double-top/bottom and head-and-shoulders candidates, plus provisional Elliott impulse counts. It returns candle indexes and price coordinates for a future chart overlay. Pattern output is research evidence only and does not create a signal by itself. Elliott counts are inherently ambiguous: the engine must preserve competing counts, label confidence conservatively, record invalidation rules and never present a single count as certain. Complex corrections and diagonal structures are not fully modelled by this first implementation.

## AI assistance roadmap (provider-independent)

AI is an optional analyst assistant, not the authority of the signal engine. Deterministic market-data validation, indicators, structure, score, risk geometry and lifecycle journal must work without a model API key. `core/ai_assistance.py` defines a provider-neutral request/result contract. A provider adapter may later be local or hosted, but must be read-only and return evidence, source references, uncertainty and confidence. The service forces human review and marks publication authorization and execution as false.

Planned AI tasks:
1. Explain each signal in Persian from the exact frozen analysis snapshot; separate measured facts, calculated indicators and interpretation.
2. Challenge a candidate by finding contradictory timeframes, nearby invalidation levels, weak liquidity, stale inputs, missing confirmations and counter-scenarios.
3. Explain chart-pattern and Elliott candidates, compare alternative counts and list invalidation levels; never assert a unique Elliott count.
4. Summarize public news and macro events with source/time, affected asset classes and above/below/inline scenarios; never invent consensus or claim market pricing without evidence.
5. Summarize journal performance by asset, direction, timeframe, source, score band, indicator and parameter cohort; identify recurring failure modes.
6. Flag suspicious data (gaps, duplicates, outliers, stale candles and inconsistent providers) before any AI narrative is trusted.
7. Assist parameter research only after reproducible historical tests exist; it must not tune on the final holdout set or silently change live weights.

No AI result can independently create a signal, change SL/TP, publish to Telegram/Bale, close a position or place an order. AI commentary is stored beside the immutable original signal snapshot, not over it. Every generated claim must link to source data or be labelled as interpretation. Without a configured provider, deterministic analysis continues and AI is reported unavailable.

## Product architecture: one engine, multiple clients

The Python analysis engine is the single source of truth. A versioned backend API will expose authentication, read-only market snapshots, signal lists/details, journal events, preferences, reports and health status. Client applications must not duplicate scoring or risk rules:
- Web client: responsive dashboard, charts, filters, signal details and journal.
- Windows client: desktop shell around the same API contracts; local mode can use the same Python core and local database.
- Android and iOS: mobile clients consuming the same authenticated backend API; push notifications are delivery only, not a second analysis engine.
- Cloud: containerized worker/API, persistent database, cache, scheduler, encrypted secrets, backups, monitoring and restart policy. GitHub Actions is CI, not a permanent market-data worker.

Recommended order: stable data contracts and journal migrations; service/API boundary and authentication; web dashboard; cloud deployment and persistent storage; Windows packaging; Android/iOS clients; notification adapters. Keep provider adapters, bot applications and client UIs separate from the analysis core. Select a cloud vendor and mobile framework only after resource, cost and deployment constraints are assessed.

## Project reporting cadence (independent deliverables)

The project maintains six separate reporting periods; each report covers only
its own period and is not replaced by a shorter-period report:
- Weekly: concise work-progress outcome, completed changes, tests/CI, blockers
  and next priorities.
- Every 14 days: independent technical review of architecture, implementation
  quality, integration gaps and unresolved risks.
- Monthly: independent product and market-data coverage review, journal and
  signal-quality statistics when sufficient real observations exist.
- Quarterly: independent performance/reliability review, parameter and source
  assessment, and roadmap reprioritization.
- Every six months: independent strategic review of market coverage, platform
  readiness, operating cost and technical debt.
- Annually: independent full-year review, evidence-based outcomes, major
  failures/lessons and next-year roadmap.

The canonical period definitions and report IDs are in
`core/reporting_plan.py`. This is a specification/helper, not an active
scheduler or automatic delivery: scheduler persistence, report generation from
repository/CI/journal data, and messaging delivery still need deployment wiring.

## Market microstructure and scan telemetry

The analysis checklist explicitly includes:
- Order Book: bid/ask depth, spread, imbalance and depth quality, with venue
  and timestamp. Do not compare unlike venue snapshots as if consolidated.
- Open Interest (OI): outstanding derivatives contracts, source, contract
  type and change over time.
- Funding Rate: current and historical funding, venue, settlement interval and
  sign convention.
- Volume Profile: volume by price, Value Area, Point of Control and profile
  window; distinguish exchange volume from aggregated estimates.
- On-chain Data: network transfers, exchange flows, active addresses and other
  sourced chain metrics. Transfers alone do not prove buying or selling.
- Market Activity: traded volume, trade count, volatility, turnover and
  participation/breadth where the source supports them.
- Scan timestamp and scan frequency: when each instrument/venue was last
  checked, intended cadence, observed latency and stale-data status.

These fields are not universally available for every asset class. OI and
Funding Rate apply mainly to derivatives; on-chain metrics apply to supported
blockchains; order-book depth is venue-specific. Missing or stale fields must
be reported as unavailable, never fabricated or silently treated as zero.


## Daily whale, macro-news, watchlist and investor-attention monitoring

### Whale activity
`core/whale_activity_report.py` builds a de-duplicated daily digest from
source-normalized observations. It separates exchange inflows/outflows from
unknown transfers and preserves source labels and risk flags. A transfer to an
exchange can indicate potential deposit/sell capacity, but it is not proof of a
sale; an outflow is not proof of a purchase. Actual buy/sell classification
requires trade-level evidence from a reliable source. Wallet labels, entity
ownership and suspicious-activity flags must retain source attribution and
confidence. Current modules normalize and summarize supplied observations;
continuous multi-chain and cross-exchange collection is not yet connected.

### Macro speakers and policy events
The economic calendar keyword set now includes speeches, remarks, testimony,
press conferences and senior officials, in addition to rate decisions and
macro releases. Calendar coverage is still limited by what the upstream public
feed actually publishes; a keyword cannot discover events absent from that
feed. A separate verified public-speaker schedule/news adapter is required for
comprehensive tracking of heads of state, central-bank governors and the
Federal Reserve Chair. Alerts should identify the speaker, institution, topic,
scheduled time, source, exposed markets and conditional scenarios, not
fabricate unscheduled remarks or forecasts.

### Morning cross-asset watchlist
`core/market_watchlist.py` ranks supplied observations for a research-only
watchlist across crypto, FX, equities, indices, energy and precious metals.
It may use relative volume, volatility percentile, absolute momentum, liquidity
and data quality. Its output is WATCH_ONLY: it does not create a signal, require
a trade or change the score engine. The configured morning scan time and
asset universe must be applied by the future persistent scheduler. Concrete
stock coverage remains pending exchange/provider validation.

### Investor search attention
`core/investor_attention.py` stores provider-attributed search-interest
observations (including Google Trends when a compliant source adapter is
available) and reports changes against a baseline. Search activity is an
attention measure, not a buy/sell indicator. It can rise because of fear,
negative news or curiosity. Cross-provider agreement is labelled as attention
breadth only and has zero signal-score effect. ChatGPT does not expose a
verified public per-asset search-volume series in this implementation; do not
invent one or treat private prompts/conversations as aggregate market data.
A provider must supply timestamp, region, query definition, baseline,
methodology and source URL before an observation is accepted.

All four capabilities remain research/context layers. They must not
automatically create signals, publish a trade recommendation or execute orders.
