from __future__ import annotations

import json
import logging
import sys
import time
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "live" / "latest_signal_scan.json"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def json_safe(value):
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))


def write_report(report: dict) -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temporary = OUTPUT.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )
    temporary.replace(OUTPUT)


def main() -> int:
    started = utc_now()
    start_clock = time.monotonic()
    capture = StringIO()
    handler = logging.StreamHandler(capture)
    handler.setLevel(logging.WARNING)
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)

    engine = None
    report = {
        "schema_version": 1,
        "engine": "AI_Signal_Engine",
        "execution": "github_actions",
        "status": "ERROR",
        "scan_started_at_utc": started,
        "scan_completed_at_utc": None,
        "symbols_expected": 0,
        "timeframes": [],
        "candidate_count": 0,
        "issued_count": 0,
        "new_signals": [],
        "warnings": [],
        "error": None,
        "live_trading_enabled": False,
    }

    exit_code = 1
    try:
        sys.path.insert(0, str(ROOT))
        from main import AISignalEngine
        import config.settings as Settings

        if not bool(getattr(Settings, "SIGNAL_GENERATION_ENABLED", False)):
            raise RuntimeError("SIGNAL_GENERATION_ENABLED is false")

        engine = AISignalEngine()
        engine.database.initialize()

        if not engine.symbols:
            raise RuntimeError("No symbols configured for scanning")
        if not engine.timeframes:
            raise RuntimeError("No signal timeframes configured")

        report["symbols_expected"] = len(engine.symbols)
        report["timeframes"] = list(engine.timeframes)

        # One complete scan only. Do not start the perpetual desktop loop.
        candidates = engine.scanner.run_all(
            symbols=engine.symbols,
            timeframes=engine.timeframes,
        )
        candidates = engine.scanner.sort_signals(candidates or [])
        processed = engine.process_selected_signals(candidates)

        warning_lines = [
            line.strip()
            for line in capture.getvalue().splitlines()
            if line.strip()
        ]
        report["warnings"] = warning_lines[-100:]
        report["candidate_count"] = len(candidates)
        report["issued_count"] = len(processed)
        report["new_signals"] = json_safe(processed)

        if warning_lines or len(processed) != len(candidates):
            report["status"] = "PARTIAL_FAILURE"
            report["error"] = (
                "Warnings occurred during scanning or not all candidates "
                "were successfully saved to the signal journal."
            )
        elif processed:
            report["status"] = "SUCCESS"
        else:
            report["status"] = "NO_SIGNALS"

        exit_code = 1 if report["status"] == "PARTIAL_FAILURE" else 0

    except Exception as exc:
        report["status"] = "ERROR"
        report["error"] = f"{type(exc).__name__}: {exc}"
        report["warnings"] = [
            line.strip()
            for line in capture.getvalue().splitlines()
            if line.strip()
        ][-100:]
        exit_code = 1

    finally:
        report["scan_completed_at_utc"] = utc_now()
        report["duration_seconds"] = round(time.monotonic() - start_clock, 2)
        try:
            write_report(report)
        except Exception as write_exc:
            print(f"FATAL: could not write scan report: {write_exc}", file=sys.stderr)
            exit_code = 1
        if engine is not None:
            try:
                engine.shutdown()
            except Exception as shutdown_exc:
                print(f"WARNING: engine shutdown issue: {shutdown_exc}", file=sys.stderr)
                exit_code = 1
        root_logger.removeHandler(handler)
        handler.close()

    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
