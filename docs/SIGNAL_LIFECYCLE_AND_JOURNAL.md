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
