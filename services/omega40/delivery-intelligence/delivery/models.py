"""Pydantic models for the Delivery Intelligence service.

Inputs describe shipments in flight — an id, owning service/namespace,
carrier, destination, lifecycle status and optional transit timestamps plus a
free-form event trail. Outputs are deterministic, LICK-signable scores. All
rate / ratio / hour values are exact ``Decimal`` and serialized as strings
across the API.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
class ShipmentEvent(_Base):
    """A single lifecycle event on a shipment (kind + optional detail/time)."""

    kind: str = ""
    detail: str = ""
    at: Optional[datetime] = None


class Shipment(_Base):
    """A single shipment moving through the delivery pipeline."""

    shipment_id: str = Field(alias="shipmentId")
    service: str = ""
    namespace: str = ""
    status: str = "IN_TRANSIT"  # DELIVERED | IN_TRANSIT | FAILED | ...
    destination: str = ""
    carrier: str = ""

    # Optional transit telemetry. When present they drive on-time scoring;
    # when absent the shipment is scored on status alone (honest, not assumed).
    shipped_at: Optional[datetime] = Field(default=None, alias="shippedAt")
    delivered_at: Optional[datetime] = Field(default=None, alias="deliveredAt")

    # Optional per-shipment SLA override (hours).
    max_transit_hours: Optional[Decimal] = Field(
        default=None, alias="maxTransitHours"
    )

    events: List[ShipmentEvent] = Field(default_factory=list)


class DeliverySnapshot(_Base):
    shipments: List[Shipment] = Field(default_factory=list)
    captured_at: Optional[datetime] = Field(default=None, alias="capturedAt")


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------
class ShipmentStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILING = "FAILING"


class ShipmentScore(_Base):
    shipment_id: str = Field(alias="shipmentId")
    service: str
    namespace: str
    carrier: str
    destination: str
    lane_key: str = Field(alias="laneKey")

    shipment_status: str = Field(alias="shipmentStatus")
    status: ShipmentStatus

    transit_hours: Optional[Decimal] = Field(default=None, alias="transitHours")
    sla_assessable: bool = Field(alias="slaAssessable")
    on_time: Optional[bool] = Field(default=None, alias="onTime")
    overdue: bool = False
    at_risk: bool = Field(default=False, alias="atRisk")

    max_transit_hours: Decimal = Field(alias="maxTransitHours")
    score: Decimal
    rationale: str


class ShipmentView(_Base):
    shipment_id: str = Field(alias="shipmentId")
    service: str
    namespace: str
    carrier: str
    destination: str
    lane_key: str = Field(alias="laneKey")
    shipment_status: str = Field(alias="shipmentStatus")
    status: ShipmentStatus
    transit_hours: Optional[Decimal] = Field(default=None, alias="transitHours")
    on_time: Optional[bool] = Field(default=None, alias="onTime")
    overdue: bool = False
    at_risk: bool = Field(default=False, alias="atRisk")
    event_count: int = Field(alias="eventCount")


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class DeliveryReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), alias="generatedAt"
    )
    snapshot_age_minutes: Optional[Decimal] = Field(
        default=None, alias="snapshotAgeMinutes"
    )
    snapshot_stale: bool = Field(default=False, alias="snapshotStale")
    shipment_count: int = Field(alias="shipmentCount")
    delivered_count: int = Field(alias="deliveredCount")
    in_transit_count: int = Field(alias="inTransitCount")
    failed_count: int = Field(alias="failedCount")
    on_time_rate: Optional[Decimal] = Field(default=None, alias="onTimeRate")
    avg_transit_hours: Optional[Decimal] = Field(
        default=None, alias="avgTransitHours"
    )
    overdue_count: int = Field(alias="overdueCount")
    all_healthy: bool = Field(alias="allHealthy")
    degraded_count: int = Field(alias="degradedCount")
    failing_count: int = Field(alias="failingCount")
    breach_count: int = Field(alias="breachCount")
    shipments: List[ShipmentScore] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[dict] = Field(default=None, alias="lickSignature")
