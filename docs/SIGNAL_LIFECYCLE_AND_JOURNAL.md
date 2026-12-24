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
exists, reject the candidate. Target allocation uses configurable relative priority weights (default 3:2:1),
not fixed percentages. TP1 must receive the largest relative allocation, TP2
the next, and TP3 the smallest; percentages are normalized to 100 only when
a theoretical allocation is calculated. One target receives 100%; two targets
use the configured first-two priority weights.

## Journal requirements

Each signal record stores: stable signal ID, timestamp, market/symbol, BUY/SELL,
timeframe, entry, stop, all target prices and allocation weights, provider/source
identifiers and timestamps, indicator/score evidence, and status. Lifecycle
events store target hits, stop hits, trend-reversal/manual exits, observed price,
time and evidence. Final reports should include outcome in R-multiples, hit rate,
loss rate, expectancy, profit factor, max drawdown, target distribution, asset,
direction, timeframe, source and indicator/parameter cohorts. Monetary P&L must
not be claimed unless actual account size, quantity, fees and fills are known.

## Fixed-age follow-up of every published signal

This is separate from the calendar-based weekly/monthly project reports. Every
confirmed-published signal is evaluated at four ages measured from its own
publication timestamp: 7 days, 30 days, 90 days and 365 days. The report cohort
is defined by signal issue time, not by the date on which a signal happened to
close.

For each horizon, only TP/SL/reversal events timestamped at or before the exact
deadline count. The journal stores price observations so a signal still open
at the deadline can be marked to the last observed price at or before that
deadline. A later quote or later TP/SL touch must never be backdated into an
earlier horizon. The review records TP1/TP2/TP3 hits, SL status, open-at-horizon
status, realized R, unrealized mark-to-market R, total R where measurable, and
the observation timestamp. Missing observations remain unknown, not zero.

The USD 1,000 starting portfolio is applied to actual published-signal
outcomes. Reports show gross profit and compounded gross profit separately.
Gross profit uses each signal's recorded USD stop-risk multiplied by realized R.
The illustrative compounded-gross scenario scales each recorded stop-risk
proportionally by current equity relative to starting equity. Commission,
spread, slippage, funding, conversion and taxes are not deducted; the report
must state that costs were not calculated. These are analytical reconstructions,
not broker fills or actual account returns. Missing recorded position sizing
means dollar results remain unavailable. No fixed 2% account-risk assumption,
synthetic signals or arbitrary entry/exit prices are permitted.

## Public no-key market microstructure references

The initial browser-first source shortlist is:

- Swiftedge: free order-book heatmaps, trades and footprint views without an
  account or API key. Its books are public perpetual-futures books from
  Hyperliquid and Lighter, not the native order books of the underlying stocks,
  spot FX, CME futures or physical commodities.
- Swolecharts: no-login crypto derivatives dashboards for open interest,
  funding, liquidations, volume and liquidity heatmaps.
- Marketlight: public crypto derivatives charts and keyless JSON for documented
  open-interest, funding, liquidation and sentiment endpoints. Its site lists
  order-book depth as a dataset, but the currently documented public JSON
  endpoints do not establish an order-book-depth endpoint; do not assume one.
- Xoomar: public cross-market dashboards including COT, whale positioning,
  macro data and crypto derivatives; its JSON access is also described as
  keyless.
- CME Group: official public daily/weekly/monthly futures volume and open
  interest reports. These are end-of-day/preliminary or delayed reports, not a
  live order book.
- CFTC COT: official weekly large-trader positioning for reportable futures
  markets. It is not intraday order-book data.
- Basis: free crypto session volume profile with POC/VAH/VAL and no account.
  Bar-volume approximations must be distinguished from trade-at-price profiles.
- Quant View: browser volume profiles; exact trade-level profiles are available
  for crypto in its order-flow area, while spot FX has no centralized exchange
  volume profile.

There is no single free no-key source that supplies genuine order-book depth,
open interest, funding and volume-at-price across all 19 FX pairs, equities,
indices, metals and energy. Spot FX is decentralized; a futures/perpetual book
that tracks EURUSD or gold is a venue-specific proxy, not the entire market.
Use exchange-native data where possible, label each venue and timestamp, and
report unavailable fields rather than fabricating them.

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


## Active-source monitoring requirements

The whale report is not meant to be a passive list of user-supplied observations.
The intended monitor must periodically inspect the configured public sources:
Arkham for entity labels and large-wallet context, Whale Alert for large
transaction alerts, public Dune dashboards for aggregate on-chain cohorts, and
GeckoTerminal for public DEX trade/pool context. Filter toward large and
institutional/entity-labelled wallets; small-wallet noise must not dominate the
digest. Preserve source, URL, timestamp, chain, asset, USD notional, wallet/entity
label and label confidence where available. Deduplicate cross-posted transactions.
Never interpret an exchange deposit as a confirmed sale or an exchange withdrawal
as a confirmed purchase. A transfer is not a trade.

Macro/news monitoring must poll Forex Factory plus official central-bank
publication/event pages (initial source catalogue: Federal Reserve, ECB and Bank
of England). Calendar entries and speeches need source URL, publication time,
retrieval time, affected currencies/assets and a concise scenario briefing.
A keyword hit in the Forex Factory calendar alone is not comprehensive speaker
coverage.

Important implementation status: the source catalogue and normalized report
contracts are defined, but the Arkham/Whale Alert/Dune/GeckoTerminal web
collectors and the additional official-news page collectors are not yet wired
to a persistent scheduler. Do not describe this as continuous live monitoring
until those collectors, retry/deduplication, source terms, persistence and
delivery are deployed and verified.


## Large-wallet selection policy

The normalized whale digest now classifies sourced wallet balances: below
USD 10 million is treated as small and excluded; USD 10–100 million is
classified as large; USD 100 million or more is very large. If wallet balance
is unavailable, a large transfer alone is not proof of a large wallet and is
labelled unverified rather than promoted into the verified large-wallet set.
These thresholds are configurable at the classifier call. The daily Smart
Money automation's named Hyperliquid watchlist remains a separate discovery
and reporting workflow; its account-level positions and public-source
cross-checks should feed this same normalized evidence contract when integrated.
