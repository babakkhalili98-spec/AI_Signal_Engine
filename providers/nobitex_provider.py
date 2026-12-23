
"""
=========================================================
AI SIGNAL ENGINE
Nobitex Provider
Version: 12.0
=========================================================

مسئولیت‌ها
----------
- ارتباط REST با Provider
- دریافت OHLCV
- دریافت Ticker
- دریافت OrderBook
- مدیریت Retry
- مدیریت Rate Limit
- Cache محدود و thread-safe
- تبدیل/تجمیع Timeframeهای مورد نیاز موتور
- اعتبارسنجی داده‌های دریافتی
- ارائه رابط نسبتاً مستقل از Exchange

نکته
----
این فایل هیچ تحلیل تکنیکالی انجام نمی‌دهد.

تمام تحلیل‌ها باید در Engineهای بالاتر انجام شوند.

=========================================================
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Dict, List, Optional

import requests

from config.settings import (
    API_RETRY,
    API_RETRY_DELAY,
    API_TIMEOUT,
    NOBITEX_BASE_URL,
)


logger = logging.getLogger("NobitexProvider")


class NobitexProvider:
    """
    Provider ارتباط با API نوبیتکس.

    این کلاس نباید شامل منطق تحلیل تکنیکال باشد.
    """

    VERSION = "12.0"
    PROVIDER_NAME = "Nobitex"

    # =====================================================
    # INIT
    # =====================================================

    def __init__(
        self,
        base_url: Optional[str] = None,
        timeout: Optional[float] = None,
        retry: Optional[int] = None,
        retry_delay: Optional[float] = None,
        cache_timeout: float = 15.0,
        minimum_request_interval: float = 0.25,
    ) -> None:

        self.base_url = (
            base_url or NOBITEX_BASE_URL
        ).rstrip("/")

        self.timeout = (
            float(timeout)
            if timeout is not None
            else float(API_TIMEOUT)
        )

        self.retry = max(
            1,
            int(retry if retry is not None else API_RETRY),
        )

        self.retry_delay = max(
            0.1,
            float(
                retry_delay
                if retry_delay is not None
                else API_RETRY_DELAY
            ),
        )

        self.cache_timeout = max(
            0.0,
            float(cache_timeout),
        )

        self.minimum_request_interval = max(
            0.0,
            float(minimum_request_interval),
        )

        self.session = requests.Session()

        self.lock = threading.RLock()

        self.cache: Dict[str, Dict[str, Any]] = {}

        self.last_request_time = 0.0

        self.closed = False

        logger.info(
            "Nobitex Provider V12 Loaded"
        )

    # =====================================================
    # CLOSE
    # =====================================================

    def close(self) -> None:
        """
        بستن Session و آزادسازی منابع.
        """

        with self.lock:

            if self.closed:
                return

            try:
                self.session.close()
            except Exception:
                pass

            self.closed = True

            self.cache.clear()

            logger.info(
                "Nobitex Provider closed"
            )

    # =====================================================
    # CONTEXT MANAGER
    # =====================================================

    def __enter__(self):
        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):

        self.close()

    # =====================================================
    # TIMEFRAME NORMALIZATION
    # =====================================================

    @staticmethod
    def _normalize_timeframe(
        timeframe: str,
    ) -> str:

        if timeframe is None:
            return ""

        tf = str(timeframe).strip().lower()

        aliases = {
            "1min": "1m",
            "minute": "1m",
            "minutes": "1m",

            "60m": "1h",

            "120m": "2h",
            "2hr": "2h",

            "240m": "4h",
            "4hr": "4h",

            "360m": "6h",
            "6hr": "6h",

            "480m": "8h",
            "8hr": "8h",

            "720m": "12h",
            "12hr": "12h",

            "24h": "1d",
            "1day": "1d",

            "2day": "2d",
            "2days": "2d",

            "3day": "3d",
            "3days": "3d",

            "1week": "1w",
            "week": "1w",

            "1month": "1mth",
            "1mon": "1mth",
            "month": "1mth",
        }

        return aliases.get(tf, tf)

    # =====================================================
    # API RESOLUTION
    # =====================================================

    @classmethod
    def _resolution(
        cls,
        timeframe: str,
    ) -> Optional[str]:

        tf = cls._normalize_timeframe(
            timeframe
        )

        mapping = {
            "1m": "1",
            "3m": "3",
            "5m": "5",
            "15m": "15",
            "30m": "30",
            "1h": "60",
            "4h": "240",
            "6h": "360",
            "1d": "D",
        }

        return mapping.get(tf)

    # =====================================================
    # PARENT TIMEFRAME
    # =====================================================

    @classmethod
    def _parent_timeframe(
        cls,
        timeframe: str,
    ) -> str:

        tf = cls._normalize_timeframe(
            timeframe
        )

        mapping = {
            "2h": "1h",
            "8h": "4h",
            "12h": "4h",
            "2d": "1d",
            "3d": "1d",
            "1w": "1d",
            "1mth": "1d",
        }

        return mapping.get(tf, tf)

    # =====================================================
    # AGGREGATION FACTOR
    # =====================================================

    @classmethod
    def _factor(
        cls,
        timeframe: str,
    ) -> int:

        tf = cls._normalize_timeframe(
            timeframe
        )

        mapping = {
            "2h": 2,
            "8h": 2,
            "12h": 3,
            "2d": 2,
            "3d": 3,
            "1w": 7,
            "1mth": 30,
        }

        return mapping.get(tf, 1)

    # =====================================================
    # SYMBOL NORMALIZATION
    # =====================================================

    @staticmethod
    def _normalize_symbol(
        symbol: str,
    ) -> str:

        if symbol is None:
            return ""

        return str(symbol).strip().upper()

    # =====================================================
    # LIMIT VALIDATION
    # =====================================================

    @staticmethod
    def _normalize_limit(
        limit: int,
    ) -> int:

        try:
            value = int(limit)
        except Exception:
            value = 300

        return max(
            1,
            min(value, 5000),
        )

    # =====================================================
    # REQUEST THROTTLING
    # =====================================================

    def _throttle(self) -> None:

        if self.minimum_request_interval <= 0:
            return

        with self.lock:

            now = time.monotonic()

            elapsed = (
                now - self.last_request_time
            )

            wait = (
                self.minimum_request_interval
                - elapsed
            )

            if wait > 0:
                time.sleep(wait)

            self.last_request_time = (
                time.monotonic()
            )

    # =====================================================
    # HTTP REQUEST
    # =====================================================

    def _request(
        self,
        method: str,
        url: str,
        *,
        params: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:

        if self.closed:
            logger.error(
                "Provider is closed"
            )
            return None

        method = method.upper()

        for attempt in range(
            1,
            self.retry + 1,
        ):

            try:

                self._throttle()

                response = self.session.request(
                    method=method,
                    url=url,
                    params=params,
                    timeout=self.timeout,
                )

                # -----------------------------------------
                # Rate Limit
                # -----------------------------------------

                if response.status_code == 429:

                    wait = max(
                        self.retry_delay,
                        float(attempt * 2),
                    )

                    logger.warning(
                        "429 rate limit: "
                        f"attempt={attempt}/"
                        f"{self.retry}, "
                        f"wait={wait}s, "
                        f"url={url}"
                    )

                    if attempt < self.retry:
                        time.sleep(wait)

                    continue

                # -----------------------------------------
                # Temporary server errors
                # -----------------------------------------

                if response.status_code in (
                    500,
                    502,
                    503,
                    504,
                ):

                    wait = max(
                        self.retry_delay,
                        float(attempt),
                    )

                    logger.warning(
                        "Temporary HTTP error "
                        f"{response.status_code}: "
                        f"attempt={attempt}/"
                        f"{self.retry}"
                    )

                    if attempt < self.retry:
                        time.sleep(wait)

                    continue

                response.raise_for_status()

                data = response.json()

                if not isinstance(
                    data,
                    dict,
                ):
                    logger.warning(
                        "Unexpected API response type"
                    )
                    return None

                return data

            except requests.RequestException as exc:

                logger.warning(
                    "HTTP request failed: "
                    f"attempt={attempt}/"
                    f"{self.retry}: {exc}"
                )

                if attempt < self.retry:
                    time.sleep(
                        self.retry_delay * attempt
                    )

            except ValueError as exc:

                logger.warning(
                    "Invalid JSON response: "
                    f"{exc}"
                )

                return None

            except Exception as exc:

                logger.exception(
                    "Unexpected provider error: %s",
                    exc,
                )

                if attempt < self.retry:
                    time.sleep(
                        self.retry_delay * attempt
                    )

        return None

    # =====================================================
    # HISTORY API
    # =====================================================

    def _request_history(
        self,
        symbol: str,
        resolution: str,
        countback: int,
    ) -> Optional[Dict[str, Any]]:

        url = (
            f"{self.base_url}"
            "/market/udf/history"
        )

        params = {
            "symbol": symbol,
            "resolution": resolution,
            "to": int(time.time()),
            "countback": int(countback),
        }

        return self._request(
            "GET",
            url,
            params=params,
        )

    # =====================================================
    # PARSE HISTORY
    # =====================================================

    @staticmethod
    def _parse_history(
        data: Optional[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:

        if not data:
            return []

        if data.get("s") != "ok":
            return []

        timestamps = data.get("t") or []
        opens = data.get("o") or []
        highs = data.get("h") or []
        lows = data.get("l") or []
        closes = data.get("c") or []
        volumes = data.get("v") or []

        lengths = [
            len(timestamps),
            len(opens),
            len(highs),
            len(lows),
            len(closes),
            len(volumes),
        ]

        if not lengths:
            return []

        size = min(lengths)

        candles: List[Dict[str, Any]] = []

        for index in range(size):

            try:

                candle = {
                    "time": int(
                        timestamps[index]
                    ),
                    "open": float(
                        opens[index]
                    ),
                    "high": float(
                        highs[index]
                    ),
                    "low": float(
                        lows[index]
                    ),
                    "close": float(
                        closes[index]
                    ),
                    "volume": float(
                        volumes[index]
                    ),
                }

                # -----------------------------------------
                # Basic OHLC validation
                # -----------------------------------------

                if (
                    candle["high"]
                    < candle["low"]
                ):
                    continue

                if (
                    candle["open"] <= 0
                    or candle["high"] <= 0
                    or candle["low"] <= 0
                    or candle["close"] <= 0
                ):
                    continue

                candles.append(candle)

            except (
                TypeError,
                ValueError,
                IndexError,
            ):
                continue

        return candles

    # =====================================================
    # REMOVE DUPLICATE CANDLES
    # =====================================================

    @staticmethod
    def _deduplicate(
        candles: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:

        if not candles:
            return []

        candles = sorted(
            candles,
            key=lambda item: item["time"],
        )

        result: List[Dict[str, Any]] = []

        last_time = None

        for candle in candles:

            current_time = candle["time"]

            if current_time == last_time:
                continue

            result.append(candle)

            last_time = current_time

        return result

    # =====================================================
    # AGGREGATE CANDLES
    # =====================================================

    @staticmethod
    def _aggregate(
        candles: List[Dict[str, Any]],
        factor: int,
    ) -> List[Dict[str, Any]]:

        if factor <= 1:
            return list(candles)

        if len(candles) < factor:
            return []

        result: List[Dict[str, Any]] = []

        index = 0

        while (
            index + factor
            <= len(candles)
        ):

            group = candles[
                index:index + factor
            ]

            if len(group) < factor:
                break

            result.append(
                {
                    "time": group[0]["time"],
                    "open": group[0]["open"],
                    "high": max(
                        item["high"]
                        for item in group
                    ),
                    "low": min(
                        item["low"]
                        for item in group
                    ),
                    "close": group[-1]["close"],
                    "volume": sum(
                        item["volume"]
                        for item in group
                    ),
                }
            )

            index += factor

        return result

    # =====================================================
    # CACHE KEY
    # =====================================================

    @staticmethod
    def _cache_key(
        symbol: str,
        timeframe: str,
        limit: int,
    ) -> str:

        return (
            f"ohlcv:"
            f"{symbol}:"
            f"{timeframe}:"
            f"{limit}"
        )

    # =====================================================
    # CACHE LOAD
    # =====================================================

    def _load_cache(
        self,
        key: str,
    ) -> Optional[Any]:

        if self.cache_timeout <= 0:
            return None

        with self.lock:

            item = self.cache.get(key)

            if item is None:
                return None

            age = (
                time.monotonic()
                - item["time"]
            )

            if age > self.cache_timeout:

                self.cache.pop(
                    key,
                    None,
                )

                return None

            return item["data"]

    # =====================================================
    # CACHE SAVE
    # =====================================================

    def _save_cache(
        self,
        key: str,
        data: Any,
    ) -> None:

        if self.cache_timeout <= 0:
            return

        with self.lock:

            self.cache[key] = {
                "time": time.monotonic(),
                "data": data,
            }

    # =====================================================
    # CLEAR CACHE
    # =====================================================

    def clear_cache(self) -> None:

        with self.lock:
            self.cache.clear()

    # =====================================================
    # GET HISTORY
    # =====================================================

    def get_history(
        self,
        symbol: str,
        timeframe: str,
        limit: int = 300,
    ) -> List[Dict[str, Any]]:

        symbol = self._normalize_symbol(
            symbol
        )

        timeframe = self._normalize_timeframe(
            timeframe
        )

        limit = self._normalize_limit(
            limit
        )

        if not symbol:
            logger.warning(
                "Empty symbol"
            )
            return []

        if not timeframe:
            logger.warning(
                "Empty timeframe"
            )
            return []

        key = self._cache_key(
            symbol,
            timeframe,
            limit,
        )

        cached = self._load_cache(key)

        if cached is not None:
            return list(cached)

        parent_tf = self._parent_timeframe(
            timeframe
        )

        resolution = self._resolution(
            parent_tf
        )

        if resolution is None:

            logger.error(
                "Unsupported timeframe: "
                f"{timeframe}"
            )

            return []

        factor = self._factor(
            timeframe
        )

        countback = (
            limit * factor
            + factor
            + 5
        )

        raw = self._request_history(
            symbol=symbol,
            resolution=resolution,
            countback=countback,
        )

        candles = self._parse_history(
            raw
        )

        if not candles:

            logger.warning(
                "No history received: "
                f"{symbol} {timeframe}"
            )

            return []

        candles = self._deduplicate(
            candles
        )

        if factor > 1:

            candles = self._aggregate(
                candles,
                factor,
            )

        if not candles:
            return []

        candles = candles[-limit:]

        result = list(candles)

        self._save_cache(
            key,
            result,
        )

        return result

    # =====================================================
    # OHLCV
    # =====================================================

    def get_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        limit: int = 300,
    ) -> List[Dict[str, Any]]:

        return self.get_history(
            symbol=symbol,
            timeframe=timeframe,
            limit=limit,
        )

    # =====================================================
    # MARKET DATA
    # =====================================================

    def get_market_data(
        self,
        symbol: str,
        timeframe: str,
        limit: int = 300,
    ) -> Optional[Dict[str, Any]]:

        candles = self.get_history(
            symbol=symbol,
            timeframe=timeframe,
            limit=limit,
        )

        if not candles:
            return None

        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "candles": candles,
            "time": [
                candle["time"]
                for candle in candles
            ],
            "open": [
                candle["open"]
                for candle in candles
            ],
            "high": [
                candle["high"]
                for candle in candles
            ],
            "low": [
                candle["low"]
                for candle in candles
            ],
            "close": [
                candle["close"]
                for candle in candles
            ],
            "volume": [
                candle["volume"]
                for candle in candles
            ],
            "last_price": candles[-1]["close"],
        }

    # =====================================================
    # TICKER
    # =====================================================

    def get_ticker(
        self,
        symbol: str,
    ) -> Optional[Dict[str, Any]]:

        symbol = self._normalize_symbol(
            symbol
        )

        if not symbol:
            return None

        candles = self.get_history(
            symbol=symbol,
            timeframe="1h",
            limit=2,
        )

        if not candles:
            return None

        last = candles[-1]

        return {
            "symbol": symbol,
            "last": last["close"],
            "price": last["close"],
            "open": last["open"],
            "high": last["high"],
            "low": last["low"],
            "volume": last["volume"],
            "time": last["time"],
        }

    # =====================================================
    # LAST PRICE
    # =====================================================

    def get_last_price(
        self,
        symbol: str,
    ) -> Optional[float]:

        ticker = self.get_ticker(
            symbol
        )

        if not ticker:
            return None

        return ticker.get("last")

    # =====================================================
    # ORDERBOOK
    # =====================================================

    def get_orderbook(
        self,
        symbol: str,
    ) -> Dict[str, Any]:

        symbol = self._normalize_symbol(
            symbol
        )

        if not symbol:
            return {}

        url = (
            f"{self.base_url}"
            f"/v2/orderbook/{symbol}"
        )

        data = self._request(
            "GET",
            url,
        )

        if data is None:
            return {}

        return data

    # =====================================================
    # SYMBOLS
    # =====================================================

    def get_symbols(self) -> List[str]:

        # فعلاً fallback موجود است.
        # در مرحله Provider استاندارد باید
        # دریافت لیست واقعی بازار از Exchange
        # جایگزین این بخش شود.

        return [
            "BTCUSDT",
            "ETHUSDT",
            "BNBUSDT",
            "SOLUSDT",
            "XRPUSDT",
            "DOGEUSDT",
            "ADAUSDT",
            "AVAXUSDT",
        ]

    # =====================================================
    # SUPPORTED TIMEFRAMES
    # =====================================================

    @classmethod
    def get_supported_timeframes(
        cls,
    ) -> List[str]:

        return [
            "1m",
            "3m",
            "5m",
            "15m",
            "30m",
            "1h",
            "2h",
            "4h",
            "6h",
            "8h",
            "12h",
            "1d",
            "2d",
            "3d",
            "1w",
            "1mth",
        ]

    # =====================================================
    # PING
    # =====================================================

    def ping(self) -> bool:

        if self.closed:
            return False

        url = (
            f"{self.base_url}"
            "/market/stats"
        )

        params = {
            "srcCurrency": "BTC",
            "dstCurrency": "USDT",
        }

        data = self._request(
            "GET",
            url,
            params=params,
        )

        return data is not None

    # =====================================================
    # SERVER TIME
    # =====================================================

    def get_server_time(
        self,
    ) -> Optional[int]:

        """
        در صورت وجود endpoint رسمی زمان سرور،
        باید در این متد استفاده شود.

        فعلاً زمان محلی سیستم فقط fallback است.
        """

        try:
            return int(time.time())
        except Exception:
            return None

    # =====================================================
    # INFO
    # =====================================================

    def info(self) -> Dict[str, Any]:

        return {
            "provider": self.PROVIDER_NAME,
            "version": self.VERSION,
            "base_url": self.base_url,
            "connected": self.ping(),
            "cache_items": len(self.cache),
            "cache_timeout": self.cache_timeout,
            "retry": self.retry,
            "timeout": self.timeout,
            "closed": self.closed,
        }

    # =====================================================
    # HEALTH CHECK
    # =====================================================

    def health_check(
        self,
    ) -> Dict[str, Any]:

        if self.closed:

            return {
                "status": "ERROR",
                "provider": self.PROVIDER_NAME,
                "connected": False,
                "error": "Provider is closed",
            }

        try:

            connected = self.ping()

            candles = self.get_history(
                symbol="BTCUSDT",
                timeframe="1h",
                limit=2,
            )

            status = (
                "OK"
                if connected and len(candles) >= 2
                else "DEGRADED"
            )

            return {
                "status": status,
                "provider": self.PROVIDER_NAME,
                "connected": connected,
                "candles": len(candles),
                "cache": len(self.cache),
            }

        except Exception as exc:

            logger.exception(
                "Provider health check failed"
            )

            return {
                "status": "ERROR",
                "provider": self.PROVIDER_NAME,
                "connected": False,
                "error": str(exc),
            }

    # =====================================================
    # DATA VALIDATION
    # =====================================================

    @staticmethod
    def validate_candles(
        candles: List[Dict[str, Any]],
    ) -> Dict[str, Any]:

        if not candles:

            return {
                "valid": False,
                "count": 0,
                "reason": "EMPTY_DATA",
            }

        previous_time = None

        for candle in candles:

            required = (
                "time",
                "open",
                "high",
                "low",
                "close",
                "volume",
            )

            for field in required:

                if field not in candle:

                    return {
                        "valid": False,
                        "count": len(candles),
                        "reason": (
                            f"MISSING_FIELD:{field}"
                        ),
                    }

            try:

                timestamp = int(
                    candle["time"]
                )

                open_price = float(
                    candle["open"]
                )

                high_price = float(
                    candle["high"]
                )

                low_price = float(
                    candle["low"]
                )

                close_price = float(
                    candle["close"]
                )

                volume = float(
                    candle["volume"]
                )

            except (
                TypeError,
                ValueError,
            ):

                return {
                    "valid": False,
                    "count": len(candles),
                    "reason": "INVALID_NUMBER",
                }

            if (
                open_price <= 0
                or high_price <= 0
                or low_price <= 0
                or close_price <= 0
            ):

                return {
                    "valid": False,
                    "count": len(candles),
                    "reason": "INVALID_PRICE",
                }

            if high_price < low_price:

                return {
                    "valid": False,
                    "count": len(candles),
                    "reason": "HIGH_LT_LOW",
                }

            if volume < 0:

                return {
                    "valid": False,
                    "count": len(candles),
                    "reason": "NEGATIVE_VOLUME",
                }

            if (
                previous_time is not None
                and timestamp <= previous_time
            ):

                return {
                    "valid": False,
                    "count": len(candles),
                    "reason": "TIME_NOT_ASCENDING",
                }

            previous_time = timestamp

        return {
            "valid": True,
            "count": len(candles),
            "reason": None,
        }


__all__ = [
    "NobitexProvider",
]

