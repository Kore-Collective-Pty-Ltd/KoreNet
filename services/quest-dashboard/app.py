import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone

import jwt as _pyjwt
import requests as _api_requests
from flask import (
    Flask,
    jsonify,
    redirect,
    render_template_string,
    request,
    session,
    url_for,
)
from flask_cors import CORS

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(message)s",
    level=logging.INFO,
)

import os as _os
import sys as _sys

_shared = _os.path.join(_os.path.dirname(__file__), "..", "shared")
if _shared not in _sys.path:
    _sys.path.insert(0, _shared)
import truth_panel  # noqa: E402
from ai_chat_popout import register as register_ai_chat_popout  # noqa: E402

from korenet_auth import register_auth  # noqa: E402

app = Flask(__name__)

# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402

    register_ux(app, service_name="QUEST Dashboard")
except Exception:
    pass
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="QUEST Dashboard · quest.korenet.cloud")
register_ai_chat_popout(app, brand="QUEST", service="quest-dashboard")

# ─────────── Sovereign Observability ─────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="quest-dashboard", service_version="3.0.0")
    _obs.init_app(app)
except Exception:
    pass
# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402

    _apex_cp = register_apex_elite(app, "quest")
except Exception:  # pragma: no cover
    pass

_JWT_ISSUER = os.getenv("JWT_ISSUER", "korenet.cloud")
_JWT_AUDIENCE = os.getenv("JWT_AUDIENCE", "api.korenet.cloud")
_QUEST_BASE = "/api/v1/quest-hyperledger"


# ─────────── KoreNet.API client (fail-closed, no fabricated data) ────────


def _service_token() -> str:
    secret = os.getenv("KORENET_JWT_SECRET") or os.getenv("KORENET_SIGNING_KEY") or ""
    if not secret:
        return ""
    now = int(time.time())
    return _pyjwt.encode(
        {
            "iss": _JWT_ISSUER,
            "aud": _JWT_AUDIENCE,
            "sub": "quest-dashboard",
            "iat": now,
            "nbf": now,
            "exp": now + 300,
            "role": "service",
        },
        secret,
        algorithm="HS256",
    )


def _api_get(path: str) -> dict:
    api_base = os.getenv("KORENET_API_URL", "").rstrip("/")
    if not api_base:
        return {"ok": False, "error": "KORENET_API_URL not configured"}
    headers = {"Accept": "application/json", "X-Correlation-ID": str(uuid.uuid4())}
    token = _service_token()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        resp = _api_requests.get(
            f"{api_base}{_QUEST_BASE}{path}", headers=headers, timeout=8
        )
    except Exception as exc:  # noqa: BLE001 - surfaced, not swallowed
        return {"ok": False, "error": str(exc)[:300]}
    body = None
    try:
        body = resp.json()
    except Exception:
        pass
    return {"ok": resp.ok, "http_status": resp.status_code, "body": body}


def _api_post(path: str, payload: dict) -> dict:
    api_base = os.getenv("KORENET_API_URL", "").rstrip("/")
    if not api_base:
        return {"ok": False, "error": "KORENET_API_URL not configured"}
    headers = {"Accept": "application/json", "X-Correlation-ID": str(uuid.uuid4())}
    token = _service_token()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        resp = _api_requests.post(
            f"{api_base}{_QUEST_BASE}{path}", json=payload, headers=headers, timeout=15
        )
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}
    try:
        body = resp.json()
    except Exception:
        body = {"raw": resp.text[:2000]}
    return {"ok": resp.ok, "http_status": resp.status_code, "body": body}


# ─────────── Dashboard page ─────────────────────────────────────────────

_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Q.U.E.S.T. &mdash; Hyperledger Quantum</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:radial-gradient(ellipse at top,#0d1117 0%,#050810 60%);min-height:100vh;color:#c8d6e5;padding:32px}
h1{color:#ffd700;letter-spacing:3px;font-size:22px;margin-bottom:4px}
.sub{color:#8b949e;font-size:12px;margin-bottom:28px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:18px}
.card{background:linear-gradient(135deg,#0d1117,#161b22);border:1px solid #30363d;border-radius:12px;padding:20px 22px;margin-bottom:18px}
.card h2{font-size:15px;color:#58a6ff;margin-bottom:10px}
.meta{font-size:11px;color:#8b949e;margin-bottom:10px}
.ok{color:#3fb950}.err{color:#f85149}.warn{color:#d29922}
pre{background:#0a0f16;border:1px solid #21262d;border-radius:8px;padding:14px;overflow:auto;font-size:11px;max-height:420px;color:#9ecbff}
a{color:#58a6ff}
table{width:100%;border-collapse:collapse;font-size:12px}
td,th{border-bottom:1px solid #21262d;padding:6px 8px;text-align:left}
th{color:#8b949e;font-weight:600}
input,select{width:100%;padding:10px;margin:8px 0 14px;background:#161b22;border:1px solid #30363d;border-radius:6px;color:#e6edf3}
button{background:#238636;color:#fff;border:none;padding:10px 20px;border-radius:6px;cursor:pointer}
.badge{display:inline-block;padding:2px 10px;border-radius:10px;font-size:11px;font-weight:700}
.badge.pass{background:#12361f;color:#3fb950;border:1px solid #238636}
.badge.fail{background:#3d1418;color:#f85149;border:1px solid #f85149}
.brand{display:flex;align-items:center;gap:14px;margin-bottom:6px}.brand img{height:46px;filter:drop-shadow(0 0 10px rgba(255,215,0,.3))}
.seal{position:fixed;bottom:20px;right:24px;width:110px;opacity:.14;pointer-events:none;z-index:0}
</style></head><body>
<div class="brand"><img src="/static/branding/korenation_crest.png" alt="KoreNation"><h1>Q.U.E.S.T. HYPERLEDGER QUANTUM</h1></div>
<div class="sub">Sovereign registry dashboard &middot; declared spec values via KoreNet.API &middot; generated {{ generated_at }} &middot; <a href="/convert">Multi-Asset Converter</a> &middot; <a href="/settlement-slip">Settlement Slip Generator</a> &middot; <a href="/api/state">API</a></div>
{% if spec_error %}
<div class="card"><h2>Spec backend</h2><div class="err">{{ spec_error }}</div>
<div class="meta">The dashboard fails closed: panels show UNAVAILABLE rather than fabricated registry data.</div></div>
{% endif %}
<div class="grid">
{% for s in sections %}
<div class="card">
  <h2>{{ s.title }}</h2>
  <div class="meta">{% if s.ok %}<span class="ok">LIVE</span>{% else %}<span class="err">UNAVAILABLE &mdash; {{ s.error or ('HTTP ' ~ s.http_status|string) }}</span>{% endif %}</div>
  {% if s.ok and s.rows %}
  <table>{% for r in s.rows %}<tr><th>{{ r[0] }}</th><td>{{ r[1] }}</td></tr>{% endfor %}</table>
  {% endif %}
</div>
{% endfor %}
<div class="card">
  <h2>Spec-integrity diagnostics</h2>
  {% if diagnostics.ok and diagnostics.body %}
  <div class="meta"><span class="badge {{ 'pass' if diagnostics.body.overall == 'PASS' else 'fail' }}">{{ diagnostics.body.overall }}</span> &middot; {{ diagnostics.body.checks|length }} checks &middot; {{ diagnostics.body.correlationId }}</div>
  <table>{% for c in diagnostics.body.checks %}<tr><th>{{ c.check }}</th><td><span class="{{ 'ok' if c.result == 'PASS' else 'err' }}">{{ c.result }}</span>{% if c.recommendedAction %} &middot; <span class="warn">{{ c.recommendedAction }}</span>{% endif %}</td></tr>{% endfor %}</table>
  {% else %}
  <div class="meta"><span class="err">UNAVAILABLE</span></div>
  {% endif %}
</div>
</div>
<img class="seal" src="/static/branding/korenation_seal.png" alt=""></body></html>
"""


def _rows_from_mapping(mapping: dict, skip_keys=("note",)) -> list:
    return [
        (k, json.dumps(v) if isinstance(v, (dict, list)) else v)
        for k, v in mapping.items()
        if k not in skip_keys
    ]


@app.route("/")
def dashboard():
    fetch = {
        "Real-time liquidity map": _api_get("/liquidity-map"),
        "Payment rails": _api_get("/rails"),
        "Insurance coverage tracker": _api_get("/insurance"),
        "KoreChain integration": _api_get("/kore-integration"),
        "Compliance policy": _api_get("/compliance"),
        "Smart contracts": _api_get("/smart-contracts"),
        "Deployment registry": _api_get("/deployment"),
    }
    diagnostics = _api_get("/diagnostics")

    sections = []
    spec_error = None
    for title, resp in fetch.items():
        body = resp.get("body") if isinstance(resp.get("body"), dict) else {}
        sections.append(
            {
                "title": title,
                "ok": resp.get("ok") and bool(body),
                "error": resp.get("error"),
                "http_status": resp.get("http_status"),
                "rows": _rows_from_mapping(body),
            }
        )
    if not any(s["ok"] for s in sections):
        spec_error = (
            diagnostics.get("error") or "All quest-hyperledger endpoints unavailable"
        )

    return render_template_string(
        _PAGE,
        sections=sections,
        diagnostics=diagnostics,
        spec_error=spec_error,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
    )


# ─────────── JSON API (WEB/MOBILE/API/BANK_INTEGRATION access surface) ───


@app.route("/api/state")
def api_state():
    return jsonify(
        {
            "liquidityMap": _api_get("/liquidity-map"),
            "rails": _api_get("/rails"),
            "insurance": _api_get("/insurance"),
            "koreIntegration": _api_get("/kore-integration"),
            "compliance": _api_get("/compliance"),
            "smartContracts": _api_get("/smart-contracts"),
            "dashboardFeatures": _api_get("/dashboard-features"),
            "deployment": _api_get("/deployment"),
        }
    )


@app.route("/api/diagnostics")
def api_diagnostics():
    return jsonify(_api_get("/diagnostics"))


# ─────────── Multi-asset converter ──────────────────────────────────────

_CONVERT_FORM = """<!DOCTYPE html><html><head><meta charset="UTF-8">
<title>Multi-Asset Converter - Q.U.E.S.T. Hyperledger Quantum</title>
<style>body{font-family:-apple-system,sans-serif;background:#050810;color:#c8d6e5;padding:40px}
.card{max-width:520px;margin:0 auto;background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:28px}
input{width:100%;padding:10px;margin:10px 0 18px;background:#161b22;border:1px solid #30363d;border-radius:6px;color:#e6edf3}
button{background:#238636;color:#fff;border:none;padding:10px 20px;border-radius:6px;cursor:pointer}
.err{color:#f85149;margin-bottom:14px}.ok{color:#3fb950}.warn{color:#d29922}
a{color:#58a6ff;font-size:13px}</style></head><body>
<div class="card"><h2>Multi-Asset Converter</h2>
<p style="color:#8b949e;font-size:13px">Quotes resolve against the declared FX feed only — an unconfigured pair reports RATE_FEED_UNAVAILABLE rather than an invented price.</p>
{% if error %}<div class="err">{{ error }}</div>{% endif %}
{% if result %}<div class="ok">{{ result.status }}: {{ result.amount }} {{ result.from }} &rarr; {{ result.converted }} {{ result.to }} (rate {{ result.rate }})</div>
<div style="color:#8b949e;font-size:11px;margin-bottom:10px">correlationId {{ result.correlationId }}</div>{% endif %}
{% if unavailable %}<div class="warn">{{ unavailable }}</div>{% endif %}
<form method="post"><label>From asset</label><input name="from" required maxlength="32" value="{{ from_asset or 'USD' }}">
<label>To asset</label><input name="to" required maxlength="32" value="{{ to_asset or 'EUR' }}">
<label>Amount</label><input name="amount" required type="number" step="any" min="0" value="{{ amount or '' }}">
<button type="submit">Convert</button></form>
<p style="margin-top:14px"><a href="/">&larr; dashboard</a></p></div></body></html>"""


@app.route("/convert", methods=["GET", "POST"])
def convert():
    if request.method == "GET":
        return render_template_string(
            _CONVERT_FORM,
            error=None,
            result=None,
            unavailable=None,
            from_asset=None,
            to_asset=None,
            amount=None,
        )

    from_asset = (request.form.get("from") or "").strip()
    to_asset = (request.form.get("to") or "").strip()
    try:
        amount = float(request.form.get("amount") or "0")
    except ValueError:
        amount = 0.0

    resp = _api_post("/convert", {"from": from_asset, "to": to_asset, "amount": amount})
    body = resp.get("body") or {}
    if not resp.get("ok"):
        if body.get("status") == "RATE_FEED_UNAVAILABLE":
            return render_template_string(
                _CONVERT_FORM,
                error=None,
                result=None,
                unavailable=body.get("reason"),
                from_asset=from_asset,
                to_asset=to_asset,
                amount=amount,
            )
        return (
            render_template_string(
                _CONVERT_FORM,
                error=body.get("message")
                or body.get("reason")
                or resp.get("error")
                or f"HTTP {resp.get('http_status')}",
                result=None,
                unavailable=None,
                from_asset=from_asset,
                to_asset=to_asset,
                amount=amount,
            ),
            502,
        )
    return render_template_string(
        _CONVERT_FORM,
        error=None,
        result=body,
        unavailable=None,
        from_asset=from_asset,
        to_asset=to_asset,
        amount=amount,
    )


@app.route("/api/convert", methods=["POST"])
def api_convert():
    payload = request.get_json(silent=True) or {}
    return jsonify(_api_post("/convert", payload))


# ─────────── Settlement slip generator ──────────────────────────────────

_SLIP_FORM = """<!DOCTYPE html><html><head><meta charset="UTF-8">
<title>Settlement Slip Generator - Q.U.E.S.T. Hyperledger Quantum</title>
<style>body{font-family:-apple-system,sans-serif;background:#050810;color:#c8d6e5;padding:40px}
.card{max-width:560px;margin:0 auto;background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:28px}
input{width:100%;padding:10px;margin:10px 0 18px;background:#161b22;border:1px solid #30363d;border-radius:6px;color:#e6edf3}
button{background:#238636;color:#fff;border:none;padding:10px 20px;border-radius:6px;cursor:pointer}
.err{color:#f85149;margin-bottom:14px}.ok{color:#3fb950}
pre{background:#0a0f16;border:1px solid #21262d;border-radius:8px;padding:14px;overflow:auto;font-size:11px;color:#9ecbff}
a{color:#58a6ff;font-size:13px}</style></head><body>
<div class="card"><h2>Settlement Slip Generator</h2>
<p style="color:#8b949e;font-size:13px">Generates a sealed settlement-slip <b>evidence artifact</b> (RECORDED_INTENT). It authorises nothing — money movement requires the applicable governed runbook.</p>
{% if error %}<div class="err">{{ error }}</div>{% endif %}
{% if result %}<div class="ok">Slip recorded: {{ result.slipId }}</div><pre>{{ result_json }}</pre>{% endif %}
<form method="post"><label>Originator</label><input name="originator" required maxlength="256" value="{{ f.originator or '' }}">
<label>Beneficiary</label><input name="beneficiary" required maxlength="256" value="{{ f.beneficiary or '' }}">
<label>Amount</label><input name="amount" required type="number" step="any" min="0" value="{{ f.amount or '' }}">
<label>Currency</label><input name="currency" required maxlength="16" value="{{ f.currency or 'USD' }}">
<label>Rail</label><input name="rail" required maxlength="64" value="{{ f.rail or 'SWIFT' }}">
<label>Reference (optional)</label><input name="reference" maxlength="128" value="{{ f.reference or '' }}">
<button type="submit">Generate slip</button></form>
<p style="margin-top:14px"><a href="/">&larr; dashboard</a></p></div></body></html>"""


@app.route("/settlement-slip", methods=["GET", "POST"])
def settlement_slip():
    identity = session.get("user")
    if not identity:
        return redirect(
            url_for(
                "korenet_auth.login_page",
                error="Please sign in to generate a settlement slip",
            )
        )

    empty = {
        "originator": None,
        "beneficiary": None,
        "amount": None,
        "currency": None,
        "rail": None,
        "reference": None,
    }
    if request.method == "GET":
        return render_template_string(
            _SLIP_FORM, error=None, result=None, result_json=None, f=empty
        )

    form = {k: (request.form.get(k) or "").strip() for k in empty}
    try:
        amount = float(form["amount"] or "0")
    except ValueError:
        amount = 0.0

    resp = _api_post(
        "/settlement-slip",
        {
            "originator": form["originator"],
            "beneficiary": form["beneficiary"],
            "amount": amount,
            "currency": form["currency"],
            "rail": form["rail"],
            "reference": form["reference"] or None,
        },
    )
    body = resp.get("body") or {}
    if not resp.get("ok"):
        detail = body.get("detail") or {}
        if isinstance(detail, dict):
            error = (
                detail.get("message")
                or detail.get("reason")
                or json.dumps(detail)[:300]
            )
        else:
            error = (
                body.get("message")
                or resp.get("error")
                or f"HTTP {resp.get('http_status')}"
            )
        # A PNR gate refusal is a real outcome — surface it, don't hide it.
        return (
            render_template_string(
                _SLIP_FORM, error=error, result=None, result_json=None, f=form
            ),
            502,
        )

    return render_template_string(
        _SLIP_FORM,
        error=None,
        result=body,
        result_json=json.dumps(body, indent=2)[:8000],
        f=form,
    )


@app.route("/api/settlement-slip/<slip_id>")
def api_get_slip(slip_id):
    return jsonify(_api_get(f"/settlement-slip/{slip_id}"))


# ─────────── Health & housekeeping ──────────────────────────────────────


@app.route("/health")
def health():
    return jsonify(truth_panel.process_health('quest-dashboard'))


@app.route("/ready")
def ready():
    missing = [
        name
        for name, value in (
            ("KORENET_API_URL", os.getenv("KORENET_API_URL", "").strip()),
            ("KORENET_JWT_SECRET", _service_token()),
        )
        if not value
    ]
    if missing:
        return jsonify({"status": "not-ready", "missing": missing}), 503
    return jsonify({"status": "ready", "service": 'quest-dashboard', "scope": "process_only", "checks": {}, "blocked": None})


@app.errorhandler(400)
def bad_request(e):
    return jsonify({"error": "Bad Request", "message": str(e)}), 400


@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Not Found", "message": str(e)}), 404


@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({"error": "Method Not Allowed", "message": str(e)}), 405


@app.errorhandler(500)
def internal_error(e):
    return (
        jsonify(
            {
                "error": "Internal Server Error",
                "message": "An unexpected error occurred",
            }
        ),
        500,
    )


@app.before_request
def _before_req():
    from flask import g
    from flask import request as _req

    g.request_id = _req.headers.get("X-Request-ID") or str(uuid.uuid4())
    if not _req.path.startswith("/health"):
        app.logger.info(
            "request method=%s path=%s rid=%s",
            _req.method,
            _req.path,
            g.request_id,
        )


@app.after_request
def add_security_headers(response):
    from flask import g

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob: https:; "
        "font-src 'self' data:; "
        "connect-src 'self' https:; "
        "frame-ancestors 'self' https://*.korenet.cloud;"
    )
    response.headers["Permissions-Policy"] = (
        "geolocation=(), microphone=(), camera=(), payment=(), usb=(), interest-cohort=()"
    )
    response.headers["X-Request-ID"] = getattr(g, "request_id", "")
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
