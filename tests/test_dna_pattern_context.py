from RnD.dna_engine import MarketDNA


def test_pattern_dna_separates_direction_and_session_context():
    dna = MarketDNA(market="FOREX", symbol="EURUSD", timeframe="1h", asset_class="forex")
    dna.update_pattern_reaction(
        "opening_momentum", "session", "success", 0.8, 0.5,
        context={"direction": "BUY", "session": "London", "regime": "trending"},
    )
    dna.update_pattern_reaction(
        "opening_momentum", "session", "failure", 0.2, -0.3,
        context={"direction": "SELL", "session": "London", "regime": "trending"},
    )
    payload = dna.to_dict()
    assert len(payload["pattern_reactions"]) == 2
    assert {item["context"]["direction"] for item in payload["pattern_reactions"].values()} == {"BUY", "SELL"}


def test_pattern_dna_context_survives_serialization():
    dna = MarketDNA(market="CRYPTO", symbol="BTCUSDT", timeframe="4h", asset_class="crypto")
    dna.update_pattern_reaction(
        "volatility_squeeze", "price_action", "success", 1.0, 0.6,
        context={"direction": "BUY", "volatility_regime": "low"},
    )
    restored = MarketDNA.from_dict(dna.to_dict())
    pattern = next(iter(restored.pattern_reactions.values()))
    assert pattern.context == {"direction": "BUY", "volatility_regime": "low"}


def test_dna_confidence_is_explicitly_sample_volume_not_significance():
    dna = MarketDNA(market="CRYPTO", symbol="BTCUSDT", timeframe="1h", asset_class="crypto")
    dna.update_pattern_reaction("breakout", "structure", "success", 1.0, 0.8)
    reaction = next(iter(dna.to_dict()["pattern_reactions"].values()))
    assert reaction["confidence_basis"] == "sample_size_only_not_statistical_significance"
    assert reaction["research_only_until_explicit_oos_approval"] is True
