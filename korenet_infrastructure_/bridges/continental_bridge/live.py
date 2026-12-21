"""Continental Bridge live state: node discovery + heartbeat (§32), connector
health transitions (§13 bridge.connector.*), and the live topology map (§31).

Freshness is the rule: a node or connector is HEALTHY only with a heartbeat /
probe inside the freshness window. Catalog snapshots (k8s readiness captured
at catalog generation time) are reported as ``catalogHealth`` and never
promoted to live health.
"""

from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional

from .canonical import BridgeConnector, BridgeEvent, BridgeHealth, BridgeRoute, RouteLiveness, _iso, _parse, route_liveness
from .models import HealthState
from .registry import BridgeRegistry

NODE_KINDS = ("SUPERNODE", "EDGE_NODE", "BANK_NODE", "AGENT_NODE", "SETTLEMENT_NODE", "VALIDATOR_NODE", "CORE_NODE",
              "CENTRAL_BANK_NODE", "TREASURY_NODE", "OBSERVABILITY_NODE")
AGENT_KINDS = ("BANK_AGENT", "EDGE_AGENT", "LEDGER_WATCHER", "BRIDGE_ADAPTER", "SETTLEMENT_ADAPTER")


class HeartbeatRegistry:
    """Heartbeats reported by nodes/agents (pushed over Service Bus or HTTP)."""

    def __init__(self, healthy_within_s: int = 120, offline_after_s: int = 600):
        self._lock = threading.Lock()
        self._beats: Dict[str, Dict[str, Any]] = {}
        self.healthy_within_s = healthy_within_s
        self.offline_after_s = offline_after_s

    def beat(self, component_id: str, kind: str, *, status: str = "OK", hosting: str = "KORENET_HOSTED",
             institution: Optional[str] = None, version: Optional[str] = None, at: Optional[str] = None) -> None:
        with self._lock:
            self._beats[component_id] = {"componentId": component_id, "kind": kind, "status": status.upper(),
                                         "hosting": hosting, "institution": institution, "version": version,
                                         "lastHeartbeat": at or _iso()}

    def state(self, component_id: str, now: Optional[datetime] = None) -> HealthState:
        b = self._beats.get(component_id)
        if not b:
            return HealthState.UNKNOWN
        ts = _parse(b["lastHeartbeat"])
        age = ((now or datetime.now(timezone.utc)) - ts).total_seconds() if ts else None
        if age is None:
            return HealthState.UNKNOWN
        if age > self.offline_after_s:
            return HealthState.OFFLINE
        if age > self.healthy_within_s or b["status"] not in ("OK", "HEALTHY"):
            return HealthState.DEGRADED
        return HealthState.HEALTHY

    def all(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(b) for b in self._beats.values()]


class ConnectorHealthMonitor:
    """Emits bridge.connector.degraded / .restored on transitions only."""

    def __init__(self):
        self._last: Dict[str, HealthState] = {}

    def observe(self, connector_id: str, health: BridgeHealth) -> Optional[BridgeEvent]:
        prev = self._last.get(connector_id)
        self._last[connector_id] = health.state
        bad = (HealthState.DEGRADED, HealthState.OFFLINE)
        if health.state in bad and prev not in bad:
            name = "bridge.connector.degraded"
        elif health.state == HealthState.HEALTHY and prev in bad:
            name = "bridge.connector.restored"
        else:
            return None
        return BridgeEvent(event_type=name, correlation_id=connector_id,
                           body={"connectorId": connector_id, "previous": prev.value if prev else None, "current": health.state.value,
                                 "observedAt": health.observed_at, "detail": health.detail},
                           idempotency_key=f"{connector_id}|{health.state.value}|{health.observed_at}")


def discover(registry: BridgeRegistry, heartbeats: HeartbeatRegistry) -> Dict[str, Any]:
    """§32 inventory: catalogued nodes/agents merged with live heartbeats."""
    inventory: Dict[str, Dict[str, Any]] = {}
    for n in registry.nodes():
        nid = n.get("nodeId")
        inventory[nid] = {
            "componentId": nid,
            "kind": n.get("nodeType", "CORE_NODE"),
            "hosting": n.get("hosting", "KORENET_HOSTED"),
            "catalogHealth": n.get("health", "UNKNOWN"),
            "health": heartbeats.state(nid).value,
            "lastHeartbeat": None,
            "source": "CATALOG",
        }
    for a in registry.agents():
        aid = a.get("agentId") or a.get("name")
        if aid:
            inventory[aid] = {"componentId": aid, "kind": a.get("agentType", "BANK_AGENT"), "hosting": a.get("hosting", "KORENET_HOSTED"),
                              "catalogHealth": a.get("health", "UNKNOWN"), "health": heartbeats.state(aid).value,
                              "lastHeartbeat": None, "source": "CATALOG"}
    for b in heartbeats.all():
        cur = inventory.setdefault(b["componentId"], {"componentId": b["componentId"], "kind": b["kind"], "catalogHealth": None, "source": "HEARTBEAT"})
        cur.update({"hosting": b["hosting"], "health": heartbeats.state(b["componentId"]).value, "lastHeartbeat": b["lastHeartbeat"],
                    "version": b.get("version"), "institution": b.get("institution")})
    counts: Dict[str, Dict[str, int]] = {}
    for c in inventory.values():
        counts.setdefault(c["kind"], {}).setdefault(c["health"], 0)
        counts[c["kind"]][c["health"]] += 1
    return {"components": list(inventory.values()), "counts": counts,
            "rule": "HEALTHY requires a heartbeat inside the freshness window; catalogHealth is a snapshot, not liveness."}


def live_map(registry: BridgeRegistry, connectors: Mapping[str, BridgeConnector], heartbeats: HeartbeatRegistry,
             incidents: Iterable[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    """§31 topology: countries → institutions → nodes → routes with liveness."""
    routes = [BridgeRoute.from_catalog(r) for r in registry.routes()]
    route_rows = []
    by_state: Dict[str, int] = {}
    for r in routes:
        live = route_liveness(r, connectors.get(r.connector_id or ""))
        by_state[live.value] = by_state.get(live.value, 0) + 1
        route_rows.append({"routeId": r.route_id, "source": r.source, "destination": r.destination, "currencies": r.currencies,
                           "configuredStatus": r.configured_status, "connectorId": r.connector_id, "liveness": live.value})
    inst = []
    for b in registry.banks():
        bid = b.get("bankId")
        conns = [c for c in connectors.values() if c.institution_id.upper() == str(bid).upper()]
        inst.append({"institutionId": bid, "name": b.get("bankName"), "type": b.get("type"), "country": b.get("country"),
                     "connectors": [{"connectorId": c.connector_id, "health": c.health.state.value, "credentialsPresent": c.credentials_present,
                                     "hosting": c.hosting.value} for c in conns],
                     "connectivity": "LIVE" if any(c.health.state == HealthState.HEALTHY and c.credentials_present for c in conns) else "NOT_LIVE"})
    disc = discover(registry, heartbeats)
    return {
        "generatedAt": _iso(),
        "regions": registry.regions(),
        "institutions": inst,
        "routes": route_rows,
        "routeLiveness": by_state,
        "nodes": disc["counts"],
        "incidents": list(incidents),
        "degradedRoutes": [r for r in route_rows if r["liveness"] in (RouteLiveness.DEGRADED.value, RouteLiveness.OFFLINE.value)],
        "rule": "A route is LIVE only with live configuration, credentials present and a fresh connector health probe.",
    }
