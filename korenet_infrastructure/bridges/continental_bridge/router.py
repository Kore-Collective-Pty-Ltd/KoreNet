"""Continental Bridge API surface — read-only governed endpoints.

Mounted at /api/v1/bridge. All endpoints are read-only; bridge mutations
are KORS-gated and return 423-style rejection through KorsGateRequired.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Query

from .control_plane import ContinentalBridgeControlPlane, KorsGateRequired
from .registry import BridgeRegistry

logger = logging.getLogger("KoreNet.ContinentalBridge")

router = APIRouter(prefix="/api/v1/bridge", tags=["Continental Bridge"])

_registry = BridgeRegistry()
_control_plane = ContinentalBridgeControlPlane(_registry)


@router.get("/health")
def bridge_health():
    return _control_plane.health()


@router.get("/topology")
def bridge_topology():
    return _control_plane.topology()


@router.get("/regions")
def bridge_regions():
    return _control_plane.region_health()


@router.get("/regions/{region}")
def bridge_region(region: str):
    rows = _control_plane.region_health(region)
    if not rows:
        raise HTTPException(status_code=404, detail=f"region '{region}' not found")
    return rows[0]


@router.get("/countries")
def bridge_countries():
    out = {}
    for r in _registry.regions():
        for c in r.get("countries", []):
            out.setdefault(c, {"country": c, "region": r["region"],
                               "institutions": []})
    for b in _registry.banks():
        if b.get("country") in out:
            out[b["country"]]["institutions"].append(b.get("bankId"))
    return list(out.values())


@router.get("/banks")
def bridge_banks():
    return _registry.banks()


@router.get("/banks/{bank_id}")
def bridge_bank(bank_id: str):
    bank = _registry.bank(bank_id)
    if not bank:
        raise HTTPException(status_code=404, detail=f"bank '{bank_id}' not in catalog")
    return bank


@router.get("/nodes")
def bridge_nodes():
    return _control_plane.node_registry_state()


@router.get("/nodes/catalog")
def bridge_node_catalog():
    return _registry.nodes()


@router.get("/routes")
def bridge_routes():
    return _registry.routes()


@router.get("/routes/resolve")
def bridge_route_resolve(
    source: str = Query(...), destination: str = Query(...),
    capability: str = Query(None),
):
    return _control_plane.resolve_route(source, destination, capability)


@router.get("/connectors")
def bridge_connectors():
    return _registry.connectors()


@router.get("/registry")
def bridge_registry_summary():
    return _registry.summary()


@router.get("/gaps")
def bridge_gaps():
    return _registry.gap_analysis()


@router.get("/readiness")
def bridge_readiness():
    return _registry.readiness_matrix()


@router.post("/nodes/register")
def bridge_node_register(node: dict):
    """Gated — requires KORS envelope; always fails closed here."""
    try:
        _control_plane.register_node(node)
    except KorsGateRequired as e:
        raise HTTPException(status_code=423, detail=str(e))


@router.post("/routes/{route_id}/activate")
def bridge_route_activate(route_id: str):
    try:
        _control_plane.activate_route(route_id)
    except KorsGateRequired as e:
        raise HTTPException(status_code=423, detail=str(e))
