"""
AI Signal Engine
R&D Experiment Result Models
Version: 2.0

Purpose:

* Store every historical signal outcome.
* Preserve BUY/SELL independently.
* Preserve asset/timeframe/regime context.
* Preserve indicators, tools and their parameters.
* Preserve score, entry, SL, TP, RR and execution-cost assumptions.
* Provide backward-compatible serialization/deserialization.
  """

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

def utc_now() -> datetime:
"""Return a timezone-aware UTC datetime."""
return datetime.now(timezone.utc)

def parse_datetime(value: Any) -> datetime:
"""Parse datetime values while remaining compatible with old stored data."""
if isinstance(value, datetime):
dt = value
elif isinstance(value, str):
dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
else:
return utc_now()

```
if dt.tzinfo is None:
    dt = dt.replace(tzinfo=timezone.utc)

return dt
```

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
"""
Validation state used by the adaptive DNA layer.

```
UNVALIDATED:
    Not enough trustworthy evidence yet.

DATA_NOT_ENOUGH:
    Data exists but the minimum required sample is not available.

VALIDATED:
    Enough historical/OOS evidence exists for use by the DNA layer.
"""

UNVALIDATED = "UNVALIDATED"
DATA_NOT_ENOUGH = "DATA_NOT_ENOUGH"
VALIDATED = "VALIDATED"
```

@dataclass
class SignalOutcome:
"""
Result of one historical signal.

```
The identity of a learning sample is intentionally granular:

    asset
    + direction
    + timeframe
    + regime

This allows the DNA engine to learn BUY and SELL independently
instead of mixing them together.
"""

timestamp: datetime
direction: str
entry_price: float

# Identity / learning dimensions
symbol: str = ""
market: str = ""
asset_class: str = ""
timeframe: str = ""
regime: str = "UNKNOWN"

# Signal quality
signal_score: Optional[float] = None
confidence: Optional[float] = None
dna_status: DNAValidationStatus = DNAValidationStatus.UNVALIDATED

# Entry / risk / target information
stop_loss: Optional[float] = None
take_profit_1: Optional[float] = None
take_profit_2: Optional[float] = None
take_profit_3: Optional[float] = None
risk_reward: Optional[float] = None

# Position model
capital_allocation_percent: Optional[float] = None
risk_percent: Optional[float] = None
leverage: Optional[float] = None

# Historical outcomes
outcome_after_1candle: Optional[float] = None
outcome_after_3candles: Optional[float] = None
outcome_after_5candles: Optional[float] = None
outcome_after_10candles: Optional[float] = None
outcome_after_20candles: Optional[float] = None

# Excursions
max_favorable_excursion: Optional[float] = None
max_adverse_excursion: Optional[float] = None
candles_to_max_favorable: Optional[int] = None
candles_to_max_adverse: Optional[int] = None

# Trade lifecycle
holding_candles: Optional[int] = None
exit_price: Optional[float] = None
exit_reason: str = ""
final_return_percent: Optional[float] = None
final_outcome: str = "unknown"

# Realistic execution costs
fee_percent: Optional[float] = None
slippage_percent: Optional[float] = None
spread_percent: Optional[float] = None
net_return_percent: Optional[float] = None

# What actually produced the signal
indicators_used: List[str] = field(default_factory=list)
indicator_parameters: Dict[str, Dict[str, Any]] = field(default_factory=dict)
tools_used: List[str] = field(default_factory=list)
tool_parameters: Dict[str, Dict[str, Any]] = field(default_factory=dict)
patterns_detected: List[str] = field(default_factory=list)
pattern_parameters: Dict[str, Dict[str, Any]] = field(default_factory=dict)

# Market information at signal time
market_context: Dict[str, Any] = field(default_factory=dict)

# Optional raw metadata for future research fields
metadata: Dict[str, Any] = field(default_factory=dict)

def normalized_direction(self) -> str:
    """Return normalized BUY/SELL direction."""
    value = str(self.direction or "").upper().strip()

    if value in {"LONG", "BUY", "BULL", "BULLISH"}:
        return "BUY"

    if value in {"SHORT", "SELL", "BEAR", "BEARISH"}:
        return "SELL"

    return value or "UNKNOWN"

def learning_key(self) -> str:
    """
    Return the primary DNA learning key.

    Format:
        MARKET:SYMBOL:DIRECTION:TIMEFRAME:REGIME
    """
    return ":".join(
        [
            str(self.market or "UNKNOWN").upper(),
            str(self.symbol or "UNKNOWN").upper(),
            self.normalized_direction(),
            str(self.timeframe or "UNKNOWN").upper(),
            str(self.regime or "UNKNOWN").upper(),
        ]
    )

def total_cost_percent(self) -> float:
    """Return total modeled execution cost."""
    return float(
        (self.fee_percent or 0.0)
        + (self.slippage_percent or 0.0)
        + (self.spread_percent or 0.0)
    )

def calculate_net_return(self) -> Optional[float]:
    """Calculate net return when gross return is available."""
    if self.final_return_percent is None:
        return self.net_return_percent

    self.net_return_percent = (
        float(self.final_return_percent) - self.total_cost_percent()
    )
    return self.net_return_percent
```

@dataclass
class ExperimentResult:
"""
Result of one R&D/backtest experiment.

```
Experiments can be used for:
- indicator research
- parameter research
- asset research
- BUY/SELL research
- timeframe research
- market-regime research
- DNA construction
- walk-forward/OOS validation
"""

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
        self.experiment_id = (
            f"EXP-{self.date_created.strftime('%Y%m%d-%H%M%S-%f')}"
        )

    self.direction = self._normalize_direction(self.direction)

    if self.sample_size != len(self.signal_outcomes):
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
    """Add one historical observation."""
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
    """Update statistical confidence according to sample size."""
    if self.sample_size < 30:
        self.confidence = ConfidenceLevel.INSUFFICIENT_SAMPLE
    elif self.sample_size < 100:
        self.confidence = ConfidenceLevel.LOW_CONFIDENCE
    elif self.sample_size < 300:
        self.confidence = ConfidenceLevel.MEDIUM_CONFIDENCE
    elif self.sample_size < 1000:
        self.confidence = ConfidenceLevel.HIGH_CONFIDENCE
    else:
        self.confidence = ConfidenceLevel.STATISTICALLY_RELEVANT

def update_dna_status(self, minimum_sample: int = 100) -> DNAValidationStatus:
    """
    Set validation state.

    This does not claim profitability.
    It only determines whether enough observations exist
    for the DNA layer to consider the experiment validated.
    """
    if self.sample_size < minimum_sample:
        self.dna_status = DNAValidationStatus.DATA_NOT_ENOUGH
    else:
        self.dna_status = DNAValidationStatus.VALIDATED

    return self.dna_status

def calculate_metrics(self) -> Dict[str, Any]:
    """Calculate aggregate research metrics."""
    if not self.signal_outcomes:
        self.metrics = {
            "total_signals": 0,
            "success_count": 0,
            "failure_count": 0,
            "neutral_count": 0,
            "success_rate": 0.0,
            "failure_rate": 0.0,
            "average_favorable_move": 0.0,
            "average_adverse_move": 0.0,
            "average_net_return": 0.0,
            "average_holding_candles": 0.0,
        }
        return self.metrics

    total = len(self.signal_outcomes)

    successes = sum(
        1
        for outcome in self.signal_outcomes
        if outcome.final_outcome.lower() == "success"
    )

    failures = sum(
        1
        for outcome in self.signal_outcomes
        if outcome.final_outcome.lower() == "failure"
    )

    neutrals = sum(
        1
        for outcome in self.signal_outcomes
        if outcome.final_outcome.lower() == "neutral"
    )

    favorable_moves = [
        float(o.max_favorable_excursion)
        for o in self.signal_outcomes
        if o.max_favorable_excursion is not None
    ]

    adverse_moves = [
        float(o.max_adverse_excursion)
        for o in self.signal_outcomes
        if o.max_adverse_excursion is not None
    ]

    net_returns = [
        float(o.net_return_percent)
        for o in self.signal_outcomes
        if o.net_return_percent is not None
    ]

    holding_periods = [
        int(o.holding_candles)
        for o in self.signal_outcomes
        if o.holding_candles is not None
    ]

    scores = [
        float(o.signal_score)
        for o in self.signal_outcomes
        if o.signal_score is not None
    ]

    self.metrics = {
        "total_signals": total,
        "success_count": successes,
        "failure_count": failures,
        "neutral_count": neutrals,
        "success_rate": successes / total if total else 0.0,
        "failure_rate": failures / total if total else 0.0,
        "neutral_rate": neutrals / total if total else 0.0,
        "average_favorable_move": (
            sum(favorable_moves) / len(favorable_moves)
            if favorable_moves
            else 0.0
        ),
        "average_adverse_move": (
            sum(adverse_moves) / len(adverse_moves)
            if adverse_moves
            else 0.0
        ),
        "average_net_return": (
            sum(net_returns) / len(net_returns)
            if net_returns
            else 0.0
        ),
        "average_holding_candles": (
            sum(holding_periods) / len(holding_periods)
            if holding_periods
            else 0.0
        ),
        "average_signal_score": (
            sum(scores) / len(scores)
            if scores
            else 0.0
        ),
    }

    self.updated_at = utc_now()
    return self.metrics

def to_dict(self) -> Dict[str, Any]:
    """Serialize experiment into a JSON/database-friendly dictionary."""

    return {
        "experiment_id": self.experiment_id,
        "hypothesis": self.hypothesis,
        "date_created": self.date_created.isoformat(),
        "market": self.market,
        "symbol": self.symbol,
        "asset_class": self.asset_class,
        "direction": self.direction,
        "timeframe": self.timeframe,
        "regime": self.regime,
        "indicator": self.indicator,
        "old_parameters": self.old_parameters,
        "new_parameters": self.new_parameters,
        "sample_size": self.sample_size,
        "signal_outcomes": [
            self._outcome_to_dict(outcome)
            for outcome in self.signal_outcomes
        ],
        "metrics": self.metrics,
        "conclusion": self.conclusion,
        "confidence": self.confidence.value,
        "dna_status": self.dna_status.value,
        "status": self.status.value,
        "limitations": self.limitations,
        "validation_notes": self.validation_notes,
        "updated_at": self.updated_at.isoformat(),
    }

@staticmethod
def _outcome_to_dict(outcome: SignalOutcome) -> Dict[str, Any]:
    """Serialize one SignalOutcome."""
    return {
        "timestamp": outcome.timestamp.isoformat(),
        "direction": outcome.normalized_direction(),
        "entry_price": outcome.entry_price,
        "symbol": outcome.symbol,
        "market": outcome.market,
        "asset_class": outcome.asset_class,
        "timeframe": outcome.timeframe,
        "regime": outcome.regime,
        "signal_score": outcome.signal_score,
        "confidence": outcome.confidence,
        "dna_status": outcome.dna_status.value,
        "stop_loss": outcome.stop_loss,
        "take_profit_1": outcome.take_profit_1,
        "take_profit_2": outcome.take_profit_2,
        "take_profit_3": outcome.take_profit_3,
        "risk_reward": outcome.risk_reward,
        "capital_allocation_percent": outcome.capital_allocation_percent,
        "risk_percent": outcome.risk_percent,
        "leverage": outcome.leverage,
        "outcome_after_1candle": outcome.outcome_after_1candle,
        "outcome_after_3candles": outcome.outcome_after_3candles,
        "outcome_after_5candles": outcome.outcome_after_5candles,
        "outcome_after_10candles": outcome.outcome_after_10candles,
        "outcome_after_20candles": outcome.outcome_after_20candles,
        "max_favorable_excursion": outcome.max_favorable_excursion,
        "max_adverse_excursion": outcome.max_adverse_excursion,
        "candles_to_max_favorable": outcome.candles_to_max_favorable,
        "candles_to_max_adverse": outcome.candles_to_max_adverse,
        "holding_candles": outcome.holding_candles,
        "exit_price": outcome.exit_price,
        "exit_reason": outcome.exit_reason,
        "final_return_percent": outcome.final_return_percent,
        "final_outcome": outcome.final_outcome,
        "fee_percent": outcome.fee_percent,
        "slippage_percent": outcome.slippage_percent,
        "spread_percent": outcome.spread_percent,
        "net_return_percent": outcome.net_return_percent,
        "indicators_used": outcome.indicators_used,
        "indicator_parameters": outcome.indicator_parameters,
        "tools_used": outcome.tools_used,
        "tool_parameters": outcome.tool_parameters,
        "patterns_detected": outcome.patterns_detected,
        "pattern_parameters": outcome.pattern_parameters,
        "market_context": outcome.market_context,
        "metadata": outcome.metadata,
    }

@classmethod
def from_dict(cls, data: Dict[str, Any]) -> "ExperimentResult":
    """Deserialize both new and older experiment records."""

    payload = dict(data)

    payload["date_created"] = parse_datetime(
        payload.get("date_created")
    )

    payload["updated_at"] = parse_datetime(
        payload.get("updated_at")
    )

    payload["confidence"] = cls._parse_enum(
        ConfidenceLevel,
        payload.get(
            "confidence",
            ConfidenceLevel.INSUFFICIENT_SAMPLE.value,
        ),
        ConfidenceLevel.INSUFFICIENT_SAMPLE,
    )

    payload["dna_status"] = cls._parse_enum(
        DNAValidationStatus,
        payload.get(
            "dna_status",
            DNAValidationStatus.UNVALIDATED.value,
        ),
        DNAValidationStatus.UNVALIDATED,
    )

    payload["status"] = cls._parse_enum(
        ExperimentStatus,
        payload.get(
            "status",
            ExperimentStatus.PLANNED.value,
        ),
        ExperimentStatus.PLANNED,
    )

    outcomes = []

    for raw in payload.get("signal_outcomes", []):
        outcomes.append(cls._outcome_from_dict(raw))

    payload["signal_outcomes"] = outcomes
    payload["sample_size"] = len(outcomes)

    return cls(**payload)

@staticmethod
def _parse_enum(
    enum_class: Any,
    value: Any,
    default: Any,
) -> Any:
    """Safely parse enum values from old/new records."""
    if isinstance(value, enum_class):
        return value

    try:
        return enum_class(value)
    except (ValueError, TypeError):
        return default

@staticmethod
def _outcome_from_dict(data: Dict[str, Any]) -> SignalOutcome:
    """Deserialize one SignalOutcome with old-data compatibility."""

    outcome = dict(data)

    return SignalOutcome(
        timestamp=parse_datetime(outcome.get("timestamp")),
        direction=outcome.get("direction", "UNKNOWN"),
        entry_price=float(outcome.get("entry_price", 0.0)),
        symbol=outcome.get("symbol", ""),
        market=outcome.get("market", ""),
        asset_class=outcome.get("asset_class", ""),
        timeframe=outcome.get("timeframe", ""),
        regime=outcome.get("regime", "UNKNOWN"),
        signal_score=outcome.get("signal_score"),
        confidence=outcome.get("confidence"),
        dna_status=ExperimentResult._parse_enum(
            DNAValidationStatus,
            outcome.get(
                "dna_status",
                DNAValidationStatus.UNVALIDATED.value,
            ),
            DNAValidationStatus.UNVALIDATED,
        ),
        stop_loss=outcome.get("stop_loss"),
        take_profit_1=outcome.get("take_profit_1"),
        take_profit_2=outcome.get("take_profit_2"),
        take_profit_3=outcome.get("take_profit_3"),
        risk_reward=outcome.get("risk_reward"),
        capital_allocation_percent=outcome.get(
            "capital_allocation_percent"
        ),
        risk_percent=outcome.get("risk_percent"),
        leverage=outcome.get("leverage"),
        outcome_after_1candle=outcome.get(
            "outcome_after_1candle"
        ),
        outcome_after_3candles=outcome.get(
            "outcome_after_3candles"
        ),
        outcome_after_5candles=outcome.get(
            "outcome_after_5candles"
        ),
        outcome_after_10candles=outcome.get(
            "outcome_after_10candles"
        ),
        outcome_after_20candles=outcome.get(
            "outcome_after_20candles"
        ),
        max_favorable_excursion=outcome.get(
            "max_favorable_excursion"
        ),
        max_adverse_excursion=outcome.get(
            "max_adverse_excursion"
        ),
        candles_to_max_favorable=outcome.get(
            "candles_to_max_favorable"
        ),
        candles_to_max_adverse=outcome.get(
            "candles_to_max_adverse"
        ),
        holding_candles=outcome.get("holding_candles"),
        exit_price=outcome.get("exit_price"),
        exit_reason=outcome.get("exit_reason", ""),
        final_return_percent=outcome.get("final_return_percent"),
        final_outcome=outcome.get(
            "final_outcome",
            "unknown",
        ),
        fee_percent=outcome.get("fee_percent"),
        slippage_percent=outcome.get("slippage_percent"),
        spread_percent=outcome.get("spread_percent"),
        net_return_percent=outcome.get("net_return_percent"),
        indicators_used=list(
            outcome.get("indicators_used", [])
        ),
        indicator_parameters=dict(
            outcome.get("indicator_parameters", {})
        ),
        tools_used=list(
            outcome.get("tools_used", [])
        ),
        tool_parameters=dict(
            outcome.get("tool_parameters", {})
        ),
        patterns_detected=list(
            outcome.get("patterns_detected", [])
        ),
        pattern_parameters=dict(
            outcome.get("pattern_parameters", {})
        ),
        market_context=dict(
            outcome.get("market_context", {})
        ),
        metadata=dict(
            outcome.get("metadata", {})
        ),
    )
```

**all** = [
"ExperimentStatus",
"ConfidenceLevel",
"DNAValidationStatus",
"SignalOutcome",
"ExperimentResult",
]
