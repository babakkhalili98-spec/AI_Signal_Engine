"""User-selectable news categories for messaging-bot preferences.

News subscriptions are independent from market-analysis/trading availability.
No order execution is exposed by this module.
"""
from __future__ import annotations

NEWS_CATEGORIES = {
    "forex": "فارکس",
    "stocks": "سهام",
    "indices": "شاخص‌ها",
    "crypto": "ارزهای دیجیتال",
    "energy": "انرژی (برنت و WTI)",
    "precious_metals": "فلزات گران‌بها (طلا و نقره)",
    "macroeconomics": "اخبار اقتصاد کلان",
}

DEFAULT_NEWS_PREFERENCES = {key: True for key in NEWS_CATEGORIES}


def normalize_preferences(preferences=None):
    """Return a complete, safe preference map; unknown keys are ignored."""
    supplied = preferences if isinstance(preferences, dict) else {}
    return {
        key: bool(supplied.get(key, default))
        for key, default in DEFAULT_NEWS_PREFERENCES.items()
    }


def filter_news(items, preferences=None):
    """Filter categorized news while preserving input order.

    Each item must expose a category field matching NEWS_CATEGORIES.
    Unknown/missing categories are excluded rather than leaking through filters.
    """
    enabled = normalize_preferences(preferences)
    return [
        item for item in (items or [])
        if isinstance(item, dict)
        and item.get("category") in enabled
        and enabled[item["category"]]
    ]


def preference_menu():
    """Bot-ready category metadata; presentation layer owns buttons/toggles."""
    return [
        {"key": key, "label": label}
        for key, label in NEWS_CATEGORIES.items()
    ]
