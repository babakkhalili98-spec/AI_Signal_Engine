"""Persistent, read-only signal lifecycle journal.

Tracks published signal levels from entry through any number of targets or SL.
It never submits, simulates, or queues broker orders.
"""
from __future__ import annotations

import html
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from core.target_allocation import allocation_percentages
from core.journal_performance import assess_period_performance


def generate_signal_id():
    """Create a permanent opaque signal identifier; callers must persist and reuse it."""
    return "sig_" + uuid.uuid4().hex


def _now():
    return datetime.now(timezone.utc).isoformat()


def _normalize_timestamp(value):
    """Normalize observation timestamps to comparable UTC ISO-8601 strings."""
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError as exc:
            raise ValueError("timestamp must be a valid ISO-8601 value") from exc
    else:
        raise ValueError("timestamp must be a valid ISO-8601 value")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


def _targets(raw, priority_weights=None):
    raw = raw or []
    if not isinstance(raw, (list, tuple)) or len(raw) > 3:
        raise ValueError("A signal can have at most TP1, TP2 and TP3")
    result = []
    supplied_allocations = []
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            raise ValueError("Target entries must be structural target objects")
        name = str(item.get("name") or f"tp{index}").lower()
        if name != f"tp{index}":
            raise ValueError("Targets must be consecutive TP1, TP2 and TP3")
        price = float(item["price"])
        allocation = item.get("allocation_percent")
        if price <= 0:
            raise ValueError("Invalid target price")
        result.append({"name": name, "price": price,
                       "allocation_percent": allocation,
                       "hit": False, "hit_price": None, "hit_at": None})
        supplied_allocations.append(allocation)
    allocations = allocation_percentages(
        len(result),
        supplied_allocations if any(value is not None for value in supplied_allocations) else None,
        priority_weights=priority_weights,
    )
    for item, allocation in zip(result, allocations):
        item["allocation_percent"] = allocation
    return result

class SignalLifecycleJournal:
    """SQLite journal with idempotent signal IDs and lifecycle events."""

    def __init__(self, database_path, *, target_priority_weights=(3.0, 2.0, 1.0)):
        self.database_path = str(database_path)
        self.target_priority_weights = tuple(target_priority_weights)
        Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.database_path, timeout=30)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS signal_journal (
                    signal_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    market TEXT,
                    direction TEXT NOT NULL,
                    timeframe TEXT,
                    entry REAL NOT NULL,
                    stop_loss REAL NOT NULL,
                    targets_json TEXT NOT NULL,
                    source_json TEXT NOT NULL,
                    evidence_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    outcome_json TEXT
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS signal_price_observations (
                    observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    signal_id TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    price REAL NOT NULL,
                    evidence_json TEXT NOT NULL,
                    UNIQUE(signal_id, observed_at),
                    FOREIGN KEY(signal_id) REFERENCES signal_journal(signal_id)
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS signal_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    signal_id TEXT NOT NULL,
                    event_key TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    price REAL,
                    details_json TEXT NOT NULL,
                    UNIQUE(signal_id, event_key),
                    FOREIGN KEY(signal_id) REFERENCES signal_journal(signal_id)
                )
            """)

    def record_signal(self, signal):
        signal_id = str(signal.get("signal_id") or generate_signal_id())
        direction = str(signal["direction"]).upper()
        if direction not in {"BUY", "SELL"}:
            raise ValueError("direction must be BUY or SELL")
        entry, stop = float(signal["entry"]), float(signal["stop_loss"])
        if entry <= 0 or stop <= 0 or (direction == "BUY" and stop >= entry) or (direction == "SELL" and stop <= entry):
            raise ValueError("Invalid entry/stop geometry")
        targets = _targets(signal.get("targets"), self.target_priority_weights)
        if not targets:
            raise ValueError("At least one structural target is required")
        names = [target["name"] for target in targets]
        if names != [f"tp{index}" for index in range(1, len(names) + 1)]:
            raise ValueError("Targets must be consecutive TP1, TP2, TP3")
        prices = [target["price"] for target in targets]
        if direction == "BUY":
            if any(price <= entry for price in prices) or prices != sorted(prices):
                raise ValueError("BUY targets must be above entry and ascending")
        elif any(price >= entry for price in prices) or prices != sorted(prices, reverse=True):
            raise ValueError("SELL targets must be below entry and descending")
        now = _now()
        payload = (
            signal_id, now, now, str(signal["symbol"]), signal.get("market"),
            direction, signal.get("timeframe"), entry, stop,
            json.dumps(targets, ensure_ascii=False),
            json.dumps(signal.get("sources") or {}, ensure_ascii=False),
            json.dumps(signal.get("evidence") or {}, ensure_ascii=False),
            "OPEN", None,
        )
        with self._connect() as db:
            db.execute("""
                INSERT OR IGNORE INTO signal_journal
                (signal_id, created_at, updated_at, symbol, market, direction,
                 timeframe, entry, stop_loss, targets_json, source_json,
                 evidence_json, status, outcome_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, payload)
            row = db.execute(
                "SELECT symbol, market, direction, timeframe, entry, stop_loss, "
                "targets_json, source_json, evidence_json FROM signal_journal WHERE signal_id=?",
                (signal_id,),
            ).fetchone()
            expected = {
                "symbol": str(signal["symbol"]),
                "market": signal.get("market"),
                "direction": direction,
                "timeframe": signal.get("timeframe"),
                "entry": entry,
                "stop_loss": stop,
                "targets": targets,
                "sources": signal.get("sources") or {},
                "evidence": signal.get("evidence") or {},
            }
            if row is None:
                raise ValueError("signal_id could not be persisted")
            existing = {
                "symbol": row["symbol"],
                "market": row["market"],
                "direction": row["direction"],
                "timeframe": row["timeframe"],
                "entry": row["entry"],
                "stop_loss": row["stop_loss"],
                "targets": json.loads(row["targets_json"]),
                "sources": json.loads(row["source_json"]),
                "evidence": json.loads(row["evidence_json"]),
            }
            canonical = lambda value: json.dumps(
                value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
            if canonical(existing) != canonical(expected):
                raise ValueError("signal_id already exists with different immutable signal data")
        return signal_id

    @staticmethod
    def _r_multiple(direction, entry, stop, exit_price):
        risk = abs(entry - stop)
        if risk <= 0:
            return 0.0
        move = exit_price - entry if direction == "BUY" else entry - exit_price
        return move / risk

    def process_price(self, signal_id, price, *, timestamp=None, market_evidence=None):
        """Apply one observed price. If a single update crosses SL and TP, SL wins conservatively."""
        price = float(price)
        if price <= 0:
            raise ValueError("price must be positive")
        timestamp = _normalize_timestamp(timestamp or _now())
        evidence_json = json.dumps(market_evidence or {}, ensure_ascii=False, sort_keys=True)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM signal_journal WHERE signal_id=?", (signal_id,)).fetchone()
            if row is None:
                raise KeyError(signal_id)
            observations = db.execute(
                "SELECT observed_at, price, evidence_json FROM signal_price_observations WHERE signal_id=?",
                (signal_id,),
            ).fetchall()
            latest = max(
                observations,
                key=lambda item: datetime.fromisoformat(item["observed_at"]),
                default=None,
            )
            if latest is not None:
                latest_at = datetime.fromisoformat(latest["observed_at"])
                incoming_at = datetime.fromisoformat(timestamp)
                if incoming_at < latest_at:
                    return {
                        "status": row["status"],
                        "new_events": [],
                        "ignored_out_of_order": True,
                    }
                if incoming_at == latest_at:
                    if float(latest["price"]) != price or latest["evidence_json"] != evidence_json:
                        raise ValueError("Conflicting market observations share the same timestamp")
                    return {
                        "status": row["status"],
                        "new_events": [],
                        "ignored_duplicate": True,
                    }
            db.execute(
                """INSERT INTO signal_price_observations
                   (signal_id, observed_at, price, evidence_json) VALUES (?, ?, ?, ?)""",
                (signal_id, timestamp, price, evidence_json),
            )
            if row["status"] != "OPEN":
                return {"status": row["status"], "new_events": []}
            direction, entry, stop = row["direction"], row["entry"], row["stop_loss"]
            targets = json.loads(row["targets_json"])
            stop_hit = price <= stop if direction == "BUY" else price >= stop
            events = []
            if stop_hit:
                hit_alloc = sum(t["allocation_percent"] for t in targets if t["hit"])
                remaining = max(0.0, 100.0 - hit_alloc)
                realized_r = sum(
                    (t["allocation_percent"] / 100.0) *
                    self._r_multiple(direction, entry, stop, t["hit_price"])
                    for t in targets if t["hit"]
                ) - remaining / 100.0
                details = {"remaining_percent": remaining,
                           "realized_r_multiple": realized_r,
                           "reason": "published stop level crossed",
                           "market_evidence": market_evidence or {}}
                self._insert_event(db, signal_id, f"SL:{timestamp}", timestamp, "STOP_LOSS", price, details)
                events.append("STOP_LOSS")
                db.execute("UPDATE signal_journal SET status='STOPPED', updated_at=?, outcome_json=? WHERE signal_id=?",
                           (timestamp, json.dumps(details, ensure_ascii=False), signal_id))
            else:
                for target in targets:
                    if target["hit"]:
                        continue
                    reached = price >= target["price"] if direction == "BUY" else price <= target["price"]
                    if reached:
                        target["hit"] = True
                        # Realized R is measured at the published target level,
                        # not at a later polling price that may have gapped beyond it.
                        target["hit_price"] = target["price"]
                        target["hit_at"] = timestamp
                        details = {"target_name": target["name"],
                                   "target_price": target["price"],
                                   "allocation_percent": target["allocation_percent"],
                                   "reason": "observed market price reached structural target",
                                   "market_evidence": market_evidence or {}}
                        self._insert_event(db, signal_id, f"TARGET:{target['name']}", timestamp, "TAKE_PROFIT", price, details)
                        events.append(target["name"])
                all_hit = all(t["hit"] for t in targets)
                allocated = sum(t["allocation_percent"] for t in targets)
                status = "OPEN"
                if all_hit and allocated >= 99.999999:
                    realized_r = sum((t["allocation_percent"] / 100.0) * self._r_multiple(direction, entry, stop, t["hit_price"]) for t in targets)
                    outcome = {"realized_r_multiple": realized_r, "reason": "all allocated structural targets reached"}
                    status = "TARGETS_COMPLETED"
                    self._insert_event(
                        db, signal_id, f"TARGETS_COMPLETED:{timestamp}", timestamp,
                        "TARGETS_COMPLETED", price, outcome
                    )
                    db.execute("UPDATE signal_journal SET outcome_json=? WHERE signal_id=?", (json.dumps(outcome, ensure_ascii=False), signal_id))
                db.execute("UPDATE signal_journal SET targets_json=?, status=?, updated_at=? WHERE signal_id=?",
                           (json.dumps(targets, ensure_ascii=False), status, timestamp, signal_id))
            db.commit()
        return {"status": "STOPPED" if stop_hit else status, "new_events": events}

    def invalidate_signal(self, signal_id, *, reason_code, reason, timestamp=None, evidence=None):
        """Permanently invalidate an open analytical signal with an auditable reason."""
        allowed_reasons = {
            "DATA_GAP", "SOURCE_MISMATCH", "STALE_SIGNAL", "STRUCTURE_BROKEN",
            "INVALID_MARKET_DATA", "DUPLICATE_SIGNAL", "PUBLICATION_REJECTED",
            "MANUAL_REVIEW", "OTHER_DOCUMENTED",
        }
        code = str(reason_code or "").upper()
        explanation = str(reason or "").strip()
        if code not in allowed_reasons:
            raise ValueError(f"reason_code must be one of: {', '.join(sorted(allowed_reasons))}")
        if not explanation:
            raise ValueError("A precise invalidation reason is required")
        timestamp = timestamp or _now()
        details = {
            "reason_code": code,
            "reason": explanation,
            "evidence": evidence or {},
            "invalidated_at": timestamp,
        }
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT status FROM signal_journal WHERE signal_id=?", (signal_id,)
            ).fetchone()
            if row is None:
                raise KeyError(signal_id)
            if row["status"] != "OPEN":
                return {"status": row["status"], "invalidated": False}
            self._insert_event(
                db, signal_id, f"INVALIDATED:{timestamp}", timestamp,
                "INVALIDATED", None, details,
            )
            db.execute(
                "UPDATE signal_journal SET status='INVALIDATED', updated_at=?, outcome_json=? WHERE signal_id=?",
                (timestamp, json.dumps(details, ensure_ascii=False), signal_id),
            )
            db.commit()
        return {"status": "INVALIDATED", "invalidated": True, "reason": details}

    def horizon_review(self, *, as_of=None, issued_from=None, issued_to=None):
        """Return per-signal 7/30/90/365-day reviews from recorded observations."""
        from core.signal_horizon_review import (
            evaluate_signal_horizons, summarize_horizon_performance,
        )
        with self._connect() as db:
            rows = db.execute("SELECT * FROM signal_journal ORDER BY created_at, signal_id").fetchall()
            signals = []
            for row in rows:
                item = dict(row)
                item["events"] = [
                    dict(event) for event in db.execute(
                        "SELECT * FROM signal_events WHERE signal_id=? ORDER BY occurred_at, event_id",
                        (row["signal_id"],),
                    ).fetchall()
                ]
                item["observations"] = [
                    dict(observation) for observation in db.execute(
                        "SELECT observed_at, price FROM signal_price_observations "
                        "WHERE signal_id=? ORDER BY observed_at",
                        (row["signal_id"],),
                    ).fetchall()
                ]
                signals.append(item)
        if issued_from or issued_to:
            start_day = str(issued_from)[:10] if issued_from else None
            end_day = str(issued_to)[:10] if issued_to else None
            signals = [
                item for item in signals
                if (start_day is None or item["created_at"][:10] >= start_day)
                and (end_day is None or item["created_at"][:10] <= end_day)
            ]
        reviews = evaluate_signal_horizons(signals, as_of=as_of)
        return {
            "signal_reviews": reviews,
            "performance_by_horizon": summarize_horizon_performance(reviews),
        }

    @staticmethod
    def _insert_event(db, signal_id, event_key, timestamp, event_type, price, details):
        db.execute("""
            INSERT OR IGNORE INTO signal_events
            (signal_id, event_key, occurred_at, event_type, price, details_json)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (signal_id, event_key, timestamp, event_type, price,
              json.dumps(details, ensure_ascii=False)))

    def close_on_reversal(self, signal_id, price, *, timestamp=None, evidence=None):
        """Record a manual-review trend-reversal close; this does not execute a trade."""
        timestamp = timestamp or _now()
        price = float(price)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM signal_journal WHERE signal_id=?", (signal_id,)).fetchone()
            if row is None:
                raise KeyError(signal_id)
            if row["status"] != "OPEN":
                return False
            targets = json.loads(row["targets_json"])
            hit_alloc = sum(t["allocation_percent"] for t in targets if t["hit"])
            realized = sum((t["allocation_percent"] / 100) * self._r_multiple(
                row["direction"], row["entry"], row["stop_loss"], t["hit_price"])
                for t in targets if t["hit"])
            remaining = max(0.0, 100.0-hit_alloc)
            realized += (remaining/100) * self._r_multiple(
                row["direction"], row["entry"], row["stop_loss"], price)
            details = {"reason": "confirmed trend reversal; manual exit recorded",
                       "remaining_percent": remaining, "realized_r_multiple": realized,
                       "evidence": evidence or {}}
            self._insert_event(db, signal_id, f"REVERSAL:{timestamp}", timestamp,
                               "TREND_REVERSAL_EXIT", price, details)
            db.execute("UPDATE signal_journal SET status='MANUAL_EXIT', updated_at=?, outcome_json=? WHERE signal_id=?",
                       (timestamp, json.dumps(details, ensure_ascii=False), signal_id))
        return True

    def events(self, signal_id):
        with self._connect() as db:
            rows = db.execute("SELECT * FROM signal_events WHERE signal_id=? ORDER BY event_id", (signal_id,)).fetchall()
        return [dict(row) for row in rows]

    def open_signals(self, symbol=None):
        query = "SELECT * FROM signal_journal WHERE status='OPEN'"
        params = ()
        if symbol is not None:
            query += " AND symbol=?"
            params = (str(symbol),)
        query += " ORDER BY created_at"
        with self._connect() as db:
            rows = db.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def weekly_summary(self, start_iso, end_iso, *, initial_capital=1000.0, minimum_score=70.0):
        with self._connect() as db:
            signals = db.execute(
                "SELECT * FROM signal_journal WHERE created_at<? AND (created_at>=? OR signal_id IN (SELECT DISTINCT signal_id FROM signal_events WHERE occurred_at>=? AND occurred_at<?)) ORDER BY created_at",
                (end_iso, start_iso, start_iso, end_iso)).fetchall()
            events = db.execute(
                "SELECT * FROM signal_events WHERE occurred_at>=? AND occurred_at<? ORDER BY occurred_at",
                (start_iso, end_iso)).fetchall()
        outcomes = {}
        for row in signals:
            outcome = json.loads(row["outcome_json"] or "{}")
            outcomes[row["signal_id"]] = {"signal_id": row["signal_id"], "symbol": row["symbol"], "market": row["market"],
                "direction": row["direction"], "timeframe": row["timeframe"],
                "status": row["status"], "updated_at": row["updated_at"],
                "realized_r_multiple": outcome.get("realized_r_multiple"),
                "sources": json.loads(row["source_json"]), "evidence": json.loads(row["evidence_json"]),
                "risk_amount_usd": ((json.loads(row["evidence_json"]).get("position_sizing") or json.loads(row["evidence_json"]).get("risk_snapshot") or {}).get("risk_amount_usd"))}
        closed = [item for item in outcomes.values() if item["realized_r_multiple"] is not None]
        winners = [item for item in closed if item["realized_r_multiple"] > 0]
        losers = [item for item in closed if item["realized_r_multiple"] < 0]
        gains = sum(item["realized_r_multiple"] for item in winners)
        losses = abs(sum(item["realized_r_multiple"] for item in losers))
        equity, peak, max_drawdown = 0.0, 0.0, 0.0
        for item in sorted(closed, key=lambda value: value.get("updated_at") or ""):
            equity += item["realized_r_multiple"]
            peak = max(peak, equity)
            max_drawdown = max(max_drawdown, peak - equity)
        def group_stats(key):
            groups = {}
            for item in outcomes.values():
                name = item.get(key) or "UNKNOWN"
                bucket = groups.setdefault(name, {"signals": 0, "closed": 0, "net_r": 0.0})
                bucket["signals"] += 1
                if item["realized_r_multiple"] is not None:
                    bucket["closed"] += 1
                    bucket["net_r"] += item["realized_r_multiple"]
            return groups
        by_source = {}
        by_indicator = {}
        for item in outcomes.values():
            for role, provider in (item.get("sources") or {}).items():
                name = f"{role}:{provider}"
                bucket = by_source.setdefault(name, {"signals": 0, "closed": 0, "net_r": 0.0})
                bucket["signals"] += 1
                if item["realized_r_multiple"] is not None:
                    bucket["closed"] += 1
                    bucket["net_r"] += item["realized_r_multiple"]
            evidence = item.get("evidence") or {}
            supporting = evidence.get("supporting_evidence") or []
            opposing = evidence.get("opposing_evidence") or []
            evidence_items = (supporting if isinstance(supporting, list) else []) + (opposing if isinstance(opposing, list) else [])
            for evidence_item in evidence_items:
                if not isinstance(evidence_item, dict):
                    continue
                name = str(evidence_item.get("category") or evidence_item.get("label") or "UNKNOWN")
                bucket = by_indicator.setdefault(name, {"signals": 0, "closed": 0, "net_r": 0.0})
                bucket["signals"] += 1
                if item["realized_r_multiple"] is not None:
                    bucket["closed"] += 1
                    bucket["net_r"] += item["realized_r_multiple"]
        return {"period_start": start_iso, "period_end": end_iso,
                "signals": outcomes, "events": [dict(row) for row in events],
                "metrics": {"winners": len(winners), "losers": len(losers),
                            "breakeven": len(closed)-len(winners)-len(losers),
                            "win_rate_percent": (100*len(winners)/len(closed)) if closed else None,
                            "net_r": sum(item["realized_r_multiple"] for item in closed),
                            "average_r": (sum(item["realized_r_multiple"] for item in closed)/len(closed)) if closed else None,
                            "profit_factor": (gains/losses) if losses else (None if not gains else "infinite"),
                            "max_drawdown_r": max_drawdown},
                "by_symbol": group_stats("symbol"), "by_direction": group_stats("direction"),
                "by_market": group_stats("market"), "by_timeframe": group_stats("timeframe"),
                "by_source": by_source, "by_indicator": by_indicator,
                "performance_review": assess_period_performance(
                    outcomes, initial_capital=initial_capital, minimum_score=minimum_score
                ),
                "signal_horizon_review": self.horizon_review(
                    issued_from=start_iso, issued_to=end_iso
                ),
                "counts": {"issued": len(signals), "closed": len(closed),
                           "open": sum(x["status"] == "OPEN" for x in outcomes.values())}}

    def export_print_ready_markdown(self, start_iso, end_iso, output_path):
        report = self.weekly_summary(start_iso, end_iso)
        lines = ["# گزارش ژورنال سیگنال‌ها", "",
                 f"دوره: {start_iso} تا {end_iso}", "",
                 f"تعداد صادرشده: {report['counts']['issued']} | "
                 f"بسته‌شده: {report['counts']['closed']} | باز: {report['counts']['open']}", "",
                 f"برد: {report['metrics']['winners']} | باخت: {report['metrics']['losers']} | "
                 f"نرخ برد: {report['metrics']['win_rate_percent']}٪ | "
                 f"بازده بر حسب R (پیش از هزینه‌ها): {report['metrics']['net_r']}R | "
                 f"میانگین: {report['metrics']['average_r']}R | "
                 f"Profit Factor: {report['metrics']['profit_factor']} | "
                 f"بیشترین افت: {report['metrics']['max_drawdown_r']}R", "",
                 f"سیگنال‌های امتیازبالا: {report['performance_review']['signal_quality']['high_score_signals']}؛ "
                 f"برندگان امتیازبالا: {report['performance_review']['signal_quality']['high_score_winners']}.", "",
                 f"سرمایه مبنا: {report['performance_review']['capital_scenarios']['initial_capital']:.2f} دلار؛ "
                 + ("سود محاسبه‌شده: " + str(report['performance_review']['capital_scenarios']['fixed_position_sizing']['net_profit']) + " دلار." if report['performance_review']['capital_scenarios']['dollar_pnl_available'] else "سود دلاری هنوز قابل محاسبه نیست؛ حجم موقعیت هر سیگنال ثبت نشده."), "",
                 "سرمایه مرکب پس از تعیین روش حجم‌دهی محاسبه می‌شود.", "",
                 "## نقاط قوت و ضعف (حداقل سه سیگنال بسته در هر گروه)", "",
                 "نقاط قوت: " + (", ".join(f"{x['dimension']}={x['group']} ({x['net_r']:.2f}R)" for x in report['performance_review']['strengths']) or "داده کافی نیست."),
                 "نقاط ضعف: " + (", ".join(f"{x['dimension']}={x['group']} ({x['net_r']:.2f}R)" for x in report['performance_review']['weaknesses']) or "داده کافی نیست."), "",
                 "## پیگیری سیگنال‌ها در افق‌های زمانی از زمان انتشار", ""]
        horizon_labels = {"one_week": "۱ هفته", "one_month": "۱ ماه",
                          "three_months": "۳ ماه", "one_year": "۱ سال"}
        for horizon, stats in report["signal_horizon_review"]["performance_by_horizon"].items():
            if stats["signals_due"] == 0:
                continue
            lines.append(
                f"- {horizon_labels[horizon]}: {stats['signals_due']} سیگنال سررسیدشده؛ "
                f"{stats['closed_winners']} برنده بسته‌شده، {stats['closed_losers']} بازنده بسته‌شده، "
                f"{stats['still_open_at_horizon']} باز در موعد؛ "
                f"بازده کل {stats['net_r_including_open_mark_to_market']:.2f}R با احتساب ارزش شناور؛ "
                "محاسبه دلاری: " + ("ممکن" if stats["capital_scenarios"]["dollar_pnl_available"] else "ناممکن؛ حجم موقعیت ثبت نشده") + "."
            )
        lines.extend(["", "| شناسه | افق | وضعیت در موعد | اهداف لمس‌شده | R تحقق‌یافته | R شناور | قیمت مبنا |",
                      "|---|---|---|---|---:|---:|---:|"])
        for item in report["signal_horizon_review"]["signal_reviews"]:
            lines.append(
                f"| {item['signal_id']} | {horizon_labels[item['horizon']]} | "
                f"{item['status_at_horizon']} | {', '.join(item['hit_targets'])} | "
                f"{item['realized_r_multiple'] if item['realized_r_multiple'] is not None else '—'} | "
                f"{item['unrealized_r_multiple'] if item['unrealized_r_multiple'] is not None else '—'} | "
                f"{item['mark_price'] if item['mark_price'] is not None else '—'} |"
            )
        lines.extend(["", "| شناسه | بازار/ارز | جهت | تایم‌فریم | وضعیت | R نهایی | منابع |",
                 "|---|---|---|---|---|---:|---|"])
        for signal_id, item in report["signals"].items():
            lines.append(f"| {signal_id} | {item['market'] or ''}/{item['symbol']} | "
                         f"{item['direction']} | {item['timeframe'] or ''} | {item['status']} | "
                         f"{item['realized_r_multiple'] if item['realized_r_multiple'] is not None else 'باز'} | "
                         f"{json.dumps(item['sources'], ensure_ascii=False)} |")
        lines.extend(["", "## رویدادهای چرخه عمر", ""])
        for event in report["events"]:
            lines.append(f"- {event['occurred_at']} — {event['signal_id']} — "
                         f"{event['event_type']} @ {event['price']}: {event['details_json']}")
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_text("\n".join(lines), encoding="utf-8")
        return str(output_path)

    def export_print_ready_html(self, start_iso, end_iso, output_path):
        """Create a self-contained HTML report with browser print styling."""
        report = self.weekly_summary(start_iso, end_iso)
        metrics = report["metrics"]
        rows = []
        for signal_id, item in report["signals"].items():
            rows.append(
                "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in (
                    signal_id, f"{item['market'] or ''}/{item['symbol']}",
                    item["direction"], item["timeframe"] or "", item["status"],
                    item["realized_r_multiple"] if item["realized_r_multiple"] is not None else "باز",
                    json.dumps(item["sources"], ensure_ascii=False),
                )) + "</tr>"
            )
        event_rows = []
        for event in report["events"]:
            detail = f"{event['event_type']} @ {event['price']} — {event['details_json']}"
            event_rows.append(
                "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in (
                    event["occurred_at"], event["signal_id"], detail,
                )) + "</tr>"
            )
        horizon_rows = []
        horizon_labels = {"one_week": "۱ هفته", "one_month": "۱ ماه",
                          "three_months": "۳ ماه", "one_year": "۱ سال"}
        for item in report["signal_horizon_review"]["signal_reviews"]:
            horizon_rows.append(
                "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in (
                    item["signal_id"], horizon_labels[item["horizon"]],
                    item["status_at_horizon"], ", ".join(item["hit_targets"]),
                    item["realized_r_multiple"] if item["realized_r_multiple"] is not None else "—",
                    item["unrealized_r_multiple"] if item["unrealized_r_multiple"] is not None else "—",
                    item["mark_price"] if item["mark_price"] is not None else "—",
                )) + "</tr>"
            )
        horizon_summary = []
        for horizon, stats in report["signal_horizon_review"]["performance_by_horizon"].items():
            if stats["signals_due"]:
                horizon_summary.append(
                    f"<li>{horizon_labels[horizon]}: {stats['signals_due']} سیگنال؛ "
                    f"برد {stats['closed_winners']}، باخت {stats['closed_losers']}، "
                    f"باز در موعد {stats['still_open_at_horizon']}؛ "
                    "محاسبه دلاری: " + ("ممکن" if stats["capital_scenarios"]["dollar_pnl_available"] else "ناممکن؛ حجم موقعیت ثبت نشده") + ".</li>"
                )
        document = f"""<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<title>گزارش ژورنال سیگنال‌ها</title>
<style>
body{{font-family:Tahoma,Arial,sans-serif;margin:28px;color:#17202a}}
h1,h2{{margin:18px 0 10px}} .metrics{{line-height:2;margin:12px 0 20px}}
table{{width:100%;border-collapse:collapse;margin:12px 0 24px;font-size:12px}}
th,td{{border:1px solid #aab7b8;padding:7px;text-align:right;vertical-align:top;overflow-wrap:anywhere}}
th{{background:#edf2f4}} tr{{break-inside:avoid}}
@media print{{body{{margin:12mm}} h1,h2{{break-after:avoid}} table{{font-size:9pt}}}}
</style>
</head>
<body>
<h1>گزارش ژورنال سیگنال‌ها</h1>
<p>دوره: {html.escape(start_iso)} تا {html.escape(end_iso)}</p>
<div class="metrics">
سیگنال صادرشده: {report['counts']['issued']} |
بسته‌شده: {report['counts']['closed']} |
باز: {report['counts']['open']}<br>
برد: {metrics['winners']} | باخت: {metrics['losers']} |
نرخ برد: {metrics['win_rate_percent']}٪ |
بازده خالص: {metrics['net_r']}R |
میانگین: {metrics['average_r']}R |
Profit Factor: {metrics['profit_factor']} |
بیشترین افت: {metrics['max_drawdown_r']}R
<br>
سیگنال‌های امتیازبالا: {report['performance_review']['signal_quality']['high_score_signals']} |
برندگان امتیازبالا: {report['performance_review']['signal_quality']['high_score_winners']}
<br>
سرمایه مبنا: {report['performance_review']['capital_scenarios']['initial_capital']:.2f} دلار؛
سود دلاری: {'محاسبه شده' if report['performance_review']['capital_scenarios']['dollar_pnl_available'] else 'فعلاً قابل محاسبه نیست؛ حجم موقعیت ثبت نشده'}
<br>
سرمایه مرکب: پس از تعیین روش حجم‌دهی محاسبه می‌شود
</div>
<h2>نقاط قوت و ضعف</h2>
<p>قوت: {html.escape(str(report['performance_review']['strengths']))}</p>
<p>ضعف: {html.escape(str(report['performance_review']['weaknesses']))}</p>
<h2>پیگیری در افق‌های زمانی از تاریخ انتشار</h2>
<ul>{''.join(horizon_summary)}</ul>
<table><thead><tr><th>شناسه</th><th>افق</th><th>وضعیت</th><th>اهداف لمس‌شده</th><th>R تحقق‌یافته</th><th>R شناور</th><th>قیمت مبنا</th></tr></thead>
<tbody>{''.join(horizon_rows)}</tbody></table>
<h2>سیگنال‌ها</h2>
<table><thead><tr><th>شناسه</th><th>بازار/نماد</th><th>جهت</th><th>تایم‌فریم</th><th>وضعیت</th><th>R نهایی</th><th>منابع</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<h2>رویدادها و دلایل ثبت‌شده</h2>
<table><thead><tr><th>زمان</th><th>شناسه</th><th>رویداد و شواهد</th></tr></thead>
<tbody>{''.join(event_rows)}</tbody></table>
<p>این گزارش بر مبنای قیمت‌های مشاهده‌شده و سطوح سیگنال است؛ معادل صورت‌حساب معاملات واقعی نیست.</p>
</body></html>"""
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_text(document, encoding="utf-8")
        return str(output_path)
