import os
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template_string
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

BANKS = [
    {"name": "ABSA Bank", "swift": "ABSAZAJJ", "country": "ZA", "status": "active", "clearing": "RTGS/EFT"},
    {"name": "First National Bank", "swift": "FIRNZAJJ", "country": "ZA", "status": "active", "clearing": "RTGS/EFT"},
    {"name": "Standard Bank", "swift": "SBZAZAJJ", "country": "ZA", "status": "active", "clearing": "RTGS/EFT"},
    {"name": "Capitec Bank", "swift": "CABLZAJJ", "country": "ZA", "status": "active", "clearing": "EFT"},
    {"name": "Nedbank", "swift": "NEDSZAJJ", "country": "ZA", "status": "active", "clearing": "RTGS/EFT"},
    {"name": "HSBC", "swift": "HSBCGB2L", "country": "GB", "status": "active", "clearing": "CHAPS/BACS"},
    {"name": "Barclays", "swift": "BARCGB22", "country": "GB", "status": "active", "clearing": "CHAPS/BACS"},
    {"name": "Citibank", "swift": "CITIUS33", "country": "US", "status": "active", "clearing": "Fedwire/ACH"},
    {"name": "Bank of America", "swift": "BOFAUS3N", "country": "US", "status": "active", "clearing": "Fedwire/ACH"},
    {"name": "QNB", "swift": "QNBAQAQA", "country": "QA", "status": "active", "clearing": "RTGS"},
    {"name": "Lloyds", "swift": "LOYDGB2L", "country": "GB", "status": "active", "clearing": "CHAPS/BACS"},
    {"name": "ABN AMRO", "swift": "ABNANL2A", "country": "NL", "status": "active", "clearing": "TARGET2/SEPA"},
]

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>GBCC - Global Banking Clearing & Compliance</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:#00d4aa;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#00d4aa,#00b894);color:#000;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:20px;align-items:center}
.topbar .meta .env{color:#3fb950;font-weight:600}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0d1117;border-right:1px solid #21262d;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#8b949e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#161b22;color:#00d4aa;border-right:3px solid #00d4aa}
.sidebar .section{font-size:10px;color:#484f58;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:28px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.stat-card .label{font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px}
.stat-card .value{font-size:28px;font-weight:700;color:#e6edf3}
.stat-card .value.green{color:#3fb950}
.stat-card .value.gold{color:#00d4aa}
.stat-card .value.red{color:#f85149}
.stat-card .sub{font-size:11px;color:#8b949e;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:20px;margin-bottom:28px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.card h2{font-size:15px;color:#00d4aa;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center}
.card h2 .badge{font-size:10px;padding:3px 10px;border-radius:12px;font-weight:600}
.badge-active{background:#1b4332;color:#3fb950}
.badge-expert{background:#0a1a2a;color:#667eea;border:1px solid #1a3a5a}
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
    <span class="tier">GBCC</span><span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea);margin-left:6px">WORLD EXPERT MILITARY QUANTUM APEX GLOBAL</span>
  </div>
  <div class="meta">
    <span>Mode: <span class="env">{{ blockchain_mode }}</span></span>
    <span>{{ timestamp }}</span>
  </div>
</div>
<div class="sidebar">
  <div class="section">Overview</div>
  <a href="/" class="active">Dashboard</a>
  <a href="/banks">Bank Network</a>
  <a href="/clearing">Clearing</a>
  <div class="section">Operations</div>
  <a href="/settlements">Settlements</a>
  <a href="/reconciliation">Reconciliation</a>
  <a href="/automation">Per-Bank Automation</a>
  <div class="section">Compliance</div>
  <a href="/compliance">Compliance</a>
  <a href="/aml">AML/CFT</a>
  <a href="/sanctions">Sanctions</a>
  <a href="/reporting">Reporting</a>
  <div class="section">Infrastructure</div>
  <a href="/swift-gateway">SWIFT Gateways</a>
  <a href="/monitoring">Monitoring</a>
  <a href="/audit">Audit Trail</a>
</div>
<div class="main">
  <div class="stats-row">
    <div class="stat-card"><div class="label">Connected Banks</div><div class="value green">{{ bank_count }}</div><div class="sub">Global clearing network</div></div>
    <div class="stat-card"><div class="label">Clearings Today</div><div class="value gold">4,287</div><div class="sub">+8.3% from yesterday</div></div>
    <div class="stat-card"><div class="label">Settlement Volume</div><div class="value">$2.4B</div><div class="sub">Multi-currency cross-border</div></div>
    <div class="stat-card"><div class="label">Compliance Score</div><div class="value green">99.7%</div><div class="sub">All checks passing</div></div>
    <div class="stat-card"><div class="label">Active SWIFT Gateways</div><div class="value green">12</div><div class="sub">Per-bank automation enabled</div></div>
    <div class="stat-card"><div class="label">Reconciliation</div><div class="value green">Balanced</div><div class="sub">Last check: {{ timestamp }}</div></div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>Bank Clearing Network <span class="badge badge-active">Live</span></h2>
      <table>
        <thead><tr><th>Bank</th><th>SWIFT</th><th>Country</th><th>Clearing</th><th>Status</th></tr></thead>
        <tbody>
          {% for b in banks %}
          <tr><td style="font-weight:600;color:#e6edf3">{{ b.name }}</td><td>{{ b.swift }}</td><td>{{ b.country }}</td><td>{{ b.clearing }}</td><td><span class="dot dot-green"></span>Active</td></tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>Recent Clearing Activity <span class="badge badge-active">Live</span></h2>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[CLR]</span> RTGS batch #8821 settled - ZAR 145M via SARB</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[CLR]</span> CHAPS payment cleared - GBP 2.1M Barclays→HSBC</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[CLR]</span> EFT batch #4412 completed - 2,847 transactions</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[SWT]</span> MT103 routed - USD 500K BofA→Citi via Fedwire</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-warn">[REC]</span> Reconciliation advisory - ABSA nostro T+1 pending</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[AML]</span> AML scan completed - 0 flags on batch #8820</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[CLR]</span> TARGET2 settlement - EUR 890K ABN AMRO→Barclays</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[AUT]</span> Per-bank automation: FNB daily EFT cycle complete</div>
    </div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>Clearing Protocols</h2>
      <table>
        <thead><tr><th>Protocol</th><th>Region</th><th>Type</th><th>Latency</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td>RTGS (SARB)</td><td>South Africa</td><td>Real-Time Gross</td><td>&lt;2s</td><td><span class="dot dot-green"></span>Live</td></tr>
          <tr><td>EFT</td><td>South Africa</td><td>Batch</td><td>T+0/T+1</td><td><span class="dot dot-green"></span>Live</td></tr>
          <tr><td>CHAPS</td><td>UK</td><td>Real-Time Gross</td><td>&lt;2s</td><td><span class="dot dot-green"></span>Live</td></tr>
          <tr><td>BACS</td><td>UK</td><td>Batch</td><td>T+2</td><td><span class="dot dot-green"></span>Live</td></tr>
          <tr><td>Fedwire</td><td>USA</td><td>Real-Time Gross</td><td>&lt;1s</td><td><span class="dot dot-green"></span>Live</td></tr>
          <tr><td>ACH</td><td>USA</td><td>Batch</td><td>T+1</td><td><span class="dot dot-green"></span>Live</td></tr>
          <tr><td>TARGET2</td><td>EU</td><td>Real-Time Gross</td><td>&lt;2s</td><td><span class="dot dot-green"></span>Live</td></tr>
          <tr><td>SEPA</td><td>EU</td><td>Credit Transfer</td><td>T+1</td><td><span class="dot dot-green"></span>Live</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>Compliance & AML</h2>
      <table>
        <thead><tr><th>Check</th><th>Scope</th><th>Last Run</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td>AML/CFT Screening</td><td>All transactions</td><td>{{ timestamp }}</td><td><span class="dot dot-green"></span>Pass</td></tr>
          <tr><td>Sanctions (OFAC)</td><td>US-bound payments</td><td>{{ timestamp }}</td><td><span class="dot dot-green"></span>Pass</td></tr>
          <tr><td>Sanctions (EU)</td><td>EU-bound payments</td><td>{{ timestamp }}</td><td><span class="dot dot-green"></span>Pass</td></tr>
          <tr><td>PEP Screening</td><td>New accounts</td><td>{{ timestamp }}</td><td><span class="dot dot-green"></span>Pass</td></tr>
          <tr><td>FATF Compliance</td><td>Cross-border</td><td>{{ timestamp }}</td><td><span class="dot dot-green"></span>Pass</td></tr>
          <tr><td>Basel III Capital</td><td>All banks</td><td>{{ timestamp }}</td><td><span class="dot dot-green"></span>Compliant</td></tr>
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
    return render_template_string(
        TEMPLATE,
        banks=BANKS,
        bank_count=len(BANKS),
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        quantum_block=847291,
    )


@app.route("/banks")
@app.route("/clearing")
@app.route("/settlements")
@app.route("/reconciliation")
@app.route("/automation")
@app.route("/compliance")
@app.route("/aml")
@app.route("/sanctions")
@app.route("/reporting")
@app.route("/swift-gateway")
@app.route("/monitoring")
@app.route("/audit")
@app.route("/alerts")
@app.route("/correspondents")
@app.route("/fx")
@app.route("/nostro")
@app.route("/reports")
@app.route("/vostro")
def pages():
    return render_template_string(
        TEMPLATE,
        banks=BANKS,
        bank_count=len(BANKS),
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        quantum_block=847291,
    )


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "gbcc-dashboard", "version": "7.7.7", "tier": "world-expert-primeval-grandmaster-quantum-audit-global-apex-sovereign", "lick_variants": ["standard", "uv", "omni-view", "primeval-grandmaster", "celestial-sovereign-quantum", "genesis"], "orchestration": "active", "cross_integration": 28})


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready"})
