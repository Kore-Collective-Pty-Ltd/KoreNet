"""Delivery Intelligence engine: scores a shipment snapshot into a
LICK-signed report with PROPOSE-ONLY runbooks. Read-only; moves nothing."""

from __future__ import annotations

from decimal import Decimal
from typing import List

from .config import Settings
from .delivery import (
    aggregate,
    exception_views,
    score_shipments,
    shipment_views,
    snapshot_age_minutes,
)
from .models import (
    DeliveryReport,
    DeliverySnapshot,
    ShipmentScore,
    ShipmentStatus,
    ShipmentView,
)
from .runbooks import build_proposals
from .security import LickSigner


class DeliveryEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def score(self, snapshot: DeliverySnapshot) -> List[ShipmentScore]:
        return score_shipments(snapshot.shipments, self._settings)

    def analyze(self, snapshot: DeliverySnapshot, correlation_id: str) -> DeliveryReport:
        scored = self.score(snapshot)
        proposals = build_proposals(scored, self._settings, correlation_id)
        agg = aggregate(scored)

        degraded = sum(1 for s in scored if s.status == ShipmentStatus.DEGRADED)
        failing = sum(1 for s in scored if s.status == ShipmentStatus.FAILING)
        breaches = failing + sum(1 for s in scored if s.overdue)
        all_healthy = all(s.status == ShipmentStatus.HEALTHY for s in scored)

        age = snapshot_age_minutes(snapshot)
        snapshot_stale = (
            age is not None
            and age > Decimal(str(self._settings.max_snapshot_age_minutes))
        )

        report = DeliveryReport(
            correlationId=correlation_id,
            snapshotAgeMinutes=age,
            snapshotStale=snapshot_stale,
            shipmentCount=len(scored),
            deliveredCount=agg["deliveredCount"],
            inTransitCount=agg["inTransitCount"],
            failedCount=agg["failedCount"],
            onTimeRate=agg["onTimeRate"],
            avgTransitHours=agg["avgTransitHours"],
            overdueCount=agg["overdueCount"],
            allHealthy=all_healthy and not snapshot_stale,
            degradedCount=degraded,
            failingCount=failing,
            breachCount=breaches,
            shipments=scored,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report

    def shipments(self, snapshot: DeliverySnapshot) -> List[ShipmentView]:
        return shipment_views(snapshot, self._settings)

    def exceptions(self, snapshot: DeliverySnapshot) -> List[ShipmentView]:
        return exception_views(snapshot, self._settings)
