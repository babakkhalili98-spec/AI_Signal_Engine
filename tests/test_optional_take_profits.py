from risk.risk_management_engine import RiskManagementEngine


def test_partial_close_plan_matches_number_of_available_targets():
    engine = RiskManagementEngine()
    assert engine.partial_close_plan({"tp1": 101}) == [
        {"target": "tp1", "close_percent": 100}
    ]
    assert engine.partial_close_plan({"tp1": 101, "tp2": 102}) == [
        {"target": "tp1", "close_percent": 50},
        {"target": "tp2", "close_percent": 50},
    ]
    assert engine.partial_close_plan({"tp1": 101, "tp2": 102, "tp3": 103}) == [
        {"target": "tp1", "close_percent": 40},
        {"target": "tp2", "close_percent": 35},
        {"target": "tp3", "close_percent": 25},
    ]


def test_target_check_skips_missing_levels_and_allocates_full_single_target():
    engine = RiskManagementEngine()
    trade = {"tp1": 101, "tp2": None, "tp3": None}
    hit = engine.check_targets(trade, current_price=102, signal="BUY")
    assert hit == [{"target": "tp1", "percent": 100, "price": 101}]

def test_three_target_close_allocation_is_40_35_25_everywhere():
    engine = RiskManagementEngine()
    assert [engine.close_percent(name) for name in ("tp1", "tp2", "tp3")] == [
        40, 35, 25
    ]

def test_target_list_is_limited_to_tp1_tp3():
    engine = RiskManagementEngine()
    trade = {"targets": [
        {"name": "tp1", "price": 101},
        {"name": "tp2", "price": 102},
        {"name": "tp3", "price": 103},
        {"name": "tp4", "price": 104},
    ]}
    assert engine.partial_close_plan(trade) == []

def test_explicit_target_allocations_override_provisional_defaults():
    engine = RiskManagementEngine()
    plan = engine.partial_close_plan({"targets": [
        {"name": "tp1", "price": 11, "allocation_percent": 60},
        {"name": "tp2", "price": 12, "allocation_percent": 40},
    ]})
    assert plan == [
        {"target": "tp1", "close_percent": 60.0},
        {"target": "tp2", "close_percent": 40.0},
    ]
