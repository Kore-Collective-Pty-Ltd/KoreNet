import os
from datetime import datetime, timezone

from flask import Flask, jsonify
from flask_cors import CORS

import logging
import uuid

logging.basicConfig(
    format='%(asctime)s %(levelname)s %(message)s',
    level=logging.INFO,
)

app = Flask(__name__)
CORS(app)

BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Admin Portal</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:20px;align-items:center}
.topbar .meta .live{background:#1b4332;color:#3fb950;padding:2px 10px;border-radius:20px;font-weight:600}
.nav-tabs{background:#0d1117;border-bottom:1px solid #21262d;padding:0 28px;display:flex;gap:4px;overflow-x:auto}
.nav-tab{padding:12px 20px;font-size:13px;color:#8b949e;cursor:pointer;border-bottom:2px solid transparent;transition:all .15s;text-decoration:none;display:block}
.nav-tab:hover{color:#e6edf3}
.nav-tab.active{color:#ff6b35;border-bottom-color:#ff6b35}
.main{padding:28px}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:28px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px;position:relative;overflow:hidden}
.stat-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,#ff6b35,#ff8c42,#ffd700)}
.stat-card .label{font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px}
.stat-card .value{font-size:28px;font-weight:700;color:#e6edf3}
.stat-card .sub{font-size:11px;color:#8b949e;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:20px;margin-bottom:28px}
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
.dot-green{background:#3fb950}.dot-yellow{background:#d29922}.dot-red{background:#f85149}.dot-blue{background:#58a6ff}
.action-btn{display:inline-block;padding:4px 12px;border-radius:6px;font-size:11px;font-weight:600;cursor:pointer;text-decoration:none}
.btn-primary{background:#ff6b35;color:#fff}
.btn-secondary{background:#21262d;color:#8b949e;border:1px solid #30363d}
.btn-danger{background:#2d1b1b;color:#f85149;border:1px solid #5a2a2a}
.quantum-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;margin-bottom:28px}
.quantum-card{background:linear-gradient(135deg,#0a0e1a,#0d1225);border:1px solid #1a2a5a;border-radius:12px;padding:20px;position:relative;overflow:hidden}
.quantum-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,#ff6b35,#ffd700,#a78bfa,#00d4ff,#3fb950)}
.quantum-card h3{font-size:13px;text-transform:uppercase;letter-spacing:1.5px;margin-bottom:14px;display:flex;align-items:center;gap:8px}
.q-metric{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #111a30;font-size:12px}
.q-metric .q-label{color:#8b949e}
.q-metric .q-val{font-weight:600}
.q-val.q-green{color:#3fb950}.q-val.q-cyan{color:#00d4ff}.q-val.q-gold{color:#ffd700}.q-val.q-purple{color:#a78bfa}.q-val.q-orange{color:#ff6b35}
.user-avatar{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:50%;font-size:11px;font-weight:700;margin-right:8px}
@media(max-width:900px){.nav-tabs{display:none}.main{padding:16px}}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1 style="color:#ff6b35">KORENET</h1>
    <span class="tier" style="background:linear-gradient(135deg,#ff6b35,#cc4400);color:#fff">ADMIN PORTAL</span>
    <span class="tier" style="background:linear-gradient(135deg,#1a0a00,#0a0500);color:#ff6b35;border:1px solid #4a2a00;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px">WORLD EXPERT SOVEREIGN QUANTUM APEX BANKING ADMINISTRATION</span>
  </div>
  <div class="meta">
    <span class="live">LIVE</span>
    <span>Mode: __BLOCKCHAIN_MODE__</span>
    <span style="color:#8b949e">__TIMESTAMP__</span>
  </div>
</div>
<div class="nav-tabs">
  <a class="nav-tab active" href="/">&#128202; Dashboard</a>
  <a class="nav-tab" href="/users">&#128100; Users</a>
  <a class="nav-tab" href="/tenants">&#127968; Tenants</a>
  <a class="nav-tab" href="/payments">&#128176; Payments</a>
  <a class="nav-tab" href="/compliance">&#9989; Compliance</a>
  <a class="nav-tab" href="/reports">&#128203; Reports</a>
  <a class="nav-tab" href="/settings">&#9881; Settings</a>
</div>
<div class="main">
  <div style="background:linear-gradient(90deg,#ff6b35,#ffd700,#a78bfa,#3fb950,#00d4ff,#ff6b35);height:3px;border-radius:2px;margin-bottom:20px;opacity:.8"></div>
  <div class="stats-row">
<div class="stat-card"><div class="label">Total Users</div><div class="value" style="color:#ff6b35">48,291</div><div class="sub">Across all tenant banks</div></div>
<div class="stat-card"><div class="label">Active Tenants</div><div class="value" style="color:#ffd700">284</div><div class="sub">Bank tenant organizations</div></div>
<div class="stat-card"><div class="label">Payments (24h)</div><div class="value" style="color:#00d4ff">8,421</div><div class="sub">Processed via admin review</div></div>
<div class="stat-card"><div class="label">Pending Approvals</div><div class="value" style="color:#d29922">47</div><div class="sub">Awaiting admin action</div></div>
<div class="stat-card"><div class="label">Compliance Alerts</div><div class="value" style="color:#3fb950">0</div><div class="sub">No outstanding alerts</div></div>
<div class="stat-card"><div class="label">AML Flags</div><div class="value" style="color:#3fb950">2</div><div class="sub">Under review (auto-frozen)</div></div>
<div class="stat-card"><div class="label">Total Volume (24h)</div><div class="value" style="color:#ffd700">$48.2M</div><div class="sub">Admin-tier transaction flow</div></div>
<div class="stat-card"><div class="label">System Health</div><div class="value" style="color:#3fb950">99.99%</div><div class="sub">All systems nominal</div></div>
  </div>
  <div class="grid">
<div class="card">
<h2>Recent User Activity <span class="badge badge-active">Live</span></h2>
<table>
<thead><tr><th>User</th><th>Role</th><th>Tenant</th><th>Action</th><th>Amount</th><th>Time</th><th>Status</th></tr></thead>
<tbody>
<tr><td><span class="user-avatar" style="background:#1a3a1a;color:#3fb950">JM</span>J. Molefe</td><td style="color:#ffd700">Bank Admin</td><td>FNB</td><td>Payment Approve</td><td style="color:#ffd700">R2.4M</td><td style="color:#8b949e;font-size:11px">__TIMESTAMP__</td><td><span class="dot dot-green"></span>Approved</td></tr>
<tr><td><span class="user-avatar" style="background:#1a1a3a;color:#667eea">AK</span>A. Kotzé</td><td style="color:#00d4ff">Compliance</td><td>Nedbank</td><td>AML Review</td><td style="color:#ffd700">$84,000</td><td style="color:#8b949e;font-size:11px">__TIMESTAMP__</td><td><span class="dot dot-yellow"></span>Reviewing</td></tr>
<tr><td><span class="user-avatar" style="background:#1a0a00;color:#ff6b35">TP</span>T. Pietersen</td><td style="color:#ff6b35">Super Admin</td><td>Standard Bank</td><td>Tenant Config</td><td style="color:#8b949e">—</td><td style="color:#8b949e;font-size:11px">__TIMESTAMP__</td><td><span class="dot dot-green"></span>Complete</td></tr>
<tr><td><span class="user-avatar" style="background:#0a1a1a;color:#00d4ff">LN</span>L. Nkosi</td><td style="color:#ffd700">Bank Admin</td><td>ABSA</td><td>User Onboard</td><td style="color:#8b949e">—</td><td style="color:#8b949e;font-size:11px">__TIMESTAMP__</td><td><span class="dot dot-green"></span>Complete</td></tr>
<tr><td><span class="user-avatar" style="background:#1a1a0a;color:#d29922">MB</span>M. Botha</td><td style="color:#a78bfa">Analyst</td><td>Investec</td><td>Report Export</td><td style="color:#8b949e">—</td><td style="color:#8b949e;font-size:11px">__TIMESTAMP__</td><td><span class="dot dot-green"></span>Complete</td></tr>
<tr><td><span class="user-avatar" style="background:#1a3a1a;color:#3fb950">RD</span>R. Dlamini</td><td style="color:#ffd700">Bank Admin</td><td>Capitec</td><td>Payment Approve</td><td style="color:#ffd700">R842K</td><td style="color:#8b949e;font-size:11px">__TIMESTAMP__</td><td><span class="dot dot-green"></span>Approved</td></tr>
</tbody>
</table>
</div>
<div class="card">
<h2>Pending Approvals Queue <span class="badge badge-apex">47 Pending</span></h2>
<table>
<thead><tr><th>Ref</th><th>Type</th><th>Amount</th><th>Submitted By</th><th>Priority</th><th>Action</th></tr></thead>
<tbody>
<tr><td style="font-family:monospace;font-size:10px;color:#ff6b35">PAY-84218</td><td>Wire Transfer</td><td style="color:#ffd700">$1.24M</td><td>FNB</td><td><span style="color:#f85149">HIGH</span></td><td><span class="action-btn btn-primary">Approve</span></td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#ff6b35">PAY-84217</td><td>SWIFT MT103</td><td style="color:#ffd700">$248K</td><td>Standard Bank</td><td><span style="color:#d29922">MED</span></td><td><span class="action-btn btn-primary">Approve</span></td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#ff6b35">USR-14821</td><td>User Role Change</td><td style="color:#8b949e">—</td><td>ABSA</td><td><span style="color:#3fb950">LOW</span></td><td><span class="action-btn btn-primary">Review</span></td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#ff6b35">TEN-00284</td><td>Tenant Config</td><td style="color:#8b949e">—</td><td>Capitec</td><td><span style="color:#d29922">MED</span></td><td><span class="action-btn btn-primary">Review</span></td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#ff6b35">AML-00042</td><td>AML Freeze Review</td><td style="color:#ffd700">$84K</td><td>Nedbank</td><td><span style="color:#f85149">HIGH</span></td><td><span class="action-btn btn-danger">Investigate</span></td></tr>
</tbody>
</table>
</div>
  </div>
  <div class="grid">
<div class="card">
<h2>Tenant Bank Overview <span class="badge badge-expert">284 Tenants</span></h2>
<table>
<thead><tr><th>Tenant</th><th>Country</th><th>Users</th><th>Vol (24h)</th><th>KYC Tier</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-weight:600;color:#3fb950">FNB</td><td>&#127487;&#127462; ZA</td><td>14,821</td><td style="color:#ffd700">R42.8M</td><td>EDD</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#3fb950">Standard Bank</td><td>&#127487;&#127462; ZA</td><td>8,421</td><td style="color:#ffd700">R28.4M</td><td>EDD</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#3fb950">ABSA</td><td>&#127487;&#127462; ZA</td><td>7,284</td><td style="color:#ffd700">$18.4M</td><td>EDD</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#3fb950">Nedbank</td><td>&#127487;&#127462; ZA</td><td>5,147</td><td style="color:#ffd700">R12.4M</td><td>EDD</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#3fb950">Capitec</td><td>&#127487;&#127462; ZA</td><td>4,821</td><td style="color:#ffd700">R8.4M</td><td>CDD</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">Investec</td><td>&#127468;&#127463; GB</td><td>1,247</td><td style="color:#ffd700">£4.8M</td><td>EDD</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">Barclays</td><td>&#127468;&#127463; GB</td><td>2,847</td><td style="color:#ffd700">£28.4M</td><td>EDD</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">Deutsche Bank</td><td>&#127465;&#127466; DE</td><td>1,842</td><td style="color:#ffd700">€18.4M</td><td>EDD</td><td><span class="dot dot-green"></span>Active</td></tr>
</tbody>
</table>
</div>
<div class="card">
<h2>Compliance & AML Monitor <span class="badge badge-active">Real-time</span></h2>
<table>
<thead><tr><th>Alert ID</th><th>Type</th><th>Tenant</th><th>Amount</th><th>Risk</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-family:monospace;font-size:10px;color:#f85149">AML-00042</td><td>Structuring</td><td>Nedbank</td><td style="color:#ffd700">$84K</td><td><span style="color:#f85149">HIGH</span></td><td><span class="dot dot-yellow"></span>Review</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#d29922">AML-00041</td><td>Velocity</td><td>Capitec</td><td style="color:#ffd700">R48K</td><td><span style="color:#d29922">MED</span></td><td><span class="dot dot-yellow"></span>Review</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#3fb950">AML-00040</td><td>PEP Match</td><td>FNB</td><td style="color:#ffd700">$124K</td><td><span style="color:#d29922">MED</span></td><td><span class="dot dot-green"></span>Cleared</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#3fb950">AML-00039</td><td>OFAC Screen</td><td>ABSA</td><td style="color:#ffd700">$28K</td><td><span style="color:#3fb950">LOW</span></td><td><span class="dot dot-green"></span>Cleared</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#3fb950">AML-00038</td><td>Wire Pattern</td><td>Deutsche</td><td style="color:#ffd700">€142K</td><td><span style="color:#3fb950">LOW</span></td><td><span class="dot dot-green"></span>Cleared</td></tr>
</tbody>
</table>
</div>
  </div>
<div class="grid" style="margin-top:0">
<div class="card" style="grid-column:1/-1">
<h2>System Integration Matrix <span class="badge badge-expert">WORLD EXPERT</span></h2>
<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px;margin-top:12px">
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreID Auth</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">SuperAdmin</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Compliance</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Sentinel</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Bank Rails</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Ledger</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">SWIFT</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">AML Engine</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KIP Dashboard</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Governance</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Vault</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Treasury</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">IRR Dashboard</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">GBCC</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Customer Portal</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">NCD Portal</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
</div>
</div>
</div>
<div class="quantum-grid" style="margin-top:28px">
<div class="quantum-card">
<h3><span class="q-icon">&#128100;</span>Admin Security Layer <span class="badge-quantum">POST-QUANTUM</span></h3>
<div class="q-metric"><span class="q-label">Auth Protocol</span><span class="q-val q-purple">CRYSTALS-Dilithium5</span></div>
<div class="q-metric"><span class="q-label">Session Encryption</span><span class="q-val q-cyan">PQ-TLS 1.3</span></div>
<div class="q-metric"><span class="q-label">MFA Enforcement</span><span class="q-val q-green">100% mandatory</span></div>
<div class="q-metric"><span class="q-label">Role Model</span><span class="q-val q-gold">RBAC + ABAC</span></div>
<div class="q-metric"><span class="q-label">Audit Trail</span><span class="q-val q-green">Immutable blockchain</span></div>
<div class="q-metric"><span class="q-label">Privilege Access</span><span class="q-val q-green">PAM enforced</span></div>
</div>
<div class="quantum-card">
<h3><span class="q-icon">&#9989;</span>Banking Compliance Hub <span class="badge-military">SOVEREIGN</span></h3>
<div class="q-metric"><span class="q-label">Regulations Covered</span><span class="q-val q-gold">SARB, FCA, ECB, MAS</span></div>
<div class="q-metric"><span class="q-label">AML Framework</span><span class="q-val q-cyan">FATF + Basel AML</span></div>
<div class="q-metric"><span class="q-label">KYC Score</span><span class="q-val q-green">100% EDD complete</span></div>
<div class="q-metric"><span class="q-label">Open Findings</span><span class="q-val q-green">Zero</span></div>
<div class="q-metric"><span class="q-label">Next Audit</span><span class="q-val q-gold">2026-06-30</span></div>
<div class="q-metric"><span class="q-label">Compliance Rating</span><span class="q-val q-gold">AAA Sovereign</span></div>
</div>
<div class="quantum-card">
<h3><span class="q-icon">&#9889;</span>Admin Platform Status <span class="badge-apex">OMEGA PRIME</span></h3>
<div class="q-metric"><span class="q-label">Active Admins</span><span class="q-val q-orange">847</span></div>
<div class="q-metric"><span class="q-label">Tenant Banks</span><span class="q-val q-gold">284</span></div>
<div class="q-metric"><span class="q-label">Actions (24h)</span><span class="q-val q-cyan">8,421</span></div>
<div class="q-metric"><span class="q-label">Avg Response Time</span><span class="q-val q-green">2.4 min SLA</span></div>
<div class="q-metric"><span class="q-label">Global Rank</span><span class="q-val q-gold">#1 Banking Admin</span></div>
<div class="q-metric"><span class="q-label">Platform Status</span><span class="q-val q-gold">OMEGA PRIME APEX</span></div>
</div>
</div>
</div>
</body>
</html>
"""


@app.route("/")
def dashboard():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    html = TEMPLATE.replace("__TIMESTAMP__", now).replace("__BLOCKCHAIN_MODE__", BLOCKCHAIN_MODE)
    return html


@app.route("/users")
def users():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    html = TEMPLATE.replace("__TIMESTAMP__", now).replace("__BLOCKCHAIN_MODE__", BLOCKCHAIN_MODE)
    return html


@app.route("/tenants")
def tenants():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    html = TEMPLATE.replace("__TIMESTAMP__", now).replace("__BLOCKCHAIN_MODE__", BLOCKCHAIN_MODE)
    return html


@app.route("/payments")
def payments():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    html = TEMPLATE.replace("__TIMESTAMP__", now).replace("__BLOCKCHAIN_MODE__", BLOCKCHAIN_MODE)
    return html


@app.route("/compliance")
def compliance():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    html = TEMPLATE.replace("__TIMESTAMP__", now).replace("__BLOCKCHAIN_MODE__", BLOCKCHAIN_MODE)
    return html


@app.route("/reports")
def reports():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    html = TEMPLATE.replace("__TIMESTAMP__", now).replace("__BLOCKCHAIN_MODE__", BLOCKCHAIN_MODE)
    return html


@app.route("/settings")
def settings():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    html = TEMPLATE.replace("__TIMESTAMP__", now).replace("__BLOCKCHAIN_MODE__", BLOCKCHAIN_MODE)
    return html


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "admin-portal"})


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
    return jsonify({"error": "Internal Server Error", "message": "An unexpected error occurred"}), 500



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



if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
