"""Deprecated compatibility validator using the canonical signal contract."""

from score.score_engine import ScoreEngine


class SignalValidator:
    def __init__(self, score_engine=None):
        self.score_engine = score_engine or ScoreEngine()

    def validate(self, signal):
        if not isinstance(signal, dict):
            return False
        analysis = signal.get("analysis_report")
        risk_report = analysis.get("risk") if isinstance(analysis, dict) else None
        risk = signal.get("risk") or {}
        if (
            not isinstance(analysis, dict)
            or analysis.get("decision") != "ISSUE_SIGNAL"
            or not isinstance(analysis.get("data_quality"), dict)
            or analysis["data_quality"].get("valid") is not True
            or not str(signal.get("analysis_text") or "").strip()
            or not isinstance(risk_report, dict)
            or not risk_report.get("entry")
            or not risk_report.get("stop_loss")
            or not risk_report.get("targets")
            or risk_report.get("execution_allowed") is not False
            or risk.get("execution_allowed") is not False
        ):
            return False
        return self.score_engine.validate(signal)


__all__ = ["SignalValidator"]
