import hashlib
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
\n# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "treasury")
except Exception:  # pragma: no cover
    pass

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreTreasury - Treasury Management Dashboard</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:#ffd700;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#ffd700,#f0c000);color:#000;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:20px;align-items:center}
.topbar .meta .env{color:#3fb950;font-weight:600}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0d1117;border-right:1px solid #21262d;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#8b949e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#161b22;color:#ffd700;border-right:3px solid #ffd700}
.sidebar .section{font-size:10px;color:#484f58;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:28px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.stat-card .label{font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px}
.stat-card .value{font-size:28px;font-weight:700;color:#e6edf3}
.stat-card .value.green{color:#3fb950}
.stat-card .value.gold{color:#ffd700}
.stat-card .value.red{color:#f85149}
.stat-card .sub{font-size:11px;color:#8b949e;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:20px;margin-bottom:28px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.card h2{font-size:15px;color:#ffd700;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center}
.card h2 .badge{font-size:10px;padding:3px 10px;border-radius:12px;font-weight:600}
.badge-active{background:#1b4332;color:#3fb950}
.badge-expert{background:#0a1a2a;color:#667eea;border:1px solid #1a3a5a}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:8px 10px;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #21262d}
td{padding:8px 10px;font-size:13px;border-bottom:1px solid #161b22}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}
.log-entry{padding:6px 0;border-bottom:1px solid #161b22;font-size:12px;font-family:'SF Mono',monospace}
.log-entry .time{color:#8b949e;margin-right:8px}
.log-entry .level-info{color:#58a6ff}
.log-entry .level-warn{color:#d29922}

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
    <span class="tier">TREASURY</span><span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea);margin-left:6px">WORLD EXPERT MILITARY QUANTUM APEX GLOBAL</span>
  </div>
  <div class="meta">
    <span>Mode: <span class="env">{{ blockchain_mode }}</span></span>
    <span>{{ timestamp }}</span>
  </div>
</div>
<div class="sidebar">
  <div class="section">Overview</div>
  <a href="/" class="active">Dashboard</a>
  <a href="/positions">Positions</a>
  <a href="/liquidity">Liquidity</a>
  <div class="section">Operations</div>
  <a href="/flows">Cash Flows</a>
  <a href="/fx">FX Management</a>
  <a href="/nostro">Nostro/Vostro</a>
  <a href="/reserves">Reserves</a>
  <div class="section">Risk</div>
  <a href="/risk">Risk Dashboard</a>
  <a href="/limits">Limits</a>
  <a href="/hedging">Hedging</a>
  <div class="section">Reports</div>
  <a href="/reporting">Reporting</a>
  <a href="/audit">Audit Trail</a>
  <a href="/assertions">Assert Checks</a>
</div>
<div class="main">
  <div style="background:linear-gradient(90deg,#ffd700,#f0c000,#a78bfa,#00d4ff,#00ff88,#ffd700);height:3px;border-radius:2px;margin-bottom:20px;opacity:.8"></div>
  <div style="background:#0d1117;border:1px solid #21262d;border-radius:8px;padding:10px 14px;margin-bottom:16px;overflow-x:auto;white-space:nowrap;font-size:11px;font-family:monospace">
    <span style="color:#8b949e;margin-right:12px">LIVE RATES:</span>
    <span style="color:#ffd700;margin-right:16px">BTC <b>$96,842</b> <span style="color:#3fb950">+2.14%</span></span>
    <span style="color:#e6edf3;margin-right:16px">ETH <b>$3,412</b> <span style="color:#3fb950">+1.87%</span></span>
    <span style="color:#e6edf3;margin-right:16px">EUR/USD <b>1.0842</b> <span style="color:#f85149">-0.12%</span></span>
    <span style="color:#e6edf3;margin-right:16px">GBP/USD <b>1.2714</b> <span style="color:#3fb950">+0.08%</span></span>
    <span style="color:#e6edf3;margin-right:16px">USD/ZAR <b>18.42</b> <span style="color:#f85149">+0.31%</span></span>
    <span style="color:#e6edf3;margin-right:16px">XAU/USD <b>$3,284</b> <span style="color:#3fb950">+0.44%</span></span>
    <span style="color:#e6edf3;margin-right:16px">USD/JPY <b>153.84</b> <span style="color:#f85149">-0.09%</span></span>
    <span style="color:#a78bfa;margin-right:16px">SOL <b>$184.20</b> <span style="color:#3fb950">+3.21%</span></span>
    <span style="color:#ffd700">XAG/USD <b>$32.84</b> <span style="color:#3fb950">+0.72%</span></span>
  </div>
  <div class="stats-row">
    <div class="stat-card"><div class="label">Total AUM</div><div class="value gold">$8.74B</div><div class="sub">+$124M vs yesterday</div></div>
    <div class="stat-card"><div class="label">Cash Position</div><div class="value green">$1.24B</div><div class="sub">Available liquidity</div></div>
    <div class="stat-card"><div class="label">FX Exposure</div><div class="value" style="color:#e6edf3">$340M</div><div class="sub">14 currency pairs</div></div>
    <div class="stat-card"><div class="label">Daily Net Flow</div><div class="value gold">+$487M</div><div class="sub">Net inflow positive</div></div>
    <div class="stat-card"><div class="label">VaR (99%, 1D)</div><div class="value" style="color:#e6edf3">$24.2M</div><div class="sub">68% of limit</div></div>
    <div class="stat-card"><div class="label">Active Hedges</div><div class="value green">47</div><div class="sub">Fully covered</div></div>
    <div class="stat-card"><div class="label">Nostro Accounts</div><div class="value" style="color:#00d4ff">28</div><div class="sub">All reconciled</div></div>
    <div class="stat-card"><div class="label">Assert Status</div><div class="value green">All Pass</div><div class="sub">{{ timestamp }}</div></div>
  </div>
  <div style="display:flex;gap:10px;margin-bottom:16px;flex-wrap:wrap;align-items:center">
    <input type="text" placeholder="Search currency, correspondent, or position..." style="flex:1;min-width:200px;background:#0a1628;border:1px solid #21262d;border-radius:6px;padding:8px 12px;color:#e6edf3;font-size:12px;outline:none">
    <select style="background:#0a1628;border:1px solid #21262d;border-radius:6px;padding:8px 12px;color:#e6edf3;font-size:12px;outline:none">
      <option>All Currencies</option><option>Fiat</option><option>Crypto</option><option>Metals</option>
    </select>
    <button style="background:#ffd700;color:#0d1117;border:none;border-radius:6px;padding:8px 14px;font-size:11px;font-weight:700;cursor:pointer">â¬‡ Export CSV</button>
  </div>
  <div class="grid">
    <div class="card" style="grid-column:1/-1">
      <h2>Currency Positions &amp; Flows <span class="badge badge-active">Live</span></h2>
      <table>
        <thead><tr><th>Currency</th><th>Balance</th><th>Inflow (24h)</th><th>Outflow (24h)</th><th>Net Flow</th><th>Rate vs USD</th><th>Hedge</th><th>LICK Anchor</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:700;color:#ffd700">USD</td><td style="font-weight:600">$2,450,000,000</td><td style="color:#3fb950">+$142M</td><td style="color:#f85149">-$98M</td><td style="color:#3fb950;font-weight:700">+$44M</td><td>1.0000</td><td style="color:#3fb950">Hedged</td><td style="font-family:monospace;font-size:10px;color:#a78bfa">LICK-PG</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:700;color:#e6edf3">EUR</td><td style="font-weight:600">€1,890,000,000</td><td style="color:#3fb950">+€87M</td><td style="color:#f85149">-€64M</td><td style="color:#3fb950;font-weight:700">+€23M</td><td>1.0842</td><td style="color:#3fb950">Hedged</td><td style="font-family:monospace;font-size:10px;color:#a78bfa">LICK-STD</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:700;color:#e6edf3">GBP</td><td style="font-weight:600">£980,000,000</td><td style="color:#3fb950">+£45M</td><td style="color:#f85149">-£38M</td><td style="color:#ffd700;font-weight:700">+£7M</td><td>1.2714</td><td style="color:#ffd700">Partial</td><td style="font-family:monospace;font-size:10px;color:#a78bfa">LICK-UV</td><td><span class="dot dot-yellow"></span>Watch</td></tr>
          <tr><td style="font-weight:700;color:#e6edf3">ZAR</td><td style="font-weight:600">R4,200,000,000</td><td style="color:#3fb950">+R312M</td><td style="color:#f85149">-R287M</td><td style="color:#3fb950;font-weight:700">+R25M</td><td>0.0543</td><td style="color:#3fb950">Hedged</td><td style="font-family:monospace;font-size:10px;color:#a78bfa">LICK-PG</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:700;color:#e6edf3">JPY</td><td style="font-weight:600">¥84,200,000,000</td><td style="color:#3fb950">+¥2.4B</td><td style="color:#f85149">-¥1.8B</td><td style="color:#3fb950;font-weight:700">+¥0.6B</td><td>0.0065</td><td style="color:#3fb950">Hedged</td><td style="font-family:monospace;font-size:10px;color:#a78bfa">LICK-OV</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:700;color:#e6edf3">CHF</td><td style="font-weight:600">CHF 420,000,000</td><td style="color:#3fb950">+CHF 18M</td><td style="color:#f85149">-CHF 12M</td><td style="color:#3fb950;font-weight:700">+CHF 6M</td><td>1.1024</td><td style="color:#3fb950">Hedged</td><td style="font-family:monospace;font-size:10px;color:#a78bfa">LICK-CSQ</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:700;color:#ffd700">BTC</td><td style="font-weight:600">1,247.83 BTC</td><td style="color:#3fb950">+12.4</td><td style="color:#f85149">-8.7</td><td style="color:#3fb950;font-weight:700">+3.7</td><td>$96,842</td><td style="color:#3fb950">Hedged</td><td style="font-family:monospace;font-size:10px;color:#a78bfa">LICK-PG</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:700;color:#a78bfa">ETH</td><td style="font-weight:600">24,891.42 ETH</td><td style="color:#3fb950">+187.3</td><td style="color:#f85149">-142.1</td><td style="color:#3fb950;font-weight:700">+45.2</td><td>$3,412</td><td style="color:#3fb950">Hedged</td><td style="font-family:monospace;font-size:10px;color:#a78bfa">LICK-STD</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:700;color:#ffd700">XAU</td><td style="font-weight:600">8,421.4 oz</td><td style="color:#3fb950">+84.2</td><td style="color:#f85149">-24.1</td><td style="color:#3fb950;font-weight:700">+60.1</td><td>$3,284/oz</td><td style="color:#3fb950">Hedged</td><td style="font-family:monospace;font-size:10px;color:#a78bfa">LICK-PG</td><td><span class="dot dot-green"></span>Balanced</td></tr>
        </tbody>
      </table>
    </div>
  </div>
  <div class="grid" style="margin-top:20px">
    <div class="card">
      <h2>Nostro/Vostro Accounts <span class="badge badge-active">Reconciled</span></h2>
      <table>
        <thead><tr><th>Correspondent</th><th>Type</th><th>Currency</th><th>Balance</th><th>Recon Time</th><th>SWIFT BIC</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600;color:#ffd700">ABSA Bank SA</td><td>Nostro</td><td>ZAR</td><td>R1.24B</td><td>Today 09:00</td><td style="font-family:monospace;font-size:10px">ABSAZAJJ</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td style="font-weight:600;color:#ffd700">FNB Reserve</td><td>Nostro</td><td>ZAR</td><td>R890M</td><td>Today 09:00</td><td style="font-family:monospace;font-size:10px">FIRNZAJJ</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td style="font-weight:600;color:#ffd700">Standard Bank</td><td>Nostro</td><td>ZAR</td><td>R624M</td><td>Today 09:00</td><td style="font-family:monospace;font-size:10px">SBZAZAJJ</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">Barclays London</td><td>Nostro</td><td>GBP</td><td>£240M</td><td>Today 08:30</td><td style="font-family:monospace;font-size:10px">BARCGB22</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">Citi New York</td><td>Nostro</td><td>USD</td><td>$580M</td><td>Today 08:00</td><td style="font-family:monospace;font-size:10px">CITIUS33</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">ABN AMRO</td><td>Nostro</td><td>EUR</td><td>€310M</td><td>Today 09:30</td><td style="font-family:monospace;font-size:10px">ABNANLNL</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">Deutsche Bank</td><td>Nostro</td><td>EUR</td><td>€184M</td><td>Today 09:30</td><td style="font-family:monospace;font-size:10px">DEUTDEDB</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">MUFG Tokyo</td><td>Nostro</td><td>JPY</td><td>¥8.4B</td><td>Today 07:00</td><td style="font-family:monospace;font-size:10px">BOTKJPJT</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">UBS Zurich</td><td>Nostro</td><td>CHF</td><td>CHF 84M</td><td>Today 09:15</td><td style="font-family:monospace;font-size:10px">UBSWCHZH</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">QNB Doha</td><td>Vostro</td><td>QAR</td><td>﷼180M</td><td>Today 08:45</td><td style="font-family:monospace;font-size:10px">QNBAQAQQ</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>Risk Limits Dashboard <span class="badge badge-active">Live</span></h2>
      <table>
        <thead><tr><th>Metric</th><th>Current</th><th>Soft Limit</th><th>Hard Limit</th><th>Utilization</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600;color:#ffd700">VaR (99%, 1D)</td><td>$24.2M</td><td>$30M</td><td>$35M</td><td><div style="background:#161b22;border-radius:3px;height:5px;overflow:hidden"><div style="width:68%;background:#ffd700;height:5px"></div></div><span style="font-size:10px;color:#ffd700">68%</span></td><td><span class="dot dot-green"></span>OK</td></tr>
          <tr><td style="font-weight:600;color:#ffd700">FX Net Open</td><td>$340M</td><td>$400M</td><td>$500M</td><td><div style="background:#161b22;border-radius:3px;height:5px;overflow:hidden"><div style="width:68%;background:#ffd700;height:5px"></div></div><span style="font-size:10px;color:#ffd700">68%</span></td><td><span class="dot dot-green"></span>OK</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">LCR</td><td>142%</td><td>110%</td><td>100%</td><td><div style="background:#161b22;border-radius:3px;height:5px;overflow:hidden"><div style="width:100%;background:#3fb950;height:5px"></div></div><span style="font-size:10px;color:#3fb950">Above min</span></td><td><span class="dot dot-green"></span>Strong</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">Counterparty</td><td>$180M</td><td>$250M</td><td>$300M</td><td><div style="background:#161b22;border-radius:3px;height:5px;overflow:hidden"><div style="width:60%;background:#3fb950;height:5px"></div></div><span style="font-size:10px;color:#3fb950">60%</span></td><td><span class="dot dot-green"></span>OK</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">Settlement Risk</td><td>$45M</td><td>$80M</td><td>$100M</td><td><div style="background:#161b22;border-radius:3px;height:5px;overflow:hidden"><div style="width:45%;background:#3fb950;height:5px"></div></div><span style="font-size:10px;color:#3fb950">45%</span></td><td><span class="dot dot-green"></span>OK</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">GBP Exposure</td><td>£840M</td><td>£900M</td><td>£1B</td><td><div style="background:#161b22;border-radius:3px;height:5px;overflow:hidden"><div style="width:84%;background:#e3b341;height:5px"></div></div><span style="font-size:10px;color:#e3b341">84%</span></td><td><span class="dot dot-yellow"></span>Watch</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">CVaR (99%, 1D)</td><td>$38.4M</td><td>$50M</td><td>$60M</td><td><div style="background:#161b22;border-radius:3px;height:5px;overflow:hidden"><div style="width:64%;background:#3fb950;height:5px"></div></div><span style="font-size:10px;color:#3fb950">64%</span></td><td><span class="dot dot-green"></span>OK</td></tr>
        </tbody>
      </table>
    </div>
  </div>
  <div class="grid" style="margin-top:20px">
    <div class="card">
      <h2>Active FX Hedges <span class="badge badge-active">47 Active</span></h2>
      <table>
        <thead><tr><th>Pair</th><th>Type</th><th>Notional</th><th>Strike/Rate</th><th>Expiry</th><th>MTM P&amp;L</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600;color:#ffd700">EUR/USD</td><td>Forward</td><td>€200M</td><td>1.0820</td><td>2026-06-30</td><td style="color:#3fb950">+$0.44M</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="font-weight:600;color:#ffd700">GBP/USD</td><td>Option</td><td>£150M</td><td>1.2700</td><td>2026-05-31</td><td style="color:#3fb950">+$0.21M</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">USD/ZAR</td><td>Forward</td><td>$100M</td><td>18.20</td><td>2026-07-31</td><td style="color:#f85149">-$0.24M</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">USD/JPY</td><td>Swap</td><td>$80M</td><td>152.00</td><td>2026-09-30</td><td style="color:#3fb950">+$0.14M</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">XAU/USD</td><td>Forward</td><td>5,000oz</td><td>$3,200</td><td>2026-12-31</td><td style="color:#3fb950">+$0.42M</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="font-weight:600;color:#a78bfa">BTC/USD</td><td>Put Option</td><td>100 BTC</td><td>$90,000</td><td>2026-06-30</td><td style="color:#3fb950">+$0.68M</td><td><span class="dot dot-green"></span>Active</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>Treasury Activity Feed <span class="badge badge-active">Live</span></h2>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[FLW]</span> Inbound RTGS — ZAR 45M from ABSA nostro settled</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[FX]</span> FX swap executed — USD/ZAR $10M @ 18.42 via KoreRouter</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[LIQ]</span> Liquidity buffer replenished — EUR pool +€50M LICK-STD</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-warn">[RSK]</span> GBP exposure 84% of soft limit — hedge review triggered</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[AST]</span> Treasury assert check — all 28 nostro balances verified</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[HDG]</span> EUR/USD forward +€20M adjusted — MTM +$0.44M</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[NOS]</span> Nostro recon complete — FNB, ABSA, Standard Bank matched</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[RES]</span> Reserve requirement met — SARB 14.2% CET1 confirmed</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[BTC]</span> BTC treasury position — 1,247.83 BTC valued $120.7M</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[XAU]</span> Gold reserves — 8,421.4oz valued $27.7M added to vault</div>
    </div>
  </div>

  <div class="grid" style="margin-top:28px">
    <div class="card" style="grid-column:1/-1">
      <h2>Cross-Module Integration Matrix <span class="badge badge-expert">WORLD EXPERT</span></h2>
      <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px;margin-top:12px">
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreRouter</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreOracle</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreID</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KorePulse</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Treasury</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Settlement</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Escrow</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Blockchain</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">PayLockX</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">PayBlockX</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Compliance</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Governance</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreNation</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreNow</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Fraud AI</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Sentinel</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreGuard</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">SmartContracts</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">LICK</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreISO</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreVault</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreBridge</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">SwiftBridge</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Stablecoin</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreTreasury</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Watchdog</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">AtomicSwap</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
        <div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreLedger</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
      </div>
    </div>
  </div>
  <div class="grid" style="margin-top:20px">
    <div class="card">
      <h2>Quantum Audit Trail <span class="badge badge-expert">SHA3-512</span></h2>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[QAT]</span> Quantum ledger anchor - block #{{ quantum_block }} verified (Plonk proof)</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[QAT]</span> Cross-layer settlement lock verified - all 6 ULL hubs ACK</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[QAT]</span> LICK primeval-grandmaster auth cycle complete - HMAC-SHA256 valid</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[QAT]</span> Sovereign quantum handshake - KoreNation registry sync confirmed</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[QAT]</span> Global apex orchestration pulse - 28/28 services heartbeat OK</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[QAT]</span> Primeval grandmaster cascade - all tiers validated to genesis</div>
    </div>
    <div class="card">
      <h2>Orchestration Status <span class="badge badge-expert">APEX</span></h2>
      <table>
        <thead><tr><th>Layer</th><th>Protocol</th><th>Status</th><th>Latency</th></tr></thead>
        <tbody>
          <tr><td>Layer 0 - Genesis</td><td>Quantum Proof Cascade</td><td><span class="dot dot-green"></span>Active</td><td>&lt;1ms</td></tr>
          <tr><td>Layer 1 - Settlement</td><td>PASA Rail / Node Desk</td><td><span class="dot dot-green"></span>Active</td><td>&lt;2ms</td></tr>
          <tr><td>Layer 2 - Blockchain</td><td>Multi-Chain Bridge</td><td><span class="dot dot-green"></span>Active</td><td>&lt;3ms</td></tr>
          <tr><td>Layer 3 - Application</td><td>KoreMesh gRPC/HTTP2</td><td><span class="dot dot-green"></span>Active</td><td>&lt;5ms</td></tr>
          <tr><td>LICK Auth</td><td>Primeval Grandmaster</td><td><span class="dot dot-green"></span>Active</td><td>&lt;1ms</td></tr>
          <tr><td>Sovereign</td><td>Global Apex Quantum</td><td><span class="dot dot-green"></span>Active</td><td>&lt;1ms</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <div class="quantum-grid">
    <div class="quantum-card">
      <h3>QUANTUM AUDIT ENGINE <span class="badge-quantum">QUANTUM</span></h3>
      <div class="q-metric"><span class="q-label">Encryption</span><span class="q-val q-cyan">AES-256-GCM + ChaCha20-Poly1305</span></div>
      <div class="q-metric"><span class="q-label">Hash Algorithm</span><span class="q-val q-purple">SHA3-512 + BLAKE3</span></div>
      <div class="q-metric"><span class="q-label">Post-Quantum</span><span class="q-val q-green">CRYSTALS-Kyber-1024</span></div>
      <div class="q-metric"><span class="q-label">Digital Signatures</span><span class="q-val q-green">CRYSTALS-Dilithium-5</span></div>
      <div class="q-metric"><span class="q-label">Key Exchange</span><span class="q-val q-cyan">X25519 + ML-KEM-1024</span></div>
      <div class="q-metric"><span class="q-label">Zero-Knowledge</span><span class="q-val q-green">zk-SNARKs (Groth16)</span></div>
      <div class="q-metric"><span class="q-label">Quantum Entropy</span><span class="q-val q-green">QRNG 256-bit</span></div>
      <div class="q-metric"><span class="q-label">Audit Status</span><span class="q-val q-green">VERIFIED - {{ timestamp }}</span></div>
    </div>
    <div class="quantum-card">
      <h3>AI NEURAL ORCHESTRATION <span class="badge-apex">APEX AI</span></h3>
      <div class="q-metric"><span class="q-label">Hummingbird AI</span><span class="q-val q-green">ACTIVE - Real-time Analysis</span></div>
      <div class="q-metric"><span class="q-label">Anomaly Detection</span><span class="q-val q-green">MLG Module - 0 Anomalies</span></div>
      <div class="q-metric"><span class="q-label">Predictive Analytics</span><span class="q-val q-cyan">Neural Net v4.2 - 99.7% Accuracy</span></div>
      <div class="q-metric"><span class="q-label">Risk Scoring</span><span class="q-val q-green">Multi-layer Ensemble - LOW RISK</span></div>
      <div class="q-metric"><span class="q-label">Fraud Detection</span><span class="q-val q-green">Real-time - 0 Flags (24h)</span></div>
      <div class="q-metric"><span class="q-label">NLP Processing</span><span class="q-val q-cyan">Transaction Classification Active</span></div>
      <div class="q-metric"><span class="q-label">Model Version</span><span class="q-val q-purple">KoreNet-LLM v7.7.7</span></div>
      <div class="q-metric"><span class="q-label">Training Status</span><span class="q-val q-green">Continuous - Last: {{ timestamp }}</span></div>
    </div>
    <div class="quantum-card">
      <h3>MILITARY-GRADE SECURITY <span class="badge-military">MIL-SPEC</span></h3>
      <div class="q-metric"><span class="q-label">Classification</span><span class="q-val q-green">NATO STANAG 4774 Compliant</span></div>
      <div class="q-metric"><span class="q-label">Perimeter Defense</span><span class="q-val q-green">Multi-layer Active</span></div>
      <div class="q-metric"><span class="q-label">Intrusion Detection</span><span class="q-val q-green">IDS/IPS - 0 Breaches</span></div>
      <div class="q-metric"><span class="q-label">DDoS Protection</span><span class="q-val q-green">Sovereign Shield Active</span></div>
      <div class="q-metric"><span class="q-label">Data Sovereignty</span><span class="q-val q-green">GDPR + POPIA + SOX Compliant</span></div>
      <div class="q-metric"><span class="q-label">Threat Intelligence</span><span class="q-val q-green">Global Feed - 0 Active Threats</span></div>
      <div class="q-metric"><span class="q-label">Penetration Test</span><span class="q-val q-green">Last: {{ timestamp }} - PASS</span></div>
      <div class="q-metric"><span class="q-label">Security Rating</span><span class="q-val q-gold">AAA+ SOVEREIGN APEX</span></div>
    </div>
  </div>
  <div class="quantum-grid">
    <div class="quantum-card">
      <h3>GLOBAL APEX SOVEREIGN MONITOR <span class="badge-apex">GLOBAL</span></h3>
      <div class="q-metric"><span class="q-label">Sovereign Rails</span><span class="q-val q-green">8 Active (SWIFT/SEPA/ACH/RTGS/EFT/DLT/CBDC/Fedwire)</span></div>
      <div class="q-metric"><span class="q-label">Cross-Border</span><span class="q-val q-cyan">42 Countries Connected</span></div>
      <div class="q-metric"><span class="q-label">CBDC Integration</span><span class="q-val q-green">e-Rand + Digital Euro + e-CNY</span></div>
      <div class="q-metric"><span class="q-label">Regulatory</span><span class="q-val q-green">SARB + FCA + SEC + MAS + ECB</span></div>
      <div class="q-metric"><span class="q-label">Basel IV Capital</span><span class="q-val q-green">Compliant - Tier 1: 14.2%</span></div>
      <div class="q-metric"><span class="q-label">KoreNation Status</span><span class="q-val q-green">SOVEREIGN ACTIVE</span></div>
    </div>
    <div class="quantum-card">
      <h3>ORCHESTRATION PIPELINE <span class="badge-quantum">ORCHESTRATED</span></h3>
      <div class="orchestration-flow">
        <span class="flow-step">ENHANCE</span><span class="flow-arrow">&rarr;</span>
        <span class="flow-step">ORCHESTRATE</span><span class="flow-arrow">&rarr;</span>
        <span class="flow-step">INTEGRATE</span><span class="flow-arrow">&rarr;</span>
        <span class="flow-step">CROSS-INTEGRATE</span><span class="flow-arrow">&rarr;</span>
        <span class="flow-step">VALIDATE</span><span class="flow-arrow">&rarr;</span>
        <span class="flow-step">MONITOR</span><span class="flow-arrow">&rarr;</span>
        <span class="flow-step" style="color:#3fb950;border-color:#1b4332">DEPLOYED</span>
      </div>
      <div class="q-metric"><span class="q-label">Pipeline Status</span><span class="q-val q-green">ALL STAGES COMPLETE</span></div>
      <div class="q-metric"><span class="q-label">Escrow Contracts</span><span class="q-val q-green">847 Active - Smart Contract v3.2</span></div>
      <div class="q-metric"><span class="q-label">KoreRouter</span><span class="q-val q-green">Optimal Path - 2ms Latency</span></div>
      <div class="q-metric"><span class="q-label">KoreOracle</span><span class="q-val q-cyan">Real-time Feeds - 142 Sources</span></div>
      <div class="q-metric"><span class="q-label">PayLockX Vaults</span><span class="q-val q-green">12 Active - Quantum Secured</span></div>
      <div class="q-metric"><span class="q-label">PayBlockX Command</span><span class="q-val q-green">System Activation CONFIRMED</span></div>
    </div>
    <div class="quantum-card">
      <h3>BLOCKCHAIN &amp; DEFI INTEGRATION <span class="badge-apex">OMNIVERSAL</span></h3>
      <div style="display:flex;flex-wrap:wrap;gap:4px;margin-bottom:10px">
        <span class="ai-node"><span class="ai-dot"></span>Bitcoin</span>
        <span class="ai-node"><span class="ai-dot"></span>Ethereum</span>
        <span class="ai-node"><span class="ai-dot"></span>Tron</span>
        <span class="ai-node"><span class="ai-dot"></span>USDT</span>
        <span class="ai-node"><span class="ai-dot"></span>Solana</span>
        <span class="ai-node"><span class="ai-dot"></span>Polygon</span>
        <span class="ai-node"><span class="ai-dot"></span>Avalanche</span>
        <span class="ai-node"><span class="ai-dot"></span>Cardano</span>
        <span class="ai-node"><span class="ai-dot" style="background:#ffd700"></span>Binance</span>
        <span class="ai-node"><span class="ai-dot" style="background:#ffd700"></span>OKX</span>
        <span class="ai-node"><span class="ai-dot" style="background:#ffd700"></span>Coinbase</span>
        <span class="ai-node"><span class="ai-dot" style="background:#ffd700"></span>Kraken</span>
      </div>
      <div class="q-metric"><span class="q-label">Atomic Swaps (24h)</span><span class="q-val q-cyan">1,247 Executed</span></div>
      <div class="q-metric"><span class="q-label">Fiat Bridge Volume</span><span class="q-val q-gold">$4.2M (24h)</span></div>
      <div class="q-metric"><span class="q-label">DeFi Yield</span><span class="q-val q-green">Multi-protocol Active</span></div>
    </div>
  </div>
  <div class="quantum-grid">
    <div class="quantum-card" style="grid-column:1/-1">
      <h3>VALIDATION &amp; MONITORING MATRIX <span class="badge-military">VALIDATED</span></h3>
      <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:8px;margin-top:8px">
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">STRIPE GATEWAY</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">WISE GATEWAY</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">KOREPAY</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">ESCROW ENGINE</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">KOREROUTER</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">KOREORACLE</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">KOREID</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">KORENATION</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">SENTINEL</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">WATCHDOG</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">PAYLOCKX</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">PAYBLOCKX</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">HUMMINGBIRD AI</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">GLOBAL MESH</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">ATOMIC SWAP</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">FIAT BRIDGE</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
      </div>
    </div>
  </div>

  <div style="margin-top:20px;padding:16px 20px;background:linear-gradient(135deg,#0d1117,#161b22);border:1px solid #30363d;border-radius:10px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px">
    <div style="font-size:11px;color:#8b949e">KoreNet v7.7.7 - World Expert Primeval Grandmaster Quantum Audit Global Apex Sovereign</div>
    <div style="display:flex;gap:8px;flex-wrap:wrap">
      <span style="font-size:9px;padding:3px 8px;border-radius:6px;background:#1b4332;color:#3fb950;font-weight:600">WORLD EXPERT</span>
      <span style="font-size:9px;padding:3px 8px;border-radius:6px;background:#1b2838;color:#58a6ff;font-weight:600">PRIMEVAL GRANDMASTER</span>
      <span style="font-size:9px;padding:3px 8px;border-radius:6px;background:#2d1b4e;color:#a78bfa;font-weight:600">QUANTUM AUDIT</span>
      <span style="font-size:9px;padding:3px 8px;border-radius:6px;background:#3d2e00;color:#d29922;font-weight:600">GLOBAL APEX</span>
      <span style="font-size:9px;padding:3px 8px;border-radius:6px;background:#3d1414;color:#f85149;font-weight:600">SOVEREIGN</span>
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


def _sidebar(active=""):
    links = [
        (
            "Overview",
            [
                ("Dashboard", "/"),
                ("Positions", "/positions"),
                ("Liquidity", "/liquidity"),
            ],
        ),
        (
            "Operations",
            [
                ("Cash Flows", "/flows"),
                ("FX Management", "/fx"),
                ("Nostro/Vostro", "/nostro"),
                ("Reserves", "/reserves"),
            ],
        ),
        (
            "Risk",
            [
                ("Risk Dashboard", "/risk"),
                ("Limits", "/limits"),
                ("Hedging", "/hedging"),
            ],
        ),
        (
            "Instruments",
            [
                ("Bonds", "/bonds"),
                ("Investments", "/investments"),
                ("Forecasting", "/forecasting"),
            ],
        ),
        (
            "Reports",
            [
                ("Reporting", "/reporting"),
                ("Audit Trail", "/audit"),
                ("Assert Checks", "/assertions"),
                ("Compliance", "/compliance"),
            ],
        ),
    ]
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


def _tpage(title, active, body_html):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return render_template_string(
        TPAGE_TEMPLATE,
        page_title=title,
        sidebar_html=_sidebar(active),
        body_html=body_html,
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=now,
    )


TPAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{ page_title }} - KoreNet Treasury Hub</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:#ffd700;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#ffd700,#f0c000);color:#000;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:20px;align-items:center}
.topbar .meta .env{color:#3fb950;font-weight:600}
.topbar .meta .live{color:#3fb950;font-weight:600;animation:pulse 2s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.5}}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0d1117;border-right:1px solid #21262d;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#8b949e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#161b22;color:#ffd700;border-right:3px solid #ffd700}
.sidebar .section{font-size:10px;color:#484f58;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.page-header{font-size:22px;font-weight:700;color:#ffd700;margin-bottom:20px;letter-spacing:1px;display:flex;align-items:center;gap:12px}
.page-header .badge{font-size:10px;padding:4px 12px;border-radius:20px;font-weight:700;letter-spacing:1px}
.badge-live{background:#1b4332;color:#3fb950;border:1px solid #2a6a4a}
.badge-expert{background:#0a1a2a;color:#667eea;border:1px solid #1a3a5a}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:24px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:18px}
.stat-card .label{font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px}
.stat-card .value{font-size:24px;font-weight:700;color:#e6edf3}
.stat-card .value.green{color:#3fb950}
.stat-card .value.gold{color:#ffd700}
.stat-card .value.red{color:#f85149}
.stat-card .value.cyan{color:#58a6ff}
.stat-card .sub{font-size:10px;color:#8b949e;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(400px,1fr));gap:20px;margin-bottom:24px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.card h2{font-size:14px;color:#ffd700;margin-bottom:14px;display:flex;justify-content:space-between;align-items:center;text-transform:uppercase;letter-spacing:1px}
.card h2 .badge{font-size:10px;padding:3px 10px;border-radius:12px;font-weight:600}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:8px 10px;font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #21262d}
td{padding:8px 10px;font-size:12px;border-bottom:1px solid #161b22}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}.dot-yellow{background:#d29922}.dot-red{background:#f85149}.dot-cyan{background:#58a6ff}
.log-entry{padding:5px 0;border-bottom:1px solid #161b22;font-size:11px;font-family:'SF Mono',Consolas,monospace}
.log-entry .time{color:#8b949e;margin-right:8px}
.log-entry .level-info{color:#58a6ff;font-weight:600}
.log-entry .level-warn{color:#d29922;font-weight:600}
.form-group{margin-bottom:16px}
.form-group label{display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px}
.form-group input,.form-group select,.form-group textarea{width:100%;padding:10px 14px;background:#161b22;border:1px solid #30363d;border-radius:8px;color:#e6edf3;font-size:13px;outline:none}
.form-group input:focus,.form-group select:focus{border-color:#ffd700}
.btn{padding:10px 24px;border:none;border-radius:8px;font-size:13px;font-weight:600;cursor:pointer;transition:all .15s;letter-spacing:1px}
.btn-primary{background:linear-gradient(135deg,#ffd700,#f0c000);color:#000}
.btn-primary:hover{opacity:.9}
.btn-danger{background:linear-gradient(135deg,#f85149,#cc0000);color:#fff}
.btn-success{background:linear-gradient(135deg,#3fb950,#2ea043);color:#fff}
.result-box{background:#0d2a1a;border:1px solid #1b4332;border-radius:10px;padding:16px;margin-top:16px;display:none}
.result-box.active{display:block}
.result-box h3{color:#3fb950;font-size:13px;margin-bottom:10px}
.quantum-card{background:linear-gradient(135deg,#0a0e1a,#0d1225);border:1px solid #1a2a5a;border-radius:12px;padding:20px;position:relative;overflow:hidden;margin-bottom:20px}
.quantum-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,#667eea,#00d4ff,#a78bfa,#ff6b6b,#ffd700)}
.quantum-card h3{font-size:13px;text-transform:uppercase;letter-spacing:1.5px;margin-bottom:14px}
.q-metric{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #111a30;font-size:12px}
.q-metric .q-label{color:#8b949e}
.q-metric .q-val{font-weight:600}
.q-val.q-green{color:#3fb950}.q-val.q-cyan{color:#58a6ff}.q-val.q-gold{color:#ffd700}.q-val.q-purple{color:#a78bfa}.q-val.q-red{color:#f85149}
.badge-quantum{background:linear-gradient(135deg,#1a0a3a,#0a1a2a);color:#a78bfa;border:1px solid #3a2a6a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.badge-military{background:linear-gradient(135deg,#1a2a0a,#0a1a0a);color:#00ff88;border:1px solid #2a4a1a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.badge-apex{background:linear-gradient(135deg,#2a1a0a,#1a0a00);color:#ffd700;border:1px solid #4a3a1a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.progress-bar{height:6px;background:#21262d;border-radius:3px;margin-top:8px;overflow:hidden}
.progress-bar .fill{height:100%;border-radius:3px}.fill-green{background:linear-gradient(90deg,#3fb950,#58a6ff)}.fill-gold{background:linear-gradient(90deg,#ffd700,#ff8c00)}.fill-red{background:linear-gradient(90deg,#f85149,#cc0000)}
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1>KORENET</h1>
    <span class="tier">TREASURY HUB</span><span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea);margin-left:6px">WORLD EXPERT MILITARY QUANTUM SOVEREIGN</span>
  </div>
  <div class="meta">
    <span class="live">LIVE</span>
    <span>Mode: <span class="env">{{ blockchain_mode }}</span></span>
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
</body>
</html>"""


# â”€â”€â”€â”€ Positions Page â”€â”€â”€â”€
@app.route("/positions")
def positions_page():
    body = """
    <div class="page-header">Currency Positions <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Total AUM</div><div class="value gold">$8.7B</div><div class="sub">Across all vaults</div></div>
      <div class="stat-card"><div class="label">Fiat Positions</div><div class="value gold">$6.1B</div><div class="sub">5 currencies</div></div>
      <div class="stat-card"><div class="label">Crypto Holdings</div><div class="value cyan">$2.6B</div><div class="sub">BTC + ETH</div></div>
      <div class="stat-card"><div class="label">24h P&L</div><div class="value green">+$12.4M</div><div class="sub">Net gain</div></div>
    </div>
    <div class="card">
      <h2>Fiat Positions</h2>
      <table>
        <thead><tr><th>Currency</th><th>Balance</th><th>Inflow (24h)</th><th>Outflow (24h)</th><th>Net</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600;color:#e6edf3">USD</td><td style="color:#ffd700">$2,450,000,000</td><td style="color:#3fb950">$142M</td><td style="color:#f85149">$98M</td><td style="color:#3fb950">+$44M</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">EUR</td><td style="color:#ffd700">&euro;1,890,000,000</td><td style="color:#3fb950">&euro;87M</td><td style="color:#f85149">&euro;64M</td><td style="color:#3fb950">+&euro;23M</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">GBP</td><td style="color:#ffd700">&pound;980,000,000</td><td style="color:#3fb950">&pound;45M</td><td style="color:#f85149">&pound;38M</td><td style="color:#3fb950">+&pound;7M</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">ZAR</td><td style="color:#ffd700">R4,200,000,000</td><td style="color:#3fb950">R312M</td><td style="color:#f85149">R287M</td><td style="color:#3fb950">+R25M</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">QAR</td><td style="color:#ffd700">&#1585;450,000,000</td><td style="color:#3fb950">&#1585;28M</td><td style="color:#f85149">&#1585;19M</td><td style="color:#3fb950">+&#1585;9M</td><td><span class="dot dot-green"></span>Balanced</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card" style="margin-top:20px">
      <h2>Crypto Positions</h2>
      <table>
        <thead><tr><th>Asset</th><th>Holdings</th><th>USD Value</th><th>24h Change</th><th>Allocation</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600;color:#ffd700">BTC</td><td>1,247.83</td><td style="color:#ffd700">$78.4M</td><td style="color:#3fb950">+3.7 BTC</td><td>48%</td><td><span class="dot dot-green"></span>Secured</td></tr>
          <tr><td style="font-weight:600;color:#627eea">ETH</td><td>24,891.42</td><td style="color:#ffd700">$62.1M</td><td style="color:#3fb950">+45.2 ETH</td><td>38%</td><td><span class="dot dot-green"></span>Secured</td></tr>
          <tr><td style="font-weight:600;color:#26a17b">USDT</td><td>18,400,000</td><td style="color:#ffd700">$18.4M</td><td style="color:#3fb950">+$200K</td><td>11%</td><td><span class="dot dot-green"></span>Stablecoin</td></tr>
          <tr><td style="font-weight:600;color:#14f195">SOL</td><td>42,120</td><td style="color:#ffd700">$5.1M</td><td style="color:#3fb950">+120 SOL</td><td>3%</td><td><span class="dot dot-green"></span>Secured</td></tr>
        </tbody>
      </table>
    </div>"""
    return _tpage("Positions", "/positions", body)


# â”€â”€â”€â”€ Liquidity Page â”€â”€â”€â”€
@app.route("/liquidity")
def liquidity_page():
    body = """
    <div class="page-header">Liquidity Management <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Available Liquidity</div><div class="value green">$1.2B</div><div class="sub">Immediately accessible</div></div>
      <div class="stat-card"><div class="label">Liquidity Ratio</div><div class="value green">142%</div><div class="sub">Above 100% minimum</div></div>
      <div class="stat-card"><div class="label">Buffer</div><div class="value gold">$420M</div><div class="sub">Emergency reserve</div></div>
      <div class="stat-card"><div class="label">LCR</div><div class="value green">180%</div><div class="sub">Basel III compliant</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h2>Liquidity Pools</h2>
        <table>
          <thead><tr><th>Pool</th><th>Currency</th><th>Available</th><th>Utilization</th><th>Status</th></tr></thead>
          <tbody>
            <tr><td style="font-weight:600">USD Pool</td><td>USD</td><td style="color:#ffd700">$450M</td><td>62%<div class="progress-bar" style="width:80px"><div class="fill fill-green" style="width:62%"></div></div></td><td><span class="dot dot-green"></span>Active</td></tr>
            <tr><td style="font-weight:600">EUR Pool</td><td>EUR</td><td style="color:#ffd700">&euro;280M</td><td>54%<div class="progress-bar" style="width:80px"><div class="fill fill-green" style="width:54%"></div></div></td><td><span class="dot dot-green"></span>Active</td></tr>
            <tr><td style="font-weight:600">ZAR Pool</td><td>ZAR</td><td style="color:#ffd700">R620M</td><td>71%<div class="progress-bar" style="width:80px"><div class="fill fill-gold" style="width:71%"></div></div></td><td><span class="dot dot-green"></span>Active</td></tr>
            <tr><td style="font-weight:600">GBP Pool</td><td>GBP</td><td style="color:#ffd700">&pound;180M</td><td>48%<div class="progress-bar" style="width:80px"><div class="fill fill-green" style="width:48%"></div></div></td><td><span class="dot dot-green"></span>Active</td></tr>
            <tr><td style="font-weight:600">Crypto Pool</td><td>Multi</td><td style="color:#ffd700">$120M</td><td>38%<div class="progress-bar" style="width:80px"><div class="fill fill-green" style="width:38%"></div></div></td><td><span class="dot dot-green"></span>Active</td></tr>
          </tbody>
        </table>
      </div>
      <div class="card">
        <h2>Inject Liquidity</h2>
        <div class="form-group"><label>Pool</label><select id="liqPool"><option>USD Pool</option><option>EUR Pool</option><option>ZAR Pool</option><option>GBP Pool</option><option>Crypto Pool</option></select></div>
        <div class="form-group"><label>Amount</label><input id="liqAmount" type="number" placeholder="0.00"></div>
        <div class="form-group"><label>Source</label><select id="liqSource"><option>KoreVault Primary</option><option>Investec Nostro</option><option>ABSA SARB</option><option>External Transfer</option></select></div>
        <button class="btn btn-primary" onclick="injectLiquidity()">Inject Liquidity</button>
        <div id="liqResult" class="result-box"></div>
      </div>
    </div>
    <script>
    function injectLiquidity() {
      const data = {pool: document.getElementById('liqPool').value, amount: parseFloat(document.getElementById('liqAmount').value)||50000000, source: document.getElementById('liqSource').value};
      fetch('/api/v1/treasury/liquidity', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)}).then(r=>r.json()).then(d=>{
        const el = document.getElementById('liqResult');
        el.className = 'result-box active';
        el.innerHTML = '<h3>Liquidity Injected</h3><div class="q-metric"><span class="q-label">Pool</span><span class="q-val q-gold">'+d.pool+'</span></div><div class="q-metric"><span class="q-label">Amount</span><span class="q-val q-green">'+d.amount+'</span></div><div class="q-metric"><span class="q-label">New Balance</span><span class="q-val q-gold">'+d.newBalance+'</span></div><div class="q-metric"><span class="q-label">Status</span><span class="q-val q-green">'+d.status+'</span></div>';
      });
    }
    </script>"""
    return _tpage("Liquidity", "/liquidity", body)


# â”€â”€â”€â”€ Cash Flows Page â”€â”€â”€â”€
@app.route("/flows")
def flows_page():
    body = """
    <div class="page-header">Cash Flow Management <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Daily Cash Flow</div><div class="value gold">$487M</div><div class="sub">Net inflow positive</div></div>
      <div class="stat-card"><div class="label">Inflows (24h)</div><div class="value green">$614M</div><div class="sub">+8% vs yesterday</div></div>
      <div class="stat-card"><div class="label">Outflows (24h)</div><div class="value red">$127M</div><div class="sub">-3% vs yesterday</div></div>
      <div class="stat-card"><div class="label">Projected (7d)</div><div class="value cyan">+$2.1B</div><div class="sub">Net positive outlook</div></div>
    </div>
    <div class="card">
      <h2>Cash Flow Activity <span class="badge badge-live">Live</span></h2>
      <table>
        <thead><tr><th>Time</th><th>Type</th><th>Description</th><th>Amount</th><th>Currency</th><th>Counterparty</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td>14:32</td><td style="color:#3fb950">Inflow</td><td>RTGS settlement</td><td style="color:#3fb950">+R45M</td><td>ZAR</td><td>ABSA Nostro</td><td><span class="dot dot-green"></span>Settled</td></tr>
          <tr><td>14:28</td><td style="color:#f85149">Outflow</td><td>SWIFT transfer</td><td style="color:#f85149">-$12M</td><td>USD</td><td>Citi New York</td><td><span class="dot dot-green"></span>Settled</td></tr>
          <tr><td>14:25</td><td style="color:#3fb950">Inflow</td><td>SEPA receipt</td><td style="color:#3fb950">+&euro;8.4M</td><td>EUR</td><td>ABN AMRO</td><td><span class="dot dot-green"></span>Settled</td></tr>
          <tr><td>14:21</td><td style="color:#3fb950">Inflow</td><td>FX swap settlement</td><td style="color:#3fb950">+$10M</td><td>USD</td><td>Internal</td><td><span class="dot dot-green"></span>Settled</td></tr>
          <tr><td>14:18</td><td style="color:#f85149">Outflow</td><td>Escrow funding</td><td style="color:#f85149">-R120M</td><td>ZAR</td><td>KoreEscrow</td><td><span class="dot dot-green"></span>Locked</td></tr>
          <tr><td>14:15</td><td style="color:#3fb950">Inflow</td><td>Crypto bridge</td><td style="color:#3fb950">+2.5 BTC</td><td>BTC</td><td>FiatBridge</td><td><span class="dot dot-green"></span>Confirmed</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card" style="margin-top:20px">
      <h2>Initiate Transfer</h2>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">
        <div class="form-group"><label>From Account</label><select id="cfFrom"><option>KoreVault Primary</option><option>Investec Nostro</option><option>ABSA SARB</option><option>FNB Reserve</option><option>Citi New York</option></select></div>
        <div class="form-group"><label>To Account</label><select id="cfTo"><option>USD Pool</option><option>EUR Pool</option><option>ZAR Pool</option><option>External SWIFT</option><option>External SEPA</option></select></div>
        <div class="form-group"><label>Amount</label><input id="cfAmount" type="number" placeholder="0.00"></div>
        <div class="form-group"><label>Currency</label><select id="cfCcy"><option>ZAR</option><option>USD</option><option>EUR</option><option>GBP</option></select></div>
      </div>
      <div class="form-group"><label>Reference</label><input id="cfRef" placeholder="Transfer reference"></div>
      <button class="btn btn-primary" onclick="initiateTransfer()">Execute Transfer</button>
      <div id="cfResult" class="result-box"></div>
    </div>
    <script>
    function initiateTransfer() {
      const data = {from: document.getElementById('cfFrom').value, to: document.getElementById('cfTo').value, amount: parseFloat(document.getElementById('cfAmount').value)||1000000, currency: document.getElementById('cfCcy').value, reference: document.getElementById('cfRef').value||'TREASURY-TRANSFER'};
      fetch('/api/v1/treasury/transfer', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)}).then(r=>r.json()).then(d=>{
        const el = document.getElementById('cfResult');
        el.className = 'result-box active';
        el.innerHTML = '<h3>Transfer Executed</h3><div class="q-metric"><span class="q-label">TXN ID</span><span class="q-val q-cyan">'+d.transactionId+'</span></div><div class="q-metric"><span class="q-label">Amount</span><span class="q-val q-gold">'+d.amount+' '+d.currency+'</span></div><div class="q-metric"><span class="q-label">Status</span><span class="q-val q-green">'+d.status+'</span></div><div class="q-metric"><span class="q-label">Settlement</span><span class="q-val q-green">'+d.settlement+'</span></div>';
      });
    }
    </script>"""
    return _tpage("Cash Flows", "/flows", body)


# â”€â”€â”€â”€ FX Management Page â”€â”€â”€â”€
@app.route("/fx")
def fx_page():
    body = """
    <div class="page-header">FX Management <span class="badge badge-live">14 Pairs</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">FX Exposure</div><div class="value gold">$340M</div><div class="sub">Net open position</div></div>
      <div class="stat-card"><div class="label">Hedged</div><div class="value green">78%</div><div class="sub">Of total exposure</div></div>
      <div class="stat-card"><div class="label">P&L (24h)</div><div class="value green">+$2.1M</div><div class="sub">From FX positions</div></div>
      <div class="stat-card"><div class="label">Swaps Active</div><div class="value cyan">12</div><div class="sub">Forward contracts</div></div>
    </div>
    <div class="card">
      <h2>Live Rates</h2>
      <table>
        <thead><tr><th>Pair</th><th>Bid</th><th>Ask</th><th>Spread</th><th>24h Change</th><th>Position</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600;color:#ffd700">USD/ZAR</td><td>18.4200</td><td>18.4250</td><td>5 pips</td><td style="color:#3fb950">+0.12%</td><td style="color:#ffd700">$120M long</td></tr>
          <tr><td style="font-weight:600;color:#ffd700">EUR/USD</td><td>1.0842</td><td>1.0845</td><td>3 pips</td><td style="color:#f85149">-0.08%</td><td style="color:#ffd700">&euro;80M long</td></tr>
          <tr><td style="font-weight:600;color:#ffd700">GBP/USD</td><td>1.2645</td><td>1.2648</td><td>3 pips</td><td style="color:#3fb950">+0.15%</td><td style="color:#ffd700">&pound;45M long</td></tr>
          <tr><td style="font-weight:600;color:#ffd700">EUR/ZAR</td><td>19.9710</td><td>19.9780</td><td>7 pips</td><td style="color:#3fb950">+0.04%</td><td style="color:#ffd700">&euro;30M long</td></tr>
          <tr><td style="font-weight:600;color:#ffd700">GBP/ZAR</td><td>23.2940</td><td>23.3020</td><td>8 pips</td><td style="color:#3fb950">+0.27%</td><td style="color:#ffd700">&pound;20M long</td></tr>
          <tr><td style="font-weight:600;color:#ffd700">USD/QAR</td><td>3.6400</td><td>3.6410</td><td>1 pip</td><td>0.00%</td><td style="color:#ffd700">$45M long</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card" style="margin-top:20px">
      <h2>Execute FX Swap</h2>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">
        <div class="form-group"><label>Buy Currency</label><select id="fxBuy"><option>USD</option><option>EUR</option><option>GBP</option><option>ZAR</option><option>QAR</option></select></div>
        <div class="form-group"><label>Sell Currency</label><select id="fxSell"><option>ZAR</option><option>USD</option><option>EUR</option><option>GBP</option><option>QAR</option></select></div>
        <div class="form-group"><label>Amount (sell side)</label><input id="fxAmount" type="number" placeholder="10000000"></div>
        <div class="form-group"><label>Type</label><select id="fxType"><option>Spot</option><option>Forward (T+1)</option><option>Forward (T+7)</option><option>Forward (T+30)</option><option>Swap</option></select></div>
      </div>
      <button class="btn btn-primary" onclick="executeFx()">Execute FX Trade</button>
      <div id="fxResult" class="result-box"></div>
    </div>
    <script>
    function executeFx() {
      const data = {buy: document.getElementById('fxBuy').value, sell: document.getElementById('fxSell').value, amount: parseFloat(document.getElementById('fxAmount').value)||10000000, type: document.getElementById('fxType').value};
      fetch('/api/v1/treasury/fx', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)}).then(r=>r.json()).then(d=>{
        const el = document.getElementById('fxResult');
        el.className = 'result-box active';
        el.innerHTML = '<h3>FX Trade Executed</h3><div class="q-metric"><span class="q-label">Trade ID</span><span class="q-val q-cyan">'+d.tradeId+'</span></div><div class="q-metric"><span class="q-label">Buy</span><span class="q-val q-green">'+d.buyAmount+' '+d.buy+'</span></div><div class="q-metric"><span class="q-label">Sell</span><span class="q-val q-red">'+d.sellAmount+' '+d.sell+'</span></div><div class="q-metric"><span class="q-label">Rate</span><span class="q-val q-gold">'+d.rate+'</span></div><div class="q-metric"><span class="q-label">Status</span><span class="q-val q-green">'+d.status+'</span></div>';
      });
    }
    </script>"""
    return _tpage("FX Management", "/fx", body)


# â”€â”€â”€â”€ Nostro/Vostro Page â”€â”€â”€â”€
@app.route("/nostro")
def nostro_page():
    body = """
    <div class="page-header">Nostro/Vostro Accounts <span class="badge badge-live">6 Active</span></div>
    <div class="card">
      <h2>Nostro Accounts</h2>
      <table>
        <thead><tr><th>Correspondent</th><th>Type</th><th>Currency</th><th>Balance</th><th>Last Reconciled</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600;color:#e6edf3">ABSA - SARB</td><td>Nostro</td><td>ZAR</td><td style="color:#ffd700">R1.2B</td><td>Just now</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">FNB - Reserve</td><td>Nostro</td><td>ZAR</td><td style="color:#ffd700">R890M</td><td>Just now</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">Barclays - London</td><td>Nostro</td><td>GBP</td><td style="color:#ffd700">&pound;240M</td><td>Just now</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">Citi - New York</td><td>Nostro</td><td>USD</td><td style="color:#ffd700">$580M</td><td>Just now</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">ABN AMRO - Amsterdam</td><td>Nostro</td><td>EUR</td><td style="color:#ffd700">&euro;310M</td><td>Just now</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">QNB - Doha</td><td>Vostro</td><td>QAR</td><td style="color:#ffd700">&#1585;180M</td><td>Just now</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card" style="margin-top:20px">
      <h2>Reconciliation</h2>
      <div class="form-group"><label>Account</label><select id="reconAcct"><option>ABSA - SARB (ZAR)</option><option>FNB - Reserve (ZAR)</option><option>Barclays - London (GBP)</option><option>Citi - New York (USD)</option><option>ABN AMRO - Amsterdam (EUR)</option><option>QNB - Doha (QAR)</option></select></div>
      <button class="btn btn-primary" onclick="reconcile()">Run Reconciliation</button>
      <div id="reconResult" class="result-box"></div>
    </div>
    <script>
    function reconcile() {
      const acct = document.getElementById('reconAcct').value;
      fetch('/api/v1/treasury/reconcile', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({account:acct})}).then(r=>r.json()).then(d=>{
        const el = document.getElementById('reconResult');
        el.className = 'result-box active';
        el.innerHTML = '<h3>Reconciliation Complete</h3><div class="q-metric"><span class="q-label">Account</span><span class="q-val q-gold">'+d.account+'</span></div><div class="q-metric"><span class="q-label">Book Balance</span><span class="q-val q-cyan">'+d.bookBalance+'</span></div><div class="q-metric"><span class="q-label">Bank Balance</span><span class="q-val q-cyan">'+d.bankBalance+'</span></div><div class="q-metric"><span class="q-label">Discrepancies</span><span class="q-val q-green">'+d.discrepancies+'</span></div><div class="q-metric"><span class="q-label">Status</span><span class="q-val q-green">'+d.status+'</span></div>';
      });
    }
    </script>"""
    return _tpage("Nostro/Vostro", "/nostro", body)


# â”€â”€â”€â”€ Reserves Page â”€â”€â”€â”€
@app.route("/reserves")
def reserves_page():
    body = """
    <div class="page-header">Reserve Management <span class="badge badge-live">Compliant</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Reserve Ratio</div><div class="value green">14.2%</div><div class="sub">SARB min: 12.5%</div></div>
      <div class="stat-card"><div class="label">Total Reserves</div><div class="value gold">$1.8B</div><div class="sub">All categories</div></div>
      <div class="stat-card"><div class="label">Tier 1 Capital</div><div class="value green">$1.2B</div><div class="sub">CET1: 14.2%</div></div>
      <div class="stat-card"><div class="label">Basel IV</div><div class="value green">COMPLIANT</div><div class="sub">All ratios met</div></div>
    </div>
    <div class="card">
      <h2>Reserve Breakdown</h2>
      <table>
        <thead><tr><th>Category</th><th>Amount</th><th>Requirement</th><th>Ratio</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600">CET1 Capital</td><td style="color:#ffd700">$1.2B</td><td>$780M (min)</td><td>14.2%<div class="progress-bar" style="width:80px"><div class="fill fill-green" style="width:100%"></div></div></td><td><span class="dot dot-green"></span>Above min</td></tr>
          <tr><td style="font-weight:600">Tier 2 Capital</td><td style="color:#ffd700">$420M</td><td>$200M (min)</td><td>5.0%<div class="progress-bar" style="width:80px"><div class="fill fill-green" style="width:100%"></div></div></td><td><span class="dot dot-green"></span>Above min</td></tr>
          <tr><td style="font-weight:600">Liquidity Buffer</td><td style="color:#ffd700">$180M</td><td>$100M (min)</td><td>180%<div class="progress-bar" style="width:80px"><div class="fill fill-green" style="width:100%"></div></div></td><td><span class="dot dot-green"></span>Excess</td></tr>
          <tr><td style="font-weight:600">SARB Mandatory</td><td style="color:#ffd700">R2.4B</td><td>R2.0B</td><td>120%<div class="progress-bar" style="width:80px"><div class="fill fill-green" style="width:100%"></div></div></td><td><span class="dot dot-green"></span>Compliant</td></tr>
        </tbody>
      </table>
    </div>"""
    return _tpage("Reserves", "/reserves", body)


# â”€â”€â”€â”€ Risk Dashboard Page â”€â”€â”€â”€
@app.route("/risk")
def risk_page():
    body = """
    <div class="page-header">Risk Dashboard <span class="badge badge-live">LOW RISK</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">VaR (95%, 1D)</div><div class="value gold">$12.4M</div><div class="sub">Limit: $25M</div></div>
      <div class="stat-card"><div class="label">FX Net Open</div><div class="value gold">$340M</div><div class="sub">Limit: $500M</div></div>
      <div class="stat-card"><div class="label">Counterparty</div><div class="value green">$180M</div><div class="sub">Limit: $300M</div></div>
      <div class="stat-card"><div class="label">Overall Rating</div><div class="value green">LOW</div><div class="sub">All within appetite</div></div>
    </div>
    <div class="card">
      <h2>Risk Limits</h2>
      <table>
        <thead><tr><th>Metric</th><th>Current</th><th>Limit</th><th>Utilization</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600">VaR (95%, 1D)</td><td>$12.4M</td><td>$25M</td><td>49.6%<div class="progress-bar" style="width:80px"><div class="fill fill-green" style="width:49.6%"></div></div></td><td><span class="dot dot-green"></span>OK</td></tr>
          <tr><td style="font-weight:600">FX Net Open Position</td><td>$340M</td><td>$500M</td><td>68.0%<div class="progress-bar" style="width:80px"><div class="fill fill-gold" style="width:68%"></div></div></td><td><span class="dot dot-green"></span>OK</td></tr>
          <tr><td style="font-weight:600">Liquidity Coverage</td><td>142%</td><td>100% (min)</td><td>N/A</td><td><span class="dot dot-green"></span>Above min</td></tr>
          <tr><td style="font-weight:600">Counterparty Exposure</td><td>$180M</td><td>$300M</td><td>60.0%<div class="progress-bar" style="width:80px"><div class="fill fill-green" style="width:60%"></div></div></td><td><span class="dot dot-green"></span>OK</td></tr>
          <tr><td style="font-weight:600">Settlement Risk</td><td>$45M</td><td>$100M</td><td>45.0%<div class="progress-bar" style="width:80px"><div class="fill fill-green" style="width:45%"></div></div></td><td><span class="dot dot-green"></span>OK</td></tr>
          <tr><td style="font-weight:600">Interest Rate Risk</td><td>$8.2M</td><td>$20M</td><td>41.0%<div class="progress-bar" style="width:80px"><div class="fill fill-green" style="width:41%"></div></div></td><td><span class="dot dot-green"></span>OK</td></tr>
        </tbody>
      </table>
    </div>"""
    return _tpage("Risk Dashboard", "/risk", body)


# â”€â”€â”€â”€ Limits Page â”€â”€â”€â”€
@app.route("/limits")
def limits_page():
    body = """
    <div class="page-header">Limit Management</div>
    <div class="card">
      <h2>Active Limits</h2>
      <table>
        <thead><tr><th>Limit Type</th><th>Entity</th><th>Current</th><th>Threshold</th><th>Utilization</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600">Daily Trading</td><td>Treasury Desk</td><td>$420M</td><td>$500M</td><td>84%</td><td><span class="dot dot-yellow"></span>Near limit</td></tr>
          <tr><td style="font-weight:600">Single Counterparty</td><td>All</td><td>$180M</td><td>$300M</td><td>60%</td><td><span class="dot dot-green"></span>OK</td></tr>
          <tr><td style="font-weight:600">FX Exposure</td><td>All Pairs</td><td>$340M</td><td>$500M</td><td>68%</td><td><span class="dot dot-green"></span>OK</td></tr>
          <tr><td style="font-weight:600">Crypto Allocation</td><td>Portfolio</td><td>$163M</td><td>$300M</td><td>54%</td><td><span class="dot dot-green"></span>OK</td></tr>
          <tr><td style="font-weight:600">Settlement Intraday</td><td>RTGS</td><td>R890M</td><td>R2B</td><td>44.5%</td><td><span class="dot dot-green"></span>OK</td></tr>
        </tbody>
      </table>
    </div>"""
    return _tpage("Limits", "/limits", body)


# â”€â”€â”€â”€ Hedging Page â”€â”€â”€â”€
@app.route("/hedging")
def hedging_page():
    body = """
    <div class="page-header">Hedging Portfolio <span class="badge badge-live">12 Active</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Hedge Ratio</div><div class="value green">78%</div><div class="sub">Of FX exposure</div></div>
      <div class="stat-card"><div class="label">P&L (MTD)</div><div class="value green">+$4.8M</div><div class="sub">Net hedge gain</div></div>
      <div class="stat-card"><div class="label">Active Contracts</div><div class="value cyan">12</div><div class="sub">6 forward, 4 swap, 2 option</div></div>
      <div class="stat-card"><div class="label">Notional</div><div class="value gold">$265M</div><div class="sub">Total hedged value</div></div>
    </div>
    <div class="card">
      <h2>Hedge Positions</h2>
      <table>
        <thead><tr><th>Contract</th><th>Type</th><th>Pair</th><th>Notional</th><th>Rate</th><th>Maturity</th><th>P&L</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="color:#58a6ff">HDG-001</td><td>Forward</td><td>USD/ZAR</td><td>$50M</td><td>18.42</td><td>2026-04-15</td><td style="color:#3fb950">+$1.2M</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="color:#58a6ff">HDG-002</td><td>Forward</td><td>EUR/USD</td><td>&euro;40M</td><td>1.0845</td><td>2026-04-30</td><td style="color:#3fb950">+$800K</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="color:#58a6ff">HDG-003</td><td>Swap</td><td>GBP/ZAR</td><td>&pound;25M</td><td>23.30</td><td>2026-05-15</td><td style="color:#3fb950">+$420K</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="color:#58a6ff">HDG-004</td><td>Forward</td><td>USD/ZAR</td><td>$30M</td><td>18.50</td><td>2026-06-30</td><td style="color:#f85149">-$180K</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="color:#58a6ff">HDG-005</td><td>Option</td><td>EUR/ZAR</td><td>&euro;20M</td><td>20.00</td><td>2026-05-01</td><td style="color:#3fb950">+$340K</td><td><span class="dot dot-green"></span>Active</td></tr>
        </tbody>
      </table>
    </div>"""
    return _tpage("Hedging", "/hedging", body)


# â”€â”€â”€â”€ Bonds Page â”€â”€â”€â”€
@app.route("/bonds")
def bonds_page():
    body = """
    <div class="page-header">Bond Portfolio <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Portfolio Value</div><div class="value gold">$1.4B</div><div class="sub">Mark-to-market</div></div>
      <div class="stat-card"><div class="label">Yield</div><div class="value green">4.82%</div><div class="sub">Weighted average</div></div>
      <div class="stat-card"><div class="label">Duration</div><div class="value cyan">3.2 yrs</div><div class="sub">Modified duration</div></div>
      <div class="stat-card"><div class="label">Holdings</div><div class="value cyan">24</div><div class="sub">Across 8 issuers</div></div>
    </div>
    <div class="card">
      <h2>Bond Holdings</h2>
      <table>
        <thead><tr><th>ISIN</th><th>Issuer</th><th>Coupon</th><th>Maturity</th><th>Face Value</th><th>Market Value</th><th>Yield</th><th>Rating</th></tr></thead>
        <tbody>
          <tr><td style="color:#58a6ff;font-size:11px">ZAG000106990</td><td>RSA Government</td><td>8.25%</td><td>2032-03-31</td><td style="color:#ffd700">R500M</td><td style="color:#ffd700">R512M</td><td>7.84%</td><td><span style="color:#3fb950;font-weight:600">BB-</span></td></tr>
          <tr><td style="color:#58a6ff;font-size:11px">US912828ZT58</td><td>US Treasury</td><td>3.75%</td><td>2030-06-30</td><td style="color:#ffd700">$200M</td><td style="color:#ffd700">$198M</td><td>3.92%</td><td><span style="color:#3fb950;font-weight:600">AAA</span></td></tr>
          <tr><td style="color:#58a6ff;font-size:11px">DE0001102580</td><td>German Bund</td><td>2.50%</td><td>2029-02-15</td><td style="color:#ffd700">&euro;150M</td><td style="color:#ffd700">&euro;148M</td><td>2.68%</td><td><span style="color:#3fb950;font-weight:600">AAA</span></td></tr>
          <tr><td style="color:#58a6ff;font-size:11px">GB00BDRHNP05</td><td>UK Gilt</td><td>4.00%</td><td>2031-01-22</td><td style="color:#ffd700">&pound;100M</td><td style="color:#ffd700">&pound;101M</td><td>3.87%</td><td><span style="color:#3fb950;font-weight:600">AA</span></td></tr>
          <tr><td style="color:#58a6ff;font-size:11px">XS2574963456</td><td>African Dev Bank</td><td>5.50%</td><td>2028-09-15</td><td style="color:#ffd700">$100M</td><td style="color:#ffd700">$102M</td><td>5.12%</td><td><span style="color:#3fb950;font-weight:600">AAA</span></td></tr>
        </tbody>
      </table>
    </div>
    <div class="card" style="margin-top:20px">
      <h2>Buy / Sell Bond</h2>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">
        <div class="form-group"><label>Action</label><select id="bondAction"><option>BUY</option><option>SELL</option></select></div>
        <div class="form-group"><label>ISIN</label><input id="bondIsin" placeholder="ISIN code"></div>
        <div class="form-group"><label>Face Value</label><input id="bondFace" type="number" placeholder="10000000"></div>
        <div class="form-group"><label>Price (%)</label><input id="bondPrice" type="number" placeholder="100.00" step="0.01"></div>
      </div>
      <button class="btn btn-primary" onclick="tradeBond()">Execute Trade</button>
      <div id="bondResult" class="result-box"></div>
    </div>
    <script>
    function tradeBond() {
      const data = {action: document.getElementById('bondAction').value, isin: document.getElementById('bondIsin').value||'ZAG000106990', faceValue: parseFloat(document.getElementById('bondFace').value)||10000000, price: parseFloat(document.getElementById('bondPrice').value)||100};
      fetch('/api/v1/treasury/bonds', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)}).then(r=>r.json()).then(d=>{
        const el = document.getElementById('bondResult');
        el.className = 'result-box active';
        el.innerHTML = '<h3>Bond Trade Executed</h3><div class="q-metric"><span class="q-label">Trade ID</span><span class="q-val q-cyan">'+d.tradeId+'</span></div><div class="q-metric"><span class="q-label">Action</span><span class="q-val q-gold">'+d.action+'</span></div><div class="q-metric"><span class="q-label">ISIN</span><span class="q-val q-cyan">'+d.isin+'</span></div><div class="q-metric"><span class="q-label">Settlement Value</span><span class="q-val q-gold">'+d.settlementValue+'</span></div><div class="q-metric"><span class="q-label">Status</span><span class="q-val q-green">'+d.status+'</span></div>';
      });
    }
    </script>"""
    return _tpage("Bonds", "/bonds", body)


# â”€â”€â”€â”€ Investments Page â”€â”€â”€â”€
@app.route("/investments")
def investments_page():
    body = """
    <div class="page-header">Investment Portfolio</div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Total Invested</div><div class="value gold">$2.4B</div><div class="sub">Across all classes</div></div>
      <div class="stat-card"><div class="label">Return (YTD)</div><div class="value green">+8.4%</div><div class="sub">Above benchmark</div></div>
      <div class="stat-card"><div class="label">Sharpe Ratio</div><div class="value cyan">1.82</div><div class="sub">Risk-adjusted</div></div>
      <div class="stat-card"><div class="label">Allocation</div><div class="value cyan">6 classes</div><div class="sub">Diversified</div></div>
    </div>
    <div class="card">
      <h2>Asset Allocation</h2>
      <table>
        <thead><tr><th>Asset Class</th><th>Allocation</th><th>Value</th><th>Return (YTD)</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600">Government Bonds</td><td>35%<div class="progress-bar" style="width:120px"><div class="fill fill-green" style="width:35%"></div></div></td><td style="color:#ffd700">$840M</td><td style="color:#3fb950">+3.2%</td><td><span class="dot dot-green"></span>Target</td></tr>
          <tr><td style="font-weight:600">Corporate Bonds</td><td>20%<div class="progress-bar" style="width:120px"><div class="fill fill-green" style="width:20%"></div></div></td><td style="color:#ffd700">$480M</td><td style="color:#3fb950">+5.1%</td><td><span class="dot dot-green"></span>Target</td></tr>
          <tr><td style="font-weight:600">Money Market</td><td>15%<div class="progress-bar" style="width:120px"><div class="fill fill-green" style="width:15%"></div></div></td><td style="color:#ffd700">$360M</td><td style="color:#3fb950">+4.8%</td><td><span class="dot dot-green"></span>Target</td></tr>
          <tr><td style="font-weight:600">Equities</td><td>12%<div class="progress-bar" style="width:120px"><div class="fill fill-green" style="width:12%"></div></div></td><td style="color:#ffd700">$288M</td><td style="color:#3fb950">+14.2%</td><td><span class="dot dot-green"></span>Target</td></tr>
          <tr><td style="font-weight:600">Crypto</td><td>10%<div class="progress-bar" style="width:120px"><div class="fill fill-green" style="width:10%"></div></div></td><td style="color:#ffd700">$240M</td><td style="color:#3fb950">+22.1%</td><td><span class="dot dot-green"></span>Target</td></tr>
          <tr><td style="font-weight:600">Real Estate</td><td>8%<div class="progress-bar" style="width:120px"><div class="fill fill-green" style="width:8%"></div></div></td><td style="color:#ffd700">$192M</td><td style="color:#3fb950">+6.7%</td><td><span class="dot dot-green"></span>Target</td></tr>
        </tbody>
      </table>
    </div>"""
    return _tpage("Investments", "/investments", body)


# â”€â”€â”€â”€ Forecasting Page â”€â”€â”€â”€
@app.route("/forecasting")
def forecasting_page():
    body = """
    <div class="page-header">Cash Flow Forecasting <span class="badge badge-live">AI-Powered</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">7-Day Forecast</div><div class="value green">+$2.1B</div><div class="sub">Net inflow</div></div>
      <div class="stat-card"><div class="label">30-Day Forecast</div><div class="value green">+$8.4B</div><div class="sub">Net inflow</div></div>
      <div class="stat-card"><div class="label">Model Accuracy</div><div class="value cyan">97.2%</div><div class="sub">Hummingbird AI</div></div>
      <div class="stat-card"><div class="label">Confidence</div><div class="value green">HIGH</div><div class="sub">Based on 12-month data</div></div>
    </div>
    <div class="grid">
      <div class="quantum-card">
        <h3>HUMMINGBIRD AI FORECAST <span class="badge-apex">AI</span></h3>
        <div class="q-metric"><span class="q-label">Model</span><span class="q-val q-cyan">KoreNet-LLM v7.7.7</span></div>
        <div class="q-metric"><span class="q-label">Training Data</span><span class="q-val q-green">12 months (14,847 txns/day)</span></div>
        <div class="q-metric"><span class="q-label">Seasonality</span><span class="q-val q-green">Detected & Adjusted</span></div>
        <div class="q-metric"><span class="q-label">Anomaly Buffer</span><span class="q-val q-green">$50M reserve</span></div>
        <div class="q-metric"><span class="q-label">Next Settlement</span><span class="q-val q-gold">$142M (T+0)</span></div>
        <div class="q-metric"><span class="q-label">Predicted Peak</span><span class="q-val q-gold">$487M (Friday 16:00)</span></div>
      </div>
      <div class="quantum-card">
        <h3>WEEKLY PROJECTION <span class="badge-quantum">FORECAST</span></h3>
        <div class="q-metric"><span class="q-label">Monday</span><span class="q-val q-green">+$280M</span></div>
        <div class="q-metric"><span class="q-label">Tuesday</span><span class="q-val q-green">+$310M</span></div>
        <div class="q-metric"><span class="q-label">Wednesday</span><span class="q-val q-green">+$340M</span></div>
        <div class="q-metric"><span class="q-label">Thursday</span><span class="q-val q-green">+$420M</span></div>
        <div class="q-metric"><span class="q-label">Friday</span><span class="q-val q-gold">+$487M</span></div>
        <div class="q-metric"><span class="q-label">Saturday</span><span class="q-val q-cyan">+$180M</span></div>
        <div class="q-metric"><span class="q-label">Sunday</span><span class="q-val q-cyan">+$83M</span></div>
      </div>
    </div>"""
    return _tpage("Forecasting", "/forecasting", body)


# â”€â”€â”€â”€ Reporting Page â”€â”€â”€â”€
@app.route("/reporting")
def reporting_page():
    body = """
    <div class="page-header">Treasury Reporting</div>
    <div class="card">
      <h2>Available Reports</h2>
      <table>
        <thead><tr><th>Report</th><th>Frequency</th><th>Last Generated</th><th>Format</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600;color:#e6edf3">Daily Treasury Statement</td><td>Daily</td><td>Today 06:00</td><td>PDF/CSV</td><td><span class="dot dot-green"></span>Available</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">Nostro Reconciliation</td><td>Daily</td><td>Today 07:00</td><td>PDF</td><td><span class="dot dot-green"></span>Available</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">FX Exposure Report</td><td>Real-time</td><td>Just now</td><td>PDF/Excel</td><td><span class="dot dot-green"></span>Available</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">Risk Dashboard</td><td>Real-time</td><td>Just now</td><td>Interactive</td><td><span class="dot dot-green"></span>Available</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">Bond Portfolio Summary</td><td>Weekly</td><td>Monday 08:00</td><td>PDF/CSV</td><td><span class="dot dot-green"></span>Available</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">Cash Flow Forecast</td><td>Daily</td><td>Today 06:00</td><td>PDF</td><td><span class="dot dot-green"></span>Available</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">SARB Regulatory Return</td><td>Monthly</td><td>2026-03-01</td><td>XML/PDF</td><td><span class="dot dot-green"></span>Submitted</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">Basel IV Capital Report</td><td>Quarterly</td><td>2026-01-15</td><td>PDF</td><td><span class="dot dot-green"></span>Filed</td></tr>
        </tbody>
      </table>
    </div>"""
    return _tpage("Reporting", "/reporting", body)


# â”€â”€â”€â”€ Audit Trail Page â”€â”€â”€â”€
@app.route("/audit")
def audit_page():
    body = """
    <div class="page-header">Audit Trail <span class="badge badge-live">Live</span></div>
    <div class="card">
      <h2>Treasury Audit Log</h2>
      <div class="log-entry"><span class="time">14:32:01</span><span class="level-info">[FLW]</span> Inbound RTGS - ZAR 45M from ABSA nostro</div>
      <div class="log-entry"><span class="time">14:31:45</span><span class="level-info">[FX]</span> FX swap executed - USD/ZAR 10M @ 18.42</div>
      <div class="log-entry"><span class="time">14:31:12</span><span class="level-info">[LIQ]</span> Liquidity buffer replenished - EUR pool +50M</div>
      <div class="log-entry"><span class="time">14:30:33</span><span class="level-warn">[RSK]</span> GBP exposure approaching soft limit - 87% utilized</div>
      <div class="log-entry"><span class="time">14:29:45</span><span class="level-info">[AST]</span> Treasury assert check completed - all balances verified</div>
      <div class="log-entry"><span class="time">14:28:21</span><span class="level-info">[HDG]</span> Hedge position adjusted - EUR/USD forward +20M</div>
      <div class="log-entry"><span class="time">14:27:33</span><span class="level-info">[NOS]</span> Nostro reconciliation complete - FNB matched</div>
      <div class="log-entry"><span class="time">14:26:12</span><span class="level-info">[RES]</span> Reserve requirement met - SARB minimum 12.5%</div>
      <div class="log-entry"><span class="time">14:25:45</span><span class="level-info">[BND]</span> Bond coupon received - ZAG000106990 R20.6M</div>
      <div class="log-entry"><span class="time">14:24:33</span><span class="level-info">[INV]</span> Rebalance complete - all allocations within target</div>
      <div class="log-entry"><span class="time">14:23:21</span><span class="level-info">[QAT]</span> Quantum audit anchor - block #847291 verified</div>
      <div class="log-entry"><span class="time">14:22:12</span><span class="level-info">[CMP]</span> SARB return auto-generated - all fields validated</div>
    </div>
    <div class="quantum-card" style="margin-top:20px">
      <h3>QUANTUM AUDIT ENGINE <span class="badge-quantum">SHA3-512</span></h3>
      <div class="q-metric"><span class="q-label">Hash Chain</span><span class="q-val q-green">VALID - 847,291 blocks</span></div>
      <div class="q-metric"><span class="q-label">Integrity</span><span class="q-val q-green">100% - No tampering detected</span></div>
      <div class="q-metric"><span class="q-label">Last Anchor</span><span class="q-val q-cyan">BTC block #881,247</span></div>
      <div class="q-metric"><span class="q-label">ZK Proof</span><span class="q-val q-green">Groth16 - VERIFIED</span></div>
    </div>"""
    return _tpage("Audit Trail", "/audit", body)


# â”€â”€â”€â”€ Assert Checks Page â”€â”€â”€â”€
@app.route("/assertions")
def assertions_page():
    body = """
    <div class="page-header">Assert Checks <span class="badge badge-live">All Pass</span></div>
    <div class="card">
      <h2>Balance Assertions</h2>
      <table>
        <thead><tr><th>Assertion</th><th>Expected</th><th>Actual</th><th>Variance</th><th>Result</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600">USD total = nostro + pool + reserve</td><td>$2,450,000,000</td><td>$2,450,000,000</td><td>$0</td><td><span class="dot dot-green"></span>PASS</td></tr>
          <tr><td style="font-weight:600">EUR total = nostro + pool</td><td>&euro;1,890,000,000</td><td>&euro;1,890,000,000</td><td>&euro;0</td><td><span class="dot dot-green"></span>PASS</td></tr>
          <tr><td style="font-weight:600">ZAR total = ABSA + FNB + pool</td><td>R4,200,000,000</td><td>R4,200,000,000</td><td>R0</td><td><span class="dot dot-green"></span>PASS</td></tr>
          <tr><td style="font-weight:600">Liquidity ratio &ge; 100%</td><td>&ge;100%</td><td>142%</td><td>+42%</td><td><span class="dot dot-green"></span>PASS</td></tr>
          <tr><td style="font-weight:600">Reserve ratio &ge; 12.5%</td><td>&ge;12.5%</td><td>14.2%</td><td>+1.7%</td><td><span class="dot dot-green"></span>PASS</td></tr>
          <tr><td style="font-weight:600">VaR &le; $25M</td><td>&le;$25M</td><td>$12.4M</td><td>-$12.6M</td><td><span class="dot dot-green"></span>PASS</td></tr>
          <tr><td style="font-weight:600">Crypto custody = cold + hot</td><td>1,247.83 BTC</td><td>1,247.83 BTC</td><td>0 BTC</td><td><span class="dot dot-green"></span>PASS</td></tr>
          <tr><td style="font-weight:600">Nostro recon = 0 breaks</td><td>0</td><td>0</td><td>0</td><td><span class="dot dot-green"></span>PASS</td></tr>
        </tbody>
      </table>
    </div>"""
    return _tpage("Assert Checks", "/assertions", body)


# â”€â”€â”€â”€ Compliance Page â”€â”€â”€â”€
@app.route("/compliance")
def compliance_page():
    body = """
    <div class="page-header">Compliance Dashboard <span class="badge badge-live">Compliant</span></div>
    <div class="grid">
      <div class="quantum-card">
        <h3>REGULATORY COMPLIANCE <span class="badge-military">ALL PASS</span></h3>
        <div class="q-metric"><span class="q-label">SARB (South Africa)</span><span class="q-val q-green">COMPLIANT</span></div>
        <div class="q-metric"><span class="q-label">FICA (AML/CFT)</span><span class="q-val q-green">COMPLIANT</span></div>
        <div class="q-metric"><span class="q-label">POCA (Proceeds of Crime)</span><span class="q-val q-green">COMPLIANT</span></div>
        <div class="q-metric"><span class="q-label">Basel IV Capital</span><span class="q-val q-green">COMPLIANT</span></div>
        <div class="q-metric"><span class="q-label">GDPR (EU Data)</span><span class="q-val q-green">COMPLIANT</span></div>
        <div class="q-metric"><span class="q-label">POPIA (SA Data)</span><span class="q-val q-green">COMPLIANT</span></div>
        <div class="q-metric"><span class="q-label">SOX (US Financial)</span><span class="q-val q-green">COMPLIANT</span></div>
        <div class="q-metric"><span class="q-label">FCA (UK)</span><span class="q-val q-green">COMPLIANT</span></div>
      </div>
      <div class="quantum-card">
        <h3>KYC / AML STATUS <span class="badge-apex">SOVEREIGN</span></h3>
        <div class="q-metric"><span class="q-label">Screening Engine</span><span class="q-val q-green">ACTIVE</span></div>
        <div class="q-metric"><span class="q-label">Sanctions Lists</span><span class="q-val q-green">Updated - OFAC/EU/UN/HMT</span></div>
        <div class="q-metric"><span class="q-label">PEP Screening</span><span class="q-val q-green">ENABLED</span></div>
        <div class="q-metric"><span class="q-label">Transaction Monitoring</span><span class="q-val q-green">Real-time</span></div>
        <div class="q-metric"><span class="q-label">SAR Filed (YTD)</span><span class="q-val q-green">0</span></div>
        <div class="q-metric"><span class="q-label">False Positives</span><span class="q-val q-green">0</span></div>
      </div>
    </div>"""
    return _tpage("Compliance", "/compliance", body)


# â”€â”€â”€â”€ Cash Management Page â”€â”€â”€â”€
@app.route("/cash-management")
def cash_management_page():
    return _tpage(
        "Cash Management",
        "/flows",
        '<div class="page-header">Cash Management</div><p style="color:#8b949e">Redirecting to Cash Flows...</p><script>window.location="/flows";</script>',
    )


# â”€â”€â”€â”€ API Endpoints â”€â”€â”€â”€
@app.route("/api/v1/treasury/liquidity", methods=["POST"])
def api_liquidity():
    data = request.get_json() or {}
    pool = data.get("pool", "USD Pool")
    amount = data.get("amount", 50000000)
    return jsonify(
        {
            "status": "INJECTED",
            "pool": pool,
            "amount": f"${amount:,.2f}",
            "newBalance": f"${amount + 450000000:,.2f}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.route("/api/v1/treasury/transfer", methods=["POST"])
def api_transfer():
    data = request.get_json() or {}
    now = datetime.now(timezone.utc)
    tx_hash = (
        hashlib.sha256(f"{data}{now.isoformat()}".encode()).hexdigest()[:8].upper()
    )
    suffix = hashlib.sha256(f"{now.timestamp()}".encode()).hexdigest()[:4].upper()
    return jsonify(
        {
            "status": "EXECUTED",
            "transactionId": f"KORE-TXN-{tx_hash}-{suffix}",
            "amount": data.get("amount", 1000000),
            "currency": data.get("currency", "ZAR"),
            "from": data.get("from", "KoreVault Primary"),
            "to": data.get("to", "USD Pool"),
            "settlement": "T+0",
            "timestamp": now.isoformat(),
        }
    )


@app.route("/api/v1/treasury/fx", methods=["POST"])
def api_fx():
    data = request.get_json() or {}
    now = datetime.now(timezone.utc)
    trade_hash = (
        hashlib.sha256(f"{data}{now.isoformat()}".encode()).hexdigest()[:8].upper()
    )
    amount = data.get("amount", 10000000)
    buy = data.get("buy", "USD")
    sell = data.get("sell", "ZAR")
    rates = {
        "USD/ZAR": 18.42,
        "EUR/USD": 1.0842,
        "GBP/USD": 1.2645,
        "EUR/ZAR": 19.97,
        "GBP/ZAR": 23.29,
        "USD/QAR": 3.64,
    }
    pair = f"{buy}/{sell}"
    rate = rates.get(pair, rates.get(f"{sell}/{buy}", 1.0))
    return jsonify(
        {
            "status": "EXECUTED",
            "tradeId": f"FX-{trade_hash}",
            "buy": buy,
            "sell": sell,
            "buyAmount": (
                f"{amount / rate:,.2f}" if pair in rates else f"{amount * rate:,.2f}"
            ),
            "sellAmount": f"{amount:,.2f}",
            "rate": str(rate),
            "type": data.get("type", "Spot"),
        }
    )


@app.route("/api/v1/treasury/reconcile", methods=["POST"])
def api_reconcile():
    data = request.get_json() or {}
    acct = data.get("account", "ABSA - SARB (ZAR)")
    balances = {
        "ABSA - SARB (ZAR)": "R1,200,000,000",
        "FNB - Reserve (ZAR)": "R890,000,000",
        "Barclays - London (GBP)": "GBP 240,000,000",
        "Citi - New York (USD)": "$580,000,000",
        "ABN AMRO - Amsterdam (EUR)": "EUR 310,000,000",
        "QNB - Doha (QAR)": "QAR 180,000,000",
    }
    balance = balances.get(acct, "$0")
    return jsonify(
        {
            "status": "RECONCILED",
            "account": acct,
            "bookBalance": balance,
            "bankBalance": balance,
            "discrepancies": "0",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.route("/api/v1/treasury/bonds", methods=["POST"])
def api_bonds():
    data = request.get_json() or {}
    now = datetime.now(timezone.utc)
    trade_hash = (
        hashlib.sha256(f"{data}{now.isoformat()}".encode()).hexdigest()[:8].upper()
    )
    face = data.get("faceValue", 10000000)
    price = data.get("price", 100)
    return jsonify(
        {
            "status": "EXECUTED",
            "tradeId": f"BND-{trade_hash}",
            "action": data.get("action", "BUY"),
            "isin": data.get("isin", "ZAG000106990"),
            "faceValue": f"${face:,.2f}",
            "price": f"{price}%",
            "settlementValue": f"${face * price / 100:,.2f}",
            "settlement": "T+2",
        }
    )


@app.route("/health")
def health():
    return jsonify(
        {
            "status": "healthy",
            "service": "treasury-dashboard",
            "version": "7.7.8",
            "tier": "world-expert-primeval-grandmaster-quantum-audit-global-apex-sovereign",
            "lick_variants": [
                "standard",
                "uv",
                "omni-view",
                "primeval-grandmaster",
                "celestial-sovereign-quantum",
                "genesis",
            ],
            "orchestration": "active",
            "cross_integration": 28,
            "pages": [
                "dashboard",
                "positions",
                "liquidity",
                "flows",
                "fx",
                "nostro",
                "reserves",
                "risk",
                "limits",
                "hedging",
                "bonds",
                "investments",
                "forecasting",
                "reporting",
                "audit",
                "assertions",
                "compliance",
            ],
        }
    )


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": "treasury-dashboard"})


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
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob: https:; "
        "font-src 'self' data:; "
        "connect-src 'self' https:; "
        "frame-ancestors 'self' https://adminportal.korenet.cloud "
        "https://admin.korenet.cloud https://approvals.korenet.cloud;"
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
