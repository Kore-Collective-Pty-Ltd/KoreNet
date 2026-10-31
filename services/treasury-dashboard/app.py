import base64
import hashlib
import hmac
import json
import time

import requests
import logging
import os
import uuid
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template_string, request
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
from ai_chat_popout import register as register_ai_chat_popout  # noqa: E402
from fabricated_write_guard import unimplemented_write  # noqa: E402

from korenet_auth import register_auth  # noqa: E402
from korenet_no_stubs import reject_synthetic  # noqa: E402

app = Flask(__name__)
CORS(app)


@app.before_request
def _fail_closed_synthetic_treasury():
    if request.method == "OPTIONS":
        return None
    if request.path.startswith("/api/v1/treasury/") and request.method == "POST":
        return reject_synthetic(request.path)
    return None

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="Treasury Dashboard · treasury.korenet.cloud")
register_ai_chat_popout(app, brand="Treasury", service="treasury-dashboard")

# ─────────── Sovereign Observability ─────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(
        service_name="treasury-dashboard", service_version="77.7.41"
    )
    _obs.init_app(app)
except Exception:
    pass
# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "treasury")
except Exception:  # pragma: no cover
    pass

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

# ─────────── Live treasury pages (fail-closed, provenance-visible) ───────

_LIVE_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Treasury &mdash; {{ title }}</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:radial-gradient(ellipse at top,#0d1117 0%,#050810 60%);min-height:100vh;color:#c8d6e5;padding:32px}
h1{color:#ffd700;letter-spacing:3px;font-size:22px;margin-bottom:4px}
.sub{color:#8b949e;font-size:12px;margin-bottom:28px}
nav{margin-bottom:20px}nav a{color:#58a6ff;font-size:12px;margin-right:14px;text-decoration:none}nav a:hover{text-decoration:underline}
.card{background:linear-gradient(135deg,#0d1117,#161b22);border:1px solid #30363d;border-radius:12px;padding:20px 22px;margin-bottom:18px}
.card h2{font-size:15px;color:#58a6ff;margin-bottom:10px}
.meta{font-size:11px;color:#8b949e;margin-bottom:10px}
.ok{color:#3fb950}.err{color:#f85149}
pre{background:#0a0f16;border:1px solid #21262d;border-radius:8px;padding:14px;overflow:auto;font-size:11px;max-height:420px;color:#9ecbff}
.brand{display:flex;align-items:center;gap:14px;margin-bottom:6px}.brand img{height:46px;filter:drop-shadow(0 0 10px rgba(255,215,0,.3))}.seal{position:fixed;bottom:20px;right:24px;width:110px;opacity:.14;pointer-events:none;z-index:0}
</style></head><body>
<div class="brand"><img src="/static/branding/korenation_crest.png" alt="KoreNation"><h1>KORENET TREASURY</h1></div>
<div class="sub">{{ title }} &middot; live data from KoreNet.API &middot; generated {{ generated_at }}</div>
<nav>{% for href,label in nav %}<a href="{{ href }}">{{ label }}</a>{% endfor %}</nav>
{% for s in sources %}
<div class="card">
  <h2>{{ s.label }}</h2>
  <div class="meta">source: {{ s.path }} &middot; {% if s.ok %}<span class="ok">HTTP {{ s.http_status }}</span>{% else %}<span class="err">{{ s.error or ('HTTP ' ~ s.http_status|string) }}</span>{% endif %}</div>
  {% if s.body %}<pre>{{ s.body }}</pre>{% endif %}
</div>
{% endfor %}
<img class="seal" src="/static/branding/korenation_seal.png" alt=""></body></html>
"""

_NAV = (("/", "Overview"), ("/positions", "Positions"), ("/liquidity", "Liquidity"),
        ("/flows", "Flows"), ("/fx", "FX"), ("/nostro", "Nostro"), ("/reserves", "Reserves"))

_PAGES = {
    "/": ("Treasury Overview", (("Treasury overview", "/api/v1/treasury/overview"),
                                 ("Settlement summary", "/api/v1/settlements/summary"),
                                 ("SWIFT status", "/api/v1/swift/status"))),
    "/positions": ("Positions", (("Nostro positions", "/api/v1/nostro/positions"),)),
    "/liquidity": ("Liquidity", (("Treasury liquidity", "/api/v1/treasury/liquidity"),
                                  ("Treasury overview", "/api/v1/treasury/overview"))),
    "/flows": ("Flows", (("Settlement summary", "/api/v1/settlements/summary"),
                          ("Payments summary", "/api/v1/payments/summary"))),
    "/fx": ("FX", (("FX rates", "/api/v1/fx/rates"),)),
    "/nostro": ("Nostro/Vostro", (("Nostro positions", "/api/v1/nostro/positions"),)),
    "/reserves": ("Reserves", (("Treasury overview", "/api/v1/treasury/overview"),)),
}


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
    header = base64.urlsafe_b64encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode()).rstrip(b"=")
    payload = base64.urlsafe_b64encode(
        json.dumps({"iss": "korenet.cloud", "aud": "korenet-sovereign",
                    "sub": "treasury-dashboard", "iat": now, "exp": now + 300,
                    "role": "service"}).encode()
    ).rstrip(b"=")
    sig = base64.urlsafe_b64encode(
        hmac.new(secret.encode(), header + b"." + payload, hashlib.sha256).digest()
    ).rstrip(b"=")
    return (header + b"." + payload + b"." + sig).decode()


def _fetch_source(label: str, path: str) -> dict:
    api_base = os.getenv("KORENET_API_URL", "http://korenet-api.default.svc.cluster.local:8080").rstrip("/")
    headers = {"Accept": "application/json", "X-Correlation-ID": str(uuid.uuid4()),
               "X-Source": "treasury-dashboard"}
    token = _service_jwt()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        resp = requests.get(f"{api_base}{path}", headers=headers, timeout=15)
    except Exception as exc:  # noqa: BLE001 - surfaced, not swallowed
        return {"label": label, "path": path, "ok": False, "error": str(exc)[:300]}
    try:
        body = json.dumps(resp.json(), indent=2)[:20000]
    except Exception:
        body = resp.text[:20000]
    return {"label": label, "path": path, "ok": resp.ok, "http_status": resp.status_code, "body": body}


def _live(path: str):
    title, sources = _PAGES.get(path, _PAGES["/"])
    return render_template_string(
        _LIVE_PAGE,
        title=title,
        nav=_NAV,
        sources=[_fetch_source(lbl, p) for lbl, p in sources],
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
    )


for _p in _PAGES:
    app.add_url_rule(_p, f"live_{_p.strip('/') or 'overview'}", lambda p=_p: _live(p))


@app.route("/<path:path>")
def live_fallback(path: str):
    """Any other UI path renders the live overview (never fabricated content)."""
    if path.startswith(("api/", "auth/")):
        return jsonify({"error": "Not Found"}), 404
    return _live("/")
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


# Allow this portal to be framed by other korenet.cloud portals (admin console
# embeds). CSP frame-ancestors overrides the ingress X-Frame-Options header in
# modern browsers.
@app.after_request
def _frame_policy(response):
    response.headers["Content-Security-Policy"] = (
        "frame-ancestors 'self' https://*.korenet.cloud"
    )
    return response


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
