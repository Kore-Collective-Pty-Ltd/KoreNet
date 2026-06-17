"""Unified sovereign integration mesh for the KoreNet Business Suite.

This module is the bi-directional wiring backbone for the suite. It does two
jobs, both real and verifiable:

1. **Event mesh fan-out** (:class:`SovereignMesh`): every business event that
   passes through ``BusinessEventPublisher.publish()`` is fanned out, best-effort
   and never blocking the durable write, to every configured transport:

     * Azure Service Bus      (``EventBusConnector`` - the primary bus)
     * Azure Event Hub        (``EVENTHUB_CONNECTION_STRING`` + SDK, if present)
     * Azure Event Grid       (REST POST to ``EVENTGRID_TOPIC_ENDPOINT``)
     * Redis Streams          (``XADD`` via the suite cache, for replay)
     * Teams / Microsoft Graph (operational alerts via the bus alert topic)

   Each transport reports its own status so ``/api/v1/suite/integration`` shows
   exactly what is wired and what is unconfigured - no silent success.

2. **Ecosystem registry** (:data:`ECOSYSTEM`): a declarative, env-configurable
   catalogue of every sovereign-stack target the suite integrates with -
   settlement (FastPass), treaty authorization (Eternal Gateway), the LIFE
   orchestrator, PNR, Treasury, Settlement, Governance, Risk, Compliance,
   Standards, Monitoring, Validation, Copilot, Teams/Graph, Microsoft Entra
   identity, KoreOracle, and Sentinel. Each target carries a real base URL
   (env-overridable), a health path, a category, and the event categories it
   subscribes to, and can be actively health-probed.

Synchronous cross-integration helpers are also exposed:

  * :func:`eternal_gateway_authorized` - real cross-sovereign authorization
    check against Eternal Gateway's ``/api/v1/treaties/authorized``.
  * :func:`fastpass_submit` - submit a settlement to FastPass
    ``/api/v1/settlements/submit``.

Everything degrades gracefully when a target/SDK/connection string is absent
(reported as ``unconfigured``), per the suite's local-dev contract, while the
LIFE gate itself (see :mod:`life`) remains fail-closed in enforce mode.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
import uuid
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.BusinessSuite.Integration")

SUITE_SOURCE = "korenet-business-suite"


def _env(*names: str, default: str = "") -> str:
    for name in names:
        val = os.environ.get(name)
        if val:
            return val.strip()
    return default


# --- Ecosystem integration registry -----------------------------------------
# Each entry: key, name, category, base URL (resolved from env at call time),
# health path, and the event categories it observes on the mesh. Base URLs
# default to in-cluster service DNS so they are correct on AKS and overridable
# anywhere via env.
def _registry_spec() -> List[Dict[str, Any]]:
    return [
        {
            "key": "fastpass", "name": "FastPass Settlement Transit",
            "category": "settlement",
            "base_url": _env("FASTPASS_URL", default="http://fastpass:8080"),
            "health": "/health", "subscribes": ["settlement", "payment", "neobank"],
        },
        {
            "key": "eternal_gateway", "name": "Eternal Gateway Treaty Registry",
            "category": "gateway",
            "base_url": _env("ETERNAL_GATEWAY_URL", default="http://eternal-gateway:8080"),
            "health": "/health", "subscribes": ["settlement", "treaty", "governance"],
        },
        {
            "key": "life_orchestrator", "name": "LIFE Orchestrator",
            "category": "orchestrator",
            "base_url": _env("LIFE_ORCHESTRATOR_URL", default="http://life-orchestrator:8080"),
            "health": "/health", "subscribes": ["*"],
        },
        {
            "key": "pnr", "name": "PNR Go-Live Gate",
            "category": "governance",
            "base_url": _env("PNR_PREFLIGHT_URL", default="https://pnr.korenet.cloud"),
            "health": "/api/v1/pnr/go-live/status", "subscribes": ["governance"],
        },
        {
            "key": "treasury", "name": "Treasury",
            "category": "treasury",
            "base_url": _env("TREASURY_URL", default="http://treasury:8080"),
            "health": "/health", "subscribes": ["settlement", "neobank", "finance", "accounting"],
        },
        {
            "key": "settlement", "name": "Settlement Engine",
            "category": "settlement",
            "base_url": _env("SETTLEMENT_URL", default="http://settlement:8080"),
            "health": "/health", "subscribes": ["settlement", "payment", "neobank"],
        },
        {
            "key": "governance", "name": "Governance",
            "category": "governance",
            "base_url": _env("GOVERNANCE_URL", default="http://governance:8080"),
            "health": "/health", "subscribes": ["*"],
        },
        {
            "key": "risk", "name": "Risk Engine",
            "category": "risk",
            "base_url": _env("RISK_URL", default="http://risk:8080"),
            "health": "/health", "subscribes": ["*"],
        },
        {
            "key": "compliance", "name": "Compliance",
            "category": "compliance",
            "base_url": _env("COMPLIANCE_URL", default="http://compliance:8080"),
            "health": "/health", "subscribes": ["*"],
        },
        {
            "key": "standards", "name": "Standards Authority",
            "category": "standards",
            "base_url": _env("STANDARDS_URL", default="http://standards:8080"),
            "health": "/health", "subscribes": ["governance", "compliance"],
        },
        {
            "key": "monitoring", "name": "Monitoring",
            "category": "monitoring",
            "base_url": _env("MONITORING_URL", default="http://monitoring:8080"),
            "health": "/health", "subscribes": ["*"],
        },
        {
            "key": "validation", "name": "Validation Service",
            "category": "validation",
            "base_url": _env("VALIDATION_URL", default="http://validation:8080"),
            "health": "/health", "subscribes": ["*"],
        },
        {
            "key": "copilot", "name": "Copilot",
            "category": "ai",
            "base_url": _env("COPILOT_URL", default="http://copilot:8080"),
            "health": "/health", "subscribes": ["alert"],
        },
        {
            "key": "teams", "name": "Microsoft Teams / Graph",
            "category": "messaging",
            "base_url": _env("GRAPH_BASE_URL", default="https://graph.microsoft.com"),
            "health": "/v1.0/$metadata", "subscribes": ["alert"],
        },
        {
            "key": "entra", "name": "Microsoft Entra ID (Workload Identity)",
            "category": "identity",
            "base_url": _env("ENTRA_AUTHORITY", "AZURE_AUTHORITY_HOST",
                             default="https://login.microsoftonline.com"),
            "health": "/common/v2.0/.well-known/openid-configuration",
            "subscribes": ["identity"],
        },
        {
            "key": "koreoracle", "name": "KoreOracle (Omega Ultra)",
            "category": "oracle",
            "base_url": _env("KORE_ORACLE_URL", default="https://koreoracle.korenet.cloud"),
            "health": "/health", "subscribes": ["finance", "accounting", "settlement"],
        },
        {
            "key": "sentinel", "name": "Sentinel",
            "category": "security",
            "base_url": _env("SENTINEL_URL", default="http://sentinel:8080"),
            "health": "/health", "subscribes": ["*"],
        },
        {
            "key": "gbcc", "name": "GBCC Authority",
            "category": "control_plane",
            "base_url": _env("GBCC_URL", default="https://api.korenet.cloud/api/gbcc"),
            "health": "/health", "subscribes": ["gbcc", "control_plane", "arming"],
        },
        {
            "key": "gba", "name": "Global Banking Automaton",
            "category": "control_plane",
            "base_url": _env("GBA_URL", default="https://api.korenet.cloud"),
            "health": "/health", "subscribes": ["rail", "connector", "topology"],
        },
        {
            "key": "kors", "name": "KORS Go-Live",
            "category": "control_plane",
            "base_url": _env("KORS_URL", default="https://pnr.korenet.cloud"),
            "health": "/health", "subscribes": ["enforcement", "governance"],
        },
        {
            "key": "koreops", "name": "KoreOps",
            "category": "control_plane",
            "base_url": _env("KOREOPS_URL", default="https://koreops.korenet.cloud"),
            "health": "/health", "subscribes": ["operations", "treasury"],
        },
        {
            "key": "korenation", "name": "KoreNation",
            "category": "control_plane",
            "base_url": _env("KORENATION_URL", default="https://api.korenet.cloud"),
            "health": "/health", "subscribes": ["registry", "sovereign"],
        },
        {
            "key": "fabric", "name": "Microsoft Fabric MCP Gateway",
            "category": "control_plane",
            "base_url": _env("FABRIC_PROXY_URL", default="https://mcp-fabric-proxy.korenet.cloud"),
            "health": "/health", "subscribes": ["artifact", "fabric"],
        },
        {
            "key": "microsoft_fabric", "name": "Microsoft Fabric Integration",
            "category": "control_plane",
            "base_url": _env("MICROSOFT_FABRIC_URL", default="https://fabric.korenet.cloud"),
            "health": "/health", "subscribes": ["artifact", "fabric", "lakehouse"],
        },
        {
            "key": "fabric_data", "name": "Fabric Data gRPC",
            "category": "control_plane",
            "base_url": _env("FABRIC_DATA_URL", default="https://fabric.data.korenet.cloud"),
            "health": "/health", "subscribes": ["ledger", "fabric", "grpc"],
        },
        {
            "key": "signalr", "name": "SignalR Real-Time Integration",
            "category": "control_plane",
            "base_url": _env("SIGNALR_URL", default="https://signalr.korenet.cloud"),
            "health": "/health", "subscribes": ["broadcast", "realtime", "teams"],
        },
        {
            "key": "grpc_mesh", "name": "Sovereign gRPC Transport Mesh",
            "category": "control_plane",
            "base_url": _env("GRPC_MESH_URL", default="https://teams-grpc.korenet.cloud"),
            "health": "/health", "subscribes": ["grpc", "middleware", "control_plane"],
        },
        {
            "key": "fleet", "name": "Copilot Agent Fleet",
            "category": "control_plane",
            "base_url": _env("FLEET_URL", default="https://api.korenet.cloud/api/v1/fleet"),
            "health": "/governance/agents", "subscribes": ["agent", "fleet", "bot"],
        },
        {
            "key": "institution_mesh", "name": "Institution Mesh",
            "category": "integration",
            "base_url": _env("INSTITUTION_MESH_URL", default="https://api.korenet.cloud/api/v1/institution-mesh"),
            "health": "/health", "subscribes": ["institution", "bpm", "registry"],
        },
        {
            "key": "infinity_mesh", "name": "Global Infinity Mesh",
            "category": "control_plane",
            "base_url": _env("INFINITY_MESH_URL", default="https://api.korenet.cloud"),
            "health": "/api/v1/infinity-mesh/health", "subscribes": ["infinity", "mesh", "topology"],
        },
        {
            "key": "infinity_vortex", "name": "Infinity Vortex Core",
            "category": "control_plane",
            "base_url": _env("INFINITY_VORTEX_URL", default="https://api.korenet.cloud"),
            "health": "/api/v1/infinity-vortex/health", "subscribes": ["infinity", "vortex", "settlement"],
        },
        {
            "key": "global_mesh", "name": "GlobalMesh Coordination",
            "category": "control_plane",
            "base_url": _env("GLOBAL_MESH_URL", default="https://globalmesh.korenet.cloud"),
            "health": "/health", "subscribes": ["mesh", "topology", "broadcast"],
        },
        {
            "key": "quantum_satellite_mesh", "name": "Quantum Satellite Mesh",
            "category": "control_plane",
            "base_url": _env("QUANTUM_SATELLITE_URL", default="https://korequantum.korenet.cloud"),
            "health": "/health", "subscribes": ["quantum", "satellite", "agent", "security"],
        },
        {
            "key": "royal_vaults", "name": "Royal Dragon Vaults",
            "category": "control_plane",
            "base_url": _env("ROYAL_VAULTS_URL", default="https://api.korenet.cloud"),
            "health": "/api/v1/sovereign-vaults/health", "subscribes": ["vault", "royal", "treasury"],
        },
        {
            "key": "corporate_vaults", "name": "Corporate Vault Tier",
            "category": "control_plane",
            "base_url": _env("CORPORATE_VAULTS_URL", default="https://api.korenet.cloud"),
            "health": "/api/v1/sovereign-vaults/health", "subscribes": ["vault", "corporate", "settlement"],
        },
        {
            "key": "sovereign_vaults", "name": "Sovereign Treasury Vaults",
            "category": "control_plane",
            "base_url": _env("SOVEREIGN_VAULTS_URL", default="https://api.korenet.cloud"),
            "health": "/api/v1/sovereign-vaults/health", "subscribes": ["vault", "sovereign", "treasury"],
        },
        {
            "key": "sovereign_wiring", "name": "Sovereign Wiring Stack",
            "category": "integration",
            "base_url": _env("SOVEREIGN_WIRING_URL", default="https://api.korenet.cloud"),
            "health": "/api/v1/sovereign-wiring/status", "subscribes": ["topology", "treasury", "ledger", "vault"],
        },
        {
            "key": "mcp_korenet", "name": "MCP KoreNet Server",
            "category": "control_plane",
            "base_url": _env("MCP_KORENET_URL", default="https://mcp-korenet.korenet.cloud"),
            "health": "/health", "subscribes": ["mcp", "fleet", "topology"],
        },
        {
            "key": "mcp_eventbus", "name": "MCP EventBus Server",
            "category": "control_plane",
            "base_url": _env("MCP_EVENTBUS_URL", default="https://mcp-eventbus.korenet.cloud"),
            "health": "/health", "subscribes": ["eventbus", "mcp", "teams"],
        },
        {
            "key": "mcp_graph", "name": "MCP Microsoft Graph Server",
            "category": "control_plane",
            "base_url": _env("MCP_GRAPH_URL", default="https://mcp-graph.korenet.cloud"),
            "health": "/health", "subscribes": ["graph", "teams", "mcp"],
        },
        {
            "key": "mcp_control_plane", "name": "MCP Control Plane Server",
            "category": "control_plane",
            "base_url": _env("MCP_CONTROL_PLANE_URL", default="https://mcp-control-plane.korenet.cloud"),
            "health": "/health", "subscribes": ["control_plane", "mcp", "fleet"],
        },
        {
            "key": "mcp_settlement", "name": "MCP Settlement Server",
            "category": "control_plane",
            "base_url": _env("MCP_SETTLEMENT_URL", default="https://mcp-settlement.korenet.cloud"),
            "health": "/health", "subscribes": ["settlement", "mcp"],
        },
        {
            "key": "mcp_payments", "name": "MCP Payments Server",
            "category": "control_plane",
            "base_url": _env("MCP_PAYMENTS_URL", default="https://mcp-payments.korenet.cloud"),
            "health": "/health", "subscribes": ["payment", "mcp"],
        },
        {
            "key": "mcp_ull", "name": "MCP ULL Server",
            "category": "control_plane",
            "base_url": _env("MCP_ULL_URL", default="https://ull-mcp.korenet.cloud"),
            "health": "/health", "subscribes": ["ull", "ledger", "mcp"],
        },
        {
            "key": "mcp_runbook", "name": "MCP Runbook Executor",
            "category": "control_plane",
            "base_url": _env("MCP_RUNBOOK_URL", default="https://mcp-runbook-executor.korenet.cloud"),
            "health": "/health", "subscribes": ["runbook", "mcp", "ops"],
        },
    ]


ECOSYSTEM: List[Dict[str, Any]] = _registry_spec()


def registry() -> List[Dict[str, Any]]:
    """Return the current ecosystem registry (env re-resolved each call)."""
    out: List[Dict[str, Any]] = []
    for spec in _registry_spec():
        base = spec["base_url"]
        out.append({
            "key": spec["key"],
            "name": spec["name"],
            "category": spec["category"],
            "baseUrl": base,
            "health": spec["health"],
            "subscribes": spec["subscribes"],
            "configured": bool(base),
        })
    return out


def _probe_one(base_url: str, health: str, timeout: float = 3.0) -> Dict[str, Any]:
    url = base_url.rstrip("/") + health
    started = time.time()
    try:
        req = urllib.request.Request(url, method="GET", headers={"Accept": "*/*"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ms = round((time.time() - started) * 1000, 1)
            return {"reachable": True, "status": resp.status, "latencyMs": ms}
    except urllib.error.HTTPError as exc:
        ms = round((time.time() - started) * 1000, 1)
        # A 401/403/404 still proves the host is reachable.
        return {"reachable": True, "status": exc.code, "latencyMs": ms,
                "note": "endpoint responded with non-2xx"}
    except Exception as exc:  # noqa: BLE001
        ms = round((time.time() - started) * 1000, 1)
        return {"reachable": False, "status": None, "latencyMs": ms,
                "error": str(exc)[:160]}


def probe_registry(timeout: float = 3.0) -> List[Dict[str, Any]]:
    """Actively health-probe every registered target (best-effort)."""
    results: List[Dict[str, Any]] = []
    for entry in registry():
        probe = _probe_one(entry["baseUrl"], entry["health"], timeout=timeout)
        results.append({**entry, **probe})
    return results


# --- Event mesh transports ---------------------------------------------------
class SovereignMesh:
    """Best-effort, non-blocking fan-out of business events to all transports."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._eventhub_producer: Any = None
        self._eventhub_failed = False
        self.published = 0

    # -- individual transports (each returns a short status string) -----------
    def _to_service_bus(self, topic: str, envelope: Dict[str, Any]) -> str:
        try:
            from .core import _get_eventbus

            eb = _get_eventbus()
            if eb is None:
                return "unconfigured"
            result = eb.publish(topic, envelope)
            return (result or {}).get("status", "sent")
        except Exception as exc:  # noqa: BLE001
            logger.debug("mesh service_bus failed: %s", exc)
            return "error"

    def _to_event_hub(self, envelope: Dict[str, Any]) -> str:
        cs = _env("EVENTHUB_CONNECTION_STRING", "EVENT_HUB_CONNECTION_STRING")
        if not cs:
            return "unconfigured"
        if self._eventhub_failed:
            return "unavailable"
        try:
            if self._eventhub_producer is None:
                with self._lock:
                    if self._eventhub_producer is None and not self._eventhub_failed:
                        from azure.eventhub import EventHubProducerClient

                        name = _env("EVENTHUB_NAME", default="korenet-business")
                        self._eventhub_producer = \
                            EventHubProducerClient.from_connection_string(cs, eventhub_name=name)
            if self._eventhub_producer is None:
                return "unavailable"
            from azure.eventhub import EventData

            batch = self._eventhub_producer.create_batch()
            batch.add(EventData(json.dumps(envelope, default=str)))
            self._eventhub_producer.send_batch(batch)
            return "sent"
        except Exception as exc:  # noqa: BLE001
            self._eventhub_failed = True
            logger.info("mesh event_hub unavailable: %s", exc)
            return "unavailable"

    def _to_event_grid(self, envelope: Dict[str, Any]) -> str:
        endpoint = _env("EVENTGRID_TOPIC_ENDPOINT")
        key = _env("EVENTGRID_TOPIC_KEY", "EVENTGRID_ACCESS_KEY")
        if not endpoint or not key:
            return "unconfigured"
        try:
            event = [{
                "id": uuid.uuid4().hex,
                "eventType": f"KoreNet.BusinessSuite.{envelope.get('action', 'event')}",
                "subject": f"business-suite/{envelope.get('module', 'unknown')}",
                "eventTime": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "dataVersion": "1.0",
                "data": envelope,
            }]
            body = json.dumps(event, default=str).encode("utf-8")
            req = urllib.request.Request(
                endpoint, data=body, method="POST",
                headers={"Content-Type": "application/json", "aeg-sas-key": key},
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                return "sent" if resp.status in (200, 202) else f"http-{resp.status}"
        except Exception as exc:  # noqa: BLE001
            logger.debug("mesh event_grid failed: %s", exc)
            return "error"

    def _to_redis_stream(self, envelope: Dict[str, Any]) -> str:
        try:
            from .core import get_cache

            stream = _env("BUSINESS_SUITE_STREAM", default="bizsuite:events")
            ok = get_cache().stream_add(stream, envelope)
            return "sent" if ok else "unconfigured"
        except Exception as exc:  # noqa: BLE001
            logger.debug("mesh redis_stream failed: %s", exc)
            return "error"

    # -- public API -----------------------------------------------------------
    def publish_event(
        self,
        topic: str,
        envelope: Dict[str, Any],
        *,
        alert: bool = False,
    ) -> Dict[str, str]:
        """Fan out a single event to all transports. Never raises."""
        status = {
            "service_bus": self._to_service_bus(topic, envelope),
            "event_hub": self._to_event_hub(envelope),
            "event_grid": self._to_event_grid(envelope),
            "redis_stream": self._to_redis_stream(envelope),
        }
        if alert:
            alert_topic = _env("BUSINESS_SUITE_ALERT_TOPIC", default=topic)
            status["teams_graph"] = self._to_service_bus(
                alert_topic, {**envelope, "alert": True})
        self.published += 1
        return status

    def health(self, probe: bool = False, timeout: float = 3.0) -> Dict[str, Any]:
        transports = {
            "service_bus": "configured" if _env("SERVICEBUS_CONNECTION_STRING",
                                                 "AZURE_SERVICEBUS_CONNECTION_STRING")
            else "unconfigured",
            "event_hub": "configured" if _env("EVENTHUB_CONNECTION_STRING",
                                               "EVENT_HUB_CONNECTION_STRING")
            else "unconfigured",
            "event_grid": "configured" if (_env("EVENTGRID_TOPIC_ENDPOINT")
                                           and _env("EVENTGRID_TOPIC_KEY", "EVENTGRID_ACCESS_KEY"))
            else "unconfigured",
            "redis_stream": "configured" if _env("REDIS_URL", "REDIS_CONNECTION_STRING",
                                                  "AZURE_REDIS_CONNECTION_STRING")
            else "unconfigured",
        }
        targets = probe_registry(timeout=timeout) if probe else registry()
        configured = sum(1 for t in targets if t.get("configured"))
        result = {
            "rule": "KoreNet=LIFE",
            "transports": transports,
            "eventsPublished": self.published,
            "targetCount": len(targets),
            "targetsConfigured": configured,
            "targets": targets,
        }
        if probe:
            result["targetsReachable"] = sum(1 for t in targets if t.get("reachable"))
        return result


_mesh: Optional[SovereignMesh] = None
_mesh_lock = threading.Lock()


def get_mesh() -> SovereignMesh:
    global _mesh
    if _mesh is None:
        with _mesh_lock:
            if _mesh is None:
                _mesh = SovereignMesh()
    return _mesh


# --- Synchronous cross-integration helpers -----------------------------------
def _target_base(key: str) -> Optional[str]:
    for entry in _registry_spec():
        if entry["key"] == key:
            return entry["base_url"].rstrip("/") if entry["base_url"] else None
    return None


def eternal_gateway_authorized(
    sovereign_a: str,
    sovereign_b: str,
    scope: str,
    *,
    correlation_id: Optional[str] = None,
    timeout: float = 5.0,
) -> Dict[str, Any]:
    """Real cross-sovereign authorization check against Eternal Gateway.

    Calls ``GET /api/v1/treaties/authorized``. Returns a structured result; when
    the gateway is unreachable the result is ``{"authorized": False,
    "reachable": False}`` so callers fail closed rather than assume authorization.
    """
    base = _target_base("eternal_gateway")
    cid = correlation_id or f"eg-{uuid.uuid4().hex[:16]}"
    if not base:
        return {"authorized": False, "reachable": False, "reason": "unconfigured",
                "correlationId": cid}
    qs = urllib.parse.urlencode({
        "sovereignA": sovereign_a, "sovereignB": sovereign_b, "scope": scope})
    url = f"{base}/api/v1/treaties/authorized?{qs}"
    try:
        req = urllib.request.Request(
            url, method="GET",
            headers={"Accept": "application/json", "X-Correlation-Id": cid})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode())
        authorized = bool(body.get("authorized", body.get("Authorized", False)))
        return {"authorized": authorized, "reachable": True,
                "detail": body, "correlationId": cid}
    except Exception as exc:  # noqa: BLE001
        logger.info("eternal_gateway authorize failed: %s", exc)
        return {"authorized": False, "reachable": False,
                "reason": str(exc)[:160], "correlationId": cid}


def fastpass_submit(
    settlement: Dict[str, Any],
    *,
    correlation_id: Optional[str] = None,
    timeout: float = 8.0,
) -> Dict[str, Any]:
    """Submit a settlement to FastPass ``POST /api/v1/settlements/submit``.

    Best-effort: when FastPass is unreachable the caller receives
    ``{"accepted": False, "reachable": False}`` and must not treat the
    settlement as transited.
    """
    base = _target_base("fastpass")
    cid = correlation_id or f"fp-{uuid.uuid4().hex[:16]}"
    if not base:
        return {"accepted": False, "reachable": False, "reason": "unconfigured",
                "correlationId": cid}
    url = f"{base}/api/v1/settlements/submit"
    try:
        body = json.dumps({**settlement, "correlationId": cid}, default=str).encode("utf-8")
        req = urllib.request.Request(
            url, data=body, method="POST",
            headers={"Content-Type": "application/json",
                     "Accept": "application/json", "X-Correlation-Id": cid})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode()) if resp.length != 0 else {}
            return {"accepted": resp.status in (200, 201, 202), "reachable": True,
                    "status": resp.status, "detail": payload, "correlationId": cid}
    except Exception as exc:  # noqa: BLE001
        logger.info("fastpass submit failed: %s", exc)
        return {"accepted": False, "reachable": False,
                "reason": str(exc)[:160], "correlationId": cid}


# urllib.parse is used by eternal_gateway_authorized; import after definitions
# to keep the module import order obvious.
import urllib.parse  # noqa: E402
