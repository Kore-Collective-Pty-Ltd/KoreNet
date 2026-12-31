"""
NEXUS Hub — central integration catalog, dependency graph, and audit control plane.

The hub is the integration surface of the NEXUS Quantum Sovereign Mesh Fabric.
It does three things and only three things:

1. builds a catalog from the canonical Option-3 fleet inventory plus the mesh
   fan-out planes and explicitly registered integrations;
2. evaluates connectivity/interoperability as a dependency graph (the Python
   counterpart of OmegaNexus);
3. anchors integration registrations and operational integration events into
   the tamper-evident NEXUS audit chain.

It never executes payment, settlement, ledger, vault, or bank instructions.
Health is probed only when explicitly requested; an unprobed integration is
reported as cataloged/unknown, never as healthy.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from .benjii_mesh_fanout import PLANES, MeshFanout
from .nexus_fabric import NexusFabric

logger = logging.getLogger("KoreNet.NexusHub")

SOURCE = "nexus-hub"
INFRA_TOPIC = "korenet-infrastructure-errors"
_INVENTORY_ENV = "NEXUS_HUB_INVENTORY_PATH"
_DEFAULT_INVENTORY = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "fleet"
    / "service-inventory.option3.yaml"
)
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,96}$")
_FORBIDDEN_EVENT_KEYS = {
    "accountnumber",
    "beneficiaryaccount",
    "cardnumber",
    "creditcard",
    "customername",
    "customernumber",
    "iban",
    "password",
    "privatekey",
    "secret",
}

# Product names are different architectural roles, not new service identities.
# Preserve the existing deployed routes, ACL, audit chain and configuration.
_ARCHITECTURE_ALIASES = {
    "korenexus": "nexus-hub",
    "kore-nexus": "nexus-hub",
    "nexus": "nexus-hub",
    "nexus-hub": "nexus-hub",
    "nexushub": "nexus-hub",
    "nexusfabric": "nexus-fabric",
    "nexus-fabric": "nexus-fabric",
}
_ASSURANCE_PROFILE_NAMES = {"quantum-nexus-totality", "quantumnexustotality"}
_PROTECTED_NEXUS_IDS = set(_ARCHITECTURE_ALIASES) | _ASSURANCE_PROFILE_NAMES

# Reference only existing catalogue keys or located source modules. A source
# module is not a catalogue registration, runtime endpoint or entitlement.
_ARCHITECTURE_BINDINGS = (
    ("routing", "korerouter", None),
    ("certificate-operations", "koremesh", None),
    ("market-observation", "koreoracle", None),
    ("telemetry", "korepulse", None),
    ("values", "korevalues", None),
    ("identity", "koreid", None),
    ("chain", "korechain", None),
    ("vaults", "vaults", None),
    ("payments", "payments", None),
    ("settlement", "atomic-settlement", None),
    ("next", "korenext", None),
    ("orchestration", "koreorchestrator", "KoreOrchestrator.Module/Program.cs"),
    ("quantum-security", "korequantum", "KoreQuantum.Module/Program.cs"),
    ("omega777", "omega777", None),
    (
        "omega111",
        "omega111",
        "korenet_infrastructure/orchestration/omega111_sentinel_supreme.py",
    ),
    ("fabric-write-gate", "mcp-fabric-proxy", None),
    ("azure-sql-read", "mcp-sql", None),
    ("gateway", "sovereign-gateway", None),
    ("agent-federation", "benjii-twin-federation", None),
    ("memory", "memory-mesh", None),
    ("knowledge", "knowledge-graph", None),
    ("audit-transport", "nexus-fabric", None),
    ("integration-registry", "nexus-hub", None),
    ("capability-graph", "omega-nexus", None),
)


def _architecture_name(value: str) -> str:
    return value.strip().lower().replace(" ", "-")


def _canonical_integration_id(value: str) -> str:
    return _ARCHITECTURE_ALIASES.get(_architecture_name(value), value)


def _protected_nexus_id(value: str) -> bool:
    return _architecture_name(value) in _PROTECTED_NEXUS_IDS


ProbeTransport = Callable[[str, float], Dict[str, Any]]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _probe_transport(url: str, timeout: float) -> Dict[str, Any]:
    req = urllib.request.Request(
        url, method="GET", headers={"Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(
            req, timeout=timeout
        ) as resp:  # nosec B310 - catalogued svc URLs
            body = resp.read(4096).decode("utf-8", errors="replace")
            return {"status": getattr(resp, "status", 200), "bodyPreview": body[:512]}
    except urllib.error.HTTPError as exc:
        # An authenticated/zero-trust service answering 401/403 is still a live
        # upstream; surface the exact status rather than treating it as absent.
        body = exc.read(1024).decode("utf-8", errors="replace")
        return {"status": exc.code, "bodyPreview": body[:512]}


def _load_yaml_inventory(path: Path) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    try:
        import yaml  # type: ignore
    except (
        Exception
    ) as exc:  # pragma: no cover - dependency is declared, defensive only
        return [], f"pyyaml-unavailable:{exc}"
    try:
        if not path.exists():
            return [], f"inventory-missing:{path}"
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        services = data.get("services", [])
        return list(services) if isinstance(services, list) else [], None
    except Exception as exc:
        return [], f"inventory-load-failed:{exc}"


def _valid_http_url(value: str) -> bool:
    try:
        parts = urllib.parse.urlsplit(value)
    except ValueError:
        return False
    return (
        parts.scheme in ("http", "https")
        and bool(parts.netloc)
        and parts.username is None
        and parts.password is None
    )


def _contains_forbidden_key(value: Any) -> Optional[str]:
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = re.sub(r"[^a-z0-9]", "", str(key).lower())
            if normalized in _FORBIDDEN_EVENT_KEYS:
                return str(key)
            found = _contains_forbidden_key(child)
            if found:
                return found
    elif isinstance(value, list):
        for child in value:
            found = _contains_forbidden_key(child)
            if found:
                return found
    return None


class NexusHub:
    """Central NEXUS integration catalog and audit projection."""

    def __init__(
        self,
        *,
        nexus: Optional[NexusFabric] = None,
        mesh_fanout: Optional[MeshFanout] = None,
        probe_transport: Optional[ProbeTransport] = None,
        inventory_path: Optional[str] = None,
        env: Optional[Dict[str, str]] = None,
        event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        self._lock = threading.RLock()
        self._events: List[Dict[str, Any]] = []
        self._event_sink = event_sink
        self._env = env if env is not None else dict(os.environ)
        self._nexus = nexus or NexusFabric()
        self._mesh_fanout = mesh_fanout or MeshFanout(env=self._env)
        self._probe_transport = probe_transport or _probe_transport
        inventory_value = (
            inventory_path
            or (self._env.get(_INVENTORY_ENV) or "").strip()
            or str(_DEFAULT_INVENTORY)
        )
        self._inventory_path = Path(inventory_value)
        self._inventory_services, self._inventory_error = _load_yaml_inventory(
            self._inventory_path
        )

    # -- events ----------------------------------------------------------- #
    def _emit(
        self,
        event_type: str,
        *,
        correlation_id: str,
        severity: str = "LOW",
        data: Optional[Dict[str, Any]] = None,
        audit_topic: Optional[str] = None,
    ) -> Dict[str, Any]:
        event = {
            "eventType": event_type,
            "correlationId": correlation_id,
            "timestamp": _now_iso(),
            "source": SOURCE,
            "severity": severity,
            "auditTopic": audit_topic,
            "data": data or {},
        }
        with self._lock:
            self._events.append(event)
        logger.info(json.dumps(event))
        if self._event_sink is not None:
            try:
                self._event_sink(event)
            except Exception:  # pragma: no cover
                logger.exception("nexus-hub event sink failed")
        return event

    def events(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._events)

    # -- catalog construction --------------------------------------------- #
    def _inventory_integrations(self) -> List[Dict[str, Any]]:
        integrations: List[Dict[str, Any]] = []
        for svc in self._inventory_services:
            if not isinstance(svc, dict) or not svc.get("key"):
                continue
            key = str(svc["key"]).strip()
            host = svc.get("host")
            endpoint = f"https://{host}" if host else None
            domain = str(svc.get("domain") or "unclassified")
            aliases = [str(a) for a in svc.get("aliases") or []]
            hints = [str(h) for h in svc.get("adapterHints") or []]
            dependencies = list(svc.get("dependencies") or [])
            if not dependencies:
                if key == "mcp-fabric-proxy":
                    dependencies = ["korenet-api"]
                elif key.startswith("mcp-"):
                    dependencies = ["mcp-fabric-proxy", "korenet-api"]
                elif key != "korenet-api":
                    dependencies = ["korenet-api"]
            integrations.append(
                {
                    "integrationId": key,
                    "name": key.replace("-", " ").title(),
                    "kind": "mcp-plane" if key.startswith("mcp-") else "fleet-service",
                    "domain": domain,
                    "namespace": svc.get("namespace"),
                    "endpoint": endpoint,
                    "healthPath": "/health",
                    "expectedHealthStatus": (svc.get("expected") or {}).get(
                        "health", 200
                    ),
                    "aliases": aliases,
                    "capabilities": hints,
                    "dependencies": dependencies,
                    "dependencySource": (
                        "inventory"
                        if svc.get("dependencies")
                        else "shared-core-inference"
                    ),
                    "source": "fleet-service-inventory",
                }
            )
        return integrations

    def _core_integrations(self) -> List[Dict[str, Any]]:
        def env_url(name: str) -> Optional[str]:
            value = (self._env.get(name) or "").strip().rstrip("/")
            return value or None

        planes: List[Dict[str, Any]] = []
        for plane in PLANES:
            endpoint = env_url(plane["env"])
            planes.append(
                {
                    "integrationId": plane["name"],
                    "name": (
                        "Nexus Fabric"
                        if plane["name"] == "nexus-fabric"
                        else plane["name"].replace("-", " ").title()
                    ),
                    "aliases": (
                        ["nexusfabric"] if plane["name"] == "nexus-fabric" else []
                    ),
                    "kind": "mesh-plane",
                    "domain": "nexus-integration",
                    "endpoint": endpoint,
                    "healthPath": plane.get("healthPath", "/health"),
                    "capabilities": [plane["kind"], "memory-fanout"],
                    "dependencies": (
                        ["mcp-fabric-proxy"] if plane["name"] != "nexus-fabric" else []
                    ),
                    "dependencySource": "mesh-fanout-contract",
                    "source": "mesh-fanout-planes",
                    "planeEnv": plane["env"],
                    "configured": bool(endpoint),
                }
            )

        afri_endpoint = env_url("AFRI_COMMODITY_NEXUS_URL") or (
            "http://korenet-afri-commodity-nexus.default.svc.cluster.local"
        )
        core = [
            {
                "integrationId": "koremesh",
                "name": "KoreMesh",
                "kind": "operations-authority-service",
                "domain": "certificate-operations",
                "endpoint": env_url("KOREMESH_SERVICE_URL")
                or "http://koremesh.default.svc.cluster.local",
                "healthPath": "/health",
                "capabilities": [
                    "certificate-operations",
                    "genesis-authority",
                    "gapa-operations",
                ],
                "dependencies": [],
                "dependencySource": "core-contract",
                "metadata": {
                    "estateEvidence": "live-cluster-service-observed",
                    "memoryPlane": False,
                    "note": (
                        "Certificate/genesis operations authority — not a memory "
                        "plane. Removed from the fan-out plane map 2026-12-19; "
                        "catalog entry retained because fleet integrations "
                        "declare service-level dependencies on it."
                    ),
                },
                "source": "nexus-core",
            },
            {
                "integrationId": "globalmesh",
                "name": "GlobalMesh",
                "kind": "operations-authority-service",
                "domain": "certificate-operations",
                "endpoint": env_url("GLOBALMESH_SERVICE_URL")
                or "http://globalmesh.default.svc.cluster.local",
                "healthPath": "/health",
                "capabilities": [
                    "certificate-operations",
                    "genesis-authority",
                    "bitcoin-validation",
                ],
                "dependencies": [],
                "dependencySource": "core-contract",
                "metadata": {
                    "estateEvidence": "live-cluster-service-observed",
                    "memoryPlane": False,
                    "note": (
                        "Certificate/genesis operations authority — not a memory "
                        "plane. Removed from the fan-out plane map 2026-12-19; "
                        "catalog entry retained because fleet integrations "
                        "declare service-level dependencies on it."
                    ),
                },
                "source": "nexus-core",
            },
            {
                "integrationId": "korenet-api",
                "name": "KoreNet API",
                "kind": "core-service",
                "domain": "nexus-integration",
                "endpoint": env_url("KORENET_API_URL") or "https://api.korenet.cloud",
                "healthPath": "/api/v1/health",
                "capabilities": ["zero-trust-validate", "fleet-api", "nexus-receiver"],
                "dependencies": [],
                "dependencySource": "core-contract",
                "source": "nexus-core",
            },
            {
                "integrationId": "fleet-service-inventory",
                "name": "Fleet Service Inventory",
                "kind": "configuration-source",
                "domain": "nexus-integration",
                "endpoint": None,
                "capabilities": ["service-catalog", "adapter-profiles"],
                "dependencies": [],
                "dependencySource": "core-contract",
                "source": "nexus-core",
            },
            {
                "integrationId": "nexus-hub",
                "name": "KoreNexus",
                "aliases": ["korenexus", "kore-nexus", "nexus"],
                "kind": "integration-control-plane",
                "domain": "nexus-integration",
                "endpoint": env_url("NEXUS_HUB_URL"),
                "healthPath": "/api/v1/nexus/hub/health",
                "capabilities": [
                    "integration-catalog",
                    "dependency-graph",
                    "integration-audit",
                    "live-probing",
                ],
                "dependencies": ["nexus-fabric", "fleet-service-inventory"],
                "dependencySource": "core-contract",
                "source": "nexus-core",
            },
            {
                "integrationId": "omega-nexus",
                "name": "OmegaNexus",
                "kind": "capability-graph",
                "domain": "omega-capabilities",
                "endpoint": None,
                "capabilities": [
                    "connectivity",
                    "interoperability",
                    "dependency-graph",
                ],
                "dependencies": ["fleet-service-inventory"],
                "dependencySource": "omega-capability-contract",
                "source": "nexus-core",
            },
            {
                "integrationId": "benjii-twin-federation",
                "name": "Benjii Twin Federation",
                "kind": "agent-federation",
                "domain": "agent-os-foundation",
                "endpoint": env_url("BENJII_TWIN_FEDERATION_URL"),
                "healthPath": "/api/v1/benjii/twin/alignment",
                "capabilities": ["twin-registration", "memory-fanout", "vectormesh"],
                "dependencies": ["nexus-fabric", "sovereign-gateway"],
                "dependencySource": "benjii-federation-contract",
                "metadata": {
                    "globalFederationUrl": env_url("BENJII_GLOBAL_FEDERATION_URL")
                    or "https://fastapi.korenet.cloud/api/v1/benjii/twin",
                    "discoveryPath": "/api/v1/benjii/twin/federation",
                    "externalGeneralBenjiiConnection": "UNVERIFIED",
                    "externalGeneralBenjiiEnrollment": (
                        "config/federation/general-benjii-external-enrollment.v1.yaml"
                    ),
                    "receiverIsNotExternalIdentityEvidence": True,
                },
                "source": "nexus-core",
            },
            {
                "integrationId": "afri-commodity-nexus",
                "name": "Afri Commodity Nexus",
                "kind": "commodity-module",
                "domain": "africa-commodities",
                "endpoint": afri_endpoint,
                "healthPath": (
                    self._env.get("AFRI_COMMODITY_NEXUS_HEALTH_PATH") or "/health"
                ),
                "capabilities": [
                    "commodity-integration",
                    "africa-corridors",
                    "event-audit",
                ],
                "dependencies": [
                    "korenet-api",
                    "mcp-fabric-proxy",
                    "koremesh",
                    "globalmesh",
                    "korechain",
                ],
                "dependencySource": "afri-commodity-nexus-contract",
                "metadata": {
                    "integrationPosture": "declared-catalog-contract",
                    "implementationEvidence": "live-cluster-service-and-openapi-observed",
                    "nexusAuditPath": "/api/v1/nexus/quantum-global-audit",
                    "nexusAuditSource": "api/fastapi/pipeline_endpoints.py",
                    "sourceTreeEvidence": "not-located-in-repository",
                    "preferredInClusterService": "korenet-afri-commodity-nexus.default.svc.cluster.local",
                    "legacyInClusterService": "afri-commodity-nexus.default.svc.cluster.local",
                    "commodityEndpointEvidence": "no-commodity-specific-openapi-paths-observed",
                    "liveVerificationRequired": True,
                },
                "source": "nexus-core",
            },
            {
                "integrationId": "africa-dashboard",
                "name": "Africa Dashboard",
                "kind": "operations-dashboard",
                "domain": "africa-commodities",
                "endpoint": env_url("AFRICA_DASHBOARD_URL")
                or "https://africa.korenet.cloud",
                "healthPath": "/api/africa-dashboard/health",
                "capabilities": ["corridor-observability", "commodity-nexus-status"],
                "dependencies": ["korenet-api", "afri-commodity-nexus"],
                "dependencySource": "africa-dashboard-contract",
                "source": "nexus-core",
            },
        ]
        return [*planes, *core]

    def _registered_integrations(self) -> Dict[str, Dict[str, Any]]:
        """Project integration upserts out of the NEXUS audit chain."""
        try:
            height = int(self._nexus.stats().get("height") or 0)
            records = self._nexus.list(limit=max(height, 1))
        except Exception as exc:
            self._emit(
                "nexus.catalog.projection.failed",
                correlation_id=str(uuid.uuid4()),
                severity="HIGH",
                audit_topic=INFRA_TOPIC,
                data={"error": str(exc)},
            )
            return {}

        projected: Dict[str, Dict[str, Any]] = {}
        for record in reversed(records):  # oldest -> newest
            wrapper = record.get("audit", {}).get("nexusIntegration")
            if not isinstance(wrapper, dict):
                continue
            integration = wrapper.get("integration")
            action = wrapper.get("action", "upsert")
            if not isinstance(integration, dict) or not integration.get(
                "integrationId"
            ):
                continue
            integration_id = str(integration["integrationId"])
            if action == "deregister":
                projected[integration_id] = {
                    **integration,
                    "registrationState": "deregistered",
                    "source": "nexus-audit-registry",
                }
            else:
                projected[integration_id] = {
                    **integration,
                    "registrationState": "registered",
                    "source": "nexus-audit-registry",
                }
        return projected

    def catalog(self) -> List[Dict[str, Any]]:
        merged: Dict[str, Dict[str, Any]] = {}
        for integration in [
            *self._core_integrations(),
            *self._inventory_integrations(),
        ]:
            item = dict(integration)
            item.setdefault("registrationState", "cataloged")
            integration_id = item["integrationId"]
            if _protected_nexus_id(integration_id) and integration_id not in (
                "nexus-hub",
                "nexus-fabric",
            ):
                continue
            existing = merged.get(integration_id)
            if existing is None:
                merged[integration_id] = item
                continue
            # Core contracts win where both sources define the same field;
            # inventory still contributes service metadata (namespace, aliases,
            # adapter hints) instead of overwriting the plane's runtime posture.
            combined = dict(existing)
            for key, value in item.items():
                if key not in combined or combined.get(key) in (None, "", [], {}):
                    combined[key] = value
            combined["capabilities"] = sorted(
                set(existing.get("capabilities") or [])
                | set(item.get("capabilities") or [])
            )
            combined["aliases"] = sorted(
                set(existing.get("aliases") or []) | set(item.get("aliases") or [])
            )
            combined["sources"] = sorted(
                {str(existing.get("source")), str(item.get("source"))}
            )
            merged[integration_id] = combined
        for integration_id, dynamic in self._registered_integrations().items():
            if _protected_nexus_id(integration_id):
                # The audit remains immutable; legacy alias/identity collisions
                # cannot replace the existing hub or fabric runtime binding.
                continue
            base = merged.get(integration_id, {})
            merged[integration_id] = {**base, **dynamic}
        return sorted(merged.values(), key=lambda item: item["integrationId"])

    def get(self, integration_id: str) -> Optional[Dict[str, Any]]:
        integration_id = _canonical_integration_id(integration_id)
        for item in self.catalog():
            if item["integrationId"] == integration_id:
                return item
        return None

    # -- dependency graph -------------------------------------------------- #
    def graph(self) -> Dict[str, Any]:
        nodes = self.catalog()
        ids = {n["integrationId"] for n in nodes}
        edges: Dict[str, List[str]] = {i: [] for i in ids}
        unresolved: List[str] = []
        edge_count = 0
        for node in nodes:
            node_id = node["integrationId"]
            for dep in node.get("dependencies") or []:
                dep_id = _canonical_integration_id(str(dep))
                if dep_id in ids:
                    edges[node_id].append(dep_id)
                    edge_count += 1
                else:
                    unresolved.append(f"{node_id} -> {dep_id}")

        cycles = self._find_cycles(edges)
        referenced = {dep for deps in edges.values() for dep in deps}
        isolated = sorted(
            node_id
            for node_id, deps in edges.items()
            if not deps and node_id not in referenced
        )
        return {
            "nodes": len(nodes),
            "edges": edge_count,
            "unresolvedDependencies": sorted(unresolved),
            "cycles": cycles,
            "isolatedNodes": isolated,
            "operational": not unresolved and not cycles,
            "provenance": self._provenance("INTERNAL_AUTHORITATIVE"),
        }

    @staticmethod
    def _find_cycles(edges: Dict[str, List[str]]) -> List[str]:
        cycles: List[str] = []
        state = {node: 0 for node in edges}  # 0=white 1=grey 2=black

        def visit(node: str, path: List[str]) -> None:
            state[node] = 1
            path.append(node)
            for dep in edges.get(node, []):
                if state.get(dep) == 1:
                    start = path.index(dep)
                    cycles.append("->".join([*path[start:], dep]))
                elif state.get(dep) == 0:
                    visit(dep, path)
            path.pop()
            state[node] = 2

        for node in edges:
            if state[node] == 0:
                visit(node, [])
        return sorted(set(cycles))

    # -- writes: integration registrations + audit events ------------------ #
    @staticmethod
    def _validate_integration(
        payload: Dict[str, Any],
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        integration_id = str(payload.get("integrationId") or "").strip()
        if not _ID_RE.match(integration_id):
            return None, "invalid-integrationId"
        if _protected_nexus_id(integration_id):
            return None, "reserved-nexus-identity"
        name = str(payload.get("name") or integration_id).strip()
        kind = str(payload.get("kind") or "service").strip()
        endpoint = payload.get("endpoint")
        if endpoint is not None:
            endpoint = str(endpoint).strip().rstrip("/") or None
            if endpoint and not _valid_http_url(endpoint):
                return None, "invalid-endpoint"
        dependencies = payload.get("dependencies") or []
        if not isinstance(dependencies, list) or not all(
            isinstance(d, str) for d in dependencies
        ):
            return None, "invalid-dependencies"
        if any(_architecture_name(d) in _ASSURANCE_PROFILE_NAMES for d in dependencies):
            return None, "assurance-profile-is-not-a-service"
        dependencies = list(
            dict.fromkeys(_canonical_integration_id(d) for d in dependencies)
        )
        capabilities = payload.get("capabilities") or []
        if not isinstance(capabilities, list):
            return None, "invalid-capabilities"
        metadata = payload.get("metadata") or {}
        if not isinstance(metadata, dict):
            return None, "invalid-metadata"
        forbidden_metadata_key = _contains_forbidden_key(metadata)
        if forbidden_metadata_key:
            return None, f"forbidden-metadata-key:{forbidden_metadata_key}"
        integration = {
            "integrationId": integration_id,
            "name": name,
            "kind": kind,
            "domain": str(payload.get("domain") or "unclassified"),
            "endpoint": endpoint,
            "healthPath": str(payload.get("healthPath") or "/health"),
            "capabilities": [str(c) for c in capabilities],
            "dependencies": dependencies,
            "metadata": metadata,
            "registeredAt": _now_iso(),
        }
        return integration, None

    def register_integration(
        self, payload: Dict[str, Any], *, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        correlation_id = correlation_id or str(uuid.uuid4())
        integration, reason = self._validate_integration(payload)
        if integration is None:
            self._emit(
                "nexus.integration.registration.rejected",
                correlation_id=correlation_id,
                severity="MEDIUM",
                data={"reason": reason},
            )
            raise ValueError(reason or "invalid-integration")
        anchor = self._nexus.anchor(
            {
                "nexusIntegration": {
                    "action": "upsert",
                    "integration": integration,
                }
            },
            correlation_id=correlation_id,
        )
        self._emit(
            "nexus.integration.registered.v1",
            correlation_id=correlation_id,
            data={
                "integrationId": integration["integrationId"],
                "auditId": anchor["auditId"],
            },
        )
        return {
            "integration": {**integration, "registrationState": "registered"},
            "audit": anchor,
            "provenance": self._provenance("INTERNAL_AUTHORITATIVE"),
        }

    def record_integration_event(
        self,
        integration_id: str,
        event_type: str,
        data: Optional[Dict[str, Any]] = None,
        *,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        correlation_id = correlation_id or str(uuid.uuid4())
        integration = self.get(integration_id)
        if integration is None:
            raise KeyError(f"integration '{integration_id}' not found")
        integration_id = integration["integrationId"]
        if not event_type or not str(event_type).strip():
            raise ValueError("missing-eventType")
        data = data or {}
        if not isinstance(data, dict):
            raise ValueError("invalid-event-data")
        forbidden = _contains_forbidden_key(data)
        if forbidden:
            self._emit(
                "nexus.integration.event.rejected",
                correlation_id=correlation_id,
                severity="MEDIUM",
                data={
                    "integrationId": integration_id,
                    "reason": f"forbidden-key:{forbidden}",
                },
            )
            raise ValueError(f"forbidden-event-key:{forbidden}")
        encoded = json.dumps(data, separators=(",", ":"), default=str)
        if len(encoded.encode("utf-8")) > 16_384:
            raise ValueError("event-data-too-large")

        audit = {
            "nexusIntegrationEvent": {
                "integrationId": integration_id,
                "eventType": str(event_type).strip(),
                "data": data,
                "recordedAt": _now_iso(),
            }
        }
        anchor = self._nexus.anchor(audit, correlation_id=correlation_id)
        self._emit(
            "nexus.integration.event.anchored.v1",
            correlation_id=correlation_id,
            data={
                "integrationId": integration_id,
                "eventType": event_type,
                "auditId": anchor["auditId"],
            },
        )
        return {
            "integrationId": integration_id,
            "eventType": str(event_type).strip(),
            "audit": anchor,
            "provenance": self._provenance("INTERNAL_AUTHORITATIVE"),
        }

    # -- probing / overview ------------------------------------------------- #
    @staticmethod
    def _probe_url(integration: Dict[str, Any]) -> Optional[str]:
        endpoint = integration.get("endpoint")
        if not endpoint:
            return None
        health_path = str(integration.get("healthPath") or "/health")
        if not health_path.startswith("/"):
            health_path = "/" + health_path
        return str(endpoint).rstrip("/") + health_path

    def probe(self, integration_id: str, *, timeout: float = 5.0) -> Dict[str, Any]:
        integration = self.get(integration_id)
        if integration is None:
            raise KeyError(f"integration '{integration_id}' not found")
        integration_id = integration["integrationId"]
        url = self._probe_url(integration)
        if not url:
            return {
                "integrationId": integration_id,
                "state": "unconfigured",
                "probed": False,
                "reason": "endpoint-not-configured",
                "provenance": self._provenance("UNAVAILABLE"),
            }
        try:
            detail = self._probe_transport(url, timeout)
            status = int(detail.get("status") or 0)
            expected = integration.get("expectedHealthStatus", 200)
            try:
                expected_int = int(expected)
            except Exception:
                expected_int = 200
            if status >= 500 or status == 0:
                state = "down"
            elif status == expected_int or status in (200, 401, 403):
                state = "up"
            else:
                state = "degraded"
            return {
                "integrationId": integration_id,
                "state": state,
                "probed": True,
                "url": url,
                "status": status,
                "expectedStatus": expected_int,
                "detail": detail,
                "probedAt": _now_iso(),
                "provenance": self._provenance("INTERNAL_AUTHORITATIVE"),
            }
        except Exception as exc:
            return {
                "integrationId": integration_id,
                "state": "down",
                "probed": True,
                "url": url,
                "error": str(exc),
                "probedAt": _now_iso(),
                "provenance": self._provenance("UNAVAILABLE"),
            }

    def architecture(
        self,
        catalog: Optional[List[Dict[str, Any]]] = None,
        audit_verify: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Read-only architecture projection over the existing authoritative catalogue.

        No upstream calls, registrations, authorization changes or execution.
        Local catalogue/audit evidence must never be read as live estate readiness.
        """
        catalog = self.catalog() if catalog is None else catalog
        by_id = {item["integrationId"]: item for item in catalog}
        bindings = []
        for role, integration_id, source_ref in _ARCHITECTURE_BINDINGS:
            item = by_id.get(integration_id)
            active = (
                item is not None and item.get("registrationState") != "deregistered"
            )
            bindings.append(
                {
                    "role": role,
                    "integrationId": integration_id,
                    "state": (
                        "CATALOGUED"
                        if active
                        else "SOURCE_DECLARED" if source_ref else "MISSING"
                    ),
                    "sourceRef": source_ref,
                    "endpointConfigured": (
                        bool(item and item.get("endpoint")) if active else False
                    ),
                    "runtimeVerification": "NOT_VERIFIED",
                }
            )
        conflicts = sorted(
            {key for key in self._registered_integrations() if _protected_nexus_id(key)}
            | {
                str(svc["key"])
                for svc in self._inventory_services
                if isinstance(svc, dict)
                and svc.get("key")
                and _protected_nexus_id(str(svc["key"]))
                and svc["key"] not in ("nexus-hub", "nexus-fabric")
            }
        )
        return {
            "schema": "korenet.korenexus.architecture/v1",
            "canonicalProduct": "KoreNexus",
            "architecture": "Nexus",
            "canonicalServiceId": "nexus-hub",
            "registry": "existing-nexus-hub-catalog",
            "aliases": dict(_ARCHITECTURE_ALIASES),
            "fabric": {
                "integrationId": "nexus-fabric",
                "role": "SQGA audit receiver and cross-plane fan-out audit",
                "writeGate": "mcp-fabric-proxy",
                "dataRead": "mcp-sql",
                "distinctFromHub": True,
            },
            "assurance": {
                "profile": "Quantum Nexus Totality",
                "standards": ["Omega111 Supreme Totality", "Omega777 Full Sovereign"],
                "state": "NOT_VERIFIED",
                "auditChain": (
                    self._nexus.verify_chain() if audit_verify is None else audit_verify
                ),
                "runtimeVerificationRequired": True,
            },
            "bindings": bindings,
            "reservedIdentityConflicts": conflicts,
            "inventoryError": self._inventory_error,
            "governance": {
                "authorizationBoundary": "nexus:admin",
                "financialExecution": False,
                "authorityMutation": False,
                "separateServiceRequired": False,
                "releaseVerificationRequired": True,
            },
            "provenance": self._provenance("INTERNAL_AUTHORITATIVE"),
        }

    def overview(self) -> Dict[str, Any]:
        catalog = self.catalog()
        audit_verify = self._nexus.verify_chain()
        by_kind: Dict[str, int] = {}
        by_domain: Dict[str, int] = {}
        for item in catalog:
            kind = str(item.get("kind") or "unknown")
            domain = str(item.get("domain") or "unclassified")
            by_kind[kind] = by_kind.get(kind, 0) + 1
            by_domain[domain] = by_domain.get(domain, 0) + 1
        return {
            "service": SOURCE,
            "timestamp": _now_iso(),
            "architecture": self.architecture(catalog, audit_verify),
            "catalog": {
                "count": len(catalog),
                "byKind": dict(sorted(by_kind.items())),
                "byDomain": dict(sorted(by_domain.items())),
                "inventoryPath": str(self._inventory_path),
                "inventoryServices": len(self._inventory_services),
                "inventoryError": self._inventory_error,
            },
            "audit": {
                "stats": self._nexus.stats(),
                "verify": audit_verify,
            },
            "planes": self._mesh_fanout.planes_report(),
            "graph": self.graph(),
            "provenance": self._provenance("INTERNAL_AUTHORITATIVE"),
        }

    def afri_commodity_status(self, *, live: bool = False) -> Dict[str, Any]:
        integration = self.get("afri-commodity-nexus")
        if integration is None:
            raise KeyError("integration 'afri-commodity-nexus' not found")
        result: Dict[str, Any] = {
            "integration": integration,
            "africaDashboard": self.get("africa-dashboard"),
            "liveProbed": False,
            "provenance": self._provenance("INTERNAL_AUTHORITATIVE"),
        }
        if live:
            result["probe"] = self.probe("afri-commodity-nexus")
            result["liveProbed"] = True
        return result

    @staticmethod
    def _provenance(state: str) -> Dict[str, Any]:
        return {
            "state": state,
            "fabricated": False,
            "source": SOURCE,
            "note": "catalog/audit facts are local; upstream health is reported only when probed",
        }
