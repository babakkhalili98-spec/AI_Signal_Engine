"""Lightweight, exchange-aware crypto symbol universe selection."""

import re


class AssetUniverse:
    STABLE_BASES = {
        "USDT", "USDC", "BUSD", "DAI", "TUSD", "FDUSD",
        "USDE", "USDS", "USDP", "PYUSD", "EUR", "TRY",
    }
    LEVERAGED_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR", "3L", "3S", "5L", "5S")

    def __init__(self, exchange, logger=None):
        self.exchange = exchange
        self.logger = logger

    @staticmethod
    def normalize_symbol(symbol):
        return re.sub(r"[^A-Z0-9]", "", str(symbol or "").upper())

    @staticmethod
    def _volume_value(ticker):
        if not isinstance(ticker, dict):
            return 0.0
        for key in ("quote_volume", "quoteVolume", "turnover", "quoteVolume24h"):
            try:
                value = float(ticker.get(key) or 0.0)
                if value >= 0:
                    return value
            except (TypeError, ValueError):
                continue
        return 0.0

    def load_crypto_symbols(self, limit=100, quote="USDT", fallback=None):
        fallback = list(fallback or [])
        quote = self.normalize_symbol(quote)
        symbol_method = (
            getattr(self.exchange, "symbols", None)
            or getattr(self.exchange, "get_symbols", None)
        )
        if not callable(symbol_method):
            return fallback

        try:
            raw_symbols = symbol_method()
        except Exception as exc:
            if self.logger:
                self.logger.warning("Could not load exchange symbols: %s", exc)
            return fallback

        if not isinstance(raw_symbols, (list, tuple)) or not raw_symbols:
            return fallback

        ticker_method = (
            getattr(self.exchange, "tickers", None)
            or getattr(self.exchange, "get_all_tickers", None)
        )
        try:
            tickers = ticker_method() if callable(ticker_method) else []
        except Exception:
            tickers = []

        volume_by_symbol = {}
        for ticker in tickers if isinstance(tickers, list) else []:
            if not isinstance(ticker, dict):
                continue
            symbol = self.normalize_symbol(ticker.get("symbol") or ticker.get("s"))
            if symbol:
                volume_by_symbol[symbol] = self._volume_value(ticker)

        eligible = []
        seen = set()
        for order, raw_symbol in enumerate(raw_symbols):
            normalized = self.normalize_symbol(raw_symbol)
            if not normalized.endswith(quote) or len(normalized) <= len(quote):
                continue

            base = normalized[:-len(quote)]
            if base in self.STABLE_BASES:
                continue
            if any(
                len(base) > len(suffix) and base.endswith(suffix)
                for suffix in self.LEVERAGED_SUFFIXES
            ):
                continue
            if normalized in seen:
                continue

            seen.add(normalized)
            eligible.append((
                volume_by_symbol.get(normalized, 0.0),
                -order,
                str(raw_symbol),
            ))

        if not eligible:
            return fallback

        # Use 24-hour quote turnover when the provider supplies it; otherwise
        # retain the exchange's own market ordering.
        if any(item[0] > 0 for item in eligible):
            eligible.sort(key=lambda item: (item[0], item[1]), reverse=True)
        else:
            eligible.sort(key=lambda item: item[1], reverse=True)

        try:
            maximum = max(1, int(limit))
        except (TypeError, ValueError):
            maximum = 100

        return [item[2] for item in eligible[:maximum]]
