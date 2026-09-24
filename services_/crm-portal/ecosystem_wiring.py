"""CRM ecosystem wiring and fan-out.

Read-only discovery + notify-only fan-out across every KoreNet surface the CRM is
wired to: orchestrators, control planes, master control planes, gateways,
services, fibre/connectivity, meshes (including the vector mesh), topology,
agents, bots, applications, websites, functions, panels and boards.

Discovery, topology and health are read-only. Fan-out is *notify-only*: it
resolves the target set, LICK-signs an envelope, records it on an in-process
fan-out ledger and emits one structured log line per target -- but it never
executes a value movement or any state change on a target. State-changing
surfaces stay gated behind their own runbook/confirmation path (fail-closed).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import math
import os
import threading
import time
import urllib.error
import urllib.request
import uuid
from typing import Any, Dict, List, Optional

from flask import jsonify, request

from korenet_auth import require_role

logger = logging.getLogger("KoreNet.CRM.EcosystemWiring")

ECOSYSTEM_ROLES = ("admin", "superadmin", "crm_admin", "service")

TIER = (
    "supreme-eternal-master-world-expert-enterprise-military-passport-symbolic-"
    "universal-omniversal-omnivision-quantum-sovereign-nexus-global-audit-"
    "apex-elite-primeval-grandmaster-totality-omega777-omega-final"
)

FANOUT_TOPIC = os.environ.get(
    "CRM_ECOSYSTEM_FANOUT_TOPIC", "korenet-crm-ecosystem-fanout"
)
_LICK_KEY = (
    os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_KEY") or ""
)

_MAX_LEDGER = 5000
_ledger: List[Dict[str, Any]] = []
_ledger_lock = threading.Lock()


def _env(*names: str, default: str = "") -> str:
    for name in names:
        val = os.environ.get(name)
        if val:
            return val.strip()
    return default


def _utcnow() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _lick_sign(payload: str) -> str:
    if not _LICK_KEY:
        return ""
    return hmac.new(_LICK_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()


def _canonical_payload_digest(payload: Dict[str, Any]) -> str:
    try:
        canonical = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("payload must be canonical JSON data") from exc
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# --- Surface registry --------------------------------------------------------
# Each surface: key, name, category, base URL (env-overridable, in-cluster DNS
# default), health path, the event categories it subscribes to, and whether it
# can perform value/state changes (state_changing => fan-out stays notify-only
# and execution remains gated behind that surface's own runbook path).
def _s(
    key: str,
    name: str,
    category: str,
    base_env: str,
    default_url: str,
    health: str,
    subscribes: List[str],
    state_changing: bool = False,
) -> Dict[str, Any]:
    return {
        "key": key,
        "name": name,
        "category": category,
        "base_url": _env(base_env, default=default_url),
        "health": health,
        "subscribes": subscribes,
        "state_changing": state_changing,
    }


def _registry_spec() -> List[Dict[str, Any]]:
    return [
        # Orchestrators
        _s(
            "kore-orchestrator",
            "KoreOrchestrator",
            "orchestrators",
            "KORE_ORCHESTRATOR_URL",
            "http://kore-orchestrator:8080",
            "/health",
            ["*"],
        ),
        _s(
            "enterprise-orchestration",
            "Enterprise Orchestration",
            "orchestrators",
            "ENTERPRISE_ORCHESTRATION_URL",
            "http://enterprise-orchestration:8080",
            "/health",
            ["*"],
        ),
        _s(
            "deployment-orchestrator",
            "Deployment Orchestrator",
            "orchestrators",
            "DEPLOYMENT_ORCHESTRATOR_URL",
            "http://deployment-orchestrator:8080",
            "/health",
            ["governance", "deployment"],
        ),
        _s(
            "livinci-codex",
            "LiVinci Codex (AI/ML)",
            "orchestrators",
            "LIVINCI_CODEX_URL",
            "http://livinci-codex:8080",
            "/health",
            ["ai"],
        ),
        _s(
            "benjii-prime",
            "Benjii Prime (coordination)",
            "orchestrators",
            "BENJII_PRIME_URL",
            "http://benjii-prime:8080",
            "/health",
            ["governance"],
        ),
        _s(
            "business-suite-orchestrator",
            "Business Suite Orchestrator",
            "orchestrators",
            "BUSINESS_SUITE_API_URL",
            "http://business-suite-api:8080",
            "/api/v1/suite/orchestration/health",
            ["*"],
        ),
        # Control planes
        _s(
            "mcp-control-plane",
            "MCP Control Plane",
            "control-planes",
            "MCP_CONTROL_PLANE_URL",
            "http://mcp-control-plane:8080",
            "/health",
            ["*"],
        ),
        _s(
            "apex-elite",
            "Apex Elite Control Plane",
            "control-planes",
            "APEX_ELITE_URL",
            "http://apex-elite.default.svc.cluster.local",
            "/api/apex-elite/topology",
            ["*"],
        ),
        # Master control planes
        _s(
            "korehq",
            "KoreHQ Command Centre",
            "master-control-planes",
            "KOREHQ_URL",
            "http://korehq:8080",
            "/health",
            ["*"],
        ),
        _s(
            "sovereign-cloud",
            "Sovereign Cloud",
            "master-control-planes",
            "SOVEREIGN_CLOUD_URL",
            "http://sovereign-cloud:8080",
            "/health",
            ["*"],
        ),
        # Gateways
        _s(
            "eternal-gateway",
            "Eternal Gateway",
            "gateways",
            "ETERNAL_GATEWAY_URL",
            "http://eternal-gateway:8080",
            "/health",
            ["settlement", "treaty", "governance"],
            state_changing=True,
        ),
        _s(
            "sovereign-gateway",
            "Sovereign Gateway",
            "gateways",
            "SOVEREIGN_GATEWAY_URL",
            "http://sovereign-gateway:8080",
            "/health",
            ["identity", "governance"],
            state_changing=True,
        ),
        _s(
            "api-gateway",
            "KoreNet API Gateway",
            "gateways",
            "KORENET_API_URL",
            "https://api.korenet.cloud",
            "/health/ready",
            ["*"],
            state_changing=True,
        ),
        # Services
        _s(
            "settlement",
            "Settlement Engine",
            "services",
            "SETTLEMENT_URL",
            "http://settlement:8080",
            "/health",
            ["settlement", "payment"],
            state_changing=True,
        ),
        _s(
            "ull",
            "Universal Liquidity Ledger",
            "services",
            "ULL_URL",
            "http://ull:8080",
            "/health",
            ["settlement", "liquidity"],
            state_changing=True,
        ),
        _s(
            "escrow",
            "Escrow",
            "services",
            "ESCROW_URL",
            "http://escrow:8080",
            "/health",
            ["settlement"],
            state_changing=True,
        ),
        _s(
            "atomic-settlement",
            "Atomic Settlement",
            "services",
            "ATOMIC_SETTLEMENT_URL",
            "http://atomic-settlement:8080",
            "/health",
            ["settlement"],
            state_changing=True,
        ),
        _s(
            "treasury",
            "Treasury",
            "services",
            "TREASURY_URL",
            "http://treasury:8080",
            "/health",
            ["treasury", "finance"],
            state_changing=True,
        ),
        _s(
            "fabric-proxy",
            "Fabric Proxy",
            "services",
            "FABRIC_PROXY_URL",
            "http://fabric-proxy:8080",
            "/health",
            ["*"],
        ),
        _s(
            "koreoracle",
            "KoreOracle (Omega Ultra)",
            "services",
            "KORE_ORACLE_URL",
            "https://koreoracle.korenet.cloud",
            "/health",
            ["finance", "settlement"],
        ),
        # Fibre / connectivity (Layer 3)
        _s(
            "korenet-connectivity",
            "KoreNet Connectivity (Layer 3 Fibre)",
            "fibre",
            "KORENET_CONNECTIVITY_URL",
            "http://korenet-connectivity:8080",
            "/health",
            ["*"],
        ),
        # Meshes
        _s(
            "vector-mesh",
            "Vector Mesh (Brain Layer)",
            "meshes",
            "VECTOR_MESH_URL",
            "http://vectormesh:8080",
            "/health",
            ["ai", "memory"],
        ),
        _s(
            "koremesh",
            "KoreMesh",
            "meshes",
            "KOREMESH_URL",
            "http://koremesh:8080",
            "/health",
            ["*"],
        ),
        _s(
            "quantum-sovereign-mesh",
            "Quantum Sovereign Mesh",
            "meshes",
            "QUANTUM_SOVEREIGN_MESH_URL",
            "http://quantum-sovereign-mesh:8080",
            "/health",
            ["*"],
        ),
        _s(
            "service-mesh",
            "Service Mesh",
            "meshes",
            "SERVICE_MESH_URL",
            "http://service-mesh:15000",
            "/ready",
            ["*"],
        ),
        # Topology
        _s(
            "fleet-topology",
            "Fleet Topology Registry",
            "topology",
            "KORENET_API_URL",
            "https://api.korenet.cloud",
            "/health/ready",
            ["*"],
        ),
        # Agents
        _s(
            "korenet-fleet",
            "KoreNet Fleet Agents",
            "agents",
            "KORENET_FLEET_URL",
            "http://korenet-fleet:8080",
            "/health",
            ["*"],
        ),
        _s(
            "sentinel",
            "Sentinel",
            "agents",
            "SENTINEL_URL",
            "http://sentinel:8080",
            "/health",
            ["*"],
        ),
        _s(
            "autonomous-operator",
            "Autonomous Operator",
            "agents",
            "AUTONOMOUS_OPERATOR_URL",
            "http://autonomous-operator:8080",
            "/health",
            ["*"],
        ),
        # Bots
        _s(
            "teams-fleet-bots",
            "Teams Fleet Bots",
            "bots",
            "GRAPH_BASE_URL",
            "https://graph.microsoft.com",
            "/v1.0/$metadata",
            ["alert"],
        ),
        # Applications
        _s(
            "business-suite-api",
            "Business Suite API",
            "applications",
            "BUSINESS_SUITE_API_URL",
            "http://business-suite-api:8080",
            "/api/v1/suite/health",
            ["*"],
        ),
        _s(
            "crm-portal",
            "CRM Portal",
            "applications",
            "CRM_PORTAL_URL",
            "http://crm-portal:8080",
            "/healthz",
            ["*"],
        ),
        _s(
            "admin-portal",
            "Admin Portal",
            "applications",
            "ADMIN_PORTAL_URL",
            "http://admin-portal:8080",
            "/health",
            ["*"],
        ),
        _s(
            "cards-portal",
            "Cards Portal",
            "applications",
            "CARDS_PORTAL_URL",
            "https://cards.korenet.cloud",
            "/health",
            ["cards", "crm"],
        ),
        # Websites
        _s(
            "suite-site",
            "Business Suite Portal",
            "websites",
            "SUITE_SITE_URL",
            "https://suite.korenet.cloud",
            "/",
            ["*"],
        ),
        _s(
            "crm-site",
            "CRM Site",
            "websites",
            "CRM_SITE_URL",
            "https://crm.korenet.cloud",
            "/",
            ["*"],
        ),
        _s(
            "academy-site",
            "KoreAcademy",
            "websites",
            "ACADEMY_SITE_URL",
            "https://academy.korenet.cloud",
            "/",
            ["*"],
        ),
        # Functions
        _s(
            "azure-functions",
            "Azure Functions",
            "functions",
            "FUNCTIONS_URL",
            "http://korenet-functions:8080",
            "/api/health",
            ["*"],
        ),
        # Panels
        _s(
            "control-panel",
            "Operator Control Panel",
            "panels",
            "CRM_PORTAL_URL",
            "http://crm-portal:8080",
            "/api/control-panel/processes",
            ["*"],
        ),
        _s(
            "apex-elite-panel",
            "Apex Elite Panel",
            "panels",
            "APEX_ELITE_URL",
            "http://apex-elite.default.svc.cluster.local",
            "/api/apex-elite/master-dashboard",
            ["*"],
        ),
        # Boards
        _s(
            "coordinator-board",
            "Coordinator Task Board",
            "boards",
            "MCP_COORDINATOR_URL",
            "http://mcp-coordinator:9120",
            "/health",
            ["*"],
        ),
    ]


def registry() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for spec in _registry_spec():
        out.append(
            {
                "key": spec["key"],
                "name": spec["name"],
                "category": spec["category"],
                "baseUrl": spec["base_url"],
                "health": spec["health"],
                "subscribes": spec["subscribes"],
                "stateChanging": spec["state_changing"],
                "configured": bool(spec["base_url"]),
            }
        )
    return out


def _categories(entries: List[Dict[str, Any]]) -> List[str]:
    seen: List[str] = []
    for e in entries:
        if e["category"] not in seen:
            seen.append(e["category"])
    return seen


def build_surfaces() -> Dict[str, Any]:
    entries = registry()
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for e in entries:
        grouped.setdefault(e["category"], []).append(e)
    return {
        "tier": TIER,
        "hub": "crm",
        "categories": _categories(entries),
        "surfaces": grouped,
        "totals": {
            "surfaces": len(entries),
            "categories": len(grouped),
            "configured": sum(1 for e in entries if e["configured"]),
            "stateChanging": sum(1 for e in entries if e["stateChanging"]),
        },
        "timestamp": _utcnow(),
    }


def build_topology() -> Dict[str, Any]:
    entries = registry()
    nodes = [{"id": "crm", "label": "CRM Hub", "category": "hub"}]
    edges = []
    for e in entries:
        nodes.append({"id": e["key"], "label": e["name"], "category": e["category"]})
        edges.append(
            {
                "from": "crm",
                "to": e["key"],
                "relation": "wired",
                "gated": e["stateChanging"],
            }
        )
    return {
        "tier": TIER,
        "nodes": nodes,
        "edges": edges,
        "totals": {
            "nodes": len(nodes),
            "edges": len(edges),
            "categories": len(_categories(entries)),
        },
        "timestamp": _utcnow(),
    }


class _NoProbeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _probe_one(base_url: str, health: str, timeout: float) -> Dict[str, Any]:
    url = base_url.rstrip("/") + health
    started = time.monotonic()
    result: Dict[str, Any] = {
        "reachable": False,
        "status": None,
        "healthy": None,
        "verificationScope": "configured_health_endpoint",
        "reason": "transport_failure",
    }
    try:
        req = urllib.request.Request(
            url, method="GET", headers={"Accept": "application/json, text/plain"}
        )
        opener = urllib.request.build_opener(_NoProbeRedirect())
        with opener.open(req, timeout=timeout) as resp:
            result.update(reachable=True, status=resp.status)
            body = resp.read(65537)
            if len(body) > 65536:
                result["reason"] = "response_too_large"
            elif not 200 <= resp.status < 300:
                result.update(healthy=False, reason="http_error")
            else:
                content_type = resp.headers.get_content_type()
                text = body.decode("utf-8").strip()
                state = None
                if content_type == "application/json" or content_type.endswith("+json"):
                    payload = json.loads(text)
                    if isinstance(payload, dict):
                        state = payload.get("status")
                        if payload.get("success") is False or payload.get("ok") is False:
                            state = "unhealthy"
                elif content_type == "text/plain":
                    state = text
                if isinstance(state, str) and state.lower() in {"healthy", "ready", "ok"}:
                    result.update(healthy=True, reason="health_confirmed")
                elif isinstance(state, str) and state.lower() in {"unhealthy", "degraded", "unavailable", "not_ready", "error", "failed"}:
                    result.update(healthy=False, reason="backend_unhealthy")
                else:
                    result["reason"] = "unrecognized_health_response"
    except urllib.error.HTTPError as exc:
        result.update(reachable=True, status=exc.code)
        if exc.code in (401, 403):
            result["reason"] = "authentication_required"
        elif 300 <= exc.code < 400:
            result["reason"] = "redirect_not_followed"
        else:
            result.update(healthy=False, reason="http_error")
        exc.close()
    except (ValueError, UnicodeError):
        result["reason"] = "invalid_health_response"
    except Exception as exc:  # noqa: BLE001 - probe is best-effort
        result["error"] = type(exc).__name__
    result["latencyMs"] = round((time.monotonic() - started) * 1000, 1)
    return result


def health(
    probe: bool = False, timeout: float = 1.5, probe_limit: int = 8,
    target_keys: Optional[List[str]] = None,
) -> Dict[str, Any]:
    entries = registry()
    if not isinstance(probe_limit, int) or isinstance(probe_limit, bool) or not 1 <= probe_limit <= 16:
        raise ValueError("limit must be an integer from 1 to 16")
    if not math.isfinite(timeout) or not 0.1 <= timeout <= 3:
        raise ValueError("timeout must be between 0.1 and 3 seconds")
    if target_keys is not None:
        registered_keys = {entry["key"] for entry in entries}
        if not target_keys or len(target_keys) > 16 or len(set(target_keys)) != len(target_keys) or any(key not in registered_keys for key in target_keys):
            raise ValueError("targets must contain 1 to 16 unique registered keys")
    selected = entries if target_keys is None else [entry for entry in entries if entry["key"] in target_keys]
    by_category: Dict[str, int] = {}
    for e in entries:
        by_category[e["category"]] = by_category.get(e["category"], 0) + 1

    result: Dict[str, Any] = {
        "tier": TIER,
        "wired": len(entries),
        "configured": sum(1 for e in entries if e["configured"]),
        "byCategory": by_category,
        "stateChangingGated": sum(1 for e in entries if e["stateChanging"]),
        "fanoutTopic": FANOUT_TOPIC,
        "lickSigned": bool(_LICK_KEY),
        "timestamp": _utcnow(),
    }
    if probe:
        # Bounded, best-effort reachability. Capped so the request can never hang
        # on a large fan of unreachable in-cluster targets.
        probed = []
        for e in selected[:probe_limit]:
            probed.append({**e, **_probe_one(e["baseUrl"], e["health"], timeout)})
        result["probe"] = {
            "checked": len(probed),
            "reachable": sum(1 for p in probed if p.get("reachable")),
            "healthy": sum(1 for p in probed if p.get("healthy") is True),
            "unhealthy": sum(1 for p in probed if p.get("healthy") is False),
            "unverified": sum(1 for p in probed if p.get("healthy") is None),
            "limit": probe_limit,
            "selected": len(selected),
            "notChecked": len(selected) - len(probed),
            "targets": probed,
        }
    return result


def _record(entry: Dict[str, Any]) -> None:
    with _ledger_lock:
        _ledger.append(entry)
        if len(_ledger) > _MAX_LEDGER:
            del _ledger[: len(_ledger) - _MAX_LEDGER]


def fan_out(
    event_type: str,
    payload: Optional[Dict[str, Any]] = None,
    categories: Optional[List[str]] = None,
    subscribes: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Resolve the target set and record a notify-only fan-out. Never executes."""
    targets = registry()
    if categories:
        cats = {str(c).lower() for c in categories}
        targets = [t for t in targets if t["category"] in cats]
    if subscribes:
        subs = {str(s).lower() for s in subscribes}
        targets = [
            t
            for t in targets
            if "*" in t["subscribes"] or (set(t["subscribes"]) & subs)
        ]

    fanout_id = "XFAN-" + uuid.uuid4().hex[:16]
    ts = _utcnow()
    target_keys = [t["key"] for t in targets]
    payload_digest = _canonical_payload_digest(payload or {})
    core = "|".join(
        (
            FANOUT_TOPIC,
            event_type,
            fanout_id,
            ts,
            ",".join(target_keys),
            payload_digest,
        )
    )
    entry = {
        "fanoutId": fanout_id,
        "eventType": event_type,
        "tier": TIER,
        "topic": FANOUT_TOPIC,
        "timestamp": ts,
        "targetsResolved": len(targets),
        "targets": target_keys,
        "gatedTargets": [t["key"] for t in targets if t["stateChanging"]],
        "stateChanging": False,
        "lickSignature": _lick_sign(core),
        "payloadSha256": payload_digest,
        "payloadKeys": sorted((payload or {}).keys()),
        "note": "Notify-only fan-out. No target executes a value movement or state "
        "change from this; state-changing surfaces remain gated behind their own "
        "runbook + confirmation-phrase + PNR-preflight path.",
    }
    _record(entry)
    for t in targets:
        logger.info(
            "CRM ECOSYSTEM FAN-OUT %s event=%s -> %s (%s) gated=%s",
            fanout_id,
            event_type,
            t["key"],
            t["category"],
            t["stateChanging"],
        )
    return entry


def ledger(limit: int = 100) -> Dict[str, Any]:
    if limit <= 0:
        limit = 100
    with _ledger_lock:
        items = list(reversed(_ledger))[:limit]
    return {"total": len(items), "fanouts": items, "timestamp": _utcnow()}


def register_ecosystem_wiring(app) -> None:
    """Mount the read-only ecosystem discovery + notify-only fan-out endpoints."""

    @app.route("/api/ecosystem/surfaces", methods=["GET"])
    @require_role(*ECOSYSTEM_ROLES)
    def api_ecosystem_surfaces():
        return jsonify(build_surfaces())

    @app.route("/api/ecosystem/topology", methods=["GET"])
    @require_role(*ECOSYSTEM_ROLES)
    def api_ecosystem_topology():
        return jsonify(build_topology())

    @app.route("/api/ecosystem/health", methods=["GET"])
    @require_role(*ECOSYSTEM_ROLES)
    def api_ecosystem_health():
        probe = request.args.get("probe", "").lower() in ("1", "true", "yes")
        try:
            allowed = {"probe", "targets", "limit", "timeout"}
            if any(key not in allowed or len(request.args.getlist(key)) != 1 for key in request.args):
                raise ValueError("unknown or repeated health query parameter")
            targets = request.args.get("targets")
            return jsonify(health(
                probe=probe,
                timeout=float(request.args.get("timeout", "1.5")),
                probe_limit=int(request.args.get("limit", "8")),
                target_keys=targets.split(",") if targets is not None else None,
            ))
        except ValueError:
            return jsonify({"success": False, "error": "invalid_health_query"}), 400

    @app.route("/api/ecosystem/fanout", methods=["POST"])
    @require_role(*ECOSYSTEM_ROLES)
    def api_ecosystem_fanout():
        body: Dict[str, Any] = request.get_json(silent=True) or {}
        event_type = str(body.get("eventType", "")).strip()
        if not event_type:
            return jsonify({"success": False, "error": "eventType is required"}), 400
        result = fan_out(
            event_type,
            body.get("payload") or {},
            categories=body.get("categories"),
            subscribes=body.get("subscribes"),
        )
        return jsonify({"success": True, **result}), 201

    @app.route("/api/ecosystem/fanout/ledger", methods=["GET"])
    @require_role(*ECOSYSTEM_ROLES)
    def api_ecosystem_fanout_ledger():
        limit = request.args.get("limit", default=100, type=int)
        return jsonify(ledger(limit=limit))
