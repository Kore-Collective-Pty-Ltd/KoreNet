#!/usr/bin/env python3
# Wise Payments Portal - wise.korenet.cloud

import os
import sys

import requests
from flask import Flask, jsonify, render_template_string
from flask_cors import CORS
from requests.exceptions import RequestException

_shared = os.path.join(os.path.dirname(__file__), "shared")
if not os.path.isdir(_shared):
    _shared = os.path.join(os.path.dirname(__file__), "..", "shared")
if _shared not in sys.path:
    sys.path.insert(0, _shared)

from korenet_auth import register_auth  # noqa: E402

app = Flask(__name__)
CORS(
    app,
    resources={
        r"/*": {"origins": ["https://wise.korenet.cloud", "https://api.korenet.cloud"]}
    },
)

register_auth(app, service_name="Wise Payments Portal - wise.korenet.cloud")

# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402

    _apex_cp = register_apex_elite(app, "wise")
except Exception:  # pragma: no cover
    pass

# ─────────────── Omega-777 site surface ─────────────────────────────────────
try:
    from omega777_site import register_omega777_site, render_shell  # noqa: E402

    register_omega777_site(app)
except Exception:  # pragma: no cover
    render_shell = None

try:
    from currency_controls import register_currency_controls  # noqa: E402

    register_currency_controls(app)
except Exception:  # pragma: no cover
    pass

try:
    from uk_modulus import register_uk_modulus  # noqa: E402

    register_uk_modulus(app)
except Exception:  # pragma: no cover
    pass
API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
WISE_INFO_PATH = "/api/wise/portal/info"


def _fetch_wise_info() -> dict | None:
    token = os.getenv("KORENET_SERVICE_SECRET", "")
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
        headers["X-KoreNet-Service-Key"] = token
    try:
        resp = requests.get(f"{API_BASE}{WISE_INFO_PATH}", headers=headers, timeout=15)
        if resp.ok:
            return resp.json()
    except RequestException:
        pass
    return None


_PORTAL_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Wise Portal</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:system-ui,sans-serif;background:#050810;color:#e6edf3;min-height:100vh}
.topbar{background:#0d1117;border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between}
.topbar h1{font-size:18px;color:#00b9a7;letter-spacing:2px}
.main{padding:28px 32px;max-width:1100px;margin:0 auto}
.card{background:#161b22;border:1px solid #30363d;border-radius:10px;padding:20px;margin-bottom:20px}
.card h2{font-size:16px;margin-bottom:12px;color:#58a6ff}
.tag{display:inline-block;background:#0d2244;color:#58a6ff;padding:4px 10px;border-radius:12px;font-size:11px;margin:4px 4px 0 0}
.warn{color:#d29922;font-size:13px}
.ok{color:#3fb950;font-size:13px}
a{color:#58a6ff}
</style>
</head>
<body>
<div class="topbar">
  <h1>KORENET WISE</h1>
  <span style="font-size:12px;color:#8b949e">Multi-rail treasury - LICK authenticated</span>
</div>
<div class="main">
  <div class="card">
    <h2>Enterprise Wise Payments</h2>
    {% if info %}
    <p class="ok">Live portal metadata loaded from KoreNet API.</p>
    <p style="margin-top:12px;font-size:13px;color:#8b949e">Currencies: {{ (info.supportedCurrencies or info.currencies or [])|length }}</p>
    <p style="font-size:13px;color:#8b949e">Rails: {{ (info.supportedRails or info.rails or [])|length }}</p>
    {% else %}
    <p class="warn">API metadata unavailable - check KoreNet API and service credentials.</p>
    {% endif %}
  </div>
  <div class="card">
    <h2>API surface</h2>
    <p style="font-size:13px;color:#8b949e;margin-bottom:8px">REST base: <code>{{ api_base }}/api/wise/portal</code></p>
    <span class="tag">GET /info</span>
    <span class="tag">POST /quote</span>
    <span class="tag">POST /transfer</span>
    <span class="tag">GET /balances</span>
  </div>
  <div class="card">
    <h2>Health</h2>
    <p><a href="/health">/health</a> | <a href="/health/ready">/health/ready</a></p>
  </div>
</div>
</body>
</html>"""


@app.route("/")
def home():
    if render_shell is not None:
        return render_shell(info=_fetch_wise_info(), api_base=API_BASE)
    return render_template_string(
        _PORTAL_HTML,
        info=_fetch_wise_info(),
        api_base=API_BASE,
    )


@app.route("/classic")
def classic_home():
    return render_template_string(
        _PORTAL_HTML,
        info=_fetch_wise_info(),
        api_base=API_BASE,
    )


@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "wise-portal"}), 200


@app.route("/health/ready")
@app.route("/ready")
def ready():
    return jsonify({"status": "ready", "service": "wise-portal"}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
