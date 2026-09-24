"""Domain models for the Autonomous Incident Commander.

Inputs are fleet signals (errors, health reports, settlement intelligence).
Outputs are deduplicated incidents with severity, timeline, recommended
commander role, drafted comms, gated remediation proposals, escalation targets,
and post-incident reviews.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class Category(str, Enum):
    PAYMENT = "PAYMENT"
    SETTLEMENT = "SETTLEMENT"
    COMPLIANCE = "COMPLIANCE"
    INFRASTRUCTURE = "INFRASTRUCTURE"
    VAULT = "VAULT"
    SECURITY = "SECURITY"
    UNKNOWN = "UNKNOWN"


class RawSeverity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class SevLevel(str, Enum):
    SEV1 = "SEV1"  # critical, customer/settlement-impacting, all-hands
    SEV2 = "SEV2"  # major degradation
    SEV3 = "SEV3"  # minor / partial
    SEV4 = "SEV4"  # informational / low


class IncidentState(str, Enum):
    DETECTED = "DETECTED"
    TRIAGED = "TRIAGED"
    MITIGATING = "MITIGATING"
    MONITORING = "MONITORING"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class IncidentSignal(_Base):
    signal_id: str = Field(alias="signalId")
    source: str
    category: Category = Category.UNKNOWN
    severity: RawSeverity = RawSeverity.MEDIUM
    service: Optional[str] = None
    correlation_id: Optional[str] = Field(default=None, alias="correlationId")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    message: str = ""
    value_at_risk: Decimal = Field(default=Decimal("0"), alias="valueAtRisk")
    recommended_runbooks: List[Dict[str, Any]] = Field(
        default_factory=list, alias="recommendedRunbooks"
    )
    data: Dict[str, Any] = Field(default_factory=dict)


class SignalBatch(_Base):
    signals: List[IncidentSignal] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class IncidentEvent(_Base):
    ts: datetime
    kind: str  # SIGNAL / STATE_CHANGE / PROPOSAL / ESCALATION / COMMS
    detail: str
    source: Optional[str] = None


class EscalationTarget(_Base):
    role: str
    channel: str
    reason: str
    severity: SevLevel


class Comms(_Base):
    sitrep: str
    status_line: str = Field(alias="statusLine")
    stakeholders: List[str] = Field(default_factory=list)


class Incident(_Base):
    incident_id: str = Field(alias="incidentId")
    title: str
    state: IncidentState = IncidentState.DETECTED
    severity: SevLevel
    category: Category
    affected_services: List[str] = Field(default_factory=list, alias="affectedServices")
    commander_role: str = Field(alias="commanderRole")
    opened_at: datetime = Field(alias="openedAt")
    updated_at: datetime = Field(alias="updatedAt")
    correlation_ids: List[str] = Field(default_factory=list, alias="correlationIds")
    signal_ids: List[str] = Field(default_factory=list, alias="signalIds")
    signal_count: int = Field(default=0, alias="signalCount")
    value_at_risk: Decimal = Field(default=Decimal("0"), alias="valueAtRisk")
    timeline: List[IncidentEvent] = Field(default_factory=list)
    proposed_runbooks: List[Dict[str, Any]] = Field(
        default_factory=list, alias="proposedRunbooks"
    )
    escalations: List[EscalationTarget] = Field(default_factory=list)
    comms: Optional[Comms] = None
    root_cause_summary: str = Field(default="", alias="rootCauseSummary")


class IncidentReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    incidents: List[Incident] = Field(default_factory=list)
    open_count: int = Field(default=0, alias="openCount")
    sev1_count: int = Field(default=0, alias="sev1Count")
    total_value_at_risk: Decimal = Field(
        default=Decimal("0"), alias="totalValueAtRisk"
    )
    reviews: List["PostIncidentReview"] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )


class PostIncidentReview(_Base):
    incident_id: str = Field(alias="incidentId")
    title: str
    severity: SevLevel
    category: Category
    summary: str
    timeline: List[IncidentEvent] = Field(default_factory=list)
    contributing_factors: List[str] = Field(
        default_factory=list, alias="contributingFactors"
    )
    corrective_actions: List[str] = Field(
        default_factory=list, alias="correctiveActions"
    )
    detection_to_triage_seconds: Optional[float] = Field(
        default=None, alias="detectionToTriageSeconds"
    )
    signal_count: int = Field(default=0, alias="signalCount")
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )


# Resolve the forward reference from IncidentReport.reviews now that
# PostIncidentReview is defined.
IncidentReport.model_rebuild()
