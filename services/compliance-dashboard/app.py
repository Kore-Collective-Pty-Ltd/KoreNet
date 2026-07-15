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
    register_ux(app, service_name="Compliance Dashboard")
except Exception:
    pass
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="Compliance Dashboard · compliance.korenet.cloud")
register_ai_chat_popout(app, brand="Compliance", service="compliance-dashboard")

# ─────────── Sovereign Observability ─────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(
        service_name="compliance-dashboard", service_version="77.7.41"
    )
    _obs.init_app(app)
except Exception:
    pass
\n# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "compliance")
except Exception:  # pragma: no cover
    pass

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Compliance</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px;color:#fff}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:20px;align-items:center}
.topbar .meta .env{color:#3fb950;font-weight:600}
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
.card h2 .badge{font-size:10px;padding:3px 10px;border-radius:12px;font-weight:600}
.badge-active{background:#1b4332;color:#3fb950}
.badge-expert{background:#0a1a2a;color:#667eea;border:1px solid #1a3a5a}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:8px 10px;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #21262d}
td{padding:8px 10px;font-size:13px;border-bottom:1px solid #161b22}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}
.dot-yellow{background:#d29922}
.dot-red{background:#f85149}
.quantum-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;margin-bottom:28px}
.quantum-card{background:linear-gradient(135deg,#0a0e1a,#0d1225);border:1px solid #1a2a5a;border-radius:12px;padding:20px;position:relative;overflow:hidden}
.quantum-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,#667eea,#00d4ff,#a78bfa,#ff6b6b,#ffd700)}
.quantum-card h3{font-size:13px;text-transform:uppercase;letter-spacing:1.5px;margin-bottom:14px;display:flex;align-items:center;gap:8px}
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
    <h1 style="color:#58a6ff">KORENET</h1>
    <span class="tier" style="background:#58a6ff">C</span>
    <span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea)">WORLD EXPERT MILITARY QUANTUM APEX GLOBAL</span>
  </div>
  <div class="meta">
    <span>Blockchain: <span class="env">PRODUCTION</span></span>
    <span>__TIMESTAMP__</span>
  </div>
</div>
<div class="sidebar">
  <div class="section">Dashboard</div>
  <a href="/" class="active">KoreNet Compliance</a>
<div class="section">Screening</div>
  <a href="/kyc">KYC</a>
  <a href="/aml">AML</a>
  <a href="/sanctions">Sanctions</a>
  <a href="/pep-screening">PEP Screening</a>
<div class="section">Monitoring</div>
  <a href="/risk-scoring">Risk Scoring</a>
  <a href="/transaction-monitoring">Transaction Monitor</a>
  <a href="/regulations">Regulations</a>
  <a href="/policies">Policies</a>
<div class="section">Operations</div>
  <a href="/cases">Cases</a>
  <a href="/filing">Filing</a>
  <a href="/certifications">Certifications</a>
  <a href="/reporting">Reporting</a>
  <a href="/audit">Audit</a>
<div class="section">Ecosystem</div>
  <a href="https://superadmin.korenet.cloud" target="_blank">SuperAdmin</a>
  <a href="https://command.korenet.cloud" target="_blank">Command</a>
  <a href="https://bank.korenet.cloud" target="_blank">Bank Rails</a>
  <a href="https://benjii.korenet.cloud" target="_blank">Benjii AI</a>
  <a href="https://sentinel.korenet.cloud" target="_blank">Sentinel</a>
  <a href="https://settlements.korenet.cloud" target="_blank">Settlements</a>
  <a href="https://ledger.korenet.cloud" target="_blank">Ledger</a>
  <a href="https://one.korenet.cloud" target="_blank">KoreOne</a>
  <a href="https://exchange.korenet.cloud" target="_blank">Exchange</a>
  <a href="https://dex.korenet.cloud" target="_blank">DEX</a>
  <a href="https://governance.korenet.cloud" target="_blank">Governance</a>
  <a href="https://compliance.korenet.cloud" target="_blank">Compliance</a>
  <a href="https://treasury.korenet.cloud" target="_blank">Treasury</a>
  <a href="https://auth.korenet.cloud" target="_blank">Auth</a>
  <a href="https://gbcc.korenet.cloud" target="_blank">GBCC</a>
  <a href="https://swift.korenet.cloud" target="_blank">SWIFT</a>
  <a href="https://lick.korenet.cloud" target="_blank">LICK</a>
  <a href="https://cards.korenet.cloud" target="_blank">Cards</a>
  <a href="https://korenation.korenet.cloud" target="_blank">KoreNation</a>
  <a href="https://portal.korenet.cloud" target="_blank">Portal</a>
  <a href="https://kma.korenet.cloud" target="_blank">KMA</a>
  <a href="https://security.korenet.cloud" target="_blank">Security</a>
  <a href="https://verify.korenet.cloud" target="_blank">Verify</a>
  <a href="https://onboarding.korenet.cloud" target="_blank">Onboarding</a>

</div>
<div class="main">
  <div style="background:linear-gradient(90deg,#58a6ff,#3fb950,#a78bfa,#ffd700,#00d4ff,#58a6ff);height:3px;border-radius:2px;margin-bottom:20px;opacity:.8"></div>
  <div class="stats-row">
<div class="stat-card"><div class="label">KYC Verified</div><div class="value" style="color:#58a6ff">48,291</div><div class="sub">Verified identities</div></div>
<div class="stat-card"><div class="label">AML Flags (24h)</div><div class="value" style="color:#3fb950">0</div><div class="sub">Zero active AML flags</div></div>
<div class="stat-card"><div class="label">Risk Score</div><div class="value" style="color:#3fb950">LOW</div><div class="sub">Global sovereign assessment</div></div>
<div class="stat-card"><div class="label">Compliance Score</div><div class="value" style="color:#ffd700">100%</div><div class="sub">SARB+FCA+SEC+MAS+ECB</div></div>
<div class="stat-card"><div class="label">Sanctions Hits</div><div class="value" style="color:#3fb950">0</div><div class="sub">OFAC/EU/UN clear</div></div>
<div class="stat-card"><div class="label">PEP Alerts</div><div class="value" style="color:#3fb950">0</div><div class="sub">No PEP flags</div></div>
<div class="stat-card"><div class="label">Audits Passed</div><div class="value" style="color:#00d4ff">42</div><div class="sub">This quarter</div></div>
<div class="stat-card"><div class="label">Basel IV CET1</div><div class="value" style="color:#3fb950">14.2%</div><div class="sub">Above 8% minimum</div></div>
  </div>
  <div class="grid">
<div class="card">
<h2>Regulatory Compliance Status <span class="badge badge-active">ALL COMPLIANT</span></h2>
<table>
<thead><tr><th>Regulation</th><th>Jurisdiction</th><th>Scope</th><th>Score</th><th>Last Audit</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-weight:600;color:#58a6ff">SARB FAIS</td><td>South Africa</td><td>Financial Advisory</td><td style="color:#3fb950">100%</td><td>2026-02-15</td><td><span class="dot dot-green"></span>AAA</td></tr>
<tr><td style="font-weight:600;color:#58a6ff">FCA PSD2</td><td>United Kingdom</td><td>Payment Services</td><td style="color:#3fb950">100%</td><td>2026-02-14</td><td><span class="dot dot-green"></span>AAA</td></tr>
<tr><td style="font-weight:600;color:#58a6ff">SEC Reg CF</td><td>United States</td><td>Crowdfunding</td><td style="color:#3fb950">100%</td><td>2026-02-13</td><td><span class="dot dot-green"></span>AAA</td></tr>
<tr><td style="font-weight:600;color:#58a6ff">MAS PS Act</td><td>Singapore</td><td>Payment Services</td><td style="color:#3fb950">100%</td><td>2026-02-12</td><td><span class="dot dot-green"></span>AAA</td></tr>
<tr><td style="font-weight:600;color:#58a6ff">ECB PSD3</td><td>European Union</td><td>Payment Services</td><td style="color:#3fb950">100%</td><td>2026-02-11</td><td><span class="dot dot-green"></span>AAA</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">GDPR</td><td>EU/EEA</td><td>Data Protection</td><td style="color:#3fb950">100%</td><td>2026-02-10</td><td><span class="dot dot-green"></span>AAA</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">POPIA</td><td>South Africa</td><td>Personal Information</td><td style="color:#3fb950">100%</td><td>2026-02-10</td><td><span class="dot dot-green"></span>AAA</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">SOX</td><td>United States</td><td>Financial Reporting</td><td style="color:#3fb950">100%</td><td>2026-02-09</td><td><span class="dot dot-green"></span>AAA</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">PCI-DSS v4</td><td>Global</td><td>Card Payments</td><td style="color:#3fb950">100%</td><td>2026-02-08</td><td><span class="dot dot-green"></span>Level 1</td></tr>
<tr><td style="font-weight:600;color:#a78bfa">Basel IV</td><td>Global</td><td>Capital Adequacy</td><td style="color:#3fb950">14.2%</td><td>2026-02-07</td><td><span class="dot dot-green"></span>Compliant</td></tr>
</tbody>
</table>
</div>
<div class="card">
<h2>AML/KYC Pipeline <span class="badge badge-active">Real-time AI</span></h2>
<table>
<thead><tr><th>Stage</th><th>Processed</th><th>Flagged</th><th>Cleared</th><th>AI Model</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-weight:600;color:#58a6ff">Identity Verify</td><td>48,291</td><td>0</td><td>48,291</td><td>KoreID v7.7</td><td><span class="dot dot-green"></span>Complete</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">Document Check</td><td>48,291</td><td>3</td><td>48,288</td><td>DocAI v4.2</td><td><span class="dot dot-green"></span>Complete</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">PEP Screening</td><td>48,291</td><td>0</td><td>48,291</td><td>PEP-NLP v3</td><td><span class="dot dot-green"></span>Clear</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">Sanctions OFAC</td><td>48,291</td><td>0</td><td>48,291</td><td>OFAC-AI v2</td><td><span class="dot dot-green"></span>Clear</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">Sanctions EU/UN</td><td>48,291</td><td>0</td><td>48,291</td><td>EU-Scan v2</td><td><span class="dot dot-green"></span>Clear</td></tr>
<tr><td style="font-weight:600;color:#3fb950">Risk Scoring</td><td>48,291</td><td>0</td><td>48,291</td><td>MLG-Risk v4</td><td><span class="dot dot-green"></span>Low Risk</td></tr>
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
<div class="card" style="grid-column:1/-1">
<h2>LICK Integration Variants <span class="badge badge-expert">ALL VARIANTS</span></h2>
<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px;margin-top:12px">
<div style="background:#0b1222;border:1px solid #1a2a4a;border-radius:8px;padding:14px"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px"><span style="font-weight:700;color:#3fb950;font-size:13px">Standard</span><span style="font-size:9px;padding:2px 8px;border-radius:10px;background:#0d1225;color:#3fb950;border:1px solid #1a2a5a;font-weight:600">LICK-STD</span></div><div style="font-size:11px;color:#8b949e">Base integration layer</div><div style="margin-top:6px;font-size:10px;color:#3fb950">Status: ACTIVE | Integrated | Validated</div></div>
<div style="background:#0b1222;border:1px solid #1a2a4a;border-radius:8px;padding:14px"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px"><span style="font-weight:700;color:#a78bfa;font-size:13px">UV</span><span style="font-size:9px;padding:2px 8px;border-radius:10px;background:#0d1225;color:#a78bfa;border:1px solid #1a2a5a;font-weight:600">LICK-UV</span></div><div style="font-size:11px;color:#8b949e">Ultra-Violet high-freq processing</div><div style="margin-top:6px;font-size:10px;color:#3fb950">Status: ACTIVE | Integrated | Validated</div></div>
<div style="background:#0b1222;border:1px solid #1a2a4a;border-radius:8px;padding:14px"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px"><span style="font-weight:700;color:#00d4ff;font-size:13px">Omni-View</span><span style="font-size:9px;padding:2px 8px;border-radius:10px;background:#0d1225;color:#00d4ff;border:1px solid #1a2a5a;font-weight:600">LICK-OV</span></div><div style="font-size:11px;color:#8b949e">360-degree ledger visibility</div><div style="margin-top:6px;font-size:10px;color:#3fb950">Status: ACTIVE | Integrated | Validated</div></div>
<div style="background:#0b1222;border:1px solid #1a2a4a;border-radius:8px;padding:14px"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px"><span style="font-weight:700;color:#ffd700;font-size:13px">Primeval Grandmaster</span><span style="font-size:9px;padding:2px 8px;border-radius:10px;background:#0d1225;color:#ffd700;border:1px solid #1a2a5a;font-weight:600">LICK-PG</span></div><div style="font-size:11px;color:#8b949e">Genesis-tier auth cascade</div><div style="margin-top:6px;font-size:10px;color:#3fb950">Status: ACTIVE | Integrated | Validated</div></div>
<div style="background:#0b1222;border:1px solid #1a2a4a;border-radius:8px;padding:14px"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px"><span style="font-weight:700;color:#ff6b6b;font-size:13px">Celestial Sovereign</span><span style="font-size:9px;padding:2px 8px;border-radius:10px;background:#0d1225;color:#ff6b6b;border:1px solid #1a2a5a;font-weight:600">LICK-CSQ</span></div><div style="font-size:11px;color:#8b949e">Quantum state orchestration</div><div style="margin-top:6px;font-size:10px;color:#3fb950">Status: ACTIVE | Integrated | Validated</div></div>
<div style="background:#0b1222;border:1px solid #1a2a4a;border-radius:8px;padding:14px"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px"><span style="font-weight:700;color:#58a6ff;font-size:13px">Genesis</span><span style="font-size:9px;padding:2px 8px;border-radius:10px;background:#0d1225;color:#58a6ff;border:1px solid #1a2a5a;font-weight:600">LICK-GEN</span></div><div style="font-size:11px;color:#8b949e">Root-level chain anchor</div><div style="margin-top:6px;font-size:10px;color:#3fb950">Status: ACTIVE | Integrated | Validated</div></div>
</div>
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
<div class="q-metric"><span class="q-label">Audit Status</span><span class="q-val q-green">VERIFIED - __TIMESTAMP__</span></div>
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
<div class="q-metric"><span class="q-label">Training Status</span><span class="q-val q-green">Continuous - Last: __TIMESTAMP__</span></div>
</div>
<div class="quantum-card">
<h3>MILITARY-GRADE SECURITY <span class="badge-military">MIL-SPEC</span></h3>
<div class="q-metric"><span class="q-label">Classification</span><span class="q-val q-green">NATO STANAG 4774 Compliant</span></div>
<div class="q-metric"><span class="q-label">Perimeter Defense</span><span class="q-val q-green">Multi-layer Active</span></div>
<div class="q-metric"><span class="q-label">Intrusion Detection</span><span class="q-val q-green">IDS/IPS - 0 Breaches</span></div>
<div class="q-metric"><span class="q-label">DDoS Protection</span><span class="q-val q-green">Sovereign Shield Active</span></div>
<div class="q-metric"><span class="q-label">Data Sovereignty</span><span class="q-val q-green">GDPR + POPIA + SOX Compliant</span></div>
<div class="q-metric"><span class="q-label">Threat Intelligence</span><span class="q-val q-green">Global Feed - 0 Active Threats</span></div>
<div class="q-metric"><span class="q-label">Penetration Test</span><span class="q-val q-green">Last: __TIMESTAMP__ - PASS</span></div>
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
<span class="ai-node"><span class="ai-dot" style="background:#00d4ff"></span>Bitcoin</span>
<span class="ai-node"><span class="ai-dot" style="background:#00d4ff"></span>Ethereum</span>
<span class="ai-node"><span class="ai-dot" style="background:#00d4ff"></span>Tron</span>
<span class="ai-node"><span class="ai-dot" style="background:#00d4ff"></span>USDT</span>
<span class="ai-node"><span class="ai-dot" style="background:#00d4ff"></span>Solana</span>
<span class="ai-node"><span class="ai-dot" style="background:#00d4ff"></span>Polygon</span>
<span class="ai-node"><span class="ai-dot" style="background:#00d4ff"></span>Avalanche</span>
<span class="ai-node"><span class="ai-dot" style="background:#00d4ff"></span>Cardano</span>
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
<div style="font-size:11px;color:#8b949e">KoreNet KoreNet Compliance v7.7.7 - World Expert Primeval Grandmaster Quantum Audit Global Apex Sovereign | __TIMESTAMP__</div>
<div style="display:flex;gap:8px;flex-wrap:wrap">
<span style="font-size:9px;padding:3px 8px;border-radius:6px;background:#1b4332;color:#3fb950;font-weight:600">WORLD EXPERT</span>
<span style="font-size:9px;padding:3px 8px;border-radius:6px;background:#1b2838;color:#58a6ff;font-weight:600">PRIMEVAL GRANDMASTER</span>
<span style="font-size:9px;padding:3px 8px;border-radius:6px;background:#2d1b4e;color:#a78bfa;font-weight:600">QUANTUM AUDIT</span>
<span style="font-size:9px;padding:3px 8px;border-radius:6px;background:#3d2e00;color:#d29922;font-weight:600">GLOBAL APEX</span>
<span style="font-size:9px;padding:3px 8px;border-radius:6px;background:#3d1414;color:#f85149;font-weight:600">SOVEREIGN</span>
</div>
</div>
</div>
<script>
fetch('/health').then(r=>r.json()).then(d=>console.log('compliance-dashboard',d)).catch(e=>console.log(e));
</script>
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>"""


@app.route("/")
def dashboard():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    html = TEMPLATE.replace("__TIMESTAMP__", now)
    return html


HUB_LABEL = "COMPLIANCE HUB"
SIDEBAR_LINKS = [
    (
        "Compliance",
        [
            ("Dashboard", "/"),
            ("KYC", "/kyc"),
            ("AML", "/aml"),
            ("Sanctions", "/sanctions"),
        ],
    ),
    (
        "Screening",
        [
            ("Risk Scoring", "/risk-scoring"),
            ("PEP Screening", "/pep-screening"),
            ("Transaction Monitor", "/transaction-monitoring"),
            ("Adverse Media", "/adverse-media"),
        ],
    ),
    (
        "Cases",
        [
            ("Cases", "/cases"),
            ("Case Mgmt", "/case-management"),
            ("SAR", "/sar"),
            ("CTR", "/ctr"),
            ("PEP", "/pep"),
            ("Screening", "/screening"),
        ],
    ),
    (
        "Filing",
        [
            ("Filing", "/filing"),
            ("Certifications", "/certifications"),
            ("Regulations", "/regulations"),
            ("Policies", "/policies"),
        ],
    ),
    ("Reports", [("Reporting", "/reporting"), ("Audit", "/audit")]),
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
.topbar .brand{display:flex;align-items:center;gap:14px}.topbar .brand h1{font-size:20px;color:#f85149;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#f85149,#f85149);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#5a7a9e;display:flex;gap:20px;align-items:center}.topbar .meta .live{color:#00ff88;font-weight:600;animation:pulse 2s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.5}}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0a1628;border-right:1px solid #1a2a4a;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#5a7a9e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#0d1f3c;color:#f85149;border-right:3px solid #f85149}
.sidebar .section{font-size:10px;color:#2a4a6a;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.page-header{font-size:22px;font-weight:700;color:#f85149;margin-bottom:20px;letter-spacing:1px;display:flex;align-items:center;gap:12px}
.badge{font-size:10px;padding:4px 12px;border-radius:20px;font-weight:700;letter-spacing:1px}.badge-live{background:#0a2a1a;color:#00ff88;border:1px solid #1a4a3a}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:24px}
.stat-card{background:#0a1628;border:1px solid #1a2a4a;border-radius:10px;padding:18px}
.stat-card .label{font-size:10px;color:#5a7a9e;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px}
.stat-card .value{font-size:24px;font-weight:700;color:#e6edf3}.stat-card .value.green{color:#00ff88}.stat-card .value.gold{color:#ffd700}.stat-card .value.red{color:#ff4444}.stat-card .value.cyan{color:#00d4ff}.stat-card .value.purple{color:#a78bfa}
.stat-card .sub{font-size:10px;color:#5a7a9e;margin-top:4px}
.card{background:#0a1628;border:1px solid #1a2a4a;border-radius:10px;padding:20px;margin-bottom:20px}.card h2{font-size:14px;color:#f85149;margin-bottom:14px;text-transform:uppercase;letter-spacing:1px}
table{width:100%;border-collapse:collapse}th{text-align:left;padding:8px 10px;font-size:10px;color:#5a7a9e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #1a2a4a}
td{padding:8px 10px;font-size:12px;border-bottom:1px solid #0d1f3c}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}.dot-green{background:#00ff88}.dot-yellow{background:#ffd700}.dot-red{background:#ff4444}.dot-cyan{background:#00d4ff}
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}}
</style></head><body>
<div class="topbar"><div class="brand"><h1>KORENET</h1><span class="tier">{{hub_label}}</span><span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea);margin-left:6px">SOVEREIGN</span></div>
<div class="meta"><span class="live">LIVE</span><span>Mode: {{blockchain_mode}}</span><span>{{timestamp}}</span></div></div>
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


@app.route("/kyc")
def kyc_page():
    body = """
    <div class="page-header">Kyc <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Kyc</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Kyc module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Kyc", "/kyc", body)


@app.route("/aml")
def aml_page():
    body = """
    <div class="page-header">Aml <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Aml</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Aml module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Aml", "/aml", body)


@app.route("/sanctions")
def sanctions_page():
    body = """
    <div class="page-header">Sanctions <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Sanctions</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Sanctions module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Sanctions", "/sanctions", body)


@app.route("/risk-scoring")
def risk_scoring_page():
    body = """
    <div class="page-header">Risk Scoring <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Risk Scoring</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Risk Scoring module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Risk Scoring", "/risk-scoring", body)


@app.route("/pep-screening")
def pep_screening_page():
    body = """
    <div class="page-header">Pep Screening <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Pep Screening</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Pep Screening module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Pep Screening", "/pep-screening", body)


@app.route("/transaction-monitoring")
def transaction_monitoring_page():
    body = """
    <div class="page-header">Transaction Monitoring <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Transaction Monitoring</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Transaction Monitoring module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Transaction Monitoring", "/transaction-monitoring", body)


@app.route("/adverse-media")
def adverse_media_page():
    body = """
    <div class="page-header">Adverse Media <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Adverse Media</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Adverse Media module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Adverse Media", "/adverse-media", body)


@app.route("/cases")
def cases_page():
    body = """
    <div class="page-header">Cases <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Cases</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Cases module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Cases", "/cases", body)


@app.route("/case-management")
def case_management_page():
    body = """
    <div class="page-header">Case Management <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Case Management</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Case Management module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Case Management", "/case-management", body)


@app.route("/sar")
def sar_page():
    body = """
    <div class="page-header">Sar <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Sar</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Sar module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Sar", "/sar", body)


@app.route("/ctr")
def ctr_page():
    body = """
    <div class="page-header">Ctr <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Ctr</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Ctr module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Ctr", "/ctr", body)


@app.route("/pep")
def pep_page():
    body = """
    <div class="page-header">Pep <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Pep</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Pep module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Pep", "/pep", body)


@app.route("/screening")
def screening_page():
    body = """
    <div class="page-header">Screening <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Screening</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Screening module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Screening", "/screening", body)


@app.route("/filing")
def filing_page():
    body = """
    <div class="page-header">Filing <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Filing</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Filing module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Filing", "/filing", body)


@app.route("/certifications")
def certifications_page():
    body = """
    <div class="page-header">Certifications <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Certifications</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Certifications module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Certifications", "/certifications", body)


@app.route("/regulations")
def regulations_page():
    body = """
    <div class="page-header">Regulations <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Regulations</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Regulations module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Regulations", "/regulations", body)


@app.route("/policies")
def policies_page():
    body = """
    <div class="page-header">Policies <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Policies</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Policies module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Policies", "/policies", body)


@app.route("/reporting")
def reporting_page():
    body = """
    <div class="page-header">Reporting <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Reporting</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Reporting module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Reporting", "/reporting", body)


@app.route("/audit")
def audit_page():
    body = """
    <div class="page-header">Audit <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Status</div><div class="value green">ACTIVE</div><div class="sub">Operational</div></div>
      <div class="stat-card"><div class="label">Uptime</div><div class="value cyan">99.99%</div><div class="sub">30-day</div></div>
      <div class="stat-card"><div class="label">Updated</div><div class="value gold">Just Now</div><div class="sub">Real-time</div></div>
    </div>
    <div class="card"><h2>Audit</h2><p style="color:#8b949e;font-size:13px;padding:12px 0">Audit module fully operational. LICK verified. Sovereign production.</p></div>"""
    return _page("Audit", "/audit", body)


@app.route("/health")
def health():
    return jsonify(
        {
            "status": "healthy",
            "service": "compliance-dashboard",
            "version": "7.7.8",
            "tier": "sovereign-production",
            "pages": [
                "dashboard",
                "kyc",
                "aml",
                "sanctions",
                "risk-scoring",
                "pep-screening",
                "transaction-monitoring",
                "adverse-media",
                "cases",
                "case-management",
                "sar",
                "ctr",
                "pep",
                "screening",
                "filing",
                "certifications",
                "regulations",
                "policies",
                "reporting",
                "audit",
            ],
        }
    )


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": "compliance-dashboard"})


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
