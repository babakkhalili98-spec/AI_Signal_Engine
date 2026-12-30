import csv
import gzip
import tempfile
import unittest
from pathlib import Path

from RnD.canonical_candle_reader import (
    CanonicalCandleReader, CandleDataError, normalize_timestamp,
)


def write_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=[
            "timestamp", "open", "high", "low", "close", "volume"
        ])
        writer.writeheader()
        writer.writerows(rows)


def candle(ts, close=10):
    return {"timestamp": ts, "open": 10, "high": max(10, close),
            "low": min(10, close), "close": close, "volume": 5}


class CanonicalCandleReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.base = self.root / "datasets" / "BTCUSDT_1h.csv.gz"
        self.delta = self.root / "datasets_live" / "2026-01-01" / "BTCUSDT_1h.csv.gz"

    def tearDown(self):
        self.temp.cleanup()

    def test_merges_base_and_delta(self):
        write_rows(self.base, [candle(1767225600)])
        write_rows(self.delta, [candle(1767229200, 11)])
        rows = CanonicalCandleReader(self.root).load_candles("btcusdt", "1h")
        self.assertEqual([r["timestamp"] for r in rows], [1767225600, 1767229200])

    def test_identical_duplicate_is_deduplicated(self):
        row = candle(1767225600)
        write_rows(self.base, [row])
        write_rows(self.delta, [row])
        self.assertEqual(len(CanonicalCandleReader(self.root).load_candles("BTCUSDT", "1h")), 1)

    def test_conflicting_duplicate_is_rejected(self):
        write_rows(self.base, [candle(1767225600, 10)])
        write_rows(self.delta, [candle(1767225600, 11)])
        with self.assertRaises(CandleDataError):
            CanonicalCandleReader(self.root).load_candles("BTCUSDT", "1h")

    def test_gap_is_rejected(self):
        write_rows(self.base, [candle(1767225600), candle(1767236400)])
        with self.assertRaises(CandleDataError):
            CanonicalCandleReader(self.root).load_candles("BTCUSDT", "1h")

    def test_timestamp_formats(self):
        expected = 1767225600
        self.assertEqual(normalize_timestamp("2026-01-01T00:00:00Z"), expected)
        self.assertEqual(normalize_timestamp("2026-01-01"), expected)
        self.assertEqual(normalize_timestamp("1767225600"), expected)
        self.assertEqual(normalize_timestamp("1767225600000"), expected)
        self.assertEqual(normalize_timestamp("1767225600000000"), expected)
        self.assertEqual(normalize_timestamp("1767225600000000000"), expected)

    def test_reads_raw_15m_daily_partitions_through_same_interface(self):
        write_rows(self.root / "raw" / "BTCUSDT" / "2026-01-01.csv.gz", [
            candle(1767225600), candle(1767226500, 11)
        ])
        write_rows(self.root / "raw" / "BTCUSDT" / "2026-01-02.csv.gz", [
            candle(1767227400, 12)
        ])
        rows = CanonicalCandleReader(self.root).load_candles("BTCUSDT", "15m")
        self.assertEqual(
            [row["timestamp"] for row in rows],
            [1767225600, 1767226500, 1767227400],
        )

    def test_15m_raw_gap_is_rejected(self):
        write_rows(self.root / "raw" / "BTCUSDT" / "2026-01-01.csv.gz", [
            candle(1767225600), candle(1767227400)
        ])
        with self.assertRaises(CandleDataError):
            CanonicalCandleReader(self.root).load_candles("BTCUSDT", "15m")

    def test_missing_dataset_is_reported(self):
        with self.assertRaises(FileNotFoundError):
            CanonicalCandleReader(self.root).load_candles("BTCUSDT", "1h")


if __name__ == "__main__":
    unittest.main()
