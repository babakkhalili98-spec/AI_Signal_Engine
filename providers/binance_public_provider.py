"""Read-only public Binance Spot market-data provider.

This adapter is for research data only. Order execution remains on Tabdeal.
"""

from datetime import datetime, timezone

import requests


class BinancePublicProvider:
    BASE_URL = "https://api.binance.com"
    TIMEFRAME_MAP = {
        "M30": "30m",
        "30M": "30m",
        "H1": "1h",
        "1H": "1h",
        "H2": "2h",
        "2H": "2h",
        "H4": "4h",
        "4H": "4h",
        "H6": "6h",
        "6H": "6h",
        "H8": "8h",
        "8H": "8h",
        "H12": "12h",
        "12H": "12h",
        "D1": "1d",
        "1D": "1d",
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
        return response.json()

    def connect(self):
        try:
            self._get("/api/v3/ping")
            self.connected = True
        except requests.RequestException:
            self.connected = False
        return self.connected

    def disconnect(self):
        try:
            self.session.close()
        finally:
            self.connected = False

    def get_symbols(self):
        payload = self._get("/api/v3/exchangeInfo")
        symbols = []
        for item in payload.get("symbols", []):
            if (
                item.get("status") == "TRADING"
                and item.get("quoteAsset") == "USDT"
                and item.get("isSpotTradingAllowed", True)
            ):
                symbol = item.get("symbol")
                if symbol:
                    symbols.append(symbol)
        return sorted(set(symbols))

    @staticmethod
    def _normalize_ticker(item):
        if not isinstance(item, dict):
            return {}
        return {
            **item,
            "symbol": item.get("symbol"),
            "last": item.get("lastPrice"),
            "open": item.get("openPrice"),
            "high": item.get("highPrice"),
            "low": item.get("lowPrice"),
            "volume": item.get("volume"),
            "quote_volume": item.get("quoteVolume"),
            "bid": item.get("bidPrice"),
            "ask": item.get("askPrice"),
        }

    def get_all_tickers(self):
        payload = self._get("/api/v3/ticker/24hr")
        if isinstance(payload, dict):
            payload = [payload]
        if not isinstance(payload, list):
            return []
        return [
            self._normalize_ticker(item)
            for item in payload
            if isinstance(item, dict)
        ]

    def get_ticker(self, symbol):
        payload = self._get(
            "/api/v3/ticker/24hr",
            {"symbol": self.normalize_symbol(symbol)},
        )
        return self._normalize_ticker(payload)

    def get_ohlcv(self, symbol, timeframe, limit=500):
        interval = self.TIMEFRAME_MAP.get(str(timeframe).upper())
        if interval is None:
            raise ValueError(f"Unsupported Binance timeframe: {timeframe}")

        payload = self._get(
            "/api/v3/klines",
            {
                "symbol": self.normalize_symbol(symbol),
                "interval": interval,
                "limit": min(max(int(limit), 1), 1000),
            },
        )

        candles = []
        for row in payload if isinstance(payload, list) else []:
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
            "/api/v3/depth",
            {
                "symbol": self.normalize_symbol(symbol),
                "limit": min(max(int(limit), 5), 5000),
            },
        )
        return {
            "bids": payload.get("bids", []),
            "asks": payload.get("asks", []),
        }

    def health_check(self):
        return {
            "provider": "BINANCE_PUBLIC",
            "connected": self.connected,
            "read_only": True,
        }
