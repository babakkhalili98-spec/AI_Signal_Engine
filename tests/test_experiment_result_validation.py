from datetime import datetime, timezone

from RnD.experiment_result import (
    DNAValidationStatus,
    ExperimentResult,
    SignalOutcome,
)


def experiment_with_samples(count):
    timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
    outcomes = [
        SignalOutcome(
            timestamp=timestamp,
            direction="BUY",
            entry_price=100.0,
        )
        for _ in range(count)
    ]
    return ExperimentResult(signal_outcomes=outcomes)


def test_sample_count_alone_does_not_validate_dna():
    experiment = experiment_with_samples(100)

    assert experiment.update_dna_status() is DNAValidationStatus.UNVALIDATED


def test_dna_requires_minimum_sample_and_explicit_oos_validation():
    experiment = experiment_with_samples(99)

    assert (
        experiment.update_dna_status(out_of_sample_validated=True)
        is DNAValidationStatus.DATA_NOT_ENOUGH
    )

    experiment = experiment_with_samples(100)

    assert (
        experiment.update_dna_status(out_of_sample_validated=True)
        is DNAValidationStatus.VALIDATED
    )
