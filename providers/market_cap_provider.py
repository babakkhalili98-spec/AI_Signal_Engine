"""CoinGecko public market-cap ranking adapter (read-only metadata only)."""

import requests


class CoinGeckoMarketCapProvider:
    BASE_URL = "https://api.coingecko.com/api/v3"

    def __init__(self, timeout=12.0, session=None):
        self.timeout = float(timeout)
        self.session = session or requests.Session()

    def get_top_symbols(self, limit=100):
        """Return base-asset tickers ordered by global market cap."""
        maximum = max(1, min(int(limit), 250))
        response = self.session.get(
            self.BASE_URL + "/coins/markets",
            params={
                "vs_currency": "usd",
                "order": "market_cap_desc",
                "per_page": maximum,
                "page": 1,
                "sparkline": "false",
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list):
            raise ValueError("Unexpected CoinGecko market-cap response")

        result = []
        seen = set()
        for item in payload:
            if not isinstance(item, dict):
                continue
            symbol = "".join(
                char for char in str(item.get("symbol", "")).upper()
                if char.isalnum()
            )
            if not symbol or symbol in seen:
                continue
            seen.add(symbol)
            result.append(symbol)
            if len(result) >= maximum:
                break
        if not result:
            raise ValueError("CoinGecko returned no ranked crypto symbols")
        return result

    def close(self):
        self.session.close()
