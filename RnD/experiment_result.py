"""Data models for R&D experiments and historical signal outcomes."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


def utc_now() -> datetime:
    """Return a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def parse_datetime(value: Any) -> datetime:
    """Parse ISO timestamps and normalize naive values to UTC."""
    if isinstance(value, datetime):
        result = value
    elif isinstance(value, str) and value.strip():
        result = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    else:
        return utc_now()
    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)
    return result.astimezone(timezone.utc)


class ExperimentStatus(Enum):
    PLANNED = "planned"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    INVALIDATED = "invalidated"


class ConfidenceLevel(Enum):
    INSUFFICIENT_SAMPLE = "insufficient_sample"
    LOW_CONFIDENCE = "low_confidence"
    MEDIUM_CONFIDENCE = "medium_confidence"
    HIGH_CONFIDENCE = "high_confidence"
    STATISTICALLY_RELEVANT = "statistically_relevant_sample"


class DNAValidationStatus(Enum):
    UNVALIDATED = "UNVALIDATED"
    DATA_NOT_ENOUGH = "DATA_NOT_ENOUGH"
    VALIDATED = "VALIDATED"


@dataclass
class SignalOutcome:
    """One historical signal and its measured outcome."""
    timestamp: datetime
    direction: str
    entry_price: float
    symbol: str = ""
    market: str = ""
    asset_class: str = ""
    timeframe: str = ""
    regime: str = "UNKNOWN"
    signal_score: Optional[float] = None
    confidence: Optional[float] = None
    dna_status: DNAValidationStatus = DNAValidationStatus.UNVALIDATED
    stop_loss: Optional[float] = None
    take_profit_1: Optional[float] = None
    take_profit_2: Optional[float] = None
    take_profit_3: Optional[float] = None
    risk_reward: Optional[float] = None
    capital_allocation_percent: Optional[float] = None
    risk_percent: Optional[float] = None
    leverage: Optional[float] = None
    outcome_after_1candle: Optional[float] = None
    outcome_after_3candles: Optional[float] = None
    outcome_after_5candles: Optional[float] = None
    outcome_after_10candles: Optional[float] = None
    outcome_after_20candles: Optional[float] = None
    max_favorable_excursion: Optional[float] = None
    max_adverse_excursion: Optional[float] = None
    candles_to_max_favorable: Optional[int] = None
    candles_to_max_adverse: Optional[int] = None
    holding_candles: Optional[int] = None
    exit_price: Optional[float] = None
    exit_reason: str = ""
    final_return_percent: Optional[float] = None
    final_outcome: str = "unknown"
    fee_percent: Optional[float] = None
    slippage_percent: Optional[float] = None
    spread_percent: Optional[float] = None
    net_return_percent: Optional[float] = None
    indicators_used: List[str] = field(default_factory=list)
    indicator_parameters: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    tools_used: List[str] = field(default_factory=list)
    tool_parameters: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    patterns_detected: List[str] = field(default_factory=list)
    pattern_parameters: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    market_context: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def normalized_direction(self) -> str:
        value = str(self.direction or "").upper().strip()
        if value in {"LONG", "BUY", "BULL", "BULLISH"}:
            return "BUY"
        if value in {"SHORT", "SELL", "BEAR", "BEARISH"}:
            return "SELL"
        return value or "UNKNOWN"

    def learning_key(self) -> str:
        parts = (
            self.market or "UNKNOWN",
            self.symbol or "UNKNOWN",
            self.normalized_direction(),
            self.timeframe or "UNKNOWN",
            self.regime or "UNKNOWN",
        )
        return ":".join(str(part).upper() for part in parts)

    def total_cost_percent(self) -> float:
        return sum(float(value or 0.0) for value in (
            self.fee_percent, self.slippage_percent, self.spread_percent
        ))

    def calculate_net_return(self) -> Optional[float]:
        if self.final_return_percent is None:
            return self.net_return_percent
        self.net_return_percent = float(self.final_return_percent) - self.total_cost_percent()
        return self.net_return_percent


@dataclass
class ExperimentResult:
    """A research experiment and its observations."""
    experiment_id: str = ""
    hypothesis: str = ""
    date_created: datetime = field(default_factory=utc_now)
    market: str = ""
    symbol: str = ""
    asset_class: str = ""
    direction: str = ""
    timeframe: str = ""
    regime: str = ""
    indicator: Optional[str] = None
    old_parameters: Optional[Dict[str, Any]] = None
    new_parameters: Optional[Dict[str, Any]] = None
    sample_size: int = 0
    signal_outcomes: List[SignalOutcome] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    conclusion: str = ""
    confidence: ConfidenceLevel = ConfidenceLevel.INSUFFICIENT_SAMPLE
    dna_status: DNAValidationStatus = DNAValidationStatus.UNVALIDATED
    status: ExperimentStatus = ExperimentStatus.PLANNED
    limitations: List[str] = field(default_factory=list)
    validation_notes: List[str] = field(default_factory=list)
    updated_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        if not self.experiment_id:
            self.experiment_id = f"EXP-{self.date_created.strftime('%Y%m%d-%H%M%S-%f')}"
        self.direction = self._normalize_direction(self.direction)
        self.sample_size = len(self.signal_outcomes)
        self._update_confidence()

    @staticmethod
    def _normalize_direction(direction: str) -> str:
        value = str(direction or "").upper().strip()
        if value in {"LONG", "BUY", "BULL", "BULLISH"}:
            return "BUY"
        if value in {"SHORT", "SELL", "BEAR", "BEARISH"}:
            return "SELL"
        return value

    def add_signal_outcome(self, outcome: SignalOutcome) -> None:
        if not outcome.market:
            outcome.market = self.market
        if not outcome.symbol:
            outcome.symbol = self.symbol
        if not outcome.asset_class:
            outcome.asset_class = self.asset_class
        if not outcome.timeframe:
            outcome.timeframe = self.timeframe
        if not outcome.regime:
            outcome.regime = self.regime or "UNKNOWN"
        outcome.direction = outcome.normalized_direction()
        self.signal_outcomes.append(outcome)
        self.sample_size = len(self.signal_outcomes)
        self.updated_at = utc_now()
        self._update_confidence()

    def _update_confidence(self) -> None:
        count = self.sample_size
        if count < 30:
            self.confidence = ConfidenceLevel.INSUFFICIENT_SAMPLE
        elif count < 100:
            self.confidence = ConfidenceLevel.LOW_CONFIDENCE
        elif count < 300:
            self.confidence = ConfidenceLevel.MEDIUM_CONFIDENCE
        elif count < 1000:
            self.confidence = ConfidenceLevel.HIGH_CONFIDENCE
        else:
            self.confidence = ConfidenceLevel.STATISTICALLY_RELEVANT

    def update_dna_status(
        self,
        minimum_sample: int = 100,
        out_of_sample_validated: bool = False,
    ) -> DNAValidationStatus:
        """Require both sufficient observations and explicit OOS validation.

        Sample size alone measures evidence volume, not predictive quality.
        The caller must pass out_of_sample_validated=True only after the
        configured walk-forward / out-of-sample checks have passed.
        """
        if self.sample_size < minimum_sample:
            self.dna_status = DNAValidationStatus.DATA_NOT_ENOUGH
        elif out_of_sample_validated is True:
            self.dna_status = DNAValidationStatus.VALIDATED
        else:
            self.dna_status = DNAValidationStatus.UNVALIDATED

        return self.dna_status

    def calculate_metrics(self) -> Dict[str, Any]:
        outcomes = self.signal_outcomes
        total = len(outcomes)
        successes = sum(o.final_outcome.lower() == "success" for o in outcomes)
        failures = sum(o.final_outcome.lower() == "failure" for o in outcomes)
        neutrals = sum(o.final_outcome.lower() == "neutral" for o in outcomes)

        def average(values: List[float]) -> float:
            return sum(values) / len(values) if values else 0.0

        favorable = [float(o.max_favorable_excursion) for o in outcomes if o.max_favorable_excursion is not None]
        adverse = [float(o.max_adverse_excursion) for o in outcomes if o.max_adverse_excursion is not None]
        net = [float(o.net_return_percent) for o in outcomes if o.net_return_percent is not None]
        holding = [int(o.holding_candles) for o in outcomes if o.holding_candles is not None]
        scores = [float(o.signal_score) for o in outcomes if o.signal_score is not None]
        self.metrics = {
            "total_signals": total,
            "success_count": successes,
            "failure_count": failures,
            "neutral_count": neutrals,
            "success_rate": successes / total if total else 0.0,
            "failure_rate": failures / total if total else 0.0,
            "neutral_rate": neutrals / total if total else 0.0,
            "average_favorable_move": average(favorable),
            "average_adverse_move": average(adverse),
            "average_net_return": average(net),
            "average_holding_candles": average(holding),
            "average_signal_score": average(scores),
        }
        self.updated_at = utc_now()
        return self.metrics

    @staticmethod
    def _enum_value(value: Any) -> Any:
        return value.value if isinstance(value, Enum) else value

    def _outcome_to_dict(self, outcome: SignalOutcome) -> Dict[str, Any]:
        result = dict(outcome.__dict__)
        result["timestamp"] = parse_datetime(outcome.timestamp).isoformat()
        result["direction"] = outcome.normalized_direction()
        result["dna_status"] = self._enum_value(outcome.dna_status)
        return result

    def to_dict(self) -> Dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "hypothesis": self.hypothesis,
            "date_created": parse_datetime(self.date_created).isoformat(),
            "market": self.market,
            "symbol": self.symbol,
            "asset_class": self.asset_class,
            "direction": self.direction,
            "timeframe": self.timeframe,
            "regime": self.regime,
            "indicator": self.indicator,
            "old_parameters": self.old_parameters,
            "new_parameters": self.new_parameters,
            "sample_size": len(self.signal_outcomes),
            "signal_outcomes": [self._outcome_to_dict(o) for o in self.signal_outcomes],
            "metrics": self.metrics,
            "conclusion": self.conclusion,
            "confidence": self.confidence.value,
            "dna_status": self.dna_status.value,
            "status": self.status.value,
            "limitations": self.limitations,
            "validation_notes": self.validation_notes,
            "updated_at": parse_datetime(self.updated_at).isoformat(),
        }

    @staticmethod
    def _parse_enum(enum_type: Any, value: Any, default: Any) -> Any:
        if isinstance(value, enum_type):
            return value
        try:
            return enum_type(value)
        except (ValueError, TypeError):
            return default

    @staticmethod
    def _outcome_from_dict(data: Dict[str, Any]) -> SignalOutcome:
        values = dict(data or {})
        allowed = set(SignalOutcome.__dataclass_fields__)
        values = {key: value for key, value in values.items() if key in allowed}
        values["timestamp"] = parse_datetime(values.get("timestamp"))
        values["direction"] = values.get("direction", "UNKNOWN")
        values["entry_price"] = float(values.get("entry_price", 0.0) or 0.0)
        values["dna_status"] = ExperimentResult._parse_enum(
            DNAValidationStatus, values.get("dna_status"),
            DNAValidationStatus.UNVALIDATED
        )
        for key in ("indicators_used", "tools_used", "patterns_detected"):
            values[key] = list(values.get(key) or [])
        for key in ("indicator_parameters", "tool_parameters", "pattern_parameters", "market_context", "metadata"):
            values[key] = dict(values.get(key) or {})
        return SignalOutcome(**values)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExperimentResult":
        payload = dict(data or {})
        outcomes = [
            cls._outcome_from_dict(item)
            for item in payload.get("signal_outcomes", [])
        ]
        payload["signal_outcomes"] = outcomes
        payload["sample_size"] = len(outcomes)
        payload["date_created"] = parse_datetime(payload.get("date_created"))
        payload["updated_at"] = parse_datetime(payload.get("updated_at"))
        payload["confidence"] = cls._parse_enum(
            ConfidenceLevel, payload.get("confidence"),
            ConfidenceLevel.INSUFFICIENT_SAMPLE
        )
        payload["dna_status"] = cls._parse_enum(
            DNAValidationStatus, payload.get("dna_status"),
            DNAValidationStatus.UNVALIDATED
        )
        payload["status"] = cls._parse_enum(
            ExperimentStatus, payload.get("status"), ExperimentStatus.PLANNED
        )
        allowed = set(cls.__dataclass_fields__)
        payload = {key: value for key, value in payload.items() if key in allowed}
        return cls(**payload)


__all__ = [
    "ExperimentStatus",
    "ConfidenceLevel",
    "DNAValidationStatus",
    "SignalOutcome",
    "ExperimentResult",
]
