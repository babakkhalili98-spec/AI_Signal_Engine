"""Run one isolated, signal-only cloud scan and publish a bot-friendly snapshot.

This module deliberately does not run the desktop scheduler or send messages.
The Bale bot is a separate project and consumes the published JSON contract.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PUBLISH_DIR = REPO_ROOT / "published"
LATEST_FILE = PUBLISH_DIR / "latest_signals.json"
SCAN_HISTORY_DIR = PUBLISH_DIR / "scans"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [json_safe(item) for item in value]
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except (TypeError, ValueError):
            pass
    if hasattr(value, "item"):
        try:
            return json_safe(value.item())
        except (TypeError, ValueError):
            pass
    return str(value)


def public_signal(signal: dict[str, Any]) -> dict[str, Any]:
    allowed = (
        "signal_id", "report_id", "market", "symbol", "timeframe", "signal", "direction",
        "final_score", "score", "score_result", "score_breakdown", "confidence", "confluence",
        "entry", "entry_price", "sl", "stop_loss", "tp1", "tp2", "tp3", "targets", "risk_reward",
        "created_at", "market_timestamp", "data_source", "analysis_text", "analysis_report",
        "data_quality", "market_type", "market_classification", "asset_class", "risk", "status", "grade",
    )
    result = {key: json_safe(signal[key]) for key in allowed if key in signal}
    result["publication_status"] = "RESEARCH_ONLY"
    result["execution_allowed"] = False
    return result


def append_scan_record(record: dict[str, Any]) -> None:
    """Persist one append-only record for every completed or failed scan."""
    SCAN_HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    generated_at = str(record.get("generated_at_utc") or utc_now())
    history_file = SCAN_HISTORY_DIR / f"{generated_at[:10]}.jsonl"
    scan_id = str(record.get("scan_id") or "")
    if not scan_id:
        raise ValueError("scan record requires a stable scan_id")
    if history_file.exists():
        for line in history_file.read_text(encoding="utf-8").splitlines():
            try:
                existing = json.loads(line)
            except json.JSONDecodeError:
                continue
            if str(existing.get("scan_id") or "") == scan_id:
                return
    with history_file.open("a", encoding="utf-8", newline="\\n") as stream:
        stream.write(json.dumps(json_safe(record), ensure_ascii=False, allow_nan=False) + "\\n")


def make_scan_id(generated_at: str) -> str:
    run_id = os.getenv("GITHUB_RUN_ID", "").strip()
    run_attempt = os.getenv("GITHUB_RUN_ATTEMPT", "1").strip()
    if run_id:
        return f"github:{run_id}:{run_attempt}"
    source_commit = os.getenv("SOURCE_COMMIT", "local").strip() or "local"
    return f"manual:{generated_at}:{source_commit}"

def write_publication(signals: list[dict[str, Any]], generated_at: str) -> None:
    PUBLISH_DIR.mkdir(parents=True, exist_ok=True)
    normalized = [public_signal(item) for item in signals if isinstance(item, dict)]
    snapshot = {
        "schema_version": 1,
        "generated_at_utc": generated_at,
        "engine": "AI_Signal_Engine",
        "source_commit": os.getenv("SOURCE_COMMIT", ""),
        "mode": "signal_only",
        "execution_allowed": False,
        "scan_status": "signals_found" if normalized else "no_candidates_returned",
        "signal_count": len(normalized),
        "signals": normalized,
    }
    temporary = LATEST_FILE.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(LATEST_FILE)

    day = generated_at[:10]
    history_file = PUBLISH_DIR / "history" / f"{day}.jsonl"
    history_file.parent.mkdir(parents=True, exist_ok=True)
    known_ids: set[str] = set()
    if history_file.exists():
        for line in history_file.read_text(encoding="utf-8").splitlines():
            try:
                record = json.loads(line)
                if record.get("signal_id"):
                    known_ids.add(str(record["signal_id"]))
            except (json.JSONDecodeError, AttributeError):
                continue
    with history_file.open("a", encoding="utf-8", newline="\n") as stream:
        for item in normalized:
            signal_id = str(item.get("signal_id") or item.get("report_id") or "")
            if not signal_id or signal_id in known_ids:
                continue
            record = {"generated_at_utc": generated_at, **item}
            stream.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n")
            known_ids.add(signal_id)


def main() -> int:
    os.environ.setdefault("APP_ENV", "cloud")
    os.environ.setdefault("BALE_ENABLED", "false")
    os.environ.setdefault("TELEGRAM_ENABLED", "false")
    os.environ["TRADE_EXECUTION_ENABLED"] = "false"
    os.environ["LIVE_TRADING_ENABLED"] = "false"

    sys.path.insert(0, str(REPO_ROOT))
    from main import AISignalEngine

    engine = None
    started_at = utc_now()
    try:
        engine = AISignalEngine()
        if not engine.symbols:
            raise RuntimeError("Cloud scan has no configured or exchange-listed symbols; refusing to publish an empty scan.")
        engine.dispatch_signal = lambda _signal: False
        signals = engine.run_cycle()
        generated_at = utc_now()
        normalized = [public_signal(item) for item in (signals or []) if isinstance(item, dict)]
        write_publication(signals or [], generated_at)
        append_scan_record({
            "schema_version": 1,
            "scan_id": make_scan_id(generated_at),
            "generated_at_utc": generated_at,
            "engine": "AI_Signal_Engine",
            "source_commit": os.getenv("SOURCE_COMMIT", ""),
            "mode": "signal_only",
            "execution_allowed": False,
            "scan_status": "signals_found" if normalized else "no_candidates_returned",
            "signal_count": len(normalized),
            "signal_ids": [str(item.get("signal_id") or item.get("report_id") or "") for item in normalized],
        })
        print(f"Cloud signal cycle completed; published {len(normalized)} signal(s).")
        return 0
    except Exception as exc:
        PUBLISH_DIR.mkdir(parents=True, exist_ok=True)
        failure = {
            "schema_version": 1,
            "generated_at_utc": utc_now(),
            "started_at_utc": started_at,
            "engine": "AI_Signal_Engine",
            "mode": "signal_only",
            "execution_allowed": False,
            "scan_status": "error",
            "signal_count": 0,
            "signals": [],
            "error_type": type(exc).__name__,
            "error": str(exc)[:500],
        }
        temporary = LATEST_FILE.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(failure, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(LATEST_FILE)
        failed_at = failure["generated_at_utc"]
        append_scan_record({
            "schema_version": 1,
            "scan_id": make_scan_id(failed_at),
            "generated_at_utc": failed_at,
            "started_at_utc": started_at,
            "engine": "AI_Signal_Engine",
            "source_commit": os.getenv("SOURCE_COMMIT", ""),
            "mode": "signal_only",
            "execution_allowed": False,
            "scan_status": "error",
            "signal_count": 0,
            "signal_ids": [],
            "error_type": type(exc).__name__,
        })
        raise
    finally:
        if engine is not None:
            engine.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
