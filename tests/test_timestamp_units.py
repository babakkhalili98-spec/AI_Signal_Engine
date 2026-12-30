import unittest

import pandas as pd

from RnD.timestamp_utils import normalize_timestamp


class TimestampUnitTests(unittest.TestCase):
    EXPECTED = 1704067200000

    def test_seconds_milliseconds_microseconds_nanoseconds_and_strings(self):
        seconds = 1704067200
        values = [
            seconds, str(seconds),
            seconds * 1000, str(seconds * 1000),
            seconds * 1_000_000, str(seconds * 1_000_000),
            seconds * 1_000_000_000, str(seconds * 1_000_000_000),
        ]
        actual = normalize_timestamp(pd.Series(values), "mixed-units")
        self.assertEqual(actual.tolist(), [self.EXPECTED] * len(values))

    def test_iso8601_timezone_offsets_and_naive_utc(self):
        values = [
            "2024-01-01T00:00:00Z",
            "2024-01-01T03:30:00+03:30",
            "2024-01-01T00:00:00",
        ]
        self.assertEqual(normalize_timestamp(pd.Series(values)).tolist(),
                         [self.EXPECTED] * 3)

    def test_mixed_numeric_and_iso_values_are_supported(self):
        values = [1704067200, "2024-01-01T00:00:00Z", "1704067200000"]
        self.assertEqual(normalize_timestamp(pd.Series(values)).tolist(),
                         [self.EXPECTED] * 3)

    def test_invalid_and_ambiguous_values_fail_closed(self):
        for value in (True, "", "not-a-date", 12345, float("nan"), float("inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_timestamp(pd.Series([value]))


if __name__ == "__main__":
    unittest.main()
