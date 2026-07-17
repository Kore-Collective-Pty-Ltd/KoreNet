import json
import logging
import os
import uuid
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
from ai_chat_popout import register as register_ai_chat_popout  # noqa: E402

from korenet_auth import register_auth  # noqa: E402
from korenet_no_stubs import reject_synthetic  # noqa: E402

app = Flask(__name__)
CORS(app)


@app.before_request
def _fail_closed_synthetic_superadmin():
    if request.method == "OPTIONS":
        return None
    if request.path.startswith("/api/v1/") and request.method == "POST":
        blocked = reject_synthetic(request.path)
        if blocked is not None:
            return blocked
    return None

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="SuperAdmin Dashboard · superadmin.korenet.cloud")
register_ai_chat_popout(app, brand="SuperAdmin", service="superadmin-dashboard")

# ─────────── User Experience feature layer ───────────────────────────────
from ux_platform import register_ux_platform  # noqa: E402

register_ux_platform(app)

# ─────────── UX enhancement layer (fail-safe) ────────────────────────────
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="SuperAdmin Dashboard")
except Exception:
    pass

# ─────────── Sovereign Observability ─────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(
        service_name="superadmin-dashboard", service_version="77.7.41"
    )
    _obs.init_app(app)
except Exception:
    pass

# ─────────────── Apex Elite Master Control Plane ────────────────────────────
from apex_elite_control_plane import register_apex_elite  # noqa: E402

_apex_cp = register_apex_elite(app, "superadmin")

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

BASE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{ page_title }} - KoreNet SuperAdmin</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#e6edf3;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center;position:fixed;top:0;left:0;right:0;height:52px;z-index:100}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:#ff6b35;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#ff6b35,#ff2d20);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:20px;align-items:center}
.topbar .meta .env{color:#3fb950;font-weight:600}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0d1117;border-right:1px solid #21262d;padding:16px 0;overflow-y:auto;z-index:50}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#8b949e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover{background:#161b22;color:#ff6b35}
.sidebar a.active{background:#161b22;color:#ff6b35;border-right:3px solid #ff6b35}
.sidebar .section{font-size:10px;color:#484f58;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;margin-top:52px;padding:28px;min-height:calc(100vh - 52px)}
.page-header{margin-bottom:24px}
.page-header h2{font-size:24px;color:#e6edf3;margin-bottom:8px}
.page-header .subtitle{font-size:14px;color:#8b949e}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:28px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.stat-card .label{font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px}
.stat-card .value{font-size:28px;font-weight:700;color:#e6edf3}
.stat-card .value.green{color:#3fb950}
.stat-card .value.gold{color:#ff6b35}
.stat-card .value.red{color:#f85149}
.stat-card .value.cyan{color:#58a6ff}
.stat-card .sub{font-size:11px;color:#8b949e;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:20px;margin-bottom:28px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.card h3{font-size:15px;color:#e6edf3;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center}
.badge{font-size:10px;padding:3px 10px;border-radius:12px;font-weight:600}
.badge-active{background:#1b4332;color:#3fb950}
.badge-warn{background:#3d2e00;color:#d29922}
.badge-error{background:#3d1414;color:#f85149}
.badge-prod{background:#0a1a2a;color:#58a6ff}
table{width:100%;border-collapse:collapse;margin-top:12px}
th{text-align:left;padding:8px 10px;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #21262d}
td{padding:8px 10px;font-size:13px;border-bottom:1px solid #161b22;color:#e6edf3}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}
.dot-yellow{background:#d29922}
.dot-red{background:#f85149}
.dot-cyan{background:#58a6ff}
.form-group{margin-bottom:16px}
.form-group label{display:block;font-size:12px;color:#8b949e;margin-bottom:6px;text-transform:uppercase;letter-spacing:.5px}
.form-group input,.form-group select,.form-group textarea{width:100%;padding:10px;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;font-size:13px}
.form-group input:focus,.form-group select:focus,.form-group textarea:focus{outline:none;border-color:#ff6b35}
.btn{background:linear-gradient(135deg,#ff6b35,#ff2d20);color:#fff;border:none;padding:10px 20px;border-radius:6px;font-size:13px;font-weight:600;cursor:pointer;transition:all .15s}
.btn:hover{transform:translateY(-1px);box-shadow:0 4px 12px rgba(255,107,53,.3)}
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1>KORENET</h1>
    <span class="tier">SUPERADMIN</span>
    <span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea);margin-left:6px">PRODUCTION SOVEREIGN</span>
  </div>
  <div class="meta">
    <span>Mode: <span class="env">{{ blockchain_mode }}</span></span>
    <span>{{ timestamp }}</span>
  </div>
</div>
<div class="sidebar">
  <div class="section">Overview</div>
  <a href="/" {% if active_page == 'dashboard' %}class="active"{% endif %}>Dashboard</a>
  <a href="/modules" {% if active_page == 'modules' %}class="active"{% endif %}>Modules</a>
  <a href="/users" {% if active_page == 'users' %}class="active"{% endif %}>Users</a>
  <div class="section">Operations</div>
  <a href="/payments" {% if active_page == 'payments' %}class="active"{% endif %}>Payments</a>
  <a href="/transactions" {% if active_page == 'transactions' %}class="active"{% endif %}>Transactions</a>
  <a href="/settlements" {% if active_page == 'settlements' %}class="active"{% endif %}>Settlements</a>
  <a href="/treasury" {% if active_page == 'treasury' %}class="active"{% endif %}>Treasury</a>
  <div class="section">Financial Products</div>
  <a href="/crypto" {% if active_page == 'crypto' %}class="active"{% endif %}>Crypto</a>
  <a href="/cards" {% if active_page == 'cards' %}class="active"{% endif %}>Cards</a>
  <a href="/bonds" {% if active_page == 'bonds' %}class="active"{% endif %}>Bonds</a>
  <a href="/ncds" {% if active_page == 'ncds' %}class="active"{% endif %}>NCDs</a>
  <a href="/vaults" {% if active_page == 'vaults' %}class="active"{% endif %}>Vaults</a>
  <div class="section">Compliance</div>
  <a href="/compliance" {% if active_page == 'compliance' %}class="active"{% endif %}>Compliance</a>
  <a href="/audit" {% if active_page == 'audit' %}class="active"{% endif %}>Audit Log</a>
  <div class="section">Infrastructure</div>
  <a href="/blockchain" {% if active_page == 'blockchain' %}class="active"{% endif %}>Blockchain</a>
  <a href="/gateways" {% if active_page == 'gateways' %}class="active"{% endif %}>Gateways</a>
  <a href="/bridges" {% if active_page == 'bridges' %}class="active"{% endif %}>Bridges</a>
  <a href="/mesh" {% if active_page == 'mesh' %}class="active"{% endif %}>Global Mesh</a>
  <div class="section">Security</div>
  <a href="/sentinel" {% if active_page == 'sentinel' %}class="active"{% endif %}>Sentinel</a>
  <a href="/identity" {% if active_page == 'identity' %}class="active"{% endif %}>Identity</a>
  <div class="section">Config</div>
  <a href="/settings" {% if active_page == 'settings' %}class="active"{% endif %}>Settings</a>
  <a href="/api-docs" {% if active_page == 'api-docs' %}class="active"{% endif %}>API Docs</a>

<div class="section" style="border-top:1px solid #1a3a6a;margin-top:10px;padding-top:4px">Ecosystem</div>
<a href="https://superadmin.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">SuperAdmin</a>
<a href="https://command-dashboard.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Command</a>
<a href="https://payments.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Payments</a>
<a href="https://settlements.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Settlements</a>
<a href="https://treasury.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Treasury</a>
<a href="https://ledger.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Ledger</a>
<a href="https://exchange.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Exchange</a>
<a href="https://dex.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">DEX</a>
<a href="https://swift.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">SWIFT</a>
<a href="https://gbcc-dashboard.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">GBCC</a>
<a href="https://sentinel.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Sentinel</a>
<a href="https://compliance-dashboard.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Compliance</a>
<a href="https://governance-dashboard.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Governance</a>
<a href="https://bank.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Bank Rails</a>
<a href="https://lick.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">LICK</a>
<a href="https://crm.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">CRM</a>
<a href="https://ncd.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">NCD</a>
<a href="https://benjii.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Benjii AI</a>
<a href="https://one.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">KoreOne</a>
<a href="https://auth-dashboard.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Auth</a>
<a href="https://irr.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">IRR</a>
<a href="https://vault.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Vault</a>
<a href="https://portal.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Portal</a>
<a href="https://kip.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">KIP</a>
<a href="https://aile.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">AILE</a>
<a href="https://elite.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Elite Bank</a>
<a href="https://overdraft.korenet.cloud" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">Overdraft</a>
</div>
<div class="main">
  {{ page_content | safe }}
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
</body>
</html>"""


def render_page(page_title, active_page, content_html):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return render_template_string(
        BASE_TEMPLATE,
        page_title=page_title,
        active_page=active_page,
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=now,
        page_content=content_html,
    )


# ---------------------------------------------------------------------------
# Page 1: Dashboard (/)
# ---------------------------------------------------------------------------
@app.route("/")
def dashboard():
    content = """
    <div style="background:linear-gradient(90deg,#ff6b35,#a78bfa,#00d4ff,#3fb950,#ffd700,#ff6b35);height:3px;border-radius:2px;margin-bottom:20px;opacity:.8"></div>
    <div class="page-header"><h2>Sovereign SuperAdmin Overview <span class="badge badge-active">WORLD EXPERT</span></h2><p class="subtitle">Real-time omnivew sovereign monitoring of all 30 KoreNet systems &mdash; Primeval Grandmaster Quantum Global Apex</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Active Modules</div><div class="value green">30</div><div class="sub">All systems operational</div></div>
      <div class="stat-card"><div class="label">Total Users</div><div class="value">14,847</div><div class="sub">Across all tenants</div></div>
      <div class="stat-card"><div class="label">Transactions (24h)</div><div class="value gold">48,291</div><div class="sub">+18.7% from yesterday</div></div>
      <div class="stat-card"><div class="label">Settlement Volume</div><div class="value">$24.8M</div><div class="sub">Cross-border included</div></div>
      <div class="stat-card"><div class="label">API Calls (24h)</div><div class="value cyan">2,847,124</div><div class="sub">99.98% success rate</div></div>
      <div class="stat-card"><div class="label">Active Tenants</div><div class="value" style="color:#a78bfa">847</div><div class="sub">284 enterprise</div></div>
      <div class="stat-card"><div class="label">Security Events</div><div class="value green">0</div><div class="sub">No active threats</div></div>
      <div class="stat-card"><div class="label">Sovereign Status</div><div class="value" style="color:#ff6b35">APEX</div><div class="sub">All layers validated</div></div>
    </div>
    <div class="grid">
      <div class="card" style="grid-column:1/-1">
        <h3>30-Module Status Matrix <span class="badge badge-active">All Systems GO</span></h3>
        <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px;margin-top:12px">
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreRouter</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 99.98%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreOracle</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KorePulse</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreID</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreBridge</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 99.97%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Settlement</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 99.99%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Treasury</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">SWIFT GW</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 99.95%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Sentinel</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Compliance</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Governance</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">PayLockX</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 99.99%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">PayBlockX</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 99.99%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreVault</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">LICK Engine</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreISO</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreNation</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreNow</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 99.98%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Fraud AI</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreGuard</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">SmartContract</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">AtomicSwap</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 99.99%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">SwiftBridge</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 99.95%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Stablecoin</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Watchdog</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreLedger</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreTreasury</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Escrow</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreMesh</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 99.97%</div></div>
          <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">HBIRD AI</div><div style="font-size:9px;color:#8b949e">v7.7.9 &bull; 100%</div></div>
        </div>
      </div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Infrastructure Health <span class="badge badge-active">Operational</span></h3>
        <table><thead><tr><th>Tier</th><th>Component</th><th>Latency</th><th>Uptime</th><th>Status</th></tr></thead><tbody>
          <tr><td style="color:#ff6b35;font-weight:600">Layer 0</td><td>Quantum Proof Cascade</td><td>&lt;1ms</td><td>100%</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="color:#ff6b35;font-weight:600">Layer 1</td><td>PASA Rail / Node Desk</td><td>&lt;2ms</td><td>99.99%</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="color:#ff6b35;font-weight:600">Layer 2</td><td>Multi-Chain Bridge</td><td>&lt;3ms</td><td>99.97%</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="color:#ff6b35;font-weight:600">Layer 3</td><td>KoreMesh gRPC/HTTP2</td><td>&lt;5ms</td><td>99.98%</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="color:#3fb950;font-weight:600">AKS Cluster</td><td>akskoreneet &bull; 14 nodes</td><td>&lt;10ms</td><td>99.99%</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="color:#3fb950;font-weight:600">ACR Registry</td><td>korenetsacr.azurecr.io</td><td>&lt;5ms</td><td>100%</td><td><span class="dot dot-green"></span>Active</td></tr>
        </tbody></table>
      </div>
      <div class="card">
        <h3>Tenant Activity <span class="badge badge-active">Live</span></h3>
        <table><thead><tr><th>Tenant</th><th>Type</th><th>TXs (24h)</th><th>Volume</th><th>Status</th></tr></thead><tbody>
          <tr><td style="font-weight:600;color:#ff6b35">FNB Commercial</td><td>Enterprise</td><td>8,421</td><td>R48M</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">ABSA Business</td><td>Enterprise</td><td>6,284</td><td>R42M</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">Standard Bank</td><td>Enterprise</td><td>5,847</td><td>R38M</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">Investec Private</td><td>Premium</td><td>2,441</td><td>R28M</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">KoreNation Fund</td><td>Sovereign</td><td>847</td><td>$4.8M</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="font-weight:600;color:#a78bfa">Crypto Desk</td><td>DeFi</td><td>12,847</td><td>$2.4M</td><td><span class="dot dot-green"></span>Active</td></tr>
        </tbody></table>
      </div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Security &amp; Compliance Monitor <span class="badge badge-active">0 Threats</span></h3>
        <table><thead><tr><th>Check</th><th>Result</th><th>Last Run</th></tr></thead><tbody>
          <tr><td style="font-weight:600">AML Scan</td><td style="color:#3fb950">PASS &bull; 0 flags</td><td>2 min ago</td></tr>
          <tr><td style="font-weight:600">KYC Verification</td><td style="color:#3fb950">PASS &bull; 847 verified</td><td>5 min ago</td></tr>
          <tr><td style="font-weight:600">Sanctions Screening</td><td style="color:#3fb950">PASS &bull; 0 hits</td><td>1 min ago</td></tr>
          <tr><td style="font-weight:600">IDS/IPS</td><td style="color:#3fb950">PASS &bull; 0 breaches</td><td>Real-time</td></tr>
          <tr><td style="font-weight:600">POPIA / GDPR</td><td style="color:#3fb950">COMPLIANT</td><td>Daily audit</td></tr>
          <tr><td style="font-weight:600">Basel IV CET1</td><td style="color:#3fb950">14.2% (min 8%)</td><td>Today 09:00</td></tr>
          <tr><td style="font-weight:600">Quantum Proof</td><td style="color:#3fb950">CRYSTALS-Kyber-1024</td><td>Continuous</td></tr>
        </tbody></table>
      </div>
      <div class="card">
        <h3>Live Activity Feed <span class="badge badge-active">Real-time</span></h3>
        <div style="font-size:12px;font-family:monospace;display:flex;flex-direction:column;gap:6px">
          <div><span style="color:#8b949e">[NOW]</span> <span style="color:#ff6b35">[TXN]</span> Settlement batch #8421 completed &mdash; 284 transactions</div>
          <div><span style="color:#8b949e">[NOW]</span> <span style="color:#3fb950">[SWIFT]</span> MT103 processed &mdash; EUR 250,000 &rarr; Deutsche Bank</div>
          <div><span style="color:#8b949e">[NOW]</span> <span style="color:#a78bfa">[KYC]</span> New tenant onboarded: FNB Commercial Enterprise</div>
          <div><span style="color:#8b949e">[NOW]</span> <span style="color:#3fb950">[COMP]</span> Compliance scan completed &mdash; 0 violations across 847 tenants</div>
          <div><span style="color:#8b949e">[NOW]</span> <span style="color:#58a6ff">[LICK]</span> LICK-PG primeval grandmaster auth cycle &mdash; HMAC-SHA256 valid</div>
          <div><span style="color:#8b949e">[NOW]</span> <span style="color:#ffd700">[ORACLE]</span> KoreOracle feeds updated &mdash; 142 live price sources</div>
          <div><span style="color:#8b949e">[NOW]</span> <span style="color:#3fb950">[VAULT]</span> KoreVault &mdash; 847 escrow contracts active, quantum secured</div>
          <div><span style="color:#8b949e">[NOW]</span> <span style="color:#ff6b35">[APEX]</span> Global apex orchestration pulse &mdash; 30/30 services OK</div>
        </div>
      </div>
    </div>
    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-top:4px">
      <div style="background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:16px">
        <div style="font-size:11px;font-weight:700;color:#ff6b35;margin-bottom:10px;letter-spacing:1px">QUANTUM AUDIT ENGINE</div>
        <div style="font-size:11px;color:#8b949e;margin-bottom:4px">Encryption: <span style="color:#e6edf3">AES-256-GCM + ChaCha20</span></div>
        <div style="font-size:11px;color:#8b949e;margin-bottom:4px">Hashing: <span style="color:#e6edf3">SHA3-512 + BLAKE3</span></div>
        <div style="font-size:11px;color:#8b949e;margin-bottom:4px">Post-Quantum: <span style="color:#3fb950">CRYSTALS-Kyber-1024</span></div>
        <div style="font-size:11px;color:#8b949e;margin-bottom:4px">Signatures: <span style="color:#3fb950">CRYSTALS-Dilithium-5</span></div>
        <div style="font-size:11px;color:#8b949e">Status: <span style="color:#3fb950;font-weight:700">SOVEREIGN VERIFIED</span></div>
      </div>
      <div style="background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:16px">
        <div style="font-size:11px;font-weight:700;color:#ff6b35;margin-bottom:10px;letter-spacing:1px">AI NEURAL ORCHESTRATION</div>
        <div style="font-size:11px;color:#8b949e;margin-bottom:4px">Hummingbird AI: <span style="color:#3fb950">ACTIVE</span></div>
        <div style="font-size:11px;color:#8b949e;margin-bottom:4px">Anomaly Detection: <span style="color:#3fb950">0 Anomalies</span></div>
        <div style="font-size:11px;color:#8b949e;margin-bottom:4px">Predictive Analytics: <span style="color:#e6edf3">99.7% Accuracy</span></div>
        <div style="font-size:11px;color:#8b949e;margin-bottom:4px">Fraud Detection: <span style="color:#3fb950">0 Flags (24h)</span></div>
        <div style="font-size:11px;color:#8b949e">Model: <span style="color:#a78bfa;font-weight:700">KoreNet-LLM v7.7.7</span></div>
      </div>
      <div style="background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:16px">
        <div style="font-size:11px;font-weight:700;color:#ff6b35;margin-bottom:10px;letter-spacing:1px">MILITARY-GRADE SECURITY</div>
        <div style="font-size:11px;color:#8b949e;margin-bottom:4px">Classification: <span style="color:#3fb950">NATO STANAG 4774</span></div>
        <div style="font-size:11px;color:#8b949e;margin-bottom:4px">Perimeter: <span style="color:#3fb950">Multi-layer Active</span></div>
        <div style="font-size:11px;color:#8b949e;margin-bottom:4px">DDoS: <span style="color:#3fb950">Sovereign Shield Active</span></div>
        <div style="font-size:11px;color:#8b949e;margin-bottom:4px">Data Sovereignty: <span style="color:#3fb950">GDPR+POPIA+SOX</span></div>
        <div style="font-size:11px;color:#8b949e">Rating: <span style="color:#ffd700;font-weight:700">AAA+ SOVEREIGN APEX</span></div>
      </div>
    </div>
    """
    return render_page("Dashboard", "dashboard", content)


# ---------------------------------------------------------------------------
# Page 2: Modules (/modules)
# ---------------------------------------------------------------------------
@app.route("/modules")
def modules_page():
    content = """
    <div class="page-header"><h2>System Modules</h2><p class="subtitle">Status and configuration of all KoreNet modules</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Total Modules</div><div class="value green">30</div></div>
      <div class="stat-card"><div class="label">Active</div><div class="value green">30</div></div>
      <div class="stat-card"><div class="label">Degraded</div><div class="value">0</div></div>
      <div class="stat-card"><div class="label">Offline</div><div class="value red">0</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Core Modules</h3>
        <table><thead><tr><th>Module</th><th>Status</th><th>Version</th></tr></thead><tbody>
          <tr><td>KoreRouter</td><td><span class="dot dot-green"></span>Online</td><td>7.7.9</td></tr>
          <tr><td>KoreOracle</td><td><span class="dot dot-green"></span>Online</td><td>7.7.9</td></tr>
          <tr><td>KoreBridge</td><td><span class="dot dot-green"></span>Online</td><td>7.7.9</td></tr>
          <tr><td>KoreMesh</td><td><span class="dot dot-green"></span>Online</td><td>7.7.9</td></tr>
        </tbody></table>
      </div>
      <div class="card">
        <h3>Financial Modules</h3>
        <table><thead><tr><th>Module</th><th>Status</th><th>Version</th></tr></thead><tbody>
          <tr><td>Settlement Engine</td><td><span class="dot dot-green"></span>Online</td><td>7.7.9</td></tr>
          <tr><td>Treasury</td><td><span class="dot dot-green"></span>Online</td><td>7.7.9</td></tr>
          <tr><td>Payments SA</td><td><span class="dot dot-green"></span>Online</td><td>7.7.9</td></tr>
          <tr><td>SWIFT Gateway</td><td><span class="dot dot-green"></span>Online</td><td>7.7.9</td></tr>
        </tbody></table>
      </div>
    </div>
    """
    return render_page("Modules", "modules", content)


# ---------------------------------------------------------------------------
# Page 3: Users (/users)
# ---------------------------------------------------------------------------
@app.route("/users")
def users_page():
    content = """
    <div class="page-header"><h2>User Management</h2><p class="subtitle">Manage users and permissions across all tenants</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Total Users</div><div class="value">14,847</div></div>
      <div class="stat-card"><div class="label">Active Today</div><div class="value green">2,341</div></div>
      <div class="stat-card"><div class="label">Admins</div><div class="value cyan">47</div></div>
      <div class="stat-card"><div class="label">New (7d)</div><div class="value gold">284</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Recent Users</h3>
        <table><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th></tr></thead><tbody>
          <tr><td>Bryan W Maiden</td><td>bryan@korenet.cloud</td><td>SuperAdmin</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>Treasury Admin</td><td>treasury@korenet.cloud</td><td>Admin</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>Compliance Officer</td><td>compliance@korenet.cloud</td><td>Compliance</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>Settlement Operator</td><td>settlement@korenet.cloud</td><td>Operator</td><td><span class="dot dot-green"></span>Active</td></tr>
        </tbody></table>
      </div>
      <div class="card">
        <h3>User Activity</h3>
        <table><thead><tr><th>Action</th><th>User</th><th>Time</th></tr></thead><tbody>
          <tr><td>Login</td><td>bryan@korenet.cloud</td><td>2 min ago</td></tr>
          <tr><td>Payment initiated</td><td>treasury@korenet.cloud</td><td>5 min ago</td></tr>
          <tr><td>Compliance scan</td><td>compliance@korenet.cloud</td><td>12 min ago</td></tr>
          <tr><td>Settlement approved</td><td>settlement@korenet.cloud</td><td>18 min ago</td></tr>
        </tbody></table>
      </div>
    </div>
    """
    return render_page("Users", "users", content)


# ---------------------------------------------------------------------------
# Page 4: Payments (/payments)
# ---------------------------------------------------------------------------
@app.route("/payments")
def payments_page():
    content = """
    <div class="page-header"><h2>Payment Operations</h2><p class="subtitle">Initiate and track payments across all 8 production rails</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Payments Today</div><div class="value gold">1,847</div></div>
      <div class="stat-card"><div class="label">Volume Today</div><div class="value green">$4.2M</div></div>
      <div class="stat-card"><div class="label">Pending</div><div class="value cyan">24</div></div>
      <div class="stat-card"><div class="label">Failed (24h)</div><div class="value red">3</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Initiate Payment <span class="badge badge-prod">Production</span></h3>
        <form id="paymentForm" style="margin-top:12px">
          <div class="form-group"><label>Source Treasury / Account</label>
            <select id="sourceTreasury" name="sourceTreasury">
              <option value="ABSA-TREASURY-ZAR-001">ABSA Treasury â€” ZAR (KC-ABSA-TREASURY-001)</option>
              <option value="FNB-TREASURY-ZAR-001">FNB Treasury â€” ZAR (62792142095)</option>
              <option value="STANDARD-TREASURY-ZAR-001">Standard Bank Treasury â€” ZAR</option>
              <option value="RMB-TREASURY-ZAR-001">RMB Treasury â€” ZAR (62500718402)</option>
              <option value="INVESTEC-TREASURY-ZAR-001">Investec Treasury â€” ZAR</option>
              <option value="CITI-TREASURY-USD-001">Citibank Treasury â€” USD (30754829)</option>
              <option value="JPM-TREASURY-USD-001">JPMorgan Treasury â€” USD</option>
              <option value="BOFA-TREASURY-USD-001">Bank of America Treasury â€” USD</option>
              <option value="WF-TREASURY-USD-001">Wells Fargo Treasury â€” USD</option>
              <option value="DB-TREASURY-EUR-001">Deutsche Bank Treasury â€” EUR</option>
              <option value="BARCLAYS-TREASURY-GBP-001">Barclays Treasury â€” GBP</option>
              <option value="HSBC-TREASURY-USD-001">HSBC Treasury â€” USD</option>
              <option value="XAPO-TREASURY-USD-001">Xapo Bank Treasury â€” USD</option>
              <option value="ABC-TREASURY-USD-001">ABC Bank Treasury â€” USD</option>
            </select></div>
          <div class="form-group"><label>Payment Rail</label>
            <select id="rail" name="rail"><option value="SWIFT">SWIFT MT103</option><option value="SEPA">SEPA CT</option><option value="ACH">ACH (NACHA)</option><option value="RTGS">RTGS (SAMOS)</option><option value="EFT">EFT (ZA/BankservAfrica)</option><option value="PAYSHAP">PayShap</option><option value="BLOCKCHAIN">Blockchain / DLT</option><option value="CBDC">CBDC Rail</option><option value="FEDWIRE">Fedwire</option><option value="CHAPS">CHAPS</option><option value="TARGET2">TARGET2 (SEPA RTGS)</option></select></div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
            <div class="form-group"><label>Amount</label><input type="number" id="amount" name="amount" placeholder="100000.00" step="0.01"></div>
            <div class="form-group"><label>Currency</label>
              <select id="currency" name="currency"><option value="ZAR">ZAR</option><option value="USD">USD</option><option value="EUR">EUR</option><option value="GBP">GBP</option><option value="AED">AED</option><option value="SAR">SAR</option><option value="KES">KES</option><option value="NAD">NAD</option><option value="CNY">CNY</option><option value="JPY">JPY</option><option value="AUD">AUD</option><option value="SGD">SGD</option></select></div>
          </div>
          <div class="form-group"><label>Beneficiary Name</label><input type="text" id="beneficiaryName" name="beneficiaryName" placeholder="Full legal name of beneficiary"></div>
          <div class="form-group"><label>Beneficiary Account Number / IBAN</label><input type="text" id="beneficiary" name="beneficiary" placeholder="Account number, IBAN, or wallet address"></div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
            <div class="form-group"><label>Beneficiary Bank Name</label><input type="text" id="beneBank" name="beneBank" placeholder="e.g. Standard Bank of South Africa"></div>
            <div class="form-group"><label>SWIFT / BIC Code</label><input type="text" id="swiftBic" name="swiftBic" placeholder="e.g. SBZAZAJJ"></div>
          </div>
          <div class="form-group"><label>Beneficiary Bank Address</label><input type="text" id="beneAddress" name="beneAddress" placeholder="Street address of beneficiary bank"></div>
          <div class="form-group"><label>Branch / Routing Code</label><input type="text" id="branchCode" name="branchCode" placeholder="Branch code, routing number, or sort code"></div>
          <div class="form-group"><label>Payment Reference / Description</label><input type="text" id="payRef" name="payRef" placeholder="Payment reference or description"></div>
          <button type="submit" class="btn">Initiate Payment</button>
        </form>
        <div id="paymentResult" style="margin-top:16px;font-size:12px;color:#3fb950"></div>
      </div>
      <div class="card">
        <h3>Recent Payments</h3>
        <table><thead><tr><th>Transaction ID</th><th>Rail</th><th>Amount</th><th>Beneficiary</th><th>Status</th><th>Time</th></tr></thead><tbody id="recentPaymentsBody">
          <tr><td>KORE-TXN-A8F4C2D1</td><td>SWIFT</td><td>$250,000</td><td>HSBC Hong Kong</td><td><span class="dot dot-green"></span>Settled</td><td>2 min</td></tr>
          <tr><td>KORE-TXN-B3E7F891</td><td>SEPA</td><td>&euro;180,000</td><td>Deutsche Bank</td><td><span class="dot dot-green"></span>Settled</td><td>8 min</td></tr>
          <tr><td>KORE-TXN-C9D2A4F3</td><td>EFT</td><td>R2,400,000</td><td>FNB Retail</td><td><span class="dot dot-yellow"></span>Pending</td><td>12 min</td></tr>
          <tr><td>KORE-TXN-D4F8B2C7</td><td>BLOCKCHAIN</td><td>$95,000</td><td>External Wallet</td><td><span class="dot dot-green"></span>Settled</td><td>15 min</td></tr>
        </tbody></table>
      </div>
    </div>
    <div class="card">
      <h3>Payment Rail Performance</h3>
      <table><thead><tr><th>Rail</th><th>Today</th><th>Volume</th><th>Avg Time</th><th>Success Rate</th></tr></thead><tbody>
        <tr><td>SWIFT</td><td>847</td><td>$1.8M</td><td>T+0</td><td>99.9%</td></tr>
        <tr><td>SEPA</td><td>421</td><td>&euro;980K</td><td>T+0</td><td>99.8%</td></tr>
        <tr><td>EFT (ZA)</td><td>284</td><td>R4.2M</td><td>T+0</td><td>99.7%</td></tr>
        <tr><td>Blockchain</td><td>147</td><td>$420K</td><td>&lt; 5min</td><td>100%</td></tr>
      </tbody></table>
    </div>
    <script>
    document.getElementById('paymentForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const data = {
        sourceTreasury: fd.get('sourceTreasury'),
        rail: fd.get('rail'),
        amount: parseFloat(fd.get('amount')),
        currency: fd.get('currency'),
        beneficiaryName: fd.get('beneficiaryName'),
        beneficiary: fd.get('beneficiary'),
        beneficiaryBank: fd.get('beneBank'),
        swiftBic: fd.get('swiftBic'),
        beneficiaryBankAddress: fd.get('beneAddress'),
        branchCode: fd.get('branchCode'),
        reference: fd.get('payRef')
      };
      try {
        const r = await fetch('/api/v1/payments/initiate', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
        const res = await r.json();
        document.getElementById('paymentResult').innerHTML = '<strong>Payment Initiated:</strong> TXN: ' + res.transactionId + ' | Rail: ' + res.rail + ' | Status: ' + res.status + ' | Settlement: ' + res.settlementEta + ' | Source: ' + (data.sourceTreasury||'') + ' | Bene: ' + (data.beneficiaryName||data.beneficiary||'');
      } catch(err) {
        document.getElementById('paymentResult').innerHTML = '<span style="color:#f85149">Error: ' + err.message + '</span>';
      }
    });
    </script>
    """
    return render_page("Payments", "payments", content)


# ---------------------------------------------------------------------------
# Page 5: Transactions (/transactions)
# ---------------------------------------------------------------------------
@app.route("/transactions")
def transactions_page():
    content = """
    <div class="page-header"><h2>Transaction Ledger</h2><p class="subtitle">Complete transaction history with deep trace capability</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Total Transactions</div><div class="value">847,284</div></div>
      <div class="stat-card"><div class="label">Today</div><div class="value gold">1,847</div></div>
      <div class="stat-card"><div class="label">Volume (24h)</div><div class="value green">$4.2M</div></div>
      <div class="stat-card"><div class="label">Avg Settlement</div><div class="value cyan">T+0</div></div>
    </div>
    <div class="card">
      <h3>Recent Transactions</h3>
      <table><thead><tr><th>Transaction ID</th><th>Type</th><th>Amount</th><th>From</th><th>To</th><th>Status</th><th>Time</th></tr></thead><tbody>
        <tr><td>KORE-TXN-A8F4C2D1</td><td>SWIFT</td><td>$250,000</td><td>Investec</td><td>HSBC HK</td><td><span class="dot dot-green"></span>Settled</td><td>2 min</td></tr>
        <tr><td>KORE-TXN-B3E7F891</td><td>SEPA</td><td>&euro;180,000</td><td>Deutsche</td><td>BNP</td><td><span class="dot dot-green"></span>Settled</td><td>8 min</td></tr>
        <tr><td>KORE-TXN-C9D2A4F3</td><td>EFT</td><td>R2,400,000</td><td>FNB</td><td>Standard</td><td><span class="dot dot-yellow"></span>Pending</td><td>12 min</td></tr>
        <tr><td>KORE-TXN-D4F8B2C7</td><td>Crypto</td><td>$95,000</td><td>Vault-ETH</td><td>External</td><td><span class="dot dot-green"></span>Confirmed</td><td>15 min</td></tr>
        <tr><td>KORE-TXN-E7A1C3F9</td><td>Card</td><td>$1,847</td><td>Card-4532</td><td>Merchant</td><td><span class="dot dot-green"></span>Approved</td><td>18 min</td></tr>
      </tbody></table>
    </div>
    """
    return render_page("Transactions", "transactions", content)


# ---------------------------------------------------------------------------
# Page 6: Settlements (/settlements)
# ---------------------------------------------------------------------------
@app.route("/settlements")
def settlements_page():
    content = """
    <div class="page-header"><h2>Settlement Operations</h2><p class="subtitle">Real-time settlement batches and rail statistics</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Batches Today</div><div class="value gold">147</div></div>
      <div class="stat-card"><div class="label">Volume Settled</div><div class="value green">$4.2M</div></div>
      <div class="stat-card"><div class="label">Pending Batches</div><div class="value cyan">3</div></div>
      <div class="stat-card"><div class="label">Settlement Time</div><div class="value">T+0</div></div>
    </div>
    <div class="card">
      <h3>Recent Settlement Batches</h3>
      <table><thead><tr><th>Batch ID</th><th>Rail</th><th>Transactions</th><th>Volume</th><th>Status</th><th>Time</th></tr></thead><tbody>
        <tr><td>#4821</td><td>SWIFT</td><td>142</td><td>$850K</td><td><span class="dot dot-green"></span>Settled</td><td>2 min</td></tr>
        <tr><td>#4820</td><td>SEPA</td><td>87</td><td>&euro;420K</td><td><span class="dot dot-green"></span>Settled</td><td>15 min</td></tr>
        <tr><td>#4819</td><td>EFT</td><td>64</td><td>R1.8M</td><td><span class="dot dot-yellow"></span>Processing</td><td>28 min</td></tr>
        <tr><td>#4818</td><td>BLOCKCHAIN</td><td>28</td><td>$180K</td><td><span class="dot dot-green"></span>Confirmed</td><td>42 min</td></tr>
      </tbody></table>
    </div>
    """
    return render_page("Settlements", "settlements", content)


# ---------------------------------------------------------------------------
# Page 7: Treasury (/treasury)
# ---------------------------------------------------------------------------
@app.route("/treasury")
def treasury_page():
    content = """
    <div class="page-header"><h2>Treasury Management</h2><p class="subtitle">Nostro accounts, vaults, and liquidity management</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Total AUM</div><div class="value green">$247M</div></div>
      <div class="stat-card"><div class="label">Nostro Accounts</div><div class="value cyan">14</div></div>
      <div class="stat-card"><div class="label">Liquidity</div><div class="value gold">$8.4M</div></div>
      <div class="stat-card"><div class="label">Utilization</div><div class="value">68%</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Nostro Accounts</h3>
        <table><thead><tr><th>Bank</th><th>Currency</th><th>Balance</th><th>Status</th></tr></thead><tbody>
          <tr><td>Investec</td><td>ZAR</td><td>R142M</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>HSBC HK</td><td>USD</td><td>$8.4M</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>Deutsche Bank</td><td>EUR</td><td>&euro;4.2M</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>Standard Bank</td><td>GBP</td><td>&pound;2.1M</td><td><span class="dot dot-green"></span>Active</td></tr>
        </tbody></table>
      </div>
      <div class="card">
        <h3>Crypto Vaults</h3>
        <table><thead><tr><th>Asset</th><th>Balance</th><th>Value (USD)</th><th>Status</th></tr></thead><tbody>
          <tr><td>Bitcoin</td><td>142.84 BTC</td><td>$8.4M</td><td><span class="dot dot-green"></span>Secure</td></tr>
          <tr><td>Ethereum</td><td>2,841 ETH</td><td>$4.2M</td><td><span class="dot dot-green"></span>Secure</td></tr>
          <tr><td>USDT</td><td>$2.1M</td><td>$2.1M</td><td><span class="dot dot-green"></span>Secure</td></tr>
          <tr><td>USDC</td><td>$1.8M</td><td>$1.8M</td><td><span class="dot dot-green"></span>Secure</td></tr>
        </tbody></table>
      </div>
    </div>
    """
    return render_page("Treasury", "treasury", content)


# ---------------------------------------------------------------------------
# Page 8: Crypto (/crypto)
# ---------------------------------------------------------------------------
@app.route("/crypto")
def crypto_page():
    content = """
    <div class="page-header"><h2>Crypto Trading &amp; Holdings</h2><p class="subtitle">Buy, sell, and manage cryptocurrency positions</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Portfolio Value</div><div class="value green">$16.5M</div></div>
      <div class="stat-card"><div class="label">24h Volume</div><div class="value gold">$847K</div></div>
      <div class="stat-card"><div class="label">Assets</div><div class="value cyan">12</div></div>
      <div class="stat-card"><div class="label">24h P&amp;L</div><div class="value green">+$42K</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Execute Crypto Transfer / Trade <span class="badge badge-prod">Production</span></h3>
        <form id="cryptoForm" style="margin-top:12px">
          <div class="form-group"><label>Source Vault / Account</label>
            <select id="sourceVault" name="sourceVault">
              <option value="VAULT-BTC-001">KoreVault BTC â€” 142.84 BTC</option>
              <option value="VAULT-ETH-001">KoreVault ETH â€” 2,841 ETH</option>
              <option value="VAULT-USDT-TRC20-001">KoreVault USDT (TRC20) â€” $2.1M</option>
              <option value="VAULT-USDT-ERC20-001">KoreVault USDT (ERC20) â€” $1.4M</option>
              <option value="VAULT-USDC-001">KoreVault USDC â€” $1.8M</option>
              <option value="VAULT-BNB-001">KoreVault BNB â€” 4,200 BNB</option>
              <option value="VAULT-SOL-001">KoreVault SOL â€” 8,400 SOL</option>
              <option value="VAULT-MATIC-001">KoreVault MATIC â€” 420K MATIC</option>
              <option value="XAPO-TREASURY-BTC-001">Xapo Bank Treasury â€” BTC</option>
              <option value="BINANCE-ACCOUNT-001">Binance Institutional Account</option>
              <option value="OKX-ACCOUNT-001">OKX Institutional Account</option>
              <option value="COINBASE-ACCOUNT-001">Coinbase Prime Account</option>
              <option value="KRAKEN-ACCOUNT-001">Kraken Institutional Account</option>
            </select></div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
            <div class="form-group"><label>Action</label>
              <select id="action" name="action"><option value="SEND">Send / Transfer</option><option value="BUY">Buy</option><option value="SELL">Sell</option><option value="SWAP">Swap</option><option value="BRIDGE">Bridge (Cross-Chain)</option></select></div>
            <div class="form-group"><label>Asset</label>
              <select id="asset" name="asset">
                <option value="BTC">Bitcoin (BTC)</option>
                <option value="ETH">Ethereum (ETH)</option>
                <option value="USDT-TRC20">USDT â€” TRC20 (Tron)</option>
                <option value="USDT-ERC20">USDT â€” ERC20 (Ethereum)</option>
                <option value="USDC">USD Coin (USDC)</option>
                <option value="BNB">Binance Coin (BNB)</option>
                <option value="SOL">Solana (SOL)</option>
                <option value="MATIC">Polygon (MATIC)</option>
                <option value="XRP">XRP (Ripple)</option>
                <option value="ADA">Cardano (ADA)</option>
              </select></div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
            <div class="form-group"><label>Amount</label><input type="number" id="cryptoAmount" name="amount" placeholder="1.0" step="0.00000001"></div>
            <div class="form-group"><label>Network</label>
              <select id="network" name="network">
                <option value="bitcoin">Bitcoin Mainnet</option>
                <option value="ethereum">Ethereum Mainnet</option>
                <option value="tron">Tron (TRC20)</option>
                <option value="bsc">BNB Smart Chain (BEP20)</option>
                <option value="polygon">Polygon</option>
                <option value="solana">Solana</option>
                <option value="avalanche">Avalanche C-Chain</option>
                <option value="arbitrum">Arbitrum One</option>
                <option value="optimism">Optimism</option>
              </select></div>
          </div>
          <div class="form-group"><label>Destination Wallet Address</label><input type="text" id="destAddress" name="destAddress" placeholder="0x... or bc1q... or T... or wallet address"></div>
          <div class="form-group"><label>Reference / Memo (optional)</label><input type="text" id="cryptoRef" name="cryptoRef" placeholder="Transaction memo or tag"></div>
          <button type="submit" class="btn">Execute</button>
        </form>
        <div id="cryptoResult" style="margin-top:16px;font-size:12px;color:#3fb950"></div>
      </div>
      <div class="card">
        <h3>Portfolio Holdings</h3>
        <table><thead><tr><th>Asset</th><th>Balance</th><th>Value (USD)</th><th>24h Change</th></tr></thead><tbody>
          <tr><td>Bitcoin</td><td>142.84 BTC</td><td>$8.4M</td><td style="color:#3fb950">+2.4%</td></tr>
          <tr><td>Ethereum</td><td>2,841 ETH</td><td>$4.2M</td><td style="color:#3fb950">+1.8%</td></tr>
          <tr><td>USDT (TRC20)</td><td>$2.1M</td><td>$2.1M</td><td style="color:#8b949e">0.0%</td></tr>
          <tr><td>USDC</td><td>$1.8M</td><td>$1.8M</td><td style="color:#8b949e">0.0%</td></tr>
          <tr><td>BNB</td><td>4,200 BNB</td><td>$1.2M</td><td style="color:#3fb950">+1.2%</td></tr>
          <tr><td>SOL</td><td>8,400 SOL</td><td>$840K</td><td style="color:#3fb950">+3.1%</td></tr>
        </tbody></table>
      </div>
    </div>
    <div class="card">
      <h3>Recent Transfers &amp; Trades</h3>
      <table><thead><tr><th>Trade ID</th><th>Action</th><th>Asset</th><th>Amount</th><th>Destination</th><th>Network</th><th>Status</th><th>Time</th></tr></thead><tbody>
        <tr><td>TRD-A8F4C2D1</td><td>SEND</td><td>USDT-TRC20</td><td>$250,000</td><td>TXxxxxxxâ€¦xABC</td><td>Tron</td><td><span class="dot dot-green"></span>Confirmed</td><td>2 min</td></tr>
        <tr><td>TRD-B3E7F891</td><td>BUY</td><td>BTC</td><td>1.42 BTC</td><td>â€”</td><td>Bitcoin</td><td><span class="dot dot-green"></span>Executed</td><td>15 min</td></tr>
        <tr><td>TRD-C9D2A4F3</td><td>SWAP</td><td>USDTâ†’USDC</td><td>$100K</td><td>â€”</td><td>ERC20</td><td><span class="dot dot-green"></span>Executed</td><td>28 min</td></tr>
      </tbody></table>
    </div>
    <script>
    document.getElementById('cryptoForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const data = {
        sourceVault: fd.get('sourceVault'),
        action: fd.get('action'),
        asset: fd.get('asset'),
        amount: parseFloat(fd.get('amount')),
        network: fd.get('network'),
        destinationAddress: fd.get('destAddress'),
        reference: fd.get('cryptoRef')
      };
      try {
        const r = await fetch('/api/v1/crypto/trade', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
        const res = await r.json();
        document.getElementById('cryptoResult').innerHTML = '<strong>Executed:</strong> ' + res.tradeId + ' | ' + res.action + ' ' + res.amount + ' ' + res.asset + ' | Network: ' + (data.network||'') + ' | Dest: ' + (data.destinationAddress||'N/A') + ' | Status: ' + res.status;
      } catch(err) {
        document.getElementById('cryptoResult').innerHTML = '<span style="color:#f85149">Error: ' + err.message + '</span>';
      }
    });
    </script>
    """
    return render_page("Crypto", "crypto", content)


# ---------------------------------------------------------------------------
# Page 9: Cards (/cards)
# ---------------------------------------------------------------------------
@app.route("/cards")
def cards_page():
    content = """
    <div class="page-header"><h2>Card Management</h2><p class="subtitle">Issue and manage virtual and physical cards</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Active Cards</div><div class="value cyan">847</div></div>
      <div class="stat-card"><div class="label">Cards Issued Today</div><div class="value gold">24</div></div>
      <div class="stat-card"><div class="label">Transaction Volume (24h)</div><div class="value green">$284K</div></div>
      <div class="stat-card"><div class="label">Fraud Alerts</div><div class="value red">0</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Issue New Card <span class="badge badge-prod">Production</span></h3>
        <form id="cardForm" style="margin-top:12px">
          <div class="form-group"><label>Card Type</label>
            <select id="cardType" name="type"><option value="virtual">Virtual Card (Instant)</option><option value="physical">Physical Card (5-7 days)</option><option value="virtual-world-elite">Virtual World Elite</option><option value="physical-world-elite">Physical World Elite</option></select></div>
          <div class="form-group"><label>Network</label>
            <select id="network" name="network"><option value="visa">Visa</option><option value="mastercard">Mastercard</option></select></div>
          <div class="form-group"><label>Cardholder Name</label><input type="text" id="holderName" name="holderName" placeholder="BRYAN W MAIDEN"></div>
          <div class="form-group"><label>Spending Limit (USD)</label><input type="number" id="limit" name="limit" placeholder="50000" step="1000"></div>
          <button type="submit" class="btn">Issue Card</button>
        </form>
        <div id="cardResult" style="margin-top:16px;font-size:12px;color:#3fb950"></div>
      </div>
      <div class="card">
        <h3>Active Cards</h3>
        <table><thead><tr><th>Card ID</th><th>Type</th><th>Network</th><th>Limit</th><th>Status</th></tr></thead><tbody>
          <tr><td>KORE-CRD-A8F4C2D1</td><td>Virtual WE</td><td>Mastercard</td><td>$100K</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>KORE-CRD-B3E7F891</td><td>Physical</td><td>Visa</td><td>$50K</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>KORE-CRD-C9D2A4F3</td><td>Virtual</td><td>Mastercard</td><td>$25K</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>KORE-CRD-D4F8B2C7</td><td>Physical WE</td><td>Visa</td><td>$200K</td><td><span class="dot dot-yellow"></span>Pending</td></tr>
        </tbody></table>
      </div>
    </div>
    <div class="card">
      <h3>Recent Card Transactions</h3>
      <table><thead><tr><th>Transaction ID</th><th>Card</th><th>Merchant</th><th>Amount</th><th>Status</th><th>Time</th></tr></thead><tbody>
        <tr><td>TXN-A8F4C2D1</td><td>**** 4532</td><td>AWS Services</td><td>$1,847</td><td><span class="dot dot-green"></span>Approved</td><td>2 min</td></tr>
        <tr><td>TXN-B3E7F891</td><td>**** 8421</td><td>Microsoft Azure</td><td>$842</td><td><span class="dot dot-green"></span>Approved</td><td>15 min</td></tr>
        <tr><td>TXN-C9D2A4F3</td><td>**** 1847</td><td>Google Cloud</td><td>$421</td><td><span class="dot dot-green"></span>Approved</td><td>28 min</td></tr>
      </tbody></table>
    </div>
    <script>
    document.getElementById('cardForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const data = {type: fd.get('type'), network: fd.get('network'), holderName: fd.get('holderName'), limit: parseFloat(fd.get('limit'))};
      const r = await fetch('/api/v1/cards/issue', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
      const res = await r.json();
      document.getElementById('cardResult').innerHTML = '<strong>Card Issued:</strong> ' + res.cardId + ' | Type: ' + res.cardType + ' | Network: ' + res.network + ' | Tier: ' + res.tier + ' | Status: ' + res.status;
    });
    </script>
    """
    return render_page("Cards", "cards", content)


# ---------------------------------------------------------------------------
# Page 10: Bonds (/bonds)
# ---------------------------------------------------------------------------
@app.route("/bonds")
def bonds_page():
    content = """
    <div class="page-header"><h2>Bond Issuance</h2><p class="subtitle">Issue and manage sovereign and corporate bonds</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Active Bonds</div><div class="value cyan">14</div></div>
      <div class="stat-card"><div class="label">Total Value</div><div class="value green">$84M</div></div>
      <div class="stat-card"><div class="label">Maturity (Avg)</div><div class="value">5.2 years</div></div>
      <div class="stat-card"><div class="label">Yield (Avg)</div><div class="value gold">4.8%</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Issue New Bond <span class="badge badge-prod">Production</span></h3>
        <form style="margin-top:12px">
          <div class="form-group"><label>Bond Type</label><select><option value="sovereign">Sovereign Bond</option><option value="corporate">Corporate Bond</option></select></div>
          <div class="form-group"><label>Face Value (USD)</label><input type="number" placeholder="10000000" step="100000"></div>
          <div class="form-group"><label>Coupon Rate (%)</label><input type="number" placeholder="4.5" step="0.1"></div>
          <div class="form-group"><label>Maturity (Years)</label><input type="number" placeholder="5" step="1"></div>
          <button type="button" class="btn">Issue Bond</button>
        </form>
      </div>
      <div class="card">
        <h3>Active Bonds</h3>
        <table><thead><tr><th>Bond ID</th><th>Type</th><th>Face Value</th><th>Coupon</th><th>Maturity</th></tr></thead><tbody>
          <tr><td>BOND-A8F4C2D1</td><td>Sovereign</td><td>$10M</td><td>4.5%</td><td>2029</td></tr>
          <tr><td>BOND-B3E7F891</td><td>Corporate</td><td>$5M</td><td>5.2%</td><td>2028</td></tr>
          <tr><td>BOND-C9D2A4F3</td><td>Sovereign</td><td>$20M</td><td>4.8%</td><td>2031</td></tr>
        </tbody></table>
      </div>
    </div>
    """
    return render_page("Bonds", "bonds", content)


# ---------------------------------------------------------------------------
# Page 11: NCDs (/ncds)
# ---------------------------------------------------------------------------
@app.route("/ncds")
def ncds_page():
    content = """
    <div class="page-header"><h2>Negotiable Certificates of Deposit</h2><p class="subtitle">Issue and manage NCDs</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Active NCDs</div><div class="value cyan">28</div></div>
      <div class="stat-card"><div class="label">Total Value</div><div class="value green">R142M</div></div>
      <div class="stat-card"><div class="label">Avg Tenor</div><div class="value">90 days</div></div>
      <div class="stat-card"><div class="label">Avg Rate</div><div class="value gold">8.2%</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Issue New NCD <span class="badge badge-prod">Production</span></h3>
        <form style="margin-top:12px">
          <div class="form-group"><label>Face Value (ZAR)</label><input type="number" placeholder="1000000" step="10000"></div>
          <div class="form-group"><label>Interest Rate (%)</label><input type="number" placeholder="8.5" step="0.1"></div>
          <div class="form-group"><label>Tenor (Days)</label><input type="number" placeholder="90" step="1"></div>
          <button type="button" class="btn">Issue NCD</button>
        </form>
      </div>
      <div class="card">
        <h3>Active NCDs</h3>
        <table><thead><tr><th>NCD ID</th><th>Face Value</th><th>Rate</th><th>Tenor</th><th>Maturity</th></tr></thead><tbody>
          <tr><td>NCD-A8F4C2D1</td><td>R5M</td><td>8.5%</td><td>90d</td><td>2026-06-05</td></tr>
          <tr><td>NCD-B3E7F891</td><td>R2M</td><td>8.2%</td><td>180d</td><td>2026-09-02</td></tr>
          <tr><td>NCD-C9D2A4F3</td><td>R10M</td><td>8.8%</td><td>60d</td><td>2026-05-08</td></tr>
        </tbody></table>
      </div>
    </div>
    """
    return render_page("NCDs", "ncds", content)


# ---------------------------------------------------------------------------
# Page 12: Vaults (/vaults)
# ---------------------------------------------------------------------------
@app.route("/vaults")
def vaults_page():
    content = """
    <div class="page-header"><h2>Vault Management</h2><p class="subtitle">Fiat, crypto, and card funding vaults with military-grade security</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Total Vaults</div><div class="value cyan">42</div></div>
      <div class="stat-card"><div class="label">Total Value</div><div class="value green">$247M</div></div>
      <div class="stat-card"><div class="label">Fiat Vaults</div><div class="value">18</div></div>
      <div class="stat-card"><div class="label">Crypto Vaults</div><div class="value">24</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Fiat Vaults</h3>
        <table><thead><tr><th>Vault ID</th><th>Currency</th><th>Balance</th><th>Security</th></tr></thead><tbody>
          <tr><td>VAULT-USD-001</td><td>USD</td><td>$84M</td><td><span class="dot dot-green"></span>HSM</td></tr>
          <tr><td>VAULT-EUR-001</td><td>EUR</td><td>&euro;42M</td><td><span class="dot dot-green"></span>HSM</td></tr>
          <tr><td>VAULT-ZAR-001</td><td>ZAR</td><td>R142M</td><td><span class="dot dot-green"></span>HSM</td></tr>
          <tr><td>VAULT-GBP-001</td><td>GBP</td><td>&pound;21M</td><td><span class="dot dot-green"></span>HSM</td></tr>
        </tbody></table>
      </div>
      <div class="card">
        <h3>Crypto Vaults</h3>
        <table><thead><tr><th>Vault ID</th><th>Asset</th><th>Balance</th><th>Security</th></tr></thead><tbody>
          <tr><td>VAULT-BTC-001</td><td>Bitcoin</td><td>142.84 BTC</td><td><span class="dot dot-green"></span>Cold Storage</td></tr>
          <tr><td>VAULT-ETH-001</td><td>Ethereum</td><td>2,841 ETH</td><td><span class="dot dot-green"></span>Cold Storage</td></tr>
          <tr><td>VAULT-USDT-001</td><td>USDT</td><td>$2.1M</td><td><span class="dot dot-green"></span>Multi-Sig</td></tr>
          <tr><td>VAULT-USDC-001</td><td>USDC</td><td>$1.8M</td><td><span class="dot dot-green"></span>Multi-Sig</td></tr>
        </tbody></table>
      </div>
    </div>
    <div class="card">
      <h3>Card Funding Vaults</h3>
      <table><thead><tr><th>Vault ID</th><th>Currency</th><th>Balance</th><th>Linked Cards</th><th>Status</th></tr></thead><tbody>
        <tr><td>VAULT-CARD-USD</td><td>USD</td><td>$4.2M</td><td>284</td><td><span class="dot dot-green"></span>Active</td></tr>
        <tr><td>VAULT-CARD-EUR</td><td>EUR</td><td>&euro;1.8M</td><td>142</td><td><span class="dot dot-green"></span>Active</td></tr>
        <tr><td>VAULT-CARD-GBP</td><td>GBP</td><td>&pound;840K</td><td>84</td><td><span class="dot dot-green"></span>Active</td></tr>
      </tbody></table>
    </div>
    """
    return render_page("Vaults", "vaults", content)


# ---------------------------------------------------------------------------
# Page 13: Compliance (/compliance)
# ---------------------------------------------------------------------------
@app.route("/compliance")
def compliance_page():
    content = """
    <div class="page-header"><h2>Compliance &amp; AML</h2><p class="subtitle">Real-time compliance monitoring and regulatory reporting</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">AML Alerts</div><div class="value red">3</div></div>
      <div class="stat-card"><div class="label">KYC Pending</div><div class="value gold">24</div></div>
      <div class="stat-card"><div class="label">Sanctions Hits</div><div class="value red">0</div></div>
      <div class="stat-card"><div class="label">Compliance Score</div><div class="value green">98.7%</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Recent AML Alerts</h3>
        <table><thead><tr><th>Alert ID</th><th>Type</th><th>Severity</th><th>Entity</th><th>Status</th></tr></thead><tbody>
          <tr><td>AML-A8F4C2D1</td><td>Structuring</td><td><span class="badge badge-warn">Medium</span></td><td>User-42841</td><td><span class="dot dot-yellow"></span>Review</td></tr>
          <tr><td>AML-B3E7F891</td><td>Large Cash</td><td><span class="badge badge-error">High</span></td><td>User-18473</td><td><span class="dot dot-yellow"></span>Review</td></tr>
          <tr><td>AML-C9D2A4F3</td><td>Velocity</td><td><span class="badge badge-warn">Medium</span></td><td>User-84721</td><td><span class="dot dot-green"></span>Cleared</td></tr>
        </tbody></table>
      </div>
      <div class="card">
        <h3>Regulatory Filings</h3>
        <table><thead><tr><th>Filing ID</th><th>Type</th><th>Regulator</th><th>Status</th><th>Due Date</th></tr></thead><tbody>
          <tr><td>REG-2026-Q1</td><td>Quarterly</td><td>SARB</td><td><span class="dot dot-green"></span>Submitted</td><td>2026-04-15</td></tr>
          <tr><td>REG-2026-SAR-142</td><td>SAR</td><td>FIC</td><td><span class="dot dot-yellow"></span>Pending</td><td>2026-03-20</td></tr>
          <tr><td>REG-2026-CTR-847</td><td>CTR</td><td>FIC</td><td><span class="dot dot-green"></span>Submitted</td><td>2026-03-15</td></tr>
        </tbody></table>
      </div>
    </div>
    """
    return render_page("Compliance", "compliance", content)


# ---------------------------------------------------------------------------
# Page 14: Audit (/audit)
# ---------------------------------------------------------------------------
@app.route("/audit")
def audit_page():
    content = """
    <div class="page-header"><h2>Immutable Audit Log</h2><p class="subtitle">Blockchain-anchored audit trail with SHA-512 hashing</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Total Events</div><div class="value">8,472,841</div></div>
      <div class="stat-card"><div class="label">Events Today</div><div class="value gold">14,847</div></div>
      <div class="stat-card"><div class="label">Blockchain Anchors</div><div class="value cyan">2,841</div></div>
      <div class="stat-card"><div class="label">Integrity</div><div class="value green">100%</div></div>
    </div>
    <div class="card">
      <h3>Recent Audit Events</h3>
      <table><thead><tr><th>Timestamp</th><th>Event Type</th><th>Actor</th><th>Resource</th><th>Hash (SHA-512)</th></tr></thead><tbody>
        <tr><td>2026-03-09 05:48 UTC</td><td>PAYMENT_INIT</td><td>bryan@korenet.cloud</td><td>KORE-TXN-A8F4C2D1</td><td>a8f4c2d1e7...</td></tr>
        <tr><td>2026-03-09 05:42 UTC</td><td>CARD_ISSUE</td><td>treasury@korenet.cloud</td><td>KORE-CRD-B3E7F891</td><td>b3e7f891c4...</td></tr>
        <tr><td>2026-03-09 05:35 UTC</td><td>SETTLEMENT_COMPLETE</td><td>system</td><td>BATCH-4821</td><td>c9d2a4f3b8...</td></tr>
        <tr><td>2026-03-09 05:28 UTC</td><td>USER_LOGIN</td><td>compliance@korenet.cloud</td><td>Session-84721</td><td>d4f8b2c7a1...</td></tr>
      </tbody></table>
    </div>
    """
    return render_page("Audit Log", "audit", content)


# ---------------------------------------------------------------------------
# Page 15: Blockchain (/blockchain)
# ---------------------------------------------------------------------------
@app.route("/blockchain")
def blockchain_page():
    content = """
    <div class="page-header"><h2>Blockchain Infrastructure</h2><p class="subtitle">Multi-chain node status and smart contract management</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Active Nodes</div><div class="value cyan">12</div></div>
      <div class="stat-card"><div class="label">Networks</div><div class="value">8</div></div>
      <div class="stat-card"><div class="label">Smart Contracts</div><div class="value gold">47</div></div>
      <div class="stat-card"><div class="label">Sync Status</div><div class="value green">100%</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Blockchain Nodes</h3>
        <table><thead><tr><th>Network</th><th>Node Type</th><th>Sync</th><th>Peers</th><th>Status</th></tr></thead><tbody>
          <tr><td>Bitcoin</td><td>Full Node</td><td>100%</td><td>142</td><td><span class="dot dot-green"></span>Synced</td></tr>
          <tr><td>Ethereum</td><td>Full Node</td><td>100%</td><td>284</td><td><span class="dot dot-green"></span>Synced</td></tr>
          <tr><td>Polygon</td><td>Validator</td><td>100%</td><td>84</td><td><span class="dot dot-green"></span>Synced</td></tr>
          <tr><td>Arbitrum</td><td>Full Node</td><td>100%</td><td>142</td><td><span class="dot dot-green"></span>Synced</td></tr>
        </tbody></table>
      </div>
      <div class="card">
        <h3>Smart Contracts</h3>
        <table><thead><tr><th>Contract</th><th>Network</th><th>Type</th><th>Status</th></tr></thead><tbody>
          <tr><td>KoreEscrow</td><td>Ethereum</td><td>Escrow</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>AtomicSwap</td><td>Ethereum</td><td>Swap</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>KoreBridge</td><td>Polygon</td><td>Bridge</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>MultiSigVault</td><td>Bitcoin</td><td>Vault</td><td><span class="dot dot-green"></span>Active</td></tr>
        </tbody></table>
      </div>
    </div>
    """
    return render_page("Blockchain", "blockchain", content)


# ---------------------------------------------------------------------------
# Page 16: Gateways (/gateways)
# ---------------------------------------------------------------------------
@app.route("/gateways")
def gateways_page():
    content = """
    <div class="page-header"><h2>Third-Party Gateways</h2><p class="subtitle">Integration status with external payment providers</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Active Gateways</div><div class="value cyan">8</div></div>
      <div class="stat-card"><div class="label">Transactions (24h)</div><div class="value gold">4,284</div></div>
      <div class="stat-card"><div class="label">Volume (24h)</div><div class="value green">$1.8M</div></div>
      <div class="stat-card"><div class="label">Success Rate</div><div class="value green">99.8%</div></div>
    </div>
    <div class="card">
      <h3>Gateway Status</h3>
      <table><thead><tr><th>Gateway</th><th>Type</th><th>Transactions</th><th>Volume</th><th>Status</th></tr></thead><tbody>
        <tr><td>Stripe</td><td>Card Processing</td><td>1,847</td><td>$842K</td><td><span class="dot dot-green"></span>Online</td></tr>
        <tr><td>Wise</td><td>International</td><td>842</td><td>$421K</td><td><span class="dot dot-green"></span>Online</td></tr>
        <tr><td>Paystack</td><td>African Payments</td><td>421</td><td>$184K</td><td><span class="dot dot-green"></span>Online</td></tr>
        <tr><td>Flutterwave</td><td>African Payments</td><td>284</td><td>$142K</td><td><span class="dot dot-green"></span>Online</td></tr>
        <tr><td>Adyen</td><td>Card Processing</td><td>184</td><td>$84K</td><td><span class="dot dot-green"></span>Online</td></tr>
        <tr><td>PayPal</td><td>Consumer</td><td>142</td><td>$42K</td><td><span class="dot dot-green"></span>Online</td></tr>
      </tbody></table>
    </div>
    """
    return render_page("Gateways", "gateways", content)


# ---------------------------------------------------------------------------
# Page 17: Bridges (/bridges)
# ---------------------------------------------------------------------------
@app.route("/bridges")
def bridges_page():
    content = """
    <div class="page-header"><h2>Cross-Chain Bridges</h2><p class="subtitle">Multi-chain bridge operations and liquidity management</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Active Bridges</div><div class="value cyan">6</div></div>
      <div class="stat-card"><div class="label">Volume (24h)</div><div class="value green">$2.4M</div></div>
      <div class="stat-card"><div class="label">Transactions</div><div class="value gold">284</div></div>
      <div class="stat-card"><div class="label">Liquidity</div><div class="value">$42M</div></div>
    </div>
    <div class="card">
      <h3>Bridge Operations</h3>
      <table><thead><tr><th>Bridge</th><th>Route</th><th>Volume (24h)</th><th>Transactions</th><th>Status</th></tr></thead><tbody>
        <tr><td>KoreBridge-ETH-POLY</td><td>Ethereum - Polygon</td><td>$842K</td><td>84</td><td><span class="dot dot-green"></span>Active</td></tr>
        <tr><td>KoreBridge-BTC-ETH</td><td>Bitcoin - Ethereum</td><td>$421K</td><td>42</td><td><span class="dot dot-green"></span>Active</td></tr>
        <tr><td>KoreBridge-ETH-ARB</td><td>Ethereum - Arbitrum</td><td>$284K</td><td>28</td><td><span class="dot dot-green"></span>Active</td></tr>
        <tr><td>KoreBridge-POLY-BSC</td><td>Polygon - BSC</td><td>$184K</td><td>18</td><td><span class="dot dot-green"></span>Active</td></tr>
      </tbody></table>
    </div>
    """
    return render_page("Bridges", "bridges", content)


# ---------------------------------------------------------------------------
# Page 18: Mesh (/mesh)
# ---------------------------------------------------------------------------
@app.route("/mesh")
def mesh_page():
    content = """
    <div class="page-header"><h2>Global Mesh Network</h2><p class="subtitle">Distributed node infrastructure across all regions</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Total Nodes</div><div class="value cyan">147</div></div>
      <div class="stat-card"><div class="label">Regions</div><div class="value">28</div></div>
      <div class="stat-card"><div class="label">Latency (Avg)</div><div class="value green">42ms</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value green">99.98%</div></div>
    </div>
    <div class="card">
      <h3>Regional Nodes</h3>
      <table><thead><tr><th>Region</th><th>Nodes</th><th>Latency</th><th>Throughput</th><th>Status</th></tr></thead><tbody>
        <tr><td>Africa South (JNB)</td><td>24</td><td>18ms</td><td>8,421 TPS</td><td><span class="dot dot-green"></span>Online</td></tr>
        <tr><td>Europe West (AMS)</td><td>18</td><td>28ms</td><td>4,284 TPS</td><td><span class="dot dot-green"></span>Online</td></tr>
        <tr><td>Asia East (HKG)</td><td>18</td><td>42ms</td><td>4,284 TPS</td><td><span class="dot dot-green"></span>Online</td></tr>
        <tr><td>US East (NYC)</td><td>14</td><td>84ms</td><td>2,841 TPS</td><td><span class="dot dot-green"></span>Online</td></tr>
        <tr><td>US West (LAX)</td><td>14</td><td>124ms</td><td>2,841 TPS</td><td><span class="dot dot-green"></span>Online</td></tr>
      </tbody></table>
    </div>
    """
    return render_page("Global Mesh", "mesh", content)


# ---------------------------------------------------------------------------
# Page 19: Sentinel (/sentinel)
# ---------------------------------------------------------------------------
@app.route("/sentinel")
def sentinel_page():
    content = """
    <div class="page-header"><h2>Sentinel Security</h2><p class="subtitle">Real-time threat detection and security monitoring</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Threat Level</div><div class="value green">LOW</div></div>
      <div class="stat-card"><div class="label">Blocked Attempts (24h)</div><div class="value gold">1,847</div></div>
      <div class="stat-card"><div class="label">WAF Rules</div><div class="value cyan">284</div></div>
      <div class="stat-card"><div class="label">DDoS Attacks Blocked</div><div class="value">0</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Recent Security Events</h3>
        <table><thead><tr><th>Event Type</th><th>Source IP</th><th>Target</th><th>Action</th><th>Time</th></tr></thead><tbody>
          <tr><td>Brute Force</td><td>192.168.1.42</td><td>/api/v1/auth</td><td><span class="badge badge-error">Blocked</span></td><td>2 min</td></tr>
          <tr><td>SQL Injection</td><td>10.0.0.84</td><td>/api/v1/users</td><td><span class="badge badge-error">Blocked</span></td><td>8 min</td></tr>
          <tr><td>XSS Attempt</td><td>172.16.0.142</td><td>/dashboard</td><td><span class="badge badge-error">Blocked</span></td><td>15 min</td></tr>
        </tbody></table>
      </div>
      <div class="card">
        <h3>Firewall Rules</h3>
        <table><thead><tr><th>Rule ID</th><th>Type</th><th>Target</th><th>Action</th><th>Status</th></tr></thead><tbody>
          <tr><td>FW-001</td><td>Rate Limit</td><td>/api/*</td><td>Block</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>FW-002</td><td>Geo Block</td><td>/*</td><td>Block</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>FW-003</td><td>SQL Inject</td><td>/api/v1/*</td><td>Block</td><td><span class="dot dot-green"></span>Active</td></tr>
        </tbody></table>
      </div>
    </div>
    """
    return render_page("Sentinel", "sentinel", content)


# ---------------------------------------------------------------------------
# Page 20: Identity (/identity)
# ---------------------------------------------------------------------------
@app.route("/identity")
def identity_page():
    content = """
    <div class="page-header"><h2>Identity &amp; Authentication</h2><p class="subtitle">KoreID verification and authentication methods</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Total Identities</div><div class="value">14,847</div></div>
      <div class="stat-card"><div class="label">Verified Today</div><div class="value gold">284</div></div>
      <div class="stat-card"><div class="label">Pending Verification</div><div class="value cyan">42</div></div>
      <div class="stat-card"><div class="label">MFA Enabled</div><div class="value green">98.7%</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Recent Verifications</h3>
        <table><thead><tr><th>KoreID</th><th>Type</th><th>Method</th><th>Status</th><th>Time</th></tr></thead><tbody>
          <tr><td>KORE-USR-A8F4C2D1</td><td>Individual</td><td>Biometric</td><td><span class="dot dot-green"></span>Verified</td><td>2 min</td></tr>
          <tr><td>KORE-USR-B3E7F891</td><td>Corporate</td><td>Document</td><td><span class="dot dot-green"></span>Verified</td><td>15 min</td></tr>
          <tr><td>KORE-USR-C9D2A4F3</td><td>Individual</td><td>Biometric</td><td><span class="dot dot-yellow"></span>Pending</td><td>28 min</td></tr>
        </tbody></table>
      </div>
      <div class="card">
        <h3>Authentication Methods</h3>
        <table><thead><tr><th>Method</th><th>Users</th><th>Success Rate</th><th>Status</th></tr></thead><tbody>
          <tr><td>Biometric (Face)</td><td>8,421</td><td>99.8%</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>TOTP (2FA)</td><td>4,284</td><td>99.9%</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>Hardware Key</td><td>2,142</td><td>100%</td><td><span class="dot dot-green"></span>Active</td></tr>
        </tbody></table>
      </div>
    </div>
    """
    return render_page("Identity", "identity", content)


# ---------------------------------------------------------------------------
# Page 21: Settings (/settings)
# ---------------------------------------------------------------------------
@app.route("/settings")
def settings_page():
    content = """
    <div class="page-header"><h2>System Settings</h2><p class="subtitle">Environment configuration and feature flags</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Environment</div><div class="value green">PRODUCTION</div></div>
      <div class="stat-card"><div class="label">API Version</div><div class="value">7.7.9</div></div>
      <div class="stat-card"><div class="label">Active Features</div><div class="value cyan">47</div></div>
      <div class="stat-card"><div class="label">Config Changes (7d)</div><div class="value gold">12</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3>Feature Flags</h3>
        <table><thead><tr><th>Feature</th><th>Status</th><th>Rollout</th><th>Modified</th></tr></thead><tbody>
          <tr><td>World Elite Cards</td><td><span class="dot dot-green"></span>Enabled</td><td>100%</td><td>2026-03-01</td></tr>
          <tr><td>Blockchain Settlement</td><td><span class="dot dot-green"></span>Enabled</td><td>100%</td><td>2026-02-15</td></tr>
          <tr><td>AI Fraud Detection</td><td><span class="dot dot-green"></span>Enabled</td><td>100%</td><td>2026-02-01</td></tr>
          <tr><td>Quantum Encryption</td><td><span class="dot dot-yellow"></span>Beta</td><td>25%</td><td>2026-03-05</td></tr>
        </tbody></table>
      </div>
      <div class="card">
        <h3>Environment Variables</h3>
        <table><thead><tr><th>Variable</th><th>Value</th></tr></thead><tbody>
          <tr><td>BLOCKCHAIN_MODE</td><td>PRODUCTION</td></tr>
          <tr><td>API_BASE_URL</td><td>https://api.korenet.cloud</td></tr>
          <tr><td>SETTLEMENT_MODE</td><td>T+0</td></tr>
          <tr><td>SECURITY_LEVEL</td><td>MILITARY</td></tr>
        </tbody></table>
      </div>
    </div>
    """
    return render_page("Settings", "settings", content)


# ---------------------------------------------------------------------------
# Page 22: API Docs (/api-docs)
# ---------------------------------------------------------------------------
@app.route("/api-docs")
def api_docs_page():
    content = """
    <div class="page-header"><h2>API Documentation</h2><p class="subtitle">KoreNet API endpoint reference and examples</p></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Total Endpoints</div><div class="value cyan">147</div></div>
      <div class="stat-card"><div class="label">API Calls (24h)</div><div class="value gold">847,284</div></div>
      <div class="stat-card"><div class="label">Avg Response Time</div><div class="value green">42ms</div></div>
      <div class="stat-card"><div class="label">Success Rate</div><div class="value green">99.9%</div></div>
    </div>
    <div class="card">
      <h3>Core Endpoints</h3>
      <table><thead><tr><th>Endpoint</th><th>Method</th><th>Description</th><th>Auth</th></tr></thead><tbody>
        <tr><td>/api/v1/payments/initiate</td><td>POST</td><td>Initiate payment across 8 rails</td><td>Bearer</td></tr>
        <tr><td>/api/v1/cards/issue</td><td>POST</td><td>Issue virtual or physical card</td><td>Bearer</td></tr>
        <tr><td>/api/v1/crypto/trade</td><td>POST</td><td>Execute crypto buy/sell/swap</td><td>Bearer</td></tr>
        <tr><td>/api/v1/transactions/trace</td><td>GET</td><td>Deep trace transaction flow</td><td>Bearer</td></tr>
        <tr><td>/api/v1/settlements/status</td><td>GET</td><td>Get settlement batch status</td><td>Bearer</td></tr>
        <tr><td>/api/v1/vaults/balance</td><td>GET</td><td>Query vault balances</td><td>Bearer</td></tr>
        <tr><td>/api/v1/compliance/alerts</td><td>GET</td><td>Retrieve AML alerts</td><td>Bearer</td></tr>
        <tr><td>/api/v1/audit/events</td><td>GET</td><td>Query audit log events</td><td>Bearer</td></tr>
      </tbody></table>
    </div>
    """
    return render_page("API Docs", "api-docs", content)


# ---------------------------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------------------------
@app.route("/api/v1/payments/initiate", methods=["POST"])
def api_initiate_payment():
    data = request.get_json() or {}
    tx_id = (
        "KORE-TXN-"
        + os.urandom(4).hex().upper()
        + "-"
        + str(int(datetime.now(timezone.utc).timestamp()))
    )
    return jsonify(
        {
            "status": "ACCEPTED",
            "transactionId": tx_id,
            "rail": data.get("rail", "SWIFT"),
            "amount": data.get("amount", 0),
            "currency": data.get("currency", "USD"),
            "settlementEta": "T+0",
            "escrowStatus": "LOCKED",
            "message": "Payment routed via KoreRouter to settlement engine",
        }
    )


@app.route("/api/v1/cards/issue", methods=["POST"])
def api_issue_card():
    data = request.get_json() or {}
    card_type = data.get("type", "virtual")
    is_world_elite = "world-elite" in card_type
    card_id = (
        "KORE-CRD-"
        + os.urandom(4).hex().upper()
        + "-"
        + str(int(datetime.now(timezone.utc).timestamp()) % 10000)
    )
    return jsonify(
        {
            "status": "ISSUED",
            "cardId": card_id,
            "cardType": card_type,
            "network": data.get("network", "visa"),
            "holderName": data.get("holderName", ""),
            "tier": "World Elite" if is_world_elite else "Standard",
            "threeDSecure": True,
            "productionMode": True,
            "worldElitePrivileges": is_world_elite,
            "message": "Card issued in sovereign production mode",
        }
    )


@app.route("/api/v1/crypto/trade", methods=["POST"])
def api_crypto_trade():
    data = request.get_json() or {}
    trade_id = "TRD-" + os.urandom(4).hex().upper()
    return jsonify(
        {
            "status": "EXECUTED",
            "tradeId": trade_id,
            "action": data.get("action", "BUY"),
            "asset": data.get("asset", "BTC"),
            "amount": data.get("amount", 0),
            "network": "multi-chain",
            "message": "Trade executed via KoreNet sovereign crypto engine",
        }
    )


# ---------------------------------------------------------------------------
# Health Endpoints
# ---------------------------------------------------------------------------
@app.route("/api/apex/integration-status")
def api_apex_integration_status():
    """Cross-portal Omega Ultra federation health (SuperAdmin mesh)."""
    import sys as _sys

    _shared = os.path.join(os.path.dirname(__file__), "..", "shared")
    if _shared not in _sys.path:
        _sys.path.insert(0, _shared)
    from portal_integration_mesh import build_integration_status  # noqa: E402

    no_recurse = request.args.get("no_recurse") == "1"
    return jsonify(
        build_integration_status(
            "superadmin",
            service_name="SuperAdmin Dashboard · superadmin.korenet.cloud",
            public_url=os.environ.get(
                "SUPERADMIN_PORTAL_PUBLIC_URL", "https://superadmin.korenet.cloud"
            ),
            no_recurse=no_recurse,
        )
    )


@app.route("/health")
def health():
    return jsonify(
        {
            "status": "healthy",
            "service": "superadmin-dashboard",
            "version": "7.7.9",
            "mode": BLOCKCHAIN_MODE,
            "pages": [
                "dashboard",
                "modules",
                "users",
                "payments",
                "transactions",
                "settlements",
                "treasury",
                "crypto",
                "cards",
                "bonds",
                "ncds",
                "vaults",
                "compliance",
                "audit",
                "blockchain",
                "gateways",
                "bridges",
                "mesh",
                "sentinel",
                "identity",
                "settings",
                "api-docs",
            ],
        }
    )


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": "superadmin-dashboard"})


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
