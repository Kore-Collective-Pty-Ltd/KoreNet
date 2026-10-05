"""Continental Bridge API surface — read-only governed endpoints.

Mounted at /api/v1/bridge. All endpoints are read-only; bridge mutations
are KORS-gated and return 423-style rejection through KorsGateRequired.
"""

from __future__ import annotations

import logging

from decimal import Decimal, InvalidOperation
from typing import Any, Dict

from fastapi import APIRouter, Body, HTTPException, Query

from .canonical import BridgeRoute
from .connector_sdk import NotConfiguredConnector, TEMPLATES, sdk_contract, template_conformance
from .control_plane import ContinentalBridgeControlPlane, KorsGateRequired
from .events import BridgeOutbox
from .live import ConnectorHealthMonitor, HeartbeatRegistry, discover, live_map
from .models import HealthState
from .policy_engine import RouteRequest, RoutingPolicyEngine
from .registry import BridgeRegistry

logger = logging.getLogger("KoreNet.ContinentalBridge")

router = APIRouter(prefix="/api/v1/bridge", tags=["Continental Bridge"])

_registry = BridgeRegistry()
_control_plane = ContinentalBridgeControlPlane(_registry)
_heartbeats = HeartbeatRegistry()
_outbox = BridgeOutbox()
_health_monitor = ConnectorHealthMonitor()
_policy = RoutingPolicyEngine()


def _institution_from_connector(cid: str) -> str:
    return cid.replace("_connector", "").replace("-connector", "").upper()


# Catalogued connectors with no credentialed adapter are represented honestly
# as NOT_CONFIGURED adapters; credentialed adapters replace them via
# register_adapter() at process start (configuration + adapter, §29).
_adapters: Dict[str, Any] = {
    c["connectorId"]: NotConfiguredConnector(c["connectorId"], _institution_from_connector(c["connectorId"]), config={})
    for c in _registry.connectors()
    if c.get("connectorId")
}


def register_adapter(adapter) -> None:
    _adapters[adapter.connector_id] = adapter


def _descriptors():
    return {cid: a.descriptor() for cid, a in _adapters.items()}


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
            out.setdefault(c, {"country": c, "region": r["region"], "institutions": []})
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
    source: str = Query(...),
    destination: str = Query(...),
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


# ---------------------------------------------------------------------------
# OMEGAFINAL Continental Bridge — policy routing, connector SDK, live state
# ---------------------------------------------------------------------------


@router.post("/routes/decide")
def bridge_route_decide(body: Dict[str, Any] = Body(...)):
    """Policy-based route decision. Decision-only — never submits."""
    try:
        req = RouteRequest.from_mapping(body)
        liquidity = {k: Decimal(str(v)) for k, v in (body.get("liquidity") or {}).items()}
    except (KeyError, InvalidOperation, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"invalid route request: {exc}")
    routes = [BridgeRoute.from_catalog(r) for r in _registry.routes()]
    decision = _policy.decide(req, routes, _descriptors(), liquidity)
    from .canonical import BridgeEvent

    ev = decision["event"]
    _outbox.enqueue(BridgeEvent(event_type=ev["event_type"], correlation_id=ev["correlation_id"], body=ev["body"],
                                event_id=ev["event_id"], occurred_at=ev["occurred_at"], idempotency_key=ev["idempotency_key"]))
    return decision


@router.get("/connectors/sdk")
def bridge_connector_sdk():
    return sdk_contract()


@router.get("/connectors/state")
def bridge_connector_state():
    out = []
    for cid, a in _adapters.items():
        d = a.descriptor()
        out.append({"connectorId": cid, "institutionId": d.institution_id, "template": d.template, "hosting": d.hosting.value,
                    "credentialsPresent": d.credentials_present, "health": d.health.state.value, "observedAt": d.health.observed_at,
                    "supportedVerbs": a.supported_verbs(), "circuit": a.breaker.state})
    counts: Dict[str, int] = {}
    for c in out:
        counts[c["health"]] = counts.get(c["health"], 0) + 1
    return {"configured": len(out), "byHealth": counts, "connectors": out}


@router.get("/connectors/{connector_id}/conformance")
def bridge_connector_conformance(connector_id: str, template: str = Query(...)):
    a = _adapters.get(connector_id)
    if a is None:
        raise HTTPException(status_code=404, detail=f"connector '{connector_id}' not registered")
    if template not in TEMPLATES:
        raise HTTPException(status_code=422, detail=f"unknown template '{template}'")
    return template_conformance(a, template)


@router.post("/connectors/probe")
def bridge_connector_probe():
    """Run health probes (read-only verb) and emit degraded/restored transitions."""
    results = []
    for cid, a in _adapters.items():
        h = a.probe()
        ev = _health_monitor.observe(cid, h)
        if ev:
            _outbox.enqueue(ev)
        results.append({"connectorId": cid, "health": h.state.value, "detail": h.detail})
    return {"probed": len(results), "results": results}


@router.post("/heartbeats")
def bridge_heartbeat(body: Dict[str, Any] = Body(...)):
    """Node / agent heartbeat (telemetry, not a state change)."""
    try:
        _heartbeats.beat(str(body["componentId"]), str(body["kind"]), status=str(body.get("status", "OK")),
                         hosting=str(body.get("hosting", "KORENET_HOSTED")), institution=body.get("institution"),
                         version=body.get("version"))
    except KeyError as exc:
        raise HTTPException(status_code=422, detail=f"missing {exc}")
    return {"componentId": body["componentId"], "health": _heartbeats.state(str(body["componentId"])).value}


@router.get("/discovery")
def bridge_discovery():
    return discover(_registry, _heartbeats)


@router.get("/map")
def bridge_live_map():
    return live_map(_registry, _descriptors(), _heartbeats)


@router.get("/policy-packs")
def bridge_policy_packs():
    return [{"packId": p.pack_id, "scope": p.scope, "source": p.source, "requiredComplianceStates": sorted(p.required_compliance_states),
             "requiresReporting": p.requires_reporting} for p in _policy.packs]


@router.get("/events")
def bridge_events():
    return _outbox.stats()


@router.get("/status")
def bridge_status():
    descs = _descriptors()
    healthy = sum(1 for d in descs.values() if d.health.state == HealthState.HEALTHY)
    return {
        "service": "continental-bridge",
        "version": "2.0.0",
        "connectors": {"configured": len(descs), "healthy": healthy,
                       "credentialed": sum(1 for d in descs.values() if d.credentials_present)},
        "routes": live_map(_registry, descs, _heartbeats)["routeLiveness"],
        "events": _outbox.stats(),
        "policyPacks": len(_policy.packs),
    }
