"""
=========================================================
AI Signal Engine
Database Manager
Version : 1.0
=========================================================
"""

from __future__ import annotations

import sqlite3
import re
from pathlib import Path
from typing import Any


def _validate_sql_identifier(identifier: str) -> str:
    """Accept only simple SQL identifiers; values remain parameterized."""
    if not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", identifier):
        raise ValueError("Invalid SQL identifier")
    return identifier


class Database:

    def __init__(self, db_path="database/ai_signal.db"):

        Path("database").mkdir(
            parents=True,
            exist_ok=True
        )

        self.connection = sqlite3.connect(
            db_path,
            check_same_thread=False
        )

        self.connection.row_factory = sqlite3.Row

        self.cursor = self.connection.cursor()

    # --------------------------------------------------

    def initialize(self):

        self.create_tables()

    # --------------------------------------------------

    def execute(self, sql, params=()):

        self.cursor.execute(sql, params)

        self.connection.commit()

    # --------------------------------------------------

    def query(self, sql, params=()):

        self.cursor.execute(sql, params)

        return self.cursor.fetchall()

    # --------------------------------------------------

    def insert(self, table, data: dict):

        if not isinstance(data, dict) or not data:
            raise ValueError("insert data must be a non-empty dictionary")

        table = _validate_sql_identifier(table)
        column_names = [_validate_sql_identifier(name) for name in data]
        columns = ",".join(column_names)

        placeholders = ",".join(["?"] * len(data))

        sql = f"""

        INSERT INTO {table}

        ({columns})

        VALUES

        ({placeholders})

        """

        self.execute(

            sql,

            tuple(data.values())

        )

    # --------------------------------------------------

    def close(self):

        self.connection.close()

    # --------------------------------------------------

    def create_tables(self):

        # ==============================
        # Signals
        # ==============================

        self.execute("""

        CREATE TABLE IF NOT EXISTS signals(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            symbol TEXT,

            timeframe TEXT,

            direction TEXT,

            score REAL,

            confidence REAL,

            entry REAL,

            sl REAL,

            tp1 REAL,

            tp2 REAL,

            tp3 REAL,

            created_at TEXT

        )

        """)

        # ==============================
        # Trades
        # ==============================

        self.execute("""

        CREATE TABLE IF NOT EXISTS trades(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            signal_id INTEGER,

            status TEXT,

            entry_price REAL,

            exit_price REAL,

            pnl REAL,

            result TEXT,

            opened_at TEXT,

            closed_at TEXT

        )

        """)

        # ==============================
        # Shadow Mode
        # ==============================

        self.execute("""

        CREATE TABLE IF NOT EXISTS shadow_trades(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            symbol TEXT,

            timeframe TEXT,

            direction TEXT,

            score REAL,

            result TEXT,

            created_at TEXT

        )

        """)

        # ==============================
        # Market Memory
        # ==============================

        self.execute("""

        CREATE TABLE IF NOT EXISTS market_memory(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            pattern TEXT,

            symbol TEXT,

            timeframe TEXT,

            win INTEGER,

            loss INTEGER,

            created_at TEXT

        )

        """)

        # ==============================
        # Research
        # ==============================

        self.execute("""

        CREATE TABLE IF NOT EXISTS research(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            title TEXT,

            description TEXT,

            status TEXT,

            created_at TEXT

        )

        """)

        # ==============================
        # News Memory
        # ==============================

        self.execute("""

        CREATE TABLE IF NOT EXISTS news_memory(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            news_type TEXT,

            symbol TEXT,

            impact REAL,

            created_at TEXT

        )

        """)

        # ==============================
        # Logs
        # ==============================

        self.execute("""

        CREATE TABLE IF NOT EXISTS logs(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            level TEXT,

            message TEXT,

            created_at TEXT

        )

        """)