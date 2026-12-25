# Historical Market Data Pipeline (R&D)

## Scope and safety
- Research/backtesting data only. No live trading, paper orders, or order placement.
- All work is confined to the `development` branch.
- Source interval is 15 minutes. Derived intervals: 30m, 1h, 2h, 4h, 6h, 8h, 12h, 1d.
- The 15m series is retained as raw analysis input; it is not a user-facing signal timeframe.
- Target historical window: 2024-01-01 through 2026-12-24 inclusive, subject to provider publication timing.

## Source isolation
Every provider and market class has its own directory, manifest, and provenance. Never concatenate candles from different exchanges or broker feeds into one homogeneous price series.

| Market | Source | Directory | Semantics |
|---|---|---|---|
| Crypto spot | Binance Vision monthly/daily archives | `data/historical/binance_vision/` | Exchange-traded spot OHLCV |
| Crypto spot candidate universe | Binance Vision | `data/historical/binance_vision_100/` | Separate 100-symbol cohort; history availability must be proven per symbol |
| Crypto partial legacy | Gate.io Spot API | `data/historical/gate/` | Separate exchange cohort; preserve existing 90,000 candles |
| FX, metals, energy, indices, equities | Dukascopy public data via dukascopy-node | `data/historical/dukascopy/` | Bid OHLC; volume units explicitly recorded; FX/CFD volume is provider/tick volume, not consolidated exchange volume |

Bybit V5 was tested but returned HTTP 403 from the hosted runner. Binance live Spot REST returned HTTP 451 from the hosted runner; do not loop on these permanent blocks. Binance Vision archives are the historical path.

## Canonical candle fields
- `timestamp`: UTC candle open time, Unix seconds in stored normalized datasets.
- `open, high, low, close`: numeric prices.
- `volume`: numeric provider volume with explicit `volume_semantics` and `volume_units` in the manifest.
- Each manifest records provider, market class, instrument, interval, date range, price side, volume semantics, files, retry state, and validation status.

## Checkpoint and retry rules
1. Download bounded monthly/daily files and persist each completed unit atomically.
2. Keep a manifest checkpoint after each successful file.
3. Retry transient network errors with exponential backoff and respect Retry-After.
4. A missing daily archive is not permanently complete: recheck it on a later collection run because providers publish daily archives after the trading day.
5. A 403/451 or provider-retention limit is a source-level block, not a transient request failure. Preserve progress and switch provider rather than retrying indefinitely.
6. Re-downloading a completed source file overwrites it atomically so corrected candles replace stale values.
7. Dedupe on timestamp, keep the latest provider correction, and record the duplicate count.

## Validation gates
- Verify archive integrity (ZIP test) and SHA-256 where the provider supplies a checksum.
- Verify CSV shape, numeric finite values, positive OHLC prices, nonnegative volume, and OHLC consistency.
- Verify UTC timestamp alignment and sorted unique timestamps.
- For 24/7 crypto spot, validate expected 15m coverage and every 15m interval.
- For FX, equities, indices, and commodity CFDs, do not treat weekends, holidays, or session closures as missing candles. Validate against the instrument's trading calendar and report unexplained in-session gaps separately.
- Resample only complete 15m buckets; open=first, high=max, low=min, close=last, volume=sum.
- Derived candles must be aligned to UTC interval boundaries and must not include source bars from after their close time.
- Structural checks passing is not approval for backtesting. A separate anti-lookahead review and strategy-level validation are required.
- For crypto symbols listed after the common start date, classify history as a separate partial-history cohort. Validate uninterrupted 15m coverage from each symbol's first available candle through the common end date; do not mark pre-listing months as missing candles or fabricate data.
- Manifests must distinguish full-history, partial-history, and genuinely incomplete symbols, and record each symbol's actual first/last candle and expected/actual 15m row counts. Partial-history data may pass structural validation while remaining ineligible for tests that require the full common lookback.

## Asset universe policy
- Crypto universe: currently trading USDT spot pairs, ranked by liquidity, with stablecoins, leveraged tokens, tokenized equities, wrapped/derivative representations, and low-quality low-liquidity game/microcap assets excluded. Each symbol must pass archive-availability and historical-coverage checks before joining the full-history cohort.
- FX: 19 major/cross pairs, with instrument IDs verified against the Dukascopy instrument catalogue.
- Other instruments: gold, silver, platinum, palladium, copper, Brent, WTI, natural gas, diesel, major equity indices, and a liquid US equity watchlist.
- Assets with shorter histories remain in a separately labeled partial-history cohort; do not backfill fictional candles.

## Continuity
GitHub Actions checkpoints to `development` and uploads artifacts. The repository default branch is currently `main`; GitHub scheduled workflows only execute when their workflow file exists on the default branch. The daily cron is therefore configured in the development workflow but will not fire until the default-branch setting is changed with explicit approval. Push-triggered and manually dispatched runs on development remain available.
