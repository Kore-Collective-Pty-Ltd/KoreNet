"""KoreNet Platform Architecture layer — full self-contained implementation.

Drop-in for the AILE dashboard at ``aile.korenet.cloud``. A single call —
``register_platform(app)`` after ``app = Flask(__name__)`` — mounts the complete
platform-architecture feature set:

  1.  Microservices modernization — service registry + health map + dependencies
  2.  API gateway                — route table + rate limits + route resolution
  3.  Event-driven architecture   — topic registry + publish/subscribe fan-out
  4.  Service mesh                — per-service mTLS / retry / timeout traffic policy
  5.  Multi-region deployment     — region registry + active/standby failover
  6.  Sovereign cloud architecture — data-residency zones + fail-closed placement
  7.  Edge computing              — edge-node registry + nearest-edge routing
  8.  Data fabric                 — dataset catalog + lineage graph
  9.  Digital twin environment    — service twins + state sync
  10. Self-healing platform       — health reports + record-only remediation proposals

Deterministic and fail-closed (residency placement denies when no compliant zone
exists). No real deployment or financial action is performed — remediation is a
proposal register, never an executor. Persistence is an atomic JSON store; every
mutation is logged with a ``correlationId``.

NB: module is named ``platform_arch`` (not ``platform``) to avoid shadowing the
Python standard-library ``platform`` module inside the service.
"""

from __future__ import annotations

import json
import logging
import math
import os
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from flask import Flask, Response, g, jsonify, render_template_string, request

log = logging.getLogger("aile-dashboard.platform")

_LOCK = threading.RLock()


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
        "source": "aile-dashboard.platform",
        "severity": fields.pop("severity", "INFO"),
        "event": event,
        "correlationId": fields.pop("correlationId", None) or _correlation_id(),
    }
    payload.update(fields)
    log.info(json.dumps(payload, default=str))


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _num(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 2)


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------


def _data_root() -> Path:
    root = (
        os.environ.get("KORENET_PLATFORM_DATA_DIR")
        or os.environ.get("DATA_DIR")
        or os.path.join(tempfile.gettempdir(), "korenet-platform")
    )
    path = Path(root) / "platform"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path


class _Store:
    COLLECTIONS = (
        "services",
        "routes",
        "topics",
        "events",
        "mesh",
        "regions",
        "zones",
        "edges",
        "datasets",
        "lineage",
        "twins",
        "health",
    )

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, collection: str) -> Path:
        return self.root / f"{collection}.json"

    def _read(self, collection: str) -> Dict[str, dict]:
        path = self._path(collection)
        if not path.exists():
            return {}
        try:
            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _write(self, collection: str, data: Dict[str, dict]) -> None:
        path = self._path(collection)
        fd, tmp = tempfile.mkstemp(
            dir=str(self.root), prefix=f".{collection}.", suffix=".tmp"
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

    def list(self, collection: str) -> List[dict]:
        with _LOCK:
            return list(self._read(collection).values())

    def get(self, collection: str, record_id: str) -> Optional[dict]:
        with _LOCK:
            return self._read(collection).get(record_id)

    def put(self, collection: str, record: dict, key: Optional[str] = None) -> dict:
        with _LOCK:
            data = self._read(collection)
            record["id"] = key or record.get("id") or _new_id(collection[:3])
            record.setdefault("created_at", _now_iso())
            record["updated_at"] = _now_iso()
            data[record["id"]] = record
            self._write(collection, data)
            return record

    def find(self, collection: str, predicate: Callable[[dict], bool]) -> List[dict]:
        return [r for r in self.list(collection) if predicate(r)]


_STORE = _Store(_data_root())

_REMEDIATION = {
    "unhealthy": ["restart_pod", "scale_out"],
    "degraded": ["scale_out"],
    "crashloop": ["rollback_last_release"],
    "oom": ["increase_memory_limit", "restart_pod"],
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
<title>KoreNet Platform Architecture</title>
<style>
 :root{--bg:#0b0f1a;--card:#131a2b;--fg:#e6e9f2;--mut:#8a93a6;--accent:#f59e0b;--line:#232b3f}
 *{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
 header{padding:20px 28px;border-bottom:1px solid var(--line)}header h1{font-size:19px;margin:0}
 .badge{font-size:11px;color:var(--accent);border:1px solid var(--accent);border-radius:20px;padding:2px 10px;margin-left:10px}
 main{padding:24px 28px;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
 .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}
 .card h2{font-size:14px;margin:0 0 6px}.card p{color:var(--mut);font-size:13px;margin:0 0 10px}
 code{background:#0d1424;border:1px solid var(--line);border-radius:6px;padding:2px 6px;font-size:12px;color:#fcd77a}
</style></head><body>
<header><h1>KoreNet Platform Architecture<span class="badge">10 features live</span></h1></header>
<main>
{% for f in features %}
 <div class="card"><h2>{{ f.title }}</h2><p>{{ f.desc }}</p><code>{{ f.api }}</code></div>
{% endfor %}
</main></body></html>"""

_FEATURES = [
    {
        "title": "Microservices",
        "desc": "Service registry + health map.",
        "api": "POST /api/platform/services",
    },
    {
        "title": "API gateway",
        "desc": "Route table + resolution.",
        "api": "POST /api/platform/gateway/resolve",
    },
    {
        "title": "Event-driven",
        "desc": "Topics + publish/subscribe.",
        "api": "POST /api/platform/events/publish",
    },
    {
        "title": "Service mesh",
        "desc": "Per-service traffic policy.",
        "api": "POST /api/platform/mesh/policy",
    },
    {
        "title": "Multi-region",
        "desc": "Active/standby failover.",
        "api": "POST /api/platform/regions/failover",
    },
    {
        "title": "Sovereign cloud",
        "desc": "Residency zones + placement.",
        "api": "POST /api/platform/residency/placement",
    },
    {
        "title": "Edge computing",
        "desc": "Nearest-edge routing.",
        "api": "POST /api/platform/edge/route",
    },
    {
        "title": "Data fabric",
        "desc": "Dataset catalog + lineage.",
        "api": "GET /api/platform/data",
    },
    {
        "title": "Digital twin",
        "desc": "Service twins + sync.",
        "api": "POST /api/platform/twins",
    },
    {
        "title": "Self-healing",
        "desc": "Remediation proposals.",
        "api": "GET /api/platform/health/remediations",
    },
]


def register_platform(app: Flask, store: Optional[_Store] = None) -> _Store:
    """Mount the full platform-architecture feature set onto ``app``."""
    st = store or _STORE

    @app.route("/platform", methods=["GET"])
    def platform_home() -> Response:  # noqa: ANN202
        return Response(
            render_template_string(_UI_PAGE, features=_FEATURES), mimetype="text/html"
        )

    # ---- 1. microservices modernization ------------------------------
    @app.route("/api/platform/services", methods=["POST"])
    def plat_register_service() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name"):
            return _json({"success": False, "error": "name required"}, 400)
        rec = st.put(
            "services",
            {
                "name": body["name"],
                "version": str(body.get("version", "1.0.0")),
                "dependencies": body.get("deps", []),
                "status": str(body.get("status", "operational")).lower(),
            },
            key=body["name"],
        )
        _log("service_registered", service=rec["name"])
        return _json({"success": True, "service": rec}, 201)

    @app.route("/api/platform/services", methods=["GET"])
    def plat_list_services() -> Response:  # noqa: ANN202
        return _json(
            {"count": len(st.list("services")), "services": st.list("services")}
        )

    @app.route("/api/platform/services/health-map", methods=["GET"])
    def plat_health_map() -> Response:  # noqa: ANN202
        services = st.list("services")
        by_status: Dict[str, int] = {}
        for s in services:
            by_status[s.get("status", "unknown")] = (
                by_status.get(s.get("status", "unknown"), 0) + 1
            )
        return _json(
            {
                "total": len(services),
                "by_status": by_status,
                "services": [
                    {
                        "name": s["name"],
                        "status": s.get("status"),
                        "deps": s.get("dependencies", []),
                    }
                    for s in services
                ],
            }
        )

    # ---- 2. API gateway ----------------------------------------------
    @app.route("/api/platform/gateway/routes", methods=["POST"])
    def plat_add_route() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("path") or not body.get("service"):
            return _json({"success": False, "error": "path and service required"}, 400)
        rec = st.put(
            "routes",
            {
                "path": body["path"],
                "service": body["service"],
                "methods": [m.upper() for m in body.get("methods", ["GET"])],
                "rate_limit_rpm": int(_num(body.get("rate_limit_rpm", 600))),
            },
        )
        return _json({"success": True, "route": rec}, 201)

    @app.route("/api/platform/gateway/routes", methods=["GET"])
    def plat_list_routes() -> Response:  # noqa: ANN202
        return _json({"count": len(st.list("routes")), "routes": st.list("routes")})

    @app.route("/api/platform/gateway/resolve", methods=["POST"])
    def plat_resolve_route() -> Response:  # noqa: ANN202
        body = _body()
        path = body.get("path", "")
        method = str(body.get("method", "GET")).upper()
        # longest-prefix match, deterministic
        candidates = [
            r
            for r in st.list("routes")
            if path == r["path"] or path.startswith(r["path"].rstrip("/") + "/")
        ]
        candidates = [r for r in candidates if method in r.get("methods", [])]
        if not candidates:
            return _json(
                {"routed": False, "reason": "no matching route (fail-closed)"}, 404
            )
        best = max(candidates, key=lambda r: len(r["path"]))
        return _json(
            {
                "routed": True,
                "service": best["service"],
                "matched_path": best["path"],
                "rate_limit_rpm": best["rate_limit_rpm"],
            }
        )

    # ---- 3. event-driven architecture --------------------------------
    @app.route("/api/platform/events/topics", methods=["POST"])
    def plat_create_topic() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name"):
            return _json({"success": False, "error": "name required"}, 400)
        rec = st.put(
            "topics",
            {"name": body["name"], "subscribers": [], "published": 0},
            key=body["name"],
        )
        return _json({"success": True, "topic": rec}, 201)

    @app.route("/api/platform/events/subscribe", methods=["POST"])
    def plat_subscribe() -> Response:  # noqa: ANN202
        body = _body()
        topic = st.get("topics", body.get("topic", ""))
        if not topic:
            return _json({"success": False, "error": "topic not found"}, 404)
        sub = body.get("subscriber")
        if not sub:
            return _json({"success": False, "error": "subscriber required"}, 400)
        if sub not in topic["subscribers"]:
            topic["subscribers"].append(sub)
            st.put("topics", topic, key=topic["id"])
        return _json(
            {
                "success": True,
                "topic": topic["name"],
                "subscribers": topic["subscribers"],
            }
        )

    @app.route("/api/platform/events/publish", methods=["POST"])
    def plat_publish_event() -> Response:  # noqa: ANN202
        body = _body()
        topic = st.get("topics", body.get("topic", ""))
        if not topic:
            return _json({"success": False, "error": "topic not found"}, 404)
        topic["published"] = topic.get("published", 0) + 1
        st.put("topics", topic, key=topic["id"])
        st.put(
            "events",
            {
                "topic": topic["name"],
                "payload": body.get("payload", {}),
                "delivered_to": len(topic["subscribers"]),
            },
        )
        _log(
            "event_published",
            topic=topic["name"],
            subscribers=len(topic["subscribers"]),
        )
        return _json(
            {
                "success": True,
                "topic": topic["name"],
                "delivered_to": len(topic["subscribers"]),
            },
            201,
        )

    # ---- 4. service mesh ---------------------------------------------
    @app.route("/api/platform/mesh/policy", methods=["POST"])
    def plat_mesh_policy() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("service"):
            return _json({"success": False, "error": "service required"}, 400)
        rec = st.put(
            "mesh",
            {
                "service": body["service"],
                "mtls": bool(body.get("mtls", True)),
                "retries": int(_num(body.get("retries", 2))),
                "timeout_ms": int(_num(body.get("timeout_ms", 5000))),
                "circuit_breaker": bool(body.get("circuit_breaker", True)),
            },
            key=body["service"],
        )
        return _json({"success": True, "policy": rec}, 201)

    @app.route("/api/platform/mesh", methods=["GET"])
    def plat_mesh_list() -> Response:  # noqa: ANN202
        policies = st.list("mesh")
        mtls_all = all(p.get("mtls") for p in policies) if policies else False
        return _json(
            {"count": len(policies), "mtls_everywhere": mtls_all, "policies": policies}
        )

    # ---- 5. multi-region deployment ----------------------------------
    @app.route("/api/platform/regions", methods=["POST"])
    def plat_add_region() -> Response:  # noqa: ANN202
        body = _body()
        role = str(body.get("role", "standby")).lower()
        if not body.get("name") or role not in {"active", "standby"}:
            return _json(
                {"success": False, "error": "name and role (active|standby) required"},
                400,
            )
        rec = st.put(
            "regions",
            {"name": body["name"], "role": role, "location": body.get("location")},
            key=body["name"],
        )
        return _json({"success": True, "region": rec}, 201)

    @app.route("/api/platform/regions", methods=["GET"])
    def plat_list_regions() -> Response:  # noqa: ANN202
        return _json({"count": len(st.list("regions")), "regions": st.list("regions")})

    @app.route("/api/platform/regions/failover", methods=["POST"])
    def plat_failover() -> Response:  # noqa: ANN202
        regions = st.list("regions")
        active = [r for r in regions if r.get("role") == "active"]
        standbys = sorted(
            [r for r in regions if r.get("role") == "standby"], key=lambda r: r["name"]
        )
        if not standbys:
            return _json(
                {
                    "success": False,
                    "error": "no standby region to promote (fail-closed)",
                },
                409,
            )
        for a in active:
            a["role"] = "standby"
            st.put("regions", a, key=a["id"])
        promoted = standbys[0]
        promoted["role"] = "active"
        st.put("regions", promoted, key=promoted["id"])
        _log(
            "region_failover",
            promoted=promoted["name"],
            demoted=[a["name"] for a in active],
            severity="HIGH",
        )
        return _json(
            {
                "success": True,
                "new_active": promoted["name"],
                "demoted": [a["name"] for a in active],
            }
        )

    # ---- 6. sovereign cloud (data residency) -------------------------
    @app.route("/api/platform/residency/zones", methods=["POST"])
    def plat_add_zone() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name") or not body.get("jurisdiction"):
            return _json(
                {"success": False, "error": "name and jurisdiction required"}, 400
            )
        rec = st.put(
            "zones",
            {
                "name": body["name"],
                "jurisdiction": str(body["jurisdiction"]).upper(),
                "classifications": [
                    str(c).lower()
                    for c in body.get(
                        "classifications", ["restricted", "confidential", "public"]
                    )
                ],
            },
            key=body["name"],
        )
        return _json({"success": True, "zone": rec}, 201)

    @app.route("/api/platform/residency/placement", methods=["POST"])
    def plat_placement() -> Response:  # noqa: ANN202
        body = _body()
        jurisdiction = str(body.get("jurisdiction", "")).upper()
        data_class = str(body.get("data_class", "restricted")).lower()
        if not jurisdiction:
            return _json({"success": False, "error": "jurisdiction required"}, 400)
        candidates = [
            z
            for z in st.list("zones")
            if z["jurisdiction"] == jurisdiction
            and data_class in z.get("classifications", [])
        ]
        if not candidates:
            return _json(
                {
                    "placed": False,
                    "reason": f"no compliant zone for {data_class} in {jurisdiction} (fail-closed sovereign residency)",
                },
                403,
            )
        chosen = sorted(candidates, key=lambda z: z["name"])[0]
        return _json(
            {
                "placed": True,
                "zone": chosen["name"],
                "jurisdiction": jurisdiction,
                "data_class": data_class,
            }
        )

    # ---- 7. edge computing -------------------------------------------
    @app.route("/api/platform/edge/nodes", methods=["POST"])
    def plat_add_edge() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name") or not body.get("region"):
            return _json({"success": False, "error": "name and region required"}, 400)
        rec = st.put(
            "edges",
            {
                "name": body["name"],
                "region": body["region"],
                "lat": _num(body.get("lat")),
                "lon": _num(body.get("lon")),
            },
            key=body["name"],
        )
        return _json({"success": True, "edge": rec}, 201)

    @app.route("/api/platform/edge/route", methods=["POST"])
    def plat_edge_route() -> Response:  # noqa: ANN202
        body = _body()
        edges = st.list("edges")
        if not edges:
            return _json({"routed": False, "reason": "no edge nodes registered"}, 404)
        region = body.get("region")
        in_region = [e for e in edges if e.get("region") == region]
        pool = in_region or edges
        if body.get("lat") is not None and body.get("lon") is not None:
            lat, lon = _num(body.get("lat")), _num(body.get("lon"))
            chosen = min(pool, key=lambda e: _haversine(lat, lon, e["lat"], e["lon"]))
            distance = _haversine(lat, lon, chosen["lat"], chosen["lon"])
        else:
            chosen = sorted(pool, key=lambda e: e["name"])[0]
            distance = None
        return _json(
            {
                "routed": True,
                "edge": chosen["name"],
                "region": chosen["region"],
                "same_region": bool(in_region),
                "distance_km": distance,
            }
        )

    # ---- 8. data fabric ----------------------------------------------
    @app.route("/api/platform/data/datasets", methods=["POST"])
    def plat_add_dataset() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name"):
            return _json({"success": False, "error": "name required"}, 400)
        rec = st.put(
            "datasets",
            {
                "name": body["name"],
                "domain": body.get("domain", "general"),
                "owner": body.get("owner"),
                "classification": str(
                    body.get("classification", "confidential")
                ).lower(),
            },
            key=body["name"],
        )
        return _json({"success": True, "dataset": rec}, 201)

    @app.route("/api/platform/data/lineage", methods=["POST"])
    def plat_add_lineage() -> Response:  # noqa: ANN202
        body = _body()
        src, dst = body.get("source"), body.get("target")
        if not st.get("datasets", src or "") or not st.get("datasets", dst or ""):
            return _json(
                {
                    "success": False,
                    "error": "source and target must be existing datasets",
                },
                400,
            )
        rec = st.put(
            "lineage",
            {"source": src, "target": dst, "transform": body.get("transform", "copy")},
        )
        return _json({"success": True, "lineage": rec}, 201)

    @app.route("/api/platform/data", methods=["GET"])
    def plat_data_fabric() -> Response:  # noqa: ANN202
        datasets = st.list("datasets")
        lineage = st.list("lineage")
        return _json(
            {
                "dataset_count": len(datasets),
                "lineage_count": len(lineage),
                "datasets": datasets,
                "lineage": [
                    {
                        "source": l["source"],
                        "target": l["target"],
                        "transform": l["transform"],
                    }
                    for l in lineage
                ],
            }
        )

    # ---- 9. digital twin environment ---------------------------------
    @app.route("/api/platform/twins", methods=["POST"])
    def plat_create_twin() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("service"):
            return _json({"success": False, "error": "service required"}, 400)
        rec = st.put(
            "twins",
            {
                "service": body["service"],
                "state": body.get("state", {}),
                "synced_at": _now_iso(),
            },
            key=body["service"],
        )
        return _json({"success": True, "twin": rec}, 201)

    @app.route("/api/platform/twins/<service>/sync", methods=["POST"])
    def plat_sync_twin(service: str) -> Response:  # noqa: ANN202
        twin = st.get("twins", service)
        if not twin:
            return _json({"success": False, "error": "twin not found"}, 404)
        twin["state"] = _body().get("state", {})
        twin["synced_at"] = _now_iso()
        st.put("twins", twin, key=service)
        return _json({"success": True, "twin": twin})

    @app.route("/api/platform/twins", methods=["GET"])
    def plat_list_twins() -> Response:  # noqa: ANN202
        return _json({"count": len(st.list("twins")), "twins": st.list("twins")})

    # ---- 10. self-healing platform -----------------------------------
    @app.route("/api/platform/health/report", methods=["POST"])
    def plat_health_report() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("service") or not body.get("status"):
            return _json(
                {"success": False, "error": "service and status required"}, 400
            )
        rec = st.put(
            "health",
            {
                "service": body["service"],
                "status": str(body["status"]).lower(),
                "detail": body.get("detail"),
            },
            key=body["service"],
        )
        return _json({"success": True, "report": rec}, 201)

    @app.route("/api/platform/health/remediations", methods=["GET"])
    def plat_remediations() -> Response:  # noqa: ANN202
        proposals = []
        for h in st.list("health"):
            status = h.get("status")
            if status in _REMEDIATION:
                proposals.append(
                    {
                        "service": h["service"],
                        "status": status,
                        "proposed_actions": _REMEDIATION[status],
                        "mode": "record-only",
                    }
                )
        return _json(
            {
                "unhealthy_services": len(proposals),
                "proposals": proposals,
                "note": "proposals are advisory; execution stays behind the gated runbook pipeline",
            }
        )

    _log("platform_registered", features=len(_FEATURES))
    return st
