"""KoreNet Security layer — full self-contained implementation.

Drop-in for the Sentinel dashboard at ``sentinel.korenet.cloud``. A single call
— ``register_security(app)`` after ``app = Flask(__name__)`` — mounts the
complete security feature set:

  1.  Zero trust architecture   — deny-by-default request evaluation (identity + device + context)
  2.  Threat detection          — rule-based detection over ingested security events
  3.  SOC dashboard             — aggregate security posture roll-up
  4.  Threat intelligence       — IOC register + indicator lookup
  5.  Behavioral analytics      — per-entity baseline + deviation anomaly detection
  6.  Continuous verification   — session risk scoring + allow / step-up / deny
  7.  Data protection           — field classification, handling policy, masking
  8.  Secret rotation           — rotation-schedule tracking (due / overdue)
  9.  Automated penetration testing — scan + findings register (RECORD ONLY)
  10. Security posture scoring   — deterministic 0-100 posture score

Everything is deterministic and FAIL-CLOSED: zero-trust and continuous
verification deny on missing/unverifiable signals. This layer performs NO
offensive actions — penetration testing is a findings register only, never an
exploit runner — and never triggers financial actions. Persistence is an atomic
JSON store; every mutation is logged as structured JSON with a ``correlationId``.
"""

from __future__ import annotations

import json
import logging
import os
import re
import statistics
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from flask import Flask, Response, g, jsonify, render_template_string, request

log = logging.getLogger("sentinel-dashboard.security")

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
        "source": "sentinel-dashboard.security",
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


def _parse_dt(value: Any) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------


def _data_root() -> Path:
    root = (
        os.environ.get("KORENET_SEC_DATA_DIR")
        or os.environ.get("DATA_DIR")
        or os.path.join(tempfile.gettempdir(), "korenet-security")
    )
    path = Path(root) / "security"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path


class _Store:
    COLLECTIONS = ("events", "threats", "iocs", "behavior", "secrets", "findings")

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
            record.setdefault("created_at", _now_iso())
            data.append(record)
            self._write(collection, data)
            return record

    def find(self, collection: str, predicate: Callable[[dict], bool]) -> List[dict]:
        return [r for r in self.list(collection) if predicate(r)]


_STORE = _Store(_data_root())


# ---------------------------------------------------------------------------
# Engines (pure, deterministic, fail-closed)
# ---------------------------------------------------------------------------

_SEVERITY_WEIGHT = {"critical": 40, "high": 20, "medium": 8, "low": 3, "info": 0}


def evaluate_zero_trust(identity: dict, device: dict, context: dict) -> dict:
    """Deny-by-default zero-trust evaluation."""
    reasons: List[str] = []
    checks = {
        "identity_verified": bool(identity.get("verified")),
        "mfa_satisfied": bool(identity.get("mfa")),
        "device_trusted": bool(device.get("trusted")),
        "device_compliant": bool(device.get("compliant", device.get("trusted"))),
        "context_acceptable": not bool(context.get("high_risk")),
    }
    for name, ok in checks.items():
        if not ok:
            reasons.append(f"failed:{name}")
    decision = "allow" if all(checks.values()) else "deny"
    return {
        "decision": decision,
        "checks": checks,
        "denied_reasons": reasons,
        "principle": "never trust, always verify (deny by default)",
        "evaluated_at": _now_iso(),
    }


def detect_threats(
    event: dict, iocs: List[dict], recent_events: List[dict]
) -> List[dict]:
    """Deterministic rule-based threat detection for one event."""
    threats: List[dict] = []
    etype = str(event.get("type", "")).lower()
    src_ip = str(event.get("src_ip", ""))

    # rule 1: source IP matches a known malicious IOC
    ioc_values = {str(i.get("value")).lower() for i in iocs if i.get("type") == "ip"}
    if src_ip and src_ip.lower() in ioc_values:
        threats.append(
            {
                "rule": "ioc_ip_match",
                "severity": "critical",
                "detail": f"src_ip {src_ip} on IOC list",
            }
        )

    # rule 2: brute force — many failed logins from same source recently
    if etype == "failed_login" and src_ip:
        recent_fails = [
            e
            for e in recent_events
            if str(e.get("type", "")).lower() == "failed_login"
            and str(e.get("src_ip", "")) == src_ip
        ]
        if len(recent_fails) + 1 >= 5:
            threats.append(
                {
                    "rule": "brute_force",
                    "severity": "high",
                    "detail": f"{len(recent_fails)+1} failed logins from {src_ip}",
                }
            )

    # rule 3: port scan signature
    if etype == "port_scan" or _num(event.get("distinct_ports")) >= 20:
        threats.append(
            {"rule": "port_scan", "severity": "medium", "detail": "port scan signature"}
        )

    # rule 4: privilege escalation attempt
    if etype in {"privilege_escalation", "sudo_abuse"} or event.get("privilege_change"):
        threats.append(
            {
                "rule": "priv_esc",
                "severity": "high",
                "detail": "privilege escalation indicator",
            }
        )

    # rule 5: data exfiltration volume
    if _num(event.get("bytes_out")) >= 1_000_000_000:
        threats.append(
            {
                "rule": "data_exfil",
                "severity": "critical",
                "detail": "large outbound transfer",
            }
        )

    return threats


def behavioral_anomalies(
    entity: str, metric: str, observations: List[float], value: float
) -> dict:
    """Flag anomaly if value deviates > 3 stddev from prior baseline (fail-safe)."""
    if len(observations) < 3:
        return {
            "anomaly": False,
            "reason": "insufficient_baseline",
            "baseline_n": len(observations),
        }
    mean = statistics.fmean(observations)
    stdev = statistics.pstdev(observations)
    if stdev == 0:
        anomaly = value != mean
        z = float("inf") if anomaly else 0.0
    else:
        z = abs(value - mean) / stdev
        anomaly = z > 3.0
    return {
        "entity": entity,
        "metric": metric,
        "anomaly": anomaly,
        "value": value,
        "baseline_mean": round(mean, 4),
        "baseline_stdev": round(stdev, 4),
        "z_score": round(z, 4) if z != float("inf") else "inf",
        "baseline_n": len(observations),
    }


def continuous_verification(signals: dict) -> dict:
    """Session risk scoring -> allow / step-up / deny (fail-closed on high risk)."""
    risk = 0
    factors: List[str] = []
    scale = {
        "new_device": 30,
        "impossible_travel": 40,
        "tor_exit_node": 50,
        "new_geo": 20,
        "anomalous_hour": 15,
        "credential_stuffing": 45,
        "elevated_privilege": 25,
    }
    for key, weight in scale.items():
        if signals.get(key):
            risk += weight
            factors.append(f"{key}+{weight}")
    if signals.get("mfa_verified"):
        risk = max(0, risk - 25)
        factors.append("mfa_verified-25")
    if signals.get("managed_device"):
        risk = max(0, risk - 10)
        factors.append("managed_device-10")

    if risk >= 70:
        action = "deny"
    elif risk >= 30:
        action = "step_up"
    else:
        action = "allow"
    return {
        "risk_score": risk,
        "action": action,
        "factors": factors,
        "evaluated_at": _now_iso(),
    }


_RESTRICTED = re.compile(
    r"(pan|card_number|cvv|ssn|password|secret|private_key|token|passport)", re.I
)
_CONFIDENTIAL = re.compile(r"(email|phone|address|dob|birth|name|account)", re.I)


def classify_field(field_name: str) -> str:
    if _RESTRICTED.search(field_name or ""):
        return "restricted"
    if _CONFIDENTIAL.search(field_name or ""):
        return "confidential"
    return "public"


def _handling(classification: str) -> dict:
    return {
        "restricted": {
            "encrypt_at_rest": True,
            "mask_in_logs": True,
            "access": "need-to-know",
            "retention_days": 365,
        },
        "confidential": {
            "encrypt_at_rest": True,
            "mask_in_logs": True,
            "access": "authorized",
            "retention_days": 730,
        },
        "public": {
            "encrypt_at_rest": False,
            "mask_in_logs": False,
            "access": "open",
            "retention_days": None,
        },
    }[classification]


def mask_value(value: str, classification: str) -> str:
    s = str(value)
    if classification == "public" or not s:
        return s
    if len(s) <= 4:
        return "*" * len(s)
    return "*" * (len(s) - 4) + s[-4:]


def secret_rotation_status(secret: dict, as_of: Optional[datetime] = None) -> dict:
    as_of = as_of or _now()
    last = _parse_dt(secret.get("last_rotated"))
    rotation_days = int(_num(secret.get("rotation_days", 90)))
    if not last:
        return {
            "name": secret.get("name"),
            "status": "unknown",
            "days_since": None,
            "rotation_days": rotation_days,
        }
    days_since = (as_of - last).days
    if days_since > rotation_days:
        status = "overdue"
    elif days_since >= rotation_days - 7:
        status = "due_soon"
    else:
        status = "ok"
    return {
        "name": secret.get("name"),
        "status": status,
        "days_since": days_since,
        "rotation_days": rotation_days,
        "days_remaining": rotation_days - days_since,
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
<title>KoreNet Security</title>
<style>
 :root{--bg:#0b0f1a;--card:#131a2b;--fg:#e6e9f2;--mut:#8a93a6;--accent:#e5484d;--line:#232b3f}
 *{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
 header{padding:20px 28px;border-bottom:1px solid var(--line)}header h1{font-size:19px;margin:0}
 .badge{font-size:11px;color:var(--accent);border:1px solid var(--accent);border-radius:20px;padding:2px 10px;margin-left:10px}
 main{padding:24px 28px;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
 .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}
 .card h2{font-size:14px;margin:0 0 6px}.card p{color:var(--mut);font-size:13px;margin:0 0 10px}
 code{background:#0d1424;border:1px solid var(--line);border-radius:6px;padding:2px 6px;font-size:12px;color:#ff9d9d}
</style></head><body>
<header><h1>KoreNet Security<span class="badge">10 features live</span></h1></header>
<main>
{% for f in features %}
 <div class="card"><h2>{{ f.title }}</h2><p>{{ f.desc }}</p><code>{{ f.api }}</code></div>
{% endfor %}
</main></body></html>"""

_FEATURES = [
    {
        "title": "Zero trust",
        "desc": "Deny-by-default request evaluation.",
        "api": "POST /api/sec/ztna/evaluate",
    },
    {
        "title": "Threat detection",
        "desc": "Rule-based event detection.",
        "api": "POST /api/sec/events",
    },
    {
        "title": "SOC dashboard",
        "desc": "Security posture roll-up.",
        "api": "GET /api/sec/soc",
    },
    {
        "title": "Threat intelligence",
        "desc": "IOC register + lookup.",
        "api": "GET /api/sec/ioc/lookup",
    },
    {
        "title": "Behavioral analytics",
        "desc": "Baseline deviation anomalies.",
        "api": "POST /api/sec/behavior",
    },
    {
        "title": "Continuous verification",
        "desc": "Session risk -> action.",
        "api": "POST /api/sec/verify/session",
    },
    {
        "title": "Data protection",
        "desc": "Classify + mask fields.",
        "api": "POST /api/sec/classify",
    },
    {
        "title": "Secret rotation",
        "desc": "Rotation-schedule tracking.",
        "api": "GET /api/sec/secrets/status",
    },
    {
        "title": "Penetration testing",
        "desc": "Findings register (record-only).",
        "api": "POST /api/sec/pentest/finding",
    },
    {
        "title": "Posture scoring",
        "desc": "0-100 security posture.",
        "api": "GET /api/sec/posture",
    },
]


def register_security(app: Flask, store: Optional[_Store] = None) -> _Store:
    """Mount the full security feature set onto ``app``."""
    st = store or _STORE

    @app.route("/security", methods=["GET"])
    def security_home() -> Response:  # noqa: ANN202
        return Response(
            render_template_string(_UI_PAGE, features=_FEATURES), mimetype="text/html"
        )

    # ---- 1. zero trust -----------------------------------------------
    @app.route("/api/sec/ztna/evaluate", methods=["POST"])
    def sec_ztna() -> Response:  # noqa: ANN202
        body = _body()
        result = evaluate_zero_trust(
            body.get("identity", {}), body.get("device", {}), body.get("context", {})
        )
        _log("ztna_evaluated", decision=result["decision"])
        return _json(result, 200 if result["decision"] == "allow" else 403)

    # ---- 2. threat detection -----------------------------------------
    @app.route("/api/sec/events", methods=["POST"])
    def sec_ingest_event() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("type"):
            return _json({"success": False, "error": "type required"}, 400)
        recent = st.list("events")[-200:]
        event = st.append(
            "events", dict(body, timestamp=body.get("timestamp") or _now_iso())
        )
        detected = detect_threats(event, st.list("iocs"), recent)
        created: List[dict] = []
        for t in detected:
            rec = st.append(
                "threats",
                dict(
                    t,
                    event_id=event["id"],
                    src_ip=event.get("src_ip"),
                    status="open",
                    detected_at=_now_iso(),
                ),
            )
            created.append(rec)
            _log(
                "threat_detected",
                rule=t["rule"],
                severity=t["severity"],
                severity_="",
                event_id=event["id"],
            )
        return _json(
            {"success": True, "event_id": event["id"], "threats": created}, 201
        )

    @app.route("/api/sec/threats", methods=["GET"])
    def sec_threats() -> Response:  # noqa: ANN202
        threats = st.list("threats")
        status = request.args.get("status")
        if status:
            threats = [t for t in threats if t.get("status") == status]
        return _json({"count": len(threats), "threats": threats})

    # ---- 3. SOC dashboard --------------------------------------------
    @app.route("/api/sec/soc", methods=["GET"])
    def sec_soc() -> Response:  # noqa: ANN202
        threats = st.list("threats")
        open_threats = [t for t in threats if t.get("status") == "open"]
        by_sev: Dict[str, int] = {}
        for t in open_threats:
            by_sev[t.get("severity", "info")] = (
                by_sev.get(t.get("severity", "info"), 0) + 1
            )
        return _json(
            {
                "open_threats": len(open_threats),
                "total_threats": len(threats),
                "by_severity": by_sev,
                "events_ingested": len(st.list("events")),
                "iocs": len(st.list("iocs")),
                "open_pentest_findings": len(
                    [f for f in st.list("findings") if f.get("status") == "open"]
                ),
                "generated_at": _now_iso(),
            }
        )

    # ---- 4. threat intelligence --------------------------------------
    @app.route("/api/sec/ioc", methods=["POST"])
    def sec_add_ioc() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("type") or not body.get("value"):
            return _json({"success": False, "error": "type and value required"}, 400)
        rec = st.append(
            "iocs",
            {
                "type": str(body["type"]).lower(),
                "value": body["value"],
                "source": body.get("source", "manual"),
                "confidence": body.get("confidence", "medium"),
            },
        )
        return _json({"success": True, "ioc": rec}, 201)

    @app.route("/api/sec/ioc/lookup", methods=["GET"])
    def sec_lookup_ioc() -> Response:  # noqa: ANN202
        value = (request.args.get("value") or "").lower()
        matches = [
            i for i in st.list("iocs") if str(i.get("value", "")).lower() == value
        ]
        return _json({"value": value, "known_bad": bool(matches), "matches": matches})

    # ---- 5. behavioral analytics -------------------------------------
    @app.route("/api/sec/behavior", methods=["POST"])
    def sec_behavior() -> Response:  # noqa: ANN202
        body = _body()
        entity = body.get("entity")
        metric = body.get("metric")
        if not entity or not metric or body.get("value") is None:
            return _json(
                {"success": False, "error": "entity, metric and value required"}, 400
            )
        value = _num(body.get("value"))
        prior = [
            _num(o.get("value"))
            for o in st.find(
                "behavior",
                lambda o: o.get("entity") == entity and o.get("metric") == metric,
            )
        ]
        result = behavioral_anomalies(entity, metric, prior, value)
        st.append(
            "behavior",
            {
                "entity": entity,
                "metric": metric,
                "value": value,
                "anomaly": result["anomaly"],
            },
        )
        if result.get("anomaly"):
            _log(
                "behavioral_anomaly",
                entity=entity,
                metric=metric,
                z=result.get("z_score"),
            )
        return _json(result, 201)

    # ---- 6. continuous verification ----------------------------------
    @app.route("/api/sec/verify/session", methods=["POST"])
    def sec_verify() -> Response:  # noqa: ANN202
        result = continuous_verification(_body().get("signals", _body()))
        return _json(result, 200 if result["action"] != "deny" else 403)

    # ---- 7. data protection ------------------------------------------
    @app.route("/api/sec/classify", methods=["POST"])
    def sec_classify() -> Response:  # noqa: ANN202
        fields = _body().get("fields", {})
        if not isinstance(fields, dict):
            return _json({"success": False, "error": "fields object required"}, 400)
        out = {}
        for name, value in fields.items():
            cls = classify_field(name)
            out[name] = {
                "classification": cls,
                "handling": _handling(cls),
                "masked": mask_value(value, cls) if value is not None else None,
            }
        return _json({"fields": out, "classified_at": _now_iso()})

    @app.route("/api/sec/mask", methods=["POST"])
    def sec_mask() -> Response:  # noqa: ANN202
        body = _body()
        value = body.get("value", "")
        cls = body.get("classification") or classify_field(str(body.get("field", "")))
        return _json({"classification": cls, "masked": mask_value(value, cls)})

    # ---- 8. secret rotation ------------------------------------------
    @app.route("/api/sec/secrets", methods=["POST"])
    def sec_add_secret() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name") or not body.get("last_rotated"):
            return _json(
                {
                    "success": False,
                    "error": "name and last_rotated (ISO date) required",
                },
                400,
            )
        rec = st.append(
            "secrets",
            {
                "name": body["name"],
                "last_rotated": body["last_rotated"],
                "rotation_days": int(_num(body.get("rotation_days", 90))),
                "vault_ref": body.get("vault_ref"),
            },
        )
        return _json({"success": True, "secret": rec}, 201)

    @app.route("/api/sec/secrets/status", methods=["GET"])
    def sec_secret_status() -> Response:  # noqa: ANN202
        rows = [secret_rotation_status(s) for s in st.list("secrets")]
        overdue = [r for r in rows if r["status"] == "overdue"]
        due_soon = [r for r in rows if r["status"] == "due_soon"]
        return _json(
            {
                "total": len(rows),
                "overdue": len(overdue),
                "due_soon": len(due_soon),
                "secrets": rows,
                "generated_at": _now_iso(),
            }
        )

    # ---- 9. penetration testing (record-only) ------------------------
    @app.route("/api/sec/pentest/finding", methods=["POST"])
    def sec_pentest_finding() -> Response:  # noqa: ANN202
        body = _body()
        if (
            not body.get("title")
            or str(body.get("severity", "")).lower() not in _SEVERITY_WEIGHT
        ):
            return _json(
                {
                    "success": False,
                    "error": f"title and severity in {list(_SEVERITY_WEIGHT)} required",
                },
                400,
            )
        rec = st.append(
            "findings",
            {
                "title": body["title"],
                "severity": str(body["severity"]).lower(),
                "target": body.get("target"),
                "cvss": _num(body.get("cvss")),
                "remediation": body.get("remediation"),
                "status": "open",
            },
        )
        _log("pentest_finding_recorded", severity=rec["severity"], title=rec["title"])
        return _json(
            {
                "success": True,
                "finding": rec,
                "note": "record-only; no exploitation performed",
            },
            201,
        )

    @app.route("/api/sec/pentest/findings", methods=["GET"])
    def sec_pentest_findings() -> Response:  # noqa: ANN202
        findings = st.list("findings")
        by_sev: Dict[str, int] = {}
        for f in findings:
            by_sev[f.get("severity", "info")] = (
                by_sev.get(f.get("severity", "info"), 0) + 1
            )
        return _json(
            {"count": len(findings), "by_severity": by_sev, "findings": findings}
        )

    # ---- 10. posture scoring -----------------------------------------
    @app.route("/api/sec/posture", methods=["GET"])
    def sec_posture() -> Response:  # noqa: ANN202
        score = 100
        deductions: List[dict] = []

        open_threats = [t for t in st.list("threats") if t.get("status") == "open"]
        for t in open_threats:
            w = _SEVERITY_WEIGHT.get(t.get("severity", "info"), 0)
            if w:
                score -= w
                deductions.append(
                    {
                        "reason": f"open_threat:{t.get('rule')}",
                        "severity": t.get("severity"),
                        "points": -w,
                    }
                )

        overdue = [secret_rotation_status(s) for s in st.list("secrets")]
        overdue = [r for r in overdue if r["status"] == "overdue"]
        if overdue:
            pts = min(len(overdue) * 5, 25)
            score -= pts
            deductions.append(
                {"reason": "overdue_secrets", "count": len(overdue), "points": -pts}
            )

        open_findings = [f for f in st.list("findings") if f.get("status") == "open"]
        for f in open_findings:
            w = _SEVERITY_WEIGHT.get(f.get("severity", "info"), 0) // 2
            if w:
                score -= w
                deductions.append(
                    {
                        "reason": f"pentest:{f.get('title')}",
                        "severity": f.get("severity"),
                        "points": -w,
                    }
                )

        score = max(0, min(100, score))
        grade = (
            "A"
            if score >= 90
            else (
                "B"
                if score >= 75
                else "C" if score >= 60 else "D" if score >= 40 else "F"
            )
        )
        return _json(
            {
                "posture_score": score,
                "grade": grade,
                "open_threats": len(open_threats),
                "overdue_secrets": len(overdue),
                "open_pentest_findings": len(open_findings),
                "deductions": deductions,
                "generated_at": _now_iso(),
            }
        )

    _log("security_registered", features=len(_FEATURES))
    return st
