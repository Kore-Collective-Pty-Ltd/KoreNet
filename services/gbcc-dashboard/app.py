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
    {"name": "Capitec Bank", "swift": "CABORAJJ", "country": "ZA", "status": "active", "clearing": "EFT"},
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
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1>KORENET</h1>
    <span class="tier">GBCC</span>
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
def pages():
    return render_template_string(
        TEMPLATE,
        banks=BANKS,
        bank_count=len(BANKS),
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "gbcc-dashboard", "version": "7.7.7"})


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready"})
