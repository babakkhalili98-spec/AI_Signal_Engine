from core.news_preferences import (
    DEFAULT_NEWS_PREFERENCES,
    filter_news,
    normalize_preferences,
    preference_menu,
)


def test_news_categories_are_independent_and_include_stocks_and_indices():
    keys = {item["key"] for item in preference_menu()}
    assert "stocks" in keys
    assert "indices" in keys
    assert "forex" in keys


def test_disabled_forex_does_not_disable_stock_or_index_news():
    items = [
        {"category": "forex", "title": "EUR/USD"},
        {"category": "stocks", "title": "Company earnings"},
        {"category": "indices", "title": "S&P 500"},
    ]
    prefs = dict(DEFAULT_NEWS_PREFERENCES, forex=False)
    assert [x["category"] for x in filter_news(items, prefs)] == ["stocks", "indices"]


def test_unknown_categories_are_excluded_and_missing_preferences_default_on():
    items = [
        {"category": "stocks", "title": "Equity"},
        {"category": "unknown", "title": "Unknown"},
        {"title": "Uncategorized"},
    ]
    assert len(filter_news(items, {})) == 1
    assert normalize_preferences({"forex": False})["forex"] is False
    assert normalize_preferences({"forex": False})["stocks"] is True
