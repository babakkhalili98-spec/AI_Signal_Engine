"""
=========================================================
AI SIGNAL ENGINE
Exchange Client
Version : 5.0
=========================================================

Exchange Gateway

تمام ارتباط موتور با صرافی از این کلاس انجام می‌شود.

هدف:
- جداسازی کامل Engine از Exchange Provider
- پشتیبانی از Tabdeal
- امکان اضافه کردن Provider جدید بدون تغییر Engine
- حفظ APIهای قدیمی برای سازگاری با پروژه
- استانداردسازی OHLCV
- مدیریت اتصال و Health Check
- آماده برای اجرای Research / Backtest / Signal

=========================================================
"""

from __future__ import annotations

import logging
from typing import Any, Optional

import config.settings as Settings


class ExchangeClient:
    """
    Exchange Gateway

    سایر قسمت‌های پروژه نباید مستقیماً Provider را بسازند.
    همه ارتباطات باید از این کلاس عبور کند.
    """

    # =====================================================
    # INIT
    # =====================================================

    def __init__(
        self,
        provider: Optional[Any] = None,
        exchange_name: Optional[str] = None,
        live_trading_enabled: Optional[bool] = None,
    ):
        self.logger = logging.getLogger(
            "ExchangeClient"
        )

        self.connected = False

        self.live_trading_enabled = (
            bool(live_trading_enabled)
            if live_trading_enabled is not None
            else bool(getattr(Settings, "LIVE_TRADING_ENABLED", False))
        )

        self.provider = provider

        if self.provider is None:

            selected_exchange = (
                exchange_name
                or getattr(
                    Settings,
                    "EXCHANGE_NAME",
                    "TABDEAL",
                )
            )

            self.provider = self._create_provider(
                selected_exchange
            )

        self.exchange_name = (
            exchange_name
            or getattr(
                Settings,
                "EXCHANGE_NAME",
                self.provider.__class__.__name__,
            )
        )

    # =====================================================
    # PROVIDER FACTORY
    # =====================================================

    def _create_provider(
        self,
        exchange_name: str,
    ) -> Any:
        """
        ساخت Provider بر اساس نام صرافی.
        """

        name = str(
            exchange_name
        ).strip().upper()

        if name in {
            "TABDEAL",
            "TABADOL",
            "تبدیل",
        }:

            try:

                from providers.tabdeal_provider import (
                    TabdealProvider
                )

            except ImportError as exc:

                raise ImportError(
                    "TabdealProvider is not available. "
                    "Create providers/tabdeal_provider.py "
                    "before using EXCHANGE_NAME='TABDEAL'."
                ) from exc

            return TabdealProvider()

        raise ValueError(
            f"Unsupported exchange provider: {exchange_name}"
        )

    # =====================================================
    # CONNECT
    # =====================================================

    def connect(self) -> bool:
        """
        اتصال به Provider.
        """

        try:

            self.connected = bool(
                self.provider.ping()
            )

            if self.connected:

                self.logger.info(
                    "Connected To %s",
                    self.exchange_name,
                )

            else:

                self.logger.error(
                    "Connection Failed: %s",
                    self.exchange_name,
                )

            return self.connected

        except Exception as exc:

            self.connected = False

            self.logger.exception(
                "Exchange connection failed: %s",
                exc,
            )

            return False

    # =====================================================
    # DISCONNECT
    # =====================================================

    def disconnect(self) -> None:
        """
        قطع ارتباط.
        """

        try:

            close_method = getattr(
                self.provider,
                "close",
                None,
            )

            if callable(close_method):

                close_method()

        except Exception as exc:

            self.logger.exception(
                "Provider close failed: %s",
                exc,
            )

        finally:

            self.connected = False

    # =====================================================
    # RECONNECT
    # =====================================================

    def reconnect(self) -> bool:

        self.disconnect()

        return self.connect()

    # =====================================================
    # PING
    # =====================================================

    def ping(self) -> bool:

        try:

            return bool(
                self.provider.ping()
            )

        except Exception as exc:

            self.logger.exception(
                "Provider ping failed: %s",
                exc,
            )

            return False

    # =====================================================
    # HEALTH CHECK
    # =====================================================

    def health_check(self) -> dict:
        """
        Health information.

        نکته:
        شکست server_time نباید باعث شود کل health check
        با Exception متوقف شود.
        """

        result = {
            "provider": self.provider_name,
            "exchange": self.exchange_name,
            "connected": self.connected,
            "ping": False,
            "server_time": None,
            "status": "DOWN",
        }

        try:

            result["ping"] = bool(
                self.provider.ping()
            )

        except Exception as exc:

            self.logger.warning(
                "Ping health check failed: %s",
                exc,
            )

        try:

            result["server_time"] = (
                self.provider.get_server_time()
            )

        except Exception as exc:

            self.logger.warning(
                "Server time health check failed: %s",
                exc,
            )

        if result["ping"]:

            result["status"] = "OK"

        return result

    # =====================================================
    # SYMBOLS
    # =====================================================

    def symbols(self):
        """
        دریافت لیست نمادها.
        """

        method = getattr(
            self.provider,
            "get_symbols",
            None,
        )

        if not callable(method):

            raise NotImplementedError(
                "Provider does not support get_symbols()"
            )

        return method()

    get_symbols = symbols

    # =====================================================
    # TICKER
    # =====================================================

    def ticker(
        self,
        symbol: str,
    ) -> dict:
        """
        اطلاعات ticker.
        """

        method = getattr(
            self.provider,
            "get_ticker",
            None,
        )

        if not callable(method):

            raise NotImplementedError(
                "Provider does not support get_ticker()"
            )

        return method(symbol)

    get_ticker = ticker

    def tickers(self):
        """Return a provider's all-market ticker snapshot when supported."""
        method = getattr(self.provider, "get_all_tickers", None)
        if not callable(method):
            return []
        result = method()
        return result if isinstance(result, list) else []

    get_all_tickers = tickers

    # =====================================================
    # LAST PRICE
    # =====================================================

    def last_price(
        self,
        symbol: str,
    ) -> Optional[float]:
        """
        آخرین قیمت.
        """

        ticker = self.ticker(
            symbol
        )

        if not ticker:

            return None

        return ticker.get(
            "last"
        )

    get_last_price = last_price

    # =====================================================
    # ORDER BOOK
    # =====================================================

    def orderbook(
        self,
        symbol: str,
    ) -> dict:
        """
        دفتر سفارشات.
        """

        method = getattr(
            self.provider,
            "get_orderbook",
            None,
        )

        if not callable(method):

            raise NotImplementedError(
                "Provider does not support get_orderbook()"
            )

        return method(symbol)

    get_orderbook = orderbook

    # =====================================================
    # OHLCV
    # =====================================================

    def ohlcv(
        self,
        symbol: str,
        timeframe: str = "15m",
        limit: int = 500,
    ) -> list:
        """
        استاندارد اصلی دریافت کندل.

        همه Engineها باید از OHLCV استاندارد استفاده کنند.
        """

        method = getattr(
            self.provider,
            "get_ohlcv",
            None,
        )

        if not callable(method):

            raise NotImplementedError(
                "Provider does not support get_ohlcv()"
            )

        return method(
            symbol=symbol,
            timeframe=timeframe,
            limit=limit,
        )

    get_ohlcv = ohlcv

    # =====================================================
    # KLINES
    # =====================================================

    def klines(
        self,
        symbol: str,
        timeframe: str = "15m",
        limit: int = 500,
    ) -> list:
        """
        Compatibility alias.

        در معماری جدید OHLCV نام استاندارد است،
        اما برای کدهای قدیمی klines حفظ می‌شود.
        """

        return self.ohlcv(
            symbol=symbol,
            timeframe=timeframe,
            limit=limit,
        )

    get_klines = klines

    # =====================================================
    # OHLC
    # =====================================================

    def ohlc(
        self,
        symbol: str,
        timeframe: str = "15m",
        limit: int = 500,
    ) -> list:
        """
        Compatibility alias.
        """

        return self.ohlcv(
            symbol=symbol,
            timeframe=timeframe,
            limit=limit,
        )

    get_ohlc = ohlc

    # =====================================================
    # SERVER TIME
    # =====================================================

    def server_time(self):

        method = getattr(
            self.provider,
            "get_server_time",
            None,
        )

        if not callable(method):

            raise NotImplementedError(
                "Provider does not support get_server_time()"
            )

        return method()

    get_server_time = server_time

    # =====================================================
    # PROVIDER INFO
    # =====================================================

    def provider_info(self) -> dict:
        """
        اطلاعات Provider.
        """

        method = getattr(
            self.provider,
            "info",
            None,
        )

        if callable(method):

            try:

                info = method()

                if isinstance(
                    info,
                    dict,
                ):

                    return info

            except Exception as exc:

                self.logger.warning(
                    "Provider info failed: %s",
                    exc,
                )

        return {
            "name": self.provider_name,
            "exchange": self.exchange_name,
            "connected": self.connected,
        }

    # =====================================================
    # BALANCE
    # =====================================================

    def balance(self):

        method = getattr(
            self.provider,
            "get_balance",
            None,
        )

        if not callable(method):

            return None

        return method()

    get_balance = balance

    # =====================================================
    # POSITIONS
    # =====================================================

    def positions(self):

        method = getattr(
            self.provider,
            "get_positions",
            None,
        )

        if not callable(method):

            return []

        return method()

    get_positions = positions

    # =====================================================
    # OPEN ORDERS
    # =====================================================

    def open_orders(self):

        method = getattr(
            self.provider,
            "get_open_orders",
            None,
        )

        if not callable(method):

            return []

        return method()

    get_open_orders = open_orders

    # =====================================================
    # CANCEL ORDER
    # =====================================================

    def cancel_order(
        self,
        order_id,
    ):

        if not (
            self.live_trading_enabled
            and getattr(Settings, "TRADE_EXECUTION_ENABLED", False)
            and getattr(Settings, "LIVE_TRADING_ENABLED", False)
        ):
            raise PermissionError("Order cancellation is disabled while trade execution is off")

        method = getattr(
            self.provider,
            "cancel_order",
            None,
        )

        if not callable(method):

            raise NotImplementedError(
                "Provider does not support cancel_order()"
            )

        return method(
            order_id
        )

    # =====================================================
    # PLACE ORDER
    # =====================================================

    def place_order(
        self,
        **kwargs,
    ):

        if not (
            self.live_trading_enabled
            and getattr(Settings, "TRADE_EXECUTION_ENABLED", False)
            and getattr(Settings, "LIVE_TRADING_ENABLED", False)
        ):
            raise PermissionError(
                "Order placement is disabled. Both TRADE_EXECUTION_ENABLED "
                "and LIVE_TRADING_ENABLED must be explicitly enabled."
            )

        method = getattr(
            self.provider,
            "place_order",
            None,
        )

        if not callable(method):

            raise NotImplementedError(
                "Provider does not support place_order()"
            )

        return method(
            **kwargs
        )

    # =====================================================
    # SHUTDOWN
    # =====================================================

    def shutdown(self):

        try:

            self.disconnect()

        except Exception as exc:

            self.logger.exception(
                "Exchange shutdown failed: %s",
                exc,
            )

        self.logger.info(
            "Exchange Client Closed"
        )

    # =====================================================
    # STATUS
    # =====================================================

    @property
    def is_connected(self) -> bool:

        return self.connected

    # =====================================================
    # PROVIDER NAME
    # =====================================================

    @property
    def provider_name(self) -> str:

        return self.provider.__class__.__name__

    # =====================================================
    # STRING
    # =====================================================

    def __repr__(self):

        return (
            f"<ExchangeClient "
            f"exchange={self.exchange_name} "
            f"provider={self.provider_name} "
            f"connected={self.connected}>"
        )

    # =====================================================
    # CONTEXT MANAGER
    # =====================================================

    def __enter__(self):

        self.connect()

        return self

    def __exit__(
        self,
        exc_type,
        exc_val,
        exc_tb,
    ):

        self.shutdown()

        return False
