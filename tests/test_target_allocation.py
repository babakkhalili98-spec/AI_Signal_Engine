import pytest

from core.target_allocation import allocation_percentages


def test_default_allocation_prioritizes_nearer_targets_without_fixed_percentages():
    assert allocation_percentages(1) == [100.0]
    two = allocation_percentages(2)
    three = allocation_percentages(3)
    assert two[0] > two[1]
    assert sum(two) == pytest.approx(100.0)
    assert three[0] > three[1] > three[2]
    assert sum(three) == pytest.approx(100.0)


def test_explicit_allocations_must_be_complete_descending_and_total_100():
    assert allocation_percentages(2, [70, 30]) == [70.0, 30.0]
    for invalid in ([60, None], [50, 50], [60, 30], [40, 35, 25, 0]):
        with pytest.raises(ValueError):
            allocation_percentages(len(invalid), invalid)


def test_target_count_is_limited_to_three():
    with pytest.raises(ValueError):
        allocation_percentages(4)


def test_priority_weights_are_configurable():
    assert allocation_percentages(3, priority_weights=(5, 3, 1))[0] > allocation_percentages(3, priority_weights=(5, 3, 1))[1]
    assert allocation_percentages(3, priority_weights=(5, 3, 1))[1] > allocation_percentages(3, priority_weights=(5, 3, 1))[2]
    with pytest.raises(ValueError):
        allocation_percentages(3, priority_weights=(1, 2, 3))
