"""AI Signal Engine package.

Keep individual research engines importable without loading application settings,
dotenv, database paths, or the full live SignalEngine dependency graph.
"""
from __future__ import annotations

__all__ = ["SignalEngine"]


def __getattr__(name: str):
    if name == "SignalEngine":
        from .signal_engine import SignalEngine
        return SignalEngine
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
