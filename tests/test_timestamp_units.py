import unittest

import pandas as pd

from RnD.timestamp_utils import normalize_timestamp


class TimestampUnitTests(unittest.TestCase):
    def test_seconds_are_converted_to_milliseconds(self):
        actual = normalize_timestamp(pd.Series([1704067200, 1704068100]), "seconds")
        self.assertEqual(actual.tolist(), [1704067200000, 1704068100000])

    def test_milliseconds_remain_milliseconds(self):
        values = [1704067200000, 1704068100000]
        self.assertEqual(normalize_timestamp(pd.Series(values)).tolist(), values)

    def test_microseconds_are_converted_to_milliseconds(self):
        values = [1704067200000000, 1704068100000000]
        self.assertEqual(normalize_timestamp(pd.Series(values)).tolist(), [1704067200000, 1704068100000])

    def test_nanoseconds_are_converted_to_milliseconds(self):
        values = [1704067200000000000, 1704068100000000000]
        self.assertEqual(normalize_timestamp(pd.Series(values)).tolist(), [1704067200000, 1704068100000])

    def test_iso8601_is_converted_to_utc_milliseconds(self):
        values = ["2024-01-01T00:00:00Z", "2024-01-01T00:15:00+00:00"]
        self.assertEqual(normalize_timestamp(pd.Series(values)).tolist(), [1704067200000, 1704068100000])

    def test_unrecognized_epoch_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unrecognized timestamp unit"):
            normalize_timestamp(pd.Series([12345, 12346]), "bad")


if __name__ == "__main__":
    unittest.main()
