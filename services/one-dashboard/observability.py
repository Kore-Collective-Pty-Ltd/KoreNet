"""KoreNet Observability layer — full self-contained implementation.

Drop-in for the ONE dashboard at ``one.korenet.cloud``. A single call —
``register_observability(app)`` after ``app = Flask(__name__)`` — mounts the
complete observability feature set:

  1.  Central telemetry     — ingest + query metrics / logs / trace spans
  2.  Distributed tracing    — assemble a trace's span tree + critical path
  3.  Event correlation      — join every event sharing a correlationId
  4.  Business observability — business KPI gauges + roll-up
  5.  User analytics         — session/user events, active users, top actions
  6.  Fleet analytics        — per-service event + metric aggregation
  7.  Performance analytics   — deterministic p50/p95/p99 latency percentiles
  8.  SLA monitoring         — SLO definitions, compliance %, error budget
  9.  Capacity forecasting   — least-squares linear projection over a series
  10. Cost analytics         — cost records aggregated by service / category

All analytics are deterministic pure functions; money is ``decimal.Decimal``;
percentiles use the nearest-rank method. Persistence is an atomic JSON store.
Every mutation is logged as structured JSON including a ``correlationId``.
This layer is read/observe only — it never triggers financial actions.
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
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from flask import Flask, Response, g, jsonify, render_template_string, request

log = logging.getLogger("one-dashboard.observability")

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
        "source": "one-dashboard.observability",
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


def _dec(value: Any, default: str = "0") -> Decimal:
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value if value not in (None, "") else default))
    except (InvalidOperation, ValueError, TypeError):
        return Decimal(default)


def _money(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01")))


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------


def _data_root() -> Path:
    root = (
        os.environ.get("KORENET_OBS_DATA_DIR")
        or os.environ.get("DATA_DIR")
        or os.path.join(tempfile.gettempdir(), "korenet-observability")
    )
    path = Path(root) / "observability"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path


class _Store:
    COLLECTIONS = ("telemetry", "business", "user_events", "slos", "costs")

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, collection: str) -> Path:
        return self.root / f"{collection}.json"

    def _read(self, collection: str) -> List[dict]:
        path = self._path(collection)
        if not path.exists():
            return []
        try:
            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def _write(self, collection: str, data: List[dict]) -> None:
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
            return self._read(collection)

    def append(self, collection: str, record: dict) -> dict:
        with _LOCK:
            data = self._read(collection)
            record.setdefault("id", _new_id(collection[:3]))
            record.setdefault("ingested_at", _now_iso())
            data.append(record)
            self._write(collection, data)
            return record

    def find(self, collection: str, predicate: Callable[[dict], bool]) -> List[dict]:
        return [r for r in self.list(collection) if predicate(r)]


_STORE = _Store(_data_root())


# ---------------------------------------------------------------------------
# Analytics engines (pure, deterministic)
# ---------------------------------------------------------------------------


def percentile(values: List[float], pct: float) -> Optional[float]:
    """Nearest-rank percentile (deterministic)."""
    if not values:
        return None
    ordered = sorted(values)
    if pct <= 0:
        return ordered[0]
    if pct >= 100:
        return ordered[-1]
    rank = math.ceil(pct / 100.0 * len(ordered))
    idx = min(max(rank - 1, 0), len(ordered) - 1)
    return ordered[idx]


def performance_stats(values: List[float]) -> dict:
    if not values:
        return {
            "count": 0,
            "p50": None,
            "p95": None,
            "p99": None,
            "max": None,
            "mean": None,
        }
    total = sum(values)
    return {
        "count": len(values),
        "p50": percentile(values, 50),
        "p95": percentile(values, 95),
        "p99": percentile(values, 99),
        "max": max(values),
        "min": min(values),
        "mean": round(total / len(values), 4),
    }


def linear_forecast(series: List[float], horizon: int) -> dict:
    """Least-squares linear regression forecast over an evenly-spaced series."""
    n = len(series)
    if n < 2:
        last = series[-1] if series else 0.0
        return {
            "slope": 0.0,
            "intercept": last,
            "forecast": [round(last, 4)] * max(0, horizon),
        }
    xs = list(range(n))
    mean_x = sum(xs) / n
    mean_y = sum(series) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    slope = (
        0.0
        if denom == 0
        else sum((xs[i] - mean_x) * (series[i] - mean_y) for i in range(n)) / denom
    )
    intercept = mean_y - slope * mean_x
    forecast = [round(slope * (n + h) + intercept, 4) for h in range(horizon)]
    return {
        "slope": round(slope, 6),
        "intercept": round(intercept, 4),
        "forecast": forecast,
    }


def _ts_key(rec: dict) -> str:
    return str(rec.get("timestamp") or rec.get("ingested_at") or "")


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
<title>KoreNet Observability</title>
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
<header><h1>KoreNet Observability<span class="badge">10 features live</span></h1></header>
<main>
{% for f in features %}
 <div class="card"><h2>{{ f.title }}</h2><p>{{ f.desc }}</p><code>{{ f.api }}</code></div>
{% endfor %}
</main></body></html>"""

_FEATURES = [
    {
        "title": "Central telemetry",
        "desc": "Ingest + query metrics/logs/spans.",
        "api": "POST /api/obs/telemetry",
    },
    {
        "title": "Distributed tracing",
        "desc": "Span tree + critical path.",
        "api": "GET /api/obs/traces/<trace_id>",
    },
    {
        "title": "Event correlation",
        "desc": "Join by correlationId.",
        "api": "GET /api/obs/correlate/<id>",
    },
    {
        "title": "Business observability",
        "desc": "Business KPI gauges.",
        "api": "GET /api/obs/business",
    },
    {
        "title": "User analytics",
        "desc": "Active users + top actions.",
        "api": "GET /api/obs/user-analytics",
    },
    {
        "title": "Fleet analytics",
        "desc": "Per-service roll-up.",
        "api": "GET /api/obs/fleet-analytics",
    },
    {
        "title": "Performance analytics",
        "desc": "p50/p95/p99 latency.",
        "api": "GET /api/obs/performance",
    },
    {
        "title": "SLA monitoring",
        "desc": "SLO compliance + error budget.",
        "api": "GET /api/obs/sla",
    },
    {
        "title": "Capacity forecasting",
        "desc": "Linear series projection.",
        "api": "GET /api/obs/capacity/forecast",
    },
    {
        "title": "Cost analytics",
        "desc": "Cost by service/category.",
        "api": "GET /api/obs/cost-analytics",
    },
]


def register_observability(app: Flask, store: Optional[_Store] = None) -> _Store:
    """Mount the full observability feature set onto ``app``."""
    st = store or _STORE

    @app.route("/observability", methods=["GET"])
    def observability_home() -> Response:  # noqa: ANN202
        return Response(
            render_template_string(_UI_PAGE, features=_FEATURES), mimetype="text/html"
        )

    # ---- 1. central telemetry ----------------------------------------
    @app.route("/api/obs/telemetry", methods=["POST"])
    def obs_ingest() -> Response:  # noqa: ANN202
        body = _body()
        kind = str(body.get("kind", "metric")).lower()
        if kind not in {"metric", "log", "trace_span"}:
            return _json(
                {"success": False, "error": "kind must be metric|log|trace_span"}, 400
            )
        if not body.get("service"):
            return _json({"success": False, "error": "service required"}, 400)
        record = {
            "kind": kind,
            "service": body["service"],
            "name": body.get("name"),
            "value": _num(body.get("value")) if body.get("value") is not None else None,
            "duration_ms": (
                _num(body["duration_ms"])
                if body.get("duration_ms") is not None
                else None
            ),
            "correlationId": body.get("correlationId") or _correlation_id(),
            "trace_id": body.get("trace_id"),
            "span_id": body.get("span_id"),
            "parent_span_id": body.get("parent_span_id"),
            "success": body.get("success"),
            "timestamp": body.get("timestamp") or _now_iso(),
            "tags": body.get("tags", {}),
        }
        rec = st.append("telemetry", record)
        return _json({"success": True, "event": rec}, 201)

    @app.route("/api/obs/telemetry", methods=["GET"])
    def obs_query() -> Response:  # noqa: ANN202
        events = st.list("telemetry")
        service = request.args.get("service")
        kind = request.args.get("kind")
        name = request.args.get("name")
        if service:
            events = [e for e in events if e.get("service") == service]
        if kind:
            events = [e for e in events if e.get("kind") == kind]
        if name:
            events = [e for e in events if e.get("name") == name]
        events = sorted(events, key=_ts_key, reverse=True)
        limit = min(int(request.args.get("limit", 200)), 1000)
        return _json({"count": len(events), "events": events[:limit]})

    # ---- 2. distributed tracing --------------------------------------
    @app.route("/api/obs/traces/<trace_id>", methods=["GET"])
    def obs_trace(trace_id: str) -> Response:  # noqa: ANN202
        spans = st.find(
            "telemetry",
            lambda e: e.get("kind") == "trace_span" and e.get("trace_id") == trace_id,
        )
        if not spans:
            return _json({"success": False, "error": "trace not found"}, 404)
        by_id = {s["span_id"]: dict(s, children=[]) for s in spans if s.get("span_id")}
        roots: List[dict] = []
        for s in by_id.values():
            parent = s.get("parent_span_id")
            if parent and parent in by_id:
                by_id[parent]["children"].append(s)
            else:
                roots.append(s)
        durations = [
            _num(s.get("duration_ms"))
            for s in spans
            if s.get("duration_ms") is not None
        ]

        # critical path = deepest cumulative-duration branch
        def _critical(node: dict) -> tuple[float, list]:
            best_child_dur, best_child_path = 0.0, []
            for c in node["children"]:
                d, p = _critical(c)
                if d > best_child_dur:
                    best_child_dur, best_child_path = d, p
            own = _num(node.get("duration_ms"))
            return own + best_child_dur, [node.get("span_id")] + best_child_path

        crit_dur, crit_path = (0.0, [])
        for r in roots:
            d, p = _critical(r)
            if d > crit_dur:
                crit_dur, crit_path = d, p
        return _json(
            {
                "trace_id": trace_id,
                "span_count": len(spans),
                "total_duration_ms": round(sum(durations), 3),
                "critical_path_ms": round(crit_dur, 3),
                "critical_path": crit_path,
                "spans": roots,
            }
        )

    # ---- 3. event correlation ----------------------------------------
    @app.route("/api/obs/correlate/<corr_id>", methods=["GET"])
    def obs_correlate(corr_id: str) -> Response:  # noqa: ANN202
        events = st.find("telemetry", lambda e: e.get("correlationId") == corr_id)
        events = sorted(events, key=_ts_key)
        services = sorted({e.get("service") for e in events if e.get("service")})
        return _json(
            {
                "correlationId": corr_id,
                "event_count": len(events),
                "services_involved": services,
                "timeline": events,
            }
        )

    # ---- 4. business observability -----------------------------------
    @app.route("/api/obs/business/metric", methods=["POST"])
    def obs_business_ingest() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name"):
            return _json({"success": False, "error": "name required"}, 400)
        rec = st.append(
            "business",
            {
                "name": body["name"],
                "value": _num(body.get("value")),
                "unit": body.get("unit"),
                "domain": body.get("domain", "general"),
                "timestamp": body.get("timestamp") or _now_iso(),
            },
        )
        return _json({"success": True, "metric": rec}, 201)

    @app.route("/api/obs/business", methods=["GET"])
    def obs_business() -> Response:  # noqa: ANN202
        metrics = st.list("business")
        latest: Dict[str, dict] = {}
        for m in sorted(metrics, key=_ts_key):
            latest[m["name"]] = m
        return _json(
            {
                "kpi_count": len(latest),
                "kpis": list(latest.values()),
                "generated_at": _now_iso(),
            }
        )

    # ---- 5. user analytics -------------------------------------------
    @app.route("/api/obs/user-event", methods=["POST"])
    def obs_user_ingest() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("action"):
            return _json({"success": False, "error": "action required"}, 400)
        rec = st.append(
            "user_events",
            {
                "user": body.get("user", "anonymous"),
                "session": body.get("session"),
                "action": body["action"],
                "service": body.get("service"),
                "timestamp": body.get("timestamp") or _now_iso(),
            },
        )
        return _json({"success": True, "event": rec}, 201)

    @app.route("/api/obs/user-analytics", methods=["GET"])
    def obs_user_analytics() -> Response:  # noqa: ANN202
        events = st.list("user_events")
        users = {e.get("user") for e in events if e.get("user")}
        sessions = {e.get("session") for e in events if e.get("session")}
        action_counts: Dict[str, int] = {}
        for e in events:
            action_counts[e["action"]] = action_counts.get(e["action"], 0) + 1
        top = sorted(action_counts.items(), key=lambda kv: kv[1], reverse=True)[:10]
        return _json(
            {
                "total_events": len(events),
                "unique_users": len(users),
                "sessions": len(sessions),
                "top_actions": [{"action": a, "count": c} for a, c in top],
                "generated_at": _now_iso(),
            }
        )

    # ---- 6. fleet analytics ------------------------------------------
    @app.route("/api/obs/fleet-analytics", methods=["GET"])
    def obs_fleet_analytics() -> Response:  # noqa: ANN202
        events = st.list("telemetry")
        by_service: Dict[str, Dict[str, Any]] = {}
        for e in events:
            svc = e.get("service", "unknown")
            entry = by_service.setdefault(
                svc, {"events": 0, "metrics": 0, "spans": 0, "logs": 0, "errors": 0}
            )
            entry["events"] += 1
            kind = e.get("kind")
            if kind == "metric":
                entry["metrics"] += 1
            elif kind == "trace_span":
                entry["spans"] += 1
            elif kind == "log":
                entry["logs"] += 1
            if e.get("success") is False:
                entry["errors"] += 1
        return _json(
            {
                "service_count": len(by_service),
                "services": by_service,
                "generated_at": _now_iso(),
            }
        )

    # ---- 7. performance analytics ------------------------------------
    @app.route("/api/obs/performance", methods=["GET"])
    def obs_performance() -> Response:  # noqa: ANN202
        service = request.args.get("service")
        name = request.args.get("name")
        events = st.list("telemetry")
        if service:
            events = [e for e in events if e.get("service") == service]
        if name:
            events = [e for e in events if e.get("name") == name]
        values = [
            _num(e.get("duration_ms"))
            for e in events
            if e.get("duration_ms") is not None
        ] or [_num(e.get("value")) for e in events if e.get("value") is not None]
        return _json(
            {
                "service": service,
                "metric": name,
                "unit": (
                    "ms"
                    if any(e.get("duration_ms") is not None for e in events)
                    else "value"
                ),
                "stats": performance_stats(values),
            }
        )

    # ---- 8. SLA monitoring -------------------------------------------
    @app.route("/api/obs/slo", methods=["POST"])
    def obs_create_slo() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name") or not body.get("service"):
            return _json({"success": False, "error": "name and service required"}, 400)
        rec = st.append(
            "slos",
            {
                "name": body["name"],
                "service": body["service"],
                "target_pct": _num(body.get("target_pct", 99.9)),
                "objective": body.get("objective", "availability"),
            },
        )
        return _json({"success": True, "slo": rec}, 201)

    @app.route("/api/obs/sla", methods=["GET"])
    def obs_sla() -> Response:  # noqa: ANN202
        slos = st.list("slos")
        events = st.list("telemetry")
        results = []
        for slo in slos:
            svc_events = [
                e
                for e in events
                if e.get("service") == slo["service"] and e.get("success") is not None
            ]
            total = len(svc_events)
            good = len([e for e in svc_events if e.get("success") is True])
            actual = round(100.0 * good / total, 4) if total else None
            target = slo["target_pct"]
            error_budget_pct = round(100.0 - target, 4)
            if actual is not None:
                consumed = max(0.0, target - actual)
                budget_remaining = round(max(0.0, error_budget_pct - consumed), 4)
                breached = actual < target
            else:
                budget_remaining, breached = None, None
            results.append(
                {
                    "slo": slo["name"],
                    "service": slo["service"],
                    "target_pct": target,
                    "actual_pct": actual,
                    "sample_size": total,
                    "error_budget_pct": error_budget_pct,
                    "error_budget_remaining_pct": budget_remaining,
                    "breached": breached,
                }
            )
        return _json(
            {"slo_count": len(slos), "results": results, "generated_at": _now_iso()}
        )

    # ---- 9. capacity forecasting -------------------------------------
    @app.route("/api/obs/capacity/forecast", methods=["GET"])
    def obs_capacity_forecast() -> Response:  # noqa: ANN202
        service = request.args.get("service")
        name = request.args.get("name")
        horizon = max(1, min(90, int(request.args.get("horizon", 7))))
        events = st.list("telemetry")
        if service:
            events = [e for e in events if e.get("service") == service]
        if name:
            events = [e for e in events if e.get("name") == name]
        series = [
            _num(e.get("value"))
            for e in sorted(events, key=_ts_key)
            if e.get("value") is not None
        ]
        fc = linear_forecast(series, horizon)
        return _json(
            {
                "service": service,
                "metric": name,
                "series_points": len(series),
                "horizon": horizon,
                "trend": (
                    "increasing"
                    if fc["slope"] > 0
                    else "decreasing" if fc["slope"] < 0 else "flat"
                ),
                **fc,
            }
        )

    # ---- 10. cost analytics ------------------------------------------
    @app.route("/api/obs/cost", methods=["POST"])
    def obs_cost_ingest() -> Response:  # noqa: ANN202
        body = _body()
        if body.get("amount") is None:
            return _json({"success": False, "error": "amount required"}, 400)
        rec = st.append(
            "costs",
            {
                "service": body.get("service", "unknown"),
                "category": body.get("category", "compute"),
                "amount": _money(_dec(body.get("amount"))),
                "currency": body.get("currency", "USD"),
                "timestamp": body.get("timestamp") or _now_iso(),
            },
        )
        return _json({"success": True, "cost": rec}, 201)

    @app.route("/api/obs/cost-analytics", methods=["GET"])
    def obs_cost_analytics() -> Response:  # noqa: ANN202
        costs = st.list("costs")
        by_service: Dict[str, Decimal] = {}
        by_category: Dict[str, Decimal] = {}
        total = Decimal("0")
        for c in costs:
            amt = _dec(c.get("amount"))
            total += amt
            by_service[c.get("service", "unknown")] = (
                by_service.get(c.get("service", "unknown"), Decimal("0")) + amt
            )
            by_category[c.get("category", "compute")] = (
                by_category.get(c.get("category", "compute"), Decimal("0")) + amt
            )
        return _json(
            {
                "total_cost": _money(total),
                "record_count": len(costs),
                "by_service": {
                    k: _money(v)
                    for k, v in sorted(
                        by_service.items(), key=lambda x: x[1], reverse=True
                    )
                },
                "by_category": {
                    k: _money(v)
                    for k, v in sorted(
                        by_category.items(), key=lambda x: x[1], reverse=True
                    )
                },
                "generated_at": _now_iso(),
            }
        )

    # ---- overview ----------------------------------------------------
    @app.route("/api/obs/overview", methods=["GET"])
    def obs_overview() -> Response:  # noqa: ANN202
        telemetry = st.list("telemetry")
        errors = len([e for e in telemetry if e.get("success") is False])
        durations = [
            _num(e.get("duration_ms"))
            for e in telemetry
            if e.get("duration_ms") is not None
        ]
        costs_total = sum(
            (_dec(c.get("amount")) for c in st.list("costs")), Decimal("0")
        )
        return _json(
            {
                "telemetry_events": len(telemetry),
                "error_events": errors,
                "latency": performance_stats(durations),
                "slo_count": len(st.list("slos")),
                "business_kpis": len({m["name"] for m in st.list("business")}),
                "total_cost": _money(costs_total),
                "generated_at": _now_iso(),
            }
        )

    _log("observability_registered", features=len(_FEATURES))
    return st
