# Economic calendar and whale-flow research
Status: design only; no trading or backtest execution.

## Economic events
- Read a trusted economic calendar with event ID, UTC release time, currency, importance, forecast, previous, actual, source and last update.
- Alert 30 minutes before high-impact releases (Fed rate decisions, CPI, employment); deduplicate and handle reschedules, time zones and missing forecasts.
- Describe conditional scenarios above/below/at consensus and possible USD, yields, gold and crypto reactions; never claim deterministic direction. Distinguish forecast from released actual and revisions.
- Map affected assets and explain uncertainty; do not infer crypto direction from a single macro release. Flag stale or unavailable data; no fabricated values.
- Keep event risk separate from technical score until historical validation; record event and scenario in signal journal and Telegram/Bale.

## Whale and cross-exchange research
- First inspect existing automations and available data; do not assume access or duplicate them.
- Evaluate large transfers, exchange inflows/outflows and unusually large spot volume with source, timestamp, asset, size and confidence. Transfers are not proof of buying or selling; label internal transfers and unknown attribution.
- Compare synchronized Binance, Bybit, OKX, MEXC and Tabdeal prices/volume where available; account for quote currency, latency, liquidity and outages. Early signals require confirmation, not guaranteed predictions.
- Deduplicate events and avoid double counting existing volume/liquidity and smart-money score. Initially show evidence and warnings separately; only change scoring after validation.
- Test missing/stale feeds, duplicate events, time alignment, forecast leakage and contradictory evidence. Use read-only data only; no order execution.
- Preserve the provisional 100-point scoring table and 70 threshold pending historical, walk-forward and out-of-sample validation.
