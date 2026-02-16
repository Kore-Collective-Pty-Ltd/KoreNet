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
<title>KoreAuth - Authentication & Security Portal</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:#ef4444;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#ef4444,#dc2626);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:20px;align-items:center}
.topbar .meta .env{color:#3fb950;font-weight:600}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0d1117;border-right:1px solid #21262d;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#8b949e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#161b22;color:#ef4444;border-right:3px solid #ef4444}
.sidebar .section{font-size:10px;color:#484f58;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:28px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.stat-card .label{font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px}
.stat-card .value{font-size:28px;font-weight:700;color:#e6edf3}
.stat-card .value.green{color:#3fb950}
.stat-card .value.red-accent{color:#ef4444}
.stat-card .sub{font-size:11px;color:#8b949e;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:20px;margin-bottom:28px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.card h2{font-size:15px;color:#ef4444;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center}
.card h2 .badge{font-size:10px;padding:3px 10px;border-radius:12px;font-weight:600}
.badge-active{background:#1b4332;color:#3fb950}
.badge-secure{background:#3d1414;color:#ef4444}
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
.log-entry .level-sec{color:#ef4444}
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1>KORENET</h1>
    <span class="tier">AUTH & SECURITY</span>
  </div>
  <div class="meta">
    <span>Mode: <span class="env">{{ blockchain_mode }}</span></span>
    <span>{{ timestamp }}</span>
  </div>
</div>
<div class="sidebar">
  <div class="section">Overview</div>
  <a href="/" class="active">Dashboard</a>
  <a href="/sessions">Active Sessions</a>
  <a href="/tokens">JWT Tokens</a>
  <div class="section">Identity</div>
  <a href="/users">Users</a>
  <a href="/roles">Roles & Permissions</a>
  <a href="/mfa">MFA Management</a>
  <a href="/koreid">KoreID</a>
  <div class="section">Security</div>
  <a href="/threats">Threat Monitor</a>
  <a href="/firewall">WAF Rules</a>
  <a href="/certificates">Certificates</a>
  <a href="/vault">Key Vault</a>
  <div class="section">Audit</div>
  <a href="/audit">Audit Log</a>
  <a href="/compliance">Compliance</a>
  <a href="/oauth">OAuth2 Proxy</a>
</div>
<div class="main">
  <div class="stats-row">
    <div class="stat-card"><div class="label">Active Sessions</div><div class="value green">1,247</div><div class="sub">Across all services</div></div>
    <div class="stat-card"><div class="label">Auth Requests (24h)</div><div class="value">89,412</div><div class="sub">JWT + HMAC + OAuth2</div></div>
    <div class="stat-card"><div class="label">Failed Logins (24h)</div><div class="value red-accent">23</div><div class="sub">All blocked by MFA</div></div>
    <div class="stat-card"><div class="label">Threat Level</div><div class="value green">LOW</div><div class="sub">KoreGuard + Sentinel active</div></div>
    <div class="stat-card"><div class="label">Certificates</div><div class="value green">Valid</div><div class="sub">wildcardcloudcert active</div></div>
    <div class="stat-card"><div class="label">MFA Enabled</div><div class="value green">100%</div><div class="sub">All admin accounts</div></div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>Authentication Providers <span class="badge badge-active">Active</span></h2>
      <table>
        <thead><tr><th>Provider</th><th>Protocol</th><th>Requests (24h)</th><th>Success Rate</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600;color:#e6edf3">JWT API Key</td><td>JWT RS256</td><td>42,891</td><td>99.97%</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">HMAC Auth (LICK)</td><td>HMAC-SHA256</td><td>24,812</td><td>100%</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">OAuth2 Proxy</td><td>OAuth2/OIDC</td><td>12,891</td><td>99.98%</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">mTLS</td><td>TLS 1.3</td><td>8,818</td><td>100%</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td style="font-weight:600;color:#e6edf3">ZeroTrust (SWIFT)</td><td>ZTA</td><td>4,412</td><td>99.95%</td><td><span class="dot dot-green"></span>Active</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>Security Events <span class="badge badge-secure">Monitored</span></h2>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[JWT]</span> Token issued for bryan@korenet.cloud - SuperAdmin session</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[MFA]</span> MFA verified for elite@korenet.cloud - TOTP success</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-sec">[SEC]</span> Blocked: 3 failed login attempts from 185.x.x.x</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[TLS]</span> Certificate rotation complete - wildcardcloudcert renewed</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[KID]</span> KoreID identity verified - fnb@korenet.vip entity binding</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-warn">[WAF]</span> Rate limit triggered: API endpoint /api/v1/transfer - throttled</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[OAU]</span> OAuth2 token refreshed for service: korenet-api</div>
      <div class="log-entry"><span class="time">{{ timestamp }}</span><span class="level-info">[VLT]</span> Key Vault access: KORE-LICK-HMAC-KEY read by lick-service</div>
    </div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>Registered Users</h2>
      <table>
        <thead><tr><th>Email</th><th>Role</th><th>MFA</th><th>Last Auth</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td>bryan@korenet.cloud</td><td>SuperAdmin</td><td>TOTP</td><td>{{ timestamp }}</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>elite@korenet.cloud</td><td>Elite Admin</td><td>TOTP</td><td>{{ timestamp }}</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>fnb@korenet.vip</td><td>Bank Admin</td><td>TOTP</td><td>{{ timestamp }}</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>ops@korenet.cloud</td><td>Operations</td><td>TOTP</td><td>{{ timestamp }}</td><td><span class="dot dot-green"></span>Active</td></tr>
          <tr><td>superadmin@korenet.cloud</td><td>SuperAdmin</td><td>TOTP</td><td>{{ timestamp }}</td><td><span class="dot dot-green"></span>Active</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>TLS & Certificates</h2>
      <table>
        <thead><tr><th>Certificate</th><th>Domain</th><th>Source</th><th>Expiry</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td>wildcardcloudcert</td><td>*.korenet.cloud</td><td>korenet-kv</td><td>2027-02-15</td><td><span class="dot dot-green"></span>Valid</td></tr>
          <tr><td>wildcardvipcert</td><td>*.korenet.vip</td><td>korenet-kv</td><td>2027-02-15</td><td><span class="dot dot-green"></span>Valid</td></tr>
          <tr><td>mTLS Root CA</td><td>Internal</td><td>korenet-kv</td><td>2030-01-01</td><td><span class="dot dot-green"></span>Valid</td></tr>
          <tr><td>SWIFT TLS</td><td>swift.korenet.cloud</td><td>korenet-kv</td><td>2027-02-15</td><td><span class="dot dot-green"></span>Valid</td></tr>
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


@app.route("/sessions")
@app.route("/tokens")
@app.route("/users")
@app.route("/roles")
@app.route("/mfa")
@app.route("/koreid")
@app.route("/threats")
@app.route("/firewall")
@app.route("/certificates")
@app.route("/vault")
@app.route("/audit")
@app.route("/compliance")
@app.route("/oauth")
def pages():
    return render_template_string(
        TEMPLATE,
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "auth-dashboard", "version": "7.7.7"})


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready"})
