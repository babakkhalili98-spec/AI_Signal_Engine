"""Lightweight, exchange-aware crypto symbol universe selection."""

import re


class AssetUniverse:
    STABLE_BASES = {
        "USDT", "USDC", "BUSD", "DAI", "TUSD", "FDUSD",
        "USDE", "USDS", "USDP", "PYUSD", "EUR", "TRY",
    }
    LEVERAGED_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR", "3L", "3S", "5L", "5S")

    def __init__(self, exchange, logger=None, additional_sources=None, market_cap_provider=None):
        self.sources = [exchange]
        self.sources.extend(list(additional_sources or []))
        self.logger = logger
        self.market_cap_provider = market_cap_provider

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
        volume_by_symbol = {}
        raw_by_symbol = {}
        order = 0

        for source in self.sources:
            connected = getattr(source, "connected", None)
            if connected is None:
                connection_check = getattr(source, "is_connected", None)
                if callable(connection_check):
                    try:
                        connected = bool(connection_check())
                    except Exception:
                        connected = False
            if connected is False:
                continue

            symbol_method = (
                getattr(source, "symbols", None)
                or getattr(source, "get_symbols", None)
            )
            if not callable(symbol_method):
                continue

            try:
                raw_symbols = symbol_method()
            except Exception as exc:
                if self.logger:
                    self.logger.warning(
                        "Could not load symbols from %s: %s",
                        type(source).__name__,
                        exc,
                    )
                continue

            if not isinstance(raw_symbols, (list, tuple)):
                continue

            ticker_method = (
                getattr(source, "tickers", None)
                or getattr(source, "get_all_tickers", None)
            )
            try:
                tickers = ticker_method() if callable(ticker_method) else []
            except Exception:
                tickers = []

            for ticker in tickers if isinstance(tickers, list) else []:
                if not isinstance(ticker, dict):
                    continue
                symbol = self.normalize_symbol(
                    ticker.get("symbol") or ticker.get("s")
                )
                if symbol:
                    volume_by_symbol[symbol] = max(
                        volume_by_symbol.get(symbol, 0.0),
                        self._volume_value(ticker),
                    )

            for raw_symbol in raw_symbols:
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
                if normalized not in raw_by_symbol:
                    raw_by_symbol[normalized] = (order, str(raw_symbol))
                order += 1

        eligible = [
            (
                volume_by_symbol.get(normalized, 0.0),
                -position,
                raw_symbol,
            )
            for normalized, (position, raw_symbol) in raw_by_symbol.items()
        ]

        try:
            maximum = max(1, int(limit))
        except (TypeError, ValueError):
            maximum = 100

        if not eligible:
            if self.logger and self.market_cap_provider is not None:
                self.logger.warning(
                    "No exchange-listed USDT markets are available; using configured fallback symbols"
                )
            return fallback

        if self.market_cap_provider is not None:
            method = getattr(self.market_cap_provider, "get_top_symbols", None)
            if not callable(method):
                raise TypeError("Market-cap provider must expose get_top_symbols(limit)")
            try:
                ranked_bases = method(limit=min(maximum * 3, 250))
            except Exception as exc:
                if self.logger:
                    self.logger.warning(
                        "Market-cap ranking unavailable; using configured fallback symbols without volume substitution: %s",
                        exc,
                    )
                return fallback

            available_by_base = {}
            for normalized, (position, raw_symbol) in raw_by_symbol.items():
                base = normalized[:-len(quote)]
                available_by_base.setdefault(base, (position, raw_symbol))

            selected = []
            seen_bases = set()
            for raw_base in ranked_bases:
                base = self.normalize_symbol(raw_base)
                if not base or base in seen_bases or base in self.STABLE_BASES:
                    continue
                seen_bases.add(base)
                match = available_by_base.get(base)
                if match is not None:
                    selected.append(match[1])
                if len(selected) >= maximum:
                    break
            if selected:
                return selected
            if self.logger:
                self.logger.warning(
                    "No ranked market-cap assets are listed; using configured fallback symbols"
                )
            return fallback

        # Legacy fallback for callers that have not configured a market-cap provider.
        # The production application always injects CoinGecko market-cap ranking.
        if any(item[0] > 0 for item in eligible):
            eligible.sort(key=lambda item: (item[0], item[1]), reverse=True)
        else:
            eligible.sort(key=lambda item: item[1], reverse=True)

        return [item[2] for item in eligible[:maximum]]
