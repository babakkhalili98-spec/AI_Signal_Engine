"""
=========================================================
AI SIGNAL ENGINE
Scanner
Version : 4.0
=========================================================

Responsibilities:
- Scan multiple symbols
- Scan multiple timeframes
- Connect SignalEngine -> RiskManager -> ScoreEngine
- Support DNA-aware scoring/risk
- Reject invalid / stale candidates
- Rank candidates globally
- Respect maximum simultaneous positions
- Preserve backward compatibility with run(symbols, timeframe)
- Avoid duplicate candidates in the same scan cycle

Live trading remains disabled.
Scanner only produces and stores validated signal candidates.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import logging
import math
import traceback


from core.market_data import MarketData
from signal_engine.signal_engine import SignalEngine


class Scanner:

    VERSION = "4.0"

    DEFAULT_MAX_OPEN_POSITIONS = 7
    DEFAULT_MAX_WORKERS = 8
    DEFAULT_LIMIT = 300
    DEFAULT_MIN_SCORE = 0.0
    MAX_SIGNAL_AGE_SECONDS = 3600

    # =====================================================
    # INIT
    # =====================================================

    def __init__(
        self,
        logger,
        exchange,
        database,
        score_engine,
        risk_manager,
        dna_selector=None,
        max_workers=None,
        max_open_positions=None,
        market=None,
        signal_engine=None,
    ):

        self.logger = (
            logger
            if logger is not None
            else logging.getLogger("Scanner")
        )

        self.exchange = exchange
        self.database = database

        self.score_engine = score_engine
        self.risk_manager = risk_manager

        self.dna_selector = dna_selector

        self.market = (
            market
            if market is not None
            else MarketData(client=exchange)
        )
        self.signal_engine = (
            signal_engine
            if signal_engine is not None
            else SignalEngine()
        )

        self.max_workers = (
            int(max_workers)
            if max_workers
            else self.DEFAULT_MAX_WORKERS
        )

        self.max_open_positions = (
            int(max_open_positions)
            if max_open_positions
            else self.DEFAULT_MAX_OPEN_POSITIONS
        )

    # =====================================================
    # HELPERS
    # =====================================================

    @staticmethod
    def _utc_now():
        return datetime.now(timezone.utc)

    @staticmethod
    def _normalize_score(score_result):
        """
        ScoreEngine v4 returns a dictionary.

        Older ScoreEngine versions may return a numeric value.
        Keep compatibility with both.
        """

        if isinstance(score_result, dict):

            score = score_result.get(
                "final_score",
                score_result.get("score", 0),
            )

            try:
                return float(score)

            except (TypeError, ValueError):
                return 0.0

        try:
            return float(score_result)

        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _signal_key(signal):
        """
        Candidate identity inside one scan cycle.

        Same asset + direction + timeframe is considered
        the same candidate.
        """

        return (
            str(signal.get("symbol", "")).upper(),
            str(signal.get("signal", "")).upper(),
            str(signal.get("timeframe", "")).upper(),
        )

    @staticmethod
    def _market_size(signal):
        """
        Used only as a deterministic tie-breaker.

        Prefer explicit market-cap / liquidity fields when
        available. Otherwise fall back to zero.
        """

        candidates = [
            signal.get("market_cap"),
            signal.get("market_cap_usd"),
            signal.get("volume_24h"),
            signal.get("quote_volume"),
        ]

        for value in candidates:

            try:

                return float(value)

            except (TypeError, ValueError):
                continue

        metadata = signal.get("metadata", {})

        if isinstance(metadata, dict):

            for key in (
                "market_cap",
                "market_cap_usd",
                "volume_24h",
                "quote_volume",
            ):

                try:

                    return float(metadata.get(key, 0))

                except (TypeError, ValueError):
                    continue

        return 0.0

    @staticmethod
    def _timeframe_seconds(timeframe):
        value = str(timeframe or "").strip()
        if not value:
            return None

        try:
            if value.endswith("M") and value[:-1].isdigit():
                return int(value[:-1]) * 30 * 24 * 60 * 60

            unit = value[-1].lower()
            amount = int(value[:-1])
            multipliers = {
                "m": 60,
                "h": 60 * 60,
                "d": 24 * 60 * 60,
                "w": 7 * 24 * 60 * 60,
            }
            multiplier = multipliers.get(unit)
            return amount * multiplier if multiplier else None
        except (TypeError, ValueError):
            return None

    def _is_fresh(self, signal):
        """
        Reject malformed, stale, or implausibly future-dated signals.

        Prefer the source candle timestamp when available. Candle timestamps
        are opening times, so allow up to two full timeframe intervals.
        """

        market_timestamp = signal.get("market_timestamp")
        timestamp = (
            market_timestamp
            or signal.get("created_at")
            or signal.get("timestamp")
            or signal.get("signal_time")
        )

        if timestamp is None:
            return True

        try:
            if isinstance(timestamp, datetime):
                dt = timestamp
            else:
                text = str(timestamp).strip()

                try:
                    numeric_timestamp = float(text)
                except (TypeError, ValueError):
                    numeric_timestamp = None

                if numeric_timestamp is not None:
                    if not math.isfinite(numeric_timestamp):
                        return False
                    if abs(numeric_timestamp) >= 1e12:
                        numeric_timestamp /= 1000.0
                    dt = datetime.fromtimestamp(
                        numeric_timestamp,
                        tz=timezone.utc,
                    )
                else:
                    if text.endswith("Z"):
                        text = text[:-1] + "+00:00"
                    dt = datetime.fromisoformat(text)

            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)

            age = (
                self._utc_now() - dt.astimezone(timezone.utc)
            ).total_seconds()

            if market_timestamp is not None:
                timeframe_seconds = self._timeframe_seconds(
                    signal.get("timeframe")
                )
                max_age = (
                    max(
                        self.MAX_SIGNAL_AGE_SECONDS,
                        timeframe_seconds * 2,
                    )
                    if timeframe_seconds
                    else self.MAX_SIGNAL_AGE_SECONDS
                )
            else:
                max_age = self.MAX_SIGNAL_AGE_SECONDS

            return -300 <= age <= max_age

        except (OverflowError, OSError, TypeError, ValueError):
            self.logger.warning(
                "Rejecting signal with invalid timestamp: %r",
                timestamp,
            )
            return False

    def _minimum_score(self, signal):
        """
        Prefer the minimum score calculated by ScoreEngine.

        If no minimum is supplied, use zero here and let the
        ScoreEngine decide validity.
        """

        score_result = signal.get("score_result")

        if isinstance(score_result, dict):

            value = score_result.get(
                "minimum_score",
                score_result.get(
                    "min_score",
                    score_result.get("dna_minimum_score"),
                ),
            )

            if value is not None:

                try:
                    return float(value)

                except (TypeError, ValueError):
                    pass

        dna = signal.get("dna")

        if isinstance(dna, dict):

            value = dna.get(
                "minimum_score",
                dna.get("min_score"),
            )

            if value is not None:

                try:
                    return float(value)

                except (TypeError, ValueError):
                    pass

        return self.DEFAULT_MIN_SCORE

    # =====================================================
    # OPEN POSITIONS
    # =====================================================

    def get_open_positions(self):
        """
        Read current OPEN trades from the database.

        Position limits are a safety control: if the database cannot
        provide a trustworthy position list, selection must stop rather
        than treating the failure as zero open positions.
        """

        if self.database is None:
            raise RuntimeError(
                "Cannot enforce position limits: database is unavailable"
            )

        getter = getattr(
            self.database,
            "get_open_trades",
            None,
        )

        if not callable(getter):
            raise RuntimeError(
                "Cannot enforce position limits: "
                "database.get_open_trades is unavailable"
            )

        try:
            rows = getter()
            if rows is None:
                raise RuntimeError(
                    "Database returned no open-position result"
                )
            return list(rows)

        except Exception as exc:
            self.logger.exception(
                "Failed to read open trades; refusing position selection"
            )
            raise RuntimeError(
                "Cannot enforce position limits because open trades "
                "could not be read"
            ) from exc

    def get_open_position_count(self):
        return len(
            self.get_open_positions()
        )

    def get_available_position_slots(self):
        """
        Number of additional positions that may be selected.
        """

        open_count = self.get_open_position_count()

        slots = (
            self.max_open_positions
            - open_count
        )

        return max(0, slots)

    # =====================================================
    # DUPLICATE CONTROL
    # =====================================================

    def _has_existing_open_position(
        self,
        signal,
        open_positions,
    ):
        """
        Prevent selecting another position for the exact
        same symbol + direction + timeframe.
        """

        symbol = str(
            signal.get("symbol", "")
        ).upper()

        direction = str(
            signal.get("signal", "")
        ).upper()

        timeframe = str(
            signal.get("timeframe", "")
        ).upper()

        for position in open_positions:

            try:

                row_symbol = str(
                    position["symbol"]
                ).upper()

                row_direction = str(
                    position["signal_type"]
                ).upper()

                row_timeframe = str(
                    position["timeframe"]
                ).upper()

                if (
                    row_symbol == symbol
                    and row_direction == direction
                    and row_timeframe == timeframe
                ):

                    return True

            except Exception:
                continue

        return False

    # =====================================================
    # SINGLE SYMBOL SCAN
    # =====================================================

    def scan_symbol(
        self,
        symbol,
        timeframe,
    ):

        try:

            data = self.market.get_market_data(
                symbol=symbol,
                timeframe=timeframe,
                limit=self.DEFAULT_LIMIT,
            )

            if data is None:
                return None

            signal = self.signal_engine.analyze(
                symbol=symbol,
                timeframe=timeframe,
                data=data,
            )

            if isinstance(signal, dict):
                candles = data.get("candles") if isinstance(data, dict) else None
                if candles:
                    latest_candle = candles[-1]
                    if isinstance(latest_candle, dict):
                        market_timestamp = latest_candle.get(
                            "timestamp",
                            latest_candle.get("time"),
                        )
                        if market_timestamp is not None:
                            signal["market_timestamp"] = market_timestamp

            if signal is None:
                return None

            if not isinstance(signal, dict):
                return None

            if str(
                signal.get("signal", "")
            ).upper() in (
                "",
                "NO TRADE",
                "NONE",
            ):
                return None

            # Ensure identity fields exist.
            signal["symbol"] = signal.get(
                "symbol",
                symbol,
            )

            signal["timeframe"] = signal.get(
                "timeframe",
                timeframe,
            )

            # =============================================
            # RISK
            # =============================================

            risk = self.risk_manager.calculate(
                symbol=symbol,
                signal=signal,
                data=data,
            )

            if not isinstance(risk, dict):
                return None

            if risk.get("valid") is False:
                return None

            if risk.get("status") in (
                "INVALID",
                "REJECTED",
                "INSUFFICIENT_DATA",
            ):
                return None

            signal["risk"] = risk

            # =============================================
            # SCORE
            # =============================================

            score_result = self.score_engine.calculate(
                signal
            )

            score = self._normalize_score(
                score_result
            )

            signal["score_result"] = (
                score_result
            )

            signal["score"] = score
            signal["final_score"] = score

            minimum_score = (
                self._minimum_score(signal)
            )

            if score < minimum_score:
                return None

            # =============================================
            # RR
            # =============================================

            rr = risk.get("rr")

            if rr is None:

                rr = risk.get(
                    "risk_reward",
                    0,
                )

            try:
                rr = float(rr)

            except (TypeError, ValueError):
                rr = 0.0

            if rr < 1.0:
                return None

            # =============================================
            # FRESHNESS
            # =============================================

            if not self._is_fresh(signal):
                return None

            # =============================================
            # CREATED AT
            # =============================================

            if not signal.get("created_at"):

                signal["created_at"] = (
                    self._utc_now().isoformat()
                )

            # =============================================
            # METADATA
            # =============================================

            metadata = signal.get(
                "metadata"
            )

            if not isinstance(metadata, dict):

                metadata = {}

                signal["metadata"] = metadata

            data_source = data.get("source", "UNKNOWN") if isinstance(data, dict) else "UNKNOWN"
            signal["data_source"] = data_source
            metadata.setdefault("data_source", data_source)

            # Promote normalized risk levels to the signal contract.
            risk_levels = {
                "entry": risk.get("entry"),
                "stop_loss": risk.get("stop_loss", risk.get("sl")),
                "sl": risk.get("sl", risk.get("stop_loss")),
                "tp1": risk.get("tp1"),
                "tp2": risk.get("tp2"),
                "tp3": risk.get("tp3"),
            }

            for key, value in risk_levels.items():
                if value is not None:
                    signal.setdefault(key, value)
                    metadata.setdefault(key, value)

            return signal

        except Exception:

            self.logger.exception(
                traceback.format_exc()
            )

            return None

    # =====================================================
    # MULTI-SYMBOL / ONE TIMEFRAME
    # =====================================================

    def scan_market(
        self,
        symbols,
        timeframe,
    ):

        if not symbols:
            return []

        results = []

        with ThreadPoolExecutor(
            max_workers=self.max_workers
        ) as executor:

            futures = {
                executor.submit(
                    self.scan_symbol,
                    symbol,
                    timeframe,
                ): symbol
                for symbol in symbols
            }

            for future in as_completed(futures):

                symbol = futures[future]

                try:

                    signal = future.result()

                    if signal is not None:
                        results.append(signal)

                except Exception:

                    self.logger.exception(
                        f"Scan failed: {symbol}"
                    )

        return self.deduplicate_signals(
            results
        )

    # =====================================================
    # ALL TIMEFRAMES
    # =====================================================

    def scan_all_timeframes(
        self,
        symbols,
        timeframes,
    ):
        """
        Scan every symbol on every timeframe.

        This is the new global candidate-generation stage.
        Selection happens afterwards, across the complete
        candidate pool.
        """

        if not symbols or not timeframes:
            return []

        jobs = []

        for timeframe in timeframes:

            for symbol in symbols:

                jobs.append(
                    (
                        symbol,
                        timeframe,
                    )
                )

        results = []

        with ThreadPoolExecutor(
            max_workers=self.max_workers
        ) as executor:

            futures = {
                executor.submit(
                    self.scan_symbol,
                    symbol,
                    timeframe,
                ): (
                    symbol,
                    timeframe,
                )
                for symbol, timeframe in jobs
            }

            for future in as_completed(futures):

                symbol, timeframe = futures[
                    future
                ]

                try:

                    signal = future.result()

                    if signal is not None:

                        results.append(signal)

                except Exception:

                    self.logger.exception(
                        f"Scan failed: "
                        f"{symbol} | {timeframe}"
                    )

        return self.deduplicate_signals(
            results
        )

    # =====================================================
    # DEDUPLICATION
    # =====================================================

    def deduplicate_signals(
        self,
        signals,
    ):

        if not signals:
            return []

        unique = {}

        for signal in signals:

            key = self._signal_key(
                signal
            )

            existing = unique.get(key)

            if existing is None:

                unique[key] = signal
                continue

            # If two candidates have the same identity,
            # keep the stronger one.
            existing_score = self._normalize_score(
                existing.get("score_result", 0)
            )

            new_score = self._normalize_score(
                signal.get("score_result", 0)
            )

            if new_score > existing_score:

                unique[key] = signal

        return list(
            unique.values()
        )

    # =====================================================
    # GLOBAL SORT
    # =====================================================

    def sort_signals(
        self,
        signals,
    ):

        if not signals:
            return []

        def sort_key(signal):

            return (
                float(
                    signal.get(
                        "final_score",
                        0,
                    )
                    or 0
                ),

                float(
                    signal.get(
                        "confluence",
                        0,
                    )
                    or 0
                ),

                float(
                    signal.get(
                        "risk",
                        {},
                    ).get(
                        "rr",
                        0,
                    )
                    or 0
                ),

                self._market_size(
                    signal
                ),
            )

        return sorted(
            signals,
            key=sort_key,
            reverse=True,
        )

    # =====================================================
    # POSITION SELECTION
    # =====================================================

    def select_positions(
        self,
        signals,
    ):
        """
        Select the strongest candidates globally.

        Existing open positions consume slots.

        Maximum simultaneous positions are capped by
        max_open_positions.

        A candidate with the same
        symbol + direction + timeframe
        as an existing open trade is rejected.
        """

        if not signals:
            return []

        open_positions = (
            self.get_open_positions()
        )

        available_slots = (
            self.max_open_positions
            - len(open_positions)
        )

        if available_slots <= 0:

            self.logger.info(
                "Maximum open positions reached"
            )

            return []

        ranked = self.sort_signals(
            self.deduplicate_signals(
                signals
            )
        )

        selected = []
        selected_keys = set()

        for signal in ranked:

            if len(selected) >= available_slots:
                break

            if self._has_existing_open_position(
                signal,
                open_positions,
            ):
                continue

            key = self._signal_key(
                signal
            )

            if key in selected_keys:
                continue

            selected.append(signal)
            selected_keys.add(key)

        return selected

    # =====================================================
    # SAVE
    # =====================================================

    def save_signal(
        self,
        signal,
    ):

        if self.database is None:
            return False

        try:

            self.database.save_signal_v2(
                signal
            )

            return True

        except Exception:

            self.logger.exception(
                "Failed to save signal"
            )

            return False

    # =====================================================
    # SAVE SELECTED
    # =====================================================

    def save_selected_signals(
        self,
        signals,
    ):

        saved = []

        for signal in signals:

            if self.save_signal(
                signal
            ):

                saved.append(
                    signal
                )

        return saved

    # =====================================================
    # BEST SIGNAL
    # =====================================================

    def get_best_signal(
        self,
        signals,
    ):

        ranked = self.sort_signals(
            signals
        )

        if not ranked:
            return None

        return ranked[0]

    # =====================================================
    # SUMMARY
    # =====================================================

    def print_summary(
        self,
        signals,
    ):

        self.logger.info(
            "=" * 60
        )

        self.logger.info(
            f"Candidates : {len(signals)}"
        )

        for signal in signals:

            risk = signal.get(
                "risk",
                {},
            )

            rr = risk.get(
                "rr",
                "-",
            )

            self.logger.info(
                f'{signal.get("symbol")} | '
                f'{signal.get("timeframe")} | '
                f'{signal.get("signal")} | '
                f'Score={signal.get("final_score", 0):.2f} | '
                f'RR={rr}'
            )

        self.logger.info(
            "=" * 60
        )

    # =====================================================
    # RUN - BACKWARD COMPATIBLE
    # =====================================================

    def run(
        self,
        symbols,
        timeframe,
    ):
        """
        Backward-compatible one-timeframe run.

        Main.py can continue using this temporarily.
        """

        signals = self.scan_market(
            symbols=symbols,
            timeframe=timeframe,
        )

        signals = self.sort_signals(
            signals
        )

        selected = self.select_positions(
            signals
        )

        self.print_summary(
            selected
        )

        return selected

    # =====================================================
    # RUN ALL
    # =====================================================

    def run_all(
        self,
        symbols,
        timeframes,
    ):
        """
        New global scan.

        All assets and all timeframes are evaluated first,
        then the strongest valid candidates are selected
        against the current open-position limit.
        """

        signals = self.scan_all_timeframes(
            symbols=symbols,
            timeframes=timeframes,
        )

        signals = self.sort_signals(
            signals
        )

        selected = self.select_positions(
            signals
        )

        self.print_summary(
            selected
        )

        return selected

    # =====================================================
    # SINGLE
    # =====================================================

    def run_single(
        self,
        symbol,
        timeframe,
    ):

        signal = self.scan_symbol(
            symbol=symbol,
            timeframe=timeframe,
        )

        if signal is None:
            return None

        selected = self.select_positions(
            [signal]
        )

        if not selected:
            return None

        return selected[0]

    # =====================================================
    # HEALTH CHECK
    # =====================================================

    def health_check(self):

        return {
            "status": "OK",
            "scanner": "Running",
            "version": self.VERSION,
            "signal_engine": "Connected",
            "market_data": "Connected",
            "database": (
                "Connected"
                if self.database is not None
                else "Unavailable"
            ),
            "score_engine": (
                "Connected"
                if self.score_engine is not None
                else "Unavailable"
            ),
            "risk_manager": (
                "Connected"
                if self.risk_manager is not None
                else "Unavailable"
            ),
            "max_open_positions": (
                self.max_open_positions
            ),
            "max_workers": self.max_workers,
        }
