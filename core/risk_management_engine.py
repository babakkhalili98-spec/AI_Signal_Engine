"""Deprecated import path for the canonical research-only risk engine.

The maintained implementation is risk.risk_management_engine.RiskManagementEngine.
It calculates analytical entry/stop/target/RR levels and never submits orders.
"""

from risk.risk_management_engine import RiskManagementEngine

__all__ = ["RiskManagementEngine"]
