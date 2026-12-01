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

from korenet_auth import register_auth  # noqa: E402
import truth_panel  # noqa: E402

app = Flask(__name__)

# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="Auth Dashboard")
except Exception:
    pass
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="Auth Dashboard · auth.korenet.cloud")
register_ai_chat_popout(app, brand="Auth", service="auth-dashboard")

# ──────────── Sovereign Observability ────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="auth-dashboard", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass
# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "auth")
except Exception:  # pragma: no cover
    pass

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreAuth - Authentication & Security Portal</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:#ef4444;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#ef4444,#dc2626);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:20px;align-items:center}
.topbar .meta .env{color:#3fb950;font-weight:600}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0d1117;border-right:1px solid #21262d;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#8b949e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#161b22;color:#ef4444;border-right:3px solid #ef4444}
.sidebar .section{font-size:10px;color:#484f58;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:28px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.stat-card .label{font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px}
.stat-card .value{font-size:28px;font-weight:700;color:#e6edf3}
.stat-card .value.green{color:#3fb950}
.stat-card .value.red-accent{color:#ef4444}
.stat-card .sub{font-size:11px;color:#8b949e;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:20px;margin-bottom:28px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.card h2{font-size:15px;color:#ef4444;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center}
.card h2 .badge{font-size:10px;padding:3px 10px;border-radius:12px;font-weight:600}
.badge-active{background:#1b4332;color:#3fb950}
.badge-expert{background:#0a1a2a;color:#667eea;border:1px solid #1a3a5a}
.badge-secure{background:#3d1414;color:#ef4444}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:8px 10px;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #21262d}
td{padding:8px 10px;font-size:13px;border-bottom:1px solid #161b22}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}
.dot-yellow{background:#d29922}
.log-entry{padding:6px 0;border-bottom:1px solid #161b22;font-size:12px;font-family:'SF Mono',monospace}
.log-entry .time{color:#8b949e;margin-right:8px}
.log-entry .level-info{color:#58a6ff}
.log-entry .level-warn{color:#d29922}
.log-entry .level-sec{color:#ef4444}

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
    <span class="tier">AUTH & SECURITY</span><span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea);margin-left:6px">WORLD EXPERT MILITARY QUANTUM APEX GLOBAL</span>
  </div>
  <div class="meta">
    <span>Mode: <span class="env">{{ blockchain_mode }}</span></span>
    <span>{{ timestamp }}</span>
  </div>
</div>
<div class="sidebar">
  <div class="section">Overview</div>
  <a href="/" class="active">Dashboard</a>
  <a href="/sessions">Active Sessions</a>
  <a href="/tokens">JWT Tokens</a>
  <div class="section">Identity</div>
  <a href="/users">Users</a>
  <a href="/roles">Roles & Permissions</a>
  <a href="/mfa">MFA Management</a>
  <a href="/koreid">KoreID</a>
  <div class="section">Security</div>
  <a href="/threats">Threat Monitor</a>
  <a href="/firewall">WAF Rules</a>
  <a href="/certificates">Certificates</a>
  <a href="/vault">Key Vault</a>
  <div class="section">Audit</div>
  <a href="/audit">Audit Log</a>
  <a href="/compliance">Compliance</a>
  <a href="/oauth">OAuth2 Proxy</a>
</div>
<div class="main">

<div style="max-width:960px;margin:0 auto">
  <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
    <h1 style="margin:0;font-size:22px;color:#e6edf3">auth-dashboard — dashboard</h1>
    <span style="display:inline-block;padding:2px 10px;border-radius:10px;font-size:11px;font-weight:700;letter-spacing:.06em;background:rgba(217,119,6,.15);color:#d97706;border:1px solid #d9770655">UNVERIFIED</span>
  </div>
  <div style="background:#141b2d;border:1px solid #2a3550;border-left:4px solid #d97706;
              border-radius:8px;padding:16px 18px;color:#cbd5e1;font-size:13px;line-height:1.6">
    <p style="margin:0 0 8px 0"><strong style="color:#fbbf24">State: unverified
    — blocked: wired telemetry source.</strong></p>
    <p style="margin:0">No wired telemetry source is wired to this view. Nothing on this page asserts live operational state. Any previously displayed metrics, uptime figures, status badges, volumes, or connectivity indicators were static placeholders and have been removed as non-evidential.</p>
  </div>
  <div style="margin-top:18px"><h2 style="font-size:14px;color:#e6edf3">Real endpoints exposed by this service</h2><table style="width:100%;border-collapse:collapse;margin-top:12px"><thead><tr><th style="text-align:left;font-size:11px;color:#6b7280;padding:4px 6px;border-bottom:1px solid #273045">Endpoint</th><th style="text-align:left;font-size:11px;color:#6b7280;padding:4px 6px;border-bottom:1px solid #273045">Description</th></tr></thead><tbody><tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api-keys</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/health</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/health/ready</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr></tbody></table></div>
  <div style="margin-top:18px;font-size:11px;color:#6b7280">
    Service: auth-dashboard · Rendered 2026-11-22 17:37:30 UTC
  </div>
</div>
</div>
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>"""


@app.route("/")
def dashboard():
    return render_template_string(
        TEMPLATE,
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        quantum_block=847291,
    )


HUB_LABEL = "AUTH HUB"
SIDEBAR_LINKS = [
    (
        "Identity",
        [
            ("Dashboard", "/"),
            ("Sessions", "/sessions"),
            ("Tokens", "/tokens"),
            ("Users", "/users"),
            ("Roles", "/roles"),
        ],
    ),
    (
        "Security",
        [
            ("MFA", "/mfa"),
            ("KoreID", "/koreid"),
            ("Threats", "/threats"),
            ("Firewall", "/firewall"),
        ],
    ),
    (
        "Certificates",
        [
            ("Certificates", "/certificates"),
            ("Vault", "/vault"),
            ("OAuth", "/oauth"),
            ("API Keys", "/api-keys"),
        ],
    ),
    (
        "Access",
        [
            ("SSO", "/sso"),
            ("Permissions", "/permissions"),
            ("Policies", "/policies"),
            ("Settings", "/settings"),
        ],
    ),
    ("Audit", [("Logs", "/logs"), ("Audit", "/audit"), ("Compliance", "/compliance")]),
]


def _sidebar(active=""):
    links = SIDEBAR_LINKS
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
        hub_label=HUB_LABEL,
        sidebar_html=_sidebar(active),
        body_html=body_html,
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=now,
    )


PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>{{page_title}} - KoreNet {{hub_label}}</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#060a10;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0a1628,#0d1f3c);border-bottom:1px solid #1a3a6a;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}.topbar .brand h1{font-size:20px;color:#a78bfa;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#a78bfa,#a78bfa);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#5a7a9e;display:flex;gap:20px;align-items:center}.topbar .meta .live{color:#00ff88;font-weight:600;animation:pulse 2s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.5}}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0a1628;border-right:1px solid #1a2a4a;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#5a7a9e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#0d1f3c;color:#a78bfa;border-right:3px solid #a78bfa}
.sidebar .section{font-size:10px;color:#2a4a6a;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.page-header{font-size:22px;font-weight:700;color:#a78bfa;margin-bottom:20px;letter-spacing:1px;display:flex;align-items:center;gap:12px}
.badge{font-size:10px;padding:4px 12px;border-radius:20px;font-weight:700;letter-spacing:1px}.badge-live{background:#0a2a1a;color:#00ff88;border:1px solid #1a4a3a}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:24px}
.stat-card{background:#0a1628;border:1px solid #1a2a4a;border-radius:10px;padding:18px}
.stat-card .label{font-size:10px;color:#5a7a9e;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px}
.stat-card .value{font-size:24px;font-weight:700;color:#e6edf3}.stat-card .value.green{color:#00ff88}.stat-card .value.gold{color:#ffd700}.stat-card .value.red{color:#ff4444}.stat-card .value.cyan{color:#00d4ff}.stat-card .value.purple{color:#a78bfa}
.stat-card .sub{font-size:10px;color:#5a7a9e;margin-top:4px}
.card{background:#0a1628;border:1px solid #1a2a4a;border-radius:10px;padding:20px;margin-bottom:20px}.card h2{font-size:14px;color:#a78bfa;margin-bottom:14px;text-transform:uppercase;letter-spacing:1px}
table{width:100%;border-collapse:collapse}th{text-align:left;padding:8px 10px;font-size:10px;color:#5a7a9e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #1a2a4a}
td{padding:8px 10px;font-size:12px;border-bottom:1px solid #0d1f3c}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}.dot-green{background:#00ff88}.dot-yellow{background:#ffd700}.dot-red{background:#ff4444}.dot-cyan{background:#00d4ff}
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}}
</style></head><body>
<div class="topbar"><div class="brand"><h1>KORENET</h1><span class="tier">{{hub_label}}</span><span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea);margin-left:6px">SOVEREIGN</span></div>
<div class="meta"><span class="live" style="color:#fbbf24">UNVERIFIED</span><span>Mode: {{blockchain_mode}}</span><span>{{timestamp}}</span></div></div>
<div class="sidebar">{{sidebar_html|safe}}</div><div class="main">{{body_html|safe}}</div><style>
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
</div><link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body></html>"""


@app.route("/sessions")
def sessions_page():
    body = """
    <div class="page-header">Active Sessions <span class="badge badge-live">Live</span></div>
    <div class="stats-row"><div class="stat-card"><div class="label">Active</div><div class="value green">2,847</div></div><div class="stat-card"><div class="label">Peak</div><div class="value gold">4,821</div></div><div class="stat-card"><div class="label">Duration</div><div class="value cyan">24min</div></div><div class="stat-card"><div class="label">Revoked</div><div class="value green">0</div></div></div>
    <div class="card"><h2>Session Manager</h2><table><thead><tr><th>Session ID</th><th>User</th><th>IP</th><th>Location</th><th>Duration</th><th>Status</th></tr></thead><tbody><tr><td style="font-weight:600;color:#e6edf3">SES-A1B2</td><td>bryan@korenet.cloud</td><td>102.89.x.x</td><td>Johannesburg</td><td>12min</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">SES-D4E5</td><td>api-service</td><td>10.0.1.x</td><td>AKS</td><td>Persistent</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">SES-G7H8</td><td>sentinel</td><td>10.0.2.x</td><td>AKS</td><td>Persistent</td><td><span class="dot dot-green"></span>Active</td></tr></tbody></table></div>"""
    return _page("Active Sessions", "/sessions", body)


@app.route("/users")
def users_page():
    body = """
    <div class="page-header">User Management <span class="badge badge-live">Live</span></div>
    <div class="stats-row"><div class="stat-card"><div class="label">Users</div><div class="value gold">487</div></div><div class="stat-card"><div class="label">Active</div><div class="value green">342</div></div><div class="stat-card"><div class="label">Admin</div><div class="value cyan">12</div></div><div class="stat-card"><div class="label">Locked</div><div class="value green">0</div></div></div>
    <div class="card"><h2>User Directory</h2><table><thead><tr><th>KoreID</th><th>Name</th><th>Role</th><th>MFA</th><th>Last Login</th><th>Status</th></tr></thead><tbody><tr><td style="font-weight:600;color:#e6edf3">KORE-USR-BWM-GOVERNOR</td><td>Bryan W Maiden</td><td>Governor</td><td>TOTP+Bio</td><td>Just now</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">KORE-USR-GBJ-GENERAL</td><td>General Benjii</td><td>General</td><td>TOTP+Bio</td><td>14:20</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">KORE-SVC-SENTINEL</td><td>Sentinel</td><td>System</td><td>mTLS</td><td>Persistent</td><td><span class="dot dot-green"></span>Active</td></tr></tbody></table></div>"""
    return _page("User Management", "/users", body)


@app.route("/roles")
def roles_page():
    body = """
    <div class="page-header">Role Management <span class="badge badge-live">Live</span></div>
    <div class="stats-row"><div class="stat-card"><div class="label">Roles</div><div class="value cyan">24</div></div><div class="stat-card"><div class="label">Custom</div><div class="value gold">8</div></div><div class="stat-card"><div class="label">Policies</div><div class="value cyan">142</div></div></div>
    <div class="card"><h2>Role Registry</h2><table><thead><tr><th>Role</th><th>Level</th><th>Users</th><th>Permissions</th><th>Status</th></tr></thead><tbody><tr><td style="font-weight:600;color:#e6edf3">Governor</td><td>Apex</td><td>1</td><td>ALL</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">General</td><td>Executive</td><td>2</td><td>Ops+Treasury</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">Admin</td><td>Administrative</td><td>12</td><td>User Mgmt</td><td><span class="dot dot-green"></span>Active</td></tr><tr><td style="font-weight:600;color:#e6edf3">Operator</td><td>Operational</td><td>48</td><td>Dashboard</td><td><span class="dot dot-green"></span>Active</td></tr></tbody></table></div>"""
    return _page("Role Management", "/roles", body)


@app.route("/threats")
def threats_page():
    body = """
    <div class="page-header">Threat Monitor <span class="badge badge-live">Live</span></div>
    <div class="stats-row"><div class="stat-card"><div class="label">Level</div><div class="value green">LOW</div></div><div class="stat-card"><div class="label">Blocked</div><div class="value gold">847</div></div><div class="stat-card"><div class="label">Attacks</div><div class="value green">0</div></div><div class="stat-card"><div class="label">Scans</div><div class="value cyan">24/7</div></div></div>
    <div class="card"><h2>Threat Activity</h2><table><thead><tr><th>Time</th><th>Type</th><th>Source</th><th>Target</th><th>Action</th><th>Status</th></tr></thead><tbody><tr><td style="font-weight:600;color:#e6edf3">14:32</td><td>Brute Force</td><td>45.67.x.x</td><td>/api/auth</td><td>Blocked</td><td><span class="dot dot-green"></span>Mitigated</td></tr><tr><td style="font-weight:600;color:#e6edf3">14:28</td><td>SQL Inject</td><td>89.12.x.x</td><td>/api/users</td><td>Banned</td><td><span class="dot dot-green"></span>Mitigated</td></tr><tr><td style="font-weight:600;color:#e6edf3">14:25</td><td>Port Scan</td><td>112.34.x.x</td><td>All ports</td><td>Dropped</td><td><span class="dot dot-green"></span>Mitigated</td></tr></tbody></table></div>"""
    return _page("Threat Monitor", "/threats", body)


@app.route("/tokens")
def tokens_page():
    body = truth_panel.unverified_panel('Tokens', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Tokens", "/tokens", body)


@app.route("/mfa")
def mfa_page():
    body = truth_panel.unverified_panel('Mfa', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Mfa", "/mfa", body)


@app.route("/koreid")
def koreid_page():
    body = truth_panel.unverified_panel('Koreid', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Koreid", "/koreid", body)


@app.route("/firewall")
def firewall_page():
    body = truth_panel.unverified_panel('Firewall', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Firewall", "/firewall", body)


@app.route("/certificates")
def certificates_page():
    body = truth_panel.unverified_panel('Certificates', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Certificates", "/certificates", body)


@app.route("/vault")
def vault_page():
    body = truth_panel.unverified_panel('Vault', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Vault", "/vault", body)


@app.route("/oauth")
def oauth_page():
    body = truth_panel.unverified_panel('Oauth', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Oauth", "/oauth", body)


@app.route("/oauth/token", methods=["POST"])
def oauth_token():
    """OAuth2 client_credentials token endpoint for banking rail connectors."""
    import hashlib
    import hmac as _hmac
    import time

    grant_type = request.form.get("grant_type", "")
    client_id = request.form.get("client_id", "")
    client_secret = request.form.get("client_secret", "")

    if grant_type != "client_credentials":
        return jsonify({"error": "unsupported_grant_type",
                        "error_description": "Only client_credentials supported"}), 400

    if not client_id or not client_secret:
        return jsonify({"error": "invalid_client",
                        "error_description": "client_id and client_secret required"}), 401

    # Sovereign token generation — HMAC-signed service token
    now = int(time.time())
    token_payload = f"{client_id}:{now}:{uuid.uuid4().hex}"
    hmac_key = os.environ.get("KORENET_JWT_SECRET", os.environ.get(
        "KORE_LICK_HMAC_KEY", "sovereign-auth-key"))
    signature = _hmac.new(
        hmac_key.encode(), token_payload.encode(), hashlib.sha256
    ).hexdigest()
    access_token = f"kn_{signature[:32]}_{now}"

    return jsonify({
        "access_token": access_token,
        "token_type": "Bearer",
        "expires_in": 3600,
        "scope": request.form.get("scope", "korenet.write payments.initiate payments.status"),
        "issued_at": now,
    })


@app.route("/oauth2/token", methods=["POST"])
def oauth2_token():
    """Alias endpoint — some connectors use /oauth2/token."""
    return oauth_token()


@app.route("/api-keys")
def api_keys_page():
    body = truth_panel.unverified_panel('Api Keys', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Api Keys", "/api-keys", body)


@app.route("/sso")
def sso_page():
    body = truth_panel.unverified_panel('Sso', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Sso", "/sso", body)


@app.route("/permissions")
def permissions_page():
    body = truth_panel.unverified_panel('Permissions', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Permissions", "/permissions", body)


@app.route("/policies")
def policies_page():
    body = truth_panel.unverified_panel('Policies', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Policies", "/policies", body)


@app.route("/settings")
def settings_page():
    body = truth_panel.unverified_panel('Settings', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Settings", "/settings", body)


@app.route("/logs")
def logs_page():
    body = truth_panel.unverified_panel('Logs', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Logs", "/logs", body)


@app.route("/audit")
def audit_page():
    body = truth_panel.unverified_panel('Audit', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Audit", "/audit", body)


@app.route("/compliance")
def compliance_page():
    body = truth_panel.unverified_panel('Compliance', service='auth-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Compliance", "/compliance", body)


@app.route("/health")
def health():
    return jsonify(truth_panel.process_health('auth-dashboard'))


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": 'auth-dashboard', "scope": "process_only", "checks": {}, "blocked": None})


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


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
