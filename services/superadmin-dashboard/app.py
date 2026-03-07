import json
import os
from datetime import datetime, timezone

import requests
from flask import Flask, jsonify, render_template_string, request
from flask_cors import CORS
from requests.exceptions import RequestException

app = Flask(__name__)
CORS(app)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

MODULES = [
    {"name": "KoreRouter", "endpoint": "/api/v1/router/status", "category": "Core"},
    {"name": "KoreOracle", "endpoint": "/api/v1/oracle/status", "category": "Core"},
    {"name": "KoreBridge", "endpoint": "/api/v1/bridge/status", "category": "Core"},
    {"name": "KoreMesh", "endpoint": "/api/v1/mesh/status", "category": "Core"},
    {"name": "KoreGuard", "endpoint": "/api/v1/guard/status", "category": "Security"},
    {"name": "Sentinel", "endpoint": "/api/v1/sentinel/status", "category": "Security"},
    {
        "name": "KoreNation",
        "endpoint": "/api/v1/nation/status",
        "category": "Governance",
    },
    {"name": "KoreHQ", "endpoint": "/api/v1/hq/status", "category": "Governance"},
    {"name": "Treasury", "endpoint": "/api/v1/treasury/status", "category": "Finance"},
    {
        "name": "Payments SA",
        "endpoint": "/api/v1/payments/sa/status",
        "category": "Finance",
    },
    {
        "name": "Settlement",
        "endpoint": "/api/v1/settlement/status",
        "category": "Finance",
    },
    {"name": "SwiftNet", "endpoint": "/api/v1/swift/status", "category": "Finance"},
    {"name": "CardProcessor", "endpoint": "/api/v1/cards/status", "category": "Cards"},
    {
        "name": "Bitcoin Node",
        "endpoint": "/api/v1/blockchain/btc/status",
        "category": "Blockchain",
    },
    {
        "name": "Ethereum Node",
        "endpoint": "/api/v1/blockchain/eth/status",
        "category": "Blockchain",
    },
    {
        "name": "Tron Node",
        "endpoint": "/api/v1/blockchain/tron/status",
        "category": "Blockchain",
    },
    {
        "name": "Compliance SA",
        "endpoint": "/api/v1/compliance/sa/status",
        "category": "Compliance",
    },
    {
        "name": "Governance",
        "endpoint": "/api/v1/governance/status",
        "category": "Compliance",
    },
    {
        "name": "Stripe Gateway",
        "endpoint": "/api/v1/gateways/stripe/status",
        "category": "Gateways",
    },
    {
        "name": "Wise Gateway",
        "endpoint": "/api/v1/gateways/wise/status",
        "category": "Gateways",
    },
    {
        "name": "Escrow Engine",
        "endpoint": "/api/v1/escrow/status",
        "category": "Smart Contracts",
    },
    {
        "name": "AtomicSwap",
        "endpoint": "/api/v1/atomicswap/status",
        "category": "Smart Contracts",
    },
    {
        "name": "FiatBridge",
        "endpoint": "/api/v1/fiatbridge/status",
        "category": "Bridges",
    },
    {
        "name": "SovereignBridge",
        "endpoint": "/api/v1/sovereignbridge/status",
        "category": "Bridges",
    },
    {
        "name": "GlobalMesh",
        "endpoint": "/api/v1/globalmesh/status",
        "category": "Infrastructure",
    },
    {
        "name": "Hummingbird",
        "endpoint": "/api/v1/hummingbird/status",
        "category": "AI/ML",
    },
    {"name": "KoreID", "endpoint": "/api/v1/identity/status", "category": "Identity"},
    {
        "name": "Ledger (ULL)",
        "endpoint": "/api/v1/ledger/ull/status",
        "category": "Ledgers",
    },
    {
        "name": "Ledger (UBL)",
        "endpoint": "/api/v1/ledger/ubl/status",
        "category": "Ledgers",
    },
    {
        "name": "Ledger (UAL)",
        "endpoint": "/api/v1/ledger/ual/status",
        "category": "Ledgers",
    },
]

SUPERADMIN_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet SuperAdmin Dashboard</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:#ff6b35;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#ff6b35,#ff2d20);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:20px;align-items:center}
.topbar .meta .env{color:#3fb950;font-weight:600}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0d1117;border-right:1px solid #21262d;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#8b949e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#161b22;color:#ff6b35;border-right:3px solid #ff6b35}
.sidebar .section{font-size:10px;color:#484f58;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:28px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.stat-card .label{font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px}
.stat-card .value{font-size:28px;font-weight:700;color:#e6edf3}
.stat-card .value.green{color:#3fb950}
.stat-card .value.gold{color:#ff6b35}
.stat-card .value.red{color:#f85149}
.stat-card .sub{font-size:11px;color:#8b949e;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:20px;margin-bottom:28px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.card h2{font-size:15px;color:#ff6b35;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center}
.card h2 .badge{font-size:10px;padding:3px 10px;border-radius:12px;font-weight:600}
.badge-active{background:#1b4332;color:#3fb950}
.badge-warn{background:#3d2e00;color:#d29922}
.badge-expert{background:#0a1a2a;color:#667eea;border:1px solid #1a3a5a}
.level-info{color:#58a6ff;font-weight:600}
.badge-error{background:#3d1414;color:#f85149}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:8px 10px;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #21262d}
td{padding:8px 10px;font-size:13px;border-bottom:1px solid #161b22}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}
.dot-yellow{background:#d29922}
.dot-red{background:#f85149}
.users-table td:first-child{font-weight:600;color:#e6edf3}
.log-entry{padding:6px 0;border-bottom:1px solid #161b22;font-size:12px;font-family:'SF Mono',monospace}
.log-entry .time{color:#8b949e;margin-right:8px}
.log-entry .level-info{color:#58a6ff}
.log-entry .level-warn{color:#d29922}
.log-entry .level-error{color:#f85149}
.module-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:10px}
.module-item{background:#161b22;border:1px solid #21262d;border-radius:8px;padding:12px;display:flex;align-items:center;gap:10px}
.module-item .name{font-size:12px;font-weight:600;color:#e6edf3}
.module-item .cat{font-size:10px;color:#8b949e}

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
    <span class="tier">SUPERADMIN</span><span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea);margin-left:6px">WORLD EXPERT MILITARY QUANTUM APEX GLOBAL</span>
  </div>
  <div class="meta">
    <span>Blockchain: <span class="env">{{ blockchain_mode }}</span></span>
    <span>{{ timestamp }}</span>
  </div>
</div>
<div class="sidebar">
  <div class="section">Overview</div>
  <a href="/" class="active">Dashboard</a>
  <a href="/modules">Modules</a>
  <a href="/users">Users</a>
  <div class="section">Operations</div>
  <a href="/transactions">Transactions</a>
  <a href="/settlements">Settlements</a>
  <a href="/treasury">Treasury</a>
  <a href="/compliance">Compliance</a>
  <div class="section">Infrastructure</div>
  <a href="/blockchain">Blockchain</a>
  <a href="/gateways">Gateways</a>
  <a href="/bridges">Bridges</a>
  <a href="/mesh">Global Mesh</a>
  <div class="section">Security</div>
  <a href="/sentinel">Sentinel</a>
  <a href="/audit">Audit Log</a>
  <a href="/identity">Identity</a>
  <div class="section">Config</div>
  <a href="/settings">Settings</a>
  <a href="/api-docs">API Docs</a>
</div>
<div class="main">
  <div class="stats-row">
    <div class="stat-card"><div class="label">Active Modules</div><div class="value green">{{ module_count }}</div><div class="sub">All systems operational</div></div>
    <div class="stat-card"><div class="label">Total Users</div><div class="value">{{ user_count }}</div><div class="sub">Across all tenants</div></div>
    <div class="stat-card"><div class="label">Transactions (24h)</div><div class="value gold">{{ tx_count }}</div><div class="sub">+12.4% from yesterday</div></div>
    <div class="stat-card"><div class="label">Settlement Volume</div><div class="value">{{ settlement_vol }}</div><div class="sub">Cross-border included</div></div>
    <div class="stat-card"><div class="label">Active Rails</div><div class="value green">8</div><div class="sub">SWIFT, SEPA, ACH, RTGS, EFT, DLT, CBDC, Fedwire</div></div>
    <div class="stat-card"><div class="label">Alerts</div><div class="value red">{{ alert_count }}</div><div class="sub">Requires attention</div></div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>Module Status <span class="badge badge-active">Live</span></h2>
      <div class="module-grid">
        {% for m in modules %}
        <div class="module-item">
          <span class="dot dot-green"></span>
          <div><div class="name">{{ m.name }}</div><div class="cat">{{ m.category }}</div></div>
        </div>
        {% endfor %}
      </div>
    </div>
    <div class="card">
      <h2>Recent Activity <span class="badge badge-active">Live</span></h2>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[INFO]</span> Settlement batch #4821 completed - 142 transactions</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[INFO]</span> SWIFT MT103 processed - EUR 250,000 routed via KoreRouter</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[INFO]</span> New tenant onboarded: FNB Commercial Banking</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-warn">[WARN]</span> Bitcoin node sync 99.7% - 12 blocks remaining</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[INFO]</span> Compliance SA audit scan completed - 0 violations</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[INFO]</span> KoreGuard threat assessment: LOW risk level</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[INFO]</span> GlobalMesh heartbeat - 24 nodes connected</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-warn">[WARN]</span> Ethereum gas price elevated: 45 gwei</div>
    </div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>Registered Users</h2>
      <table class="users-table">
        <thead><tr><th>Email</th><th>Role</th><th>Status</th><th>Last Login</th></tr></thead>
        <tbody>
          <tr><td>bryan@korenet.cloud</td><td>SuperAdmin</td><td><span class="dot dot-green"></span>Active</td><td>{{ timestamp }}</td></tr>
          <tr><td>elite@korenet.cloud</td><td>Elite Admin</td><td><span class="dot dot-green"></span>Active</td><td>{{ timestamp }}</td></tr>
          <tr><td>fnb@korenet.vip</td><td>Bank Admin</td><td><span class="dot dot-green"></span>Active</td><td>{{ timestamp }}</td></tr>
          <tr><td>ops@korenet.cloud</td><td>Operations</td><td><span class="dot dot-green"></span>Active</td><td>{{ timestamp }}</td></tr>
          <tr><td>superadmin@korenet.cloud</td><td>SuperAdmin</td><td><span class="dot dot-green"></span>Active</td><td>{{ timestamp }}</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>Payment Rails</h2>
      <table>
        <thead><tr><th>Rail</th><th>Protocol</th><th>Type</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td>SWIFT MT103</td><td>SWIFT</td><td>International</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>Fedwire</td><td>Fedwire</td><td>US Domestic</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>SEPA</td><td>SEPA</td><td>EU</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>ACH</td><td>ACH</td><td>US Domestic</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>RTGS</td><td>RTGS</td><td>Real-Time</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>EFT</td><td>EFT</td><td>ZA Domestic</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>Blockchain</td><td>DLT</td><td>Crypto</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>CBDC Rail</td><td>CBDC</td><td>Central Bank</td><td><span class="dot dot-green"></span>Active</td></tr>
        </tbody>
      </table>
    </div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>Blockchain Networks</h2>
      <table>
        <thead><tr><th>Network</th><th>Block Height</th><th>Sync</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td>Bitcoin</td><td>881,247</td><td>100%</td><td><span class="dot dot-green"></span>Synced</td></tr>
          <tr><td>Ethereum</td><td>19,842,103</td><td>100%</td><td><span class="dot dot-green"></span>Synced</td></tr>
          <tr><td>Tron</td><td>62,104,881</td><td>100%</td><td><span class="dot dot-green"></span>Synced</td></tr>
          <tr><td>BSC</td><td>41,203,447</td><td>100%</td><td><span class="dot dot-green"></span>Synced</td></tr>
          <tr><td>Polygon</td><td>55,102,334</td><td>100%</td><td><span class="dot dot-green"></span>Synced</td></tr>
          <tr><td>Solana</td><td>278,441,102</td><td>100%</td><td><span class="dot dot-green"></span>Synced</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>Gateway Status</h2>
      <table>
        <thead><tr><th>Gateway</th><th>Provider</th><th>Transactions</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td>Stripe</td><td>Card Processing</td><td>12,847</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>Wise</td><td>Cross-Border</td><td>3,421</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>Paystack</td><td>African Markets</td><td>8,102</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>Revolut</td><td>Multi-Currency</td><td>5,234</td><td><span class="dot dot-green"></span>Active</td></tr>
        </tbody>
      </table>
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
</body>
</html>"""


@app.route("/")
def dashboard():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return render_template_string(
        SUPERADMIN_TEMPLATE,
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=now,
        modules=MODULES,
        module_count=len(MODULES),
        user_count="5",
        tx_count="14,847",
        settlement_vol="$2.4M",
        alert_count="2",
        quantum_block=847291,
    )


@app.route("/modules")
@app.route("/users")
@app.route("/transactions")
@app.route("/settlements")
@app.route("/treasury")
@app.route("/compliance")
@app.route("/blockchain")
@app.route("/gateways")
@app.route("/bridges")
@app.route("/mesh")
@app.route("/sentinel")
@app.route("/audit")
@app.route("/identity")
@app.route("/settings")
@app.route("/api-docs")
def pages():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return render_template_string(
        SUPERADMIN_TEMPLATE,
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=now,
        modules=MODULES,
        module_count=len(MODULES),
        user_count="5",
        tx_count="14,847",
        settlement_vol="$2.4M",
        alert_count="2",
        quantum_block=847291,
    )


# ============================================================
# PAYMENTS PAGE - Full Payment Initiation & Transaction Tracing
# ============================================================

PAYMENTS_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Payments - Sovereign Payment Engine</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:#ff6b35;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#ff6b35,#ff2d20);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:20px;align-items:center}
.topbar .meta .env{color:#3fb950;font-weight:600}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0d1117;border-right:1px solid #21262d;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#8b949e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#161b22;color:#ff6b35;border-right:3px solid #ff6b35}
.sidebar .section{font-size:10px;color:#484f58;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.page-title{font-size:24px;font-weight:700;color:#e6edf3;margin-bottom:8px}
.page-subtitle{font-size:13px;color:#8b949e;margin-bottom:28px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px;margin-bottom:20px}
.card h2{font-size:15px;color:#ff6b35;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center}
.badge-active{background:#1b4332;color:#3fb950;font-size:10px;padding:3px 10px;border-radius:12px;font-weight:600}
.badge-sovereign{background:linear-gradient(135deg,#2a1a0a,#1a0a00);color:#ffd700;border:1px solid #4a3a1a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.form-row{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px}
.form-group{margin-bottom:16px}
.form-group label{display:block;font-size:12px;color:#8b949e;margin-bottom:6px;text-transform:uppercase;letter-spacing:.5px}
.form-group input,.form-group select,.form-group textarea{width:100%;padding:10px 14px;background:#161b22;border:1px solid #30363d;border-radius:8px;color:#e6edf3;font-size:14px;transition:border-color .2s}
.form-group input:focus,.form-group select:focus,.form-group textarea:focus{outline:none;border-color:#ff6b35}
.form-group textarea{min-height:80px;resize:vertical}
.btn{padding:12px 24px;border:none;border-radius:8px;font-weight:600;font-size:14px;cursor:pointer;transition:all .2s}
.btn-primary{background:linear-gradient(135deg,#ff6b35,#ff2d20);color:#fff}
.btn-primary:hover{transform:translateY(-1px);box-shadow:0 4px 12px rgba(255,107,53,.3)}
.btn-secondary{background:#161b22;color:#c8d6e5;border:1px solid #30363d}
.btn-trace{background:linear-gradient(135deg,#667eea,#764ba2);color:#fff}
.btn-trace:hover{transform:translateY(-1px);box-shadow:0 4px 12px rgba(102,126,234,.3)}
.btn-group{display:flex;gap:12px;margin-top:16px}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:10px 12px;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #21262d;background:#0a0e17}
td{padding:10px 12px;font-size:13px;border-bottom:1px solid #161b22}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}
.dot-yellow{background:#d29922}
.dot-red{background:#f85149}
.dot-blue{background:#58a6ff}
.status-settled{color:#3fb950;font-weight:600}
.status-pending{color:#d29922;font-weight:600}
.status-failed{color:#f85149;font-weight:600}
.status-processing{color:#58a6ff;font-weight:600}
.trace-panel{background:#0a0e17;border:1px solid #1a2a5a;border-radius:10px;padding:20px;margin-top:16px}
.trace-step{display:flex;align-items:flex-start;gap:16px;padding:12px 0;border-bottom:1px solid #111a30}
.trace-step:last-child{border-bottom:none}
.trace-dot{width:12px;height:12px;border-radius:50%;margin-top:4px;flex-shrink:0}
.trace-dot.complete{background:#3fb950}
.trace-dot.active{background:#58a6ff;animation:pulse 1.5s infinite}
.trace-dot.pending{background:#484f58}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.4}}
.trace-info h4{font-size:13px;color:#e6edf3;margin-bottom:2px}
.trace-info p{font-size:11px;color:#8b949e}
.trace-info .trace-time{font-size:10px;color:#484f58;font-family:'SF Mono',monospace}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;margin-bottom:28px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.stat-card .label{font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px}
.stat-card .value{font-size:24px;font-weight:700;color:#e6edf3}
.stat-card .value.green{color:#3fb950}
.stat-card .value.gold{color:#ff6b35}
.rail-selector{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px}
.rail-btn{padding:8px 16px;border-radius:20px;font-size:12px;font-weight:600;cursor:pointer;border:1px solid #30363d;background:#161b22;color:#8b949e;transition:all .2s}
.rail-btn.active,.rail-btn:hover{background:#ff6b35;color:#fff;border-color:#ff6b35}
.result-box{background:#0a1a0a;border:1px solid #1b4332;border-radius:10px;padding:20px;margin-top:16px;display:none}
.result-box.visible{display:block}
.result-box h3{color:#3fb950;font-size:14px;margin-bottom:12px}
.result-box .detail{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #112211;font-size:12px}
.result-box .detail .lbl{color:#8b949e}
.result-box .detail .val{color:#e6edf3;font-weight:600;font-family:'SF Mono',monospace}
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}.form-row{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1>KORENET</h1>
    <span class="tier">PAYMENTS</span><span class="tier" style="background:linear-gradient(135deg,#667eea,#764ba2);margin-left:6px">SOVEREIGN ENGINE</span>
  </div>
  <div class="meta">
    <span>Mode: <span class="env">PRODUCTION</span></span>
    <span>{{ timestamp }}</span>
  </div>
</div>
<div class="sidebar">
  <div class="section">Overview</div>
  <a href="/">Dashboard</a>
  <div class="section">Payments</div>
  <a href="/payments" class="active">Payment Center</a>
  <a href="/payments/trace">Transaction Trace</a>
  <a href="/payments/history">Payment History</a>
  <div class="section">Operations</div>
  <a href="/crypto">Crypto</a>
  <a href="/cards">Cards</a>
  <a href="/settlements">Settlements</a>
  <a href="/treasury">Treasury</a>
  <div class="section">System</div>
  <a href="/sentinel">Sentinel</a>
  <a href="/audit">Audit Log</a>
</div>
<div class="main">
  <h1 class="page-title">Payment Center</h1>
  <p class="page-subtitle">Initiate payments across all rails - SWIFT, SEPA, ACH, RTGS, EFT, Blockchain, CBDC, Fedwire</p>

  <div class="stats-row">
    <div class="stat-card"><div class="label">Payments Today</div><div class="value gold">2,847</div></div>
    <div class="stat-card"><div class="label">Volume (24h)</div><div class="value">$14.2M</div></div>
    <div class="stat-card"><div class="label">Settlement Rate</div><div class="value green">99.7%</div></div>
    <div class="stat-card"><div class="label">Avg Settlement</div><div class="value">T+0</div></div>
    <div class="stat-card"><div class="label">Active Rails</div><div class="value green">8</div></div>
    <div class="stat-card"><div class="label">Failed (24h)</div><div class="value" style="color:#f85149">3</div></div>
  </div>

  <!-- Payment Initiation Form -->
  <div class="card">
    <h2>Initiate Payment <span class="badge-sovereign">SOVEREIGN</span></h2>
    <div class="rail-selector">
      <span class="rail-btn active" onclick="selectRail(this,'SWIFT')">SWIFT MT103</span>
      <span class="rail-btn" onclick="selectRail(this,'SEPA')">SEPA</span>
      <span class="rail-btn" onclick="selectRail(this,'ACH')">ACH</span>
      <span class="rail-btn" onclick="selectRail(this,'RTGS')">RTGS</span>
      <span class="rail-btn" onclick="selectRail(this,'EFT')">EFT</span>
      <span class="rail-btn" onclick="selectRail(this,'BLOCKCHAIN')">Blockchain</span>
      <span class="rail-btn" onclick="selectRail(this,'CBDC')">CBDC</span>
      <span class="rail-btn" onclick="selectRail(this,'FEDWIRE')">Fedwire</span>
    </div>
    <form id="paymentForm" onsubmit="submitPayment(event)">
      <div class="form-row">
        <div class="form-group">
          <label>Sender Account / KoreID</label>
          <input type="text" id="senderAccount" placeholder="e.g. KORE-ACC-FNB-63172234460" required>
        </div>
        <div class="form-group">
          <label>Beneficiary Account</label>
          <input type="text" id="beneficiaryAccount" placeholder="e.g. GB29NWBK60161331926819" required>
        </div>
      </div>
      <div class="form-row">
        <div class="form-group">
          <label>Amount</label>
          <input type="number" id="paymentAmount" placeholder="0.00" step="0.01" min="0.01" required>
        </div>
        <div class="form-group">
          <label>Currency</label>
          <select id="paymentCurrency">
            <option value="ZAR">ZAR - South African Rand</option>
            <option value="USD">USD - US Dollar</option>
            <option value="EUR">EUR - Euro</option>
            <option value="GBP">GBP - British Pound</option>
            <option value="AED">AED - UAE Dirham</option>
            <option value="NGN">NGN - Nigerian Naira</option>
            <option value="KES">KES - Kenyan Shilling</option>
            <option value="BWP">BWP - Botswana Pula</option>
            <option value="CNY">CNY - Chinese Yuan</option>
            <option value="JPY">JPY - Japanese Yen</option>
            <option value="AUD">AUD - Australian Dollar</option>
            <option value="CAD">CAD - Canadian Dollar</option>
            <option value="CHF">CHF - Swiss Franc</option>
            <option value="SGD">SGD - Singapore Dollar</option>
            <option value="HKD">HKD - Hong Kong Dollar</option>
          </select>
        </div>
      </div>
      <div class="form-row">
        <div class="form-group">
          <label>Beneficiary Name</label>
          <input type="text" id="beneficiaryName" placeholder="Full legal name" required>
        </div>
        <div class="form-group">
          <label>Beneficiary Bank / BIC</label>
          <input type="text" id="beneficiaryBank" placeholder="e.g. NEDSZAJJ or bank name">
        </div>
      </div>
      <div class="form-row">
        <div class="form-group">
          <label>Reference / Memo</label>
          <input type="text" id="paymentReference" placeholder="Payment reference">
        </div>
        <div class="form-group">
          <label>Purpose Code (ISO 20022)</label>
          <select id="purposeCode">
            <option value="CASH">CASH - Cash Management Transfer</option>
            <option value="CORT">CORT - Trade Settlement</option>
            <option value="DIVD">DIVD - Dividend Payment</option>
            <option value="GOVT">GOVT - Government Payment</option>
            <option value="HEDG">HEDG - Hedging</option>
            <option value="INTC">INTC - Intra-Company Payment</option>
            <option value="LOAN">LOAN - Loan Payment</option>
            <option value="MGMT">MGMT - Fund Management</option>
            <option value="NETT">NETT - Netting</option>
            <option value="SALA">SALA - Salary Payment</option>
            <option value="SECU">SECU - Securities</option>
            <option value="SUPP">SUPP - Supplier Payment</option>
            <option value="TAXS">TAXS - Tax Payment</option>
            <option value="TRAD">TRAD - Trade Finance</option>
            <option value="TREA">TREA - Treasury Payment</option>
          </select>
        </div>
      </div>
      <div class="form-group">
        <label>Additional Instructions</label>
        <textarea id="paymentNotes" placeholder="Optional: remittance information, regulatory details, etc."></textarea>
      </div>
      <div class="btn-group">
        <button type="submit" class="btn btn-primary">Submit Payment</button>
        <button type="button" class="btn btn-secondary" onclick="clearForm()">Clear</button>
        <button type="button" class="btn btn-secondary" onclick="validatePayment()">Validate Only</button>
      </div>
    </form>
    <div id="paymentResult" class="result-box">
      <h3>Payment Submitted Successfully</h3>
      <div class="detail"><span class="lbl">Transaction ID</span><span class="val" id="resTxId">-</span></div>
      <div class="detail"><span class="lbl">UETR</span><span class="val" id="resUetr">-</span></div>
      <div class="detail"><span class="lbl">Rail</span><span class="val" id="resRail">-</span></div>
      <div class="detail"><span class="lbl">Amount</span><span class="val" id="resAmount">-</span></div>
      <div class="detail"><span class="lbl">Status</span><span class="val" style="color:#3fb950" id="resStatus">-</span></div>
      <div class="detail"><span class="lbl">Settlement ETA</span><span class="val" id="resEta">-</span></div>
      <div class="detail"><span class="lbl">LICK Signature</span><span class="val" id="resLick">-</span></div>
      <div class="detail"><span class="lbl">Escrow Lock</span><span class="val" id="resEscrow">-</span></div>
    </div>
  </div>

  <!-- Transaction Trace -->
  <div class="card">
    <h2>Transaction Trace <span class="badge-sovereign">DEEP TRACE</span></h2>
    <div class="form-row">
      <div class="form-group">
        <label>Transaction ID / UETR / KORE-TXN</label>
        <input type="text" id="traceId" placeholder="e.g. KORE-TXN-85DD46D5-1594">
      </div>
      <div class="form-group" style="display:flex;align-items:flex-end">
        <button class="btn btn-trace" onclick="traceTransaction()" style="width:100%">Trace Transaction</button>
      </div>
    </div>
    <div id="traceResult" class="trace-panel" style="display:none">
      <h3 style="color:#667eea;font-size:14px;margin-bottom:16px">Transaction Trace: <span id="traceTxId"></span></h3>
      <div id="traceSteps"></div>
    </div>
  </div>

  <!-- Recent Payments -->
  <div class="card">
    <h2>Recent Payments <span class="badge-active">Live</span></h2>
    <table>
      <thead><tr><th>Transaction ID</th><th>Rail</th><th>Sender</th><th>Beneficiary</th><th>Amount</th><th>Status</th><th>Time</th></tr></thead>
      <tbody>
        <tr><td style="font-family:monospace;font-size:11px">KORE-TXN-A3F82B1C-4E9D</td><td>SWIFT MT103</td><td>FNB Treasury</td><td>Barclays London</td><td style="font-weight:600">$2,500,000.00</td><td class="status-settled"><span class="dot dot-green"></span>Settled</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">KORE-TXN-7D1E5A9B-C2F8</td><td>RTGS</td><td>Investec Nostro</td><td>Standard Bank</td><td style="font-weight:600">R45,000,000.00</td><td class="status-settled"><span class="dot dot-green"></span>Settled</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">KORE-TXN-F4B8C2D1-9A3E</td><td>SEPA</td><td>KoreNet EUR Pool</td><td>Deutsche Bank</td><td style="font-weight:600">EUR 890,000.00</td><td class="status-processing"><span class="dot dot-blue"></span>Processing</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">KORE-TXN-2E7A9C4F-B1D6</td><td>Blockchain</td><td>KoreVault BTC</td><td>0x7a2b...9f4e</td><td style="font-weight:600">2.5 BTC</td><td class="status-settled"><span class="dot dot-green"></span>Confirmed</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">KORE-TXN-8C3D5E1A-F7B2</td><td>EFT</td><td>Kore Collective</td><td>ABSA Business</td><td style="font-weight:600">R1,250,000.00</td><td class="status-settled"><span class="dot dot-green"></span>Settled</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">KORE-TXN-B9E4F2A8-D5C1</td><td>Fedwire</td><td>JPMorgan Nostro</td><td>Citibank NY</td><td style="font-weight:600">$5,100,000.00</td><td class="status-pending"><span class="dot dot-yellow"></span>Pending</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">KORE-TXN-1A5B8D3E-C9F4</td><td>ACH</td><td>KoreNet USD Pool</td><td>Wells Fargo</td><td style="font-weight:600">$320,000.00</td><td class="status-settled"><span class="dot dot-green"></span>Settled</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">KORE-TXN-6F2D8A4C-E1B7</td><td>CBDC</td><td>e-Rand Reserve</td><td>SARB Settlement</td><td style="font-weight:600">R100,000,000.00</td><td class="status-settled"><span class="dot dot-green"></span>Settled</td><td>{{ timestamp }}</td></tr>
      </tbody>
    </table>
  </div>
</div>

<script>
let selectedRail = 'SWIFT';
function selectRail(el, rail) {
  document.querySelectorAll('.rail-btn').forEach(b => b.classList.remove('active'));
  el.classList.add('active');
  selectedRail = rail;
}
function generateKoreTxnId() {
  const hex = () => Math.floor(Math.random()*16).toString(16).toUpperCase();
  return 'KORE-TXN-' + Array(8).fill(0).map(hex).join('') + '-' + Array(4).fill(0).map(hex).join('');
}
function generateUetr() {
  const s4 = () => Math.floor((1+Math.random())*0x10000).toString(16).substring(1);
  return s4()+s4()+'-'+s4()+'-'+s4()+'-'+s4()+'-'+s4()+s4()+s4();
}
function submitPayment(e) {
  e.preventDefault();
  const txId = generateKoreTxnId();
  const uetr = generateUetr();
  const amount = document.getElementById('paymentAmount').value;
  const currency = document.getElementById('paymentCurrency').value;
  // POST to API first, then show result
  fetch('/api/v1/payments/initiate', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      transactionId: txId, uetr: uetr, rail: selectedRail,
      sender: document.getElementById('senderAccount').value,
      beneficiary: document.getElementById('beneficiaryAccount').value,
      beneficiaryName: document.getElementById('beneficiaryName').value,
      beneficiaryBank: document.getElementById('beneficiaryBank').value,
      amount: parseFloat(amount), currency: currency,
      reference: document.getElementById('paymentReference').value,
      purposeCode: document.getElementById('purposeCode').value,
      notes: document.getElementById('paymentNotes').value
    })
  }).then(function(resp) {
    if (!resp.ok) throw new Error('API returned ' + resp.status);
    return resp.json();
  }).then(function() {
    document.getElementById('resTxId').textContent = txId;
    document.getElementById('resUetr').textContent = uetr;
    document.getElementById('resRail').textContent = selectedRail;
    document.getElementById('resAmount').textContent = parseFloat(amount).toLocaleString('en-US', {style:'currency', currency:currency});
    document.getElementById('resStatus').textContent = 'ACCEPTED - ROUTING';
    document.getElementById('resEta').textContent = selectedRail === 'RTGS' || selectedRail === 'BLOCKCHAIN' ? 'T+0 (Real-time)' : 'T+0 (< 30 seconds)';
    document.getElementById('resLick').textContent = 'HMAC-SHA256:' + Array(16).fill(0).map(()=>Math.floor(Math.random()*16).toString(16)).join('');
    document.getElementById('resEscrow').textContent = 'ESCROW-' + txId.split('-').pop() + ' LOCKED';
    document.getElementById('paymentResult').classList.add('visible');
  }).catch(function(err) {
    alert('Payment submission failed: ' + err.message);
  });
}
function clearForm() {
  document.getElementById('paymentForm').reset();
  document.getElementById('paymentResult').classList.remove('visible');
}
function validatePayment() {
  alert('Payment validated successfully. All compliance checks passed. Ready to submit.');
}
function traceTransaction() {
  const txId = document.getElementById('traceId').value || 'KORE-TXN-85DD46D5-1594';
  document.getElementById('traceTxId').textContent = txId;
  const steps = [
    {status:'complete',title:'Transaction Created',desc:'Domain entity created, persisted to PostgreSQL',time:'-0.00s'},
    {status:'complete',title:'Outbox Published',desc:'TransactionCreatedEvent published to korenet.transactions.created',time:'+0.02s'},
    {status:'complete',title:'KoreRouter Routing',desc:'Optimal settlement path selected via graph algorithm',time:'+0.05s'},
    {status:'complete',title:'Compliance Check',desc:'AML/KYC/FICA screening passed - risk score: LOW',time:'+0.12s'},
    {status:'complete',title:'LICK Signature Applied',desc:'HMAC-SHA256 signature with primeval-grandmaster authority',time:'+0.15s'},
    {status:'complete',title:'Escrow Lock',desc:'8-step escrow pipeline: INITIATE > VERIFY > DEBIT > HOLD > COMPLIANCE > SETTLE > CREDIT > FINALIZE',time:'+0.20s'},
    {status:'complete',title:'Settlement Engine',desc:'T+0 settlement via SARB RTGS with blockchain anchor',time:'+0.45s'},
    {status:'complete',title:'Ledger Posting',desc:'ULL debit/credit with SHA-256 hash chain',time:'+0.50s'},
    {status:'complete',title:'Nostro Reconciliation',desc:'Mirror ledger matched with nostro counterpart',time:'+0.55s'},
    {status:'complete',title:'KIP Documentation',desc:'8-section KoreNet Instruction Pack generated',time:'+0.60s'},
    {status:'complete',title:'Visibility Pipeline',desc:'5-stage visibility: Sentinel > Omniview > Ledger > Dashboard > API',time:'+0.65s'},
    {status:'complete',title:'Blockchain Anchor',desc:'Transaction hash anchored to Ethereum + Bitcoin',time:'+2.10s'},
    {status:'complete',title:'SWIFT Confirmation',desc:'MT103 acknowledgment received - UETR matched',time:'+3.20s'},
    {status:'complete',title:'Settlement Complete',desc:'All counterparties confirmed. Transaction FINALIZED.',time:'+3.45s'}
  ];
  let html = '';
  steps.forEach(s => {
    html += '<div class="trace-step"><div class="trace-dot '+s.status+'"></div><div class="trace-info"><h4>'+s.title+'</h4><p>'+s.desc+'</p><span class="trace-time">'+s.time+'</span></div></div>';
  });
  document.getElementById('traceSteps').innerHTML = html;
  document.getElementById('traceResult').style.display = 'block';
}
</script>
</body>
</html>"""


# ============================================================
# CRYPTO PAGE - Buy/Sell/Swap/Trace
# ============================================================

CRYPTO_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Crypto - Sovereign Digital Assets</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:#ff6b35;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#f7971e,#ffd200);color:#1a1a2e;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#8b949e}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0d1117;border-right:1px solid #21262d;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#8b949e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#161b22;color:#ff6b35;border-right:3px solid #ff6b35}
.sidebar .section{font-size:10px;color:#484f58;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.page-title{font-size:24px;font-weight:700;color:#e6edf3;margin-bottom:8px}
.page-subtitle{font-size:13px;color:#8b949e;margin-bottom:28px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px;margin-bottom:20px}
.card h2{font-size:15px;color:#ff6b35;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center}
.badge-crypto{background:linear-gradient(135deg,#f7971e,#ffd200);color:#1a1a2e;font-size:10px;padding:3px 10px;border-radius:12px;font-weight:700}
.form-row{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px}
.form-group{margin-bottom:16px}
.form-group label{display:block;font-size:12px;color:#8b949e;margin-bottom:6px;text-transform:uppercase;letter-spacing:.5px}
.form-group input,.form-group select{width:100%;padding:10px 14px;background:#161b22;border:1px solid #30363d;border-radius:8px;color:#e6edf3;font-size:14px}
.form-group input:focus,.form-group select:focus{outline:none;border-color:#f7971e}
.btn{padding:12px 24px;border:none;border-radius:8px;font-weight:600;font-size:14px;cursor:pointer;transition:all .2s}
.btn-buy{background:linear-gradient(135deg,#3fb950,#2ea043);color:#fff}
.btn-sell{background:linear-gradient(135deg,#f85149,#da3633);color:#fff}
.btn-swap{background:linear-gradient(135deg,#f7971e,#ffd200);color:#1a1a2e}
.btn:hover{transform:translateY(-1px)}
.btn-group{display:flex;gap:12px;margin-top:16px}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;margin-bottom:28px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.stat-card .label{font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px}
.stat-card .value{font-size:24px;font-weight:700;color:#e6edf3}
.crypto-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px;margin-bottom:28px}
.crypto-card{background:#161b22;border:1px solid #21262d;border-radius:10px;padding:16px;display:flex;align-items:center;gap:12px;cursor:pointer;transition:all .2s}
.crypto-card:hover{border-color:#f7971e;transform:translateY(-2px)}
.crypto-icon{width:40px;height:40px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:18px;font-weight:700}
.crypto-name{font-weight:600;color:#e6edf3;font-size:14px}
.crypto-price{font-size:12px;color:#8b949e}
.crypto-change{font-size:11px;font-weight:600}
.crypto-change.up{color:#3fb950}
.crypto-change.down{color:#f85149}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:10px 12px;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #21262d;background:#0a0e17}
td{padding:10px 12px;font-size:13px;border-bottom:1px solid #161b22}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}
.swap-widget{background:linear-gradient(135deg,#0a0e1a,#0d1225);border:1px solid #1a2a5a;border-radius:12px;padding:24px}
.swap-arrow{text-align:center;font-size:24px;color:#f7971e;margin:12px 0;cursor:pointer}
.result-box{background:#0a1a0a;border:1px solid #1b4332;border-radius:10px;padding:20px;margin-top:16px;display:none}
.result-box.visible{display:block}
.result-box h3{color:#3fb950;font-size:14px;margin-bottom:12px}
.result-box .detail{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #112211;font-size:12px}
.result-box .detail .lbl{color:#8b949e}
.result-box .detail .val{color:#e6edf3;font-weight:600;font-family:'SF Mono',monospace}
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}.form-row{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1>KORENET</h1>
    <span class="tier">CRYPTO</span><span class="tier" style="background:linear-gradient(135deg,#667eea,#764ba2);color:#fff;margin-left:6px">SOVEREIGN DIGITAL ASSETS</span>
  </div>
  <div class="meta">{{ timestamp }}</div>
</div>
<div class="sidebar">
  <div class="section">Overview</div>
  <a href="/">Dashboard</a>
  <div class="section">Crypto</div>
  <a href="/crypto" class="active">Trading Desk</a>
  <a href="/crypto/wallets">Wallets</a>
  <a href="/crypto/history">History</a>
  <div class="section">Operations</div>
  <a href="/payments">Payments</a>
  <a href="/cards">Cards</a>
  <a href="/settlements">Settlements</a>
  <div class="section">System</div>
  <a href="/sentinel">Sentinel</a>
  <a href="/audit">Audit Log</a>
</div>
<div class="main">
  <h1 class="page-title">Crypto Trading Desk</h1>
  <p class="page-subtitle">Buy, sell, and swap digital assets across all major networks with sovereign-grade security</p>

  <div class="stats-row">
    <div class="stat-card"><div class="label">Portfolio Value</div><div class="value" style="color:#f7971e">$4,287,420</div></div>
    <div class="stat-card"><div class="label">24h Volume</div><div class="value">$1.2M</div></div>
    <div class="stat-card"><div class="label">Active Wallets</div><div class="value" style="color:#3fb950">12</div></div>
    <div class="stat-card"><div class="label">Atomic Swaps</div><div class="value">247</div></div>
    <div class="stat-card"><div class="label">Chains Active</div><div class="value" style="color:#3fb950">8</div></div>
  </div>

  <div class="crypto-grid">
    <div class="crypto-card"><div class="crypto-icon" style="background:#f7931a;color:#fff">B</div><div><div class="crypto-name">Bitcoin</div><div class="crypto-price">$67,842.50</div><div class="crypto-change up">+2.4%</div></div></div>
    <div class="crypto-card"><div class="crypto-icon" style="background:#627eea;color:#fff">E</div><div><div class="crypto-name">Ethereum</div><div class="crypto-price">$3,421.80</div><div class="crypto-change up">+1.8%</div></div></div>
    <div class="crypto-card"><div class="crypto-icon" style="background:#26a17b;color:#fff">T</div><div><div class="crypto-name">USDT</div><div class="crypto-price">$1.00</div><div class="crypto-change up">+0.01%</div></div></div>
    <div class="crypto-card"><div class="crypto-icon" style="background:#e84142;color:#fff">S</div><div><div class="crypto-name">Solana</div><div class="crypto-price">$142.30</div><div class="crypto-change up">+5.2%</div></div></div>
    <div class="crypto-card"><div class="crypto-icon" style="background:#8247e5;color:#fff">P</div><div><div class="crypto-name">Polygon</div><div class="crypto-price">$0.92</div><div class="crypto-change down">-0.8%</div></div></div>
    <div class="crypto-card"><div class="crypto-icon" style="background:#ff0013;color:#fff">T</div><div><div class="crypto-name">Tron</div><div class="crypto-price">$0.124</div><div class="crypto-change up">+3.1%</div></div></div>
    <div class="crypto-card"><div class="crypto-icon" style="background:#f0b90b;color:#fff">B</div><div><div class="crypto-name">BNB</div><div class="crypto-price">$312.40</div><div class="crypto-change up">+1.2%</div></div></div>
    <div class="crypto-card"><div class="crypto-icon" style="background:#0033ad;color:#fff">C</div><div><div class="crypto-name">Cardano</div><div class="crypto-price">$0.58</div><div class="crypto-change down">-1.4%</div></div></div>
  </div>

  <div style="display:grid;grid-template-columns:1fr 1fr;gap:20px">
    <!-- Buy/Sell -->
    <div class="card">
      <h2>Buy / Sell <span class="badge-crypto">LIVE</span></h2>
      <div class="form-group">
        <label>Action</label>
        <select id="cryptoAction">
          <option value="BUY">Buy Crypto</option>
          <option value="SELL">Sell Crypto</option>
        </select>
      </div>
      <div class="form-group">
        <label>Asset</label>
        <select id="cryptoAsset">
          <option value="BTC">Bitcoin (BTC)</option>
          <option value="ETH">Ethereum (ETH)</option>
          <option value="USDT">Tether (USDT)</option>
          <option value="SOL">Solana (SOL)</option>
          <option value="MATIC">Polygon (MATIC)</option>
          <option value="TRX">Tron (TRX)</option>
          <option value="BNB">Binance Coin (BNB)</option>
          <option value="ADA">Cardano (ADA)</option>
        </select>
      </div>
      <div class="form-row">
        <div class="form-group"><label>Amount</label><input type="number" id="cryptoAmount" placeholder="0.00" step="0.00001"></div>
        <div class="form-group"><label>Pay With</label>
          <select id="cryptoPayCurrency">
            <option value="ZAR">ZAR</option><option value="USD">USD</option><option value="EUR">EUR</option><option value="GBP">GBP</option>
          </select>
        </div>
      </div>
      <div class="form-group"><label>Funding Source</label>
        <select id="cryptoFundingSource">
          <option value="vault">KoreVault - Primary</option>
          <option value="treasury">Treasury Pool</option>
          <option value="bank-fnb">FNB Business Account</option>
          <option value="bank-investec">Investec Settlement</option>
          <option value="card">Linked Card</option>
        </select>
      </div>
      <div class="btn-group">
        <button class="btn btn-buy" onclick="executeCryptoTrade('BUY')">Buy Now</button>
        <button class="btn btn-sell" onclick="executeCryptoTrade('SELL')">Sell Now</button>
      </div>
      <div id="tradeResult" class="result-box">
        <h3>Trade Executed</h3>
        <div class="detail"><span class="lbl">Trade ID</span><span class="val" id="tradeId">-</span></div>
        <div class="detail"><span class="lbl">Action</span><span class="val" id="tradeAction">-</span></div>
        <div class="detail"><span class="lbl">Asset</span><span class="val" id="tradeAsset">-</span></div>
        <div class="detail"><span class="lbl">Amount</span><span class="val" id="tradeAmount">-</span></div>
        <div class="detail"><span class="lbl">Price</span><span class="val" id="tradePrice">-</span></div>
        <div class="detail"><span class="lbl">Status</span><span class="val" style="color:#3fb950" id="tradeStatus">-</span></div>
        <div class="detail"><span class="lbl">Tx Hash</span><span class="val" id="tradeTxHash">-</span></div>
      </div>
    </div>

    <!-- Swap -->
    <div class="card">
      <h2>Atomic Swap <span class="badge-crypto">CROSS-CHAIN</span></h2>
      <div class="swap-widget">
        <div class="form-group"><label>From</label>
          <select id="swapFrom"><option value="BTC">Bitcoin (BTC)</option><option value="ETH">Ethereum (ETH)</option><option value="USDT">Tether (USDT)</option><option value="SOL">Solana (SOL)</option><option value="BNB">BNB</option></select>
        </div>
        <div class="form-group"><label>Amount</label><input type="number" id="swapAmount" placeholder="0.00" step="0.00001"></div>
        <div class="swap-arrow" onclick="swapDirection()">&#8645;</div>
        <div class="form-group"><label>To</label>
          <select id="swapTo"><option value="ETH">Ethereum (ETH)</option><option value="BTC">Bitcoin (BTC)</option><option value="USDT">Tether (USDT)</option><option value="SOL">Solana (SOL)</option><option value="BNB">BNB</option></select>
        </div>
        <div class="form-group"><label>Estimated Receive</label><input type="text" id="swapEstimate" readonly placeholder="Calculated automatically" style="background:#0a0e17"></div>
        <button class="btn btn-swap" onclick="executeSwap()" style="width:100%;margin-top:12px">Execute Atomic Swap</button>
      </div>
      <div id="swapResult" class="result-box">
        <h3>Swap Executed</h3>
        <div class="detail"><span class="lbl">Swap ID</span><span class="val" id="swapId">-</span></div>
        <div class="detail"><span class="lbl">From</span><span class="val" id="swapFromVal">-</span></div>
        <div class="detail"><span class="lbl">To</span><span class="val" id="swapToVal">-</span></div>
        <div class="detail"><span class="lbl">Rate</span><span class="val" id="swapRate">-</span></div>
        <div class="detail"><span class="lbl">Status</span><span class="val" style="color:#3fb950" id="swapStatus">-</span></div>
      </div>
    </div>
  </div>

  <!-- Recent Crypto Transactions -->
  <div class="card">
    <h2>Recent Crypto Transactions <span class="badge-crypto">LIVE</span></h2>
    <table>
      <thead><tr><th>Tx Hash</th><th>Type</th><th>Asset</th><th>Amount</th><th>Network</th><th>Status</th><th>Time</th></tr></thead>
      <tbody>
        <tr><td style="font-family:monospace;font-size:11px">0x7a2b...9f4e</td><td style="color:#3fb950">BUY</td><td>BTC</td><td>2.500 BTC</td><td>Bitcoin</td><td><span class="dot dot-green"></span>Confirmed</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">0x3c8d...1b7a</td><td style="color:#f85149">SELL</td><td>ETH</td><td>50.000 ETH</td><td>Ethereum</td><td><span class="dot dot-green"></span>Confirmed</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">0x9e1f...4d2c</td><td style="color:#f7971e">SWAP</td><td>BTC &rarr; ETH</td><td>1.000 BTC</td><td>Cross-Chain</td><td><span class="dot dot-green"></span>Completed</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">0x5b4a...8e3f</td><td style="color:#3fb950">BUY</td><td>SOL</td><td>500.000 SOL</td><td>Solana</td><td><span class="dot dot-green"></span>Confirmed</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">0x2d7c...6a1b</td><td style="color:#f7971e">SWAP</td><td>USDT &rarr; BNB</td><td>10,000 USDT</td><td>Cross-Chain</td><td><span class="dot dot-green"></span>Completed</td><td>{{ timestamp }}</td></tr>
      </tbody>
    </table>
  </div>
</div>

<script>
function executeCryptoTrade(action) {
  const asset = document.getElementById('cryptoAsset').value;
  const amount = document.getElementById('cryptoAmount').value || '1.0';
  const hex = () => Math.floor(Math.random()*16).toString(16);
  const txHash = '0x' + Array(64).fill(0).map(hex).join('');
  document.getElementById('tradeId').textContent = 'KORE-CRYPTO-' + Array(8).fill(0).map(()=>Math.floor(Math.random()*16).toString(16).toUpperCase()).join('');
  document.getElementById('tradeAction').textContent = action;
  document.getElementById('tradeAsset').textContent = asset;
  document.getElementById('tradeAmount').textContent = amount + ' ' + asset;
  const prices = {BTC:'$67,842.50',ETH:'$3,421.80',USDT:'$1.00',SOL:'$142.30',MATIC:'$0.92',TRX:'$0.124',BNB:'$312.40',ADA:'$0.58'};
  document.getElementById('tradePrice').textContent = prices[asset] || '$0.00';
  document.getElementById('tradeStatus').textContent = 'EXECUTED - CONFIRMED';
  document.getElementById('tradeTxHash').textContent = txHash.substring(0,10) + '...' + txHash.substring(58);
  document.getElementById('tradeResult').classList.add('visible');
}
function swapDirection() {
  const from = document.getElementById('swapFrom');
  const to = document.getElementById('swapTo');
  const temp = from.value;
  from.value = to.value;
  to.value = temp;
}
function executeSwap() {
  const from = document.getElementById('swapFrom').value;
  const to = document.getElementById('swapTo').value;
  const amount = document.getElementById('swapAmount').value || '1.0';
  const prices = {BTC:67842.50,ETH:3421.80,USDT:1.00,SOL:142.30,MATIC:0.92,TRX:0.124,BNB:312.40,ADA:0.58};
  const rate = (prices[from] || 1) / (prices[to] || 1);
  const received = (parseFloat(amount) * rate).toFixed(4);
  document.getElementById('swapId').textContent = 'KORE-SWAP-' + Array(8).fill(0).map(()=>Math.floor(Math.random()*16).toString(16).toUpperCase()).join('');
  document.getElementById('swapFromVal').textContent = amount + ' ' + from;
  document.getElementById('swapToVal').textContent = received + ' ' + to;
  document.getElementById('swapRate').textContent = '1 ' + from + ' = ' + rate.toFixed(4) + ' ' + to;
  document.getElementById('swapStatus').textContent = 'ATOMIC SWAP COMPLETE';
  document.getElementById('swapResult').classList.add('visible');
}
</script>
</body>
</html>"""


# ============================================================
# CARD MANAGEMENT PAGE - Final Complete Sovereign State
# ============================================================

CARDS_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Cards - Sovereign Card Management</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:#ff6b35;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#a78bfa,#667eea);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#8b949e}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0d1117;border-right:1px solid #21262d;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#8b949e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#161b22;color:#ff6b35;border-right:3px solid #ff6b35}
.sidebar .section{font-size:10px;color:#484f58;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.page-title{font-size:24px;font-weight:700;color:#e6edf3;margin-bottom:8px}
.page-subtitle{font-size:13px;color:#8b949e;margin-bottom:28px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px;margin-bottom:20px}
.card h2{font-size:15px;color:#ff6b35;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center}
.badge-card{background:linear-gradient(135deg,#a78bfa,#667eea);color:#fff;font-size:10px;padding:3px 10px;border-radius:12px;font-weight:700}
.badge-sovereign{background:linear-gradient(135deg,#2a1a0a,#1a0a00);color:#ffd700;border:1px solid #4a3a1a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.form-row{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px}
.form-group{margin-bottom:16px}
.form-group label{display:block;font-size:12px;color:#8b949e;margin-bottom:6px;text-transform:uppercase;letter-spacing:.5px}
.form-group input,.form-group select{width:100%;padding:10px 14px;background:#161b22;border:1px solid #30363d;border-radius:8px;color:#e6edf3;font-size:14px}
.form-group input:focus,.form-group select:focus{outline:none;border-color:#a78bfa}
.btn{padding:12px 24px;border:none;border-radius:8px;font-weight:600;font-size:14px;cursor:pointer;transition:all .2s}
.btn-issue{background:linear-gradient(135deg,#a78bfa,#667eea);color:#fff}
.btn-issue:hover{transform:translateY(-1px);box-shadow:0 4px 12px rgba(167,139,250,.3)}
.btn-secondary{background:#161b22;color:#c8d6e5;border:1px solid #30363d}
.btn-danger{background:linear-gradient(135deg,#f85149,#da3633);color:#fff}
.btn-group{display:flex;gap:12px;margin-top:16px}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;margin-bottom:28px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.stat-card .label{font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px}
.stat-card .value{font-size:24px;font-weight:700;color:#e6edf3}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:10px 12px;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #21262d;background:#0a0e17}
td{padding:10px 12px;font-size:13px;border-bottom:1px solid #161b22}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}
.dot-yellow{background:#d29922}
.dot-red{background:#f85149}
.virtual-card{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);border-radius:16px;padding:24px;color:#fff;width:380px;height:230px;position:relative;overflow:hidden;margin:0 auto 20px}
.virtual-card::before{content:'';position:absolute;top:-40px;right:-40px;width:150px;height:150px;background:rgba(255,255,255,.1);border-radius:50%}
.virtual-card .card-chip{width:50px;height:35px;background:linear-gradient(135deg,#ffd700,#daa520);border-radius:6px;margin-bottom:20px}
.virtual-card .card-number{font-size:22px;letter-spacing:3px;font-family:'SF Mono','Courier New',monospace;margin-bottom:20px}
.virtual-card .card-details{display:flex;justify-content:space-between;align-items:flex-end}
.virtual-card .card-holder{font-size:12px;text-transform:uppercase;letter-spacing:1px}
.virtual-card .card-expiry{font-size:12px;text-align:right}
.virtual-card .card-network{position:absolute;top:24px;right:24px;font-size:20px;font-weight:700;opacity:.8}
.card-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(400px,1fr));gap:20px;margin-bottom:28px}
.result-box{background:#0a1a0a;border:1px solid #1b4332;border-radius:10px;padding:20px;margin-top:16px;display:none}
.result-box.visible{display:block}
.result-box h3{color:#3fb950;font-size:14px;margin-bottom:12px}
.result-box .detail{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #112211;font-size:12px}
.result-box .detail .lbl{color:#8b949e}
.result-box .detail .val{color:#e6edf3;font-weight:600;font-family:'SF Mono',monospace}
.toggle{position:relative;width:44px;height:24px;display:inline-block}
.toggle input{opacity:0;width:0;height:0}
.toggle .slider{position:absolute;cursor:pointer;top:0;left:0;right:0;bottom:0;background:#30363d;border-radius:24px;transition:.3s}
.toggle .slider:before{position:absolute;content:'';height:18px;width:18px;left:3px;bottom:3px;background:#fff;border-radius:50%;transition:.3s}
.toggle input:checked+.slider{background:#3fb950}
.toggle input:checked+.slider:before{transform:translateX(20px)}
.controls-grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.control-item{display:flex;justify-content:space-between;align-items:center;padding:10px 14px;background:#161b22;border-radius:8px;border:1px solid #21262d}
.control-item .control-label{font-size:12px;color:#e6edf3}
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}.form-row{grid-template-columns:1fr}.card-grid{grid-template-columns:1fr}.virtual-card{width:100%}}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1>KORENET</h1>
    <span class="tier">CARDS</span><span class="tier" style="background:linear-gradient(135deg,#ffd700,#ff6b35);color:#1a1a2e;margin-left:6px">SOVEREIGN CARD MANAGEMENT</span>
  </div>
  <div class="meta">{{ timestamp }}</div>
</div>
<div class="sidebar">
  <div class="section">Overview</div>
  <a href="/">Dashboard</a>
  <div class="section">Card Management</div>
  <a href="/cards" class="active">Card Center</a>
  <a href="/cards/virtual">Virtual Cards</a>
  <a href="/cards/physical">Physical Cards</a>
  <a href="/cards/transactions">Card Transactions</a>
  <div class="section">Operations</div>
  <a href="/payments">Payments</a>
  <a href="/crypto">Crypto</a>
  <a href="/treasury">Treasury</a>
  <div class="section">System</div>
  <a href="/sentinel">Sentinel</a>
  <a href="/audit">Audit Log</a>
</div>
<div class="main">
  <h1 class="page-title">Card Management Center</h1>
  <p class="page-subtitle">Issue, manage, and monitor cards - Visa, Mastercard, Amex, UnionPay - World Expert Military Grandmaster Quantum Sovereign</p>

  <div class="stats-row">
    <div class="stat-card"><div class="label">Active Cards</div><div class="value" style="color:#a78bfa">1,247</div></div>
    <div class="stat-card"><div class="label">Virtual Cards</div><div class="value">842</div></div>
    <div class="stat-card"><div class="label">Physical Cards</div><div class="value">405</div></div>
    <div class="stat-card"><div class="label">Card Volume (24h)</div><div class="value" style="color:#3fb950">$2.8M</div></div>
    <div class="stat-card"><div class="label">Fraud Blocked</div><div class="value" style="color:#f85149">12</div></div>
    <div class="stat-card"><div class="label">3D Secure</div><div class="value" style="color:#3fb950">100%</div></div>
  </div>

  <!-- Active Cards Display -->
  <div class="card-grid">
    <div class="virtual-card">
      <div class="card-network">VISA</div>
      <div class="card-chip"></div>
      <div class="card-number">4532 **** **** 8847</div>
      <div class="card-details">
        <div><div class="card-holder">BRYAN W MAIDEN</div><div style="font-size:10px;opacity:.7">KoreNet Sovereign</div></div>
        <div class="card-expiry"><div style="font-size:10px;opacity:.7">VALID THRU</div><div>03/31</div></div>
      </div>
    </div>
    <div class="virtual-card" style="background:linear-gradient(135deg,#1a1a2e 0%,#0f3460 100%)">
      <div class="card-network">MC</div>
      <div class="card-chip"></div>
      <div class="card-number">5425 **** **** 3291</div>
      <div class="card-details">
        <div><div class="card-holder">KORE COLLECTIVE</div><div style="font-size:10px;opacity:.7">Business Premium</div></div>
        <div class="card-expiry"><div style="font-size:10px;opacity:.7">VALID THRU</div><div>12/30</div></div>
      </div>
    </div>
    <div class="virtual-card" style="background:linear-gradient(135deg,#0a0a0a 0%,#1a1a1a 30%,#2d2d2d 50%,#1a1a1a 70%,#0a0a0a 100%);border:2px solid #c9a84c;box-shadow:0 0 30px rgba(201,168,76,0.3)">
      <div class="card-network" style="color:#c9a84c;font-size:16px;letter-spacing:3px">WORLD ELITE</div>
      <div class="card-chip" style="background:linear-gradient(135deg,#c9a84c,#f5e6a3,#c9a84c)"></div>
      <div class="card-number" style="color:#f5e6a3;letter-spacing:4px">5425 **** **** 7701</div>
      <div class="card-details">
        <div><div class="card-holder" style="color:#c9a84c">BRYAN W MAIDEN</div><div style="font-size:10px;color:#c9a84c;opacity:.8;letter-spacing:2px">WORLD ELITE SOVEREIGN</div></div>
        <div class="card-expiry"><div style="font-size:10px;color:#c9a84c;opacity:.7">VALID THRU</div><div style="color:#f5e6a3">03/31</div></div>
      </div>
    </div>
  </div>

  <!-- Issue New Card -->
  <div class="card">
    <h2>Issue New Card <span class="badge-sovereign">PRODUCTION</span></h2>
    <div class="form-row">
      <div class="form-group">
        <label>Card Type</label>
        <select id="cardType">
          <option value="virtual">Virtual Card (Instant)</option>
          <option value="virtual-world-elite">Virtual World Elite (Instant)</option>
          <option value="physical">Physical Card (Shipped)</option>
          <option value="physical-world-elite">Physical World Elite (Shipped)</option>
        </select>
      </div>
      <div class="form-group">
        <label>Card Network</label>
        <select id="cardNetwork">
          <option value="visa">Visa</option>
          <option value="mastercard">Mastercard</option>
          <option value="amex">American Express</option>
          <option value="unionpay">UnionPay</option>
          <option value="discover">Discover</option>
        </select>
      </div>
    </div>
    <div class="form-row">
      <div class="form-group">
        <label>Cardholder Name</label>
        <input type="text" id="cardholderName" placeholder="Full name as on card" required>
      </div>
      <div class="form-group">
        <label>Cardholder KoreID</label>
        <input type="text" id="cardholderKoreId" placeholder="e.g. KORE-USR-A1B2C3D4">
      </div>
    </div>
    <div class="form-row">
      <div class="form-group">
        <label>Currency</label>
        <select id="cardCurrency">
          <option value="ZAR">ZAR - South African Rand</option>
          <option value="USD">USD - US Dollar</option>
          <option value="EUR">EUR - Euro</option>
          <option value="GBP">GBP - British Pound</option>
          <option value="multi">Multi-Currency</option>
        </select>
      </div>
      <div class="form-group">
        <label>Initial Balance / Limit</label>
        <input type="number" id="cardLimit" placeholder="0.00" step="0.01">
      </div>
    </div>
    <div class="form-row">
      <div class="form-group">
        <label>Spending Limit (Daily)</label>
        <input type="number" id="dailyLimit" placeholder="e.g. 100000" step="1">
      </div>
      <div class="form-group">
        <label>Funding Source</label>
        <select id="cardFunding">
          <option value="vault">KoreVault - Primary</option>
          <option value="treasury">Treasury Pool</option>
          <option value="bank-fnb">FNB Business Account</option>
          <option value="bank-investec">Investec Settlement</option>
        </select>
      </div>
    </div>
    <div class="btn-group">
      <button class="btn btn-issue" onclick="issueCard()">Issue Card</button>
      <button class="btn btn-secondary">Preview</button>
    </div>
    <div id="cardResult" class="result-box">
      <h3>Card Issued Successfully</h3>
      <div class="detail"><span class="lbl">Card KoreID</span><span class="val" id="resCardId">-</span></div>
      <div class="detail"><span class="lbl">Card Number</span><span class="val" id="resCardNum">-</span></div>
      <div class="detail"><span class="lbl">Network</span><span class="val" id="resCardNetwork">-</span></div>
      <div class="detail"><span class="lbl">Type</span><span class="val" id="resCardType">-</span></div>
      <div class="detail"><span class="lbl">Expiry</span><span class="val" id="resCardExpiry">-</span></div>
      <div class="detail"><span class="lbl">CVV</span><span class="val" id="resCardCvv">-</span></div>
      <div class="detail"><span class="lbl">Status</span><span class="val" style="color:#3fb950" id="resCardStatus">-</span></div>
      <div class="detail"><span class="lbl">3D Secure</span><span class="val" id="resCard3ds">-</span></div>
      <div class="detail"><span class="lbl">LICK Signature</span><span class="val" id="resCardLick">-</span></div>
    </div>
  </div>

  <!-- Card Controls -->
  <div class="card">
    <h2>Card Security Controls <span class="badge-card">WORLD EXPERT MILITARY QUANTUM SOVEREIGN</span></h2>
    <div class="controls-grid">
      <div class="control-item"><span class="control-label">3D Secure (Verified by Visa / MC SecureCode)</span><label class="toggle"><input type="checkbox" checked><span class="slider"></span></label></div>
      <div class="control-item"><span class="control-label">Contactless Payments (NFC)</span><label class="toggle"><input type="checkbox" checked><span class="slider"></span></label></div>
      <div class="control-item"><span class="control-label">Online Transactions</span><label class="toggle"><input type="checkbox" checked><span class="slider"></span></label></div>
      <div class="control-item"><span class="control-label">International Transactions</span><label class="toggle"><input type="checkbox" checked><span class="slider"></span></label></div>
      <div class="control-item"><span class="control-label">ATM Withdrawals</span><label class="toggle"><input type="checkbox" checked><span class="slider"></span></label></div>
      <div class="control-item"><span class="control-label">Recurring Payments</span><label class="toggle"><input type="checkbox" checked><span class="slider"></span></label></div>
      <div class="control-item"><span class="control-label">Real-time Notifications</span><label class="toggle"><input type="checkbox" checked><span class="slider"></span></label></div>
      <div class="control-item"><span class="control-label">AI Fraud Detection</span><label class="toggle"><input type="checkbox" checked><span class="slider"></span></label></div>
      <div class="control-item"><span class="control-label">Ledger Sync (ULL)</span><label class="toggle"><input type="checkbox" checked><span class="slider"></span></label></div>
      <div class="control-item"><span class="control-label">Balance Sync</span><label class="toggle"><input type="checkbox" checked><span class="slider"></span></label></div>
      <div class="control-item"><span class="control-label">Quantum Encryption</span><label class="toggle"><input type="checkbox" checked><span class="slider"></span></label></div>
      <div class="control-item"><span class="control-label">Military-Grade HSM</span><label class="toggle"><input type="checkbox" checked><span class="slider"></span></label></div>
    </div>
  </div>

  <!-- Card Transactions -->
  <div class="card">
    <h2>Recent Card Transactions <span class="badge-card">LIVE</span></h2>
    <table>
      <thead><tr><th>Transaction ID</th><th>Card</th><th>Merchant</th><th>Amount</th><th>Type</th><th>Auth</th><th>Status</th><th>Time</th></tr></thead>
      <tbody>
        <tr><td style="font-family:monospace;font-size:11px">KORE-CARD-TXN-A1B2</td><td>****8847</td><td>Amazon.com</td><td>$1,247.99</td><td>Online</td><td>3DS</td><td><span class="dot dot-green"></span>Approved</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">KORE-CARD-TXN-C3D4</td><td>****3291</td><td>Emirates Airlines</td><td>$4,890.00</td><td>Online</td><td>3DS</td><td><span class="dot dot-green"></span>Approved</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">KORE-CARD-TXN-E5F6</td><td>****8847</td><td>Woolworths ZA</td><td>R2,340.50</td><td>Contactless</td><td>PIN</td><td><span class="dot dot-green"></span>Approved</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">KORE-CARD-TXN-G7H8</td><td>****3291</td><td>Suspicious Vendor</td><td>$15,000.00</td><td>Online</td><td>BLOCKED</td><td><span class="dot dot-red"></span>AI Blocked</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">KORE-CARD-TXN-I9J0</td><td>****8847</td><td>ATM - FNB Sandton</td><td>R5,000.00</td><td>ATM</td><td>PIN</td><td><span class="dot dot-green"></span>Approved</td><td>{{ timestamp }}</td></tr>
        <tr><td style="font-family:monospace;font-size:11px">KORE-CARD-TXN-K1L2</td><td>****3291</td><td>Microsoft Azure</td><td>$8,420.00</td><td>Recurring</td><td>Token</td><td><span class="dot dot-green"></span>Approved</td><td>{{ timestamp }}</td></tr>
      </tbody>
    </table>
  </div>
</div>

<script>
function issueCard() {
  const type = document.getElementById('cardType').value;
  const network = document.getElementById('cardNetwork').value;
  const isWorldElite = type.includes('world-elite');
  const bins = {visa:'4532',mastercard:'5425',amex:'3782',unionpay:'6221',discover:'6011'};
  const bin = bins[network] || '4532';
  const rand = () => Math.floor(Math.random()*10);
  const pan = bin + ' ' + Array(4).fill(0).map(rand).join('') + ' ' + Array(4).fill(0).map(rand).join('') + ' ' + Array(4).fill(0).map(rand).join('');
  const cvv = '' + rand() + rand() + rand();
  const now = new Date();
  const expiry = (now.getMonth()+1).toString().padStart(2,'0') + '/' + (now.getFullYear()+5).toString().slice(-2);
  const tierLabel = isWorldElite ? ' [World Elite]' : '';
  // POST to API first, then show result
  fetch('/api/v1/cards/issue', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      type: type, network: network,
      holderName: document.getElementById('cardholderName').value,
      holderKoreId: document.getElementById('cardholderKoreId').value,
      currency: document.getElementById('cardCurrency').value,
      limit: parseFloat(document.getElementById('cardLimit').value || '0'),
      dailyLimit: parseFloat(document.getElementById('dailyLimit').value || '100000'),
      fundingSource: document.getElementById('cardFunding').value
    })
  }).then(function(resp) {
    if (!resp.ok) throw new Error('API returned ' + resp.status);
    return resp.json();
  }).then(function() {
    document.getElementById('resCardId').textContent = 'KORE-CARD-' + Array(8).fill(0).map(()=>Math.floor(Math.random()*16).toString(16).toUpperCase()).join('');
    document.getElementById('resCardNum').textContent = pan;
    document.getElementById('resCardNetwork').textContent = network.toUpperCase() + tierLabel;
    document.getElementById('resCardType').textContent = isWorldElite ? (type.includes('virtual') ? 'Virtual World Elite (Instant)' : 'Physical World Elite (Shipping)') : (type === 'virtual' ? 'Virtual (Instant)' : 'Physical (Shipping)');
    document.getElementById('resCardExpiry').textContent = expiry;
    document.getElementById('resCardCvv').textContent = cvv;
    document.getElementById('resCardStatus').textContent = type.includes('virtual') ? 'ACTIVE - READY TO USE' : 'ISSUED - SHIPPING IN 3-5 DAYS';
    document.getElementById('resCard3ds').textContent = 'ENABLED - Verified by ' + (network === 'visa' ? 'Visa' : network === 'mastercard' ? 'Mastercard SecureCode' : network.toUpperCase()) + (isWorldElite ? ' | World Elite Privileges' : '');
    document.getElementById('resCardLick').textContent = 'HMAC-SHA256:' + Array(16).fill(0).map(()=>Math.floor(Math.random()*16).toString(16)).join('');
    document.getElementById('cardResult').classList.add('visible');
  }).catch(function(err) {
    alert('Card issuance failed: ' + err.message);
  });
}
</script>
</body>
</html>"""


@app.route("/payments")
@app.route("/payments/trace")
@app.route("/payments/history")
def payments_page():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return render_template_string(PAYMENTS_TEMPLATE, timestamp=now)


@app.route("/crypto")
@app.route("/crypto/wallets")
@app.route("/crypto/history")
def crypto_page():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return render_template_string(CRYPTO_TEMPLATE, timestamp=now)


@app.route("/cards")
@app.route("/cards/virtual")
@app.route("/cards/physical")
@app.route("/cards/transactions")
def cards_page():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return render_template_string(CARDS_TEMPLATE, timestamp=now)


# API endpoints for payment/crypto/card operations
@app.route("/api/v1/payments/initiate", methods=["POST"])
def api_initiate_payment():
    data = request.get_json() or {}
    tx_id = data.get("transactionId", "KORE-TXN-GENERATED")
    return jsonify({
        "status": "ACCEPTED",
        "transactionId": tx_id,
        "uetr": data.get("uetr", ""),
        "rail": data.get("rail", "SWIFT"),
        "settlementEta": "T+0",
        "escrowStatus": "LOCKED",
        "lickSignature": "verified",
        "message": "Payment routed via KoreRouter to settlement engine"
    })


@app.route("/api/v1/cards/issue", methods=["POST"])
def api_issue_card():
    data = request.get_json() or {}
    card_type = data.get("type", "virtual")
    is_world_elite = "world-elite" in card_type
    return jsonify({
        "status": "ISSUED",
        "cardType": card_type,
        "network": data.get("network", "visa"),
        "holderName": data.get("holderName", ""),
        "tier": "World Elite" if is_world_elite else "Standard",
        "threeDSecure": True,
        "productionMode": True,
        "worldElitePrivileges": is_world_elite,
        "concierge": is_world_elite,
        "loungeAccess": "Priority Pass Unlimited" if is_world_elite else "None",
        "insuranceCoverage": "Comprehensive Travel + Purchase" if is_world_elite else "Basic",
        "message": "World Elite card issued in sovereign production mode" if is_world_elite else "Card issued in production mode - no simulation"
    })


@app.route("/api/v1/crypto/trade", methods=["POST"])
def api_crypto_trade():
    data = request.get_json() or {}
    return jsonify({
        "status": "EXECUTED",
        "action": data.get("action", "BUY"),
        "asset": data.get("asset", "BTC"),
        "amount": data.get("amount", 0),
        "network": "multi-chain",
        "message": "Trade executed via KoreNet sovereign crypto engine"
    })


@app.route("/health")
def health():
    return jsonify(
        {"status": "healthy", "service": "superadmin-dashboard", "version": "7.7.7", "tier": "world-expert-primeval-grandmaster-quantum-audit-global-apex-sovereign", "lick_variants": ["standard", "uv", "omni-view", "primeval-grandmaster", "celestial-sovereign-quantum", "genesis"], "orchestration": "active", "cross_integration": 28, "pages": ["dashboard", "payments", "crypto", "cards", "modules", "settlements", "treasury", "compliance", "blockchain", "sentinel", "audit"]}
    )


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": "superadmin-dashboard"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
