from core.smart_money_flow import summarize_flows


def test_exchange_flows_aggregate_without_inferring_trade_direction():
    result = summarize_flows([
        {"id": "1", "source": "feed-a", "asset": "BTC", "amount": 2, "kind": "exchange_inflow"},
        {"id": "2", "source": "feed-a", "asset": "BTC", "amount": 1, "kind": "exchange_outflow"},
        {"id": "2", "source": "feed-a", "asset": "BTC", "amount": 1, "kind": "exchange_outflow"},
    ])
    assert result["by_asset"]["BTC"]["exchange_inflow"] == 2
    assert result["by_asset"]["BTC"]["exchange_outflow"] == 1
    assert result["trade_direction_inferred"] is False
    assert result["score_adjustment"] == 0


def test_suspicious_flags_are_source_attributed_not_inferred():
    result = summarize_flows([
        {"id": "3", "source": "label-provider", "asset": "ETH",
         "amount": 100, "kind": "unknown", "risk_flags": ["rapid_hops"]}
    ])
    assert result["suspicious_observations"][0]["flags"] == ["rapid_hops"]
