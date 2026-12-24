from core.whale_activity_report import build_daily_whale_report


def test_daily_whale_report_deduplicates_and_does_not_infer_trades():
    report = build_daily_whale_report([
        {"id": "1", "source": "feed-a", "asset": "BTC", "kind": "exchange_inflow", "amount": 5},
        {"id": "1", "source": "feed-a", "asset": "BTC", "kind": "exchange_inflow", "amount": 5},
        {"id": "2", "source": "feed-b", "asset": "ETH", "kind": "unknown", "amount": 2},
    ])
    assert report["assets"][0]["exchange_inflow"] == 5
    assert report["trade_direction_inferred"] is False
    assert report["execution_allowed"] is False
