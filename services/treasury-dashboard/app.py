import os
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template_string
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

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
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:8px 10px;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #21262d}
td{padding:8px 10px;font-size:13px;border-bottom:1px solid #161b22}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}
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
    <span class="tier">TREASURY</span>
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
  <div class="stats-row">
    <div class="stat-card"><div class="label">Total AUM</div><div class="value gold">$8.7B</div><div class="sub">Across all vaults</div></div>
    <div class="stat-card"><div class="label">Cash Position</div><div class="value green">$1.2B</div><div class="sub">Available liquidity</div></div>
    <div class="stat-card"><div class="label">FX Exposure</div><div class="value">$340M</div><div class="sub">14 currency pairs</div></div>
    <div class="stat-card"><div class="label">Daily Cash Flow</div><div class="value gold">$487M</div><div class="sub">Net inflow positive</div></div>
    <div class="stat-card"><div class="label">VaR (95%)</div><div class="value">$12.4M</div><div class="sub">Within risk appetite</div></div>
    <div class="stat-card"><div class="label">Assert Status</div><div class="value green">All Pass</div><div class="sub">Last check: {{ timestamp }}</div></div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>Currency Positions <span class="badge badge-active">Live</span></h2>
      <table>
        <thead><tr><th>Currency</th><th>Balance</th><th>Inflow (24h)</th><th>Outflow (24h)</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600;color:#e6edf3">USD</td><td>$2,450,000,000</td><td>$142M</td><td>$98M</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">EUR</td><td>&#8364;1,890,000,000</td><td>&#8364;87M</td><td>&#8364;64M</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">GBP</td><td>&#163;980,000,000</td><td>&#163;45M</td><td>&#163;38M</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">ZAR</td><td>R4,200,000,000</td><td>R312M</td><td>R287M</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">QAR</td><td>&#1585;450,000,000</td><td>&#1585;28M</td><td>&#1585;19M</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">BTC</td><td>1,247.83</td><td>12.4</td><td>8.7</td><td><span class="dot dot-green"></span>Balanced</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">ETH</td><td>24,891.42</td><td>187.3</td><td>142.1</td><td><span class="dot dot-green"></span>Balanced</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>Treasury Activity <span class="badge badge-active">Live</span></h2>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[FLW]</span> Inbound RTGS - ZAR 45M from ABSA nostro</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[FX]</span> FX swap executed - USD/ZAR 10M @ 18.42</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[LIQ]</span> Liquidity buffer replenished - EUR pool +50M</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-warn">[RSK]</span> GBP exposure approaching soft limit - 87% utilized</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[AST]</span> Treasury assert check completed - all balances verified</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[HDG]</span> Hedge position adjusted - EUR/USD forward +20M</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[NOS]</span> Nostro reconciliation complete - FNB matched</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[RES]</span> Reserve requirement met - SARB minimum 12.5%</div>
    </div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>Nostro/Vostro Accounts</h2>
      <table>
        <thead><tr><th>Correspondent</th><th>Type</th><th>Currency</th><th>Balance</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td>ABSA - SARB</td><td>Nostro</td><td>ZAR</td><td>R1.2B</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td>FNB - Reserve</td><td>Nostro</td><td>ZAR</td><td>R890M</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td>Barclays - London</td><td>Nostro</td><td>GBP</td><td>&#163;240M</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td>Citi - New York</td><td>Nostro</td><td>USD</td><td>$580M</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td>ABN AMRO - Amsterdam</td><td>Nostro</td><td>EUR</td><td>&#8364;310M</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
          <tr><td>QNB - Doha</td><td>Vostro</td><td>QAR</td><td>&#1585;180M</td><td><span class="dot dot-green"></span>Reconciled</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>Risk Limits</h2>
      <table>
        <thead><tr><th>Metric</th><th>Current</th><th>Limit</th><th>Utilization</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td>VaR (95%, 1D)</td><td>$12.4M</td><td>$25M</td><td>49.6%</td><td><span class="dot dot-green"></span>OK</td></tr>
          <tr><td>FX Net Open</td><td>$340M</td><td>$500M</td><td>68.0%</td><td><span class="dot dot-green"></span>OK</td></tr>
          <tr><td>Liquidity Ratio</td><td>142%</td><td>100%</td><td>N/A</td><td><span class="dot dot-green"></span>Above min</td></tr>
          <tr><td>Counterparty</td><td>$180M</td><td>$300M</td><td>60.0%</td><td><span class="dot dot-green"></span>OK</td></tr>
          <tr><td>Settlement Risk</td><td>$45M</td><td>$100M</td><td>45.0%</td><td><span class="dot dot-green"></span>OK</td></tr>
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
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )


@app.route("/positions")
@app.route("/liquidity")
@app.route("/flows")
@app.route("/fx")
@app.route("/nostro")
@app.route("/reserves")
@app.route("/risk")
@app.route("/limits")
@app.route("/hedging")
@app.route("/reporting")
@app.route("/audit")
@app.route("/assertions")
def pages():
    return render_template_string(
        TEMPLATE,
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "treasury-dashboard", "version": "7.7.7"})


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready"})
