"""Optional AI-assistance contracts. No API key or remote model is required by core analysis."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Protocol

AI_TASKS = ("explain_signal", "challenge_signal", "summarize_market",
            "summarize_journal", "classify_news", "compare_chart_candidates",
            "detect_data_anomalies")

@dataclass(frozen=True)
class AIRequest:
    task: str
    payload: dict[str, Any]
    language: str = "fa"
    context_id: str | None = None

@dataclass
class AIResult:
    task: str
    status: str
    summary: str = ""
    supporting_points: list[str] = field(default_factory=list)
    opposing_points: list[str] = field(default_factory=list)
    uncertainties: list[str] = field(default_factory=list)
    source_refs: list[dict[str, str]] = field(default_factory=list)
    confidence: float | None = None
    provider: str = "none"
    model: str = "none"
    requires_human_review: bool = True
    raw: dict[str, Any] = field(default_factory=dict)

class AIProvider(Protocol):
    def complete(self, request: AIRequest) -> AIResult: ...

class AIUnavailable(RuntimeError):
    pass

class AIAssistanceService:
    """Optional read-only analyst assistant; never authorizes signal publication or execution."""
    def __init__(self, provider: AIProvider | None = None):
        self.provider = provider

    def available(self) -> bool:
        return self.provider is not None

    def run(self, request: AIRequest) -> AIResult:
        if request.task not in AI_TASKS:
            raise ValueError(f"Unsupported AI task: {request.task}")
        if not isinstance(request.payload, dict):
            raise TypeError("AI payload must be a dictionary")
        if self.provider is None:
            raise AIUnavailable("No AI provider configured; deterministic engine remains available")
        result = self.provider.complete(request)
        if not isinstance(result, AIResult) or result.task != request.task:
            raise ValueError("AI provider returned an invalid or mismatched result")
        result.requires_human_review = True
        result.raw = dict(result.raw or {})
        result.raw.update({"execution_allowed": False, "publication_authorized": False})
        return result

    @staticmethod
    def capability_manifest():
        return {"tasks": list(AI_TASKS), "provider_configured": False,
                "api_key_required_for_deterministic_core": False,
                "ai_output_is_advisory": True, "human_review_required": True,
                "publication_authorized": False, "broker_execution_allowed": False}
