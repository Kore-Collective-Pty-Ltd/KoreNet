"""AILE — AI Liquidity Engine data plane.

Aggregates the live KoreNet liquidity estate into one API and exposes the
write surfaces those services actually publish:

  * koretreasury-foundation — reserve pools, policies, entities, accounts,
    funding waterfall, consolidation, command-center (open in-cluster).
  * koreliquidity-intel — intraday funding assess / predict / cost / buffer /
    corridors / early-warning (open in-cluster).
  * omega10 treasury-os — positions, liquidity coverage, funding gaps,
    concentration, proposals, history (fleet HS256 JWT).
  * omega30 liquidity-intelligence — analyze / report / positions / breaches
    (fleet HS256 JWT).
  * omega20 treasury-efficiency — analyze / report (fleet HS256 JWT).

Every upstream call is audit-logged with a correlation id. Recommendations are
synthesized from measured state and execute only through the upstream write
surfaces above — never a fabricated action.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
import uuid
from collections import deque
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

from flask import Blueprint, g, jsonify, request

log = logging.getLogger(__name__)

bp = Blueprint("aile_engine", __name__)

# ---------------------------------------------------------------- sources

SOURCES: Dict[str, Dict[str, Any]] = {
    "foundation": {
        "base": os.getenv("AILE_TREASURY_FOUNDATION_URL", "http://koretreasury-foundation"),
        "jwt": False,
        "label": "Treasury Foundation (reserves/policies/funding)",
    },
    "intel": {
        "base": os.getenv("AILE_LIQUIDITY_INTEL_URL", "http://koreliquidity-intel"),
        "jwt": False,
        "label": "Liquidity Intelligence (intraday/cost/buffer/corridors)",
    },
    "tos": {
        "base": os.getenv("AILE_TREASURY_OS_URL", "http://omega10-treasury-os"),
        "jwt": True,
        "label": "Omega 10 Treasury OS (positions/coverage/gaps)",
    },
    "liqrisk": {
        "base": os.getenv("AILE_LIQ_RISK_URL", "http://omega30-liquidity-intelligence"),
        "jwt": True,
        "label": "Omega 30 Liquidity Risk (analyze/report/breaches)",
    },
    "eff": {
        "base": os.getenv("AILE_EFFICIENCY_URL", "http://omega20-treasury-efficiency-intelligence"),
        "jwt": True,
        "label": "Omega 20 Efficiency (analyze/report)",
    },
}

_TIMEOUT = float(os.getenv("AILE_UPSTREAM_TIMEOUT", "8"))
_JWT_TTL = 300

# ---------------------------------------------------------------- audit

_AUDIT: "deque[Dict[str, Any]]" = deque(maxlen=500)
_AUDIT_LOCK = threading.Lock()

_RECS: Dict[str, Dict[str, Any]] = {}
_RECS_LOCK = threading.Lock()


def _audit(action: str, source: str, method: str, path: str,
           status: Any, detail: Any = None) -> Dict[str, Any]:
    entry = {
        "id": str(uuid.uuid4()),
        "ts": datetime.now(timezone.utc).isoformat(),
        "actor": getattr(g, "session_user", None) or request.headers.get("X-Operator-Id", "aile-operator"),
        "action": action,
        "source": source,
        "method": method,
        "path": path,
        "status": status,
        "detail": detail,
        "correlationId": getattr(g, "request_id", None) or str(uuid.uuid4()),
    }
    with _AUDIT_LOCK:
        _AUDIT.appendleft(entry)
    return entry


# ---------------------------------------------------------------- JWT mint


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _mint_jwt(subject: str) -> Optional[str]:
    secret = (os.getenv("KORENET_JWT_SECRET") or "").strip()
    if not secret:
        return None
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    claims = {
        "iss": os.getenv("KORENET_JWT_ISSUER", "korenet.cloud"),
        "aud": os.getenv("KORENET_JWT_AUDIENCE", "api.korenet.cloud"),
        "sub": subject,
        "iat": now,
        "exp": now + _JWT_TTL,
    }
    signing = f"{_b64url(json.dumps(header).encode())}.{_b64url(json.dumps(claims).encode())}"
    sig = hmac.new(secret.encode(), signing.encode(), hashlib.sha256).digest()
    return f"{signing}.{_b64url(sig)}"


# ---------------------------------------------------------------- upstream


def _call(source: str, method: str, path: str, body: Any = None,
          action: Optional[str] = None) -> Tuple[int, Any]:
    """Call an upstream liquidity service. Returns (status, payload)."""
    cfg = SOURCES[source]
    url = cfg["base"].rstrip("/") + path
    headers = {"Accept": "application/json", "X-Request-ID": getattr(g, "request_id", str(uuid.uuid4()))}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    if cfg["jwt"]:
        token = _mint_jwt(f"aile-dashboard->{source}")
        if not token:
            _audit(action or "read", source, method, path, "NO_JWT_SECRET")
            return 503, {"error": "KORENET_JWT_SECRET not configured — cannot authenticate to omega upstream"}
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            payload = json.loads(resp.read().decode("utf-8", "replace") or "{}")
            _audit(action or "read", source, method, path, resp.status)
            return resp.status, payload
    except urllib.error.HTTPError as e:
        detail = e.read(600).decode("utf-8", "replace")
        _audit(action or "read", source, method, path, e.code, detail[:200])
        try:
            return e.code, json.loads(detail)
        except Exception:
            return e.code, {"error": detail[:300] or f"HTTP {e.code}"}
    except Exception as e:  # noqa: BLE001
        _audit(action or "read", source, method, path, "UNREACHABLE", str(e)[:200])
        return 502, {"error": f"{source} unreachable: {e}", "upstream": cfg["base"]}


def _merge(*payloads: Tuple[int, Any]) -> Dict[str, Any]:
    """Merge (status, payload) tuples; failed sources land under 'degraded'."""
    out: Dict[str, Any] = {"degraded": {}}
    for status, payload in payloads:
        if 200 <= status < 300 and isinstance(payload, dict):
            out.update(payload)
        else:
            label = payload.get("__source", "unknown") if isinstance(payload, dict) else "unknown"
            out["degraded"][label] = payload
    return out


def _src(payload: Tuple[int, Any], name: str) -> Tuple[int, Any]:
    status, body = payload
    if isinstance(body, dict):
        body = dict(body)
        body["__source"] = name
    return status, body


# ---------------------------------------------------------------- health


@bp.get("/api/v1/sources")
def sources() -> Any:
    results = {}
    checks = {
        "foundation": "/healthz",
        "intel": "/healthz",
        "tos": "/readyz",
        "liqrisk": "/readyz",
        "eff": "/readyz",
    }
    for name, path in checks.items():
        status, body = _call(name, "GET", path, action="health")
        results[name] = {
            "label": SOURCES[name]["label"],
            "base": SOURCES[name]["base"],
            "status": status,
            "ok": 200 <= status < 300,
            "detail": body if not (200 <= status < 300) else None,
        }
    return jsonify({"sources": results,
                    "all_healthy": all(r["ok"] for r in results.values()),
                    "generated_at": datetime.now(timezone.utc).isoformat()})


# ---------------------------------------------------------------- read plane


@bp.get("/api/v1/hub")
def hub() -> Any:
    cmd = _src(_call("foundation", "GET", "/api/v1/command-center"), "foundation")
    corridors = _src(_call("intel", "GET", "/api/v1/corridors"), "intel")
    coverage = _src(_call("tos", "GET", "/api/v1/tos/liquidity-coverage"), "tos")
    return jsonify(_merge(cmd, corridors, coverage))


@bp.get("/api/v1/positions")
def positions() -> Any:
    tos_pos = _src(_call("tos", "GET", "/api/v1/tos/positions"), "tos")
    accounts = _src(_call("foundation", "GET", "/api/v1/accounts"), "foundation")
    consol = _src(_call("foundation", "GET", "/api/v1/consolidation"), "foundation")
    return jsonify(_merge(tos_pos, accounts, consol))


@bp.get("/api/v1/pools")
def pools() -> Any:
    reserves = _src(_call("foundation", "GET", "/api/v1/reserves"), "reserves")
    policies = _src(_call("foundation", "GET", "/api/v1/policies"), "policies")
    entities = _src(_call("foundation", "GET", "/api/v1/entities"), "entities")
    return jsonify(_merge(reserves, policies, entities))


@bp.get("/api/v1/flows")
def flows() -> Any:
    corridors = _src(_call("intel", "GET", "/api/v1/corridors"), "intel")
    gaps = _src(_call("tos", "GET", "/api/v1/tos/funding-gaps"), "tos")
    order = _src(_call("foundation", "GET", "/api/v1/funding/order"), "funding_order")
    return jsonify(_merge(corridors, gaps, order))


@bp.get("/api/v1/intraday")
def intraday() -> Any:
    coverage = _src(_call("tos", "GET", "/api/v1/tos/liquidity-coverage"), "tos")
    concentration = _src(_call("tos", "GET", "/api/v1/tos/concentration"), "tos")
    corridors = _src(_call("intel", "GET", "/api/v1/corridors"), "intel")
    return jsonify(_merge(coverage, concentration, corridors))


@bp.get("/api/v1/recommendations")
def recommendations() -> Any:
    proposals = _src(_call("tos", "GET", "/api/v1/tos/proposals"), "tos")
    report = _src(_call("liqrisk", "GET", "/api/v1/liquidity/report"), "liqrisk")
    with _RECS_LOCK:
        local = list(_RECS.values())
    merged = _merge(proposals, report)
    merged["local_recommendations"] = local
    return jsonify(merged)


@bp.get("/api/v1/risk")
def risk() -> Any:
    report = _src(_call("liqrisk", "GET", "/api/v1/liquidity/report"), "liqrisk")
    concentration = _src(_call("tos", "GET", "/api/v1/tos/concentration"), "tos")
    eff = _src(_call("eff", "GET", "/api/v1/treasuryefficiency/report"), "eff")
    return jsonify(_merge(report, concentration, eff))


@bp.get("/api/v1/models")
def models() -> Any:
    report = _src(_call("tos", "GET", "/api/v1/tos/report"), "tos")
    eff = _src(_call("eff", "GET", "/api/v1/treasuryefficiency/report"), "eff")
    liqrisk = _src(_call("liqrisk", "GET", "/api/v1/liquidity/report"), "liqrisk")
    return jsonify(_merge(report, eff, liqrisk))


@bp.get("/api/v1/history")
def history() -> Any:
    status, body = _call("tos", "GET", "/api/v1/tos/history")
    return jsonify(body), status


@bp.get("/api/v1/audit")
def audit() -> Any:
    with _AUDIT_LOCK:
        entries = list(_AUDIT)
    return jsonify({"count": len(entries), "entries": entries})


# ---------------------------------------------------------------- write plane


def _forward(source: str, path: str, action: str, body_override: Any = None) -> Any:
    body = body_override if body_override is not None else (request.get_json(silent=True) or {})
    status, payload = _call(source, "POST", path, body, action=action)
    return jsonify(payload), status


@bp.post("/api/v1/pools")
def create_pool() -> Any:
    return _forward("foundation", "/api/v1/reserves", "pool:create")


@bp.post("/api/v1/pools/<pool_id>/allocate")
def allocate_pool(pool_id: str) -> Any:
    return _forward("foundation", f"/api/v1/reserves/{pool_id}/allocate", "pool:allocate")


@bp.post("/api/v1/pools/<pool_id>/release")
def release_pool(pool_id: str) -> Any:
    return _forward("foundation", f"/api/v1/reserves/{pool_id}/release", "pool:release")


@bp.post("/api/v1/policies")
def create_policy() -> Any:
    return _forward("foundation", "/api/v1/policies", "policy:create")


@bp.post("/api/v1/policies/evaluate")
def evaluate_policy() -> Any:
    return _forward("foundation", "/api/v1/policies/evaluate", "policy:evaluate")


@bp.post("/api/v1/entities")
def create_entity() -> Any:
    return _forward("foundation", "/api/v1/entities", "entity:create")


@bp.post("/api/v1/accounts")
def create_account() -> Any:
    return _forward("foundation", "/api/v1/accounts", "account:create")


@bp.post("/api/v1/accounts/<kore_id>/balance")
def set_balance(kore_id: str) -> Any:
    return _forward("foundation", f"/api/v1/accounts/{kore_id}/balance", "account:set_balance")


@bp.post("/api/v1/funding/plan")
def funding_plan() -> Any:
    return _forward("foundation", "/api/v1/funding/plan", "funding:plan")


@bp.post("/api/v1/funding/plan-entity")
def funding_plan_entity() -> Any:
    return _forward("foundation", "/api/v1/funding/plan-entity", "funding:plan_entity")


@bp.post("/api/v1/corridors/limit")
def corridor_limit() -> Any:
    return _forward("intel", "/api/v1/corridors/limit", "corridor:set_limit")


@bp.post("/api/v1/corridors/record")
def corridor_record() -> Any:
    return _forward("intel", "/api/v1/corridors/record", "corridor:record")


_INTEL_OPS = {
    "funding-assess": "/api/v1/funding/assess",
    "predict": "/api/v1/predict",
    "cost": "/api/v1/cost/analyze",
    "buffer": "/api/v1/buffer/recommend",
    "early-warning": "/api/v1/early-warning",
}


@bp.post("/api/v1/intelligence/<op>")
def intelligence(op: str) -> Any:
    path = _INTEL_OPS.get(op)
    if not path:
        return jsonify({"error": f"unknown intelligence op '{op}'",
                        "valid": sorted(_INTEL_OPS)}), 404
    return _forward("intel", path, f"intel:{op}")


_OMEGA_ANALYZE = {
    "tos": "/api/v1/tos/analyze",
    "liqrisk": "/api/v1/liquidity/analyze",
    "eff": "/api/v1/treasuryefficiency/analyze",
}

_OMEGA_EXTRA = {
    "liqrisk:positions": ("liqrisk", "/api/v1/liquidity/positions"),
    "liqrisk:breaches": ("liqrisk", "/api/v1/liquidity/breaches"),
    "eff:accounts": ("eff", "/api/v1/treasuryefficiency/accounts"),
    "eff:corridors": ("eff", "/api/v1/treasuryefficiency/corridors"),
}


@bp.post("/api/v1/analyze/<engine>")
def analyze(engine: str) -> Any:
    path = _OMEGA_ANALYZE.get(engine)
    if path:
        return _forward(engine, path, f"analyze:{engine}")
    extra = _OMEGA_EXTRA.get(engine)
    if extra:
        return _forward(extra[0], extra[1], f"analyze:{engine}")
    return jsonify({"error": f"unknown engine '{engine}'",
                    "valid": sorted(_OMEGA_ANALYZE) + sorted(_OMEGA_EXTRA)}), 404


# ------------------------------------------------------- recommendations


def _num(value: Any, default: float = 0.0) -> float:
    try:
        return float(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return default


def _synth_recommendations() -> list:
    """Build executable recommendations from measured estate state."""
    recs = []

    _, reserves = _call("foundation", "GET", "/api/v1/reserves")
    for sf in (reserves.get("shortfalls") or []):
        pool = sf.get("pool_id") or sf.get("pool") or ""
        gap = sf.get("shortfall") or sf.get("gap") or "0"
        if pool and _num(gap) > 0:
            recs.append({
                "kind": "pool:allocate",
                "action": "allocate",
                "target": {"pool_id": pool},
                "params": {"amount": str(gap)},
                "rationale": f"Reserve pool {pool} is {gap} below target",
                "confidence": 0.9,
                "source": "foundation.reserves.shortfalls",
            })

    _, gaps = _call("tos", "GET", "/api/v1/tos/funding-gaps")
    for gap in (gaps.get("gaps") or gaps.get("funding_gaps") or []):
        if isinstance(gap, dict):
            recs.append({
                "kind": "funding:plan",
                "action": "funding_plan",
                "target": {"need": gap.get("gap") or gap.get("need") or "0"},
                "params": gap,
                "rationale": f"Funding gap detected: {json.dumps(gap)[:160]}",
                "confidence": 0.75,
                "source": "tos.funding-gaps",
            })

    _, concentration = _call("tos", "GET", "/api/v1/tos/concentration")
    for c in (concentration.get("concentrations") or concentration.get("items") or []):
        if isinstance(c, dict):
            recs.append({
                "kind": "advisory",
                "action": "review",
                "target": c,
                "params": {},
                "rationale": f"Concentration exposure: {json.dumps(c)[:160]}",
                "confidence": 0.6,
                "source": "tos.concentration",
            })

    _, proposals = _call("tos", "GET", "/api/v1/tos/proposals")
    for p in (proposals.get("proposals") or []):
        if isinstance(p, dict):
            recs.append({
                "kind": "proposal",
                "action": p.get("action", "review"),
                "target": p.get("target", {}),
                "params": p.get("params", p),
                "rationale": p.get("rationale") or p.get("title") or "Omega-10 proposal",
                "confidence": _num(p.get("confidence"), 0.5),
                "source": "tos.proposals",
            })
    return recs


@bp.post("/api/v1/recommendations/generate")
def generate_recommendations() -> Any:
    recs = _synth_recommendations()
    created = []
    with _RECS_LOCK:
        for r in recs:
            rid = "REC-" + uuid.uuid4().hex[:8].upper()
            r.update({
                "id": rid,
                "state": "proposed",
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "generated_by": getattr(g, "session_user", None) or "aile-engine",
            })
            _RECS[rid] = r
            created.append(r)
    _audit("recommendations:generate", "aile", "POST", "/api/v1/recommendations/generate",
           200, f"{len(created)} synthesized")
    return jsonify({"generated": len(created), "recommendations": created})


@bp.post("/api/v1/recommendations/<rid>/execute")
def execute_recommendation(rid: str) -> Any:
    with _RECS_LOCK:
        rec = _RECS.get(rid)
        if not rec:
            return jsonify({"error": f"recommendation '{rid}' not found"}), 404
        if rec.get("state") == "executed":
            return jsonify({"error": "already executed", "recommendation": rec}), 409

        result_status, result = None, None
        kind = rec.get("kind")
        if kind == "pool:allocate":
            result_status, result = _call(
                "foundation", "POST",
                f"/api/v1/reserves/{rec['target']['pool_id']}/allocate",
                {"amount": rec["params"].get("amount", "0")},
                action=f"rec:{rid}:allocate")
        elif kind == "pool:release":
            result_status, result = _call(
                "foundation", "POST",
                f"/api/v1/reserves/{rec['target']['pool_id']}/release",
                {"amount": rec["params"].get("amount", "0")},
                action=f"rec:{rid}:release")
        elif kind == "funding:plan":
            body = dict(rec.get("params") or {})
            body.setdefault("need", rec["target"].get("need", "0"))
            body.setdefault("sources", body.get("sources", []))
            result_status, result = _call(
                "foundation", "POST", "/api/v1/funding/plan", body,
                action=f"rec:{rid}:funding_plan")
        elif kind == "policy":
            result_status, result = _call(
                "foundation", "POST", "/api/v1/policies", rec.get("params") or {},
                action=f"rec:{rid}:policy")
        else:
            return jsonify({
                "error": f"recommendation kind '{kind}' is advisory — no automated execute path",
                "recommendation": rec}), 400

        ok = result_status is not None and 200 <= result_status < 300
        rec["state"] = "executed" if ok else "execute_failed"
        rec["executed_at"] = datetime.now(timezone.utc).isoformat()
        rec["result_status"] = result_status
        rec["result"] = result
    return jsonify({"executed": ok, "status": result_status,
                    "result": result, "recommendation": rec}), result_status if ok else (result_status or 500)


@bp.post("/api/v1/recommendations/<rid>/dismiss")
def dismiss_recommendation(rid: str) -> Any:
    with _RECS_LOCK:
        rec = _RECS.get(rid)
        if not rec:
            return jsonify({"error": f"recommendation '{rid}' not found"}), 404
        rec["state"] = "dismissed"
    _audit("recommendations:dismiss", "aile", "POST", f"/api/v1/recommendations/{rid}/dismiss", 200)
    return jsonify({"dismissed": True, "recommendation": rec})


def register_engine(app: Any) -> None:
    app.register_blueprint(bp)
    log.info("AILE engine registered — sources: %s",
             {k: v["base"] for k, v in SOURCES.items()})
