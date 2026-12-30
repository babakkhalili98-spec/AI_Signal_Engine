import gzip
import csv

import pandas as pd

from RnD.download_btc_history import save_resampled_datasets
from RnD.canonical_candle_reader import CanonicalCandleReader


def test_resampled_timestamps_are_unix_seconds(tmp_path):
    start = 1704067200  # 2024-01-01 UTC
    end = start + 2 * 86400
    frame = pd.DataFrame({
        "timestamp": list(range(start, end, 900)),
        "open": 100.0, "high": 102.0, "low": 99.0,
        "close": 101.0, "volume": 1.0,
    })
    datasets = tmp_path / "datasets"
    datasets.mkdir()
    frame.to_csv(datasets / "BTCUSDT_15m.csv.gz", index=False, compression="gzip")
    reader = CanonicalCandleReader(tmp_path)
    for symbol in ("BTCUSDT", "ETHUSDT"):
        save_resampled_datasets(frame, datasets, start, end, symbol=symbol)
        if symbol == "ETHUSDT":
            frame.to_csv(datasets / "ETHUSDT_15m.csv.gz", index=False, compression="gzip")
        for tf, seconds in (("30m", 1800), ("1h", 3600), ("2h", 7200),
                            ("4h", 14400), ("6h", 21600), ("8h", 28800),
                            ("12h", 43200), ("1d", 86400)):
            rows = reader.load_candles(symbol, tf, start=start, end=end)
            assert [row["timestamp"] for row in rows] == list(range(start, end, seconds))
            assert rows[0]["volume"] == seconds // 900
