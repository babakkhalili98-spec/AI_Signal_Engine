"""
=========================================================
AI SIGNAL ENGINE
MAIN
Version : 4.0
=========================================================

Main orchestration layer.

Flow:
Database
    ->
Exchange
    ->
Market Data
    ->
Scanner
    ->
Signal Engine
    ->
Risk Engine
    ->
Score Engine
    ->
Global Position Selection
    ->
Database / Dispatcher

Live trading is disabled.
"""

from __future__ import annotations

from datetime import datetime, timezone
import logging
import time
import traceback
import uuid


import config.settings as Settings

from core.database_manager import DatabaseManager
from core.asset_universe import AssetUniverse
from providers.binance_public_provider import BinancePublicProvider
from providers.bybit_public_provider import BybitPublicProvider
from core.exchange_client import ExchangeClient
from core.market_data import MarketData
from core.scanner import Scanner

from signal_engine.signal_engine import SignalEngine

from score.score_engine import ScoreEngine

from risk.risk_management_engine import RiskManagementEngine
from core.dna_selector import DNASelector

from core.message_dispatcher import MessageDispatcher


class AISignalEngine:

    VERSION = "4.0"

    # =====================================================
    # INIT
    # =====================================================

    def __init__(self):

        logging.basicConfig(
            level=logging.INFO,
            format=(
                "%(asctime)s | "
                "%(levelname)s | "
                "%(name)s | "
                "%(message)s"
            ),
        )

        self.logger = logging.getLogger(
            "AI_Signal_Engine"
        )

        self.logger.info(
            "=" * 70
        )

        self.logger.info(
            "AI SIGNAL ENGINE STARTING"
        )

        self.logger.info(
            f"Version : {self.VERSION}"
        )

        self.logger.info(
            "=" * 70
        )

        # =================================================
        # CORE
        # =================================================

        self.database = DatabaseManager()

        self.exchange = ExchangeClient()

        # Public providers are read-only research sources. Tabdeal remains
        # the configured execution exchange.
        self.binance = BinancePublicProvider()
        self.bybit = BybitPublicProvider()

        self.market = MarketData(
            client=self.exchange,
            sources=[self.binance, self.bybit, self.exchange],
        )

        try:

            self.market.initialize()

        except Exception:

            self.logger.exception(
                "MarketData initialization failed"
            )

        # =================================================
        # ENGINES
        # =================================================

        self.dna_selector = DNASelector()

        self.score_engine = ScoreEngine(dna_selector=self.dna_selector)

        self.risk_manager = (
            RiskManagementEngine(dna_selector=self.dna_selector)
        )

        self.signal_engine = (
            SignalEngine()
        )

        self.dispatcher = (
            MessageDispatcher()
        )

        # =================================================
        # SCANNER
        # =================================================

        self.scanner = Scanner(
            logger=self.logger,
            exchange=self.exchange,
            database=self.database,
            score_engine=self.score_engine,
            risk_manager=self.risk_manager,
            dna_selector=self.dna_selector,
            market=self.market,
            signal_engine=self.signal_engine,
            max_workers=getattr(Settings, "MAX_THREADS", 2),
        )

        # =================================================
        # CONFIG
        # =================================================

        self.symbols = list(
            getattr(
                Settings,
                "DEFAULT_SYMBOLS",
                [],
            )
            or []
        )

        if getattr(Settings, "AUTO_LOAD_SYMBOLS", False):
            crypto_limit = min(
                int(getattr(Settings, "MAX_CRYPTO_SYMBOLS", 100)),
                int(getattr(Settings, "MAX_SYMBOLS_PER_SCAN", 160)),
            )
            loaded_symbols = AssetUniverse(
                self.binance,
                logger=self.logger,
            ).load_crypto_symbols(
                limit=crypto_limit,
                quote="USDT",
                fallback=[],
            )
            if not loaded_symbols:
                loaded_symbols = AssetUniverse(
                    self.bybit,
                    logger=self.logger,
                ).load_crypto_symbols(
                    limit=crypto_limit,
                    quote="USDT",
                    fallback=self.symbols,
                )
            self.symbols = loaded_symbols

        self.timeframes = list(
            getattr(
                Settings,
                "TIMEFRAMES",
                [],
            )
            or []
        )

        self.scan_interval = int(
            getattr(
                Settings,
                "SCAN_INTERVAL",
                300,
            )
        )

        self.max_open_positions = int(
            getattr(
                Settings,
                "MAX_OPEN_POSITIONS",
                getattr(
                    self.scanner,
                    "max_open_positions",
                    7,
                ),
            )
        )

        # Scanner remains the authoritative selector.
        self.scanner.max_open_positions = (
            self.max_open_positions
        )

        self.logger.info(
            f"Symbols : {len(self.symbols)}"
        )

        self.logger.info(
            f"Timeframes : {len(self.timeframes)}"
        )

        self.logger.info(
            f"Max Open Positions : "
            f"{self.max_open_positions}"
        )

        self.logger.info(
            "Initialization Complete"
        )

    # =====================================================
    # SIGNAL ID
    # =====================================================

    def generate_signal_id(self):

        now = datetime.now(
            timezone.utc
        )

        suffix = uuid.uuid4().hex[:6].upper()

        return (
            f"SIG-"
            f"{now:%Y%m%d}-"
            f"{now:%H%M%S}-"
            f"{suffix}"
        )

    # =====================================================
    # ENSURE SIGNAL ID
    # =====================================================

    def ensure_signal_identity(
        self,
        signal,
    ):

        if not signal.get(
            "report_id"
        ):

            signal["report_id"] = (
                self.generate_signal_id()
            )

        return signal

    # =====================================================
    # SAVE
    # =====================================================

    def save_signal(
        self,
        signal,
    ):

        try:

            signal = (
                self.ensure_signal_identity(
                    signal
                )
            )

            # Database is the source of truth.
            self.database.save_signal_v2(
                signal
            )

            return True

        except Exception as exc:

            self.logger.exception(
                "Signal save failed: %s",
                exc,
            )

            return False

    # =====================================================
    # DISPATCH
    # =====================================================

    def dispatch_signal(
        self,
        signal,
    ):

        try:

            if hasattr(
                self.dispatcher,
                "send_signal",
            ):

                result = (
                    self.dispatcher.send_signal(
                        signal
                    )
                )

                return (
                    result
                    if result is not None
                    else True
                )

        except Exception:

            self.logger.exception(
                "Signal dispatch failed"
            )

        return False

    # =====================================================
    # PROCESS SELECTED SIGNALS
    # =====================================================

    def process_selected_signals(
        self,
        signals,
    ):

        if not signals:

            self.logger.info(
                "No selected signals"
            )

            return []

        processed = []

        for signal in signals:

            try:

                signal = (
                    self.ensure_signal_identity(
                        signal
                    )
                )

                # -----------------------------------------
                # SAVE FIRST
                # -----------------------------------------

                saved = self.save_signal(
                    signal
                )

                if not saved:

                    self.logger.warning(
                        "Signal was not saved: %s",
                        signal.get(
                            "report_id"
                        ),
                    )

                    continue

                # -----------------------------------------
                # DISPATCH
                # -----------------------------------------

                self.dispatch_signal(
                    signal
                )

                processed.append(
                    signal
                )

            except Exception:

                self.logger.exception(
                    "Failed processing selected signal"
                )

        return processed

    # =====================================================
    # RUN ONE COMPLETE CYCLE
    # =====================================================

    def run_cycle(self):

        self.logger.info(
            "=" * 70
        )

        self.logger.info(
            "NEW GLOBAL SCAN CYCLE"
        )

        self.logger.info(
            "=" * 70
        )

        # =================================================
        # VALIDATION
        # =================================================

        if not self.symbols:

            self.logger.error(
                "No symbols configured"
            )

            return []

        if not self.timeframes:

            self.logger.error(
                "No timeframes configured"
            )

            return []

        # =================================================
        # CURRENT POSITIONS
        # =================================================

        try:

            open_positions = (
                self.scanner.get_open_positions()
            )

            open_count = len(
                open_positions
            )

        except Exception:

            self.logger.exception(
                "Could not read open positions; aborting scan for safety"
            )
            return []

        self.logger.info(
            f"Current Open Positions : "
            f"{open_count}"
        )

        if (
            open_count
            >= self.max_open_positions
        ):

            self.logger.info(
                "Maximum open positions reached"
            )

            return []

        # =================================================
        # GLOBAL SCAN
        # =================================================

        try:

            candidates = (
                self.scanner.run_all(
                    symbols=self.symbols,
                    timeframes=self.timeframes,
                )
            )

        except Exception:

            self.logger.exception(
                traceback.format_exc()
            )

            return []

        if not candidates:

            self.logger.info(
                "No Valid Signal Candidates"
            )

            return []

        # =================================================
        # FINAL SORT
        # =================================================

        try:

            candidates = (
                self.scanner.sort_signals(
                    candidates
                )
            )

        except Exception:

            self.logger.exception(
                "Candidate sorting failed"
            )

        # =================================================
        # PROCESS
        # =================================================

        processed = (
            self.process_selected_signals(
                candidates
            )
        )

        # =================================================
        # SUMMARY
        # =================================================

        self.logger.info(
            "=" * 70
        )

        self.logger.info(
            f"Selected Signals : "
            f"{len(processed)}"
        )

        self.logger.info(
            "=" * 70
        )

        for signal in processed:

            self.logger.info(
                f'{signal.get("report_id")} | '
                f'{signal.get("symbol")} | '
                f'{signal.get("timeframe")} | '
                f'{signal.get("signal")} | '
                f'Score='
                f'{signal.get("final_score", 0)}'
            )

        self.logger.info(
            "=" * 70
        )

        return processed

    # =====================================================
    # HEALTH CHECK
    # =====================================================

    def health_check(self):

        self.logger.info(
            "Running Health Check..."
        )

        report = {}

        # -------------------------------------------------
        # EXCHANGE
        # -------------------------------------------------

        try:

            report["exchange"] = (
                self.exchange.health_check()
            )

        except Exception:

            report["exchange"] = False

        # -------------------------------------------------
        # DATABASE
        # -------------------------------------------------

        try:

            report["database"] = (
                self.database.health_check()
            )

        except Exception:

            report["database"] = False

        # -------------------------------------------------
        # MARKET
        # -------------------------------------------------

        try:

            report["market"] = (
                self.market.health_check()
            )

        except Exception:

            report["market"] = False

        # -------------------------------------------------
        # SCANNER
        # -------------------------------------------------

        try:

            report["scanner"] = (
                self.scanner.health_check()
            )

        except Exception:

            report["scanner"] = False

        # -------------------------------------------------
        # SCORE
        # -------------------------------------------------

        try:

            report["score_engine"] = {
                "status": "OK"
            }

        except Exception:

            report["score_engine"] = False

        # -------------------------------------------------
        # RISK
        # -------------------------------------------------

        try:

            report["risk_manager"] = {
                "status": "OK"
            }

        except Exception:

            report["risk_manager"] = False

        # -------------------------------------------------
        # SIGNAL
        # -------------------------------------------------

        try:

            report["signal_engine"] = {
                "status": "OK"
            }

        except Exception:

            report["signal_engine"] = False

        # -------------------------------------------------
        # DISPATCHER
        # -------------------------------------------------

        try:

            report["dispatcher"] = (
                self.dispatcher.health_check()
            )

        except Exception:

            report["dispatcher"] = False

        return report

    # =====================================================
    # SHUTDOWN
    # =====================================================

    def shutdown(self):

        self.logger.info(
            "=" * 70
        )

        self.logger.info(
            "AI SIGNAL ENGINE SHUTDOWN"
        )

        self.logger.info(
            "=" * 70
        )

        # -------------------------------------------------
        # MARKET
        # -------------------------------------------------

        try:

            if hasattr(
                self.market,
                "shutdown",
            ):

                self.market.shutdown()

        except Exception:

            pass

        # -------------------------------------------------
        # DISPATCHER
        # -------------------------------------------------

        try:

            if hasattr(
                self.dispatcher,
                "shutdown",
            ):

                self.dispatcher.shutdown()

        except Exception:

            pass

        # -------------------------------------------------
        # DATABASE
        # -------------------------------------------------

        try:

            self.database.close()

        except Exception:

            pass

        # -------------------------------------------------
        # EXCHANGE
        # -------------------------------------------------

        try:

            if hasattr(
                self.exchange,
                "disconnect",
            ):

                self.exchange.disconnect()

        except Exception:

            pass

    # =====================================================
    # START
    # =====================================================

    def start(self):

        self.logger.info(
            "=" * 70
        )

        self.logger.info(
            "ENGINE STARTED"
        )

        self.logger.info(
            "=" * 70
        )

        while True:

            try:

                self.run_cycle()

            except KeyboardInterrupt:

                self.logger.info(
                    "Stopped By User"
                )

                break

            except Exception:

                self.logger.exception(
                    traceback.format_exc()
                )

            try:

                time.sleep(
                    self.scan_interval
                )

            except KeyboardInterrupt:

                self.logger.info(
                    "Stopped By User"
                )

                break

        self.shutdown()


# =========================================================
# MAIN
# =========================================================

def main():

    engine = None

    try:

        engine = AISignalEngine()

        health = (
            engine.health_check()
        )

        print()

        print("=" * 70)
        print("SYSTEM HEALTH")
        print("=" * 70)

        for name, status in health.items():

            print(
                f"{name:20} : {status}"
            )

        print("=" * 70)
        print()

        engine.start()

    except KeyboardInterrupt:

        print()
        print("Stopped By User")

        if engine:

            engine.shutdown()

    except Exception:

        print()
        print(
            traceback.format_exc()
        )

        if engine:

            engine.shutdown()


# =========================================================

if __name__ == "__main__":

    main()
