"""KoreNet Fleet Interaction layer — full self-contained implementation.

Drop-in for the KoreOps command dashboard. A single call —
``register_fleet_interaction(app)`` after ``app = Flask(__name__)`` — mounts the
complete fleet interaction feature set:

  1.  Fleet command centre     — aggregate command roll-up (health/missions/alerts)
  2.  Fleet health dashboard   — per-agent health + fleet health rollup
  3.  Fleet mission planner     — create / assign / track cross-agent missions
  4.  Fleet capability explorer — capability index derived from the registry
  5.  Fleet routing engine      — deterministic capability + load aware routing
  6.  Fleet workload balancing  — load distribution + rebalance recommendations
  7.  Fleet availability monitoring — heartbeat freshness + staleness posture
  8.  Fleet escalation engine   — criticality-tiered escalation chain resolution
  9.  Fleet service directory   — searchable agent directory
  10. Fleet visual map          — nodes + edges topology for visualisation

The fleet registry is embedded (canonical, grounded in ``AGENTS.md``) and
optionally enriched from ``config/fleet/service-inventory.option3.yaml`` when
PyYAML is available. Availability is fed by a real heartbeat endpoint backed by
an atomic JSON store, so the layer is fully functional with no external service.
Every mutation is logged as structured JSON including a ``correlationId``.

This layer is read/observe + planning only. It never triggers, approves, or
reverses payments or settlements; routing and missions are advisory records.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from flask import Flask, Response, g, jsonify, render_template_string, request

log = logging.getLogger("command-dashboard.fleet")

_LOCK = threading.RLock()

# Heartbeat older than this (seconds) is considered stale.
_STALE_AFTER_S = int(os.environ.get("FLEET_HEARTBEAT_STALE_S", "90"))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat(timespec="seconds")


def _correlation_id() -> str:
    cid = request.headers.get("X-Correlation-Id") if request else None
    return cid or str(uuid.uuid4())


def _viewer() -> str:
    email = getattr(request, "user_email", None) or getattr(g, "user_email", None)
    if email:
        return str(email)
    user = getattr(g, "user", None)
    if isinstance(user, dict):
        return str(user.get("email") or user.get("sub") or "system")
    return "system"


def _log(event: str, **fields: Any) -> None:
    payload = {
        "timestamp": _now_iso(),
        "source": "command-dashboard.fleet",
        "severity": fields.pop("severity", "INFO"),
        "event": event,
        "correlationId": fields.pop("correlationId", None) or _correlation_id(),
    }
    payload.update(fields)
    log.info(json.dumps(payload, default=str))


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


# ---------------------------------------------------------------------------
# Canonical fleet registry (grounded in AGENTS.md); YAML-enriched when possible
# ---------------------------------------------------------------------------

# criticality tiers: 0 = apex, 1 = command, 2 = operational, 3 = specialist
_FLEET: List[Dict[str, Any]] = [
    {
        "id": "sovereign-cloud",
        "name": "Sovereign Cloud",
        "domain": "apex",
        "tier": 0,
        "capabilities": [
            "engineering",
            "operations",
            "azure",
            "orchestration",
            "observability",
        ],
    },
    {
        "id": "copilot-prime",
        "name": "KoreNet Prime",
        "domain": "apex",
        "tier": 0,
        "capabilities": ["engineering", "testing", "azure", "github", "aks"],
    },
    {
        "id": "benjii-prime",
        "name": "Benjii Prime",
        "domain": "apex",
        "tier": 0,
        "capabilities": [
            "orchestration",
            "quantum-architecture",
            "arming",
            "blockchain",
        ],
    },
    {
        "id": "the-commander",
        "name": "The Commander",
        "domain": "command",
        "tier": 1,
        "capabilities": ["orchestration", "payments", "settlement", "tactical"],
    },
    {
        "id": "admiral-togo",
        "name": "Admiral Togo",
        "domain": "command",
        "tier": 1,
        "capabilities": ["routing", "payments", "settlement", "corridor"],
    },
    {
        "id": "korenet-fleet-intel",
        "name": "KoreNet Fleet Intel",
        "domain": "command",
        "tier": 1,
        "capabilities": ["observability", "sitrep", "settlement", "reconciliation"],
    },
    {
        "id": "korehq",
        "name": "KoreHQ",
        "domain": "command",
        "tier": 1,
        "capabilities": ["orchestration", "dashboards", "reporting"],
    },
    {
        "id": "autonomous-operator",
        "name": "Autonomous Operator",
        "domain": "operations",
        "tier": 1,
        "capabilities": ["monitoring", "self-healing", "remediation", "observability"],
    },
    {
        "id": "sentinel",
        "name": "Sentinel",
        "domain": "security",
        "tier": 1,
        "capabilities": [
            "security",
            "threat-detection",
            "vault",
            "blockchain-monitoring",
        ],
    },
    {
        "id": "hachiko",
        "name": "Hachiko",
        "domain": "operations",
        "tier": 2,
        "capabilities": ["monitoring", "uptime", "surveillance"],
    },
    {
        "id": "koredoctor",
        "name": "KoreDoctor",
        "domain": "operations",
        "tier": 2,
        "capabilities": ["health", "diagnostics", "self-healing", "performance"],
    },
    {
        "id": "koremesh",
        "name": "KoreMesh",
        "domain": "networking",
        "tier": 2,
        "capabilities": ["networking", "service-discovery", "routing", "state-sync"],
    },
    {
        "id": "mass",
        "name": "MASS",
        "domain": "analytics",
        "tier": 2,
        "capabilities": ["analytics", "correlation", "surveillance", "prediction"],
    },
    {
        "id": "the-oracle",
        "name": "The Oracle",
        "domain": "analytics",
        "tier": 2,
        "capabilities": ["analytics", "prediction", "risk", "forecasting"],
    },
    {
        "id": "morrison",
        "name": "Morrison",
        "domain": "analytics",
        "tier": 2,
        "capabilities": ["analytics", "pattern-recognition", "reporting"],
    },
    {
        "id": "the-tart",
        "name": "The Tart",
        "domain": "analytics",
        "tier": 2,
        "capabilities": ["analytics", "telemetry", "real-time"],
    },
    {
        "id": "lord-vader",
        "name": "Lord Vader",
        "domain": "banking",
        "tier": 2,
        "capabilities": ["banking", "treasury", "transfers", "crypto"],
    },
    {
        "id": "emperor-satoshi",
        "name": "Emperor Satoshi",
        "domain": "crypto",
        "tier": 2,
        "capabilities": ["bitcoin", "settlement", "utxo", "bridge"],
    },
    {
        "id": "krypto",
        "name": "Krypto",
        "domain": "crypto",
        "tier": 2,
        "capabilities": ["crypto", "treasury", "bridge-health", "vault"],
    },
    {
        "id": "inspector-gadget",
        "name": "Inspector Gadget",
        "domain": "compliance",
        "tier": 2,
        "capabilities": ["audit", "compliance", "evidence", "inspection"],
    },
    {
        "id": "the-scribe",
        "name": "The Scribe",
        "domain": "compliance",
        "tier": 2,
        "capabilities": ["audit", "records", "evidence", "documentation"],
    },
    {
        "id": "the-dominatrix",
        "name": "The Dominatrix",
        "domain": "compliance",
        "tier": 2,
        "capabilities": ["compliance", "pci-dss", "gdpr", "basel"],
    },
    {
        "id": "lex",
        "name": "Lex",
        "domain": "legal",
        "tier": 3,
        "capabilities": ["legal", "compliance", "forensics"],
    },
    {
        "id": "the-jurist",
        "name": "The Jurist",
        "domain": "legal",
        "tier": 3,
        "capabilities": ["legal", "cross-border", "litigation-risk"],
    },
    {
        "id": "livinci-codex",
        "name": "LiVinci Codex",
        "domain": "ai-ml",
        "tier": 2,
        "capabilities": ["ml", "model-registry", "gpu", "pipelines"],
    },
    {
        "id": "livinci",
        "name": "Livinci",
        "domain": "ai-ml",
        "tier": 3,
        "capabilities": ["ml", "pipeline-observability", "foundry"],
    },
    {
        "id": "bob-the-builder",
        "name": "Bob The Builder",
        "domain": "infrastructure",
        "tier": 2,
        "capabilities": ["devops", "aks", "acr", "security-hardening"],
    },
    {
        "id": "bryan-fury",
        "name": "Bryan Fury",
        "domain": "infrastructure",
        "tier": 1,
        "capabilities": ["architecture", "deployments", "gpu", "payment-systems"],
    },
    {
        "id": "ananzi",
        "name": "Ananzi",
        "domain": "resilience",
        "tier": 3,
        "capabilities": ["chaos", "resilience", "failure-injection"],
    },
    {
        "id": "king-kong",
        "name": "King Kong",
        "domain": "operations",
        "tier": 2,
        "capabilities": ["batch", "bulk-settlement", "reconciliation"],
    },
    {
        "id": "captain-benton",
        "name": "Captain Benton",
        "domain": "operations",
        "tier": 2,
        "capabilities": ["monitoring", "anomaly-detection", "rapid-response"],
    },
    {
        "id": "sniff-sniff",
        "name": "Sniff Sniff",
        "domain": "operations",
        "tier": 3,
        "capabilities": ["anomaly-detection", "forensics", "triage"],
    },
    {
        "id": "hummingbird",
        "name": "Hummingbird",
        "domain": "operations",
        "tier": 3,
        "capabilities": ["monitoring", "latency", "real-time-alerts"],
    },
    {
        "id": "anna",
        "name": "Anna",
        "domain": "crm",
        "tier": 2,
        "capabilities": ["crm", "account-navigation", "analytics", "graph"],
    },
    {
        "id": "bunny",
        "name": "Bunny",
        "domain": "support",
        "tier": 3,
        "capabilities": ["support", "triage", "escalation"],
    },
    {
        "id": "frontliners",
        "name": "Frontliners",
        "domain": "support",
        "tier": 3,
        "capabilities": ["support", "triage", "escalation", "counterparty"],
    },
    {
        "id": "hardkore-team",
        "name": "HardKore Team",
        "domain": "incident",
        "tier": 1,
        "capabilities": ["incident", "hotfix", "root-cause"],
    },
    {
        "id": "invisible-force",
        "name": "Invisible Force",
        "domain": "policy",
        "tier": 2,
        "capabilities": ["policy", "enforcement", "rate-limit", "compliance"],
    },
    {
        "id": "invisible-hand",
        "name": "Invisible Hand",
        "domain": "markets",
        "tier": 2,
        "capabilities": ["liquidity", "market-stability", "arbitrage"],
    },
    {
        "id": "quantum-satellite-mesh",
        "name": "Quantum Satellite Mesh",
        "domain": "continuity",
        "tier": 2,
        "capabilities": ["out-of-band", "key-exchange", "disaster-continuity"],
    },
    {
        "id": "captain-balto",
        "name": "Captain Balto",
        "domain": "treasury",
        "tier": 2,
        "capabilities": ["treasury", "frontier-routing", "sovereign-finance"],
    },
    {
        "id": "eternal-dragon-kingdom",
        "name": "Eternal Dragon Kingdom",
        "domain": "treasury",
        "tier": 1,
        "capabilities": ["treasury", "cross-kingdom", "settlement", "compliance"],
    },
    {
        "id": "tokoloshe",
        "name": "Tokoloshe",
        "domain": "specialist",
        "tier": 3,
        "capabilities": ["voice", "file-upload", "trickster-intelligence"],
    },
]

_REGISTRY_LOADED = False


def _enrich_from_yaml(registry: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Best-effort enrichment of endpoints/domains from the fleet inventory YAML."""
    try:
        import yaml  # type: ignore
    except Exception:
        return registry
    parents = Path(__file__).resolve().parents
    if len(parents) < 3:
        return registry
    candidate = parents[2] / "config" / "fleet" / "service-inventory.option3.yaml"
    if not candidate.exists():
        return registry
    try:
        with candidate.open("r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
    except Exception:
        return registry
    hosts: Dict[str, str] = {}
    for svc in data.get("services", []) or []:
        key = str(svc.get("key", "")).lower()
        host = svc.get("host")
        if key and host:
            hosts[key] = host
    for agent in registry:
        host = hosts.get(agent["id"]) or hosts.get(agent["id"].split("-")[0])
        if host:
            agent.setdefault("endpoint", host)
    return registry


def _registry() -> List[Dict[str, Any]]:
    global _REGISTRY_LOADED
    if not _REGISTRY_LOADED:
        _enrich_from_yaml(_FLEET)
        _REGISTRY_LOADED = True
    return _FLEET


def _agent(agent_id: str) -> Optional[Dict[str, Any]]:
    return next((a for a in _registry() if a["id"] == agent_id), None)


# ---------------------------------------------------------------------------
# State store (heartbeats + missions)
# ---------------------------------------------------------------------------


def _data_root() -> Path:
    root = (
        os.environ.get("KORENET_FLEET_DATA_DIR")
        or os.environ.get("DATA_DIR")
        or os.path.join(tempfile.gettempdir(), "korenet-fleet-interaction")
    )
    path = Path(root) / "fleet-interaction"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path


class _Store:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, name: str) -> Path:
        return self.root / f"{name}.json"

    def _read(self, name: str) -> Dict[str, dict]:
        path = self._path(name)
        if not path.exists():
            return {}
        try:
            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _write(self, name: str, data: Dict[str, dict]) -> None:
        path = self._path(name)
        fd, tmp = tempfile.mkstemp(
            dir=str(self.root), prefix=f".{name}.", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, default=str)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    def get_all(self, name: str) -> Dict[str, dict]:
        with _LOCK:
            return self._read(name)

    def get(self, name: str, key: str) -> Optional[dict]:
        with _LOCK:
            return self._read(name).get(key)

    def put(self, name: str, key: str, record: dict) -> dict:
        with _LOCK:
            data = self._read(name)
            data[key] = record
            self._write(name, data)
            return record

    def find(self, name: str, predicate: Callable[[dict], bool]) -> List[dict]:
        return [r for r in self.get_all(name).values() if predicate(r)]


_STORE = _Store(_data_root())


# ---------------------------------------------------------------------------
# Analytics / posture computation
# ---------------------------------------------------------------------------


def _heartbeat_age_s(hb: Optional[dict]) -> Optional[float]:
    if not hb or not hb.get("at"):
        return None
    try:
        return (_now() - datetime.fromisoformat(str(hb["at"]))).total_seconds()
    except ValueError:
        return None


def agent_availability(agent_id: str, store: _Store) -> dict:
    hb = store.get("heartbeats", agent_id)
    age = _heartbeat_age_s(hb)
    if hb is None or age is None:
        status = "unmonitored"
    elif age > _STALE_AFTER_S:
        status = "stale"
    else:
        status = str(hb.get("status", "operational"))
    return {
        "agent_id": agent_id,
        "availability": status,
        "last_seen": hb.get("at") if hb else None,
        "age_seconds": round(age, 1) if age is not None else None,
        "load_pct": (hb or {}).get("load_pct"),
        "active_tasks": (hb or {}).get("active_tasks"),
    }


def fleet_health(store: _Store) -> dict:
    agents = _registry()
    rows = [agent_availability(a["id"], store) for a in agents]
    rollup: Dict[str, int] = {}
    for r in rows:
        rollup[r["availability"]] = rollup.get(r["availability"], 0) + 1
    operational = rollup.get("operational", 0)
    total = len(agents)
    posture = (
        "healthy"
        if operational >= total * 0.8
        else "degraded" if operational >= total * 0.5 else "critical"
    )
    return {
        "total_agents": total,
        "posture": posture,
        "rollup": rollup,
        "agents": rows,
        "generated_at": _now_iso(),
    }


def route_task(store: _Store, capability: str, criticality: str = "normal") -> dict:
    capability = (capability or "").lower()
    candidates = [
        a for a in _registry() if capability in [c.lower() for c in a["capabilities"]]
    ]
    if not candidates:
        return {
            "routed": False,
            "reason": f"no agent advertises capability '{capability}'",
        }

    scored: List[dict] = []
    for a in candidates:
        avail = agent_availability(a["id"], store)
        status = avail["availability"]
        # availability weight
        avail_score = {
            "operational": 100,
            "busy": 60,
            "unmonitored": 40,
            "stale": 20,
            "degraded": 10,
        }.get(status, 30)
        load = avail.get("load_pct")
        load_score = (100 - float(load)) if isinstance(load, (int, float)) else 50
        tier_score = (4 - a["tier"]) * 10  # apex/command preferred for critical
        total = (
            avail_score
            + load_score * 0.5
            + (tier_score if criticality == "critical" else 0)
        )
        scored.append({"agent": a, "availability": avail, "score": round(total, 2)})

    scored.sort(key=lambda s: s["score"], reverse=True)
    best = scored[0]
    return {
        "routed": True,
        "capability": capability,
        "criticality": criticality,
        "selected": {
            "id": best["agent"]["id"],
            "name": best["agent"]["name"],
            "score": best["score"],
        },
        "candidates": [
            {
                "id": s["agent"]["id"],
                "name": s["agent"]["name"],
                "score": s["score"],
                "availability": s["availability"]["availability"],
            }
            for s in scored[:5]
        ],
        "routed_at": _now_iso(),
    }


def workload_balance(store: _Store) -> dict:
    loads: List[dict] = []
    total_load = 0.0
    counted = 0
    for a in _registry():
        avail = agent_availability(a["id"], store)
        load = avail.get("load_pct")
        if isinstance(load, (int, float)):
            loads.append(
                {
                    "id": a["id"],
                    "name": a["name"],
                    "load_pct": float(load),
                    "active_tasks": avail.get("active_tasks"),
                }
            )
            total_load += float(load)
            counted += 1
    mean = round(total_load / counted, 2) if counted else 0.0
    overloaded = [x for x in loads if x["load_pct"] > 80]
    idle = [x for x in loads if x["load_pct"] < 20]
    recommendations: List[str] = []
    for hot in overloaded:
        target = min(idle, key=lambda x: x["load_pct"]) if idle else None
        if target:
            recommendations.append(
                f"shift load from {hot['id']} ({hot['load_pct']}%) to {target['id']} ({target['load_pct']}%)"
            )
    return {
        "monitored_agents": counted,
        "mean_load_pct": mean,
        "overloaded": overloaded,
        "idle": idle,
        "recommendations": recommendations,
        "generated_at": _now_iso(),
    }


def escalation_chain(store: _Store, domain: Optional[str] = None) -> List[dict]:
    """Escalation order: available specialists in domain → command → apex."""
    chain: List[dict] = []
    seen: set[str] = set()

    def _add(agents: List[Dict[str, Any]]) -> None:
        for a in agents:
            if a["id"] in seen:
                continue
            avail = agent_availability(a["id"], store)
            if avail["availability"] in {"operational", "busy", "unmonitored"}:
                seen.add(a["id"])
                chain.append(
                    {
                        "id": a["id"],
                        "name": a["name"],
                        "tier": a["tier"],
                        "availability": avail["availability"],
                    }
                )

    reg = _registry()
    if domain:
        _add(sorted([a for a in reg if a["domain"] == domain], key=lambda a: a["tier"]))
    _add(sorted([a for a in reg if a["tier"] == 1], key=lambda a: a["tier"]))  # command
    _add(sorted([a for a in reg if a["tier"] == 0], key=lambda a: a["tier"]))  # apex
    return chain


def fleet_map() -> dict:
    nodes: List[dict] = []
    edges: List[dict] = []
    domains: Dict[str, dict] = {}
    for a in _registry():
        nodes.append(
            {
                "id": a["id"],
                "label": a["name"],
                "type": "agent",
                "domain": a["domain"],
                "tier": a["tier"],
            }
        )
        dom_id = f"domain:{a['domain']}"
        if dom_id not in domains:
            domains[dom_id] = {"id": dom_id, "label": a["domain"], "type": "domain"}
        edges.append({"source": dom_id, "target": a["id"], "relationship": "contains"})
    nodes.extend(domains.values())
    return {
        "nodes": nodes,
        "edges": edges,
        "node_count": len(nodes),
        "edge_count": len(edges),
    }


# ---------------------------------------------------------------------------
# Flask wiring
# ---------------------------------------------------------------------------


def _json(payload: Any, status: int = 200) -> Response:
    resp = jsonify(payload)
    resp.status_code = status
    resp.headers["X-Correlation-Id"] = _correlation_id()
    return resp


def _body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


_UI_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KoreNet Fleet Interaction</title>
<style>
 :root{--bg:#0b0f1a;--card:#131a2b;--fg:#e6e9f2;--mut:#8a93a6;--accent:#464feb;--line:#232b3f}
 *{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
 header{padding:20px 28px;border-bottom:1px solid var(--line)}header h1{font-size:19px;margin:0}
 .badge{font-size:11px;color:var(--accent);border:1px solid var(--accent);border-radius:20px;padding:2px 10px;margin-left:10px}
 main{padding:24px 28px;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
 .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}
 .card h2{font-size:14px;margin:0 0 6px}.card p{color:var(--mut);font-size:13px;margin:0 0 10px}
 code{background:#0d1424;border:1px solid var(--line);border-radius:6px;padding:2px 6px;font-size:12px;color:#9fb0ff}
</style></head><body>
<header><h1>KoreNet Fleet Interaction<span class="badge">10 features live</span></h1></header>
<main>
{% for f in features %}
 <div class="card"><h2>{{ f.title }}</h2><p>{{ f.desc }}</p><code>{{ f.api }}</code></div>
{% endfor %}
</main></body></html>"""

_FEATURES = [
    {
        "title": "Command centre",
        "desc": "Aggregate fleet command roll-up.",
        "api": "GET /api/fleet/command-centre",
    },
    {
        "title": "Health dashboard",
        "desc": "Per-agent + fleet health.",
        "api": "GET /api/fleet/health",
    },
    {
        "title": "Mission planner",
        "desc": "Create / assign / track missions.",
        "api": "POST /api/fleet/missions",
    },
    {
        "title": "Capability explorer",
        "desc": "Capability index.",
        "api": "GET /api/fleet/capabilities",
    },
    {
        "title": "Routing engine",
        "desc": "Capability + load aware routing.",
        "api": "POST /api/fleet/route",
    },
    {
        "title": "Workload balancing",
        "desc": "Rebalance recommendations.",
        "api": "GET /api/fleet/workload",
    },
    {
        "title": "Availability monitoring",
        "desc": "Heartbeat freshness posture.",
        "api": "GET /api/fleet/availability",
    },
    {
        "title": "Escalation engine",
        "desc": "Tiered escalation chain.",
        "api": "POST /api/fleet/escalate",
    },
    {
        "title": "Service directory",
        "desc": "Searchable agent directory.",
        "api": "GET /api/fleet/directory",
    },
    {
        "title": "Visual map",
        "desc": "Topology nodes + edges.",
        "api": "GET /api/fleet/map",
    },
]


def register_fleet_interaction(app: Flask, store: Optional[_Store] = None) -> _Store:
    """Mount the full fleet interaction feature set onto ``app``."""
    st = store or _STORE

    @app.route("/fleet/interaction", methods=["GET"])
    def fleet_interaction_home() -> Response:  # noqa: ANN202
        return Response(
            render_template_string(_UI_PAGE, features=_FEATURES), mimetype="text/html"
        )

    # heartbeat feed (real availability source) ------------------------
    @app.route("/api/fleet/heartbeat", methods=["POST"])
    def fleet_heartbeat() -> Response:  # noqa: ANN202
        body = _body()
        agent_id = str(body.get("agent_id", "")).strip()
        if not agent_id:
            return _json({"success": False, "error": "agent_id required"}, 400)
        if not _agent(agent_id):
            return _json(
                {
                    "success": False,
                    "error": f"unknown agent '{agent_id}' (not in fleet registry)",
                },
                404,
            )
        record = {
            "agent_id": agent_id,
            "at": _now_iso(),
            "status": str(body.get("status", "operational")),
            "load_pct": body.get("load_pct"),
            "active_tasks": body.get("active_tasks"),
        }
        st.put("heartbeats", agent_id, record)
        _log("heartbeat", agent_id=agent_id, status=record["status"])
        return _json({"success": True, "heartbeat": record})

    # 1. command centre ------------------------------------------------
    @app.route("/api/fleet/command-centre", methods=["GET"])
    def fleet_command_centre() -> Response:  # noqa: ANN202
        health = fleet_health(st)
        missions = st.get_all("missions")
        active = [
            m
            for m in missions.values()
            if m.get("status") not in {"completed", "cancelled"}
        ]
        alerts: List[dict] = []
        for row in health["agents"]:
            if row["availability"] in {"stale", "degraded"}:
                alerts.append(
                    {
                        "agent_id": row["agent_id"],
                        "issue": row["availability"],
                        "severity": "MEDIUM",
                    }
                )
        return _json(
            {
                "posture": health["posture"],
                "fleet_size": health["total_agents"],
                "health_rollup": health["rollup"],
                "active_missions": len(active),
                "alerts": alerts,
                "workload": workload_balance(st),
                "generated_at": _now_iso(),
            }
        )

    # 2. health dashboard ----------------------------------------------
    @app.route("/api/fleet/health", methods=["GET"])
    def fleet_health_ep() -> Response:  # noqa: ANN202
        return _json(fleet_health(st))

    # 3. mission planner -----------------------------------------------
    @app.route("/api/fleet/missions", methods=["POST"])
    def fleet_create_mission() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name"):
            return _json({"success": False, "error": "name required"}, 400)
        mission = {
            "id": _new_id("msn"),
            "name": body["name"],
            "objective": body.get("objective"),
            "required_capabilities": body.get("required_capabilities", []),
            "assignments": [],
            "status": "planned",
            "created_at": _now_iso(),
            "created_by": _viewer(),
            "history": [{"status": "planned", "at": _now_iso(), "by": _viewer()}],
        }
        # auto-suggest assignments per required capability
        for cap in mission["required_capabilities"]:
            routed = route_task(st, cap, str(body.get("criticality", "normal")))
            if routed.get("routed"):
                mission["assignments"].append(
                    {"capability": cap, "agent_id": routed["selected"]["id"]}
                )
        st.put("missions", mission["id"], mission)
        _log(
            "mission_created",
            mission_id=mission["id"],
            assignments=len(mission["assignments"]),
        )
        return _json({"success": True, "mission": mission}, 201)

    @app.route("/api/fleet/missions", methods=["GET"])
    def fleet_list_missions() -> Response:  # noqa: ANN202
        items = list(st.get_all("missions").values())
        return _json({"items": items, "count": len(items)})

    @app.route("/api/fleet/missions/<mission_id>", methods=["GET"])
    def fleet_get_mission(mission_id: str) -> Response:  # noqa: ANN202
        mission = st.get("missions", mission_id)
        if not mission:
            return _json({"success": False, "error": "not found"}, 404)
        return _json({"mission": mission})

    @app.route("/api/fleet/missions/<mission_id>/assign", methods=["POST"])
    def fleet_assign_mission(mission_id: str) -> Response:  # noqa: ANN202
        mission = st.get("missions", mission_id)
        if not mission:
            return _json({"success": False, "error": "not found"}, 404)
        body = _body()
        agent_id = str(body.get("agent_id", ""))
        if not _agent(agent_id):
            return _json(
                {"success": False, "error": f"unknown agent '{agent_id}'"}, 404
            )
        mission["assignments"].append(
            {"capability": body.get("capability"), "agent_id": agent_id}
        )
        st.put("missions", mission_id, mission)
        _log("mission_assigned", mission_id=mission_id, agent_id=agent_id)
        return _json({"success": True, "mission": mission})

    @app.route("/api/fleet/missions/<mission_id>/status", methods=["POST"])
    def fleet_mission_status(mission_id: str) -> Response:  # noqa: ANN202
        mission = st.get("missions", mission_id)
        if not mission:
            return _json({"success": False, "error": "not found"}, 404)
        allowed = {"planned", "active", "paused", "completed", "cancelled"}
        target = str(_body().get("status", "")).lower()
        if target not in allowed:
            return _json(
                {
                    "success": False,
                    "error": f"invalid status; allowed {sorted(allowed)}",
                },
                400,
            )
        mission["status"] = target
        mission.setdefault("history", []).append(
            {"status": target, "at": _now_iso(), "by": _viewer()}
        )
        st.put("missions", mission_id, mission)
        _log("mission_status", mission_id=mission_id, status=target)
        return _json({"success": True, "mission": mission})

    # 4. capability explorer -------------------------------------------
    @app.route("/api/fleet/capabilities", methods=["GET"])
    def fleet_capabilities() -> Response:  # noqa: ANN202
        index: Dict[str, List[str]] = {}
        for a in _registry():
            for cap in a["capabilities"]:
                index.setdefault(cap, []).append(a["id"])
        return _json(
            {
                "capability_count": len(index),
                "capabilities": dict(sorted(index.items())),
            }
        )

    @app.route("/api/fleet/capabilities/<capability>", methods=["GET"])
    def fleet_capability_agents(capability: str) -> Response:  # noqa: ANN202
        cap = capability.lower()
        agents = [
            {"id": a["id"], "name": a["name"], "domain": a["domain"], "tier": a["tier"]}
            for a in _registry()
            if cap in [c.lower() for c in a["capabilities"]]
        ]
        return _json({"capability": cap, "count": len(agents), "agents": agents})

    # 5. routing engine ------------------------------------------------
    @app.route("/api/fleet/route", methods=["POST"])
    def fleet_route() -> Response:  # noqa: ANN202
        body = _body()
        capability = body.get("capability")
        if not capability:
            return _json({"success": False, "error": "capability required"}, 400)
        result = route_task(st, capability, str(body.get("criticality", "normal")))
        status = 200 if result.get("routed") else 422
        return _json(result, status)

    # 6. workload balancing --------------------------------------------
    @app.route("/api/fleet/workload", methods=["GET"])
    def fleet_workload() -> Response:  # noqa: ANN202
        return _json(workload_balance(st))

    # 7. availability monitoring ---------------------------------------
    @app.route("/api/fleet/availability", methods=["GET"])
    def fleet_availability() -> Response:  # noqa: ANN202
        rows = [agent_availability(a["id"], st) for a in _registry()]
        stale = [r for r in rows if r["availability"] in {"stale", "unmonitored"}]
        return _json(
            {
                "stale_threshold_seconds": _STALE_AFTER_S,
                "agents": rows,
                "stale_count": len(stale),
                "generated_at": _now_iso(),
            }
        )

    # 8. escalation engine ---------------------------------------------
    @app.route("/api/fleet/escalate", methods=["POST"])
    def fleet_escalate() -> Response:  # noqa: ANN202
        body = _body()
        chain = escalation_chain(st, body.get("domain"))
        return _json(
            {
                "incident": body.get("incident", "unspecified"),
                "domain": body.get("domain"),
                "escalation_chain": chain,
                "primary": chain[0] if chain else None,
                "generated_at": _now_iso(),
            }
        )

    @app.route("/api/fleet/escalation/policy", methods=["GET"])
    def fleet_escalation_policy() -> Response:  # noqa: ANN202
        return _json(
            {
                "order": ["domain-specialist", "command (tier 1)", "apex (tier 0)"],
                "stale_threshold_seconds": _STALE_AFTER_S,
                "skips": "agents that are stale or degraded are skipped in the chain",
            }
        )

    # 9. service directory ---------------------------------------------
    @app.route("/api/fleet/directory", methods=["GET"])
    def fleet_directory() -> Response:  # noqa: ANN202
        q = (request.args.get("q") or "").lower()
        domain = (request.args.get("domain") or "").lower()
        capability = (request.args.get("capability") or "").lower()
        results = []
        for a in _registry():
            if domain and a["domain"] != domain:
                continue
            if capability and capability not in [c.lower() for c in a["capabilities"]]:
                continue
            if (
                q
                and q not in a["name"].lower()
                and q not in a["id"].lower()
                and not any(q in c for c in a["capabilities"])
            ):
                continue
            results.append(a)
        return _json({"count": len(results), "agents": results})

    # 10. visual map ---------------------------------------------------
    @app.route("/api/fleet/map", methods=["GET"])
    def fleet_map_ep() -> Response:  # noqa: ANN202
        return _json(fleet_map())

    _log(
        "fleet_interaction_registered",
        features=len(_FEATURES),
        fleet_size=len(_registry()),
    )
    return st
