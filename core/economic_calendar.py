"""Read-only public economic calendar monitor; no API key or order endpoints.

Uses the Forex Factory weekly public JSON export. Review source terms before
redistribution or commercial use. Missing consensus/actual values stay missing.
"""
from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import logging
import re
import sqlite3
import time
import threading
from pathlib import Path

import requests

from config.settings import DATABASE_PATH

CALENDAR_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
HIGH_IMPACT = {"high", "red"}
IMPORTANT_TERMS = (
    "interest rate", "fomc", "federal funds", "cpi", "core cpi", "pce",
    "non-farm", "nonfarm", "payroll", "unemployment", "gdp", "central bank",
    "rate decision", "monetary policy", "ecb", "boe", "boj", "rba", "boc",
)


def _parse_time(value):
    if not value:
        return None
    text = str(value).strip()
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return None
        return dt.astimezone(timezone.utc)
    except ValueError:
        try:
            dt = parsedate_to_datetime(text)
            return dt.astimezone(timezone.utc) if dt.tzinfo else None
        except (TypeError, ValueError, OverflowError):
            return None


def _numeric(value):
    if value is None:
        return None
    match = re.search(r"[-+]?\d+(?:[.,]\d+)?", str(value).replace(",", ""))
    if not match:
        return None
    try:
        return float(match.group().replace(",", "."))
    except ValueError:
        return None


def normalize_event(raw):
    if not isinstance(raw, dict):
        return None
    title = str(raw.get("title") or raw.get("event") or "").strip()
    release = _parse_time(raw.get("date") or raw.get("release_at"))
    country = str(raw.get("country") or raw.get("currency") or "").upper()
    impact = str(raw.get("impact") or "").lower()
    if not title or release is None:
        return None
    stable = "|".join((title, country, release.isoformat()))
    event_id = hashlib.sha256(stable.encode("utf-8")).hexdigest()[:24]
    return {
        "id": event_id, "name": title, "release_at": release.isoformat(),
        "currency": country, "impact": "high" if impact in HIGH_IMPACT else impact,
        "forecast": _numeric(raw.get("forecast")),
        "previous": _numeric(raw.get("previous")),
        "actual": _numeric(raw.get("actual")),
        "source": "Forex Factory public weekly calendar",
        "source_url": CALENDAR_URL,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
    }


def _is_high(event):
    title = event["name"].lower()
    return event["impact"] == "high" or any(term in title for term in IMPORTANT_TERMS)


class EconomicCalendarMonitor:
    """Poll public calendar, persist alert dedupe and queue 60m/30m notices."""

    def __init__(self, dispatcher, db_path=None, session=None, logger=None):
        self.dispatcher = dispatcher
        self.db_path = str(db_path or DATABASE_PATH)
        self.session = session or requests.Session()
        self.logger = logger or logging.getLogger(__name__)
        self.last_fetch = 0.0
        self.cache = []
        self.timeout = 12
        self.refresh_seconds = 300
        self.poll_interval = 20
        self._stop_event = threading.Event()
        self._thread = None
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=20)
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_db(self):
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS economic_alerts (
                event_id TEXT NOT NULL, lead_minutes INTEGER NOT NULL,
                sent_at TEXT NOT NULL, PRIMARY KEY(event_id, lead_minutes)
            )""")

    def fetch_events(self, force=False, now=None):
        now = now or datetime.now(timezone.utc)
        if not force and time.monotonic() - self.last_fetch < self.refresh_seconds:
            return self.cache
        response = self.session.get(CALENDAR_URL, timeout=self.timeout,
                                    headers={"User-Agent": "AI-Signal-Engine/1.0"})
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list):
            raise ValueError("Unexpected economic calendar response format")
        events = [event for item in payload if (event := normalize_event(item))]
        self.cache = sorted(events, key=lambda x: x["release_at"])
        self.last_fetch = time.monotonic()
        return self.cache

    def _already_sent(self, event_id, lead):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM economic_alerts WHERE event_id=? AND lead_minutes=?",
                (event_id, lead),
            ).fetchone()
        return row is not None

    def _mark_sent(self, event_id, lead, now):
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO economic_alerts VALUES (?, ?, ?)",
                (event_id, lead, now.isoformat()),
            )
            return conn.total_changes > 0

    @staticmethod
    def format_alert(event, lead):
        forecast = "نامشخص" if event["forecast"] is None else str(event["forecast"])
        previous = "نامشخص" if event["previous"] is None else str(event["previous"])
        return (
            f"⚠️ هشدار خبر اقتصادی مهم | {lead} دقیقه مانده\n"
            f"خبر: {event['name']} | ارز/کشور: {event['currency'] or 'نامشخص'}\n"
            f"زمان انتشار (UTC): {event['release_at']}\n"
            f"اجماع ثبت‌شده: {forecast} | قبلی: {previous}\n"
            "سناریو: بالاتر/پایین‌تر از اجماع می‌تواند انتظارات نرخ بهره و بازده اوراق "
            "را تغییر دهد؛ جهت واکنش دارایی‌ها به جزئیات و قیمت‌گذاری قبلی وابسته است.\n"
            "اجماع با انتظارات ضمنی بازار یکسان نیست؛ این پیام توصیه معاملاتی نیست.\n"
            f"منبع: {event['source_url']}"
        )

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run, name="EconomicCalendarMonitor", daemon=True
        )
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3)

    def _run(self):
        while not self._stop_event.is_set():
            self.poll_and_alert()
            self._stop_event.wait(self.poll_interval)

    def poll_and_alert(self, now=None):
        now = now or datetime.now(timezone.utc)
        sent = []
        try:
            events = self.fetch_events(now=now)
        except Exception:
            self.logger.exception("Economic calendar fetch failed")
            return sent
        for event in events:
            if not _is_high(event):
                continue
            release = _parse_time(event["release_at"])
            minutes = (release - now).total_seconds() / 60
            for lead in (60, 30):
                if not (0 < minutes <= lead and minutes > lead - 1):
                    continue
                if self._already_sent(event["id"], lead):
                    continue
                report_id = f"ECON-{event['id']}-{lead}"
                delivered = self.dispatcher.send_message({
                    "messenger": "telegram", "report_id": report_id,
                    "message_type": "text", "payload": self.format_alert(event, lead),
                    "retry": 0,
                })
                if delivered and self._mark_sent(event["id"], lead, now):
                    sent.append(report_id)
        return sent
