# Research sources and future markets

- Arkham: https://arkm.com/ and https://arkm.com/api/docs/use-cases/traders/inflow-outflow-monitoring — entity labels, transfers and exchange flows; API access and costs must be checked.
- Whale Alert: https://developer.whale-alert.io/api-account/documentation — authenticated alerts API; subscription may be required.
- GeckoTerminal: https://api.geckoterminal.com/docs/index.html — public DEX pool trades, limited rate; a large swap is not proof of a whale identity or portfolio intent.
- Trading Economics: https://tradingeconomics.com/api/calendar.aspx — economic calendar; point-in-time access and licensing must be verified.

Transfers are not purchases. Separate observed swaps, transfers, exchange flows and inferred intent; do not infer what a whale did not buy from missing data. Exclude internal transfers when known; label attribution confidence, coverage, timestamp, currency and source. No double counting or automatic score boost.

Event recency is an uncalibrated time-decay proxy, not a measured percentage of price impact. Calibrate per event and asset using historical returns, volatility, surprises and out-of-sample tests. Preserve release time, observation time, original consensus and actual, revisions, source and availability; never use future revisions in historical signals.

Future universe: forex and US Nasdaq-100, S&P 500 and Dow Jones Industrial Average. Index levels are not tradable instruments; map provider-specific symbols and sessions explicitly. Keep disabled until data quality and historical coverage are validated.

Backtest design: persist immutable point-in-time snapshots, source and ingestion times, event IDs, market sessions and versioned parameters. Use atomic resumable chunks and a manifest; no future information, no live orders. Missing data must remain missing. Historical whale coverage may be incomplete; report coverage and exclude unavailable features rather than fabricate them. Compare baseline versus context and walk-forward/out-of-sample; do not run a backtest until separately requested.
