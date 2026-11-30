"""Optional GraphQL surface (Strawberry). Read-only: exposes the delivery
report for a supplied snapshot. Decimals are serialized as Float / string."""

from __future__ import annotations

from typing import List, Optional

import strawberry
from strawberry.scalars import JSON

from .config import get_settings
from .engine import DeliveryEngine
from .models import DeliverySnapshot
from .security import LickSigner, new_correlation_id


@strawberry.type
class RunbookProposalType:
    runbook_id: str
    target: str
    rationale: str
    expected_outcome: str
    confirmation_phrase: str
    execution_tool: str
    correlation_id: str


@strawberry.type
class ShipmentScoreType:
    shipment_id: str
    service: str
    namespace: str
    carrier: str
    destination: str
    lane_key: str
    shipment_status: str
    status: str
    transit_hours: Optional[float]
    sla_assessable: bool
    on_time: Optional[bool]
    overdue: bool
    at_risk: bool
    max_transit_hours: float
    score: float
    rationale: str


@strawberry.type
class DeliveryReportType:
    correlation_id: str
    generated_at: str
    snapshot_age_minutes: Optional[float]
    snapshot_stale: bool
    shipment_count: int
    delivered_count: int
    in_transit_count: int
    failed_count: int
    on_time_rate: Optional[float]
    avg_transit_hours: Optional[float]
    overdue_count: int
    all_healthy: bool
    degraded_count: int
    failing_count: int
    breach_count: int
    shipments: List[ShipmentScoreType]
    proposals: List[RunbookProposalType]


def _f(value) -> Optional[float]:
    return None if value is None else float(value)


def _build_report(snapshot_json: Optional[JSON]) -> DeliveryReportType:
    settings = get_settings()
    engine = DeliveryEngine(settings, LickSigner(settings))
    payload = snapshot_json or {}
    snapshot = DeliverySnapshot.model_validate(payload)
    report = engine.analyze(snapshot, new_correlation_id())
    return DeliveryReportType(
        correlation_id=report.correlation_id,
        generated_at=report.generated_at.isoformat(),
        snapshot_age_minutes=_f(report.snapshot_age_minutes),
        snapshot_stale=report.snapshot_stale,
        shipment_count=report.shipment_count,
        delivered_count=report.delivered_count,
        in_transit_count=report.in_transit_count,
        failed_count=report.failed_count,
        on_time_rate=_f(report.on_time_rate),
        avg_transit_hours=_f(report.avg_transit_hours),
        overdue_count=report.overdue_count,
        all_healthy=report.all_healthy,
        degraded_count=report.degraded_count,
        failing_count=report.failing_count,
        breach_count=report.breach_count,
        shipments=[
            ShipmentScoreType(
                shipment_id=s.shipment_id,
                service=s.service,
                namespace=s.namespace,
                carrier=s.carrier,
                destination=s.destination,
                lane_key=s.lane_key,
                shipment_status=s.shipment_status,
                status=s.status.value,
                transit_hours=_f(s.transit_hours),
                sla_assessable=s.sla_assessable,
                on_time=s.on_time,
                overdue=s.overdue,
                at_risk=s.at_risk,
                max_transit_hours=float(s.max_transit_hours),
                score=float(s.score),
                rationale=s.rationale,
            )
            for s in report.shipments
        ],
        proposals=[
            RunbookProposalType(
                runbook_id=p.runbook_id,
                target=p.target,
                rationale=p.rationale,
                expected_outcome=p.expected_outcome,
                confirmation_phrase=p.confirmation_phrase,
                execution_tool=p.execution_tool,
                correlation_id=p.correlation_id,
            )
            for p in report.proposals
        ],
    )


@strawberry.type
class Query:
    @strawberry.field
    def delivery_report(self, snapshot: Optional[JSON] = None) -> DeliveryReportType:
        return _build_report(snapshot)


schema = strawberry.Schema(query=Query)
