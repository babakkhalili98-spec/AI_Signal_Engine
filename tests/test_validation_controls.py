import numpy as np
import pandas as pd
import pytest

from RnD.validation_controls import (
    LookAheadBiasError,
    ValidationControlError,
    assert_indicator_parity,
    assert_prefix_invariance,
    reconcile_signal_records,
)


def candles():
    index = pd.date_range("2026-01-01", periods=8, freq="h", tz="UTC")
    return pd.DataFrame({"close": np.arange(10.0, 18.0)}, index=index)


def causal_features(frame):
    return pd.DataFrame(
        {"mean_3": frame["close"].rolling(3, min_periods=1).mean()},
        index=frame.index,
    )


def leaked_features(frame):
    return pd.DataFrame(
        {"future_close": frame["close"].shift(-1)},
        index=frame.index,
    )


def test_prefix_invariance_accepts_causal_rolling_feature():
    report = assert_prefix_invariance(candles(), causal_features)
    assert report["passed"]
    assert report["timestamps_checked"] == 7


def test_prefix_invariance_rejects_future_shift():
    with pytest.raises(LookAheadBiasError):
        assert_prefix_invariance(candles(), leaked_features)


def test_batch_and_incremental_indicator_parity_passes():
    data = candles()
    report = assert_indicator_parity(data, causal_features, causal_features)
    assert report["timestamps_compared"] == len(data)


def test_batch_and_incremental_indicator_parity_detects_difference():
    data = candles()

    def altered(frame):
        result = causal_features(frame)
        result["mean_3"] = result["mean_3"] + 0.5
        return result

    with pytest.raises(ValidationControlError):
        assert_indicator_parity(data, causal_features, altered)


def test_reconciliation_matches_stable_ids_and_utc_timestamps():
    replay = [{
        "signal_id": "SIG-1", "symbol": "BTCUSDT", "timeframe": "1h",
        "side": "BUY", "signal_timestamp": "2026-01-01T10:00:00Z",
    }]
    observed = [{
        "signal_id": "SIG-1", "symbol": "BTCUSDT", "timeframe": "1h",
        "side": "BUY", "signal_timestamp": "2026-01-01T11:00:00+01:00",
    }]
    report = reconcile_signal_records(replay, observed)
    assert report.passed
    assert report.matched == 1


def test_reconciliation_reports_missing_and_identity_mismatch():
    replay = [{
        "signal_id": "SIG-1", "symbol": "BTCUSDT", "timeframe": "1h",
        "side": "BUY", "signal_timestamp": "2026-01-01T10:00:00Z",
    }]
    observed = [{
        "signal_id": "SIG-2", "symbol": "ETHUSDT", "timeframe": "1h",
        "side": "SELL", "signal_timestamp": "2026-01-01T10:00:00Z",
    }]
    report = reconcile_signal_records(replay, observed)
    assert report.missing_from_observed == ("SIG-1",)
    assert report.missing_from_replay == ("SIG-2",)
    assert not report.passed


def test_reconciliation_rejects_duplicate_signal_ids():
    records = [{"signal_id": "SIG-1"}, {"signal_id": "SIG-1"}]
    with pytest.raises(ValueError):
        reconcile_signal_records(records, [])
