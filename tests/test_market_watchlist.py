from core.market_watchlist import rank_watch_candidates


def test_watchlist_ranks_candidates_without_creating_signals():
    items = rank_watch_candidates([
        {"symbol": "BTCUSDT", "market": "crypto", "as_of": "2026-12-24T08:00:00Z",
         "relative_volume": 2.5, "volatility_percentile": 80,
         "momentum_abs": 0.6, "liquidity_score": 0.9, "data_quality": 1}
    ])
    assert len(items) == 1
    assert items[0]["status"] == "WATCH_ONLY"
    assert items[0]["signal_created"] is False
    assert items[0]["trade_required"] is False


def test_watchlist_rejects_unknown_market_and_missing_metrics():
    assert rank_watch_candidates([
        {"symbol": "X", "market": "unknown", "as_of": "now", "momentum_abs": 0.8},
        {"symbol": "Y", "market": "crypto", "as_of": "now"},
    ]) == []
