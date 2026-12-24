"""Deprecated compatibility import for the canonical signal scanner.

The old scanner pipeline assembled a separate indicator/score path and is retired.
Use core.scanner.Scanner, which delegates to the single SignalEngine, ScoreEngine,
and research-only RiskManagementEngine pipeline.
"""

from core.scanner import Scanner

ScannerEngine = Scanner

__all__ = ["ScannerEngine"]
