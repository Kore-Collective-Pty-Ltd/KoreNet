import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone

import jwt as _pyjwt
import requests as _api_requests
from flask import Flask, jsonify, redirect, render_template_string, request, session, url_for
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
from kyc_workspace import register_kyc_workspace  # noqa: E402

app = Flask(__name__)

# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="Vault Dashboard")
except Exception:
    pass
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="Vault Dashboard · vault.korenet.cloud")
register_kyc_workspace(app)
register_ai_chat_popout(app, brand="Vault", service="vault-dashboard")

# ─────────── Sovereign Observability ─────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="vault-dashboard", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass
# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "vault")
except Exception:  # pragma: no cover
    pass

BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

# ─────────── KoreNet.API client (real vault creation, not a template) ───────
# KORENET_API_URL / KORENET_JWT_SECRET are read lazily (not at import time) so a
# misconfigured pod still serves /health; the create-vault route fails closed
# with a clear 503 instead of crashing the whole dashboard at startup.
_JWT_ISSUER = os.getenv("JWT_ISSUER", "korenet.cloud")
_JWT_AUDIENCE = os.getenv("JWT_AUDIENCE", "api.korenet.cloud")


def _mint_korenet_jwt(identity: dict) -> str:
    """Sign a short-lived KoreNet HS256 JWT for the already-M365-verified user.

    Validated by KoreNet.API's default JwtBearerDefaults scheme against the same
    KORENET_JWT_SECRET (see Program.cs), NOT the internal-service-key bypass —
    the created vault is attributed to the real signed-in identity.
    """
    secret = os.environ["KORENET_JWT_SECRET"]
    now = int(time.time())
    claims = {
        "oid": identity.get("sub", ""),
        "preferred_username": identity.get("email", ""),
        "name": identity.get("name", ""),
        "iss": _JWT_ISSUER,
        "aud": _JWT_AUDIENCE,
        "iat": now,
        "nbf": now,
        "exp": now + 120,  # short-lived; minted fresh per request
    }
    return _pyjwt.encode(claims, secret, algorithm="HS256")


def _create_persistent_vault(identity: dict, vault_name: str) -> dict:
    api_base = os.environ["KORENET_API_URL"].rstrip("/")
    token = _mint_korenet_jwt(identity)
    resp = _api_requests.post(
        f"{api_base}/api/vault/create-persistent",
        json={
            "vaultName": vault_name,
            "currency": "ZAR",
            "vaultType": "OPERATIONAL",
            "capacity": 0,
        },
        headers={
            "Authorization": f"Bearer {token}",
            "X-Correlation-ID": str(uuid.uuid4()),
        },
        timeout=15,
    )
    if not resp.ok:
        raise RuntimeError(f"KoreNet.API returned HTTP {resp.status_code}: {resp.text[:300]}")
    return resp.json()

# ─────────── Live vault dashboard (fail-closed, no fabricated data) ───────

_VAULT_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreVault &mdash; Operations Dashboard</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:radial-gradient(ellipse at top,#0d1117 0%,#050810 60%);min-height:100vh;color:#c8d6e5;padding:32px}
h1{color:#ffd700;letter-spacing:3px;font-size:22px;margin-bottom:4px}
.sub{color:#8b949e;font-size:12px;margin-bottom:28px}
.card{background:linear-gradient(135deg,#0d1117,#161b22);border:1px solid #30363d;border-radius:12px;padding:20px 22px;margin-bottom:18px}
.card h2{font-size:15px;color:#58a6ff;margin-bottom:10px}
.meta{font-size:11px;color:#8b949e;margin-bottom:10px}
.ok{color:#3fb950}.err{color:#f85149}
pre{background:#0a0f16;border:1px solid #21262d;border-radius:8px;padding:14px;overflow:auto;font-size:11px;max-height:420px;color:#9ecbff}
a{color:#58a6ff}
.brand{display:flex;align-items:center;gap:14px;margin-bottom:6px}.brand img{height:46px;filter:drop-shadow(0 0 10px rgba(255,215,0,.3))}.seal{position:fixed;bottom:20px;right:24px;width:110px;opacity:.14;pointer-events:none;z-index:0}
</style></head><body>
<div class="brand"><img src="/static/branding/korenation_crest.png" alt="KoreNation"><h1>KOREVAULT</h1></div>
<div class="sub">Operations Dashboard &middot; live data from KoreNet.API &middot; generated {{ generated_at }} &middot; mode {{ blockchain_mode }} &middot; <a href="/vault/create">Create Vault</a></div>
{% for s in sources %}
<div class="card">
  <h2>{{ s.label }}</h2>
  <div class="meta">source: {{ s.path }} &middot; {% if s.ok %}<span class="ok">HTTP {{ s.http_status }}</span>{% else %}<span class="err">{{ s.error or ('HTTP ' ~ s.http_status|string) }}</span>{% endif %}</div>
  {% if s.body %}<pre>{{ s.body }}</pre>{% endif %}
</div>
{% endfor %}
<img class="seal" src="/static/branding/korenation_seal.png" alt=""></body></html>
"""

_VAULT_SOURCES = (
    ("Vault manager dashboard", "/api/v1/vault-manager/dashboard"),
    ("Vault registry", "/api/v1/vault-manager/list"),
    ("Vault operations", "/api/v1/vault/operations"),
    ("Vault ecosystem inventory", "/api/v1/vault-ecosystem/inventory"),
)


def _service_token() -> str:
    secret = os.getenv("KORENET_JWT_SECRET") or os.getenv("KORENET_SIGNING_KEY") or ""
    if not secret:
        return ""
    now = int(time.time())
    return _pyjwt.encode(
        {
            "iss": _JWT_ISSUER,
            "aud": _JWT_AUDIENCE,
            "sub": "vault-dashboard",
            "iat": now,
            "nbf": now,
            "exp": now + 300,
            "role": "service",
        },
        secret,
        algorithm="HS256",
    )


def _fetch_source(label: str, path: str) -> dict:
    api_base = os.getenv("KORENET_API_URL", "").rstrip("/")
    if not api_base:
        return {"label": label, "path": path, "ok": False, "error": "KORENET_API_URL not configured"}
    headers = {"Accept": "application/json", "X-Correlation-ID": str(uuid.uuid4())}
    token = _service_token()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        resp = _api_requests.get(f"{api_base}{path}", headers=headers, timeout=8)
    except Exception as exc:  # noqa: BLE001 - surfaced, not swallowed
        return {"label": label, "path": path, "ok": False, "error": str(exc)[:300]}
    try:
        body = json.dumps(resp.json(), indent=2)[:20000]
    except Exception:
        body = resp.text[:20000]
    return {"label": label, "path": path, "ok": resp.ok, "http_status": resp.status_code, "body": body}


@app.route("/")
def dashboard():
    return render_template_string(
        _VAULT_PAGE,
        sources=[_fetch_source(label, path) for label, path in _VAULT_SOURCES],
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        blockchain_mode=BLOCKCHAIN_MODE,
    )


_CREATE_VAULT_FORM = """<!DOCTYPE html><html><head><meta charset="UTF-8">
<title>Create Vault - KoreNet Vault Dashboard</title>
<style>body{font-family:-apple-system,sans-serif;background:#050810;color:#c8d6e5;padding:40px}
.card{max-width:480px;margin:0 auto;background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:28px}
input{width:100%;padding:10px;margin:10px 0 18px;background:#161b22;border:1px solid #30363d;border-radius:6px;color:#e6edf3}
button{background:#238636;color:#fff;border:none;padding:10px 20px;border-radius:6px;cursor:pointer}
.err{color:#f85149;margin-bottom:14px}.ok{color:#3fb950}</style></head><body>
<div class="card"><h2>Create Vault</h2>
<p style="color:#8b949e;font-size:13px">Currency ZAR, type OPERATIONAL, initial balance zero (fund later via an audited deposit).</p>
{% if error %}<div class="err">{{ error }}</div>{% endif %}
{% if result %}<div class="ok">Created: vaultId = {{ result.vaultId }} (alreadyExisted={{ result.alreadyExisted }})</div>{% endif %}
<form method="post"><label>Vault name</label><input name="vault_name" required maxlength="120" value="{{ vault_name or '' }}">
<button type="submit">Create</button></form></div></body></html>"""


@app.route("/vault/create", methods=["GET", "POST"])
def create_vault():
    identity = session.get("user")
    if not identity:
        return redirect(url_for("korenet_auth.login_page", error="Please sign in to create a vault"))

    if request.method == "GET":
        return render_template_string(_CREATE_VAULT_FORM, error=None, result=None, vault_name=None)

    vault_name = (request.form.get("vault_name") or "").strip()
    if not vault_name:
        return render_template_string(_CREATE_VAULT_FORM, error="Vault name is required", result=None, vault_name=None)

    try:
        result = _create_persistent_vault(identity, vault_name)
    except KeyError as exc:
        app.logger.error("create_vault misconfigured: missing %s", exc)
        return render_template_string(
            _CREATE_VAULT_FORM,
            error="Vault creation is not configured on this deployment (missing KORENET_API_URL/KORENET_JWT_SECRET)",
            result=None,
            vault_name=vault_name,
        ), 503
    except Exception as exc:  # noqa: BLE001 — surfaced to the user, not swallowed
        app.logger.error("create_vault failed for %s: %s", identity.get("email"), exc)
        return render_template_string(_CREATE_VAULT_FORM, error=str(exc), result=None, vault_name=vault_name), 502

    return render_template_string(_CREATE_VAULT_FORM, error=None, result=result, vault_name=vault_name)


@app.route("/health")
def health():
    return jsonify(truth_panel.process_health('vault-dashboard'))


@app.route("/ready")
def ready():
    return jsonify({"status": "ready", "service": 'vault-dashboard', "scope": "process_only", "checks": {}, "blocked": None})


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
