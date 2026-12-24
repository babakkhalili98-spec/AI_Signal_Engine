"""Research universes for FX, US index futures, energy and precious metals.

Provider-neutral identifiers only. No market is enabled until a provider adapter
validates symbol, contract, session, timezone and historical coverage.
"""
FOREX_PAIRS = (
    "EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD",
    "EURGBP", "EURJPY", "EURCHF", "EURCAD", "EURAUD", "GBPJPY", "GBPCHF",
    "GBPCAD", "GBPAUD", "AUDJPY", "AUDCAD", "NZDJPY",
)
US_INDEX_FUTURES = {
    "SP500": {"name": "S&P 500", "cme_root": "ES", "micro_root": "MES"},
    "NASDAQ100": {"name": "Nasdaq 100", "cme_root": "NQ", "micro_root": "MNQ"},
    "DOW": {"name": "Dow Jones Industrial Average", "cme_root": "YM", "micro_root": "MYM"},
}
ENERGY_FUTURES = {
    "BRENT": {"name": "Brent Crude Oil", "benchmark": "ICE Brent", "root": "B"},
    "WTI": {"name": "WTI Crude Oil", "benchmark": "NYMEX Light Sweet Crude", "root": "CL"},
}
PRECIOUS_METALS = {
    "GOLD": {"name": "Gold", "benchmark": "COMEX Gold", "root": "GC"},
    "SILVER": {"name": "Silver", "benchmark": "COMEX Silver", "root": "SI"},
}
FUTURE_MARKETS = {
    "forex": FOREX_PAIRS,
    "us_indices": tuple(US_INDEX_FUTURES),
    "energy": tuple(ENERGY_FUTURES),
    "precious_metals": tuple(PRECIOUS_METALS),
}
# Research universe only: enable after provider-specific mappings and validation.
ENABLED = False
