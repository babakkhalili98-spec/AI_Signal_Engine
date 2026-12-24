"""Research universe for 19 liquid FX pairs and three US equity-index futures.

These symbols are provider-neutral labels. Live activation requires an explicit
provider symbol/session mapping; they are not silently sent to the crypto scanner.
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
FUTURE_MARKETS = {"forex": FOREX_PAIRS, "us_indices": tuple(US_INDEX_FUTURES)}
# Keep disabled until a provider confirms symbol, session, timezone and history.
ENABLED = False
