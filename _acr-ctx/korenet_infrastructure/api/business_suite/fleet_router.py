"""Fleet management - vehicles, maintenance, telemetry, driver assignments.

Cross-integrates with the Driver module: an assignment links a vehicle to a
driver and is validated against both registries. Telemetry pings feed live
utilisation + odometer projections. Maintenance due is derived from service
intervals vs odometer. All mutations are sealed, event-sourced and fanned out.
"""

from __future__ import annotations

import ipaddress as _ipaddress
import uuid as _uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from .core import EntityStore, module_health, numeric_insights, status_breakdown
from ..business_module_base import utc_now

router = APIRouter(prefix="/api/v1/fleet", tags=["Business Suite - Fleet"])

# --- Zero-trust ingress gate (nginx auth_request subrequest) ---------------
# Restores /api/v1/fleet/zero-trust/validate, the auth-url that zero-trust
# ingresses (omega777, korechain-besu, korenet-rpc, ...) call before proxying.
# Faithful to Common.Fabric/Security/ZeroTrustMiddleware.ValidateRequestAsync:
# allow the in-cluster sovereign-gate probe (header injected by the ingress
# auth-snippet) or trusted-CIDR forwarded IPs; deny otherwise. A non-2xx here
# makes nginx auth_request return 500 to the caller, so the gate must answer.
#
# The gate MUST stay on its own router mounted WITHOUT the platform auth
# dependency: it is the auth check itself, so requiring auth to reach it
# deadlocks every gated host (nginx auth_request gets 401 -> client 500).
zero_trust_router = APIRouter(tags=["Zero-Trust Gate"])

_ZT_TRUSTED_CIDRS = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8")


def _zt_ip_trusted(ip: Optional[str]) -> bool:
    if not ip:
        return False
    try:
        addr = _ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(addr in _ipaddress.ip_network(cidr) for cidr in _ZT_TRUSTED_CIDRS)


@zero_trust_router.get("/api/v1/fleet/zero-trust/validate", include_in_schema=False)
async def zero_trust_validate(request: Request, response: Response) -> Dict[str, Any]:
    probe = (request.headers.get("X-Zero-Trust-Probe") or "").lower()
    correlation = request.headers.get("X-Correlation-Id") or str(_uuid.uuid4())
    forwarded = (
        request.headers.get("X-Real-IP")
        or (request.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
        or (request.client.host if request.client else None)
    )
    if probe == "sovereign-gate" or _zt_ip_trusted(forwarded):
        response.headers["X-Correlation-Id"] = correlation
        response.headers["X-Zero-Trust-RequestId"] = str(_uuid.uuid4())
        response.headers["X-LICK-Validated"] = "true"
        return {"status": "allow", "gate": "zero-trust", "correlationId": correlation}
    raise HTTPException(status_code=403, detail="zero-trust: request denied")


def _vehicle_reducers() -> Dict[str, Any]:
    def created(state, eid, payload, _evt):
        state[eid] = payload

    def updated(state, eid, payload, _evt):
        if eid in state:
            state[eid].update(payload)

    def telemetry(state, eid, payload, _evt):
        if eid in state:
            state[eid]["odometer_km"] = float(payload.get("odometer_km", state[eid].get("odometer_km", 0)))
            state[eid]["fuel_level_pct"] = payload.get("fuel_level_pct", state[eid].get("fuel_level_pct"))
            state[eid]["last_lat"] = payload.get("lat")
            state[eid]["last_lon"] = payload.get("lon")
            state[eid]["last_ping_at"] = payload.get("at", utc_now())
            state[eid]["updated_at"] = payload.get("at", utc_now())

    return {
        "VEHICLE_CREATED": created,
        "VEHICLE_UPDATED": updated,
        "VEHICLE_TELEMETRY": telemetry,
    }


_VEHICLES = EntityStore(
    "fleet_vehicle", id_prefix="VEH", entity_key="vehicle_id",
    created_action="VEHICLE_CREATED", updated_action="VEHICLE_UPDATED",
    extra_reducers=_vehicle_reducers(),
)
_MAINTENANCE = EntityStore(
    "fleet_maintenance", id_prefix="MNT", entity_key="maintenance_id",
    created_action="MAINTENANCE_LOGGED", updated_action="MAINTENANCE_UPDATED",
)
_ASSIGNMENTS = EntityStore(
    "fleet_assignment", id_prefix="ASN", entity_key="assignment_id",
    created_action="ASSIGNMENT_CREATED", updated_action="ASSIGNMENT_ENDED",
)


class VehicleCreate(BaseModel):
    registration: str = Field(..., min_length=2, max_length=32)
    make: str = Field(..., min_length=1, max_length=80)
    model: str = Field(..., min_length=1, max_length=80)
    year: int = Field(..., ge=1950, le=2100)
    vehicle_type: str = Field(default="van", description="van|truck|car|bike|bus")
    odometer_km: float = Field(default=0.0, ge=0)
    service_interval_km: float = Field(default=15000.0, gt=0)


class VehicleUpdate(BaseModel):
    status: Optional[str] = Field(default=None, description="active|in_service|retired|maintenance")
    odometer_km: Optional[float] = Field(default=None, ge=0)
    service_interval_km: Optional[float] = Field(default=None, gt=0)


class Telemetry(BaseModel):
    odometer_km: float = Field(..., ge=0)
    fuel_level_pct: Optional[float] = Field(default=None, ge=0, le=100)
    lat: Optional[float] = None
    lon: Optional[float] = None


class MaintenanceLog(BaseModel):
    vehicle_id: str
    kind: str = Field(default="service", description="service|repair|inspection|tyres")
    description: str = Field(..., min_length=2, max_length=1000)
    cost: float = Field(default=0.0, ge=0)
    currency: str = Field(default="ZAR", max_length=8)
    odometer_km: float = Field(default=0.0, ge=0)


class AssignmentCreate(BaseModel):
    vehicle_id: str
    driver_id: str
    purpose: str = Field(default="", max_length=200)


def _maint_due(vehicle: Dict[str, Any]) -> bool:
    interval = float(vehicle.get("service_interval_km", 0) or 0)
    odo = float(vehicle.get("odometer_km", 0) or 0)
    last = float(vehicle.get("last_service_km", 0) or 0)
    return interval > 0 and (odo - last) >= interval


@router.get("/health")
def fleet_health() -> Dict[str, Any]:
    return module_health("fleet_vehicle", "fleet", _VEHICLES.count())


# ?? Vehicles ????????????????????????????????????????????????????????????????????
@router.post("/vehicles")
def create_vehicle(req: VehicleCreate) -> Dict[str, Any]:
    data = req.model_dump()
    data.update({"status": "active", "last_service_km": 0.0})
    return _VEHICLES.create(data)


@router.get("/vehicles")
def list_vehicles(status: Optional[str] = Query(default=None),
                  vehicle_type: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _VEHICLES.list(filters={"status": status, "vehicle_type": vehicle_type})
    for v in items:
        v["maintenance_due"] = _maint_due(v)
    return {"total": len(items), "vehicles": items}


@router.get("/vehicles/{vehicle_id}")
def get_vehicle(vehicle_id: str) -> Dict[str, Any]:
    v = _VEHICLES.get(vehicle_id)
    v["maintenance_due"] = _maint_due(v)
    return v


@router.patch("/vehicles/{vehicle_id}")
def update_vehicle(vehicle_id: str, req: VehicleUpdate) -> Dict[str, Any]:
    return _VEHICLES.update(vehicle_id, req.model_dump(exclude_none=True))


@router.post("/vehicles/{vehicle_id}/telemetry")
def push_telemetry(vehicle_id: str, req: Telemetry) -> Dict[str, Any]:
    _VEHICLES.get(vehicle_id)
    payload = {**req.model_dump(exclude_none=True), "at": utc_now()}
    _VEHICLES.emit("VEHICLE_TELEMETRY", vehicle_id, payload, seal=False)
    return get_vehicle(vehicle_id)


# ?? Maintenance ??????????????????????????????????????????????????????????????????
@router.post("/maintenance")
def log_maintenance(req: MaintenanceLog) -> Dict[str, Any]:
    _VEHICLES.get(req.vehicle_id)
    data = req.model_dump()
    data["status"] = "logged"
    record = _MAINTENANCE.create(data, alert=req.kind == "repair")
    if req.kind == "service" and req.odometer_km > 0:
        _VEHICLES.update(req.vehicle_id, {"last_service_km": req.odometer_km, "status": "active"})
    return record


@router.get("/maintenance")
def list_maintenance(vehicle_id: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _MAINTENANCE.list(filters={"vehicle_id": vehicle_id})
    return {"total": len(items), "maintenance": items}


# ?? Assignments (cross-module: fleet ? driver) ?????????????????????????????????
@router.post("/assignments")
def create_assignment(req: AssignmentCreate) -> Dict[str, Any]:
    _VEHICLES.get(req.vehicle_id)
    # Cross-validate against the Driver registry.
    from .driver_router import get_driver_internal

    get_driver_internal(req.driver_id)
    active = [a for a in _ASSIGNMENTS.list(filters={"vehicle_id": req.vehicle_id})
              if a.get("status") == "active"]
    if active:
        raise HTTPException(status_code=409, detail="vehicle already has an active assignment")
    data = req.model_dump()
    data.update({"status": "active", "started_at": utc_now()})
    rec = _ASSIGNMENTS.create(data, alert=True)
    _VEHICLES.update(req.vehicle_id, {"status": "in_service"})
    return rec


@router.get("/assignments")
def list_assignments(status: Optional[str] = Query(default=None),
                     driver_id: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _ASSIGNMENTS.list(filters={"status": status, "driver_id": driver_id})
    return {"total": len(items), "assignments": items}


@router.post("/assignments/{assignment_id}/end")
def end_assignment(assignment_id: str) -> Dict[str, Any]:
    assignment = _ASSIGNMENTS.get(assignment_id)
    rec = _ASSIGNMENTS.update(assignment_id, {"status": "ended", "ended_at": utc_now()})
    _VEHICLES.update(assignment["vehicle_id"], {"status": "active"})
    return rec


@router.get("/dashboard")
def fleet_dashboard() -> Dict[str, Any]:
    vehicles = _VEHICLES.list()
    for v in vehicles:
        v["maintenance_due"] = _maint_due(v)
    maintenance = _MAINTENANCE.list()
    return {
        "vehicles_total": len(vehicles),
        "by_status": status_breakdown(vehicles),
        "by_type": status_breakdown(vehicles, "vehicle_type"),
        "maintenance_due": len([v for v in vehicles if v.get("maintenance_due")]),
        "active_assignments": len([a for a in _ASSIGNMENTS.list() if a.get("status") == "active"]),
        "odometer_analytics": numeric_insights([float(v.get("odometer_km", 0)) for v in vehicles]),
        "maintenance_spend": round(sum(float(m.get("cost", 0)) for m in maintenance), 2),
        "timestamp": utc_now(),
    }
