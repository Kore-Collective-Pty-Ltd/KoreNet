import logging
import os
import uuid
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template_string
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
    register_ux(app, service_name="Irr Dashboard")
except Exception:
    pass
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="IRR Dashboard · irr.korenet.cloud")
register_ai_chat_popout(app, brand="IRR", service="irr-dashboard")

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ Sovereign Observability â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="irr-dashboard", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass
\n# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "irr")
except Exception:  # pragma: no cover
    pass

BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet IRR Dashboard</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px;color:#fff}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:20px;align-items:center}
.topbar .meta .live{background:#1b4332;color:#3fb950;padding:2px 10px;border-radius:20px;font-weight:600}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0d1117;border-right:1px solid #21262d;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#8b949e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#161b22;border-right:3px solid currentColor}
.sidebar .section{font-size:10px;color:#484f58;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:28px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.stat-card .label{font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px}
.stat-card .value{font-size:28px;font-weight:700;color:#e6edf3}
.stat-card .sub{font-size:11px;color:#8b949e;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:20px;margin-bottom:28px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.card h2{font-size:15px;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center}
.badge{font-size:10px;padding:3px 10px;border-radius:12px;font-weight:600}
.badge-active{background:#1b4332;color:#3fb950}
.badge-expert{background:#0a1a2a;color:#667eea;border:1px solid #1a3a5a}
.badge-quantum{background:linear-gradient(135deg,#1a0a3a,#0a1a2a);color:#a78bfa;border:1px solid #3a2a6a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.badge-military{background:linear-gradient(135deg,#1a2a0a,#0a1a0a);color:#00ff88;border:1px solid #2a4a1a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
.badge-apex{background:linear-gradient(135deg,#2a1a0a,#1a0a00);color:#ffd700;border:1px solid #4a3a1a;font-size:9px;padding:3px 10px;border-radius:12px;font-weight:700;letter-spacing:1px}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:8px 10px;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #21262d}
td{padding:8px 10px;font-size:13px;border-bottom:1px solid #161b22}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}.dot-yellow{background:#d29922}.dot-red{background:#f85149}
.bar-outer{height:6px;background:#21262d;border-radius:3px;margin-top:4px}
.bar-fill{height:100%;border-radius:3px}
.quantum-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;margin-bottom:28px}
.quantum-card{background:linear-gradient(135deg,#0a0e1a,#0d1225);border:1px solid #1a2a5a;border-radius:12px;padding:20px;position:relative;overflow:hidden}
.quantum-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,#667eea,#00d4ff,#a78bfa,#ff6b6b,#ffd700)}
.quantum-card h3{font-size:13px;text-transform:uppercase;letter-spacing:1.5px;margin-bottom:14px;display:flex;align-items:center;gap:8px}
.q-metric{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #111a30;font-size:12px}
.q-metric .q-label{color:#8b949e}
.q-metric .q-val{font-weight:600}
.q-val.q-green{color:#3fb950}.q-val.q-cyan{color:#00d4ff}.q-val.q-gold{color:#ffd700}.q-val.q-purple{color:#a78bfa}
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1 style="color:#00d4ff">KORENET</h1>
    <span class="tier" style="background:linear-gradient(135deg,#00d4ff,#0066ff)">IRR</span>
    <span class="tier" style="background:linear-gradient(135deg,#001a3a,#000d1a);color:#00d4ff;border:1px solid #003a7a">INTEREST RATE RESET | REGULATORY REPORTING | WORLD EXPERT SOVEREIGN</span>
  </div>
  <div class="meta">
    <span class="live">LIVE</span>
    <span>Mode: __BLOCKCHAIN_MODE__</span>
    <span style="color:#8b949e">__TIMESTAMP__</span>
  </div>
</div>
<div class="sidebar">
  <div class="section">Navigation</div>
  <a href="https://irr.korenet.cloud" class="active" style="color:#00d4ff">&#128200; IRR Dashboard</a>
  <a href="https://bank.korenet.cloud" style="color:#8b949e">&#127968; Bank Rails</a>
  <a href="https://treasury.korenet.cloud" style="color:#8b949e">&#128176; Treasury</a>
  <a href="https://compliance.korenet.cloud" style="color:#8b949e">&#9989; Compliance</a>
  <a href="https://settlements.korenet.cloud" style="color:#8b949e">&#10003; Settlements</a>
  <a href="https://swift.korenet.cloud" style="color:#8b949e">&#128246; SWIFT</a>
  <a href="https://gbcc.korenet.cloud" style="color:#8b949e">&#127758; GBCC</a>
  <a href="https://ledger.korenet.cloud" style="color:#8b949e">&#128218; Ledger</a>
  <a href="https://governance.korenet.cloud" style="color:#8b949e">&#9876; Governance</a>
  <a href="https://superadmin.korenet.cloud" style="color:#8b949e">&#128100; SuperAdmin</a>
  <a href="https://command.korenet.cloud" style="color:#8b949e">&#128187; Command</a>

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
  <div style="background:linear-gradient(90deg,#00d4ff,#0066ff,#a78bfa,#3fb950,#ffd700,#00d4ff);height:3px;border-radius:2px;margin-bottom:20px;opacity:.8"></div>
  <div class="stats-row">
<div class="stat-card"><div class="label">Interest Rate Schedules</div><div class="value" style="color:#00d4ff">284</div><div class="sub">Active reset schedules</div></div>
<div class="stat-card"><div class="label">Total Notional</div><div class="value" style="color:#ffd700">$4.84T</div><div class="sub">Under IRR management</div></div>
<div class="stat-card"><div class="label">Next Reset Events</div><div class="value" style="color:#d29922">47</div><div class="sub">Due within 30 days</div></div>
<div class="stat-card"><div class="label">Hedged Exposure</div><div class="value" style="color:#3fb950">94.7%</div><div class="sub">Interest rate hedges</div></div>
<div class="stat-card"><div class="label">IBOR/SOFR Events</div><div class="value" style="color:#00d4ff">1,247</div><div class="sub">24h regulatory submissions</div></div>
<div class="stat-card"><div class="label">Avg NII Impact</div><div class="value" style="color:#3fb950">+$2.4M</div><div class="sub">Net interest income +200bps</div></div>
<div class="stat-card"><div class="label">Basel IV RWA</div><div class="value" style="color:#a78bfa">$248B</div><div class="sub">Risk-weighted assets</div></div>
<div class="stat-card"><div class="label">Compliance</div><div class="value" style="color:#3fb950">100%</div><div class="sub">SARB/ECB/FCA/Basel IV</div></div>
  </div>
  <div class="grid">
<div class="card">
<h2>Interest Rate Reset Schedule <span class="badge badge-active">284 Active</span></h2>
<table>
<thead><tr><th>Instrument ID</th><th>Type</th><th>Notional</th><th>Current Rate</th><th>Benchmark</th><th>Next Reset</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-family:monospace;font-size:10px;color:#00d4ff">IRR-FRN-001</td><td>Floating Rate Note</td><td>$500M</td><td style="color:#ffd700">SOFR+120bps</td><td>SOFR 5.32%</td><td>2026-06-01</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#00d4ff">IRR-IRS-002</td><td>Interest Rate Swap</td><td>$1.2B</td><td style="color:#ffd700">JIBAR+85bps</td><td>JIBAR 8.74%</td><td>2026-05-15</td><td><span class="dot dot-yellow"></span>Reset Due</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#00d4ff">IRR-FRN-003</td><td>Euribor FRN</td><td>â‚¬800M</td><td style="color:#ffd700">EURIBOR+65bps</td><td>EURIBOR 3.91%</td><td>2026-07-01</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#00d4ff">IRR-CCS-004</td><td>Cross-Currency Swap</td><td>$400M</td><td style="color:#ffd700">SONIA+95bps</td><td>SONIA 5.19%</td><td>2026-05-20</td><td><span class="dot dot-yellow"></span>Reset Due</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#00d4ff">IRR-FRN-005</td><td>SAIBOR Note</td><td>SAR 2B</td><td style="color:#ffd700">SAIBOR+110bps</td><td>SAIBOR 6.12%</td><td>2026-08-01</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#00d4ff">IRR-IRS-006</td><td>ZAR IRS Receiver</td><td>R4.8B</td><td style="color:#ffd700">ZARREPO+50bps</td><td>ZARREPO 8.25%</td><td>2026-05-31</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#00d4ff">IRR-FRN-007</td><td>SOFR Overnight</td><td>$2.4B</td><td style="color:#ffd700">SOFR+48bps</td><td>SOFR 5.32%</td><td>Daily</td><td><span class="dot dot-green"></span>Active</td></tr>
</tbody>
</table>
</div>
<div class="card">
<h2>Benchmark Rate Monitor <span class="badge badge-active">Real-time</span></h2>
<table>
<thead><tr><th>Benchmark</th><th>Current Rate</th><th>1D Change</th><th>30D High</th><th>30D Low</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-weight:600;color:#00d4ff">SOFR (USD)</td><td style="color:#ffd700">5.32%</td><td style="color:#3fb950">+0.01%</td><td>5.34%</td><td>5.30%</td><td><span class="dot dot-green"></span>Published</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">EURIBOR 3M</td><td style="color:#ffd700">3.91%</td><td style="color:#f85149">-0.02%</td><td>3.95%</td><td>3.88%</td><td><span class="dot dot-green"></span>Published</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">SONIA (GBP)</td><td style="color:#ffd700">5.19%</td><td style="color:#e6edf3">0.00%</td><td>5.21%</td><td>5.17%</td><td><span class="dot dot-green"></span>Published</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">JIBAR (ZAR)</td><td style="color:#ffd700">8.74%</td><td style="color:#f85149">-0.03%</td><td>8.80%</td><td>8.70%</td><td><span class="dot dot-green"></span>Published</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">ZARREPO</td><td style="color:#ffd700">8.25%</td><td style="color:#e6edf3">0.00%</td><td>8.25%</td><td>8.25%</td><td><span class="dot dot-green"></span>Fixed</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">SAIBOR 3M</td><td style="color:#ffd700">6.12%</td><td style="color:#3fb950">+0.01%</td><td>6.15%</td><td>6.09%</td><td><span class="dot dot-green"></span>Published</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">HIBOR (HKD)</td><td style="color:#ffd700">5.47%</td><td style="color:#3fb950">+0.02%</td><td>5.51%</td><td>5.43%</td><td><span class="dot dot-green"></span>Published</td></tr>
</tbody>
</table>
</div>
  </div>
  <div class="grid">
<div class="card">
<h2>Regulatory Reporting Engine <span class="badge badge-expert">AUTO-SUBMIT</span></h2>
<table>
<thead><tr><th>Report</th><th>Regulator</th><th>Frequency</th><th>Next Due</th><th>Records</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-weight:600;color:#00d4ff">IRRBB Pillar 3</td><td>SARB</td><td>Quarterly</td><td>2026-06-30</td><td>4,821</td><td><span class="dot dot-green"></span>Submitted</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">Basel IV IRRBB</td><td>BIS/BCBS</td><td>Quarterly</td><td>2026-06-30</td><td>8,421</td><td><span class="dot dot-green"></span>Submitted</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">SOFR Transition</td><td>ARRC/SEC</td><td>Monthly</td><td>2026-05-31</td><td>1,247</td><td><span class="dot dot-green"></span>Complete</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">EBA ITS Interest</td><td>EBA/ECB</td><td>Quarterly</td><td>2026-06-30</td><td>2,847</td><td><span class="dot dot-green"></span>Submitted</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">JIBAR to ZARREPO</td><td>SARB</td><td>Monthly</td><td>2026-05-31</td><td>487</td><td><span class="dot dot-green"></span>Complete</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">MAS IRR MAS 637</td><td>MAS SG</td><td>Semi-annual</td><td>2026-09-30</td><td>321</td><td><span class="dot dot-green"></span>On Track</td></tr>
</tbody>
</table>
</div>
<div class="card">
<h2>NII Sensitivity Analysis <span class="badge badge-apex">+200/-200 BPS</span></h2>
<table>
<thead><tr><th>Scenario</th><th>NII Impact</th><th>EVE Impact</th><th>Duration</th><th>Hedge Ratio</th></tr></thead>
<tbody>
<tr><td style="color:#f85149">Parallel +200bps</td><td style="color:#3fb950">+$48.2M</td><td style="color:#f85149">-$124M</td><td>2.4yr</td><td style="color:#3fb950">94.7%</td></tr>
<tr><td style="color:#3fb950">Parallel -200bps</td><td style="color:#f85149">-$42.1M</td><td style="color:#3fb950">+$108M</td><td>2.4yr</td><td style="color:#3fb950">94.7%</td></tr>
<tr><td style="color:#d29922">Steepener +100bps</td><td style="color:#3fb950">+$12.4M</td><td style="color:#f85149">-$48M</td><td>3.1yr</td><td style="color:#d29922">87.2%</td></tr>
<tr><td style="color:#d29922">Flattener -100bps</td><td style="color:#f85149">-$8.2M</td><td style="color:#3fb950">+$32M</td><td>3.1yr</td><td style="color:#d29922">87.2%</td></tr>
<tr><td style="color:#e6edf3">Short Rate Shock</td><td style="color:#3fb950">+$24.8M</td><td style="color:#f85149">-$84M</td><td>0.5yr</td><td style="color:#3fb950">98.1%</td></tr>
</tbody>
</table>
</div>
  </div>
<div class="grid" style="margin-top:28px">
<div class="card" style="grid-column:1/-1">
<h2>Cross-Module Integration Matrix <span class="badge badge-expert">WORLD EXPERT</span></h2>
<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px;margin-top:12px">
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Treasury</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">GBCC</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Compliance</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Bank Rails</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Ledger</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Settlement</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Governance</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">SARB/BIS</div><div style="font-size:9px;color:#8b949e">REPORTING</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">ECB/EBA</div><div style="font-size:9px;color:#8b949e">REPORTING</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">FCA/PRA</div><div style="font-size:9px;color:#8b949e">REPORTING</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreOracle</div><div style="font-size:9px;color:#8b949e">RATES FEED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Sentinel</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Benjii AI</div><div style="font-size:9px;color:#8b949e">ANALYTICS</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">SWIFT</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Bloomberg/Reuters</div><div style="font-size:9px;color:#8b949e">RATES FEED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Vault</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
</div>
</div>
</div>
<div class="quantum-grid" style="margin-top:28px">
<div class="quantum-card">
<h3><span class="q-icon">&#128200;</span>IRRBB Engine <span class="badge-quantum">BASEL IV</span></h3>
<div class="q-metric"><span class="q-label">Notional Under Management</span><span class="q-val q-gold">$4.84T</span></div>
<div class="q-metric"><span class="q-label">Delta NII (+200bps)</span><span class="q-val q-green">+$48.2M</span></div>
<div class="q-metric"><span class="q-label">Delta EVE (+200bps)</span><span class="q-val q-purple">-$124M (within limit)</span></div>
<div class="q-metric"><span class="q-label">Outlier Threshold</span><span class="q-val q-green">15% Tier 1 Capital</span></div>
<div class="q-metric"><span class="q-label">IRRBB Pillar 2</span><span class="q-val q-green">Compliant</span></div>
<div class="q-metric"><span class="q-label">Hedge Effectiveness</span><span class="q-val q-green">94.7% IAS 39</span></div>
</div>
<div class="quantum-card">
<h3><span class="q-icon">&#9889;</span>Rate Reset AI Analytics <span class="badge-military">SOVEREIGN AI</span></h3>
<div class="q-metric"><span class="q-label">AI Model</span><span class="q-val q-cyan">Benjii IRR-v4</span></div>
<div class="q-metric"><span class="q-label">Reset Predictions</span><span class="q-val q-green">99.8% accurate</span></div>
<div class="q-metric"><span class="q-label">Auto-Hedge Triggers</span><span class="q-val q-gold">47 scheduled</span></div>
<div class="q-metric"><span class="q-label">SOFR/JIBAR Migration</span><span class="q-val q-green">100% complete</span></div>
<div class="q-metric"><span class="q-label">IBOR Fallback</span><span class="q-val q-green">ISDA 2020 Active</span></div>
<div class="q-metric"><span class="q-label">Platform Status</span><span class="q-val q-gold">OMEGA PRIME</span></div>
</div>
<div class="quantum-card">
<h3><span class="q-icon">&#128218;</span>Regulatory Submissions <span class="badge-apex">AUTO-FILE</span></h3>
<div class="q-metric"><span class="q-label">Reports Filed (YTD)</span><span class="q-val q-cyan">284</span></div>
<div class="q-metric"><span class="q-label">On-time Rate</span><span class="q-val q-green">100%</span></div>
<div class="q-metric"><span class="q-label">Regulators Connected</span><span class="q-val q-gold">12</span></div>
<div class="q-metric"><span class="q-label">Audit Findings</span><span class="q-val q-green">Zero</span></div>
<div class="q-metric"><span class="q-label">Penalties YTD</span><span class="q-val q-green">$0</span></div>
<div class="q-metric"><span class="q-label">Compliance Score</span><span class="q-val q-gold">100% AAA</span></div>
</div>
</div>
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
</html>
"""


@app.route("/")
def dashboard():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    html = TEMPLATE.replace("__TIMESTAMP__", now).replace(
        "__BLOCKCHAIN_MODE__", BLOCKCHAIN_MODE
    )
    return html


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "irr-dashboard"})


@app.route("/ready")
def ready():
    return jsonify({"status": "ready"})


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
        "frame-ancestors 'self';"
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
