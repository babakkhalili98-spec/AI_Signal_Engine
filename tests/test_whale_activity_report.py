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



def test_daily_whale_report_excludes_verified_small_wallets_and_marks_large_ones():
    report = build_daily_whale_report([
        {"id": "small", "source": "feed", "asset": "BTC", "kind": "unknown",
         "amount": 1, "wallet_balance_usd": 250_000},
        {"id": "large", "source": "feed", "asset": "ETH", "kind": "exchange_outflow",
         "amount": 10, "wallet_balance_usd": 25_000_000},
    ])
    assert len(report["observations"]) == 1
    assert report["observations"][0]["wallet_tier"] == "large"
    assert report["observations"][0]["large_wallet_verified"] is True
