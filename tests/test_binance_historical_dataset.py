import pandas as pd
from RnD.binance_historical_dataset import _utc_ms, validate_frame

def sample(times):
    return pd.DataFrame({"timestamp": pd.to_datetime(times), "open": [10.0] * len(times), "high": [11.0] * len(times), "low": [9.0] * len(times), "close": [10.5] * len(times), "volume": [100.0] * len(times)})

def test_date_range_end_is_exclusive_next_day():
    assert _utc_ms("2024-01-01") < _utc_ms("2024-01-01", end_exclusive=True)

def test_valid_contiguous_candles_pass():
    frame = sample(["2024-01-01T00:00:00Z", "2024-01-01T00:15:00Z"])
    assert validate_frame(frame, "15m")["status"] == "VALID"

def test_gap_is_reported():
    frame = sample(["2024-01-01T00:00:00Z", "2024-01-01T00:30:00Z"])
    result = validate_frame(frame, "15m")
    assert result["status"] == "FAILED" and result["gaps"] == 1

def test_invalid_ohlc_is_rejected():
    frame = sample(["2024-01-01T00:00:00Z"])
    frame.loc[0, "open"] = 12.0
    assert validate_frame(frame, "15m")["status"] == "FAILED"
