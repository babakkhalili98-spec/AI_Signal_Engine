import pandas as pd

from RnD.walk_forward_validator import WalkForwardValidator


def test_walk_forward_split_preserves_chronological_order():
    frame = pd.DataFrame({
        "timestamp": [3, 1, 2, 4, 5],
        "value": ["c", "a", "b", "d", "e"],
    })
    split = WalkForwardValidator(
        train_ratio=0.6, val_ratio=0.2, oos_ratio=0.2
    ).split_data(frame)
    assert split["train"]["timestamp"].tolist() == [1, 2, 3]
    assert split["validation"]["timestamp"].tolist() == [4]
    assert split["oos"]["timestamp"].tolist() == [5]


def test_profit_factor_without_sample_and_provenance_never_validates():
    result = WalkForwardValidator().validate({
        "train_metrics": {"profit_factor": 2.0},
        "validation_metrics": {"profit_factor": 1.8},
        "oos_metrics": {"profit_factor": 1.7},
    })
    assert result["status"] == "CANDIDATE"
    assert result["validated"] is False
    assert "minimum_oos_sample" in result["failed_checks"]
    assert "oos_untouched" in result["failed_checks"]


def test_oos_validation_requires_all_declared_evidence_gates():
    result = WalkForwardValidator().validate({
        "train_metrics": {"profit_factor": 1.8, "sample_size": 300},
        "validation_metrics": {"profit_factor": 1.6, "sample_size": 100},
        "oos_metrics": {"profit_factor": 1.5, "sample_size": 120},
        "data_quality_passed": True,
        "costs_included": True,
        "oos_untouched": True,
        "chronological_validation": True,
    })
    assert result["status"] == "WALK_FORWARD_OOS_VALIDATED"
    assert result["validated"] is True
    assert result["failed_checks"] == []


def test_oos_degradation_blocks_candidate():
    result = WalkForwardValidator().validate({
        "train_metrics": {"profit_factor": 2.0, "sample_size": 300},
        "validation_metrics": {"profit_factor": 1.5, "sample_size": 100},
        "oos_metrics": {"profit_factor": 1.2, "sample_size": 120},
        "data_quality_passed": True,
        "costs_included": True,
        "oos_untouched": True,
        "chronological_validation": True,
    })
    assert result["status"] == "CANDIDATE"
    assert "oos_degradation_within_limit" in result["failed_checks"]
