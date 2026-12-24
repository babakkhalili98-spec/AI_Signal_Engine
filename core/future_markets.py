"""Future research universe only; identifiers require provider mapping before activation."""
FUTURE_MARKETS = {
    "forex": ("EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD"),
    "us_indices": ("NASDAQ_100", "SP_500", "DOW_JONES_INDUSTRIAL"),
}
# Not automatically added to the live crypto scanner. Index levels are not
# executable instruments; futures/CFDs/ETFs need explicit provider mappings.
ENABLED = False
