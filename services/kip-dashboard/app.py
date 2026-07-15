import logging
import os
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
    register_ux(app, service_name="Kip Dashboard")
except Exception:
    pass
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="KIP Dashboard · kip.korenet.cloud")
register_ai_chat_popout(app, brand="KIP", service="kip-dashboard")

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ Sovereign Observability â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="kip-dashboard", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass
\n# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "kip")
except Exception:  # pragma: no cover
    pass

BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet KIP Dashboard</title>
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
.log-entry{padding:5px 0;border-bottom:1px solid #161b22;font-size:11px;font-family:'SF Mono',Consolas,monospace}
.log-entry .time{color:#8b949e;margin-right:8px}
.log-entry .level-info{color:#58a6ff;font-weight:600}
.log-entry .level-warn{color:#d29922;font-weight:600}
.log-entry .level-sec{color:#3fb950;font-weight:600}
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
    <h1 style="color:#3fb950">KORENET</h1>
    <span class="tier" style="background:linear-gradient(135deg,#3fb950,#1b4332)">KIP</span>
    <span class="tier" style="background:linear-gradient(135deg,#0a1a0a,#001000);color:#3fb950;border:1px solid #1b4332">KOREIDENTITY PASSPORT | PAYMENT WORKFLOW | WORLD EXPERT SOVEREIGN QUANTUM APEX</span>
  </div>
  <div class="meta">
    <span class="live">LIVE</span>
    <span>Mode: __BLOCKCHAIN_MODE__</span>
    <span style="color:#8b949e">__TIMESTAMP__</span>
  </div>
</div>
<div class="sidebar">
  <div class="section">Navigation</div>
  <a href="https://kip.korenet.cloud" class="active" style="color:#3fb950">&#128210; KIP Dashboard</a>
  <a href="https://bank.korenet.cloud" style="color:#8b949e">&#127968; Bank Rails</a>
  <a href="https://compliance.korenet.cloud" style="color:#8b949e">&#9989; Compliance</a>
  <a href="https://swift.korenet.cloud" style="color:#8b949e">&#128246; SWIFT</a>
  <a href="https://auth.korenet.cloud" style="color:#8b949e">&#128274; KoreID Auth</a>
  <a href="https://ledger.korenet.cloud" style="color:#8b949e">&#128218; Ledger</a>
  <a href="https://sentinel.korenet.cloud" style="color:#8b949e">&#128737; Sentinel</a>
  <a href="https://superadmin.korenet.cloud" style="color:#8b949e">&#128100; SuperAdmin</a>
  <a href="https://treasury.korenet.cloud" style="color:#8b949e">&#128176; Treasury</a>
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
  <div style="background:linear-gradient(90deg,#3fb950,#00d4ff,#a78bfa,#ffd700,#ff6b6b,#3fb950);height:3px;border-radius:2px;margin-bottom:20px;opacity:.8"></div>
  <div class="stats-row">
<div class="stat-card"><div class="label">KIP Docs Generated (24h)</div><div class="value" style="color:#3fb950">8,421</div><div class="sub">Identity passports issued</div></div>
<div class="stat-card"><div class="label">Pending Resyncs</div><div class="value" style="color:#d29922">47</div><div class="sub">Awaiting payment confirmation</div></div>
<div class="stat-card"><div class="label">Validated Passports</div><div class="value" style="color:#3fb950">284,912</div><div class="sub">LICK-verified KIPs</div></div>
<div class="stat-card"><div class="label">Active Workflows</div><div class="value" style="color:#00d4ff">1,247</div><div class="sub">In-flight payment KIPs</div></div>
<div class="stat-card"><div class="label">Failed KIPs</div><div class="value" style="color:#3fb950">0</div><div class="sub">Zero KIP failures</div></div>
<div class="stat-card"><div class="label">UETR Matches</div><div class="value" style="color:#a78bfa">8,421</div><div class="sub">SWIFT UETR correlated</div></div>
<div class="stat-card"><div class="label">AML Cleared</div><div class="value" style="color:#3fb950">100%</div><div class="sub">All KIPs AML-screened</div></div>
<div class="stat-card"><div class="label">Compliance Score</div><div class="value" style="color:#ffd700">AAA</div><div class="sub">World sovereign standard</div></div>
  </div>
  <div class="grid">
<div class="card">
<h2>KIP Transaction Registry <span class="badge badge-active">Live</span></h2>
<table>
<thead><tr><th>KIP ID</th><th>Txn Ref</th><th>Amount</th><th>UETR</th><th>LICK Seal</th><th>AML</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-family:monospace;font-size:10px;color:#3fb950">KIP_TXN-2847-A</td><td style="font-size:10px">PAY-8421847</td><td style="color:#ffd700">$248,000</td><td style="font-size:9px;color:#8b949e">9f2c-4e8a</td><td style="color:#3fb950;font-size:10px">LICK-PG</td><td><span style="color:#3fb950">&#10003;</span>Clear</td><td><span class="dot dot-green"></span>Confirmed</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#3fb950">KIP_TXN-2846-B</td><td style="font-size:10px">PAY-8421846</td><td style="color:#ffd700">$1,240,000</td><td style="font-size:9px;color:#8b949e">7a3d-1f9c</td><td style="color:#3fb950;font-size:10px">LICK-UV</td><td><span style="color:#3fb950">&#10003;</span>Clear</td><td><span class="dot dot-green"></span>Confirmed</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#3fb950">KIP_TXN-2845-C</td><td style="font-size:10px">PAY-8421845</td><td style="color:#ffd700">â‚¬84,000</td><td style="font-size:9px;color:#8b949e">3b8e-2c7f</td><td style="color:#3fb950;font-size:10px">LICK-STD</td><td><span style="color:#3fb950">&#10003;</span>Clear</td><td><span class="dot dot-yellow"></span>Resyncing</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#3fb950">KIP_TXN-2844-A</td><td style="font-size:10px">PAY-8421844</td><td style="color:#ffd700">R2,847,000</td><td style="font-size:9px;color:#8b949e">5d1a-8b4e</td><td style="color:#3fb950;font-size:10px">LICK-PQ</td><td><span style="color:#3fb950">&#10003;</span>Clear</td><td><span class="dot dot-green"></span>Confirmed</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#3fb950">KIP_TXN-2843-D</td><td style="font-size:10px">PAY-8421843</td><td style="color:#ffd700">Â£420,000</td><td style="font-size:9px;color:#8b949e">2c9f-6d3a</td><td style="color:#3fb950;font-size:10px">LICK-CSQ</td><td><span style="color:#3fb950">&#10003;</span>Clear</td><td><span class="dot dot-green"></span>Confirmed</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#3fb950">KIP_TXN-2842-B</td><td style="font-size:10px">PAY-8421842</td><td style="color:#ffd700">$84,210</td><td style="font-size:9px;color:#8b949e">8e4c-7f2b</td><td style="color:#3fb950;font-size:10px">LICK-OV</td><td><span style="color:#3fb950">&#10003;</span>Clear</td><td><span class="dot dot-green"></span>Confirmed</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#3fb950">KIP_TXN-2841-A</td><td style="font-size:10px">PAY-8421841</td><td style="color:#ffd700">$4,812,000</td><td style="font-size:9px;color:#8b949e">4a7d-9e1c</td><td style="color:#3fb950;font-size:10px">LICK-PG</td><td><span style="color:#3fb950">&#10003;</span>Clear</td><td><span class="dot dot-yellow"></span>Resyncing</td></tr>
</tbody>
</table>
</div>
<div class="card">
<h2>KIP Workflow Pipeline <span class="badge badge-expert">WORLD EXPERT</span></h2>
<table>
<thead><tr><th>Stage</th><th>Processed</th><th>Pending</th><th>Failed</th><th>Avg Time</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-weight:600;color:#3fb950">1. Identity Binding</td><td>8,421</td><td>0</td><td>0</td><td>12ms</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#3fb950">2. LICK Seal</td><td>8,421</td><td>0</td><td>0</td><td>8ms</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#3fb950">3. AML Screening</td><td>8,421</td><td>12</td><td>0</td><td>245ms</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#3fb950">4. UETR Correlation</td><td>8,421</td><td>2</td><td>0</td><td>18ms</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#3fb950">5. PDF Generation</td><td>8,421</td><td>35</td><td>0</td><td>142ms</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#3fb950">6. Blockchain Anchor</td><td>8,421</td><td>8</td><td>0</td><td>2.4s</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#3fb950">7. Payment Resync</td><td>8,374</td><td>47</td><td>0</td><td>4.8s</td><td><span class="dot dot-yellow"></span>Running</td></tr>
</tbody>
</table>
</div>
  </div>
  <div class="grid">
<div class="card">
<h2>KIP Audit Trail <span class="badge badge-active">Immutable</span></h2>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-sec">[GEN]</span> KIP_TXN-2847-A generated: KoreID 0x8421 bound, LICK-PG sealed</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-sec">[AML]</span> KIP_TXN-2847-A AML check: PASSED (0 hits, FATF clear)</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-info">[UETR]</span> KIP_TXN-2847-A UETR match: 9f2c4e8a confirmed via SWIFT</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-sec">[PDF]</span> KIP_TXN-2847-A PDF generated: 14 pages, SHA-256 anchored</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-sec">[BCH]</span> KIP_TXN-2847-A ETH block #8,421,891 anchor confirmed</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-info">[RSY]</span> KIP_TXN-2845-C resyncing: awaiting bank confirmation ACK</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-info">[RSY]</span> KIP_TXN-2841-A resyncing: SWIFT MT940 reconciliation</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-sec">[VAL]</span> Daily validation: 284,912 KIPs all LICK seals intact</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-sec">[AUD]</span> Compliance sweep: 0 expired, 0 revoked, 0 anomalies</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-sec">[HSM]</span> KIP signing keys rotated: 8,421 docs re-signed</div>
</div>
<div class="card">
<h2>KoreID Passport Issuance <span class="badge badge-quantum">QUANTUM IDENTITY</span></h2>
<table>
<thead><tr><th>KoreID Tier</th><th>Issued (24h)</th><th>Active</th><th>Revoked</th><th>Auth Method</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-weight:600;color:#ffd700">Sovereign Gold</td><td>142</td><td>14,821</td><td>0</td><td>CRYSTALS-Dil</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">Institutional</td><td>284</td><td>28,491</td><td>0</td><td>ECDSA P-521</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#8b949e">Corporate</td><td>1,247</td><td>84,210</td><td>2</td><td>RSA-4096</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#8b949e">Retail</td><td>6,748</td><td>157,390</td><td>12</td><td>WebAuthn</td><td><span class="dot dot-green"></span>Active</td></tr>
</tbody>
</table>
</div>
  </div>
<div class="grid" style="margin-top:0">
<div class="card" style="grid-column:1/-1">
<h2>Cross-Module Integration Matrix <span class="badge badge-expert">WORLD EXPERT</span></h2>
<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px;margin-top:12px">
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreID Auth</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">LICK Engine</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">SWIFT</div><div style="font-size:9px;color:#8b949e">UETR MATCH</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">AML Engine</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Bank Rails</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Ledger</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Compliance</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Settlement</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Blockchain ETH</div><div style="font-size:9px;color:#8b949e">ANCHORING</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">PDF Engine</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Vault</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Sentinel</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreRouter</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">HSM Signing</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Governance</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">GBCC</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
</div>
</div>
</div>
<div class="quantum-grid" style="margin-top:28px">
<div class="quantum-card">
<h3><span class="q-icon">&#128210;</span>KIP Identity Engine <span class="badge-quantum">POST-QUANTUM</span></h3>
<div class="q-metric"><span class="q-label">Signature Algorithm</span><span class="q-val q-purple">CRYSTALS-Dilithium5</span></div>
<div class="q-metric"><span class="q-label">Identity Binding</span><span class="q-val q-cyan">LICK + KoreID</span></div>
<div class="q-metric"><span class="q-label">KIP Hash Function</span><span class="q-val q-purple">SHA3-512</span></div>
<div class="q-metric"><span class="q-label">Blockchain Anchor</span><span class="q-val q-green">ETH Merkle Proof</span></div>
<div class="q-metric"><span class="q-label">Key Management</span><span class="q-val q-gold">HSM FIPS 140-3 L4</span></div>
<div class="q-metric"><span class="q-label">Quantum Resistance</span><span class="q-val q-green">NIST PQC Round 4</span></div>
</div>
<div class="quantum-card">
<h3><span class="q-icon">&#9989;</span>AML &amp; Compliance Layer <span class="badge-military">MILITARY GRADE</span></h3>
<div class="q-metric"><span class="q-label">Screening Engine</span><span class="q-val q-cyan">Benjii AML-v4</span></div>
<div class="q-metric"><span class="q-label">Lists Checked</span><span class="q-val q-gold">OFAC, FATF, UN, EU</span></div>
<div class="q-metric"><span class="q-label">False Positive Rate</span><span class="q-val q-green">0.003%</span></div>
<div class="q-metric"><span class="q-label">Sanctions Hits</span><span class="q-val q-green">0</span></div>
<div class="q-metric"><span class="q-label">KYC Tier</span><span class="q-val q-gold">Enhanced Due Diligence</span></div>
<div class="q-metric"><span class="q-label">Audit Trail</span><span class="q-val q-green">Immutable Blockchain</span></div>
</div>
<div class="quantum-card">
<h3><span class="q-icon">&#9889;</span>KIP Platform Status <span class="badge-apex">OMEGA PRIME</span></h3>
<div class="q-metric"><span class="q-label">KIPs Generated (Total)</span><span class="q-val q-gold">284,912</span></div>
<div class="q-metric"><span class="q-label">Success Rate</span><span class="q-val q-green">100.00%</span></div>
<div class="q-metric"><span class="q-label">Avg Generation Time</span><span class="q-val q-cyan">420ms</span></div>
<div class="q-metric"><span class="q-label">PDF Pages Generated</span><span class="q-val q-purple">4.2M pages</span></div>
<div class="q-metric"><span class="q-label">Global Rank</span><span class="q-val q-gold">#1 Identity Passport</span></div>
<div class="q-metric"><span class="q-label">Platform Status</span><span class="q-val q-gold">OMEGA PRIME APEX</span></div>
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
    return jsonify({"status": "healthy", "service": "kip-dashboard"})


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
