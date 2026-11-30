"""Deterministic delivery scoring (the domain module).

Pure, side-effect-free functions computing per-shipment transit time, on-time
status, overdue / at-risk flags and a per-shipment HEALTHY / DEGRADED /
FAILING status combined into an exact ``Decimal`` score and rationale. No I/O,
no signing, no events.

Honesty rules:
- A shipment with no transit timestamps is scored on lifecycle status alone;
  ``slaAssessable`` is False and no on-time claim is made.
- ``IN_TRANSIT`` is HEALTHY while within the transit window, DEGRADED once its
  observed age exceeds ``max_transit_hours`` (overdue).
- Terminal failure states (FAILED, LOST, CANCELLED, EXCEPTION, RETURNED) are
  FAILING.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import List, Optional, Tuple

from .config import Settings
from .models import (
    DeliverySnapshot,
    Shipment,
    ShipmentScore,
    ShipmentStatus,
    ShipmentView,
)

_ZERO = Decimal("0")
_ONE = Decimal("1")
_TWO_DP = Decimal("0.01")
_FOUR_DP = Decimal("0.0001")

# Terminal failure lifecycle states (upper-cased comparison).
_FAILED_STATES = {"FAILED", "FAILURE", "LOST", "CANCELLED", "CANCELED", "EXCEPTION", "RETURNED"}

# Deterministic per-status base scores.
_SCORE_DELIVERED_ONTIME = Decimal("1.00")
_SCORE_DELIVERED_LATE = Decimal("0.60")
_SCORE_IN_TRANSIT_OK = Decimal("0.90")
_SCORE_IN_TRANSIT_AT_RISK = Decimal("0.75")
_SCORE_IN_TRANSIT_OVERDUE = Decimal("0.50")
_SCORE_FAILED = Decimal("0.10")

_STATUS_ORDER = {
    ShipmentStatus.FAILING: 0,
    ShipmentStatus.DEGRADED: 1,
    ShipmentStatus.HEALTHY: 2,
}


def _clamp(value: Decimal, low: Decimal = _ZERO, high: Decimal = _ONE) -> Decimal:
    if value < low:
        return low
    if value > high:
        return high
    return value


def rate(numerator: int, denominator: int) -> Decimal:
    """Exact ratio quantized to 4dp. denominator <= 0 -> 0."""
    if denominator <= 0:
        return _ZERO
    return (Decimal(numerator) / Decimal(denominator)).quantize(
        _FOUR_DP, rounding=ROUND_HALF_UP
    )


def _hours(delta_seconds: float) -> Decimal:
    return (Decimal(str(delta_seconds)) / Decimal(3600)).quantize(
        _FOUR_DP, rounding=ROUND_HALF_UP
    )


def _aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def lane_key(shipment: Shipment) -> str:
    return f"{shipment.service}:{shipment.namespace}:{shipment.carrier}:{shipment.destination}"


def transit_hours(shipment: Shipment, now: Optional[datetime] = None) -> Optional[Decimal]:
    """Elapsed hours. Delivered -> shippedAt..deliveredAt; in-transit ->
    shippedAt..now. None when the required timestamps are absent."""
    shipped = _aware(shipment.shipped_at)
    if shipped is None:
        return None
    state = shipment.status.upper()
    if state == "DELIVERED":
        delivered = _aware(shipment.delivered_at)
        if delivered is None:
            return None
        if delivered < shipped:
            return None
        return _hours((delivered - shipped).total_seconds())
    if state == "IN_TRANSIT":
        end = _aware(now) or datetime.now(timezone.utc)
        if end < shipped:
            return None
        return _hours((end - shipped).total_seconds())
    return None


def score_shipment(
    shipment: Shipment,
    settings: Settings,
    now: Optional[datetime] = None,
) -> ShipmentScore:
    """Score one shipment deterministically."""
    state = (shipment.status or "").upper()
    key = lane_key(shipment)
    max_transit = shipment.max_transit_hours or settings.max_transit_hours
    warn_at = max_transit * settings.transit_warn_ratio
    hours = transit_hours(shipment, now)
    assessable = hours is not None

    # ---- Terminal failure -------------------------------------------------
    if state in _FAILED_STATES:
        return ShipmentScore(
            shipmentId=shipment.shipment_id,
            service=shipment.service,
            namespace=shipment.namespace,
            carrier=shipment.carrier,
            destination=shipment.destination,
            laneKey=key,
            shipmentStatus=shipment.status,
            status=ShipmentStatus.FAILING,
            transitHours=hours,
            slaAssessable=assessable,
            onTime=None,
            overdue=False,
            atRisk=False,
            maxTransitHours=max_transit,
            score=_SCORE_FAILED,
            rationale=f"shipment in terminal state {shipment.status}",
        )

    # ---- Delivered ---------------------------------------------------------
    if state == "DELIVERED":
        if assessable and hours is not None:
            late = hours > max_transit
            return ShipmentScore(
                shipmentId=shipment.shipment_id,
                service=shipment.service,
                namespace=shipment.namespace,
                carrier=shipment.carrier,
                destination=shipment.destination,
                laneKey=key,
                shipmentStatus=shipment.status,
                status=ShipmentStatus.DEGRADED if late else ShipmentStatus.HEALTHY,
                transitHours=hours,
                slaAssessable=True,
                onTime=not late,
                overdue=False,
                atRisk=False,
                maxTransitHours=max_transit,
                score=_SCORE_DELIVERED_LATE if late else _SCORE_DELIVERED_ONTIME,
                rationale=(
                    f"delivered in {hours}h over SLA {max_transit}h"
                    if late
                    else f"delivered in {hours}h within SLA {max_transit}h"
                ),
            )
        return ShipmentScore(
            shipmentId=shipment.shipment_id,
            service=shipment.service,
            namespace=shipment.namespace,
            carrier=shipment.carrier,
            destination=shipment.destination,
            laneKey=key,
            shipmentStatus=shipment.status,
            status=ShipmentStatus.HEALTHY,
            transitHours=None,
            slaAssessable=False,
            onTime=None,
            overdue=False,
            atRisk=False,
            maxTransitHours=max_transit,
            score=_SCORE_DELIVERED_ONTIME,
            rationale="delivered; transit telemetry unavailable, SLA not assessable",
        )

    # ---- In transit ---------------------------------------------------------
    if state == "IN_TRANSIT":
        if assessable and hours is not None:
            overdue = hours > max_transit
            at_risk = (not overdue) and hours >= warn_at
            if overdue:
                status, score = ShipmentStatus.DEGRADED, _SCORE_IN_TRANSIT_OVERDUE
                rationale = f"in transit {hours}h over SLA {max_transit}h"
            elif at_risk:
                status, score = ShipmentStatus.HEALTHY, _SCORE_IN_TRANSIT_AT_RISK
                rationale = f"in transit {hours}h approaching SLA {max_transit}h"
            else:
                status, score = ShipmentStatus.HEALTHY, _SCORE_IN_TRANSIT_OK
                rationale = f"in transit {hours}h within SLA {max_transit}h"
            return ShipmentScore(
                shipmentId=shipment.shipment_id,
                service=shipment.service,
                namespace=shipment.namespace,
                carrier=shipment.carrier,
                destination=shipment.destination,
                laneKey=key,
                shipmentStatus=shipment.status,
                status=status,
                transitHours=hours,
                slaAssessable=True,
                onTime=None,
                overdue=overdue,
                atRisk=at_risk,
                maxTransitHours=max_transit,
                score=score,
                rationale=rationale,
            )
        return ShipmentScore(
            shipmentId=shipment.shipment_id,
            service=shipment.service,
            namespace=shipment.namespace,
            carrier=shipment.carrier,
            destination=shipment.destination,
            laneKey=key,
            shipmentStatus=shipment.status,
            status=ShipmentStatus.HEALTHY,
            transitHours=None,
            slaAssessable=False,
            onTime=None,
            overdue=False,
            atRisk=False,
            maxTransitHours=max_transit,
            score=_SCORE_IN_TRANSIT_OK,
            rationale="in transit; departure telemetry unavailable, SLA not assessable",
        )

    # ---- Unknown state -------------------------------------------------------
    return ShipmentScore(
        shipmentId=shipment.shipment_id,
        service=shipment.service,
        namespace=shipment.namespace,
        carrier=shipment.carrier,
        destination=shipment.destination,
        laneKey=key,
        shipmentStatus=shipment.status,
        status=ShipmentStatus.DEGRADED,
        transitHours=hours,
        slaAssessable=assessable,
        onTime=None,
        overdue=False,
        atRisk=False,
        maxTransitHours=max_transit,
        score=_SCORE_IN_TRANSIT_AT_RISK,
        rationale=f"unrecognised shipment state {shipment.status!r}",
    )


def score_shipments(
    shipments: List[Shipment],
    settings: Settings,
    now: Optional[datetime] = None,
) -> List[ShipmentScore]:
    """Score all shipments, worst status first then lowest score."""
    scored = [score_shipment(s, settings, now) for s in shipments]
    scored.sort(key=lambda s: (_STATUS_ORDER[s.status], s.score, s.shipment_id))
    return scored


def shipment_views(
    snapshot: DeliverySnapshot, settings: Settings
) -> List[ShipmentView]:
    """Flat per-shipment view rows (all shipments)."""
    views: List[ShipmentView] = []
    for s in snapshot.shipments:
        scored = score_shipment(s, settings)
        views.append(
            ShipmentView(
                shipmentId=s.shipment_id,
                service=s.service,
                namespace=s.namespace,
                carrier=s.carrier,
                destination=s.destination,
                laneKey=scored.lane_key,
                shipmentStatus=s.status,
                status=scored.status,
                transitHours=scored.transit_hours,
                onTime=scored.on_time,
                overdue=scored.overdue,
                atRisk=scored.at_risk,
                eventCount=len(s.events),
            )
        )
    return views


def exception_views(
    snapshot: DeliverySnapshot, settings: Settings
) -> List[ShipmentView]:
    """Only shipments needing attention: FAILING, DEGRADED, overdue or at-risk."""
    return [
        v
        for v in shipment_views(snapshot, settings)
        if v.status != ShipmentStatus.HEALTHY or v.overdue or v.at_risk
    ]


def snapshot_age_minutes(
    snapshot: DeliverySnapshot, now: Optional[datetime] = None
) -> Optional[Decimal]:
    captured = _aware(snapshot.captured_at)
    if captured is None:
        return None
    end = _aware(now) or datetime.now(timezone.utc)
    if end < captured:
        return _ZERO
    return Decimal(str((end - captured).total_seconds() / 60)).quantize(
        _FOUR_DP, rounding=ROUND_HALF_UP
    )


def aggregate(scored: List[ShipmentScore]) -> dict:
    """Report-level counters derived from scored shipments."""
    delivered = [s for s in scored if s.shipment_status.upper() == "DELIVERED"]
    in_transit = [s for s in scored if s.shipment_status.upper() == "IN_TRANSIT"]
    failed = [s for s in scored if s.status == ShipmentStatus.FAILING]
    assessable = [s for s in delivered if s.sla_assessable]
    on_time = [s for s in assessable if s.on_time is True]
    transit_vals = [
        s.transit_hours for s in scored if s.transit_hours is not None
    ]
    avg_transit = (
        (sum(transit_vals) / Decimal(len(transit_vals))).quantize(
            _FOUR_DP, rounding=ROUND_HALF_UP
        )
        if transit_vals
        else None
    )
    return {
        "deliveredCount": len(delivered),
        "inTransitCount": len(in_transit),
        "failedCount": len(failed),
        "onTimeRate": rate(len(on_time), len(assessable)) if assessable else None,
        "avgTransitHours": avg_transit,
        "overdueCount": sum(1 for s in scored if s.overdue),
    }
