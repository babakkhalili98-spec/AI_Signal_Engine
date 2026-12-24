from core.investor_attention import aggregate_attention, normalize_attention_observation, combined_attention_signal


def item(provider, interest, baseline):
    return {"provider": provider, "asset": "BTC", "interest": interest,
            "baseline": baseline, "timestamp": "2026-12-24T08:00:00Z",
            "source_url": "https://example.com/data"}


def test_attention_is_not_trade_direction_or_score():
    result = normalize_attention_observation(item("google_trends", 80, 40))
    assert result["change"] == 40
    assert result["interpretation"] == "attention_only_not_trade_intent"
    assert result["score_adjustment"] == 0
    assert result["signal_created"] is False


def test_multiple_sources_report_attention_consensus_only():
    rows = combined_attention_signal([
        item("google_trends", 80, 40), item("other_search", 70, 30)
    ])
    assert rows[0]["attention_state"] == "broad_attention_rise"
    assert rows[0]["is_sentiment_direction"] is False


def test_rejects_unverifiable_provider_or_missing_source():
    assert normalize_attention_observation(item("unknown", 80, 40)) is None
    raw = item("chatgpt", 80, 40)
    raw.pop("source_url")
    assert normalize_attention_observation(raw) is None
