from core.market_sentiment import build_composite_sentiment, classify_fear_greed


def test_fear_greed_bands():
    assert classify_fear_greed(10) == "ترس شدید"
    assert classify_fear_greed(50) == "خنثی"
    assert classify_fear_greed(90) == "طمع شدید"


def test_non_crypto_composite_is_not_claimed_official():
    result = build_composite_sentiment("forex", {"volatility": 30, "breadth": 70})
    assert result["available"] is True
    assert result["is_official_index"] is False
    assert result["score"] == 50


def test_missing_components_do_not_get_fabricated():
    result = build_composite_sentiment("gold", {"volatility": None})
    assert result["available"] is False
