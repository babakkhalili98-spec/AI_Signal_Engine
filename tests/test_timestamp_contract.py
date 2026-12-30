import math
import unittest

from RnD.timestamp_contract import normalize_epoch_seconds, utc_iso


class TimestampContractTests(unittest.TestCase):
    def test_all_epoch_units_and_numeric_strings_normalize_to_seconds(self):
        expected = 1704067200
        for value in (
            expected, str(expected),
            expected * 1000, str(expected * 1000),
            expected * 1_000_000, str(expected * 1_000_000),
            expected * 1_000_000_000, str(expected * 1_000_000_000),
        ):
            with self.subTest(value=value):
                self.assertEqual(normalize_epoch_seconds(value), expected)

    def test_iso8601_and_naive_iso_are_utc(self):
        expected = 1704067200
        self.assertEqual(normalize_epoch_seconds("2024-01-01T00:00:00Z"), expected)
        self.assertEqual(normalize_epoch_seconds("2024-01-01T03:30:00+03:30"), expected)
        self.assertEqual(normalize_epoch_seconds("2024-01-01T00:00:00"), expected)

    def test_utc_iso_uses_canonical_seconds(self):
        self.assertEqual(utc_iso("1704067200000"), "2024-01-01T00:00:00+00:00")

    def test_rejects_invalid_or_ambiguous_values(self):
        for value in (True, "", "not-a-date", 12345, float("nan"), float("inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_epoch_seconds(value)


if __name__ == "__main__":
    unittest.main()
