"""Deprecated import path for the canonical signal-analysis engine.

The maintained implementation lives in signal_engine.signal_engine.
This module intentionally contains no independent scoring or indicator logic.
"""
from signal_engine.signal_engine import SignalEngine

__all__ = ["SignalEngine"]
