# Multi-market live data — actual coverage and integration requirements

## Current runtime coverage

The active application currently wires these read-only market-data sources:

| Provider | Asset class / venue | Current role | Runtime status |
|---|---|---|---|
| Tabdeal | Crypto spot | Primary exchange client / market data | Configured in application path; reachability depends on network and API endpoint |
| Binance Public | Crypto spot | Public fallback and symbol/candle source | Adapter present and wired |
| Bybit Public | Crypto spot | Public fallback and symbol/candle source | Adapter present and wired |
| CoinGecko | Crypto market-cap ranking | Universe ranking, not execution or OHLCV source | Adapter present for symbol ranking |

**Not connected in the active runtime:** spot FX, broker FX, individual equities, equity indices, metals, energy/soft commodities and exchange-traded futures. TradingView and Alpari are catalogued as references, not verified automated feeds. The existence of a source entry or a symbol list does not mean live ingestion is operational.

## Target market coverage

- Crypto: spot first; derivatives only as a separate market type with funding, open interest, contract and liquidation metadata.
- Forex: major, minor and selected liquid crosses; broker-specific symbols and trading sessions must be mapped.
- Equity indices: Dow Jones, S&P 500, Nasdaq 100, DAX and other approved indices; distinguish index cash, futures and CFDs.
- Equities: start with explicitly selected liquid exchange-listed symbols; retain exchange, currency, corporate-action and session metadata.
- Metals: gold and silver spot/CFD/futures kept distinct.
- Energy and commodities: crude oil, natural gas and approved benchmark contracts with expiry/roll metadata.
- Rates/bonds: benchmark yields and futures where a reliable timestamped feed is available.

## Provider integration policy

No source is activated merely because its website is public. Before enabling a provider, verify:
- official API or documented feed, current terms and redistribution rights;
- whether data is real-time, delayed, indicative or end-of-day;
- API authentication, rate limits, retention and geographic restrictions;
- supported asset classes, instruments, intervals and historical depth;
- timestamp timezone, candle boundaries, closed-candle semantics and revisions;
- bid/ask availability, volume meaning, contract multiplier, tick size and quote currency;
- service uptime, error behavior, retry rules and health checks.

Potential provider families to evaluate, not claims of current connectivity:
- FX: OANDA, broker-native feeds, Twelve Data and other documented market-data APIs.
- Equities/indices: exchange-authorized feeds and documented vendors such as Twelve Data, Finnhub, Alpha Vantage or broker APIs; entitlements and delay vary.
- Metals/energy/futures: broker or exchange-authorized feeds with explicit contract specifications and expiry handling.
- Crypto: current public exchange adapters; add derivatives feeds only as separate adapters.

Unofficial scraping, undocumented TradingView endpoints and stale web pages are not production data sources.

## Canonical candle and quote contract

Every provider adapter must normalize to a common structure:
- `market`, `asset_class`, `venue`, `provider`, `symbol`, `canonical_symbol`, `instrument_type`;
- `timestamp_utc`, `timeframe`, `is_closed`, `retrieved_at_utc`;
- OHLCV values and volume unit; bid, ask and quote currency when supplied;
- `contract_multiplier`, `tick_size`, `lot_size`, `expiry` and session/calendar metadata when applicable;
- source quality, delay classification and raw-payload/content hash.

Do not convert missing volume into zero, infer a contract multiplier, or treat a forming candle as closed.

## Synchronization and quality gates

- Store source timestamps in UTC while preserving original timezone/session metadata.
- Align cross-market observations by event time, not by row number.
- Record market holidays, daylight-saving changes, overnight sessions and futures roll dates.
- Detect duplicate/out-of-order timestamps, gaps, stale prices, impossible OHLC, non-finite values and source divergence.
- Keep provider-specific raw data immutable; normalized data is reproducible from raw records.
- Cross-market analysis must report overlap coverage and missingness; never forward-fill through closed sessions without an explicit rule.
- If providers disagree beyond a configured tolerance, mark the observation conflicted and block dependent signals.

## Enablement status

The first practical integration milestone is a provider coverage dashboard/report that shows each asset class, source, instruments, timeframes, last successful retrieval, delay class, candle gaps and error rate. Until those checks pass, the market remains research-only or unavailable to the signal scanner.
