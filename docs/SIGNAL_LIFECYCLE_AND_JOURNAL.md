# Signal lifecycle, journal and market sentiment

## Architecture boundary

The signal engine owns signal creation, source attribution, structural levels,
lifecycle monitoring, persistence and report generation. Telegram/Bale are
separate future applications/adapters. This repository exposes data and report
interfaces; it does not contain the bot user interface or credentials.

No broker execution is permitted. Lifecycle events are analytical observations
of published signal levels, not real fills.

## Dynamic targets

Targets are a variable-length ordered list of structural support/resistance
levels. A signal may contain one, two, three or more targets (including labels
such as TP0 when explicitly supplied). Do not manufacture targets at fixed
multiples of risk when meaningful structure is absent. Each target has a price
and an optional close-allocation percentage. Allocations must sum to at most
100%; any unallocated remainder stays open until a later target, stop, or
manually recorded invalidation. The former 40/35/25 split is only a provisional
three-target allocation, not a mandatory rule and not a universal optimum.

For long/BUY and short/SELL, target and stop crossings are evaluated in opposite
directions. If a single sampled price update implies both a stop and target
crossing, stop takes precedence as a conservative ambiguity rule. Candle-level
backfill should use OHLC ordering or conservative stop-first handling.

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
