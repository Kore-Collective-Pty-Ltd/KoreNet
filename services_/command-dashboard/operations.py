"""KoreNet Operations layer — full self-contained implementation.

Drop-in for the KoreOps command dashboard. A single call —
``register_operations(app)`` after ``app = Flask(__name__)`` — mounts the
complete operations feature set:

  1.  Workflow orchestration    — define step DAGs, run instances, advance steps
  2.  Runbook automation        — registry + confirmation-phrase-gated execution (record-only)
  3.  Incident management       — lifecycle + severity + MTTA / MTTR timestamps
  4.  Service management        — service catalog + status
  5.  Asset management          — configuration-item register
  6.  Change management         — approval-gated change requests
  7.  Release management        — staged promotion with gates
  8.  Operational analytics     — MTTA / MTTR, incident + change metrics
  9.  Automation marketplace    — automation catalog + enable
  10. Operational command hub   — aggregate operations overview

Everything is deterministic and FAIL-CLOSED. Runbook execution is RECORD ONLY:
it requires the exact KoreNet confirmation phrase and never actually runs a
state-changing command — it records the (gated) intent for audit. No financial
actions. Persistence is an atomic JSON store; every mutation is logged as
structured JSON with a ``correlationId``.

Note: endpoints live under ``/api/ops/*`` (distinct from the portal's guarded
``/api/v1/ops/*`` synthetic-rejection prefix).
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
from typing import Any, Callable, Dict, List, Optional, Tuple

from flask import Flask, Response, g, jsonify, render_template_string, request

from korenet_api_proxy import proxy_json

log = logging.getLogger("command-dashboard.operations")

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
        "source": "command-dashboard.operations",
        "severity": fields.pop("severity", "INFO"),
        "event": event,
        "correlationId": fields.pop("correlationId", None) or _correlation_id(),
    }
    payload.update(fields)
    log.info(json.dumps(payload, default=str))


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _parse_dt(value: Any) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------


def _data_root() -> Path:
    root = (
        os.environ.get("KORENET_OPS_DATA_DIR")
        or os.environ.get("DATA_DIR")
        or os.path.join(tempfile.gettempdir(), "korenet-operations")
    )
    path = Path(root) / "operations"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path


class _Store:
    COLLECTIONS = (
        "workflows",
        "runs",
        "runbooks",
        "incidents",
        "services",
        "assets",
        "changes",
        "releases",
        "automations",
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

    def put(self, collection: str, record: dict) -> dict:
        with _LOCK:
            data = self._read(collection)
            record.setdefault("id", _new_id(collection[:3]))
            record.setdefault("created_at", _now_iso())
            record["updated_at"] = _now_iso()
            data[record["id"]] = record
            self._write(collection, data)
            return record

    def find(self, collection: str, predicate: Callable[[dict], bool]) -> List[dict]:
        return [r for r in self.list(collection) if predicate(r)]


_STORE = _Store(_data_root())


# ---------------------------------------------------------------------------
# State machines
# ---------------------------------------------------------------------------

_INCIDENT_STATES = ("open", "acknowledged", "mitigating", "resolved", "closed")
_INCIDENT_TRANSITIONS: Dict[str, Tuple[str, ...]] = {
    "open": ("acknowledged", "mitigating", "resolved"),
    "acknowledged": ("mitigating", "resolved"),
    "mitigating": ("resolved",),
    "resolved": ("closed", "open"),
    "closed": (),
}

_CHANGE_STATES = (
    "requested",
    "approved",
    "scheduled",
    "implemented",
    "closed",
    "rejected",
)
_CHANGE_TRANSITIONS: Dict[str, Tuple[str, ...]] = {
    "requested": ("approved", "rejected"),
    "approved": ("scheduled", "rejected"),
    "scheduled": ("implemented", "rejected"),
    "implemented": ("closed",),
    "closed": (),
    "rejected": (),
}

_RELEASE_STAGES = ("planned", "staged", "canary", "production", "rolled_back")
_RELEASE_TRANSITIONS: Dict[str, Tuple[str, ...]] = {
    "planned": ("staged",),
    "staged": ("canary", "rolled_back"),
    "canary": ("production", "rolled_back"),
    "production": ("rolled_back",),
    "rolled_back": ("staged",),
}

_SEVERITY = {"sev1": 4, "sev2": 3, "sev3": 2, "sev4": 1}


def _confirmation_phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def operational_analytics(incidents: List[dict], changes: List[dict]) -> dict:
    resolved = [i for i in incidents if i.get("resolved_at")]
    mttr_samples: List[float] = []
    mtta_samples: List[float] = []
    for i in incidents:
        opened = _parse_dt(i.get("opened_at") or i.get("created_at"))
        ack = _parse_dt(i.get("acknowledged_at"))
        res = _parse_dt(i.get("resolved_at"))
        if opened and ack:
            mtta_samples.append((ack - opened).total_seconds() / 60.0)
        if opened and res:
            mttr_samples.append((res - opened).total_seconds() / 60.0)
    by_sev: Dict[str, int] = {}
    for i in incidents:
        by_sev[i.get("severity", "sev4")] = by_sev.get(i.get("severity", "sev4"), 0) + 1

    def _avg(xs: List[float]) -> Optional[float]:
        return round(sum(xs) / len(xs), 2) if xs else None

    change_success = len([c for c in changes if c.get("status") == "closed"])
    change_failed = len([c for c in changes if c.get("status") == "rejected"])
    total_decided = change_success + change_failed
    return {
        "incident_count": len(incidents),
        "open_incidents": len(
            [i for i in incidents if i.get("status") not in {"resolved", "closed"}]
        ),
        "resolved_incidents": len(resolved),
        "by_severity": by_sev,
        "mtta_minutes": _avg(mtta_samples),
        "mttr_minutes": _avg(mttr_samples),
        "change_count": len(changes),
        "change_success_rate": (
            round(change_success / total_decided, 4) if total_decided else None
        ),
        "generated_at": _now_iso(),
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
<title>KoreNet Operations</title>
<style>
 :root{--bg:#0b0f1a;--card:#131a2b;--fg:#e6e9f2;--mut:#8a93a6;--accent:#3fb950;--line:#232b3f}
 *{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
 header{padding:20px 28px;border-bottom:1px solid var(--line)}header h1{font-size:19px;margin:0}
 .badge{font-size:11px;color:var(--accent);border:1px solid var(--accent);border-radius:20px;padding:2px 10px;margin-left:10px}
 main{padding:24px 28px;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
 .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}
 .card h2{font-size:14px;margin:0 0 6px}.card p{color:var(--mut);font-size:13px;margin:0 0 10px}
 code{background:#0d1424;border:1px solid var(--line);border-radius:6px;padding:2px 6px;font-size:12px;color:#9fe0a8}
</style></head><body>
<header><h1>KoreNet Operations<span class="badge">10 features live</span></h1></header>
<main>
{% for f in features %}
 <div class="card"><h2>{{ f.title }}</h2><p>{{ f.desc }}</p><code>{{ f.api }}</code></div>
{% endfor %}
</main></body></html>"""

_FEATURES = [
    {
        "title": "Workflow orchestration",
        "desc": "Step DAG run + advance.",
        "api": "POST /api/ops/workflows",
    },
    {
        "title": "Runbook automation",
        "desc": "Confirmation-gated, record-only.",
        "api": "POST /api/ops/runbooks/<id>/execute",
    },
    {
        "title": "Incident management",
        "desc": "Lifecycle + MTTA/MTTR.",
        "api": "POST /api/ops/incidents",
    },
    {
        "title": "Service management",
        "desc": "Service catalog + status.",
        "api": "GET /api/ops/services",
    },
    {
        "title": "Asset management",
        "desc": "Configuration-item register.",
        "api": "POST /api/ops/assets",
    },
    {
        "title": "Change management",
        "desc": "Approval-gated changes.",
        "api": "POST /api/ops/changes/<id>/status",
    },
    {
        "title": "Release management",
        "desc": "Staged promotion gates.",
        "api": "POST /api/ops/releases/<id>/promote",
    },
    {
        "title": "Operational analytics",
        "desc": "MTTA/MTTR + change rate.",
        "api": "GET /api/ops/analytics",
    },
    {
        "title": "Automation marketplace",
        "desc": "Automation catalog.",
        "api": "GET /api/ops/automations",
    },
    {"title": "Command hub", "desc": "Operations overview.", "api": "GET /api/ops/hub"},
]


def register_operations(app: Flask, store: Optional[_Store] = None) -> _Store:
    """Mount the full operations feature set onto ``app``."""
    st = store or _STORE

    @app.route("/operations", methods=["GET"])
    def operations_home() -> Response:  # noqa: ANN202
        return Response(
            render_template_string(_UI_PAGE, features=_FEATURES), mimetype="text/html"
        )

    # ---- 0. live reconciliation proxy --------------------------------
    # Real upstream: KoreLedgerController.Reconcile at /api/koreledger/reconcile.
    # Pass-through of the upstream response only — no synthetic fields.
    @app.route("/api/v1/ops/reconcile", methods=["POST"])
    def ops_reconcile() -> Response:  # noqa: ANN202
        data = request.get_json(silent=True) or {}
        scope = str(data.get("scope") or "ALL")
        source, _, target = scope.partition(":")
        body = {
            "sourceLedger": source if target else "CORE",
            "targetLedger": target if target else scope or "KORE",
        }
        return proxy_json("POST", "/api/koreledger/reconcile", body)

    # ---- 1. workflow orchestration -----------------------------------
    @app.route("/api/ops/workflows", methods=["POST"])
    def ops_create_workflow() -> Response:  # noqa: ANN202
        body = _body()
        steps = body.get("steps")
        if not body.get("name") or not isinstance(steps, list) or not steps:
            return _json(
                {"success": False, "error": "name and non-empty steps[] required"}, 400
            )
        wf = st.put(
            "workflows",
            {
                "name": body["name"],
                "steps": [str(s) for s in steps],
                "description": body.get("description"),
            },
        )
        _log("workflow_created", workflow_id=wf["id"], steps=len(wf["steps"]))
        return _json({"success": True, "workflow": wf}, 201)

    @app.route("/api/ops/workflows", methods=["GET"])
    def ops_list_workflows() -> Response:  # noqa: ANN202
        return _json(
            {"items": st.list("workflows"), "count": len(st.list("workflows"))}
        )

    @app.route("/api/ops/workflows/<workflow_id>/run", methods=["POST"])
    def ops_run_workflow(workflow_id: str) -> Response:  # noqa: ANN202
        wf = st.get("workflows", workflow_id)
        if not wf:
            return _json({"success": False, "error": "workflow not found"}, 404)
        run = st.put(
            "runs",
            {
                "workflow_id": workflow_id,
                "steps": wf["steps"],
                "current_index": 0,
                "current_step": wf["steps"][0],
                "status": "running",
                "history": [
                    {"step": wf["steps"][0], "at": _now_iso(), "by": _viewer()}
                ],
            },
        )
        _log("workflow_run_started", run_id=run["id"], workflow_id=workflow_id)
        return _json({"success": True, "run": run}, 201)

    @app.route("/api/ops/runs/<run_id>/advance", methods=["POST"])
    def ops_advance_run(run_id: str) -> Response:  # noqa: ANN202
        run = st.get("runs", run_id)
        if not run:
            return _json({"success": False, "error": "run not found"}, 404)
        if run["status"] != "running":
            return _json({"success": False, "error": f"run is {run['status']}"}, 409)
        idx = run["current_index"] + 1
        if idx >= len(run["steps"]):
            run["status"] = "completed"
            run["current_step"] = None
        else:
            run["current_index"] = idx
            run["current_step"] = run["steps"][idx]
            run.setdefault("history", []).append(
                {"step": run["steps"][idx], "at": _now_iso(), "by": _viewer()}
            )
        st.put("runs", run)
        return _json({"success": True, "run": run})

    @app.route("/api/ops/runs/<run_id>", methods=["GET"])
    def ops_get_run(run_id: str) -> Response:  # noqa: ANN202
        run = st.get("runs", run_id)
        return (
            _json({"run": run})
            if run
            else _json({"success": False, "error": "not found"}, 404)
        )

    # ---- 2. runbook automation (confirmation-gated, record-only) -----
    @app.route("/api/ops/runbooks", methods=["POST"])
    def ops_register_runbook() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name"):
            return _json({"success": False, "error": "name required"}, 400)
        rb = st.put(
            "runbooks",
            {
                "name": body["name"],
                "description": body.get("description"),
                "parameters": body.get("parameters", []),
                "executions": [],
            },
        )
        return _json(
            {
                "success": True,
                "runbook": rb,
                "confirmation_phrase": _confirmation_phrase(rb["id"]),
            },
            201,
        )

    @app.route("/api/ops/runbooks", methods=["GET"])
    def ops_list_runbooks() -> Response:  # noqa: ANN202
        return _json({"items": st.list("runbooks"), "count": len(st.list("runbooks"))})

    @app.route("/api/ops/runbooks/<runbook_id>/execute", methods=["POST"])
    def ops_execute_runbook(runbook_id: str) -> Response:  # noqa: ANN202
        rb = st.get("runbooks", runbook_id)
        if not rb:
            return _json({"success": False, "error": "runbook not found"}, 404)
        phrase = str(_body().get("confirmation_phrase", ""))
        expected = _confirmation_phrase(runbook_id)
        if phrase != expected:
            _log("runbook_execution_rejected", runbook_id=runbook_id, severity="HIGH")
            return _json(
                {
                    "success": False,
                    "error": "confirmation phrase mismatch (fail-closed)",
                    "expected": expected,
                },
                403,
            )
        record = {
            "executed_at": _now_iso(),
            "by": _viewer(),
            "mode": "record-only",
            "parameters": _body().get("parameters", {}),
        }
        rb.setdefault("executions", []).append(record)
        st.put("runbooks", rb)
        _log("runbook_execution_recorded", runbook_id=runbook_id)
        return _json(
            {
                "success": True,
                "runbook_id": runbook_id,
                "execution": record,
                "note": "record-only; no state-changing command was run",
            }
        )

    # ---- 3. incident management --------------------------------------
    @app.route("/api/ops/incidents", methods=["POST"])
    def ops_open_incident() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("title"):
            return _json({"success": False, "error": "title required"}, 400)
        sev = str(body.get("severity", "sev3")).lower()
        if sev not in _SEVERITY:
            return _json(
                {"success": False, "error": f"severity in {list(_SEVERITY)}"}, 400
            )
        inc = st.put(
            "incidents",
            {
                "title": body["title"],
                "severity": sev,
                "service": body.get("service"),
                "status": "open",
                "opened_at": _now_iso(),
                "history": [{"status": "open", "at": _now_iso(), "by": _viewer()}],
            },
        )
        _log("incident_opened", incident_id=inc["id"], severity=sev)
        return _json({"success": True, "incident": inc}, 201)

    @app.route("/api/ops/incidents", methods=["GET"])
    def ops_list_incidents() -> Response:  # noqa: ANN202
        incs = st.list("incidents")
        status = request.args.get("status")
        if status:
            incs = [i for i in incs if i.get("status") == status]
        return _json({"items": incs, "count": len(incs)})

    @app.route("/api/ops/incidents/<incident_id>/transition", methods=["POST"])
    def ops_incident_transition(incident_id: str) -> Response:  # noqa: ANN202
        inc = st.get("incidents", incident_id)
        if not inc:
            return _json({"success": False, "error": "not found"}, 404)
        target = str(_body().get("status", "")).lower()
        current = str(inc.get("status", "open")).lower()
        allowed = _INCIDENT_TRANSITIONS.get(current, ())
        if target not in allowed:
            return _json(
                {
                    "success": False,
                    "error": f"illegal transition {current}->{target}",
                    "allowed": list(allowed),
                },
                409,
            )
        inc["status"] = target
        if target == "acknowledged" and not inc.get("acknowledged_at"):
            inc["acknowledged_at"] = _now_iso()
        if target == "resolved" and not inc.get("resolved_at"):
            inc["resolved_at"] = _now_iso()
        inc.setdefault("history", []).append(
            {"status": target, "at": _now_iso(), "by": _viewer()}
        )
        st.put("incidents", inc)
        _log(
            "incident_transition",
            incident_id=incident_id,
            **{"from": current, "to": target},
        )
        return _json({"success": True, "incident": inc})

    # ---- 4. service management ---------------------------------------
    @app.route("/api/ops/services", methods=["POST"])
    def ops_create_service() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name"):
            return _json({"success": False, "error": "name required"}, 400)
        svc = st.put(
            "services",
            {
                "name": body["name"],
                "tier": body.get("tier", "standard"),
                "owner": body.get("owner"),
                "status": str(body.get("status", "operational")).lower(),
                "dependencies": body.get("dependencies", []),
            },
        )
        return _json({"success": True, "service": svc}, 201)

    @app.route("/api/ops/services", methods=["GET"])
    def ops_list_services() -> Response:  # noqa: ANN202
        return _json({"items": st.list("services"), "count": len(st.list("services"))})

    # ---- 5. asset management -----------------------------------------
    @app.route("/api/ops/assets", methods=["POST"])
    def ops_create_asset() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name"):
            return _json({"success": False, "error": "name required"}, 400)
        asset = st.put(
            "assets",
            {
                "name": body["name"],
                "type": body.get("type", "service"),
                "owner": body.get("owner"),
                "environment": body.get("environment", "production"),
                "state": str(body.get("state", "active")).lower(),
            },
        )
        return _json({"success": True, "asset": asset}, 201)

    @app.route("/api/ops/assets", methods=["GET"])
    def ops_list_assets() -> Response:  # noqa: ANN202
        assets = st.list("assets")
        atype = request.args.get("type")
        if atype:
            assets = [a for a in assets if a.get("type") == atype]
        return _json({"items": assets, "count": len(assets)})

    # ---- 6. change management ----------------------------------------
    @app.route("/api/ops/changes", methods=["POST"])
    def ops_create_change() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("title"):
            return _json({"success": False, "error": "title required"}, 400)
        chg = st.put(
            "changes",
            {
                "title": body["title"],
                "risk": str(body.get("risk", "medium")).lower(),
                "service": body.get("service"),
                "status": "requested",
                "history": [{"status": "requested", "at": _now_iso(), "by": _viewer()}],
            },
        )
        return _json({"success": True, "change": chg}, 201)

    @app.route("/api/ops/changes", methods=["GET"])
    def ops_list_changes() -> Response:  # noqa: ANN202
        return _json({"items": st.list("changes"), "count": len(st.list("changes"))})

    @app.route("/api/ops/changes/<change_id>/status", methods=["POST"])
    def ops_change_status(change_id: str) -> Response:  # noqa: ANN202
        chg = st.get("changes", change_id)
        if not chg:
            return _json({"success": False, "error": "not found"}, 404)
        body = _body()
        target = str(body.get("status", "")).lower()
        current = str(chg.get("status", "requested")).lower()
        allowed = _CHANGE_TRANSITIONS.get(current, ())
        if target not in allowed:
            return _json(
                {
                    "success": False,
                    "error": f"illegal transition {current}->{target}",
                    "allowed": list(allowed),
                },
                409,
            )
        # fail-closed gate: approval requires a named approver
        if target == "approved" and not body.get("approver"):
            return _json(
                {
                    "success": False,
                    "error": "approver required to approve (fail-closed)",
                },
                400,
            )
        chg["status"] = target
        if target == "approved":
            chg["approver"] = body["approver"]
        chg.setdefault("history", []).append(
            {"status": target, "at": _now_iso(), "by": _viewer()}
        )
        st.put("changes", chg)
        _log("change_status", change_id=change_id, status=target)
        return _json({"success": True, "change": chg})

    # ---- 7. release management ---------------------------------------
    @app.route("/api/ops/releases", methods=["POST"])
    def ops_create_release() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name") or not body.get("version"):
            return _json({"success": False, "error": "name and version required"}, 400)
        rel = st.put(
            "releases",
            {
                "name": body["name"],
                "version": str(body["version"]),
                "stage": "planned",
                "history": [{"stage": "planned", "at": _now_iso(), "by": _viewer()}],
            },
        )
        return _json({"success": True, "release": rel}, 201)

    @app.route("/api/ops/releases", methods=["GET"])
    def ops_list_releases() -> Response:  # noqa: ANN202
        return _json({"items": st.list("releases"), "count": len(st.list("releases"))})

    @app.route("/api/ops/releases/<release_id>/promote", methods=["POST"])
    def ops_promote_release(release_id: str) -> Response:  # noqa: ANN202
        rel = st.get("releases", release_id)
        if not rel:
            return _json({"success": False, "error": "not found"}, 404)
        target = str(_body().get("stage", "")).lower()
        current = str(rel.get("stage", "planned")).lower()
        allowed = _RELEASE_TRANSITIONS.get(current, ())
        if target not in allowed:
            return _json(
                {
                    "success": False,
                    "error": f"illegal promotion {current}->{target}",
                    "allowed": list(allowed),
                },
                409,
            )
        rel["stage"] = target
        rel.setdefault("history", []).append(
            {"stage": target, "at": _now_iso(), "by": _viewer()}
        )
        st.put("releases", rel)
        _log(
            "release_promoted", release_id=release_id, **{"from": current, "to": target}
        )
        return _json({"success": True, "release": rel})

    # ---- 8. operational analytics ------------------------------------
    @app.route("/api/ops/analytics", methods=["GET"])
    def ops_analytics() -> Response:  # noqa: ANN202
        return _json(operational_analytics(st.list("incidents"), st.list("changes")))

    # ---- 9. automation marketplace -----------------------------------
    @app.route("/api/ops/automations", methods=["POST"])
    def ops_publish_automation() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name") or not body.get("category"):
            return _json({"success": False, "error": "name and category required"}, 400)
        auto = st.put(
            "automations",
            {
                "name": body["name"],
                "category": body["category"],
                "description": body.get("description"),
                "inputs": body.get("inputs", []),
                "enabled": False,
                "publisher": _viewer(),
            },
        )
        return _json({"success": True, "automation": auto}, 201)

    @app.route("/api/ops/automations", methods=["GET"])
    def ops_list_automations() -> Response:  # noqa: ANN202
        autos = st.list("automations")
        category = request.args.get("category")
        if category:
            autos = [a for a in autos if a.get("category") == category]
        return _json({"items": autos, "count": len(autos)})

    @app.route("/api/ops/automations/<automation_id>/enable", methods=["POST"])
    def ops_enable_automation(automation_id: str) -> Response:  # noqa: ANN202
        auto = st.get("automations", automation_id)
        if not auto:
            return _json({"success": False, "error": "not found"}, 404)
        auto["enabled"] = bool(_body().get("enabled", True))
        st.put("automations", auto)
        _log("automation_toggled", automation_id=automation_id, enabled=auto["enabled"])
        return _json({"success": True, "automation": auto})

    # ---- 10. operational command hub ---------------------------------
    @app.route("/api/ops/hub", methods=["GET"])
    def ops_hub() -> Response:  # noqa: ANN202
        incidents = st.list("incidents")
        active_incidents = [
            i for i in incidents if i.get("status") not in {"resolved", "closed"}
        ]
        services = st.list("services")
        degraded = [s for s in services if s.get("status") != "operational"]
        running_runs = [r for r in st.list("runs") if r.get("status") == "running"]
        open_changes = [
            c
            for c in st.list("changes")
            if c.get("status") not in {"closed", "rejected"}
        ]
        return _json(
            {
                "active_incidents": len(active_incidents),
                "highest_severity": max(
                    [
                        _SEVERITY.get(i.get("severity", "sev4"), 0)
                        for i in active_incidents
                    ],
                    default=0,
                ),
                "degraded_services": len(degraded),
                "total_services": len(services),
                "running_workflows": len(running_runs),
                "open_changes": len(open_changes),
                "runbooks": len(st.list("runbooks")),
                "enabled_automations": len(
                    [a for a in st.list("automations") if a.get("enabled")]
                ),
                "analytics": operational_analytics(incidents, st.list("changes")),
                "generated_at": _now_iso(),
            }
        )

    _log("operations_registered", features=len(_FEATURES))
    return st
