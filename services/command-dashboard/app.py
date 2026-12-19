import hashlib
import json
import logging
import os
import uuid
from collections import deque
from datetime import datetime, timezone

import requests
from flask import Flask, jsonify, render_template_string, request
from flask_cors import CORS
from requests.exceptions import RequestException

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(message)s",
    level=logging.INFO,
)

import os as _os
import sys as _sys

_shared = _os.path.join(_os.path.dirname(__file__), "..", "shared")
if _shared not in _sys.path:
    _sys.path.insert(0, _shared)
<<<<<<< origin/main
=======
import domain_views  # noqa: E402
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
import truth_panel  # noqa: E402
from ai_chat_popout import register as register_ai_chat_popout  # noqa: E402
from fabricated_write_guard import unimplemented_write  # noqa: E402
from korenet_no_stubs import reject_synthetic  # noqa: E402

from korenet_auth import register_auth  # noqa: E402
<<<<<<< origin/main
import truth_panel  # noqa: E402
import domain_views  # noqa: E402
=======
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

app = Flask(__name__)

# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402

    register_ux(app, service_name="Command Dashboard")
except Exception:
    pass
CORS(app)


@app.before_request
def _fail_closed_synthetic_ops():
    if request.method == "OPTIONS":
        return None
    if (
        request.path.startswith("/api/v1/ops/")
        and request.path != "/api/v1/ops/reconcile"
    ):
        return reject_synthetic(request.path)
    return None


# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="KoreOps Dashboard · ops.korenet.cloud")
register_ai_chat_popout(app, brand="Command", service="command-dashboard")

# --- Fleet Interaction + Operations feature layers ---
from fleet_interaction import register_fleet_interaction  # noqa: E402
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
_REQUEST_LOG = deque(maxlen=300)  # noqa: E402
from operations import register_operations  # noqa: E402

register_fleet_interaction(app)
register_operations(app)

# ──────────── Sovereign Observability ────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(
        service_name="command-dashboard", service_version="77.7.41"
    )
    _obs.init_app(app)
except Exception:
    pass

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")
OMEGA_ULTRA_MODE = os.getenv("OMEGA_ULTRA_MODE", "enabled")
OMEGA_ULTRA_VARIANT = os.getenv("OMEGA_ULTRA_VARIANT", "omega_ultra_prime_infinity")
OMEGA_ULTRA_SOVEREIGN_ENABLED = (
    os.getenv("OMEGA_ULTRA_SOVEREIGN_ENABLED", "true").lower() == "true"
)

SERVICES = [
    {
        "name": "PayBlockX",
        "status": "active",
        "type": "command",
        "endpoint": "payblockx.korenet.cloud",
    },
    {
        "name": "KoreTreasury",
        "status": "active",
        "type": "treasury",
        "endpoint": "treasury.korenet.cloud",
    },
    {
        "name": "Watchdog",
        "status": "active",
        "type": "monitor",
        "endpoint": "watchdog.korenet.cloud",
    },
    {
        "name": "KoreDoctor",
        "status": "active",
        "type": "health",
        "endpoint": "koredoctor.korenet.cloud",
    },
    {
        "name": "Sentinel",
        "status": "active",
        "type": "security",
        "endpoint": "sentinel.korenet.cloud",
    },
    {
        "name": "KoreGuard",
        "status": "active",
        "type": "security",
        "endpoint": "koreguard.korenet.cloud",
    },
    {
        "name": "KoreRouter",
        "status": "active",
        "type": "routing",
        "endpoint": "korerouter.korenet.cloud",
    },
    {
        "name": "KoreOracle",
        "status": "active",
        "type": "data",
        "endpoint": "koreoracle.korenet.cloud",
    },
    {
        "name": "KoreBridge",
        "status": "active",
        "type": "bridge",
        "endpoint": "korebridge.korenet.cloud",
    },
    {
        "name": "KoreMesh",
        "status": "active",
        "type": "mesh",
        "endpoint": "koremesh.korenet.cloud",
    },
    {
        "name": "GlobalMesh",
        "status": "active",
        "type": "mesh",
        "endpoint": "globalmesh.korenet.cloud",
    },
    {
        "name": "Hummingbird",
        "status": "active",
        "type": "ai",
        "endpoint": "hummingbird.korenet.cloud",
    },
    {
        "name": "Compliance SA",
        "status": "active",
        "type": "compliance",
        "endpoint": "compliance.korenet.cloud",
    },
    {
        "name": "Governance",
        "status": "active",
        "type": "governance",
        "endpoint": "governance.korenet.cloud",
    },
]

COMMAND_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Command Center</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#060a10;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0a1628,#0d1f3c);border-bottom:1px solid #1a3a6a;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:#00d4ff;letter-spacing:3px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#00d4ff,#0066ff);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#5a7a9e;display:flex;gap:20px;align-items:center}
.topbar .meta .live{color:#00ff88;font-weight:600;animation:pulse 2s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.5}}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0a1628;border-right:1px solid #1a2a4a;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#5a7a9e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#0d1f3c;color:#00d4ff;border-right:3px solid #00d4ff}
.sidebar .section{font-size:10px;color:#2a4a6a;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.alert-bar{background:linear-gradient(135deg,#0a2a1a,#0d3a2a);border:1px solid #1a4a3a;border-radius:10px;padding:14px 20px;margin-bottom:24px;display:flex;justify-content:space-between;align-items:center}
.alert-bar .status{display:flex;align-items:center;gap:10px;font-size:14px;font-weight:600;color:#00ff88}
.alert-bar .status .dot{width:10px;height:10px;border-radius:50%;background:#00ff88;animation:pulse 2s infinite}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:24px}
.stat-card{background:#0a1628;border:1px solid #1a2a4a;border-radius:10px;padding:18px}
.stat-card .label{font-size:10px;color:#5a7a9e;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px}
.stat-card .value{font-size:24px;font-weight:700;color:#e6edf3}
.stat-card .value.cyan{color:#00d4ff}
.stat-card .value.green{color:#00ff88}
.stat-card .value.gold{color:#ffd700}
.stat-card .value.red{color:#ff4444}
.stat-card .sub{font-size:10px;color:#5a7a9e;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(400px,1fr));gap:20px;margin-bottom:24px}
.card{background:#0a1628;border:1px solid #1a2a4a;border-radius:10px;padding:20px}
.card h2{font-size:14px;color:#00d4ff;margin-bottom:14px;display:flex;justify-content:space-between;align-items:center;text-transform:uppercase;letter-spacing:1px}
.card h2 .badge{font-size:10px;padding:3px 10px;border-radius:12px;font-weight:600}
.badge-live{background:#0a2a1a;color:#00ff88;border:1px solid #1a4a3a}
.badge-warn{background:#2a2a0a;color:#ffd700;border:1px solid #4a4a1a}
.badge-expert{background:#0a1a2a;color:#667eea;border:1px solid #1a3a5a}
.level-info{color:#58a6ff;font-weight:600}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:8px 10px;font-size:10px;color:#5a7a9e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #1a2a4a}
td{padding:8px 10px;font-size:12px;border-bottom:1px solid #0d1f3c}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#00ff88}
.dot-yellow{background:#ffd700}
.dot-red{background:#ff4444}
.dot-cyan{background:#00d4ff}
.svc-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:10px}
.svc-item{background:#0d1f3c;border:1px solid #1a2a4a;border-radius:8px;padding:12px;display:flex;align-items:center;gap:10px}
.svc-item .name{font-size:12px;font-weight:600;color:#e6edf3}
.svc-item .type{font-size:10px;color:#5a7a9e}
.log-entry{padding:5px 0;border-bottom:1px solid #0d1f3c;font-size:11px;font-family:'SF Mono',Consolas,monospace}
.log-entry .time{color:#5a7a9e;margin-right:8px}
.log-entry .cmd{color:#00d4ff}
.log-entry .ok{color:#00ff88}
.log-entry .warn{color:#ffd700}
.progress-bar{height:6px;background:#1a2a4a;border-radius:3px;margin-top:8px;overflow:hidden}
.progress-bar .fill{height:100%;border-radius:3px;transition:width .3s}
.fill-green{background:linear-gradient(90deg,#00ff88,#00d4ff)}
.fill-gold{background:linear-gradient(90deg,#ffd700,#ff8c00)}

.quantum-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;margin-bottom:28px}
.quantum-card{background:linear-gradient(135deg,#0a0e1a,#0d1225);border:1px solid #1a2a5a;border-radius:12px;padding:20px;position:relative;overflow:hidden}
.quantum-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,#667eea,#00d4ff,#a78bfa,#ff6b6b,#ffd700)}
.quantum-card h3{font-size:13px;text-transform:uppercase;letter-spacing:1.5px;margin-bottom:14px;display:flex;align-items:center;gap:8px}
.quantum-card h3 .q-icon{font-size:16px}
.q-metric{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #111a30;font-size:12px}
.q-metric .q-label{color:#8b949e}
.q-metric .q-val{font-weight:600}
.q-val.q-green{color:#3fb950}
.q-val.q-cyan{color:#00d4ff}
.q-val.q-gold{color:#ffd700}
.q-val.q-purple{color:#a78bfa}
.q-val.q-red{color:#ef4444}
.badge-quantum{background:linear-gradient(135deg,#1a0a3a,#0a1a2a);color:#a78bfa;border:1px solid #3a2a6a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.badge-military{background:linear-gradient(135deg,#1a2a0a,#0a1a0a);color:#00ff88;border:1px solid #2a4a1a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.badge-apex{background:linear-gradient(135deg,#2a1a0a,#1a0a00);color:#ffd700;border:1px solid #4a3a1a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.ai-node{display:inline-flex;align-items:center;gap:6px;background:#0b1222;border:1px solid #1a2a4a;border-radius:8px;padding:8px 12px;margin:4px;font-size:11px}
.ai-node .ai-dot{width:6px;height:6px;border-radius:50%;background:#00d4ff}
.orchestration-flow{display:flex;align-items:center;gap:4px;flex-wrap:wrap;margin:8px 0}
.orchestration-flow .flow-step{background:#0d1225;border:1px solid #1a2a5a;border-radius:6px;padding:6px 10px;font-size:10px;color:#667eea;font-weight:600}
.orchestration-flow .flow-arrow{color:#3a4a6a;font-size:12px}

@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1>KORENET</h1>
    <span class="tier">COMMAND CENTER</span><span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea);margin-left:6px">WORLD EXPERT MILITARY QUANTUM APEX GLOBAL</span>
  </div>
  <div class="meta">
    <span class="live" style="color:#fbbf24">UNVERIFIED</span>
    <span>Mode: {{ blockchain_mode }}</span>
    <span>{{ timestamp }}</span>
  </div>
</div>
<div class="sidebar">
  {{ sidebar_html | safe }}
</div>
<div class="main">

{{ live_strip | safe }}
<div style="max-width:960px;margin:0 auto">
  <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
    <h1 style="margin:0;font-size:22px;color:#e6edf3">command-dashboard — dashboard</h1>
    <span style="display:inline-block;padding:2px 10px;border-radius:10px;font-size:11px;font-weight:700;letter-spacing:.06em;background:rgba(217,119,6,.15);color:#d97706;border:1px solid #d9770655">UNVERIFIED</span>
  </div>
  <div style="background:#141b2d;border:1px solid #2a3550;border-left:4px solid #d97706;
              border-radius:8px;padding:16px 18px;color:#cbd5e1;font-size:13px;line-height:1.6">
    <p style="margin:0 0 8px 0"><strong style="color:#fbbf24">State: unverified
    — blocked: wired telemetry source.</strong></p>
    <p style="margin:0">No wired telemetry source is wired to this view. Nothing on this page asserts live operational state. Any previously displayed metrics, uptime figures, status badges, volumes, or connectivity indicators were static placeholders and have been removed as non-evidential.</p>
  </div>
  <div style="margin-top:18px"><h2 style="font-size:14px;color:#e6edf3">Real endpoints exposed by this service</h2><table style="width:100%;border-collapse:collapse;margin-top:12px"><thead><tr><th style="text-align:left;font-size:11px;color:#6b7280;padding:4px 6px;border-bottom:1px solid #273045">Endpoint</th><th style="text-align:left;font-size:11px;color:#6b7280;padding:4px 6px;border-bottom:1px solid #273045">Description</th></tr></thead><tbody><tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/commandos</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/health-ui</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/v1/ops/deploy</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/v1/ops/transaction</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/v1/ops/trace</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/v1/ops/settle</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/v1/ops/escrow</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/health</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/v1/ops/omega-ultra/profile</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/health/ready</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr></tbody></table></div>
  <div style="margin-top:18px;font-size:11px;color:#6b7280">
    Service: command-dashboard · Rendered 2026-11-22 17:37:30 UTC
  </div>
</div>
</div>
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>"""


@app.route("/")
def dashboard():
    if (
        request.accept_mimetypes.best_match(["text/html", "application/json"])
        == "application/json"
    ):
        return commandos_landing()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return render_template_string(
        COMMAND_TEMPLATE,
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=now,
        services=SERVICES,
        svc_count=len(SERVICES),
        quantum_block=847291,
        sidebar_html=_sidebar("/"),
        live_strip=domain_views.dashboard_strip(),
    )


def _nav_sections():
    links = [
        (
            "Command",
            [
                ("Dashboard", "/"),
                ("Services", "/services"),
                ("Deployments", "/deployments"),
            ],
        ),
        (
            "Orchestration",
            [
                ("Pipeline", "/orchestration"),
                ("Workflow Fabric", "/workflow-fabric"),
                ("Escrow", "/escrow"),
                ("Reconciliation", "/reconciliation"),
                ("Corridors", "/corridors"),
                ("Nostro/Vostro", "/nostro"),
            ],
        ),
        (
            "Operations",
            [
                ("Transactions", "/transactions"),
                ("Settlements", "/settlements"),
                ("Treasury", "/treasury"),
                ("Payment Rails", "/rails"),
            ],
        ),
        (
            "Monitoring",
            [
                ("Sentinel", "/sentinel"),
                ("Watchdog", "/watchdog"),
                ("Health Check", "/health-ui"),
                ("Alerts", "/alerts"),
            ],
        ),
        (
            "Infrastructure",
            [
                ("Blockchain", "/blockchain"),
                ("Global Mesh", "/mesh"),
                ("Bridges", "/bridges"),
                ("Gateways", "/gateways"),
            ],
        ),
        ("System", [("Command Log", "/logs"), ("Configuration", "/config")]),
    ]
    from consoles import nav_entries

    for section, label, href in nav_entries():
        group = next((items for name, items in links if name == section), None)
        if group is None:
            group = []
            links.insert(len(links) - 1, (section, group))
        group.append((label, href))
    return links


# (desk, URL env, LICK key env); only presence is reported, never values.
COMMANDOS_UPSTREAMS = [
    ("Workflow Fabric", "WORKFLOW_FABRIC_URL", "WORKFLOW_FABRIC_LICK_KEY"),
    ("KoreNext", "KORENEXT_URL", "KORENEXT_DESK_LICK_KEY"),
    ("Genesis Block07", "GENESIS_BLOCK07_URL", "GENESIS_BLOCK07_DESK_LICK_KEY"),
    ("Omega777", "OMEGA777_URL", "OMEGA777_DESK_LICK_KEY"),
    ("KoreApprovals", "KOREAPPROVALS_URL", "KOREAPPROVALS_LICK_KEY"),
    ("OmegaOmega Portal", "OMEGA_PORTAL_URL", "OMEGA_COMMAND_DESK_LICK_KEY"),
    ("K-ALEF", "KALEF_URL", "KALEF_DESK_LICK_KEY"),
    ("KoreNet.API", "KORENET_API_URL", None),
]


@app.route("/api/commandos")
def commandos_landing():
    upstreams = []
    for name, url_env, key_env in COMMANDOS_UPSTREAMS:
        missing = [
            env
            for env in (url_env, key_env)
            if env and not os.environ.get(env, "").strip()
        ]
        upstreams.append(
            {
                "name": name,
                "status": "activation-required" if missing else "configured",
                "missing": missing,
            }
        )
    return jsonify(
        {
            "portal": "KoreNet Commandos",
            "service": "command-dashboard",
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "health": {"live": "/health", "ready": "/health/ready"},
            "sections": [
                {
                    "name": section,
                    "desks": [{"label": label, "path": href} for label, href in items],
                }
                for section, items in _nav_sections()
            ],
            "upstreams": upstreams,
        }
    )


def _sidebar(active=""):
    links = _nav_sections()
    html = ""
    for section, items in links:
        html += f'<div class="section">{section}</div>'
        for label, href in items:
            cls = ' class="active"' if href == active else ""
            html += f'<a href="{href}"{cls}>{label}</a>'
    html += '<div class="section" style="border-top:1px solid #1a3a6a;margin-top:10px;padding-top:4px">Ecosystem</div>'
    for _lbl, _url in [
        ("SuperAdmin", "https://superadmin.korenet.cloud"),
        ("Command", "https://command-dashboard.korenet.cloud"),
        ("Payments", "https://payments.korenet.cloud"),
        ("Settlements", "https://settlements.korenet.cloud"),
        ("Treasury", "https://treasury.korenet.cloud"),
        ("Ledger", "https://ledger.korenet.cloud"),
        ("Exchange", "https://exchange.korenet.cloud"),
        ("DEX", "https://dex.korenet.cloud"),
        ("SWIFT", "https://swift.korenet.cloud"),
        ("GBCC", "https://gbcc-dashboard.korenet.cloud"),
        ("Sentinel", "https://sentinel.korenet.cloud"),
        ("Compliance", "https://compliance-dashboard.korenet.cloud"),
        ("Governance", "https://governance-dashboard.korenet.cloud"),
        ("Bank Rails", "https://bank.korenet.cloud"),
        ("LICK", "https://lick.korenet.cloud"),
        ("CRM", "https://crm.korenet.cloud"),
        ("NCD", "https://ncd.korenet.cloud"),
        ("Benjii AI", "https://benjii.korenet.cloud"),
        ("KoreOne", "https://one.korenet.cloud"),
        ("Auth", "https://auth-dashboard.korenet.cloud"),
        ("IRR", "https://irr.korenet.cloud"),
        ("Vault", "https://vault.korenet.cloud"),
        ("Portal", "https://portal.korenet.cloud"),
        ("KIP", "https://kip.korenet.cloud"),
        ("AILE", "https://aile.korenet.cloud"),
        ("Elite Bank", "https://elite.korenet.cloud"),
        ("Overdraft", "https://overdraft.korenet.cloud"),
    ]:
        html += f'<a href="{_url}" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">{_lbl}</a>'
    return html


def _page(title, active, body_html):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return render_template_string(
        PAGE_TEMPLATE,
        page_title=title,
        sidebar_html=_sidebar(active),
        body_html=body_html,
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=now,
    )


PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{ page_title }} - KoreNet Ops Hub</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#060a10;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0a1628,#0d1f3c);border-bottom:1px solid #1a3a6a;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:#00d4ff;letter-spacing:3px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#00d4ff,#0066ff);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#5a7a9e;display:flex;gap:20px;align-items:center}
.topbar .meta .live{color:#00ff88;font-weight:600;animation:pulse 2s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.5}}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0a1628;border-right:1px solid #1a2a4a;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#5a7a9e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#0d1f3c;color:#00d4ff;border-right:3px solid #00d4ff}
.sidebar .section{font-size:10px;color:#2a4a6a;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.page-header{font-size:22px;font-weight:700;color:#00d4ff;margin-bottom:20px;letter-spacing:1px;display:flex;align-items:center;gap:12px}
.page-header .badge{font-size:10px;padding:4px 12px;border-radius:20px;font-weight:700;letter-spacing:1px}
.badge-live{background:#0a2a1a;color:#00ff88;border:1px solid #1a4a3a}
.badge-expert{background:#0a1a2a;color:#667eea;border:1px solid #1a3a5a}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:24px}
.stat-card{background:#0a1628;border:1px solid #1a2a4a;border-radius:10px;padding:18px}
.stat-card .label{font-size:10px;color:#5a7a9e;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px}
.stat-card .value{font-size:24px;font-weight:700;color:#e6edf3}
.stat-card .value.cyan{color:#00d4ff}
.stat-card .value.green{color:#00ff88}
.stat-card .value.gold{color:#ffd700}
.stat-card .value.red{color:#ff4444}
.stat-card .sub{font-size:10px;color:#5a7a9e;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(400px,1fr));gap:20px;margin-bottom:24px}
.card{background:#0a1628;border:1px solid #1a2a4a;border-radius:10px;padding:20px}
.card h2{font-size:14px;color:#00d4ff;margin-bottom:14px;display:flex;justify-content:space-between;align-items:center;text-transform:uppercase;letter-spacing:1px}
.card h2 .badge{font-size:10px;padding:3px 10px;border-radius:12px;font-weight:600}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:8px 10px;font-size:10px;color:#5a7a9e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #1a2a4a}
td{padding:8px 10px;font-size:12px;border-bottom:1px solid #0d1f3c}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#00ff88}.dot-yellow{background:#ffd700}.dot-red{background:#ff4444}.dot-cyan{background:#00d4ff}
.log-entry{padding:5px 0;border-bottom:1px solid #0d1f3c;font-size:11px;font-family:'SF Mono',Consolas,monospace}
.log-entry .time{color:#5a7a9e;margin-right:8px}
.log-entry .cmd{color:#00d4ff}.log-entry .ok{color:#00ff88}.log-entry .warn{color:#ffd700}
.progress-bar{height:6px;background:#1a2a4a;border-radius:3px;margin-top:8px;overflow:hidden}
.progress-bar .fill{height:100%;border-radius:3px}.fill-green{background:linear-gradient(90deg,#00ff88,#00d4ff)}.fill-gold{background:linear-gradient(90deg,#ffd700,#ff8c00)}
.form-group{margin-bottom:16px}
.form-group label{display:block;font-size:11px;color:#5a7a9e;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px}
.form-group input,.form-group select,.form-group textarea{width:100%;padding:10px 14px;background:#0d1f3c;border:1px solid #1a3a6a;border-radius:8px;color:#e6edf3;font-size:13px;outline:none}
.form-group input:focus,.form-group select:focus,.form-group textarea:focus{border-color:#00d4ff}
.btn{padding:10px 24px;border:none;border-radius:8px;font-size:13px;font-weight:600;cursor:pointer;transition:all .15s;letter-spacing:1px}
.btn-primary{background:linear-gradient(135deg,#00d4ff,#0066ff);color:#fff}
.btn-primary:hover{opacity:.9}
.btn-danger{background:linear-gradient(135deg,#ff4444,#cc0000);color:#fff}
.btn-success{background:linear-gradient(135deg,#00ff88,#00cc66);color:#000}
.btn-gold{background:linear-gradient(135deg,#ffd700,#ff8c00);color:#000}
.result-box{background:#0d2a1a;border:1px solid #1a4a3a;border-radius:10px;padding:16px;margin-top:16px;display:none}
.result-box.active{display:block}
.result-box h3{color:#00ff88;font-size:13px;margin-bottom:10px}
.svc-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:10px}
.svc-item{background:#0d1f3c;border:1px solid #1a2a4a;border-radius:8px;padding:12px;display:flex;align-items:center;gap:10px}
.svc-item .name{font-size:12px;font-weight:600;color:#e6edf3}
.svc-item .type{font-size:10px;color:#5a7a9e}
.quantum-card{background:linear-gradient(135deg,#0a0e1a,#0d1225);border:1px solid #1a2a5a;border-radius:12px;padding:20px;position:relative;overflow:hidden;margin-bottom:20px}
.quantum-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,#667eea,#00d4ff,#a78bfa,#ff6b6b,#ffd700)}
.quantum-card h3{font-size:13px;text-transform:uppercase;letter-spacing:1.5px;margin-bottom:14px}
.q-metric{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #111a30;font-size:12px}
.q-metric .q-label{color:#8b949e}
.q-metric .q-val{font-weight:600}
.q-val.q-green{color:#3fb950}.q-val.q-cyan{color:#00d4ff}.q-val.q-gold{color:#ffd700}.q-val.q-purple{color:#a78bfa}.q-val.q-red{color:#ef4444}
.badge-quantum{background:linear-gradient(135deg,#1a0a3a,#0a1a2a);color:#a78bfa;border:1px solid #3a2a6a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.badge-military{background:linear-gradient(135deg,#1a2a0a,#0a1a0a);color:#00ff88;border:1px solid #2a4a1a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.badge-apex{background:linear-gradient(135deg,#2a1a0a,#1a0a00);color:#ffd700;border:1px solid #4a3a1a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.tab-bar{display:flex;gap:2px;margin-bottom:20px;border-bottom:2px solid #1a2a4a}
.tab{padding:10px 20px;font-size:12px;color:#5a7a9e;cursor:pointer;border-bottom:2px solid transparent;margin-bottom:-2px;font-weight:600;letter-spacing:.5px}
.tab.active{color:#00d4ff;border-bottom-color:#00d4ff}
.alert-bar{background:linear-gradient(135deg,#0a2a1a,#0d3a2a);border:1px solid #1a4a3a;border-radius:10px;padding:14px 20px;margin-bottom:24px;display:flex;justify-content:space-between;align-items:center}
.alert-bar .status{display:flex;align-items:center;gap:10px;font-size:14px;font-weight:600;color:#00ff88}
.alert-bar .status .dot{width:10px;height:10px;border-radius:50%;background:#00ff88;animation:pulse 2s infinite}
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1>KORENET</h1>
    <span class="tier">OPS HUB</span><span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea);margin-left:6px">WORLD EXPERT MILITARY QUANTUM SOVEREIGN</span>
  </div>
  <div class="meta">
    <span class="live" style="color:#fbbf24">UNVERIFIED</span>
    <span>Mode: {{ blockchain_mode }}</span>
    <span>{{ timestamp }}</span>
  </div>
</div>
<div class="sidebar">
  {{ sidebar_html | safe }}
</div>
<div class="main">
  {{ body_html | safe }}
</div>
<style>
.kore-fab{position:fixed;bottom:24px;right:24px;z-index:9999;background:linear-gradient(135deg,#0a1628,#0d1f3c);border:1px solid #00d4ff50;border-radius:50%;width:44px;height:44px;display:flex;align-items:center;justify-content:center;cursor:pointer;box-shadow:0 4px 20px #00d4ff15;transition:all .2s;color:#00d4ff;font-size:18px;text-decoration:none;font-weight:700}
.kore-fab:hover{transform:scale(1.12);box-shadow:0 6px 28px #00d4ff35;border-color:#00d4ff}
.kore-eo{display:none;position:fixed;inset:0;z-index:10000;background:#060a10ee;backdrop-filter:blur(6px);overflow-y:auto;padding:28px}
.kore-eo.open{display:block}
.kore-eo-hd{display:flex;align-items:center;justify-content:space-between;margin-bottom:20px;padding-bottom:16px;border-bottom:1px solid #1a3a6a}
.kore-eo-hd h2{font-size:18px;font-weight:700;color:#00d4ff;letter-spacing:2px;margin:0}
.kore-eo-x{background:none;border:1px solid #1a3a6a;color:#8b949e;padding:5px 14px;cursor:pointer;border-radius:4px;font-size:13px}
.kore-eo-x:hover{color:#fff;border-color:#00d4ff}
.kore-eo-sec{color:#2a4a6a;font-size:10px;font-weight:700;letter-spacing:2px;text-transform:uppercase;margin:18px 0 8px;grid-column:1/-1}
.kore-eo-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.kore-eo-card{background:#0a1628;border:1px solid #1a3a6a;border-radius:8px;padding:12px 14px;text-decoration:none;display:flex;flex-direction:column;gap:4px;transition:all .15s}
.kore-eo-card:hover{background:#0d1f3c;border-color:#00d4ff60;transform:translateY(-2px)}
.kore-eo-card b{color:#c8d6e5;font-size:13px;font-weight:600}
.kore-eo-card span{color:#5a7a9e;font-size:11px}
</style>
<button class="kore-fab" onclick="document.getElementById('koreEo').classList.toggle('open')" title="KoreNet Ecosystem Grid">&#9783;</button>
<div class="kore-eo" id="koreEo">
<div class="kore-eo-hd"><h2>&#11042; KORENET ECOSYSTEM</h2><button class="kore-eo-x" onclick="document.getElementById('koreEo').classList.remove('open')">X Close</button></div>
<div class="kore-eo-grid">
<div class="kore-eo-sec">Command &amp; Control</div>
<a class="kore-eo-card" href="https://superadmin.korenet.cloud" target="_blank"><b>SuperAdmin</b><span>Platform admin</span></a>
<a class="kore-eo-card" href="https://command-dashboard.korenet.cloud" target="_blank"><b>Command</b><span>Ops command center</span></a>
<a class="kore-eo-card" href="https://auth-dashboard.korenet.cloud" target="_blank"><b>Auth</b><span>Identity &amp; access</span></a>
<a class="kore-eo-card" href="https://benjii.korenet.cloud" target="_blank"><b>Benjii AI</b><span>AI orchestration</span></a>
<div class="kore-eo-sec">Finance &amp; Payments</div>
<a class="kore-eo-card" href="https://payments.korenet.cloud" target="_blank"><b>Payments</b><span>Payment execution</span></a>
<a class="kore-eo-card" href="https://settlements.korenet.cloud" target="_blank"><b>Settlements</b><span>Settlement processing</span></a>
<a class="kore-eo-card" href="https://treasury.korenet.cloud" target="_blank"><b>Treasury</b><span>Treasury management</span></a>
<a class="kore-eo-card" href="https://ledger.korenet.cloud" target="_blank"><b>Ledger</b><span>General ledger</span></a>
<a class="kore-eo-card" href="https://bank.korenet.cloud" target="_blank"><b>Bank Rails</b><span>Banking infrastructure</span></a>
<a class="kore-eo-card" href="https://swift.korenet.cloud" target="_blank"><b>SWIFT</b><span>SWIFT messaging</span></a>
<a class="kore-eo-card" href="https://gbcc-dashboard.korenet.cloud" target="_blank"><b>GBCC</b><span>Global banking clearing</span></a>
<a class="kore-eo-card" href="https://overdraft.korenet.cloud" target="_blank"><b>Overdraft</b><span>Overdraft facility</span></a>
<div class="kore-eo-sec">Trading &amp; Markets</div>
<a class="kore-eo-card" href="https://exchange.korenet.cloud" target="_blank"><b>Exchange</b><span>FX &amp; asset exchange</span></a>
<a class="kore-eo-card" href="https://dex.korenet.cloud" target="_blank"><b>DEX</b><span>Decentralised exchange</span></a>
<a class="kore-eo-card" href="https://irr.korenet.cloud" target="_blank"><b>IRR</b><span>Interest rate risk</span></a>
<a class="kore-eo-card" href="https://kip.korenet.cloud" target="_blank"><b>KIP</b><span>KoreNet index protocol</span></a>
<div class="kore-eo-sec">Security &amp; Compliance</div>
<a class="kore-eo-card" href="https://sentinel.korenet.cloud" target="_blank"><b>Sentinel</b><span>Security monitoring</span></a>
<a class="kore-eo-card" href="https://compliance-dashboard.korenet.cloud" target="_blank"><b>Compliance</b><span>AML / KYC / Sanctions</span></a>
<a class="kore-eo-card" href="https://governance-dashboard.korenet.cloud" target="_blank"><b>Governance</b><span>DAO governance</span></a>
<a class="kore-eo-card" href="https://lick.korenet.cloud" target="_blank"><b>LICK</b><span>Ledger integrity kernel</span></a>
<div class="kore-eo-sec">Products &amp; Portals</div>
<a class="kore-eo-card" href="https://crm.korenet.cloud" target="_blank"><b>CRM</b><span>Employee &amp; customer CRM</span></a>
<a class="kore-eo-card" href="https://ncd.korenet.cloud" target="_blank"><b>NCD</b><span>Negotiable credit instruments</span></a>
<a class="kore-eo-card" href="https://portal.korenet.cloud" target="_blank"><b>Customer Portal</b><span>Self-service portal</span></a>
<a class="kore-eo-card" href="https://elite.korenet.cloud" target="_blank"><b>Elite Bank</b><span>Premium banking</span></a>
<a class="kore-eo-card" href="https://vault.korenet.cloud" target="_blank"><b>Vault</b><span>Sovereign vault</span></a>
<a class="kore-eo-card" href="https://aile.korenet.cloud" target="_blank"><b>AILE</b><span>African intelligence engine</span></a>
<a class="kore-eo-card" href="https://bank-onboarding.korenet.cloud" target="_blank"><b>Onboarding</b><span>Bank onboarding</span></a>
<a class="kore-eo-card" href="https://one.korenet.cloud" target="_blank"><b>KoreOne</b><span>Platform hub</span></a>
</div>
</div>
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
<script>
/* Shared structured renderer — every desk renders upstream JSON as functional
 * widgets (KPI cards, tables, badges) instead of raw JSON blocks. Raw payload
 * stays available collapsed for provenance. */
window.koreEsc=function(s){return String(s??'').replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});};
window.koreValClass=function(v){
  if(v===true)return'kr-ok';
  if(v===false)return'kr-err';
  if(typeof v==='string'){var s=v.toLowerCase();
    if(/^(certified|converged|operational|deployed|verified|active|healthy|ok|configured|success|settled|matched|enabled|ready|approved|complete)$/.test(s))return'kr-ok';
    if(/^(failed|noncompliant|rejected|error|down|unreachable|suspended|revoked|denied)$/.test(s))return'kr-err';
    if(/^(discovered|incomplete|remediationrequired|pending|blocked|asserted|unknown|partial|degraded|queued|open)$/.test(s)||/block|pending|warn|degrad/.test(s))return'kr-warn';}
  return'';
};
window.koreFmt=function(v){
  if(v===null||v===undefined)return'—';
  if(typeof v==='boolean')return v?'yes':'no';
  if(typeof v==='number')return v.toLocaleString();
  return String(v);
};
window.koreTable=function(rows){
  var cols=[...new Set(rows.slice(0,50).flatMap(function(r){return Object.keys(r||{});}))].slice(0,12);
  return '<table class="kr-t"><thead><tr>'+cols.map(function(c){return'<th>'+koreEsc(c)+'</th>';}).join('')+'</tr></thead><tbody>'+
    rows.slice(0,300).map(function(r){return'<tr>'+cols.map(function(c){var v=r[c];
      return'<td class="'+koreValClass(v)+'">'+(v!==null&&typeof v==='object'?koreRender(v):koreEsc(koreFmt(v)))+'</td>';}).join('')+'</tr>';}).join('')+'</tbody></table>';
};
window.koreRender=function(v){
  if(v===null||v===undefined)return'<span class="kr-muted">—</span>';
  if(Array.isArray(v)){
    if(!v.length)return'<div class="kr-muted">empty</div>';
    if(v.every(function(x){return x!==null&&typeof x==='object'&&!Array.isArray(x);}))return koreTable(v);
    return '<ul class="kr-list">'+v.slice(0,200).map(function(x){return'<li>'+koreRender(x)+'</li>';}).join('')+'</ul>';
  }
  if(typeof v==='object'){
    var ks=Object.keys(v);
    var scalar=ks.filter(function(k){return v[k]===null||typeof v[k]!=='object';});
    var nested=ks.filter(function(k){return scalar.indexOf(k)<0;});
    var h=scalar.length?'<div class="kr-kpis">'+scalar.map(function(k){
      return'<div class="kr-kpi"><div class="kr-k">'+koreEsc(k)+'</div><div class="kr-v '+koreValClass(v[k])+'">'+koreEsc(koreFmt(v[k]))+'</div></div>';}).join('')+'</div>':'';
    nested.forEach(function(k){h+='<div class="kr-sec">'+koreEsc(k)+'</div>'+koreRender(v[k]);});
    return h;
  }
  return'<span class="'+koreValClass(v)+'">'+koreEsc(koreFmt(v))+'</span>';
};
/* korePanel(res): render a desk upstream response {ok,status,body,cid} —
 * structured view + collapsible raw payload + correlation footnote. */
window.korePanel=function(res,cls){
  cls=cls||'kr';
  var b=res.body;
  if(!res.ok&&b&&b.error==='activation_required')
    return'<div class="'+cls+'-err">activation_required: '+koreEsc((b.missing||[]).join(', '))+'</div>';
  var head=res.ok?'':'<div class="'+cls+'-err">HTTP '+koreEsc(res.status)+(b&&b.error?' '+koreEsc(b.error):'')+'</div>';
  var raw='<details class="kr-raw"><summary>raw payload</summary><pre>'+koreEsc(JSON.stringify(b,null,2))+'</pre></details>';
  var foot='<div class="kr-muted">correlation '+koreEsc(res.cid||'')+'</div>';
  return head+koreRender(b)+raw+foot;
};
</script>
<style>
.kr-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin:6px 0 10px}
.kr-kpi{background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.08);border-radius:6px;padding:8px 10px;min-width:0}
.kr-k{font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:.5px;overflow:hidden;text-overflow:ellipsis}
.kr-v{font-size:15px;font-weight:600;overflow-wrap:anywhere}
.kr-ok{color:#3fb950}.kr-err{color:#f85149}.kr-warn{color:#d29922}.kr-muted{color:#8b949e;font-size:12px}
.kr-sec{font-weight:600;margin:12px 0 6px;color:#00d4ff;font-size:12px;text-transform:uppercase;letter-spacing:.5px}
.kr-t{width:100%;border-collapse:collapse;font-size:12px}
.kr-t th{text-align:left;padding:6px 8px;color:#8b949e;border-bottom:1px solid rgba(255,255,255,.12);font-size:10px;text-transform:uppercase}
.kr-t td{padding:6px 8px;border-bottom:1px solid rgba(255,255,255,.05);vertical-align:top}
.kr-list{margin:4px 0;padding-left:18px;font-size:12px}
.kr-raw{margin-top:8px}.kr-raw summary{cursor:pointer;font-size:11px;color:#8b949e}
.kr-raw pre{white-space:pre-wrap;font-size:11px;max-height:320px;overflow:auto;margin:6px 0 0}
</style>
</body>
</html>"""


# ──── Orchestration Pipeline Page ────
@app.route("/orchestration")
def orchestration_page():
    body = truth_panel.unverified_panel(
        "Orchestration Pipeline",
        service="command-dashboard",
        dependency="module telemetry source (no upstream API wired)",
    )
    return _page("Orchestration Pipeline", "/orchestration", body)


# ──── Escrow Management Page ────
@app.route("/escrow")
def escrow_page():
    return _page("Escrow", "/escrow", domain_views.body("escrow"))
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Reconciliation Page ────
@app.route("/reconciliation")
def reconciliation_page():
    form = """
    <div class="card" style="margin-top:20px">
      <h2>Run Reconciliation <span class="badge badge-expert">LIVE API</span></h2>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">
        <div class="form-group"><label>Scope</label><input id="reconScope" placeholder="SOURCE:TARGET or ALL"></div>
      </div>
      <button class="btn btn-primary" onclick="runRecon()">Run Reconciliation</button>
      <div id="reconResult" class="result-box"></div>
    </div>
    <div class="card" style="margin-top:20px"><h2>Note</h2>
      <div style="font-size:12px;color:#9aa4b2">This form posts to <code style="color:#8ab4f8">/api/v1/ops/reconcile</code>, a live pass-through to <code style="color:#8ab4f8">KoreNet.API /api/koreledger/reconcile</code>. The result shown is the upstream response verbatim. Previously displayed run history and match statistics were static placeholders and have been removed as non-evidential.</div>
    </div>
    <script>
    function runRecon() {
      const data = {scope:document.getElementById('reconScope').value||'ALL'};
      const el = document.getElementById('reconResult');
      el.className = 'result-box active';
      el.innerHTML = '<h3>Running...</h3>';
      fetch('/api/v1/ops/reconcile', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)}).then(r=>r.json()).then(d=>{
        el.innerHTML = '<h3>Upstream response</h3><pre style="font-size:11px;color:#9aa4b2;white-space:pre-wrap">'+JSON.stringify(d,null,2)+'</pre>';
      }).catch(e=>{ el.innerHTML = '<h3>Reconciliation Failed</h3><div style="color:#ffd700">'+e+'</div>'; });
    }
    </script>"""
<<<<<<< origin/main
    return _page("Reconciliation", "/reconciliation", domain_views.body("reconcile") + form)
=======
    return _page(
        "Reconciliation", "/reconciliation", domain_views.body("reconcile") + form
    )

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Corridors Page ────
@app.route("/corridors")
def corridors_page():
    return _page("Corridors", "/corridors", domain_views.body("corridors"))
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Nostro/Vostro Page ────
@app.route("/nostro")
def nostro_page():
    return _page("Nostro / Vostro", "/nostro", domain_views.body("nostro"))
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Services Page ────
@app.route("/services")
def services_page():
    return _page("Service Registry", "/services", domain_views.body("registry"))
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Deployments Page ────
DEPLOYMENTS = [
    {
        "name": "korenet-api",
        "image": "korenetsacr.azurecr.io/korenet/api:7.7.15",
        "replicas": "3/3",
        "status": "Running",
        "age": "2d",
    },
    {
        "name": "superadmin-dashboard",
        "image": "korenetsacr.azurecr.io/korenet/superadmin-dashboard:7.7.8",
        "replicas": "2/2",
        "status": "Running",
        "age": "1d",
    },
    {
        "name": "customer-portal",
        "image": "korenetsacr.azurecr.io/korenet/customer-portal:7.7.7",
        "replicas": "2/2",
        "status": "Running",
        "age": "1d",
    },
    {
        "name": "sentinel-dashboard",
        "image": "korenetsacr.azurecr.io/korenet/sentinel-dashboard:7.7.7",
        "replicas": "2/2",
        "status": "Running",
        "age": "1d",
    },
    {
        "name": "treasury-dashboard",
        "image": "korenetsacr.azurecr.io/korenet/treasury-dashboard:7.7.7",
        "replicas": "2/2",
        "status": "Running",
        "age": "1d",
    },
    {
        "name": "omniview",
        "image": "korenetsacr.azurecr.io/korenet/omniview:7.7.7",
        "replicas": "2/2",
        "status": "Running",
        "age": "1d",
    },
    {
        "name": "command-dashboard",
        "image": "korenetsacr.azurecr.io/korenet/command-dashboard:7.7.7",
        "replicas": "2/2",
        "status": "Running",
        "age": "1d",
    },
    {
        "name": "exchange-dashboard",
        "image": "korenetsacr.azurecr.io/korenet/exchange-dashboard:7.7.7",
        "replicas": "2/2",
        "status": "Running",
        "age": "1d",
    },
    {
        "name": "compliance-dashboard",
        "image": "korenetsacr.azurecr.io/korenet/compliance-dashboard:7.7.7",
        "replicas": "2/2",
        "status": "Running",
        "age": "1d",
    },
    {
        "name": "governance-dashboard",
        "image": "korenetsacr.azurecr.io/korenet/governance-dashboard:7.7.7",
        "replicas": "2/2",
        "status": "Running",
        "age": "1d",
    },
]


@app.route("/deployments")
def deployments_page():
    return _page("Deployments", "/deployments", domain_views.body("deployments"))
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Transactions Page ────
@app.route("/transactions")
def transactions_page():
    body = """
    <div class="page-header">Transaction Operations <span class="badge">UNVERIFIED</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">24h Volume</div><div class="value">&mdash;</div><div class="sub">No telemetry source wired</div></div>
      <div class="stat-card"><div class="label">Avg Latency</div><div class="value">&mdash;</div><div class="sub">Unverified</div></div>
      <div class="stat-card"><div class="label">Success Rate</div><div class="value">&mdash;</div><div class="sub">Cannot be asserted</div></div>
      <div class="stat-card"><div class="label">Active Rails</div><div class="value">&mdash;</div><div class="sub">No rail health feed wired</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h2>Initiate Transaction</h2>
        <div class="form-group"><label>Transaction Type</label><select id="txType"><option value="swift">SWIFT MT103</option><option value="sepa">SEPA</option><option value="ach">ACH</option><option value="rtgs">RTGS</option><option value="eft">EFT</option><option value="blockchain">Blockchain</option><option value="cbdc">CBDC</option><option value="fedwire">Fedwire</option></select></div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">
          <div class="form-group"><label>Source Account</label><input id="txSource" placeholder="KORE-ACC-XXXXXXXX"></div>
          <div class="form-group"><label>Destination Account</label><input id="txDest" placeholder="IBAN / Account Number"></div>
          <div class="form-group"><label>Amount</label><input id="txAmount" type="number" placeholder="0.00"></div>
          <div class="form-group"><label>Currency</label><select id="txCcy"><option>ZAR</option><option>USD</option><option>EUR</option><option>GBP</option><option>BTC</option><option>ETH</option></select></div>
        </div>
        <div class="form-group"><label>Reference / Memo</label><input id="txRef" placeholder="Payment reference"></div>
        <button class="btn btn-primary" onclick="initiateTx()">Execute Transaction</button>
        <div id="txResult" class="result-box"></div>
      </div>
      <div class="card">
        <h2>Transaction Trace</h2>
        <div class="form-group"><label>Transaction ID</label><input id="traceId" placeholder="KORE-TXN-XXXXXXXX-XXXX"></div>
        <button class="btn btn-gold" onclick="traceTx()">Deep Root Trace</button>
        <div id="traceResult" class="result-box"></div>
      </div>
    </div>
    <div class="card">
      <h2>Recent Transactions <span class="badge">UNVERIFIED — NO LIVE FEED</span></h2>
      <div style="border:1px solid #8a6d3b;background:rgba(138,109,59,.08);border-radius:8px;padding:14px 16px;color:#e6c87a;font-size:12px;line-height:1.6">
        <strong>No live transaction feed is wired to this page.</strong><br>
        No settlement ledger, EventBus, or beneficiary-credit evidence source is connected, so no
        transaction status &mdash; settled, confirmed, or otherwise &mdash; can be truthfully reported here.
        State: <strong>unverified</strong> &mdash; blocked: settlement ledger + beneficiary-credit evidence source.
        Previously displayed rows were static placeholders, not evidence of any payment.
      </div>
    </div>
    <script>
    function initiateTx() {
      const data = {type:document.getElementById('txType').value, source:document.getElementById('txSource').value||'KORE-ACC-PRIMARY', destination:document.getElementById('txDest').value||'KORE-ACC-DEST', amount:parseFloat(document.getElementById('txAmount').value)||10000, currency:document.getElementById('txCcy').value, reference:document.getElementById('txRef').value||'OPS-HUB-TX'};
      fetch('/api/v1/ops/transaction', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)}).then(r=>r.json()).then(d=>{
        const el = document.getElementById('txResult');
        el.className = 'result-box active';
        const blocked = d.status === 'NOT_IMPLEMENTED';
        el.innerHTML = '<h3>'+(blocked ? 'Operation Blocked — Not Executed' : 'Transaction Submitted')+'</h3><div class="q-metric"><span class="q-label">Capability</span><span class="q-val q-cyan">'+(d.capability || d.transactionId || 'n/a')+'</span></div><div class="q-metric"><span class="q-label">Status</span><span class="q-val">'+(d.status || '')+'</span></div>'+(d.message ? '<div class="q-metric"><span class="q-label">Message</span><span class="q-val">'+d.message+'</span></div>' : '')+(d.requiredBackend ? '<div class="q-metric"><span class="q-label">Required Backend</span><span class="q-val">'+d.requiredBackend+'</span></div>' : '');
      });
    }
    function traceTx() {
      const txId = document.getElementById('traceId').value || 'KORE-TXN-85DD46D5-1594';
      fetch('/api/v1/ops/trace', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({transactionId:txId})}).then(r=>r.json()).then(d=>{
        const el = document.getElementById('traceResult');
        el.className = 'result-box active';
        if (d.status === 'NOT_IMPLEMENTED' || !Array.isArray(d.hops)) {
          el.innerHTML = '<h3>Trace Unavailable</h3><div class="q-metric"><span class="q-label">Status</span><span class="q-val">'+(d.status || 'UNAVAILABLE')+'</span></div>'+(d.message ? '<div class="q-metric"><span class="q-label">Message</span><span class="q-val">'+d.message+'</span></div>' : '');
          return;
        }
        let hops = d.hops.map((h,i)=>'<div class="q-metric"><span class="q-label">Hop '+(i+1)+': '+h.layer+'</span><span class="q-val q-cyan">'+h.status+'</span></div>').join('');
        el.innerHTML = '<h3>Deep Root Trace: '+d.transactionId+'</h3>'+hops+'<div class="q-metric"><span class="q-label">Total Hops</span><span class="q-val q-gold">'+d.totalHops+'</span></div><div class="q-metric"><span class="q-label">Trace Time</span><span class="q-val q-green">'+d.traceTime+'</span></div>';
      });
    }
    </script>"""
    return _page("Transactions", "/transactions", body)


# ──── Settlements Page ────
@app.route("/settlements")
def settlements_page():
    body = """
    <div class="page-header">Settlement Engine <span class="badge">UNVERIFIED</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Settled (24h)</div><div class="value">&mdash;</div><div class="sub">No settlement evidence source wired</div></div>
      <div class="stat-card"><div class="label">Pending</div><div class="value">&mdash;</div><div class="sub">Unverified</div></div>
      <div class="stat-card"><div class="label">Failed</div><div class="value">&mdash;</div><div class="sub">Cannot be asserted</div></div>
      <div class="stat-card"><div class="label">Avg Time</div><div class="value">&mdash;</div><div class="sub">Unverified</div></div>
    </div>
    <div class="card">
      <h2>Settlement Pipeline <span class="badge">UNVERIFIED — NO LIVE FEED</span></h2>
      <div style="border:1px solid #8a6d3b;background:rgba(138,109,59,.08);border-radius:8px;padding:14px 16px;color:#e6c87a;font-size:12px;line-height:1.6">
        <strong>No settlement ledger feed is wired to this page.</strong><br>
        Batch-level settlement status cannot be truthfully reported without beneficiary-credit
        evidence. State: <strong>unverified</strong> &mdash; blocked: settlement ledger +
        beneficiary-credit evidence source. Previously displayed rows were static placeholders.
      </div>
    </div>
    <div class="grid" style="margin-top:20px">
      <div class="card">
        <h2>Force Settlement</h2>
        <div class="form-group"><label>Transaction ID</label><input id="settTxId" placeholder="KORE-TXN-XXXXXXXX-XXXX"></div>
        <div class="form-group"><label>Settlement Rail</label><select id="settRail"><option>SWIFT MT103</option><option>SEPA</option><option>ACH</option><option>RTGS</option><option>EFT</option><option>Blockchain</option><option>CBDC</option><option>Fedwire</option></select></div>
        <button class="btn btn-primary" onclick="forceSettle()">Force Settle</button>
        <div id="settResult" class="result-box"></div>
      </div>
      <div class="card">
        <h2>Escrow Contracts <span class="badge">UNVERIFIED</span></h2>
        <div style="border:1px solid #8a6d3b;background:rgba(138,109,59,.08);border-radius:8px;padding:14px 16px;color:#e6c87a;font-size:12px;line-height:1.6">
          No escrow registry feed is wired to this page; contract counts and states cannot be verified.
        </div>
      </div>
    </div>
    <script>
    function forceSettle() {
      const data = {transactionId: document.getElementById('settTxId').value||'KORE-TXN-PENDING-0001', rail: document.getElementById('settRail').value};
      fetch('/api/v1/ops/settle', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)}).then(r=>r.json()).then(d=>{
        const el = document.getElementById('settResult');
        el.className = 'result-box active';
        const blocked = d.status === 'NOT_IMPLEMENTED';
        el.innerHTML = '<h3>'+(blocked ? 'Settlement Blocked — Not Executed' : 'Settlement Submitted')+'</h3><div class="q-metric"><span class="q-label">Capability</span><span class="q-val q-cyan">'+(d.capability || d.transactionId || 'n/a')+'</span></div><div class="q-metric"><span class="q-label">Status</span><span class="q-val">'+(d.status || '')+'</span></div>'+(d.message ? '<div class="q-metric"><span class="q-label">Message</span><span class="q-val">'+d.message+'</span></div>' : '')+(d.requiredBackend ? '<div class="q-metric"><span class="q-label">Required Backend</span><span class="q-val">'+d.requiredBackend+'</span></div>' : '');
      });
    }
    </script>"""
    return _page("Settlements", "/settlements", body)


# ──── Treasury Page ────
@app.route("/treasury")
def treasury_page():
    return _page("Treasury", "/treasury", domain_views.body("treasury"))
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Payment Rails Page ────
@app.route("/rails")
def rails_page():
    return _page("Payment Rails", "/rails", domain_views.body("rails"))
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Sentinel Page ────
@app.route("/sentinel")
def sentinel_page():
    return _page("Sentinel", "/sentinel", domain_views.body("sentinel"))
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Watchdog Page ────
@app.route("/watchdog")
def watchdog_page():
    return _page("Watchdog", "/watchdog", domain_views.body("watchdog"))
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Health UI Page ────
@app.route("/health-ui")
def health_ui_page():
    return _page("Health Check", "/health-ui", domain_views.all_status_body())
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Alerts Page ────
@app.route("/alerts")
def alerts_page():
    return _page("Alerts", "/alerts", domain_views.body("alerts"))
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Blockchain Page ────
@app.route("/blockchain")
def blockchain_page():
    return _page("Blockchain", "/blockchain", domain_views.body("blockchain"))
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Global Mesh Page ────
@app.route("/mesh")
def mesh_page():
    return _page("Global Mesh", "/mesh", domain_views.body("mesh"))
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Bridges Page ────
@app.route("/bridges")
def bridges_page():
    return _page("Bridges", "/bridges", domain_views.body("bridges"))
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Gateways Page ────
@app.route("/gateways")
def gateways_page():
    return _page("Gateways", "/gateways", domain_views.body("gateways"))
<<<<<<< origin/main
=======

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

# ──── Command Log Page ────
@app.route("/logs")
def logs_page():
    rows = "".join(
        '<div class="log-entry"><span class="time">%s</span><span class="cmd">[%s]</span> %s <span class="warn">rid=%s</span></div>'
        % (e["time"], e["method"], e["path"], e["rid"][:8])
        for e in list(_REQUEST_LOG)[:150]
    )
    body = f"""
    <div class="page-header">Command Log <span class="badge badge-live">{min(len(_REQUEST_LOG),150)} live entries</span></div>
    <div class="card"><h2>Inbound request log (this process, newest first)</h2>{rows or '<div style="color:#5a7a9e">No requests recorded yet.</div>'}</div>"""
    return _page("Command Log", "/logs", body)

# ──── Configuration Page ────
@app.route("/config")
def config_page():
    rows = "".join(
        '<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">%s</td>'
        '<td>%s</td><td><span class="dot %s"></span>%s</td></tr>'
<<<<<<< origin/main
        % (name, purpose, "dot-green" if present else "dot-yellow", "set" if present else "not set")
=======
        % (
            name,
            purpose,
            "dot-green" if present else "dot-yellow",
            "set" if present else "not set",
        )
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        for name, purpose, present in _config_rows()
    )
    body = f"""
    <div class="page-header">Configuration <span class="badge badge-expert">LIVE</span></div>
    <div class="card"><h2>Runtime configuration (names and presence only - secret values are never rendered)</h2>
      <table><thead><tr><th>Variable</th><th>Purpose</th><th>State</th></tr></thead><tbody>{rows}</tbody></table>
    </div>"""
    return _page("Configuration", "/config", body)


def _config_rows():
    rows = [
<<<<<<< origin/main
        ("KORENET_API_URL", "KoreNet.API base URL", bool(os.environ.get("KORENET_API_URL", "").strip())),
        ("AUTH_SESSION_SECRET", "session signing key", bool(os.environ.get("AUTH_SESSION_SECRET", "").strip())),
        ("KORENET_JWT_SECRET", "fleet JWT signing secret", bool(os.environ.get("KORENET_JWT_SECRET", "").strip())),
        ("KORENET_SERVICE_SECRET", "service-key header", bool(os.environ.get("KORENET_SERVICE_SECRET", "").strip() or os.environ.get("KORENET_SERVICE_KEY", "").strip())),
        ("BLOCKCHAIN_MODE", "blockchain mode", bool(os.environ.get("BLOCKCHAIN_MODE", "").strip())),
        ("OMEGA_ULTRA_MODE", "omega-ultra mode", bool(os.environ.get("OMEGA_ULTRA_MODE", "").strip())),
    ]
    for spec in domain_views.DOMAINS.values():
        rows.append((spec["env"], spec["title"] + " upstream override", bool(os.environ.get(spec["env"], "").strip())))
    for _name, url_env, key_env in COMMANDOS_UPSTREAMS:
        rows.append((url_env, _name + " desk URL", bool(os.environ.get(url_env, "").strip())))
        if key_env:
            rows.append((key_env, _name + " LICK signing key", bool(os.environ.get(key_env, "").strip())))
    return rows

=======
        (
            "KORENET_API_URL",
            "KoreNet.API base URL",
            bool(os.environ.get("KORENET_API_URL", "").strip()),
        ),
        (
            "AUTH_SESSION_SECRET",
            "session signing key",
            bool(os.environ.get("AUTH_SESSION_SECRET", "").strip()),
        ),
        (
            "KORENET_JWT_SECRET",
            "fleet JWT signing secret",
            bool(os.environ.get("KORENET_JWT_SECRET", "").strip()),
        ),
        (
            "KORENET_SERVICE_SECRET",
            "service-key header",
            bool(
                os.environ.get("KORENET_SERVICE_SECRET", "").strip()
                or os.environ.get("KORENET_SERVICE_KEY", "").strip()
            ),
        ),
        (
            "BLOCKCHAIN_MODE",
            "blockchain mode",
            bool(os.environ.get("BLOCKCHAIN_MODE", "").strip()),
        ),
        (
            "OMEGA_ULTRA_MODE",
            "omega-ultra mode",
            bool(os.environ.get("OMEGA_ULTRA_MODE", "").strip()),
        ),
    ]
    for spec in domain_views.DOMAINS.values():
        rows.append(
            (
                spec["env"],
                spec["title"] + " upstream override",
                bool(os.environ.get(spec["env"], "").strip()),
            )
        )
    for _name, url_env, key_env in COMMANDOS_UPSTREAMS:
        rows.append(
            (url_env, _name + " desk URL", bool(os.environ.get(url_env, "").strip()))
        )
        if key_env:
            rows.append(
                (
                    key_env,
                    _name + " LICK signing key",
                    bool(os.environ.get(key_env, "").strip()),
                )
            )
    return rows


>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
# ──── API Endpoints ────
@app.route("/api/v1/ops/deploy", methods=["POST"])
def api_deploy():
    payload, status = unimplemented_write(
        "deployment.rollout",
        "the governed runbook executor and the Kubernetes control plane",
        previously=(
            "DEPLOYED with rolloutStatus 'RollingUpdate complete' and a LICK-OPS- "
            "signature derived from a local SHA-256, without contacting any cluster"
        ),
    )
    return jsonify(payload), status


@app.route("/api/v1/ops/transaction", methods=["POST"])
def api_transaction():
    payload, status = unimplemented_write(
        "payment.transaction.execute",
        "KoreRouter and the S.A.T.O.S.H.I settlement engine",
        previously=(
            "EXECUTED, minting a KORE-TXN id, a SWIFT UETR and a LICK- signature, "
            "none of which corresponded to a real payment"
        ),
    )
    return jsonify(payload), status


@app.route("/api/v1/ops/trace", methods=["POST"])
def api_trace():
    payload, status = unimplemented_write(
        "payment.trace",
        "the EventBus, the ledger posting engine and the reconciliation store",
        previously=(
            "a fixed 14-hop trail asserting COMMITTED, PUBLISHED, SETTLED, ANCHORED, "
            "POSTED + HASH-CHAINED and MATCHED for any transaction id supplied"
        ),
    )
    return jsonify(payload), status


@app.route("/api/v1/ops/settle", methods=["POST"])
def api_settle():
    payload, status = unimplemented_write(
        "payment.settle",
        "the S.A.T.O.S.H.I settlement engine and the LICK signing service",
        previously=(
            "SETTLED, with a lick_signature derived from a SHA-256 of the request body — "
            "a sovereign signature over a settlement that never occurred"
        ),
    )
    return jsonify(payload), status


@app.route("/api/v1/ops/escrow", methods=["POST"])
def api_escrow():
    payload, status = unimplemented_write(
        "escrow.contract.create",
        "the escrow pipeline and KoreVault",
        previously="CREATED, minting an ESC- contract id and a LICK-ESC- signature",
    )
    return jsonify(payload), status


@app.route("/health")
def health():
    return jsonify(
        {
            "status": "healthy",
            "service": "command-dashboard",
            "version": "7.7.9",
            "tier": "world-expert-primeval-grandmaster-quantum-audit-global-apex-sovereign-omega-ultra",
            "lick_variants": [
                "standard",
                "uv",
                "omni-view",
                "primeval-grandmaster",
                "celestial-sovereign-quantum",
                "genesis",
                "omega_ultra_prime_infinity",
            ],
            "omega_ultra": {
                "mode": OMEGA_ULTRA_MODE,
                "variant": OMEGA_ULTRA_VARIANT,
                "sovereign": OMEGA_ULTRA_SOVEREIGN_ENABLED,
            },
            "orchestration": "active",
            "cross_integration": 28,
            "pages": [
                "dashboard",
                "orchestration",
                "escrow",
                "reconciliation",
                "corridors",
                "nostro",
                "services",
                "deployments",
                "transactions",
                "settlements",
                "treasury",
                "rails",
                "sentinel",
                "watchdog",
                "health-ui",
                "alerts",
                "blockchain",
                "mesh",
                "bridges",
                "gateways",
                "logs",
                "config",
            ],
        }
    )


@app.route("/api/v1/ops/omega-ultra/profile")
def omega_ultra_profile():
    return jsonify(
        {
            "profile": {
                "mode": OMEGA_ULTRA_MODE,
                "variant": OMEGA_ULTRA_VARIANT,
                "sovereign": OMEGA_ULTRA_SOVEREIGN_ENABLED,
                "capabilities": [
                    "ops_dashboard_branding",
                    "m365_domain_access_control",
                    "lick_omega_ultra_variant",
                    "sovereign_security_headers",
                ],
            }
        }
    )


@app.route("/health/ready")
def ready():
    return jsonify(
        {
            "status": "ready",
            "service": "command-dashboard",
            "scope": "process_only",
            "checks": {},
            "blocked": None,
        }
    )


@app.before_request
def _before_req():
    from flask import g
    from flask import request as _req

    g.request_id = _req.headers.get("X-Request-ID") or str(uuid.uuid4())
    if not _req.path.startswith("/health"):
<<<<<<< origin/main
        _REQUEST_LOG.appendleft({"time": datetime.now(timezone.utc).strftime("%H:%M:%S"), "method": _req.method, "path": _req.path, "rid": g.request_id})
=======
        endpoint = _req.endpoint or "unmatched-route"
        _REQUEST_LOG.appendleft(
            {
                "time": datetime.now(timezone.utc).strftime("%H:%M:%S"),
                "method": _req.method,
                "path": endpoint,
                "rid": g.request_id,
            }
        )
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        app.logger.info(
            "request method=%s endpoint=%s rid=%s",
            _req.method,
            endpoint,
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
        "frame-ancestors 'self';"
    )
    response.headers["Permissions-Policy"] = (
        "geolocation=(), microphone=(), camera=(), payment=(), usb=(), interest-cohort=()"
    )
    response.headers["X-Request-ID"] = getattr(g, "request_id", "")
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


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


from workflow_fabric import register_workflow_fabric  # noqa: E402

register_workflow_fabric(app, page=_page)

from consoles import register_all as register_consoles  # noqa: E402

register_consoles(app, page=_page)

domain_views.register(app)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
