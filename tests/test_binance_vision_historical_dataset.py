import gzip
from datetime import datetime, timezone

import pandas as pd

from RnD.binance_vision_historical_dataset import STEP, build, utc_ts


def _write_raw(root, symbol, start_ts, end_ts, *, missing_timestamp=None):
    stamps = list(range(start_ts, end_ts, STEP))
    if missing_timestamp is not None:
        stamps.remove(missing_timestamp)
    frame = pd.DataFrame({
        "timestamp": stamps,
        "open": [100.0] * len(stamps),
        "high": [102.0] * len(stamps),
        "low": [99.0] * len(stamps),
        "close": [101.0] * len(stamps),
        "volume": [10.0] * len(stamps),
    })
    path = root / "raw" / symbol / "2024-01.csv.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
        frame.to_csv(stream, index=False)


def _build(root, symbols, start_ts, end_ts):
    manifest = {}
    build(root, manifest, symbols, start_ts, end_ts)
    return manifest


def test_partial_history_is_valid_when_contiguous_from_first_available_candle(tmp_path):
    start = utc_ts(datetime(2024, 1, 1, tzinfo=timezone.utc).date())
    end = utc_ts(datetime(2024, 1, 3, tzinfo=timezone.utc).date())
    partial_start = start + STEP
    _write_raw(tmp_path, "LATEUSDT", partial_start, end)

    manifest = _build(tmp_path, ["LATEUSDT"], start, end)

    coverage = manifest["history_coverage"]["LATEUSDT"]
    assert coverage["history_type"] == "PARTIAL"
    assert coverage["source_coverage_ok"] is True
    assert coverage["actual_15m_rows"] == 191
    assert manifest["partial_history_symbols"] == ["LATEUSDT"]
    assert manifest["incomplete_history_symbols"] == []
    assert manifest["quality_status"] == "STRUCTURAL_CHECKS_PASSED"
    assert manifest["datasets"]["LATEUSDT_1d"]["rows"] == 1
    assert manifest["datasets"]["LATEUSDT_1d"]["history_is_partial"] is True


def test_full_history_symbol_remains_classified_as_full(tmp_path):
    start = utc_ts(datetime(2024, 1, 1, tzinfo=timezone.utc).date())
    end = utc_ts(datetime(2024, 1, 3, tzinfo=timezone.utc).date())
    _write_raw(tmp_path, "FULLUSDT", start, end)

    manifest = _build(tmp_path, ["FULLUSDT"], start, end)

    assert manifest["full_history_symbols"] == ["FULLUSDT"]
    assert manifest["partial_history_symbols"] == []
    assert manifest["quality_status"] == "STRUCTURAL_CHECKS_PASSED"
    assert manifest["datasets"]["FULLUSDT_1d"]["rows"] == 2


def test_real_gap_in_partial_history_still_fails_quality_gate(tmp_path):
    start = utc_ts(datetime(2024, 1, 1, tzinfo=timezone.utc).date())
    end = utc_ts(datetime(2024, 1, 3, tzinfo=timezone.utc).date())
    partial_start = start + STEP
    _write_raw(tmp_path, "GAPUSDT", partial_start, end, missing_timestamp=partial_start + 2 * STEP)

    manifest = _build(tmp_path, ["GAPUSDT"], start, end)

    coverage = manifest["history_coverage"]["GAPUSDT"]
    assert coverage["history_type"] == "INCOMPLETE"
    assert coverage["source_coverage_ok"] is False
    assert manifest["quality_status"] == "REVIEW_REQUIRED"



def test_symbol_without_any_archive_is_explicitly_incomplete(tmp_path):
    start = utc_ts(datetime(2024, 1, 1, tzinfo=timezone.utc).date())
    end = utc_ts(datetime(2024, 1, 3, tzinfo=timezone.utc).date())

    manifest = _build(tmp_path, ["EMPTYUSDT"], start, end)

    assert manifest["incomplete_history_symbols"] == ["EMPTYUSDT"]
    assert manifest["history_coverage"]["EMPTYUSDT"]["actual_15m_rows"] == 0
    assert manifest["quality_status"] == "REVIEW_REQUIRED"
