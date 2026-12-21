"""SARS eFiling domain — event-sourced EMP201 declaration lifecycle.

One aggregate: ``EfilingDeclaration``. Lifecycle:

    DRAFT -> VALIDATED -> PACKAGED -> SUBMITTED -> ACKNOWLEDGED | REJECTED

Submission is the gated transition — it only happens through the gated
``submit`` on the app layer (confirmation phrase + PNR preflight + enrolled
channel), which emits ``DeclarationSubmitted`` carrying the real channel ack.
The aggregate itself never talks to SARS.

Invalid transitions RAISE (``EfilingDomainError``).
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

__all__ = [
    "EfilingDomainError",
    "DeclarationState",
    "DomainEvent",
    "DeclarationCreated",
    "DeclarationValidated",
    "DeclarationPackaged",
    "DeclarationSubmitted",
    "DeclarationAcknowledged",
    "DeclarationRejected",
    "EfilingDeclaration",
]


class EfilingDomainError(ValueError):
    """Raised on an invalid transition or declaration payload."""


class DeclarationState(str, enum.Enum):
    DRAFT = "DRAFT"
    VALIDATED = "VALIDATED"
    PACKAGED = "PACKAGED"
    SUBMITTED = "SUBMITTED"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    REJECTED = "REJECTED"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class DomainEvent:
    event_type: str
    aggregate_id: str
    correlation_id: str
    occurred_at: str
    event_id: str
    data: Dict[str, Any]

    def envelope(self) -> Dict[str, Any]:
        return {
            "eventId": self.event_id,
            "eventType": self.event_type,
            "aggregateId": self.aggregate_id,
            "correlationId": self.correlation_id,
            "occurredAt": self.occurred_at,
            "data": self.data,
        }


def _evt(event_type: str, aggregate_id: str, correlation_id: str, data: Dict[str, Any]) -> DomainEvent:
    return DomainEvent(
        event_type=event_type,
        aggregate_id=aggregate_id,
        correlation_id=correlation_id,
        occurred_at=_now(),
        event_id=str(uuid.uuid4()),
        data=data,
    )


def DeclarationCreated(aid: str, cid: str, data: Dict[str, Any]) -> DomainEvent:
    return _evt("DeclarationCreated", aid, cid, data)


def DeclarationValidated(aid: str, cid: str, data: Dict[str, Any]) -> DomainEvent:
    return _evt("DeclarationValidated", aid, cid, data)


def DeclarationPackaged(aid: str, cid: str, data: Dict[str, Any]) -> DomainEvent:
    return _evt("DeclarationPackaged", aid, cid, data)


def DeclarationSubmitted(aid: str, cid: str, data: Dict[str, Any]) -> DomainEvent:
    return _evt("DeclarationSubmitted", aid, cid, data)


def DeclarationAcknowledged(aid: str, cid: str, data: Dict[str, Any]) -> DomainEvent:
    return _evt("DeclarationAcknowledged", aid, cid, data)


def DeclarationRejected(aid: str, cid: str, data: Dict[str, Any]) -> DomainEvent:
    return _evt("DeclarationRejected", aid, cid, data)


class EfilingDeclaration:
    def __init__(self, aggregate_id: str) -> None:
        self.id = aggregate_id
        self.state = DeclarationState.DRAFT
        self.payload: Dict[str, Any] = {}
        self.channel: Optional[str] = None
        self.artefact_path: Optional[str] = None
        self.ack_reference: Optional[str] = None
        self.reject_reason: Optional[str] = None
        self.version = 0

    # -- folds ----------------------------------------------------------
    def apply(self, evt: DomainEvent) -> None:
        t = evt.event_type
        if t == "DeclarationCreated":
            self.payload = dict(evt.data.get("declaration", {}))
        elif t == "DeclarationValidated":
            self.state = DeclarationState.VALIDATED
        elif t == "DeclarationPackaged":
            self.state = DeclarationState.PACKAGED
            self.channel = evt.data.get("channel")
            self.artefact_path = evt.data.get("artefactPath")
        elif t == "DeclarationSubmitted":
            self.state = DeclarationState.SUBMITTED
            self.channel = evt.data.get("channel")
            self.ack_reference = evt.data.get("ackReference")
        elif t == "DeclarationAcknowledged":
            self.state = DeclarationState.ACKNOWLEDGED
            self.ack_reference = evt.data.get("ackReference", self.ack_reference)
        elif t == "DeclarationRejected":
            self.state = DeclarationState.REJECTED
            self.reject_reason = evt.data.get("reason")
        self.version += 1

    # -- commands -------------------------------------------------------
    @staticmethod
    def create(cid: str, declaration: Dict[str, Any]) -> tuple["EfilingDeclaration", List[DomainEvent]]:
        if not isinstance(declaration, dict) or not declaration:
            raise EfilingDomainError("declaration payload required")
        d = EfilingDeclaration(str(uuid.uuid4()))
        return d, [DeclarationCreated(d.id, cid, {"declaration": declaration})]

    def validate(self, cid: str) -> List[DomainEvent]:
        if self.state != DeclarationState.DRAFT:
            raise EfilingDomainError(f"cannot validate in state {self.state.value}")
        return [DeclarationValidated(self.id, cid, {})]

    def packaged(self, cid: str, channel: str, artefact_path: str) -> List[DomainEvent]:
        if self.state not in (DeclarationState.VALIDATED, DeclarationState.PACKAGED):
            raise EfilingDomainError(f"cannot package in state {self.state.value}")
        return [DeclarationPackaged(self.id, cid, {"channel": channel, "artefactPath": artefact_path})]

    def submitted(self, cid: str, channel: str, ack_reference: Optional[str]) -> List[DomainEvent]:
        if self.state != DeclarationState.PACKAGED:
            raise EfilingDomainError(f"cannot submit in state {self.state.value}")
        return [DeclarationSubmitted(self.id, cid, {"channel": channel, "ackReference": ack_reference})]

    def acknowledged(self, cid: str, ack_reference: str) -> List[DomainEvent]:
        if self.state != DeclarationState.SUBMITTED:
            raise EfilingDomainError(f"cannot acknowledge in state {self.state.value}")
        return [DeclarationAcknowledged(self.id, cid, {"ackReference": ack_reference})]

    def rejected(self, cid: str, reason: str) -> List[DomainEvent]:
        if self.state not in (DeclarationState.SUBMITTED, DeclarationState.PACKAGED):
            raise EfilingDomainError(f"cannot reject in state {self.state.value}")
        return [DeclarationRejected(self.id, cid, {"reason": reason})]

    @staticmethod
    def rehydrate(aggregate_id: str, events: List[DomainEvent]) -> "EfilingDeclaration":
        d = EfilingDeclaration(aggregate_id)
        for e in events:
            d.apply(e)
        return d
