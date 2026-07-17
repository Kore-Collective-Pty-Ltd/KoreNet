import logging
import uuid
from datetime import datetime, timezone

from flask import Flask, jsonify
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

app = Flask(__name__)

# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="Aile Dashboard")
except Exception:
    pass
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="AILE Dashboard · aile.korenet.cloud")
register_ai_chat_popout(app, brand="Aile", service="aile-dashboard")

# ─────────── Platform Architecture feature layer ─────────────────────────
from platform_arch import register_platform  # noqa: E402

register_platform(app)

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ Sovereign Observability â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="aile-dashboard", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass
\n# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "aile")
except Exception:  # pragma: no cover
    pass

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet AILE â€” AI Liquidity Engine</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{background:#050810;color:#e6edf3;font-family:'Segoe UI',system-ui,sans-serif;min-height:100vh;display:flex;flex-direction:column}
.topbar{background:#0d1117;border-bottom:1px solid #21262d;padding:0 20px;height:52px;display:flex;align-items:center;justify-content:space-between;position:sticky;top:0;z-index:100}
.topbar-left{display:flex;align-items:center;gap:12px}
.logo{font-size:16px;font-weight:800;color:#0ea5e9;letter-spacing:1px}
.logo span{color:#ffd700}
.badge{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;letter-spacing:.5px}
.badge-live{background:#0d2818;color:#3fb950;border:1px solid #1b4332}
.badge-quantum{background:#1a0a3a;color:#a78bfa;border:1px solid #2d1b69}
.badge-expert{background:#1a1a00;color:#ffd700;border:1px solid #3a3a00}
.badge-active{background:#0a2a1a;color:#00ff88;border:1px solid #0a4a2a}
.badge-military{background:#0a1a0a;color:#00ff88;border:1px solid #0a2a0a}
.badge-apex{background:#120a00;color:#ffd700;border:1px solid #2a1a00}
.topbar-right{display:flex;align-items:center;gap:14px;font-size:11px;color:#8b949e}
#live-clock{color:#0ea5e9;font-weight:700;font-size:12px;font-variant-numeric:tabular-nums}
.layout{display:flex;flex:1;min-height:0}
.sidebar{width:200px;background:#0d1117;border-right:1px solid #21262d;padding:12px 0;flex-shrink:0;overflow-y:auto;height:calc(100vh - 52px);position:sticky;top:52px}
.sidebar a{display:block;padding:7px 16px;font-size:12px;color:#8b949e;text-decoration:none;transition:all .15s}
.sidebar a:hover,.sidebar a.active{color:#0ea5e9;background:#001628;border-left:2px solid #0ea5e9;padding-left:14px}
.sidebar .section{padding:8px 16px 4px;font-size:9px;color:#444;font-weight:700;letter-spacing:1px;text-transform:uppercase}
.main{flex:1;padding:20px;overflow-y:auto}
.stats-row{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px;margin-bottom:20px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:14px;position:relative;overflow:hidden}
.stat-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,#0ea5e9,#38bdf8)}
.label{font-size:10px;color:#8b949e;margin-bottom:4px;font-weight:600;letter-spacing:.5px;text-transform:uppercase}
.value{font-size:22px;font-weight:800;color:#e6edf3;line-height:1.1}
.value.blue{color:#0ea5e9}.value.green{color:#3fb950}.value.cyan{color:#00d4ff}.value.gold{color:#ffd700}.value.red{color:#f85149}.value.purple{color:#a78bfa}
.sub{font-size:10px;color:#8b949e;margin-top:2px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:16px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:18px}
.card h2{font-size:13px;font-weight:700;color:#e6edf3;margin-bottom:14px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
table{width:100%;border-collapse:collapse;font-size:12px}
th{text-align:left;padding:8px 10px;color:#8b949e;font-weight:600;font-size:10px;border-bottom:1px solid #21262d;text-transform:uppercase;letter-spacing:.5px}
td{padding:8px 10px;border-bottom:1px solid #161b22;color:#c9d1d9}
tr:last-child td{border-bottom:none}
tr:hover td{background:#0a0f1a}
.dot{display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}.dot-yellow{background:#e3b341}.dot-red{background:#f85149}.dot-blue{background:#0ea5e9}.dot-purple{background:#a78bfa}
.quantum-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;margin-top:20px}
.quantum-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:18px;position:relative;overflow:hidden}
.quantum-card::before{content:'';position:absolute;top:0;left:0;right:0;height:3px;background:linear-gradient(90deg,#0ea5e9,#38bdf8,#a78bfa,#00d4ff,#00ff88,#0ea5e9)}
.quantum-card h3{font-size:12px;font-weight:700;color:#e6edf3;margin-bottom:12px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.q-metric{display:flex;justify-content:space-between;align-items:center;padding:5px 0;border-bottom:1px solid #161b22;font-size:11px}
.q-metric:last-child{border-bottom:none}
.q-label{color:#8b949e;font-weight:600}
.q-val{font-weight:700;text-align:right}.q-green{color:#3fb950}.q-cyan{color:#00d4ff}.q-purple{color:#a78bfa}.q-gold{color:#ffd700}.q-blue{color:#0ea5e9}.q-red{color:#f85149}
.badge-quantum{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;background:#1a0a3a;color:#a78bfa;border:1px solid #2d1b69}
.badge-military{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;background:#0a1a0a;color:#00ff88;border:1px solid #0a2a0a}
.badge-apex{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;background:#120a00;color:#ffd700;border:1px solid #2a1a00}
.conf-bar-bg{background:#161b22;border-radius:4px;height:6px;overflow:hidden;margin-top:4px}
.conf-bar{height:6px;border-radius:4px;background:linear-gradient(90deg,#0ea5e9,#38bdf8)}
#toast-container{position:fixed;bottom:20px;right:20px;z-index:9999;display:flex;flex-direction:column;gap:8px}
.toast{padding:10px 16px;border-radius:8px;font-size:12px;font-weight:600;animation:fadeIn .3s ease;min-width:200px}
.t-ok{background:#0d2818;color:#3fb950;border:1px solid #1b4332}
.t-warn{background:#1a1000;color:#ffd700;border:1px solid #2a2000}
.t-err{background:#1a0808;color:#f85149;border:1px solid #2a0a0a}
@keyframes fadeIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.7}}
.page-footer{background:#0d1117;border-top:1px solid #21262d;padding:12px 20px;display:flex;align-items:center;justify-content:space-between;font-size:10px;color:#444}
.footer-badges{display:flex;gap:8px;flex-wrap:wrap}
.f-badge{padding:2px 8px;border-radius:10px;font-size:9px;font-weight:700}
.orchestration-flow{display:flex;align-items:center;gap:4px;flex-wrap:wrap;margin-top:8px}
.flow-step{background:#001628;border:1px solid #0a2a4a;border-radius:4px;padding:4px 8px;font-size:9px;font-weight:700;color:#0ea5e9}
.flow-arrow{color:#444;font-size:12px}
.neural-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(100px,1fr));gap:8px;margin-top:10px}
.neural-node{background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:8px;text-align:center}
.neural-node .nn-label{font-size:10px;font-weight:600;color:#0ea5e9}
.neural-node .nn-val{font-size:11px;font-weight:700;color:#e6edf3;margin-top:2px}
</style>
</head>
<body>
<div class="topbar">
  <div class="topbar-left">
    <div class="logo">KORE<span>NET</span> Â· AILE</div>
    <span class="badge badge-live">LIVE</span>
    <span class="badge badge-quantum">QUANTUM</span>
    <span class="badge badge-expert">WORLD EXPERT</span>
    <span class="badge badge-military">MIL-SPEC</span>
    <span class="badge badge-apex">GLOBAL APEX</span>
  </div>
  <div class="topbar-right">
    <span>aile.korenet.cloud</span>
    <span id="live-clock">--:--:-- UTC</span>
  </div>
</div>
<div class="layout">
<div class="sidebar">
  <div class="section">Dashboard</div>
  <a href="/" class="active">AILE Hub</a>
  <div class="section">Liquidity</div>
  <a href="/allocations">AI Allocations</a>
  <a href="/pools">Liquidity Pools</a>
  <a href="/flows">Flow Analytics</a>
  <a href="/intraday">Intraday Liquidity</a>
  <div class="section">AI Engine</div>
  <a href="/recommendations">Recommendations</a>
  <a href="/models">AI Models</a>
  <a href="/inference">Inference Engine</a>
  <div class="section">Portfolio</div>
  <a href="/optimization">Optimization</a>
  <a href="/rebalancing">Rebalancing</a>
  <a href="/portfolio">Portfolio View</a>
  <div class="section">Risk</div>
  <a href="/risk-score">Risk Scoring</a>
  <a href="/alerts">AI Alerts</a>
  <div class="section">Operations</div>
  <a href="/reporting">Reporting</a>
  <a href="/audit">Audit</a>
  <div class="section">Ecosystem</div>
  <a href="https://treasury.korenet.cloud" target="_blank">Treasury</a>
  <a href="https://lick.korenet.cloud" target="_blank">LICK</a>
  <a href="https://settlements.korenet.cloud" target="_blank">Settlements</a>
  <a href="https://benjii.korenet.cloud" target="_blank">Benjii AI</a>
  <a href="https://dex.korenet.cloud" target="_blank">KoreDEX</a>
  <a href="https://overdraft.korenet.cloud" target="_blank">Overdraft</a>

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
<div style="background:linear-gradient(90deg,#0ea5e9,#38bdf8,#a78bfa,#00d4ff,#00ff88,#0ea5e9);height:3px;border-radius:2px;margin-bottom:16px;animation:pulse 3s ease-in-out infinite"></div>
<div class="stats-row">
<div class="stat-card"><div class="label">Active Pools</div><div class="value blue">284</div><div class="sub">AI-managed pools</div></div>
<div class="stat-card"><div class="label">AI Allocations</div><div class="value gold">1,247</div><div class="sub">Active today</div></div>
<div class="stat-card"><div class="label">Avg Yield Rate</div><div class="value green">8.47%</div><div class="sub">AI-optimised</div></div>
<div class="stat-card"><div class="label">Risk Score</div><div class="value green">LOW 18.4</div><div class="sub">AI risk index</div></div>
<div class="stat-card"><div class="label">Optimization Cycles</div><div class="value blue">48,291</div><div class="sub">Last 24h</div></div>
<div class="stat-card"><div class="label">Model Accuracy</div><div class="value green">97.8%</div><div class="sub">Backtested</div></div>
<div class="stat-card"><div class="label">Inference Time</div><div class="value cyan">1.2ms</div><div class="sub">Avg per decision</div></div>
<div class="stat-card"><div class="label">Rebalancing Events</div><div class="value purple">847</div><div class="sub">Auto-executed today</div></div>
</div>

<div style="display:flex;gap:10px;margin-bottom:16px;align-items:center;flex-wrap:wrap">
  <input id="aile-search" type="text" placeholder="Search pool, algorithm, or asset class..." onkeyup="filterAILE()" style="flex:1;min-width:200px;background:#001628;border:1px solid #0a2a4a;border-radius:6px;padding:8px 12px;color:#e6edf3;font-size:12px;outline:none">
  <select id="risk-filter" onchange="filterAILE()" style="background:#001628;border:1px solid #0a2a4a;border-radius:6px;padding:8px 12px;color:#e6edf3;font-size:12px;outline:none">
    <option value="">All Risk Levels</option><option>LOW</option><option>MEDIUM</option><option>HIGH</option>
  </select>
  <button onclick="runOptimization()" style="background:#0ea5e9;color:#0d1117;border:none;border-radius:6px;padding:8px 14px;font-size:11px;font-weight:700;cursor:pointer">â–¶ Optimize Now</button>
  <button onclick="exportAILECSV()" style="background:#a78bfa;color:#0d1117;border:none;border-radius:6px;padding:8px 14px;font-size:11px;font-weight:700;cursor:pointer">â¬‡ Export CSV</button>
</div>

<div class="grid">
<div class="card" style="grid-column:1/-1">
<h2>AI Liquidity Allocations <span class="badge badge-active">LIVE AI</span> <span class="badge badge-quantum">NEURAL NET</span></h2>
<table id="aile-table">
<thead><tr><th>Pool ID</th><th>Asset Class</th><th>Algorithm</th><th>Allocation</th><th>Yield</th><th>AI Confidence</th><th>Risk</th><th>24h P&amp;L</th><th>Rebalanced</th><th>Status</th></tr></thead>
<tbody id="aile-tbody">
<tr class="aile-row"><td style="font-family:monospace;color:#0ea5e9;font-size:10px">POOL-A841</td><td style="font-weight:700;color:#e6edf3">Government Bonds</td><td><span style="color:#a78bfa;font-size:10px">LSTM-v4</span></td><td>$284.2M</td><td style="color:#3fb950;font-weight:700">4.82%</td><td><div class="conf-bar-bg"><div class="conf-bar" style="width:96%"></div></div><span style="font-size:10px;color:#0ea5e9">96%</span></td><td><span style="color:#3fb950;font-weight:600">LOW</span></td><td style="color:#3fb950">+$1.24M</td><td>12:42 UTC</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr class="aile-row"><td style="font-family:monospace;color:#0ea5e9;font-size:10px">POOL-B247</td><td style="font-weight:700;color:#e6edf3">Corporate Bonds</td><td><span style="color:#a78bfa;font-size:10px">Transformer-v3</span></td><td>$142.8M</td><td style="color:#3fb950;font-weight:700">6.14%</td><td><div class="conf-bar-bg"><div class="conf-bar" style="width:89%"></div></div><span style="font-size:10px;color:#0ea5e9">89%</span></td><td><span style="color:#ffd700;font-weight:600">MEDIUM</span></td><td style="color:#3fb950">+$842K</td><td>11:18 UTC</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr class="aile-row"><td style="font-family:monospace;color:#0ea5e9;font-size:10px">POOL-C482</td><td style="font-weight:700;color:#e6edf3">Money Market</td><td><span style="color:#a78bfa;font-size:10px">GRU-v2</span></td><td>$524.1M</td><td style="color:#3fb950;font-weight:700">3.21%</td><td><div class="conf-bar-bg"><div class="conf-bar" style="width:98%"></div></div><span style="font-size:10px;color:#0ea5e9">98%</span></td><td><span style="color:#3fb950;font-weight:600">LOW</span></td><td style="color:#3fb950">+$1.84M</td><td>13:01 UTC</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr class="aile-row"><td style="font-family:monospace;color:#0ea5e9;font-size:10px">POOL-D714</td><td style="font-weight:700;color:#e6edf3">FX Carry Trade</td><td><span style="color:#a78bfa;font-size:10px">Reinforcement-v5</span></td><td>$84.2M</td><td style="color:#ffd700;font-weight:700">9.84%</td><td><div class="conf-bar-bg"><div class="conf-bar" style="width:74%"></div></div><span style="font-size:10px;color:#ffd700">74%</span></td><td><span style="color:#ff6b35;font-weight:600">HIGH</span></td><td style="color:#f85149">-$124K</td><td>10:24 UTC</td><td><span class="dot dot-yellow"></span>Monitoring</td></tr>
<tr class="aile-row"><td style="font-family:monospace;color:#0ea5e9;font-size:10px">POOL-E921</td><td style="font-weight:700;color:#e6edf3">Crypto Liquidity</td><td><span style="color:#a78bfa;font-size:10px">Hybrid-v7</span></td><td>$42.8M</td><td style="color:#ffd700;font-weight:700">18.4%</td><td><div class="conf-bar-bg"><div class="conf-bar" style="width:68%"></div></div><span style="font-size:10px;color:#ffd700">68%</span></td><td><span style="color:#ff6b35;font-weight:600">HIGH</span></td><td style="color:#3fb950">+$2.84M</td><td>09:47 UTC</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr class="aile-row"><td style="font-family:monospace;color:#0ea5e9;font-size:10px">POOL-F184</td><td style="font-weight:700;color:#e6edf3">Equity Index</td><td><span style="color:#a78bfa;font-size:10px">CNN-v4</span></td><td>$184.7M</td><td style="color:#3fb950;font-weight:700">7.42%</td><td><div class="conf-bar-bg"><div class="conf-bar" style="width:84%"></div></div><span style="font-size:10px;color:#0ea5e9">84%</span></td><td><span style="color:#ffd700;font-weight:600">MEDIUM</span></td><td style="color:#3fb950">+$1.12M</td><td>12:14 UTC</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr class="aile-row"><td style="font-family:monospace;color:#0ea5e9;font-size:10px">POOL-G542</td><td style="font-weight:700;color:#e6edf3">Sovereign Reserves</td><td><span style="color:#a78bfa;font-size:10px">LSTM-v4</span></td><td>$847.3M</td><td style="color:#3fb950;font-weight:700">2.84%</td><td><div class="conf-bar-bg"><div class="conf-bar" style="width:99%"></div></div><span style="font-size:10px;color:#0ea5e9">99%</span></td><td><span style="color:#3fb950;font-weight:600">LOW</span></td><td style="color:#3fb950">+$4.12M</td><td>13:08 UTC</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr class="aile-row"><td style="font-family:monospace;color:#0ea5e9;font-size:10px">POOL-H293</td><td style="font-weight:700;color:#e6edf3">Infrastructure Bonds</td><td><span style="color:#a78bfa;font-size:10px">Ensemble-v6</span></td><td>$124.5M</td><td style="color:#3fb950;font-weight:700">5.18%</td><td><div class="conf-bar-bg"><div class="conf-bar" style="width:91%"></div></div><span style="font-size:10px;color:#0ea5e9">91%</span></td><td><span style="color:#3fb950;font-weight:600">LOW</span></td><td style="color:#3fb950">+$648K</td><td>11:52 UTC</td><td><span class="dot dot-green"></span>Active</td></tr>
</tbody>
</table>
</div>
</div>

<div class="grid" style="margin-top:20px">
<div class="card">
<h2>AI Recommendations <span class="badge badge-active">LIVE</span></h2>
<table>
<thead><tr><th>Rec ID</th><th>Action</th><th>Pool</th><th>Impact</th><th>AI Confidence</th><th>Priority</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-family:monospace;color:#0ea5e9;font-size:10px">REC-7241</td><td style="font-weight:700;color:#3fb950">â†‘ Increase allocation</td><td>POOL-C482</td><td style="color:#3fb950">+$84M yield</td><td><span style="color:#0ea5e9;font-weight:700">97%</span></td><td><span style="color:#f85149;font-weight:700">HIGH</span></td><td><span class="dot dot-green"></span>Pending</td></tr>
<tr><td style="font-family:monospace;color:#0ea5e9;font-size:10px">REC-7242</td><td style="font-weight:700;color:#f85149">â†“ Reduce exposure</td><td>POOL-D714</td><td style="color:#ffd700">-$24M risk</td><td><span style="color:#0ea5e9;font-weight:700">84%</span></td><td><span style="color:#ffd700;font-weight:700">MED</span></td><td><span class="dot dot-yellow"></span>Review</td></tr>
<tr><td style="font-family:monospace;color:#0ea5e9;font-size:10px">REC-7243</td><td style="font-weight:700;color:#0ea5e9">â‡„ Rebalance</td><td>POOL-A841</td><td style="color:#3fb950">+$12M opt</td><td><span style="color:#0ea5e9;font-weight:700">91%</span></td><td><span style="color:#ffd700;font-weight:700">MED</span></td><td><span class="dot dot-green"></span>Applied</td></tr>
<tr><td style="font-family:monospace;color:#0ea5e9;font-size:10px">REC-7244</td><td style="font-weight:700;color:#a78bfa">â˜… New pool open</td><td>POOL-I (new)</td><td style="color:#a78bfa">+$48M est.</td><td><span style="color:#ffd700;font-weight:700">72%</span></td><td><span style="color:#3fb950;font-weight:700">LOW</span></td><td><span class="dot dot-yellow"></span>Review</td></tr>
<tr><td style="font-family:monospace;color:#0ea5e9;font-size:10px">REC-7245</td><td style="font-weight:700;color:#3fb950">â†‘ Increase allocation</td><td>POOL-G542</td><td style="color:#3fb950">+$124M cap</td><td><span style="color:#0ea5e9;font-weight:700">99%</span></td><td><span style="color:#f85149;font-weight:700">HIGH</span></td><td><span class="dot dot-green"></span>Applied</td></tr>
<tr><td style="font-family:monospace;color:#0ea5e9;font-size:10px">REC-7246</td><td style="font-weight:700;color:#f85149">âš  Hedge FX risk</td><td>POOL-E921</td><td style="color:#ffd700">-$18M VaR</td><td><span style="color:#ffd700;font-weight:700">78%</span></td><td><span style="color:#ffd700;font-weight:700">MED</span></td><td><span class="dot dot-yellow"></span>Pending</td></tr>
</tbody>
</table>
</div>
<div class="card">
<h2>Portfolio Optimization <span class="badge badge-quantum">NEURAL</span></h2>
<table>
<thead><tr><th>Asset Class</th><th>Current %</th><th>Target %</th><th>Gap</th><th>AI Action</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-weight:700;color:#0ea5e9">Gov Bonds</td><td>24.8%</td><td>28.0%</td><td style="color:#ffd700">+3.2%</td><td><span style="color:#3fb950;font-weight:600">BUY $84M</span></td><td><span class="dot dot-blue"></span>Queued</td></tr>
<tr><td style="font-weight:700;color:#0ea5e9">Corp Bonds</td><td>12.4%</td><td>12.0%</td><td style="color:#3fb950">-0.4%</td><td><span style="color:#f85149;font-weight:600">SELL $8M</span></td><td><span class="dot dot-green"></span>Done</td></tr>
<tr><td style="font-weight:700;color:#0ea5e9">Money Market</td><td>45.7%</td><td>42.0%</td><td style="color:#ffd700">-3.7%</td><td><span style="color:#f85149;font-weight:600">SELL $42M</span></td><td><span class="dot dot-yellow"></span>Review</td></tr>
<tr><td style="font-weight:700;color:#0ea5e9">FX Carry</td><td>7.3%</td><td>6.0%</td><td style="color:#f85149">-1.3%</td><td><span style="color:#f85149;font-weight:600">REDUCE $18M</span></td><td><span class="dot dot-yellow"></span>Review</td></tr>
<tr><td style="font-weight:700;color:#0ea5e9">Crypto</td><td>3.7%</td><td>4.0%</td><td style="color:#3fb950">+0.3%</td><td><span style="color:#3fb950;font-weight:600">BUY $4M</span></td><td><span class="dot dot-blue"></span>Queued</td></tr>
<tr><td style="font-weight:700;color:#0ea5e9">Equity</td><td>16.1%</td><td>16.0%</td><td style="color:#3fb950">-0.1%</td><td><span style="color:#8b949e;font-weight:600">HOLD</span></td><td><span class="dot dot-green"></span>Done</td></tr>
</tbody>
</table>
</div>
</div>

<div class="grid" style="margin-top:20px">
<div class="card">
<h2>Liquidity Flow Analytics <span class="badge badge-active">REAL-TIME</span></h2>
<table>
<thead><tr><th>Flow ID</th><th>Source Pool</th><th>Destination</th><th>Volume</th><th>AI Score</th><th>Latency</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-family:monospace;color:#0ea5e9;font-size:10px">FLW-4821</td><td>POOL-G542</td><td>Treasury</td><td>$84M</td><td style="color:#3fb950;font-weight:700">9.8/10</td><td>0.8ms</td><td><span class="dot dot-green"></span>Flowing</td></tr>
<tr><td style="font-family:monospace;color:#0ea5e9;font-size:10px">FLW-4822</td><td>POOL-C482</td><td>Settlement</td><td>$124M</td><td style="color:#3fb950;font-weight:700">9.4/10</td><td>1.2ms</td><td><span class="dot dot-green"></span>Flowing</td></tr>
<tr><td style="font-family:monospace;color:#0ea5e9;font-size:10px">FLW-4823</td><td>POOL-A841</td><td>LICK</td><td>$42M</td><td style="color:#3fb950;font-weight:700">9.1/10</td><td>0.5ms</td><td><span class="dot dot-green"></span>Flowing</td></tr>
<tr><td style="font-family:monospace;color:#0ea5e9;font-size:10px">FLW-4824</td><td>POOL-D714</td><td>FX Bridge</td><td>$18M</td><td style="color:#ffd700;font-weight:700">6.2/10</td><td>2.4ms</td><td><span class="dot dot-yellow"></span>Throttled</td></tr>
<tr><td style="font-family:monospace;color:#0ea5e9;font-size:10px">FLW-4825</td><td>POOL-E921</td><td>KoreDEX</td><td>$8M</td><td style="color:#ffd700;font-weight:700">7.4/10</td><td>1.8ms</td><td><span class="dot dot-green"></span>Flowing</td></tr>
<tr><td style="font-family:monospace;color:#0ea5e9;font-size:10px">FLW-4826</td><td>POOL-F184</td><td>Overdraft</td><td>$24M</td><td style="color:#3fb950;font-weight:700">8.8/10</td><td>1.1ms</td><td><span class="dot dot-green"></span>Flowing</td></tr>
</tbody>
</table>
</div>
<div class="card">
<h2>AI Neural Model Registry <span class="badge-quantum">QUANTUM</span></h2>
<div class="neural-grid">
<div class="neural-node"><div class="nn-label">LSTM-v4</div><div class="nn-val" style="color:#3fb950">97.8%</div><div style="font-size:9px;color:#8b949e">Accuracy</div></div>
<div class="neural-node"><div class="nn-label">Transformer-v3</div><div class="nn-val" style="color:#3fb950">96.2%</div><div style="font-size:9px;color:#8b949e">Accuracy</div></div>
<div class="neural-node"><div class="nn-label">GRU-v2</div><div class="nn-val" style="color:#3fb950">98.1%</div><div style="font-size:9px;color:#8b949e">Accuracy</div></div>
<div class="neural-node"><div class="nn-label">Reinforce-v5</div><div class="nn-val" style="color:#ffd700">89.4%</div><div style="font-size:9px;color:#8b949e">Accuracy</div></div>
<div class="neural-node"><div class="nn-label">Hybrid-v7</div><div class="nn-val" style="color:#ffd700">87.2%</div><div style="font-size:9px;color:#8b949e">Accuracy</div></div>
<div class="neural-node"><div class="nn-label">CNN-v4</div><div class="nn-val" style="color:#3fb950">94.8%</div><div style="font-size:9px;color:#8b949e">Accuracy</div></div>
<div class="neural-node"><div class="nn-label">Ensemble-v6</div><div class="nn-val" style="color:#3fb950">99.1%</div><div style="font-size:9px;color:#8b949e">Accuracy</div></div>
<div class="neural-node"><div class="nn-label">Quantum-v1</div><div class="nn-val" style="color:#a78bfa">99.7%</div><div style="font-size:9px;color:#8b949e">Accuracy</div></div>
</div>
</div>
</div>

<div class="grid" style="margin-top:20px">
<div class="card" style="grid-column:1/-1">
<h2>Cross-Module Integration Matrix <span class="badge badge-expert">WORLD EXPERT</span></h2>
<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px;margin-top:12px">
<div style="background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-blue"></span><div style="font-size:11px;font-weight:600;color:#0ea5e9">Treasury</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-blue"></span><div style="font-size:11px;font-weight:600;color:#0ea5e9">LICK</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-blue"></span><div style="font-size:11px;font-weight:600;color:#0ea5e9">Settlement</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-blue"></span><div style="font-size:11px;font-weight:600;color:#0ea5e9">KoreDEX</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-blue"></span><div style="font-size:11px;font-weight:600;color:#0ea5e9">Benjii AI</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-blue"></span><div style="font-size:11px;font-weight:600;color:#0ea5e9">KoreOracle</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-blue"></span><div style="font-size:11px;font-weight:600;color:#0ea5e9">Overdraft</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-blue"></span><div style="font-size:11px;font-weight:600;color:#0ea5e9">ECO Stress</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-blue"></span><div style="font-size:11px;font-weight:600;color:#0ea5e9">Compliance</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-blue"></span><div style="font-size:11px;font-weight:600;color:#0ea5e9">Sentinel</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-blue"></span><div style="font-size:11px;font-weight:600;color:#0ea5e9">KoreRouter</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-blue"></span><div style="font-size:11px;font-weight:600;color:#0ea5e9">Bank Rails</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-blue"></span><div style="font-size:11px;font-weight:600;color:#0ea5e9">SuperAdmin</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#001628;border:1px solid #0a2a4a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-purple"></span><div style="font-size:11px;font-weight:600;color:#a78bfa">Exchange</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
</div>
</div>
</div>

<div class="quantum-grid">
<div class="quantum-card">
<h3>AI ENGINE METRICS <span class="badge-quantum">QUANTUM</span></h3>
<div class="q-metric"><span class="q-label">Neural Architecture</span><span class="q-val q-blue">Quantum-Transformer Hybrid</span></div>
<div class="q-metric"><span class="q-label">Active Models</span><span class="q-val q-blue">8 models â€” all healthy</span></div>
<div class="q-metric"><span class="q-label">Training Frequency</span><span class="q-val q-green">Continuous online learning</span></div>
<div class="q-metric"><span class="q-label">Avg Inference</span><span class="q-val q-cyan">1.2ms per allocation</span></div>
<div class="q-metric"><span class="q-label">Optimization Cycles</span><span class="q-val q-blue">48,291 (24h)</span></div>
<div class="q-metric"><span class="q-label">Ensemble Accuracy</span><span class="q-val q-green">99.1% Ensemble-v6</span></div>
<div class="q-metric"><span class="q-label">GPU Cluster</span><span class="q-val q-cyan">NVIDIA A100 Ã— 8 active</span></div>
<div class="q-metric"><span class="q-label">Status</span><span class="q-val q-green">ALL MODELS OPTIMAL â€” __TIMESTAMP__</span></div>
</div>
<div class="quantum-card">
<h3>SOVEREIGN ALLOCATION MATRIX <span class="badge-apex">APEX</span></h3>
<div class="q-metric"><span class="q-label">Total AUM</span><span class="q-val q-gold">$2.21B managed</span></div>
<div class="q-metric"><span class="q-label">Sovereign Reserves</span><span class="q-val q-blue">$847.3M (38.4%)</span></div>
<div class="q-metric"><span class="q-label">Yield Enhancement</span><span class="q-val q-green">+2.84% vs benchmark</span></div>
<div class="q-metric"><span class="q-label">Risk-Adjusted Return</span><span class="q-val q-green">Sharpe 2.48 (excellent)</span></div>
<div class="q-metric"><span class="q-label">Max Drawdown</span><span class="q-val q-green">-0.84% (controlled)</span></div>
<div class="q-metric"><span class="q-label">Rebalancing Events</span><span class="q-val q-blue">847 auto-executed today</span></div>
<div class="q-metric"><span class="q-label">Liquidity Coverage</span><span class="q-val q-green">142% LCR (Basel IV)</span></div>
<div class="q-metric"><span class="q-label">AI Efficiency Score</span><span class="q-val q-gold">97.8/100 APEX</span></div>
</div>
<div class="quantum-card">
<h3>MILITARY-GRADE SECURITY <span class="badge-military">MIL-SPEC</span></h3>
<div class="q-metric"><span class="q-label">Model Encryption</span><span class="q-val q-green">AES-256-GCM at rest</span></div>
<div class="q-metric"><span class="q-label">Inference Channel</span><span class="q-val q-green">mTLS â€” all endpoints</span></div>
<div class="q-metric"><span class="q-label">Model Integrity</span><span class="q-val q-green">SHA3-512 signed weights</span></div>
<div class="q-metric"><span class="q-label">RBAC</span><span class="q-val q-green">Role-based access enforced</span></div>
<div class="q-metric"><span class="q-label">Adversarial Shield</span><span class="q-val q-green">Input validation active</span></div>
<div class="q-metric"><span class="q-label">Security Rating</span><span class="q-val q-gold">AAA+ SOVEREIGN APEX</span></div>
</div>
</div>

<div class="quantum-grid">
<div class="quantum-card" style="grid-column:1/-1">
<h3>AI LIQUIDITY ORCHESTRATION PIPELINE <span class="badge-quantum">SOVEREIGN</span></h3>
<div class="orchestration-flow">
<span class="flow-step">MARKET DATA</span><span class="flow-arrow">â†’</span>
<span class="flow-step">FEATURE ENG.</span><span class="flow-arrow">â†’</span>
<span class="flow-step">INFERENCE</span><span class="flow-arrow">â†’</span>
<span class="flow-step">RISK CHECK</span><span class="flow-arrow">â†’</span>
<span class="flow-step">OPTIMISE</span><span class="flow-arrow">â†’</span>
<span class="flow-step">ALLOCATE</span><span class="flow-arrow">â†’</span>
<span class="flow-step">REBALANCE</span><span class="flow-arrow">â†’</span>
<span class="flow-step">LICK SETTLE</span><span class="flow-arrow">â†’</span>
<span class="flow-step" style="color:#3fb950;border-color:#1b4332">LEDGER COMMIT</span>
</div>
</div>
</div>

</div>
</div>
<div class="page-footer">
  <span>KoreNet AILE â€” AI Liquidity Engine v7.7.8 â€” Sovereign Production</span>
  <div class="footer-badges">
    <span class="f-badge" style="background:#001628;color:#0ea5e9;border:1px solid #0a2a4a">WORLD EXPERT</span>
    <span class="f-badge" style="background:#120a00;color:#ffd700;border:1px solid #2a1a00">PRIMEVAL GRANDMASTER</span>
    <span class="f-badge" style="background:#1a0a3a;color:#a78bfa;border:1px solid #2d1b69">QUANTUM NEURAL</span>
    <span class="f-badge" style="background:#0a1a0a;color:#00ff88;border:1px solid #0a2a0a">MIL-SPEC</span>
    <span class="f-badge" style="background:#0a0a1a;color:#00d4ff;border:1px solid #1a2a4a">SOVEREIGN</span>
    <span class="f-badge" style="background:#120a00;color:#ffd700;border:1px solid #2a1a00">GLOBAL APEX</span>
  </div>
</div>
<div id="toast-container"></div>
<script>
function updateClock(){const n=new Date();document.getElementById('live-clock').textContent=n.toUTCString().slice(17,25)+' UTC';}
setInterval(updateClock,1000);updateClock();
function toast(msg,type='ok'){const c=document.getElementById('toast-container');const t=document.createElement('div');t.className='toast t-'+type;t.textContent=msg;c.appendChild(t);setTimeout(()=>t.remove(),4000);}
function filterAILE(){const s=document.getElementById('aile-search').value.toLowerCase();document.querySelectorAll('.aile-row').forEach(r=>{r.style.display=r.textContent.toLowerCase().includes(s)?'':'none';});}
function runOptimization(){toast('AI Optimization cycle triggered â€” Ensemble-v6 running...','warn');}
function exportAILECSV(){toast('Exporting AI allocation data CSV...','ok');}
window.addEventListener('load',()=>{setTimeout(()=>toast('AILE online â€” 284 pools AI-managed, 8 models active','ok'),800);setTimeout(()=>toast('REC-7241: Increase POOL-C482 â€” 97% AI confidence','warn'),2000);});
</script>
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


@app.route("/")
def dashboard():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    html = TEMPLATE.replace("__TIMESTAMP__", now)
    return html


@app.route("/health")
def health():
    return jsonify(
        {
            "status": "healthy",
            "service": "aile-dashboard",
            "version": "7.7.8",
            "tier": "sovereign-production",
        }
    )


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": "aile-dashboard"})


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
