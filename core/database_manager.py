"""
=========================================================
AI Signal Engine
Database Manager
Version : 4.1
=========================================================
"""

from __future__ import annotations

import sqlite3
import math
import json
import threading
import logging

from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from contextlib import contextmanager

from config.settings import DATABASE_PATH
from config.settings import DATABASE_BACKUP, TIMEZONE, TRADE_JOURNAL_ENABLED


class DatabaseManager:

    def __init__(self):

        self.logger = logging.getLogger("DatabaseManager")

        self.lock = threading.RLock()

        self.db_path = Path(DATABASE_PATH)

        self.connection = None

        self.cursor = None

        self.connected = False

    # =====================================================
    # Initialize
    # =====================================================

    def initialize(self):

        if self.connected:
            return

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.connection = sqlite3.connect(
            str(self.db_path),
            check_same_thread=False
        )

        self.connection.row_factory = sqlite3.Row

        self.cursor = self.connection.cursor()

        self.connected = True

        self.logger.info(
            f"Database Connected : {self.db_path}"
        )

        self.create_tables()

        self.create_indexes()

    # =====================================================
    # Compatibility
    # =====================================================

    def connect(self):

        self.initialize()

        return True

    def reconnect(self):

        self.close()

        self.initialize()

        return True

    def ensure_connection(self):

        if (
            not self.connected
            or self.connection is None
            or self.cursor is None
        ):
            self.initialize()

    def is_connected(self):

        return (
            self.connected
            and self.connection is not None
            and self.cursor is not None
        )
    # =====================================================
    # Transaction
    # =====================================================

    @contextmanager
    def transaction(self):

        self.ensure_connection()

        with self.lock:

            try:

                yield

                self.connection.commit()

            except Exception:

                if self.connection is not None:

                    self.connection.rollback()

                raise

    # =====================================================
    # Execute
    # =====================================================

    def execute(
        self,
        query,
        values=()
    ):

        self.ensure_connection()

        with self.transaction():

            self.cursor.execute(
                query,
                values
            )

            return self.cursor

    # =====================================================
    # Fetch One
    # =====================================================

    def fetchone(
        self,
        query,
        values=()
    ):

        self.ensure_connection()

        self.cursor.execute(
            query,
            values
        )

        row = self.cursor.fetchone()

        return row

    # =====================================================
    # Fetch All
    # =====================================================

    def fetchall(
        self,
        query,
        values=()
    ):

        self.ensure_connection()

        self.cursor.execute(
            query,
            values
        )

        rows = self.cursor.fetchall()

        return rows

    # =====================================================
    # Execute Many
    # =====================================================

    def executemany(
        self,
        query,
        values
    ):

        self.ensure_connection()

        with self.transaction():

            self.cursor.executemany(
                query,
                values
            )

    # =====================================================
    # Scalar
    # =====================================================

    def scalar(
        self,
        query,
        values=()
    ):

        row = self.fetchone(
            query,
            values
        )

        if row is None:

            return None

        return row[0]
    # =====================================================
    # Create Tables
    # =====================================================

    def create_tables(self):

        self.execute("""

        CREATE TABLE IF NOT EXISTS signals(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            report_id TEXT UNIQUE,

            symbol TEXT,

            timeframe TEXT,

            signal_type TEXT,

            score REAL,

            confidence REAL,

            entry REAL,

            stop_loss REAL,

            tp1 REAL,

            tp2 REAL,

            tp3 REAL,

            created_at TEXT,

            payload_json TEXT,
            analysis_text TEXT,
            analysis_json TEXT

        )

        """)

        self.execute("""
        CREATE TABLE IF NOT EXISTS trade_journal(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            trade_id TEXT NOT NULL UNIQUE,
            signal_report_id TEXT,
            symbol TEXT NOT NULL,
            timeframe TEXT NOT NULL,
            direction TEXT NOT NULL,
            opened_at_utc TEXT NOT NULL,
            opened_at_local TEXT NOT NULL,
            local_date TEXT NOT NULL,
            local_time TEXT NOT NULL,
            weekday_fa TEXT NOT NULL,
            entry_price REAL NOT NULL,
            quantity REAL NOT NULL,
            stop_loss REAL NOT NULL,
            take_profit_json TEXT,
            exit_at_utc TEXT,
            exit_price REAL,
            fees REAL NOT NULL DEFAULT 0,
            pnl REAL,
            pnl_percent REAL,
            status TEXT NOT NULL DEFAULT 'OPEN',
            execution_source TEXT,
            payload_json TEXT
        )
        """)

        self.execute("""
        CREATE TABLE IF NOT EXISTS signal_journal(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id TEXT NOT NULL UNIQUE,
            symbol TEXT NOT NULL,
            timeframe TEXT NOT NULL,
            direction TEXT NOT NULL,
            score REAL NOT NULL,
            confidence REAL,
            created_at_utc TEXT NOT NULL,
            created_at_local TEXT NOT NULL,
            local_date TEXT NOT NULL,
            local_time TEXT NOT NULL,
            weekday TEXT NOT NULL,
            weekday_fa TEXT NOT NULL,
            market_timestamp TEXT,
            data_source TEXT,
            entry REAL NOT NULL,
            stop_loss REAL NOT NULL,
            tp1 REAL NOT NULL,
            tp2 REAL,
            tp3 REAL,
            rr REAL,
            tracking_status TEXT NOT NULL DEFAULT 'PENDING',
            outcome TEXT NOT NULL DEFAULT 'PENDING',
            outcome_price REAL,
            outcome_at TEXT,
            payload_json TEXT,
            analysis_text TEXT NOT NULL DEFAULT '',
            analysis_json TEXT
        )
        """)

        # Migrate databases created before the signal payload column existed.
        signal_columns = {
            row[1]
            for row in self.fetchall("PRAGMA table_info(signals)")
        }
        if "payload_json" not in signal_columns:
            self.execute(
                "ALTER TABLE signals ADD COLUMN payload_json TEXT"
            )

        if "analysis_text" not in signal_columns:
            self.execute(
                "ALTER TABLE signals ADD COLUMN analysis_text TEXT"
            )
        if "analysis_json" not in signal_columns:
            self.execute(
                "ALTER TABLE signals ADD COLUMN analysis_json TEXT"
            )

        journal_columns = {
            row[1]
            for row in self.fetchall("PRAGMA table_info(signal_journal)")
        }
        if "analysis_text" not in journal_columns:
            self.execute(
                "ALTER TABLE signal_journal ADD COLUMN analysis_text TEXT NOT NULL DEFAULT ''"
            )
        if "analysis_json" not in journal_columns:
            self.execute(
                "ALTER TABLE signal_journal ADD COLUMN analysis_json TEXT"
            )

        self.execute("""

        CREATE TABLE IF NOT EXISTS trades(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            report_id TEXT UNIQUE,

            symbol TEXT,

            timeframe TEXT,

            signal_type TEXT,

            entry REAL,

            current_price REAL,

            stop_loss REAL,

            tp1 REAL,

            tp2 REAL,

            tp3 REAL,

            status TEXT,

            profit_percent REAL DEFAULT 0,

            break_even INTEGER DEFAULT 0,

            trailing_stop REAL DEFAULT 0,

            opened_at TEXT,

            updated_at TEXT,

            closed_at TEXT

        )

        """)

        self.execute("""

        CREATE TABLE IF NOT EXISTS recovery(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            report_id TEXT UNIQUE,

            symbol TEXT,

            timeframe TEXT,

            state TEXT,

            created_at TEXT,

            updated_at TEXT

        )

        """)

        self.execute("""

        CREATE TABLE IF NOT EXISTS journal(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            report_id TEXT,

            symbol TEXT,

            timeframe TEXT,

            entry REAL,

            exit REAL,

            result TEXT,

            profit REAL,

            note TEXT,

            created_at TEXT

        )

        """)

        self.execute("""

        CREATE TABLE IF NOT EXISTS learning(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            report_id TEXT,

            symbol TEXT,

            timeframe TEXT,

            score REAL,

            confidence REAL,

            result TEXT,

            created_at TEXT

        )

        """)

        self.execute("""

        CREATE TABLE IF NOT EXISTS message_log(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            report_id TEXT,

            message_type TEXT,

            sent INTEGER DEFAULT 0,

            retry INTEGER DEFAULT 0,

            sent_at TEXT

        )

        """)

        self.connection.commit()
    # =====================================================
    # Create Indexes
    # =====================================================

    def create_indexes(self):

        indexes = [

            """
            CREATE INDEX IF NOT EXISTS idx_signal_symbol
            ON signals(symbol)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_signal_journal_date
            ON signal_journal(local_date, local_time)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_signal_journal_symbol_tf
            ON signal_journal(symbol, timeframe)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_trade_journal_date
            ON trade_journal(local_date, local_time)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_trade_journal_symbol_status
            ON trade_journal(symbol, status)
            """,

            """
            CREATE INDEX IF NOT EXISTS idx_trade_symbol
            ON trades(symbol)
            """,

            """
            CREATE INDEX IF NOT EXISTS idx_trade_status
            ON trades(status)
            """,

            """
            CREATE INDEX IF NOT EXISTS idx_recovery_report
            ON recovery(report_id)
            """,

            """
            CREATE INDEX IF NOT EXISTS idx_message_report
            ON message_log(report_id)
            """

        ]

        for query in indexes:

            self.execute(query)

    # =====================================================
    # Save Signal
    # =====================================================

    def save_signal(self, signal, report):

        self.execute(

            """
            INSERT OR REPLACE INTO signals(

                report_id,
                symbol,
                timeframe,
                signal_type,
                score,
                confidence,
                entry,
                stop_loss,
                tp1,
                tp2,
                tp3,
                created_at

            )

            VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
            """,

            (

                report.report_id,

                signal.symbol,

                signal.timeframe,

                signal.signal_type,

                signal.score,

                signal.confidence,

                signal.entry,

                signal.sl,

                signal.tp1,

                signal.tp2,

                signal.tp3,

                datetime.utcnow().isoformat()

            )

        )

    # =====================================================
    # Save Trade
    # =====================================================

    def save_trade(self, signal, report):

        self.execute(

            """
            INSERT OR REPLACE INTO trades(

                report_id,
                symbol,
                timeframe,
                signal_type,
                entry,
                current_price,
                stop_loss,
                tp1,
                tp2,
                tp3,
                status,
                opened_at,
                updated_at

            )

            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,

            (

                report.report_id,

                signal.symbol,

                signal.timeframe,

                signal.signal_type,

                signal.entry,

                signal.entry,

                signal.sl,

                signal.tp1,

                signal.tp2,

                signal.tp3,

                "OPEN",

                datetime.utcnow().isoformat(),

                datetime.utcnow().isoformat()

            )

        )

    # =====================================================
    # Get Open Trades
    # =====================================================

    def get_open_trades(self):

        return self.fetchall(

            """
            SELECT *
            FROM trades
            WHERE status!='CLOSED'
            """

        )

    # =====================================================
    # Get Active Signals
    # =====================================================

    def get_active_signals(self):

        return self.fetchall(

            """
            SELECT *
            FROM recovery
            WHERE state='ACTIVE'
            """

        )

    # =====================================================
    # Update Trade Status
    # =====================================================

    def update_trade_status(

        self,

        report_id,

        status,

        current_price,

        hit_time

    ):

        self.execute(

            """
            UPDATE trades

            SET

                status=?,

                current_price=?,

                updated_at=?

            WHERE report_id=?

            """,

            (

                status,

                current_price,

                hit_time.isoformat(),

                report_id

            )

        )
    # =====================================================
    # Close Trade
    # =====================================================

    def close_trade(

        self,

        report_id,

        exit_price,

        profit_percent

    ):

        self.execute(

            """
            UPDATE trades

            SET

                status='CLOSED',

                current_price=?,

                profit_percent=?,

                closed_at=?,

                updated_at=?

            WHERE report_id=?

            """,

            (

                exit_price,

                profit_percent,

                datetime.utcnow().isoformat(),

                datetime.utcnow().isoformat(),

                report_id

            )

        )

    # =====================================================
    # Recovery
    # =====================================================

    def update_recovery_state(

        self,

        report_id,

        state

    ):

        self.execute(

            """

            UPDATE recovery

            SET

                state=?,

                updated_at=?

            WHERE report_id=?

            """,

            (

                state,

                datetime.utcnow().isoformat(),

                report_id

            )

        )

    def remove_recovery(

        self,

        report_id

    ):

        self.execute(

            """

            DELETE FROM recovery

            WHERE report_id=?

            """,

            (

                report_id,

            )

        )

    # =====================================================
    # Message Log
    # =====================================================

    def message_sent(

        self,

        report_id

    ):

        row = self.fetchone(

            """

            SELECT sent

            FROM message_log

            WHERE report_id=?

            LIMIT 1

            """,

            (

                report_id,

            )

        )

        if row is None:

            return False

        return bool(row["sent"])

    def mark_message_sent(

        self,

        report_id

    ):

        self.execute(

            """

            INSERT OR REPLACE INTO message_log(

                report_id,

                message_type,

                sent,

                retry,

                sent_at

            )

            VALUES(?,?,?,?,?)

            """,

            (

                report_id,

                "SIGNAL",

                1,

                0,

                datetime.utcnow().isoformat()

            )

        )

    def save_message(

        self,

        report_id,

        message_type,

        retry

    ):

        self.execute(

            """

            INSERT INTO message_log(

                report_id,

                message_type,

                sent,

                retry,

                sent_at

            )

            VALUES(?,?,?,?,?)

            """,

            (

                report_id,

                message_type,

                0,

                retry,

                datetime.utcnow().isoformat()

            )

        )

    # =====================================================
    # Backup
    # =====================================================

    def backup(self):

        from shutil import copy2

        backup_folder = Path(DATABASE_BACKUP)

        backup_folder.mkdir(

            parents=True,

            exist_ok=True

        )

        backup_name = (

            f"backup_"

            f"{datetime.utcnow():%Y%m%d_%H%M%S}.db"

        )

        copy2(

            self.db_path,

            backup_folder / backup_name

        )

    # =====================================================
    # Optimize
    # =====================================================

    def optimize(self):

        self.ensure_connection()

        self.cursor.execute("VACUUM")

        self.cursor.execute("ANALYZE")

        self.connection.commit()

    # =====================================================
    # Save Signal V2
    # =====================================================

    def save_signal_v2(self, signal):
        """Atomically persist an issued signal and its complete analytical rationale."""
        metadata = signal.get("metadata") or {}
        risk = signal.get("risk") or {}
        analysis_report = signal.get("analysis_report")
        analysis_text = signal.get("analysis_text")
        if not isinstance(analysis_report, dict) or analysis_report.get("decision") != "ISSUE_SIGNAL":
            raise ValueError("Cannot journal a signal without a successful pre-issuance analysis report")
        if not isinstance(analysis_report.get("data_quality"), dict) or analysis_report["data_quality"].get("valid") is not True:
            raise ValueError("Cannot journal a signal without validated market data")
        if not isinstance(analysis_text, str) or not analysis_text.strip():
            raise ValueError("Cannot journal a signal without readable analytical rationale")

        entry = signal.get("entry", risk.get("entry", metadata.get("entry")))
        stop_loss = signal.get(
            "stop_loss",
            signal.get("sl", risk.get("stop_loss", risk.get("sl", metadata.get("stop_loss")))),
        )
        tp1 = signal.get("tp1", risk.get("tp1", metadata.get("tp1")))
        tp2 = signal.get("tp2", risk.get("tp2", metadata.get("tp2")))
        tp3 = signal.get("tp3", risk.get("tp3", metadata.get("tp3")))
        final_score = signal.get("final_score", signal.get("score"))

        if entry is None or stop_loss is None or tp1 is None:
            raise ValueError("Cannot journal a signal without entry, stop_loss and TP1")
        if final_score is None:
            raise ValueError("Cannot journal a signal without a final score")
        required = ("report_id", "symbol", "timeframe", "signal")
        if any(not signal.get(key) for key in required):
            raise ValueError("Signal journal requires report_id, symbol, timeframe and direction")
        risk_report = analysis_report.get("risk")
        if not isinstance(risk_report, dict) or not risk_report.get("entry") or not risk_report.get("stop_loss") or not risk_report.get("targets") or risk_report.get("rr") is None:
            raise ValueError("Cannot journal a signal without risk levels and risk/reward analysis")
        try:
            analyzed_rr = float(risk_report["rr"])
        except (TypeError, ValueError, OverflowError):
            analyzed_rr = 0.0
        if not math.isfinite(analyzed_rr) or analyzed_rr < 1.0 or risk_report.get("execution_allowed") is not False:
            raise ValueError("Cannot journal a signal with invalid RR or enabled execution")

        created_raw = signal.get("created_at")
        try:
            created_utc = datetime.fromisoformat(str(created_raw).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            created_utc = datetime.now(timezone.utc)
        if created_utc.tzinfo is None:
            created_utc = created_utc.replace(tzinfo=timezone.utc)
        created_utc = created_utc.astimezone(timezone.utc)
        try:
            local_dt = created_utc.astimezone(ZoneInfo(TIMEZONE))
        except Exception:
            local_dt = created_utc
        weekday_fa = ("دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه")[local_dt.weekday()]
        created_at_utc = created_utc.isoformat()
        created_at_local = local_dt.isoformat()
        confidence = signal.get("confidence")
        rr = risk.get("rr", risk.get("rr1", risk.get("risk_reward")))
        source = signal.get("data_source") or metadata.get("data_source")
        market_timestamp = signal.get("market_timestamp")
        payload_json = json.dumps(signal, ensure_ascii=False, default=str)
        analysis_json = json.dumps(analysis_report, ensure_ascii=False, default=str)

        self.ensure_connection()
        with self.transaction():
            self.cursor.execute(
                """
                INSERT INTO signals(
                    report_id, symbol, timeframe, signal_type, score, confidence,
                    entry, stop_loss, tp1, tp2, tp3, created_at, payload_json,
                    analysis_text, analysis_json
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    signal["report_id"], signal["symbol"], signal["timeframe"],
                    signal["signal"], final_score, confidence, entry, stop_loss,
                    tp1, tp2, tp3, created_at_utc, payload_json,
                    analysis_text, analysis_json,
                ),
            )
            self.cursor.execute(
                """
                INSERT INTO signal_journal(
                    report_id, symbol, timeframe, direction, score, confidence,
                    created_at_utc, created_at_local, local_date, local_time,
                    weekday, weekday_fa, market_timestamp, data_source,
                    entry, stop_loss, tp1, tp2, tp3, rr, tracking_status,
                    outcome, payload_json, analysis_text, analysis_json
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    signal["report_id"], signal["symbol"], signal["timeframe"],
                    signal["signal"], final_score, confidence, created_at_utc,
                    created_at_local, local_dt.date().isoformat(),
                    local_dt.strftime("%H:%M:%S"), local_dt.strftime("%A"),
                    weekday_fa, str(market_timestamp) if market_timestamp is not None else None,
                    source, entry, stop_loss, tp1, tp2, tp3, rr, "PENDING",
                    "PENDING", payload_json, analysis_text, analysis_json,
                ),
            )

    def get_signal_journal(self, limit=500):
        """Return newest issued signals; this is not an executed-trade ledger."""
        try:
            maximum = max(1, min(int(limit), 10000))
        except (TypeError, ValueError):
            maximum = 500
        rows = self.fetchall(
            "SELECT * FROM signal_journal ORDER BY created_at_utc DESC, id DESC LIMIT ?",
            (maximum,),
        )
        return [dict(row) for row in rows]

    def get_signal_journal_between(self, start_date, end_date):
        """Return every issued signal in an inclusive local-calendar date range."""
        if not start_date or not end_date or str(start_date) > str(end_date):
            raise ValueError("A valid inclusive start_date/end_date range is required")
        rows = self.fetchall(
            """
            SELECT * FROM signal_journal
            WHERE local_date >= ? AND local_date <= ?
            ORDER BY created_at_utc ASC, id ASC
            """,
            (str(start_date), str(end_date)),
        )
        return [dict(row) for row in rows]

    def update_signal_journal_outcome(self, report_id, outcome, price=None, at=None):
        """Record later analytical outcome tracking without creating or executing a trade."""
        allowed = {"PENDING", "TP1_HIT", "TP2_HIT", "TP3_HIT", "STOP_LOSS_HIT", "EXPIRED", "CANCELLED"}
        normalized = str(outcome or "").upper()
        if normalized not in allowed:
            raise ValueError("Unsupported signal outcome")
        self.execute(
            """
            UPDATE signal_journal
            SET outcome=?, outcome_price=?, outcome_at=?,
                tracking_status=CASE WHEN ?='PENDING' THEN 'PENDING' ELSE 'CLOSED' END
            WHERE report_id=?
            """,
            (normalized, price, at or datetime.now(timezone.utc).isoformat(), normalized, report_id),
        )

    def record_trade_journal_entry(self, trade):
        """Record an externally executed trade; this method never submits orders."""
        if not TRADE_JOURNAL_ENABLED:
            raise PermissionError("Trade journal is disabled; no executed trade was recorded")

        required = ("trade_id", "symbol", "timeframe", "direction", "entry_price", "quantity", "stop_loss")
        if not isinstance(trade, dict) or any(trade.get(key) in (None, "") for key in required):
            raise ValueError("Trade journal requires identity, direction, entry, quantity and stop")

        direction = str(trade["direction"]).upper()
        if direction not in {"BUY", "SELL"}:
            raise ValueError("Trade direction must be BUY or SELL")

        numeric = {}
        for key in ("entry_price", "quantity", "stop_loss"):
            try:
                numeric[key] = float(trade[key])
            except (TypeError, ValueError, OverflowError):
                raise ValueError(f"Invalid trade journal value: {key}")
            if not math.isfinite(numeric[key]) or numeric[key] <= 0:
                raise ValueError(f"Trade journal {key} must be finite and positive")

        opened_raw = trade.get("opened_at") or datetime.now(timezone.utc).isoformat()
        try:
            opened = datetime.fromisoformat(str(opened_raw).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            raise ValueError("Invalid trade opening timestamp")
        if opened.tzinfo is None:
            opened = opened.replace(tzinfo=timezone.utc)
        opened = opened.astimezone(timezone.utc)
        try:
            local = opened.astimezone(ZoneInfo(TIMEZONE))
        except Exception:
            local = opened

        try:
            fees = float(trade.get("fees", 0) or 0)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("Trade journal fees must be numeric")
        if not math.isfinite(fees) or fees < 0:
            raise ValueError("Trade journal fees must be finite and non-negative")

        self.ensure_connection()
        self.execute(
            """
            INSERT INTO trade_journal(
                trade_id, signal_report_id, symbol, timeframe, direction,
                opened_at_utc, opened_at_local, local_date, local_time,
                weekday_fa, entry_price, quantity, stop_loss, take_profit_json,
                fees, status, execution_source, payload_json
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                str(trade["trade_id"]), trade.get("signal_report_id"),
                str(trade["symbol"]).upper(), str(trade["timeframe"]),
                direction, opened.isoformat(), local.isoformat(),
                local.date().isoformat(), local.strftime("%H:%M:%S"),
                ("دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه")[local.weekday()],
                numeric["entry_price"], numeric["quantity"], numeric["stop_loss"],
                json.dumps(trade.get("take_profits", []), ensure_ascii=False, default=str),
                fees, "OPEN",
                trade.get("execution_source", "MANUAL_OR_EXTERNAL"),
                json.dumps(trade, ensure_ascii=False, default=str),
            ),
        )

    def close_trade_journal_entry(self, trade_id, exit_price, pnl, fees=0.0, at=None, pnl_percent=None):
        """Close a journal record only; this method does not place or cancel orders."""
        if not TRADE_JOURNAL_ENABLED:
            raise PermissionError("Trade journal is disabled; no trade record was changed")
        try:
            exit_price = float(exit_price)
            pnl = float(pnl)
            fees = float(fees)
            if pnl_percent is not None:
                pnl_percent = float(pnl_percent)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("Trade exit values must be numeric")
        values = (exit_price, pnl, fees) + (() if pnl_percent is None else (pnl_percent,))
        if not all(math.isfinite(value) for value in values) or exit_price <= 0 or fees < 0:
            raise ValueError("Trade exit values must be finite; price positive and fees non-negative")
        closed_raw = at or datetime.now(timezone.utc).isoformat()
        try:
            closed = datetime.fromisoformat(str(closed_raw).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            raise ValueError("Invalid trade closing timestamp")
        if closed.tzinfo is None:
            closed = closed.replace(tzinfo=timezone.utc)
        self.execute(
            """
            UPDATE trade_journal
            SET exit_at_utc=?, exit_price=?, pnl=?, pnl_percent=?, fees=?, status='CLOSED'
            WHERE trade_id=?
            """,
            (closed.astimezone(timezone.utc).isoformat(), exit_price, pnl, pnl_percent, fees, trade_id),
        )

    def get_trade_journal(self, limit=500):
        """Return historical executed-trade journal records; separate from issued signals."""
        if not TRADE_JOURNAL_ENABLED:
            return []
        try:
            maximum = max(1, min(int(limit), 10000))
        except (TypeError, ValueError):
            maximum = 500
        rows = self.fetchall(
            "SELECT * FROM trade_journal ORDER BY opened_at_utc DESC, id DESC LIMIT ?",
            (maximum,),
        )
        return [dict(row) for row in rows]

    # =====================================================
    # Health Check
    # =====================================================

    def health_check(self):

        return {

            "connected": self.connected,

            "database": str(self.db_path),

            "exists": self.db_path.exists()

        }

    # =====================================================
    # Close
    # =====================================================

    def close(self):

        if self.cursor:

            try:

                self.cursor.close()

            except Exception:

                pass

            self.cursor = None

        if self.connection:

            try:

                self.connection.close()

            except Exception:

                pass

            self.connection = None

        self.connected = False

    # =====================================================
    # Shutdown
    # =====================================================

    def shutdown(self):

        try:

            self.optimize()

        except Exception:

            pass

        try:

            self.backup()

        except Exception:

            pass

        self.close()