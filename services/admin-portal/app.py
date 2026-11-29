import base64
import hashlib
import hmac
import json
import logging
import time
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory, session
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
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="Admin Portal · admin.korenet.cloud")
register_ai_chat_popout(app, brand="Admin", service="admin-portal")
# ─────────── Documents feature layer ─────────────────────────────────────
from documents import register_documents  # noqa: E402

register_documents(app)

# ─────────── UX enhancement layer (fail-safe) ────────────────────────────
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="Admin Portal")
except Exception:
    pass

# ─────────── Sovereign Observability ─────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="admin-portal", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass

# ─────────────── Apex Elite Master Control Plane ────────────────────────────
from apex_elite_control_plane import register_apex_elite  # noqa: E402

_apex_cp = register_apex_elite(app, "admin")

BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

# ─────────────── Live admin data proxy ────────────────────────────────────
# Admin API endpoints proxy to the live KoreNet.API admin surface. When the
# upstream is not configured/unreachable the endpoint fails closed (503 via
# the shared no-stubs contract) — never fabricated users/tenants/queues.
KORENET_API_URL = os.getenv("KORENET_API_URL", "").rstrip("/")

try:
    from korenet_no_stubs import reject_synthetic  # noqa: E402
except Exception:  # pragma: no cover - sparse trees

    def reject_synthetic(endpoint: str):  # type: ignore
        return (
            jsonify(
                {
                    "success": False,
                    "error": "SYNTHETIC_ENDPOINT_DISABLED",
                    "detail": (
                        f"{endpoint} requires live KoreNet.API integration; "
                        "synthetic responses are disabled (NO_STUBS=true)."
                    ),
                }
            ),
            503,
        )


def _admin_api_proxy():
    """Proxy the current request to the live KoreNet.API admin surface.

    Returns a Flask response: the upstream JSON when reachable, or an honest
    fail-closed 5xx when the live backend is not configured/unreachable.
    """
    if not KORENET_API_URL:
        blocked = reject_synthetic(request.path)
        if blocked is not None:
            return blocked
        return (
            jsonify({"success": False, "error": "KORENET_API_NOT_CONFIGURED"}),
            503,
        )
    import requests as _requests

    upstream = f"{KORENET_API_URL}{request.path}"
    fwd_headers = {
        k: v
        for k, v in request.headers.items()
        if k.lower() in ("authorization", "x-correlation-id", "x-request-id")
    }
    try:
        resp = _requests.get(upstream, headers=fwd_headers, timeout=8)
    except Exception as exc:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "KORENET_API_UNREACHABLE",
                    "detail": f"Live admin backend unreachable: {exc}",
                }
            ),
            503,
        )
    if resp.status_code >= 400:
        try:
            return jsonify(resp.json()), resp.status_code
        except Exception:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "KORENET_API_ERROR",
                        "detail": f"Live admin backend returned HTTP {resp.status_code}",
                    }
                ),
                resp.status_code,
            )
    try:
        return jsonify(resp.json()), 200
    except Exception:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "KORENET_API_BAD_RESPONSE",
                    "detail": "Live admin backend returned a non-JSON response",
                }
            ),
            502,
        )

# ─────────────── React SPA serving ─────────────────────────────────────────
# The portal UI is the AdminPortal React build shipped in the image under
# ADMIN_STATIC_ROOT. Non-API paths serve the SPA; /api/* keeps proxying to
# live KoreNet.API and never returns fabricated data.

STATIC_ROOT = Path(os.environ.get("ADMIN_STATIC_ROOT", "/app/static")).resolve()


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def spa(path: str):
    """Serve the built SPA; fall back to index.html for client-side routes."""
    if path.startswith(("api/", "auth/")):
        abort(404)
    if path and (STATIC_ROOT / path).is_file():
        return send_from_directory(STATIC_ROOT, path)
    return send_from_directory(STATIC_ROOT, "index.html")

# ── API endpoints ──────────────────────────────────────────────────────────


@app.route("/api/admin/users", methods=["GET"])
def api_users():
    """Live KoreNet.API admin users - proxied; fails closed when unwired."""
    return _admin_api_proxy()


@app.route("/api/admin/tenants", methods=["GET"])
def api_tenants():
    """Live KoreNet.API tenants - proxied; fails closed when unwired."""
    return _admin_api_proxy()


@app.route("/api/admin/payments/queue", methods=["GET"])
def api_payment_queue():
    """Live payment queue - proxied; fails closed when unwired."""
    return _admin_api_proxy()


@app.route("/api/admin/compliance/alerts", methods=["GET"])
def api_compliance_alerts():
    """Live compliance alerts - proxied; fails closed when unwired."""
    return _admin_api_proxy()


@app.route("/api/apex/integration-status")
def api_apex_integration_status():
    """Cross-portal Omega Ultra federation health (Admin mesh)."""
    import sys as _sys

    _shared = os.path.join(os.path.dirname(__file__), "..", "shared")
    if _shared not in _sys.path:
        _sys.path.insert(0, _shared)
    from portal_integration_mesh import build_integration_status  # noqa: E402

    no_recurse = request.args.get("no_recurse") == "1"
    return jsonify(
        build_integration_status(
            "admin",
            service_name="Admin Portal · admin.korenet.cloud",
            public_url=os.environ.get("ADMIN_PORTAL_PUBLIC_URL", "https://admin.korenet.cloud"),
            no_recurse=no_recurse,
        )
    )


@app.route("/health")
def health():
    return jsonify(truth_panel.process_health('admin-portal'))


@app.route("/ready")
def ready():
    return jsonify({"status": "ready", "service": 'admin-portal', "scope": "process_only", "checks": {}, "blocked": None})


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
        "frame-src 'self' https://*.korenet.cloud; frame-ancestors 'self' https://*.korenet.cloud;"
    )
    response.headers["Permissions-Policy"] = (
        "geolocation=(), microphone=(), camera=(), payment=(), usb=(), interest-cohort=()"
    )
    response.headers["X-Request-ID"] = getattr(g, "request_id", "")
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


# ─────────── Unified Command Console ─────────────────────────────────────────
# Live operational view: probes every desk through its public endpoint and
# reports real status. Nothing is fabricated — a desk that does not answer is
# shown as DOWN.

_COMMAND_TARGETS = [
    ("Admin Portal", "https://admin.korenet.cloud"),
    ("SuperAdmin", "https://superadmin.korenet.cloud"),
    ("Treasury", "https://treasury.korenet.cloud"),
    ("Vaults", "https://vaults.korenet.cloud"),
    ("Cards", "https://cards.korenet.cloud"),
    ("Settlement", "https://settlement.korenet.cloud"),
    ("Payments", "https://payments.korenet.cloud"),
    ("Ledger", "https://ledger.korenet.cloud"),
    ("Crypto", "https://crypto.korenet.cloud"),
    ("Overdrafts", "https://overdraft.korenet.cloud"),
    ("Approvals", "https://approvals.korenet.cloud"),
    ("CRM", "https://crm.korenet.cloud"),
    ("Business Suite", "https://suite.korenet.cloud"),
    ("Compliance", "https://compliance.korenet.cloud"),
    ("KoreNet API", "https://api.korenet.cloud"),
    ("Command Center", "https://commandcenter.korenet.cloud"),
    ("Control Center", "https://controlcenter.korenet.cloud"),
]


def _probe_target(item):
    import concurrent.futures  # noqa: PLC0415 - resolved per call for gunicorn workers

    name, base = item
    import requests as _requests  # noqa: PLC0415

    for path in ("/health", "/healthz", "/"):
        try:
            resp = _requests.get(
                base + path, timeout=6, verify=False, allow_redirects=False
            )
            code = resp.status_code
        except Exception as exc:  # noqa: BLE001 - surfaced, not swallowed
            return {"name": name, "url": base, "ok": False,
                    "status": "DOWN", "error": str(exc)[:160]}
        if code == 200:
            return {"name": name, "url": base, "ok": True,
                    "status": "LIVE", "http_status": code}
        if code in (301, 302, 401, 403):
            return {"name": name, "url": base, "ok": True,
                    "status": "AUTH-GATED", "http_status": code}
    return {"name": name, "url": base, "ok": False,
            "status": "ERROR", "http_status": code}


def _probe_all():
    import concurrent.futures  # noqa: PLC0415

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        return list(pool.map(_probe_target, _COMMAND_TARGETS))


@app.route("/api/command/status")
def api_command_status():
    results = _probe_all()
    live = sum(1 for r in results if r["status"] == "LIVE")
    gated = sum(1 for r in results if r["status"] == "AUTH-GATED")
    return jsonify({
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "live": live,
        "auth_gated": gated,
        "down": [r["name"] for r in results if not r["ok"]],
        "desks": results,
    })


_COMMAND_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>OneKore &mdash; Command Console</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:radial-gradient(ellipse at top,#0d1117 0%,#050810 60%);min-height:100vh;color:#c8d6e5;padding:32px}
h1{color:#ffd700;letter-spacing:3px;font-size:22px;margin-bottom:4px}
.sub{color:#8b949e;font-size:12px;margin-bottom:24px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px}
.desk{background:linear-gradient(135deg,#0d1117,#161b22);border:1px solid #30363d;border-radius:10px;padding:16px 18px}
.desk a{color:#58a6ff;font-weight:600;font-size:14px;text-decoration:none}
.desk a:hover{text-decoration:underline}
.badge{display:inline-block;font-size:10px;font-weight:700;letter-spacing:1px;padding:3px 8px;border-radius:10px;margin-top:10px}
.LIVE{background:#0d2818;color:#3fb950;border:1px solid #238636}
.AUTH-GATED{background:#1a2332;color:#58a6ff;border:1px solid #1a3a5a}
.DOWN,.ERROR{background:#2d1215;color:#f85149;border:1px solid #6e2328}
.meta{font-size:11px;color:#8b949e;margin-top:6px}
.summary{font-size:13px;color:#c8d6e5;margin-bottom:18px}
.summary b{color:#ffd700}
.brand{display:flex;align-items:center;gap:14px;margin-bottom:6px}.brand img{height:46px;filter:drop-shadow(0 0 10px rgba(255,215,0,.3))}.seal{position:fixed;bottom:20px;right:24px;width:110px;opacity:.14;pointer-events:none;z-index:0}
</style></head><body>
<div class="brand"><img src="/branding/korenation_crest.png" alt="KoreNation"><h1>ONEKORE COMMAND</h1></div>
<div class="sub">Unified operational console &middot; every desk probed live &middot; {{ generated_at }}</div>
<div class="summary"><b>{{ live }}</b> live &middot; <b>{{ gated }}</b> auth-gated &middot; <b>{{ down|length }}</b> down{% if down %}: {{ down|join(', ') }}{% endif %}</div>
<div class="grid">
{% for d in desks %}
<div class="desk">
  <a href="{{ d.url }}">{{ d.name }}</a>
  <div><span class="badge {{ d.status }}">{{ d.status }}</span></div>
  <div class="meta">{% if d.http_status %}HTTP {{ d.http_status }}{% endif %}{{ d.error or '' }}</div>
</div>
{% endfor %}
</div>
<img class="seal" src="/branding/korenation_seal.png" alt=""></body></html>
"""


@app.route("/command")
def command_console():
    from flask import render_template_string  # noqa: PLC0415

    results = _probe_all()
    return render_template_string(
        _COMMAND_PAGE,
        desks=results,
        live=sum(1 for r in results if r["status"] == "LIVE"),
        gated=sum(1 for r in results if r["status"] == "AUTH-GATED"),
        down=[r["name"] for r in results if not r["ok"]],
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
    )


# ─────────── Generic live API proxy (same-origin, service-auth) ──────────────
# The SPA calls /api/* on this origin (no CORS). These routes forward to the
# live KoreNet.API with a short-lived service JWT when the browser carries no
# Bearer token. Upstream failures surface honestly — never fabricated data.

def _service_jwt() -> str:
    secret = (
        os.getenv("KORENET_JWT_SECRET")
        or os.getenv("KORENET_SIGNING_KEY")
        or os.getenv("JWT_SECRET")
        or ""
    ).strip()
    if not secret:
        return ""
    now = int(time.time())
    header = base64.urlsafe_b64encode(
        json.dumps({"alg": "HS256", "typ": "JWT"}).encode()
    ).rstrip(b"=")
    payload = base64.urlsafe_b64encode(
        json.dumps({"iss": "korenet.cloud", "aud": "korenet-sovereign",
                    "sub": "admin-portal", "iat": now, "exp": now + 300,
                    "role": "service"}).encode()
    ).rstrip(b"=")
    sig = base64.urlsafe_b64encode(
        hmac.new(secret.encode(), header + b"." + payload, hashlib.sha256).digest()
    ).rstrip(b"=")
    return (header + b"." + payload + b"." + sig).decode()


@app.route("/api/<path:path>", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
def api_proxy(path: str):
    if not KORENET_API_URL:
        return jsonify({"success": False, "error": "KORENET_API_NOT_CONFIGURED"}), 503
    import requests as _requests

    upstream = f"{KORENET_API_URL}/api/{path}"
    fwd_headers = {
        k: v for k, v in request.headers.items()
        if k.lower() in ("authorization", "x-correlation-id", "x-request-id", "content-type")
    }
    if "authorization" not in {k.lower() for k in fwd_headers}:
        token = _service_jwt()
        if token:
            fwd_headers["Authorization"] = f"Bearer {token}"
    body = request.get_data() or None
    try:
        resp = _requests.request(
            request.method, upstream, params=request.args,
            headers=fwd_headers, data=body, timeout=15,
        )
    except Exception as exc:  # noqa: BLE001
        return jsonify({"success": False, "error": "KORENET_API_UNREACHABLE",
                        "detail": str(exc)[:200]}), 503
    return (resp.content, resp.status_code,
            {"Content-Type": resp.headers.get("Content-Type", "application/json")})


# ─────────── Session → handoff token ─────────────────────────────────────────
# The SPA calls this after the user logs in. It returns a short-lived KoreNet
# HS256 JWT carrying the user's identity, which the SPA embeds in
# /auth/portal-handoff URLs so framed dashboards open already authenticated —
# instead of hitting the Microsoft login wall inside an iframe.

@app.route("/auth/session")
def auth_session():
    user = session.get("user") or {}
    email = user.get("email", "")
    if not email:
        return jsonify({"ok": False, "error": "NO_SESSION"}), 401
    secret = (
        os.getenv("KORENET_JWT_SECRET")
        or os.getenv("KORENET_SIGNING_KEY")
        or os.getenv("JWT_SECRET")
        or ""
    ).strip()
    if not secret:
        return jsonify({"ok": False, "error": "JWT_SECRET_UNCONFIGURED"}), 503
    now = int(time.time())
    name = user.get("name") or email
    roles = user.get("roles") or ["admin"]

    def _b64(obj):
        return base64.urlsafe_b64encode(json.dumps(obj).encode()).rstrip(b"=")

    header = _b64({"alg": "HS256", "typ": "JWT"})
    payload = _b64({
        "iss": "korenet-admin-portal",
        "sub": email,
        "email": email,
        "preferred_username": email,
        "name": name,
        "roles": roles,
        "iat": now,
        "exp": now + 4 * 3600,
    })
    sig = base64.urlsafe_b64encode(
        hmac.new(secret.encode(), header + b"." + payload, hashlib.sha256).digest()
    ).rstrip(b"=")
    token = (header + b"." + payload + b"." + sig).decode()
    return jsonify({
        "ok": True,
        "token": token,
        "userId": email,
        "email": email,
        "username": name,
        "role": roles[0] if roles else "admin",
        "permissions": user.get("permissions") or [],
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
