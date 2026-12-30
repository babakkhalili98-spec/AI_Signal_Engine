"""Execution-neutral signal history. No exchange or bot calls."""
from dataclasses import dataclass
from enum import Enum


class Status(str, Enum):
    OPEN = "OPEN"
    TP1 = "TP1"
    TP2 = "TP2"
    TP3 = "TP3"
    STOPPED = "STOPPED"
    CLOSED = "CLOSED"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class SignalEvent:
    signal_id: str
    event_id: str
    timestamp: int
    status: Status
    reason: str
    source: str


def signal_status(signal_id: str, events: list[SignalEvent], as_of: int) -> Status:
    """Read recorded events only; never infer fills or execute orders."""
    if not signal_id:
        raise ValueError("signal_id required")
    relevant = [e for e in events if e.signal_id == signal_id and e.timestamp <= as_of]
    if not relevant:
        return Status.UNKNOWN
    if len({e.event_id for e in relevant}) != len(relevant):
        raise ValueError("duplicate event id")
    relevant.sort(key=lambda e: e.timestamp)
    if len({e.timestamp for e in relevant}) != len(relevant):
        raise ValueError("ambiguous event order")
    terminal = False
    for event in relevant:
        if terminal:
            raise ValueError("event after terminal status")
        terminal = event.status in (Status.TP3, Status.STOPPED, Status.CLOSED)
    return relevant[-1].status
