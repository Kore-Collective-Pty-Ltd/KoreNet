"""Driver management - drivers, licences, compliance, trips and safety scoring.

Cross-integrates with Fleet (assignments reference drivers) and HR (a driver may
link to an employee_id). Licence expiry and compliance status are derived live;
a safety score is computed from trip events (incidents, harsh-braking, distance).
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .core import EntityStore, module_health, numeric_insights, status_breakdown
from ..business_module_base import utc_now

router = APIRouter(prefix="/api/v1/drivers", tags=["Business Suite - Driver"])


def _driver_reducers() -> Dict[str, Any]:
    def created(state, eid, payload, _evt):
        state[eid] = payload

    def updated(state, eid, payload, _evt):
        if eid in state:
            state[eid].update(payload)

    def trip(state, eid, payload, _evt):
        if eid in state:
            d = state[eid]
            d["trips"] = int(d.get("trips", 0)) + 1
            d["distance_km"] = round(float(d.get("distance_km", 0)) + float(payload.get("distance_km", 0)), 2)
            d["incidents"] = int(d.get("incidents", 0)) + int(payload.get("incidents", 0))
            d["harsh_events"] = int(d.get("harsh_events", 0)) + int(payload.get("harsh_events", 0))
            d["updated_at"] = payload.get("at", utc_now())

    return {
        "DRIVER_CREATED": created,
        "DRIVER_UPDATED": updated,
        "DRIVER_TRIP_LOGGED": trip,
    }


_DRIVERS = EntityStore(
    "driver_driver", id_prefix="DRV", entity_key="driver_id",
    created_action="DRIVER_CREATED", updated_action="DRIVER_UPDATED",
    extra_reducers=_driver_reducers(),
)


class DriverCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=160)
    employee_id: Optional[str] = None
    licence_number: str = Field(..., min_length=2, max_length=64)
    licence_class: str = Field(default="C1", max_length=16)
    licence_expiry: str = Field(..., description="ISO date")
    phone: str = Field(default="", max_length=40)


class DriverUpdate(BaseModel):
    status: Optional[str] = Field(default=None, description="active|suspended|inactive")
    licence_expiry: Optional[str] = None
    phone: Optional[str] = None


class TripLog(BaseModel):
    distance_km: float = Field(..., gt=0)
    duration_min: float = Field(default=0.0, ge=0)
    incidents: int = Field(default=0, ge=0)
    harsh_events: int = Field(default=0, ge=0)
    origin: str = Field(default="", max_length=160)
    destination: str = Field(default="", max_length=160)


def _licence_valid(driver: Dict[str, Any]) -> bool:
    exp = driver.get("licence_expiry")
    if not exp:
        return False
    try:
        return datetime.fromisoformat(exp).date() >= datetime.now(timezone.utc).date()
    except Exception:
        try:
            return date.fromisoformat(exp[:10]) >= datetime.now(timezone.utc).date()
        except Exception:
            return False


def _safety_score(driver: Dict[str, Any]) -> float:
    """100 baseline, penalised per incident / harsh event per 1000km driven."""
    distance = max(float(driver.get("distance_km", 0)), 1.0)
    incidents = int(driver.get("incidents", 0))
    harsh = int(driver.get("harsh_events", 0))
    penalty = (incidents * 12 + harsh * 3) * (1000.0 / distance)
    return round(max(0.0, min(100.0, 100.0 - penalty)), 1)


def _annotate(driver: Dict[str, Any]) -> Dict[str, Any]:
    valid = _licence_valid(driver)
    return {
        **driver,
        "licence_valid": valid,
        "compliance": "compliant" if (valid and driver.get("status") == "active") else "non_compliant",
        "safety_score": _safety_score(driver),
    }


def get_driver_internal(driver_id: str) -> Dict[str, Any]:
    """Used by the Fleet module to validate assignments."""
    return _DRIVERS.get(driver_id)


@router.get("/health")
def driver_health() -> Dict[str, Any]:
    return module_health("driver_driver", "drivers", _DRIVERS.count())


@router.post("")
def create_driver(req: DriverCreate) -> Dict[str, Any]:
    if req.employee_id:
        try:
            from .hr_router import _EMPLOYEES

            _EMPLOYEES.get(req.employee_id)
        except HTTPException:
            raise HTTPException(status_code=422, detail=f"unknown employee_id: {req.employee_id}")
    data = req.model_dump()
    data.update({"status": "active", "trips": 0, "distance_km": 0.0,
                 "incidents": 0, "harsh_events": 0})
    return _annotate(_DRIVERS.create(data))


@router.get("")
def list_drivers(status: Optional[str] = Query(default=None),
                 compliance: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = [_annotate(d) for d in _DRIVERS.list(filters={"status": status})]
    if compliance:
        items = [d for d in items if d["compliance"] == compliance]
    return {"total": len(items), "drivers": items}


@router.get("/{driver_id}")
def get_driver(driver_id: str) -> Dict[str, Any]:
    return _annotate(_DRIVERS.get(driver_id))


@router.patch("/{driver_id}")
def update_driver(driver_id: str, req: DriverUpdate) -> Dict[str, Any]:
    _DRIVERS.update(driver_id, req.model_dump(exclude_none=True))
    return _annotate(_DRIVERS.get(driver_id))


@router.post("/{driver_id}/trips")
def log_trip(driver_id: str, req: TripLog) -> Dict[str, Any]:
    driver = _annotate(_DRIVERS.get(driver_id))
    if not driver["licence_valid"]:
        raise HTTPException(status_code=409, detail="driver licence expired - cannot log trip")
    if driver.get("status") != "active":
        raise HTTPException(status_code=409, detail="driver not active")
    payload = {**req.model_dump(), "at": utc_now()}
    _DRIVERS.emit("DRIVER_TRIP_LOGGED", driver_id, payload, seal=False, alert=req.incidents > 0)
    return _annotate(_DRIVERS.get(driver_id))


@router.get("/dashboard/summary")
def driver_dashboard() -> Dict[str, Any]:
    drivers = [_annotate(d) for d in _DRIVERS.list()]
    return {
        "drivers_total": len(drivers),
        "by_status": status_breakdown(drivers),
        "by_compliance": status_breakdown(drivers, "compliance"),
        "licences_expired": len([d for d in drivers if not d["licence_valid"]]),
        "total_trips": sum(int(d.get("trips", 0)) for d in drivers),
        "total_distance_km": round(sum(float(d.get("distance_km", 0)) for d in drivers), 2),
        "total_incidents": sum(int(d.get("incidents", 0)) for d in drivers),
        "safety_score_analytics": numeric_insights([d["safety_score"] for d in drivers]),
        "timestamp": utc_now(),
    }
