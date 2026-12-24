"""Integration facade between signal publication, market updates and journal storage.

The scanner/dispatcher can call this service without depending on Telegram/Bale.
It records analytical outcomes only and has no trading/execution methods.
"""
from __future__ import annotations

from uuid import uuid4

from core.signal_lifecycle import SignalLifecycleJournal


class SignalJournalService:
    def __init__(self, database_path):
        self.journal = SignalLifecycleJournal(database_path)

    def record_published_signal(self, signal, risk, *, market, sources, evidence=None):
        """Persist a signal only after the caller confirms it was published."""
        direction = str(signal.get("direction", signal.get("signal", ""))).upper()
        targets = risk.get("targets")
        if not targets:
            targets = [
                {"name": f"tp{index}", "price": risk.get(f"tp{index}")}
                for index in range(1, 4) if risk.get(f"tp{index}") is not None
            ]
        else:
            # Backward compatibility: normalize legacy TP0 to canonical TP1.
            targets = [
                {**target, "name": "tp1"} if str(target.get("name", "")).lower() == "tp0" else target
                for target in targets
            ]
        payload = {
            "signal_id": str(signal.get("signal_id") or signal.get("report_id") or uuid4()),
            "symbol": signal.get("symbol"),
            "market": market,
            "direction": direction,
            "timeframe": signal.get("timeframe"),
            "entry": risk.get("entry", signal.get("entry")),
            "stop_loss": risk.get("stop_loss", risk.get("sl")),
            "targets": targets,
            "sources": {
                **(sources or {}),
                "market_timestamp": signal.get("market_timestamp"),
                "issued_at": signal.get("created_at"),
                "publication_status": "CONFIRMED_PUBLISHED",
            },
            "evidence": {
                **(evidence or {}),
                "analysis_snapshot": signal.get("analysis_report") or {},
                "analysis_text_snapshot": signal.get("analysis_text") or "",
                "score_snapshot": signal.get("score_result") or signal.get("final_score"),
                "risk_snapshot": risk,
                "signal_snapshot": {
                    key: signal.get(key) for key in (
                        "signal_id", "report_id", "symbol", "signal", "direction", "timeframe",
                        "market_timestamp", "created_at", "data_source",
                    ) if signal.get(key) is not None
                },
            },
        }
        return self.journal.record_signal(payload)

    def on_market_update(self, symbol, price, *, timestamp=None, evidence=None):
        """Update every open published signal for a symbol; return lifecycle events."""
        results = []
        for record in self.journal.open_signals(symbol):
            results.append({
                "signal_id": record["signal_id"],
                **self.journal.process_price(record["signal_id"], price,
                                             timestamp=timestamp,
                                             market_evidence=evidence),
            })
        return results

    def on_confirmed_trend_reversal(self, signal_id, price, *, timestamp=None, evidence=None):
        """Record a manual-exit recommendation; never sends an order."""
        return self.journal.close_on_reversal(signal_id, price,
                                              timestamp=timestamp, evidence=evidence)
