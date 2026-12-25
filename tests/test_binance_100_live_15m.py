import gzip
import tempfile
import unittest
from pathlib import Path

from RnD.binance_100_live_15m import (
    archive_last_timestamp,
    latest_raw_file,
    read_rows,
    validate_continuity,
    validate_row,
    write_daily_rows,
)
from RnD.binance_100_live_timeframes import aggregate_candles, last_timestamp


class BinanceLive15mStorageTests(unittest.TestCase):
    def test_latest_daily_archive_takes_precedence_over_monthly_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "BTCUSDT"
            root.mkdir()
            (root / "2026-11.csv.gz").touch()
            (root / "2026-12-23.csv.gz").touch()
            (root / "2026-12-24.csv.gz").touch()
            self.assertEqual(latest_raw_file(root).name, "2026-12-24.csv.gz")

    def test_archive_last_timestamp_reads_latest_daily_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "raw"
            daily = root / "BTCUSDT" / "2026-12-24.csv.gz"
            daily.parent.mkdir(parents=True)
            with gzip.open(daily, "wt", encoding="utf-8") as stream:
                stream.write("timestamp,open,high,low,close,volume\n1798155000,1,2,1,2,3\n")
            self.assertEqual(archive_last_timestamp(root, "BTCUSDT"), 1798155000)

    def test_write_daily_rows_merges_and_deduplicates_existing_timestamps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            day = 1798155000
            path = root / "BTCUSDT" / "2026-12-24.csv.gz"
            path.parent.mkdir(parents=True)
            with gzip.open(path, "wt", encoding="utf-8") as stream:
                stream.write("timestamp,open,high,low,close,volume\n")
                stream.write(f"{day},1,2,1,2,3\n")
            write_daily_rows(root, "BTCUSDT", [
                [day, 1, 2, 1, 2, 3],
                [day + 900, 2, 3, 2, 3, 4],
            ])
            rows = read_rows(path)
            self.assertEqual([row[0] for row in rows], [day, day + 900])

    def test_continuity_rejects_missing_15m_candle(self):
        with self.assertRaisesRegex(RuntimeError, "expected next 15m timestamp"):
            validate_continuity("BTCUSDT", 900, [[2700, 1, 2, 1, 2, 3]])

    def test_validate_row_rejects_invalid_ohlc(self):
        with self.assertRaisesRegex(RuntimeError, "inconsistent OHLC"):
            validate_row("BTCUSDT", [1800, 2, 1, 1, 2, 3])

    def test_aggregate_30m_from_two_complete_15m_candles(self):
        result = aggregate_candles("BTCUSDT", "30m", 1800, [
            [1800, 10, 12, 9, 11, 5],
            [2700, 11, 14, 10, 13, 7],
        ])
        self.assertEqual(result, [1800, 10.0, 14.0, 9.0, 13.0, 12.0])

    def test_all_higher_timeframes_aggregate_only_complete_15m_windows(self):
        from RnD.binance_100_live_timeframes import TIMEFRAMES, INTERVAL_SECONDS
        for timeframe, seconds in TIMEFRAMES.items():
            with self.subTest(timeframe=timeframe):
                source_count = seconds // INTERVAL_SECONDS
                source = [
                    [index * INTERVAL_SECONDS, 100 + index, 101 + index,
                     99 + index, 100.5 + index, 1]
                    for index in range(source_count)
                ]
                candle = aggregate_candles("BTCUSDT", timeframe, 0, source)
                self.assertEqual(candle[0], 0)
                self.assertEqual(candle[1], 100.0)
                self.assertEqual(candle[2], 100 + source_count)
                self.assertEqual(candle[4], 99.5 + source_count)
                self.assertEqual(candle[5], source_count)

    def test_incomplete_12h_window_is_not_aggregated(self):
        from RnD.binance_100_live_timeframes import INTERVAL_SECONDS
        source = [
            [index * INTERVAL_SECONDS, 100, 101, 99, 100.5, 1]
            for index in range(47)
        ]
        with self.assertRaisesRegex(RuntimeError, "expected 48 source candles"):
            aggregate_candles("BTCUSDT", "12h", 0, source)

    def test_aggregate_rejects_missing_source_candle(self):
        with self.assertRaisesRegex(RuntimeError, "expected 2 source candles"):
            aggregate_candles("BTCUSDT", "30m", 1800, [
                [1800, 10, 12, 9, 11, 5],
            ])

    def test_last_timestamp_accepts_historical_iso_timestamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "BTCUSDT_1h.csv.gz"
            with gzip.open(path, "wt", encoding="utf-8") as stream:
                stream.write("timestamp,open,high,low,close,volume\n")
                stream.write("2026-12-24 23:00:00+00:00,1,2,1,2,3\n")
            self.assertEqual(last_timestamp(path), 1798153200)


if __name__ == "__main__":
    unittest.main()
