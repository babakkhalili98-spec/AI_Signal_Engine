"""Read-only public Bybit Spot market-data provider.

This adapter is for research data only. Order execution remains on Tabdeal.
"""

from datetime import datetime, timezone

import requests


class BybitPublicProvider:
    BASE_URL = "https://api.bybit.com"
    TIMEFRAME_MAP = {
        "M30": "30",
        "30M": "30",
        "H1": "60",
        "1H": "60",
        "H2": "120",
        "2H": "120",
        "H4": "240",
        "4H": "240",
        "H6": "360",
        "6H": "360",
        "H8": "480",
        "8H": "480",
        "H12": "720",
        "12H": "720",
        "D1": "D",
        "1D": "D",
    }

    def __init__(self, timeout=10, session=None):
        self.timeout = float(timeout)
        self.session = session or requests.Session()
        self.connected = False

    @staticmethod
    def normalize_symbol(symbol):
        return "".join(
            character
            for character in str(symbol or "").upper()
            if character.isalnum()
        )

    def _get(self, endpoint, params=None):
        response = self.session.get(
            self.BASE_URL + endpoint,
            params=params or {},
            timeout=self.timeout,
        )
        response.raise_for_status()
        payload = response.json()
        if isinstance(payload, dict) and payload.get("retCode", 0) != 0:
            raise RuntimeError(
                f"Bybit API error {payload.get('retCode')}: "
                f"{payload.get('retMsg', 'unknown error')}"
            )
        return payload

    def connect(self):
        try:
            self._get("/v5/market/time")
            self.connected = True
        except (requests.RequestException, RuntimeError, ValueError):
            self.connected = False
        return self.connected

    def disconnect(self):
        try:
            self.session.close()
        finally:
            self.connected = False

    def get_symbols(self):
        symbols = []
        cursor = None
        while True:
            params = {"category": "spot", "limit": 1000}
            if cursor:
                params["cursor"] = cursor
            payload = self._get("/v5/market/instruments-info", params)
            result = payload.get("result", {})
            for item in result.get("list", []):
                if (
                    item.get("status") == "Trading"
                    and item.get("quoteCoin") == "USDT"
                ):
                    symbol = item.get("symbol")
                    if symbol:
                        symbols.append(symbol)
            cursor = result.get("nextPageCursor")
            if not cursor:
                break
        return sorted(set(symbols))

    @staticmethod
    def _normalize_ticker(item):
        if not isinstance(item, dict):
            return {}
        return {
            **item,
            "symbol": item.get("symbol"),
            "last": item.get("lastPrice"),
            "open": item.get("prevPrice24h"),
            "high": item.get("highPrice24h"),
            "low": item.get("lowPrice24h"),
            "volume": item.get("volume24h"),
            "quote_volume": item.get("turnover24h"),
            "bid": item.get("bid1Price"),
            "ask": item.get("ask1Price"),
        }

    def get_all_tickers(self):
        payload = self._get(
            "/v5/market/tickers",
            {"category": "spot"},
        )
        items = payload.get("result", {}).get("list", [])
        return [
            self._normalize_ticker(item)
            for item in items
            if isinstance(item, dict)
        ]

    def get_ticker(self, symbol):
        payload = self._get(
            "/v5/market/tickers",
            {
                "category": "spot",
                "symbol": self.normalize_symbol(symbol),
            },
        )
        items = payload.get("result", {}).get("list", [])
        return self._normalize_ticker(items[0]) if items else {}

    def get_ohlcv(self, symbol, timeframe, limit=500):
        interval = self.TIMEFRAME_MAP.get(str(timeframe).upper())
        if interval is None:
            raise ValueError(f"Unsupported Bybit timeframe: {timeframe}")

        payload = self._get(
            "/v5/market/kline",
            {
                "category": "spot",
                "symbol": self.normalize_symbol(symbol),
                "interval": interval,
                "limit": min(max(int(limit), 1), 1000),
            },
        )
        rows = payload.get("result", {}).get("list", [])
        rows = sorted(rows, key=lambda row: int(row[0]))

        candles = []
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) < 6:
                continue
            timestamp = datetime.fromtimestamp(
                float(row[0]) / 1000.0,
                tz=timezone.utc,
            ).isoformat()
            candles.append({
                "timestamp": timestamp,
                "time": timestamp,
                "open": float(row[1]),
                "high": float(row[2]),
                "low": float(row[3]),
                "close": float(row[4]),
                "volume": float(row[5]),
            })
        return candles

    def get_orderbook(self, symbol, limit=50):
        payload = self._get(
            "/v5/market/orderbook",
            {
                "category": "spot",
                "symbol": self.normalize_symbol(symbol),
                "limit": min(max(int(limit), 1), 200),
            },
        )
        result = payload.get("result", {})
        return {
            "bids": result.get("b", []),
            "asks": result.get("a", []),
        }

    def health_check(self):
        return {
            "provider": "BYBIT_PUBLIC",
            "connected": self.connected,
            "read_only": True,
        }
