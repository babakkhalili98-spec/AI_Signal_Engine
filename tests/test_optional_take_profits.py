import pytest

from risk.risk_management_engine import RiskManagementEngine


def test_partial_close_plan_matches_number_of_available_targets():
    engine = RiskManagementEngine()
    one = engine.partial_close_plan({"tp1": 101})
    two = engine.partial_close_plan({"tp1": 101, "tp2": 102})
    three = engine.partial_close_plan({"tp1": 101, "tp2": 102, "tp3": 103})
    assert one == [{"target": "tp1", "close_percent": 100.0}]
    assert two[0]["close_percent"] > two[1]["close_percent"]
    assert sum(item["close_percent"] for item in two) == pytest.approx(100)
    assert three[0]["close_percent"] > three[1]["close_percent"] > three[2]["close_percent"]
    assert sum(item["close_percent"] for item in three) == pytest.approx(100)


def test_target_check_skips_missing_levels_and_allocates_full_single_target():
    engine = RiskManagementEngine()
    trade = {"tp1": 101, "tp2": None, "tp3": None}
    hit = engine.check_targets(trade, current_price=102, signal="BUY")
    assert hit == [{"target": "tp1", "percent": 100.0, "price": 101}]


def test_target_list_is_limited_to_tp1_tp3():
    engine = RiskManagementEngine()
    trade = {"targets": [
        {"name": "tp1", "price": 101},
        {"name": "tp2", "price": 102},
        {"name": "tp3", "price": 103},
        {"name": "tp4", "price": 104},
    ]}
    assert engine.partial_close_plan(trade) == []


def test_explicit_target_allocations_must_sum_to_100_and_descend():
    engine = RiskManagementEngine()
    plan = engine.partial_close_plan({"targets": [
        {"name": "tp1", "price": 11, "allocation_percent": 70},
        {"name": "tp2", "price": 12, "allocation_percent": 30},
    ]})
    assert plan == [
        {"target": "tp1", "close_percent": 70.0},
        {"target": "tp2", "close_percent": 30.0},
    ]
    assert engine.partial_close_plan({"targets": [
        {"name": "tp1", "price": 11, "allocation_percent": 40},
        {"name": "tp2", "price": 12, "allocation_percent": 60},
    ]}) == []
