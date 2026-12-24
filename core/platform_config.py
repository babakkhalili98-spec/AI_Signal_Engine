"""Portable runtime configuration for local Windows and cloud deployment.

The analysis engine reads environment configuration and remains independent
from any desktop UI, web app, Telegram/Bale bot or cloud vendor.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RuntimeSettings:
    environment: str
    data_dir: Path
    database_path: Path
    cache_dir: Path
    log_dir: Path
    timezone: str
    api_credentials_enabled: bool

    @classmethod
    def from_env(cls, environ=None):
        env = os.environ if environ is None else environ
        environment = str(env.get("APP_ENV", "local")).strip().lower()
        if environment not in {"local", "windows", "cloud", "test"}:
            raise ValueError("APP_ENV must be local, windows, cloud or test")
        root_value = env.get("APP_DATA_DIR")
        if root_value:
            root = Path(root_value).expanduser()
        elif environment == "windows":
            root = Path(env.get("LOCALAPPDATA", Path.home())) / "AI_Signal_Engine"
        else:
            root = Path.home() / ".ai_signal_engine"
        return cls(
            environment=environment,
            data_dir=root,
            database_path=Path(env.get("SIGNAL_DB_PATH", root / "data" / "signals.sqlite3")),
            cache_dir=Path(env.get("CACHE_DIR", root / "cache")),
            log_dir=Path(env.get("LOG_DIR", root / "logs")),
            timezone=str(env.get("APP_TIMEZONE", "UTC")),
            api_credentials_enabled=bool(env.get("API_CREDENTIALS_ENABLED", "").lower() in {"1", "true", "yes"}),
        )

    def prepare_directories(self):
        for path in (self.database_path.parent, self.cache_dir, self.log_dir):
            path.mkdir(parents=True, exist_ok=True)
        return self


def deployment_capabilities():
    return {
        "windows_desktop": "portable Python core; UI is a separate presentation layer",
        "cloud": "portable process; requires persistent writable storage and managed secrets",
        "mobile_or_web_app": "consume the same service interfaces; do not duplicate analysis logic",
        "api_keys_required_for_core": False,
        "broker_execution": False,
    }
