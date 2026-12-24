"""Market data source catalogue and provider roles.

TradingView is the broad symbol-discovery/market-reference catalogue.
Alpari is an additional broker-side Forex quote/reference source.
Neither entry implies an authenticated API, unrestricted redistribution,
or that a market is enabled for signal generation.
"""
MARKET_DATA_SOURCES = {
    "tradingview": {
        "name": "TradingView",
        "url": "https://www.tradingview.com/",
        "role": ("symbol_discovery", "charts", "market_reference"),
        "markets": ("forex", "stocks", "indices", "crypto", "commodities", "futures"),
        "live_data_note": "Exchange entitlements may be required; some feeds are delayed.",
        "enabled_for_automated_ingestion": False,
    },
    "alpari": {
        "name": "Alpari",
        "url": "https://alpari.com/",
        "role": ("forex_broker_reference", "contract_specs"),
        "markets": ("forex", "indices", "metals", "commodities", "stocks"),
        "live_data_note": "Broker symbols, account availability and platform terms require validation.",
        "enabled_for_automated_ingestion": False,
    },
}

# Stock coverage is a separate research category; concrete tickers are added
# only after exchange, symbol, currency, session and data-source validation.
STOCKS_UNIVERSE = {
    "status": "research_only",
    "symbols": (),
}
