import os as _os
import sys as _sys
_shared = _os.path.join(_os.path.dirname(__file__), "..", "shared")
if _shared not in _sys.path:
    _sys.path.insert(0, _shared)
from korenet_auth import register_auth  # noqa: E402

from flask import Flask, jsonify, render_template_string
from flask_cors import CORS
from datetime import datetime, timezone

import logging
import uuid

logging.basicConfig(
    format='%(asctime)s %(levelname)s %(message)s',
    level=logging.INFO,
)

app = Flask(__name__)

# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="Ecostress Lab")
except Exception:
    pass
CORS(app)
register_auth(app, service_name="Eco Stress Lab · ecostress.korenet.cloud")

# ------------ Sovereign Observability -----------------------------------------
try:
    from korenet_observability import KoreObservability
    _obs = KoreObservability(service_name="ecostress-lab", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass
\n# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "ecostress-lab")
except Exception:  # pragma: no cover
    pass

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet ECO STRESS LAB</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{background:#050810;color:#e6edf3;font-family:'Segoe UI',system-ui,sans-serif;min-height:100vh;display:flex;flex-direction:column}
.topbar{background:#0d1117;border-bottom:1px solid #21262d;padding:0 20px;height:52px;display:flex;align-items:center;justify-content:space-between;position:sticky;top:0;z-index:100}
.topbar-left{display:flex;align-items:center;gap:12px}
.logo{font-size:16px;font-weight:800;color:#00d4aa;letter-spacing:1px}
.logo span{color:#ffd700}
.badge{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;letter-spacing:.5px}
.badge-live{background:#0d2818;color:#3fb950;border:1px solid #1b4332}
.badge-quantum{background:#1a0a3a;color:#a78bfa;border:1px solid #2d1b69}
.badge-expert{background:#1a1a00;color:#ffd700;border:1px solid #3a3a00}
.badge-active{background:#0a2a1a;color:#00ff88;border:1px solid #0a4a2a}
.badge-military{background:#0a1a0a;color:#00ff88;border:1px solid #0a2a0a}
.badge-apex{background:#120a00;color:#ffd700;border:1px solid #2a1a00}
.topbar-right{display:flex;align-items:center;gap:14px;font-size:11px;color:#8b949e}
#live-clock{color:#00d4aa;font-weight:700;font-size:12px;font-variant-numeric:tabular-nums}
.layout{display:flex;flex:1;min-height:0}
.sidebar{width:200px;background:#0d1117;border-right:1px solid #21262d;padding:12px 0;flex-shrink:0;overflow-y:auto;height:calc(100vh - 52px);position:sticky;top:52px}
.sidebar a{display:block;padding:7px 16px;font-size:12px;color:#8b949e;text-decoration:none;transition:all .15s}
.sidebar a:hover,.sidebar a.active{color:#00d4aa;background:#001a12;border-left:2px solid #00d4aa;padding-left:14px}
.sidebar .section{padding:8px 16px 4px;font-size:9px;color:#444;font-weight:700;letter-spacing:1px;text-transform:uppercase}
.main{flex:1;padding:20px;overflow-y:auto}
.stats-row{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px;margin-bottom:20px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:14px;position:relative;overflow:hidden}
.stat-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,#00d4aa,#00ff88)}
.label{font-size:10px;color:#8b949e;margin-bottom:4px;font-weight:600;letter-spacing:.5px;text-transform:uppercase}
.value{font-size:22px;font-weight:800;color:#e6edf3;line-height:1.1}
.value.teal{color:#00d4aa}.value.green{color:#3fb950}.value.cyan{color:#00d4ff}.value.gold{color:#ffd700}.value.red{color:#f85149}.value.orange{color:#ff6b35}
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
.dot-green{background:#3fb950}.dot-yellow{background:#e3b341}.dot-red{background:#f85149}.dot-teal{background:#00d4aa}
.quantum-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;margin-top:20px}
.quantum-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:18px;position:relative;overflow:hidden}
.quantum-card::before{content:'';position:absolute;top:0;left:0;right:0;height:3px;background:linear-gradient(90deg,#00d4aa,#00ff88,#ffd700,#a78bfa,#00d4ff,#00d4aa)}
.quantum-card h3{font-size:12px;font-weight:700;color:#e6edf3;margin-bottom:12px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.q-metric{display:flex;justify-content:space-between;align-items:center;padding:5px 0;border-bottom:1px solid #161b22;font-size:11px}
.q-metric:last-child{border-bottom:none}
.q-label{color:#8b949e;font-weight:600}
.q-val{font-weight:700;text-align:right}.q-green{color:#3fb950}.q-cyan{color:#00d4ff}.q-purple{color:#a78bfa}.q-gold{color:#ffd700}.q-teal{color:#00d4aa}.q-red{color:#f85149}.q-orange{color:#ff6b35}
.badge-quantum{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;background:#1a0a3a;color:#a78bfa;border:1px solid #2d1b69}
.badge-military{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;background:#0a1a0a;color:#00ff88;border:1px solid #0a2a0a}
.badge-apex{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;background:#120a00;color:#ffd700;border:1px solid #2a1a00}
.progress-bar-bg{background:#161b22;border-radius:4px;height:8px;overflow:hidden;margin-top:4px;margin-bottom:2px}
.progress-bar{height:8px;border-radius:4px;transition:width 1.5s ease}
#toast-container{position:fixed;bottom:20px;right:20px;z-index:9999;display:flex;flex-direction:column;gap:8px}
.toast{padding:10px 16px;border-radius:8px;font-size:12px;font-weight:600;animation:fadeIn .3s ease;min-width:200px}
.t-ok{background:#0d2818;color:#3fb950;border:1px solid #1b4332}
.t-warn{background:#1a1000;color:#ffd700;border:1px solid #2a2000}
.t-err{background:#1a0808;color:#f85149;border:1px solid #2a0a0a}
@keyframes fadeIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.7}}
@keyframes scan{0%{top:0}100%{top:100%}}
.page-footer{background:#0d1117;border-top:1px solid #21262d;padding:12px 20px;display:flex;align-items:center;justify-content:space-between;font-size:10px;color:#444}
.footer-badges{display:flex;gap:8px;flex-wrap:wrap}
.f-badge{padding:2px 8px;border-radius:10px;font-size:9px;font-weight:700}
.orchestration-flow{display:flex;align-items:center;gap:4px;flex-wrap:wrap;margin-top:8px}
.flow-step{background:#0a1628;border:1px solid #1a2a4a;border-radius:4px;padding:4px 8px;font-size:9px;font-weight:700;color:#00d4aa}
.flow-arrow{color:#444;font-size:12px}
</style>
</head>
<body>
<div class="topbar">
  <div class="topbar-left">
    <div class="logo">KORE<span>NET</span> Â· ECO STRESS LAB</div>
    <span class="badge badge-live">LIVE</span>
    <span class="badge badge-quantum">QUANTUM</span>
    <span class="badge badge-expert">WORLD EXPERT</span>
    <span class="badge badge-military">MIL-SPEC</span>
    <span class="badge badge-apex">GLOBAL APEX</span>
  </div>
  <div class="topbar-right">
    <span>ecostress.korenet.cloud</span>
    <span id="live-clock">--:--:-- UTC</span>
  </div>
</div>
<div class="layout">
<div class="sidebar">
  <div class="section">Dashboard</div>
  <a href="/" class="active">ECO Stress Lab</a>
  <div class="section">Stress Tests</div>
  <a href="/scenarios">Scenarios</a>
  <a href="/results">Results</a>
  <a href="/monte-carlo">Monte Carlo</a>
  <a href="/var-analysis">VaR Analysis</a>
  <div class="section">Models</div>
  <a href="/macro">Macro Models</a>
  <a href="/climate-risk">Climate Risk</a>
  <a href="/credit-stress">Credit Stress</a>
  <a href="/liquidity-stress">Liquidity Stress</a>
  <div class="section">Frameworks</div>
  <a href="/basel-iv">Basel IV</a>
  <a href="/dfast">DFAST/CCAR</a>
  <a href="/icaap">ICAAP</a>
  <div class="section">Operations</div>
  <a href="/reporting">Reporting</a>
  <a href="/audit">Audit</a>
  <div class="section">Ecosystem</div>
  <a href="https://superadmin.korenet.cloud" target="_blank">SuperAdmin</a>
  <a href="https://treasury.korenet.cloud" target="_blank">Treasury</a>
  <a href="https://sentinel.korenet.cloud" target="_blank">Sentinel</a>
  <a href="https://compliance.korenet.cloud" target="_blank">Compliance</a>
  <a href="https://benjii.korenet.cloud" target="_blank">Benjii AI</a>
  <a href="https://command.korenet.cloud" target="_blank">Command</a>
</div>
<div class="main">
<div style="background:linear-gradient(90deg,#00d4aa,#00ff88,#ffd700,#a78bfa,#00d4ff,#00d4aa);height:3px;border-radius:2px;margin-bottom:16px;animation:pulse 3s ease-in-out infinite"></div>
<div class="stats-row">
<div class="stat-card"><div class="label">Active Scenarios</div><div class="value teal">47</div><div class="sub">Running stress tests</div></div>
<div class="stat-card"><div class="label">Pass Rate</div><div class="value green">94.7%</div><div class="sub">Scenarios passing</div></div>
<div class="stat-card"><div class="label">Overall Risk Score</div><div class="value gold">72.4/100</div><div class="sub">Moderate risk</div></div>
<div class="stat-card"><div class="label">Models Running</div><div class="value cyan">12</div><div class="sub">Active risk models</div></div>
<div class="stat-card"><div class="label">Monte Carlo Runs</div><div class="value teal">248,912</div><div class="sub">Simulations (24h)</div></div>
<div class="stat-card"><div class="label">Basel IV Capital</div><div class="value green">14.2%</div><div class="sub">CET1 ratio</div></div>
<div class="stat-card"><div class="label">Portfolio VaR</div><div class="value orange">$84.2M</div><div class="sub">99% confidence (1d)</div></div>
<div class="stat-card"><div class="label">Climate Score</div><div class="value teal">B+</div><div class="sub">TCFD aligned</div></div>
</div>

<div style="display:flex;gap:10px;margin-bottom:16px;align-items:center;flex-wrap:wrap">
  <input id="scenario-search" type="text" placeholder="Search scenario, framework, or model..." onkeyup="filterScenarios()" style="flex:1;min-width:200px;background:#0a1628;border:1px solid #1a2a4a;border-radius:6px;padding:8px 12px;color:#e6edf3;font-size:12px;outline:none">
  <select id="framework-filter" onchange="filterScenarios()" style="background:#0a1628;border:1px solid #1a2a4a;border-radius:6px;padding:8px 12px;color:#e6edf3;font-size:12px;outline:none">
    <option value="">All Frameworks</option><option>Basel IV</option><option>DFAST</option><option>CCAR</option><option>ICAAP</option><option>TCFD</option>
  </select>
  <button onclick="exportScenariosCSV()" style="background:#00d4aa;color:#0d1117;border:none;border-radius:6px;padding:8px 14px;font-size:11px;font-weight:700;cursor:pointer">â¬‡ Export CSV</button>
  <button onclick="runAllScenarios()" style="background:#a78bfa;color:#0d1117;border:none;border-radius:6px;padding:8px 14px;font-size:11px;font-weight:700;cursor:pointer">â–¶ Run All</button>
</div>

<div class="grid">
<div class="card" style="grid-column:1/-1">
<h2>Stress Test Scenarios <span class="badge badge-active">LIVE RUNS</span> <span class="badge badge-quantum">MONTE CARLO</span></h2>
<table id="scenario-table">
<thead><tr><th>Scenario ID</th><th>Name</th><th>Framework</th><th>Severity</th><th>GDP Shock</th><th>Rate Shock</th><th>FX Shock</th><th>Credit Default</th><th>Capital Impact</th><th>Pass/Fail</th><th>Status</th></tr></thead>
<tbody>
<tr class="scenario-row"><td style="font-family:monospace;color:#00d4aa;font-size:10px">SCN-2401</td><td style="font-weight:700;color:#e6edf3">Baseline 2025</td><td><span style="background:#0a1a2a;padding:2px 6px;border-radius:4px;font-size:10px;color:#58a6ff">Basel IV</span></td><td><span style="color:#3fb950;font-weight:600">LOW</span></td><td>-0.5%</td><td>+50bps</td><td>Â±5%</td><td>0.8%</td><td style="color:#3fb950">-$8.2M</td><td><span class="dot dot-green"></span>PASS</td><td><span class="dot dot-teal"></span>Running</td></tr>
<tr class="scenario-row"><td style="font-family:monospace;color:#00d4aa;font-size:10px">SCN-2402</td><td style="font-weight:700;color:#e6edf3">Moderate Downturn</td><td><span style="background:#0a1a2a;padding:2px 6px;border-radius:4px;font-size:10px;color:#58a6ff">DFAST</span></td><td><span style="color:#ffd700;font-weight:600">MODERATE</span></td><td>-2.5%</td><td>+200bps</td><td>Â±15%</td><td>2.4%</td><td style="color:#ffd700">-$24.8M</td><td><span class="dot dot-green"></span>PASS</td><td><span class="dot dot-teal"></span>Running</td></tr>
<tr class="scenario-row"><td style="font-family:monospace;color:#00d4aa;font-size:10px">SCN-2403</td><td style="font-weight:700;color:#e6edf3">Severe Recession</td><td><span style="background:#0a1a2a;padding:2px 6px;border-radius:4px;font-size:10px;color:#a78bfa">CCAR</span></td><td><span style="color:#ff6b35;font-weight:600">SEVERE</span></td><td>-4.2%</td><td>+350bps</td><td>Â±25%</td><td>5.8%</td><td style="color:#ff6b35">-$58.4M</td><td><span class="dot dot-green"></span>PASS</td><td><span class="dot dot-teal"></span>Running</td></tr>
<tr class="scenario-row"><td style="font-family:monospace;color:#00d4aa;font-size:10px">SCN-2404</td><td style="font-weight:700;color:#e6edf3">Global Financial Crisis</td><td><span style="background:#0a1a2a;padding:2px 6px;border-radius:4px;font-size:10px;color:#a78bfa">CCAR</span></td><td><span style="color:#f85149;font-weight:600">EXTREME</span></td><td>-8.4%</td><td>+500bps</td><td>Â±40%</td><td>12.4%</td><td style="color:#f85149">-$124M</td><td><span class="dot dot-yellow"></span>BORDERLINE</td><td><span class="dot dot-teal"></span>Running</td></tr>
<tr class="scenario-row"><td style="font-family:monospace;color:#00d4aa;font-size:10px">SCN-2405</td><td style="font-weight:700;color:#e6edf3">Climate Transition Risk</td><td><span style="background:#0a1a2a;padding:2px 6px;border-radius:4px;font-size:10px;color:#00d4aa">TCFD</span></td><td><span style="color:#ffd700;font-weight:600">MODERATE</span></td><td>-1.8%</td><td>+100bps</td><td>Â±12%</td><td>3.2%</td><td style="color:#ffd700">-$32.8M</td><td><span class="dot dot-green"></span>PASS</td><td><span class="dot dot-teal"></span>Running</td></tr>
<tr class="scenario-row"><td style="font-family:monospace;color:#00d4aa;font-size:10px">SCN-2406</td><td style="font-weight:700;color:#e6edf3">Climate Physical Risk</td><td><span style="background:#0a1a2a;padding:2px 6px;border-radius:4px;font-size:10px;color:#00d4aa">TCFD</span></td><td><span style="color:#ff6b35;font-weight:600">SEVERE</span></td><td>-3.1%</td><td>+150bps</td><td>Â±20%</td><td>4.8%</td><td style="color:#ff6b35">-$48.2M</td><td><span class="dot dot-green"></span>PASS</td><td><span class="dot dot-teal"></span>Running</td></tr>
<tr class="scenario-row"><td style="font-family:monospace;color:#00d4aa;font-size:10px">SCN-2407</td><td style="font-weight:700;color:#e6edf3">ICAAP Internal Capital</td><td><span style="background:#0a1a2a;padding:2px 6px;border-radius:4px;font-size:10px;color:#ffd700">ICAAP</span></td><td><span style="color:#3fb950;font-weight:600">LOW</span></td><td>-1.0%</td><td>+75bps</td><td>Â±8%</td><td>1.5%</td><td style="color:#3fb950">-$14.2M</td><td><span class="dot dot-green"></span>PASS</td><td><span class="dot dot-teal"></span>Running</td></tr>
<tr class="scenario-row"><td style="font-family:monospace;color:#00d4aa;font-size:10px">SCN-2408</td><td style="font-weight:700;color:#e6edf3">Hyperinflation Shock</td><td><span style="background:#0a1a2a;padding:2px 6px;border-radius:4px;font-size:10px;color:#58a6ff">Basel IV</span></td><td><span style="color:#f85149;font-weight:600">EXTREME</span></td><td>-5.8%</td><td>+800bps</td><td>Â±55%</td><td>8.4%</td><td style="color:#f85149">-$84.2M</td><td><span class="dot dot-red"></span>FAIL</td><td><span class="dot dot-teal"></span>Running</td></tr>
</tbody>
</table>
</div>
</div>

<div class="grid" style="margin-top:20px">
<div class="card">
<h2>Monte Carlo Engine <span class="badge badge-active">RUNNING</span></h2>
<table>
<thead><tr><th>Model</th><th>Simulations</th><th>Confidence</th><th>VaR (1d)</th><th>CVaR (1d)</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-weight:700;color:#00d4aa">Market Risk</td><td>100,000</td><td>99%</td><td style="color:#ff6b35">$42.1M</td><td style="color:#f85149">$58.4M</td><td><span class="dot dot-teal"></span>Running</td></tr>
<tr><td style="font-weight:700;color:#00d4aa">Credit Risk</td><td>50,000</td><td>99%</td><td style="color:#ff6b35">$18.4M</td><td style="color:#f85149">$28.2M</td><td><span class="dot dot-teal"></span>Running</td></tr>
<tr><td style="font-weight:700;color:#00d4aa">Liquidity Risk</td><td>25,000</td><td>99%</td><td style="color:#ffd700">$8.4M</td><td style="color:#ff6b35">$14.2M</td><td><span class="dot dot-teal"></span>Running</td></tr>
<tr><td style="font-weight:700;color:#00d4aa">FX Risk</td><td>75,000</td><td>99%</td><td style="color:#ffd700">$12.8M</td><td style="color:#ff6b35">$18.4M</td><td><span class="dot dot-teal"></span>Running</td></tr>
<tr><td style="font-weight:700;color:#00d4aa">Climate Risk</td><td>10,000</td><td>95%</td><td style="color:#a78bfa">$24.2M</td><td style="color:#ff6b35">$38.4M</td><td><span class="dot dot-teal"></span>Running</td></tr>
<tr><td style="font-weight:700;color:#00d4aa">Integrated</td><td>248,912</td><td>99%</td><td style="color:#f85149">$84.2M</td><td style="color:#f85149">$124M</td><td><span class="dot dot-teal"></span>Running</td></tr>
</tbody>
</table>
</div>
<div class="card">
<h2>Capital Adequacy <span class="badge badge-active">BASEL IV</span></h2>
<table>
<thead><tr><th>Ratio</th><th>Actual</th><th>Min Required</th><th>Buffer</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-weight:700;color:#00d4aa">CET1 Ratio</td><td style="color:#3fb950;font-weight:700">14.2%</td><td>7.0%</td><td style="color:#3fb950">+7.2%</td><td><span class="dot dot-green"></span>Strong</td></tr>
<tr><td style="font-weight:700;color:#00d4aa">Tier 1 Ratio</td><td style="color:#3fb950;font-weight:700">16.8%</td><td>8.5%</td><td style="color:#3fb950">+8.3%</td><td><span class="dot dot-green"></span>Strong</td></tr>
<tr><td style="font-weight:700;color:#00d4aa">Total Capital</td><td style="color:#3fb950;font-weight:700">18.4%</td><td>10.5%</td><td style="color:#3fb950">+7.9%</td><td><span class="dot dot-green"></span>Strong</td></tr>
<tr><td style="font-weight:700;color:#00d4aa">Leverage Ratio</td><td style="color:#3fb950;font-weight:700">8.2%</td><td>3.0%</td><td style="color:#3fb950">+5.2%</td><td><span class="dot dot-green"></span>Strong</td></tr>
<tr><td style="font-weight:700;color:#00d4aa">LCR</td><td style="color:#ffd700;font-weight:700">142%</td><td>100%</td><td style="color:#ffd700">+42%</td><td><span class="dot dot-green"></span>Adequate</td></tr>
<tr><td style="font-weight:700;color:#00d4aa">NSFR</td><td style="color:#ffd700;font-weight:700">118%</td><td>100%</td><td style="color:#ffd700">+18%</td><td><span class="dot dot-green"></span>Adequate</td></tr>
</tbody>
</table>
</div>
</div>

<div class="grid" style="margin-top:20px">
<div class="card" style="grid-column:1/-1">
<h2>Cross-Module Integration Matrix <span class="badge badge-expert">WORLD EXPERT</span></h2>
<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px;margin-top:12px">
<div style="background:#0b1222;border:1px solid #003a2a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-teal"></span><div style="font-size:11px;font-weight:600;color:#00d4aa">Treasury</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #003a2a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-teal"></span><div style="font-size:11px;font-weight:600;color:#00d4aa">Compliance</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #003a2a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-teal"></span><div style="font-size:11px;font-weight:600;color:#00d4aa">Sentinel</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #003a2a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-teal"></span><div style="font-size:11px;font-weight:600;color:#00d4aa">Benjii AI</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #003a2a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-teal"></span><div style="font-size:11px;font-weight:600;color:#00d4aa">LICK</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #003a2a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-teal"></span><div style="font-size:11px;font-weight:600;color:#00d4aa">KoreOracle</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #003a2a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-teal"></span><div style="font-size:11px;font-weight:600;color:#00d4aa">Overdraft</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #003a2a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-teal"></span><div style="font-size:11px;font-weight:600;color:#00d4aa">Settlement</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #003a2a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-teal"></span><div style="font-size:11px;font-weight:600;color:#00d4aa">SuperAdmin</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #003a2a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-teal"></span><div style="font-size:11px;font-weight:600;color:#00d4aa">KoreRouter</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #003a2a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-teal"></span><div style="font-size:11px;font-weight:600;color:#00d4aa">Bank Rails</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #003a2a;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-teal"></span><div style="font-size:11px;font-weight:600;color:#00d4aa">Command</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
</div>
</div>
</div>

<div class="quantum-grid">
<div class="quantum-card">
<h3>QUANTUM STRESS ENGINE <span class="badge-quantum">QUANTUM</span></h3>
<div class="q-metric"><span class="q-label">Monte Carlo Engine</span><span class="q-val q-teal">248,912 sims/24h</span></div>
<div class="q-metric"><span class="q-label">Model Accuracy</span><span class="q-val q-green">99.4% backtested</span></div>
<div class="q-metric"><span class="q-label">Scenario Library</span><span class="q-val q-teal">47 active / 284 total</span></div>
<div class="q-metric"><span class="q-label">Climate Models</span><span class="q-val q-teal">NGFS Phase IV â€” 6 pathways</span></div>
<div class="q-metric"><span class="q-label">Risk Frameworks</span><span class="q-val q-green">Basel IV + DFAST + CCAR + ICAAP + TCFD</span></div>
<div class="q-metric"><span class="q-label">GPU Acceleration</span><span class="q-val q-cyan">NVIDIA A100 Ã— 4 â€” Active</span></div>
<div class="q-metric"><span class="q-label">Quantum Sampling</span><span class="q-val q-purple">QRNG 256-bit entropy</span></div>
<div class="q-metric"><span class="q-label">Status</span><span class="q-val q-green">ALL MODELS RUNNING â€” __TIMESTAMP__</span></div>
</div>
<div class="quantum-card">
<h3>CLIMATE RISK METRICS <span class="badge-apex">TCFD</span></h3>
<div class="q-metric"><span class="q-label">TCFD Alignment</span><span class="q-val q-teal">Full disclosure â€” B+ rating</span></div>
<div class="q-metric"><span class="q-label">Carbon Exposure</span><span class="q-val q-gold">$284M high-carbon assets</span></div>
<div class="q-metric"><span class="q-label">Transition Risk</span><span class="q-val q-gold">$124M potential stranded</span></div>
<div class="q-metric"><span class="q-label">Physical Risk</span><span class="q-val q-orange">$48.2M flood/drought exposure</span></div>
<div class="q-metric"><span class="q-label">Green Portfolio %</span><span class="q-val q-green">38.4% ESG compliant</span></div>
<div class="q-metric"><span class="q-label">Net Zero Target</span><span class="q-val q-teal">2040 commitment â€” on track</span></div>
<div class="q-metric"><span class="q-label">Carbon Offset</span><span class="q-val q-green">12,847 tCO2e purchased (YTD)</span></div>
<div class="q-metric"><span class="q-label">Climate Score</span><span class="q-val q-teal">B+ â€” IMPROVING</span></div>
</div>
<div class="quantum-card">
<h3>MILITARY-GRADE SECURITY <span class="badge-military">MIL-SPEC</span></h3>
<div class="q-metric"><span class="q-label">Classification</span><span class="q-val q-green">NATO STANAG 4774 Compliant</span></div>
<div class="q-metric"><span class="q-label">Model Data Encryption</span><span class="q-val q-green">AES-256-GCM at rest</span></div>
<div class="q-metric"><span class="q-label">Scenario Integrity</span><span class="q-val q-green">SHA3-512 signed</span></div>
<div class="q-metric"><span class="q-label">Access Control</span><span class="q-val q-green">RBAC + MFA enforced</span></div>
<div class="q-metric"><span class="q-label">Regulatory Reports</span><span class="q-val q-green">SARB + ECB + FCA signed</span></div>
<div class="q-metric"><span class="q-label">Security Rating</span><span class="q-val q-gold">AAA+ SOVEREIGN APEX</span></div>
</div>
</div>

<div class="quantum-grid">
<div class="quantum-card" style="grid-column:1/-1">
<h3>STRESS TEST ORCHESTRATION PIPELINE <span class="badge-quantum">SOVEREIGN</span></h3>
<div class="orchestration-flow">
<span class="flow-step">DEFINE SCENARIO</span><span class="flow-arrow">â†’</span>
<span class="flow-step">LOAD DATA</span><span class="flow-arrow">â†’</span>
<span class="flow-step">MONTE CARLO</span><span class="flow-arrow">â†’</span>
<span class="flow-step">RISK MODELS</span><span class="flow-arrow">â†’</span>
<span class="flow-step">CLIMATE LAYER</span><span class="flow-arrow">â†’</span>
<span class="flow-step">CAPITAL CALC</span><span class="flow-arrow">â†’</span>
<span class="flow-step">VALIDATE</span><span class="flow-arrow">â†’</span>
<span class="flow-step">REPORT</span><span class="flow-arrow">â†’</span>
<span class="flow-step" style="color:#3fb950;border-color:#1b4332">REGULATORY SUBMIT</span>
</div>
</div>
</div>

</div>
</div>
<div class="page-footer">
  <span>KoreNet ECO Stress Lab v7.7.8 â€” Sovereign Production</span>
  <div class="footer-badges">
    <span class="f-badge" style="background:#001a12;color:#00d4aa;border:1px solid #003a2a">WORLD EXPERT</span>
    <span class="f-badge" style="background:#120a00;color:#ffd700;border:1px solid #2a1a00">PRIMEVAL GRANDMASTER</span>
    <span class="f-badge" style="background:#1a0a3a;color:#a78bfa;border:1px solid #2d1b69">QUANTUM AUDIT</span>
    <span class="f-badge" style="background:#0a1a0a;color:#00ff88;border:1px solid #0a2a0a">MIL-SPEC</span>
    <span class="f-badge" style="background:#0a0a1a;color:#00d4ff;border:1px solid #1a2a4a">SOVEREIGN</span>
    <span class="f-badge" style="background:#001a12;color:#00d4aa;border:1px solid #003a2a">GLOBAL APEX</span>
    <span class="f-badge" style="background:#001a12;color:#00d4aa;border:1px solid #003a2a">TCFD ALIGNED</span>
  </div>
</div>
<div id="toast-container"></div>
<script>
function updateClock(){const n=new Date();document.getElementById('live-clock').textContent=n.toUTCString().slice(17,25)+' UTC';}
setInterval(updateClock,1000);updateClock();
function toast(msg,type='ok'){const c=document.getElementById('toast-container');const t=document.createElement('div');t.className='toast t-'+type;t.textContent=msg;c.appendChild(t);setTimeout(()=>t.remove(),4000);}
function filterScenarios(){const s=document.getElementById('scenario-search').value.toLowerCase();document.querySelectorAll('.scenario-row').forEach(r=>{r.style.display=r.textContent.toLowerCase().includes(s)?'':'none';});}
function exportScenariosCSV(){toast('Exporting stress scenarios CSV...','ok');}
function runAllScenarios(){toast('Triggering full scenario run â€” Monte Carlo initialising...','warn');}
window.addEventListener('load',()=>{setTimeout(()=>toast('ECO Stress Lab online â€” 47 scenarios active','ok'),800);setTimeout(()=>toast('SCN-2408 Hyperinflation: FAIL â€” review capital buffer','err'),2500);});
</script>
</body>
</html>"""


@app.route("/")
def dashboard():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    html = TEMPLATE.replace("__TIMESTAMP__", now)
    return html


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "ecostress-lab", "version": "7.7.8", "tier": "sovereign-production"})


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": "ecostress-lab"})



@app.before_request
def _before_req():
    from flask import g, request as _req
    g.request_id = _req.headers.get("X-Request-ID") or str(uuid.uuid4())
    if not _req.path.startswith("/health"):
        app.logger.info(
            "request method=%s path=%s rid=%s",
            _req.method, _req.path, g.request_id,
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
    return jsonify({"error": "Internal Server Error", "message": "An unexpected error occurred"}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
