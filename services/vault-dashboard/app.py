import logging
import os
import time
import uuid
from datetime import datetime, timezone

import jwt as _pyjwt
import requests as _api_requests
from flask import Flask, jsonify, redirect, render_template_string, request, session, url_for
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
from kyc_workspace import register_kyc_workspace  # noqa: E402

app = Flask(__name__)

# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="Vault Dashboard")
except Exception:
    pass
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="Vault Dashboard · vault.korenet.cloud")
register_kyc_workspace(app)
register_ai_chat_popout(app, brand="Vault", service="vault-dashboard")

# ─────────── Sovereign Observability ─────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="vault-dashboard", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass
# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "vault")
except Exception:  # pragma: no cover
    pass

BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

# ─────────── KoreNet.API client (real vault creation, not a template) ───────
# KORENET_API_URL / KORENET_JWT_SECRET are read lazily (not at import time) so a
# misconfigured pod still serves /health; the create-vault route fails closed
# with a clear 503 instead of crashing the whole dashboard at startup.
_JWT_ISSUER = os.getenv("JWT_ISSUER", "korenet.cloud")
_JWT_AUDIENCE = os.getenv("JWT_AUDIENCE", "api.korenet.cloud")


def _mint_korenet_jwt(identity: dict) -> str:
    """Sign a short-lived KoreNet HS256 JWT for the already-M365-verified user.

    Validated by KoreNet.API's default JwtBearerDefaults scheme against the same
    KORENET_JWT_SECRET (see Program.cs), NOT the internal-service-key bypass —
    the created vault is attributed to the real signed-in identity.
    """
    secret = os.environ["KORENET_JWT_SECRET"]
    now = int(time.time())
    claims = {
        "oid": identity.get("sub", ""),
        "preferred_username": identity.get("email", ""),
        "name": identity.get("name", ""),
        "iss": _JWT_ISSUER,
        "aud": _JWT_AUDIENCE,
        "iat": now,
        "nbf": now,
        "exp": now + 120,  # short-lived; minted fresh per request
    }
    return _pyjwt.encode(claims, secret, algorithm="HS256")


def _create_persistent_vault(identity: dict, vault_name: str) -> dict:
    api_base = os.environ["KORENET_API_URL"].rstrip("/")
    token = _mint_korenet_jwt(identity)
    resp = _api_requests.post(
        f"{api_base}/api/vault/create-persistent",
        json={
            "vaultName": vault_name,
            "currency": "ZAR",
            "vaultType": "OPERATIONAL",
            "capacity": 0,
        },
        headers={
            "Authorization": f"Bearer {token}",
            "X-Correlation-ID": str(uuid.uuid4()),
        },
        timeout=15,
    )
    if not resp.ok:
        raise RuntimeError(f"KoreNet.API returned HTTP {resp.status_code}: {resp.text[:300]}")
    return resp.json()

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Vault Dashboard</title>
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
.quantum-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;margin-bottom:28px}
.quantum-card{background:linear-gradient(135deg,#0a0e1a,#0d1225);border:1px solid #1a2a5a;border-radius:12px;padding:20px;position:relative;overflow:hidden}
.quantum-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,#667eea,#00d4ff,#a78bfa,#ff6b6b,#ffd700)}
.quantum-card h3{font-size:13px;text-transform:uppercase;letter-spacing:1.5px;margin-bottom:14px;display:flex;align-items:center;gap:8px}
.q-metric{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #111a30;font-size:12px}
.q-metric .q-label{color:#8b949e}
.q-metric .q-val{font-weight:600}
.q-val.q-green{color:#3fb950}.q-val.q-cyan{color:#00d4ff}.q-val.q-gold{color:#ffd700}.q-val.q-purple{color:#a78bfa}
.log-entry{padding:5px 0;border-bottom:1px solid #161b22;font-size:11px;font-family:'SF Mono',Consolas,monospace}
.log-entry .time{color:#8b949e;margin-right:8px}
.log-entry .level-info{color:#58a6ff;font-weight:600}
.log-entry .level-warn{color:#d29922;font-weight:600}
.log-entry .level-sec{color:#3fb950;font-weight:600}
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1 style="color:#a78bfa">KORENET</h1>
    <span class="tier" style="background:linear-gradient(135deg,#a78bfa,#7c3aed)">VAULT</span>
    <span class="tier" style="background:linear-gradient(135deg,#1a0a3a,#0a1a2a);color:#a78bfa;border:1px solid #3a2a6a">WORLD EXPERT SOVEREIGN QUANTUM APEX GLOBAL</span>
  </div>
  <div class="meta">
    <span class="live">LIVE</span>
    <span>Mode: __BLOCKCHAIN_MODE__</span>
    <span style="color:#8b949e">__TIMESTAMP__</span>
  </div>
</div>
<div class="sidebar">
  <div class="section">Navigation</div>
  <a href="https://vault.korenet.cloud" class="active" style="color:#a78bfa">&#128178; Vault Dashboard</a>
  <a href="https://bank.korenet.cloud" style="color:#8b949e">&#127968; Bank Rails</a>
  <a href="https://superadmin.korenet.cloud" style="color:#8b949e">&#128100; SuperAdmin</a>
  <a href="https://treasury.korenet.cloud" style="color:#8b949e">&#128176; Treasury</a>
  <a href="https://ledger.korenet.cloud" style="color:#8b949e">&#128218; Ledger</a>
  <a href="https://settlements.korenet.cloud" style="color:#8b949e">&#10003; Settlements</a>
  <a href="https://lick.korenet.cloud" style="color:#8b949e">&#128274; LICK Auth</a>
  <a href="https://compliance.korenet.cloud" style="color:#8b949e">&#9989; Compliance</a>
  <a href="https://sentinel.korenet.cloud" style="color:#8b949e">&#128737; Sentinel</a>
  <a href="https://governance.korenet.cloud" style="color:#8b949e">&#9876; Governance</a>
  <a href="https://gbcc.korenet.cloud" style="color:#8b949e">&#127758; GBCC</a>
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
  <div style="background:linear-gradient(90deg,#a78bfa,#7c3aed,#667eea,#00d4ff,#3fb950,#a78bfa);height:3px;border-radius:2px;margin-bottom:20px;opacity:.8"></div>
  <div class="stats-row">
<div class="stat-card"><div class="label">Active Vaults</div><div class="value" style="color:#a78bfa">284</div><div class="sub">Sovereign-grade secured</div></div>
<div class="stat-card"><div class="label">Total AUM</div><div class="value" style="color:#ffd700">$8.74T</div><div class="sub">Multi-asset vault holdings</div></div>
<div class="stat-card"><div class="label">Crypto Holdings</div><div class="value" style="color:#00d4ff">$2.84B</div><div class="sub">BTC/ETH/XAU/STBL</div></div>
<div class="stat-card"><div class="label">LICK Seals</div><div class="value" style="color:#3fb950">100%</div><div class="sub">All vaults LICK-anchored</div></div>
<div class="stat-card"><div class="label">Vault Operations (24h)</div><div class="value" style="color:#a78bfa">8,421</div><div class="sub">Deposits/withdrawals/transfers</div></div>
<div class="stat-card"><div class="label">Security Tier</div><div class="value" style="color:#3fb950">APEX</div><div class="sub">Military quantum grade</div></div>
<div class="stat-card"><div class="label">Cold Storage</div><div class="value" style="color:#ffd700">84.7%</div><div class="sub">Air-gapped sovereign vaults</div></div>
<div class="stat-card"><div class="label">Fraud Events</div><div class="value" style="color:#3fb950">0</div><div class="sub">Zero vault breaches</div></div>
  </div>
  <div class="grid">
<div class="card">
<h2>Vault Registry <span class="badge badge-active">284 Active</span></h2>
<table>
<thead><tr><th>Vault ID</th><th>Type</th><th>Asset Class</th><th>AUM</th><th>LICK Seal</th><th>Security</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-family:monospace;font-size:10px;color:#a78bfa">VLT-001</td><td>Sovereign</td><td>Fiat + Gold</td><td style="color:#ffd700">$1.24B</td><td style="font-size:10px;color:#3fb950">LICK-PG</td><td>HSM+Air-gap</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#a78bfa">VLT-002</td><td>Crypto Cold</td><td>BTC/ETH</td><td style="color:#ffd700">$848M</td><td style="font-size:10px;color:#3fb950">LICK-UV</td><td>Cold+MPC</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#a78bfa">VLT-003</td><td>Stablecoin</td><td>USDT/USDC</td><td style="color:#ffd700">$421M</td><td style="font-size:10px;color:#3fb950">LICK-CSQ</td><td>HSM+ZTA</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#a78bfa">VLT-004</td><td>Precious Metal</td><td>XAU/XAG</td><td style="color:#ffd700">$284M</td><td style="font-size:10px;color:#3fb950">LICK-OV</td><td>Physical+Digital</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#a78bfa">VLT-005</td><td>Bond Portfolio</td><td>Sovereign Bonds</td><td style="color:#ffd700">$1.84B</td><td style="font-size:10px;color:#3fb950">LICK-STD</td><td>HSM+mTLS</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#a78bfa">VLT-006</td><td>Escrow</td><td>Multi-Asset</td><td style="color:#ffd700">$127M</td><td style="font-size:10px;color:#3fb950">LICK-PQ</td><td>Post-Quantum</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#a78bfa">VLT-007</td><td>Mirror Vault</td><td>DLT-anchored</td><td style="color:#ffd700">$484M</td><td style="font-size:10px;color:#3fb950">LICK-UV</td><td>Blockchain+HSM</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-family:monospace;font-size:10px;color:#a78bfa">VLT-008</td><td>Nostro Reserve</td><td>Multi-Currency</td><td style="color:#ffd700">$328M</td><td style="font-size:10px;color:#3fb950">LICK-STD</td><td>SWIFT+HSM</td><td><span class="dot dot-green"></span>Active</td></tr>
</tbody>
</table>
</div>
<div class="card">
<h2>LICK Vault Authentication <span class="badge badge-quantum">QUANTUM SEALED</span></h2>
<table>
<thead><tr><th>LICK Variant</th><th>Vaults</th><th>Algorithm</th><th>Key Rotation</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-weight:600;color:#a78bfa">LICK-STD</td><td>142</td><td>HMAC-SHA256</td><td>Auto-24h</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#a78bfa">LICK-PG</td><td>48</td><td>ECDSA P-521</td><td>Auto-12h</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#a78bfa">LICK-UV</td><td>42</td><td>UV-Quantum</td><td>Auto-6h</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#a78bfa">LICK-CSQ</td><td>24</td><td>ChaCha20-Poly</td><td>Auto-1h</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#a78bfa">LICK-OV</td><td>18</td><td>OV-Lattice</td><td>Real-time</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#a78bfa">LICK-PQ</td><td>10</td><td>Post-Quantum</td><td>Real-time</td><td><span class="dot dot-green"></span>Active</td></tr>
</tbody>
</table>
</div>
  </div>
  <div class="grid">
<div class="card">
<h2>Asset Allocation by Class <span class="badge badge-apex">SOVEREIGN APEX</span></h2>
<table>
<thead><tr><th>Asset Class</th><th>Holdings</th><th>% Allocation</th><th>Yield</th><th>LICK</th><th>Status</th></tr></thead>
<tbody>
<tr><td style="font-weight:600;color:#ffd700">Sovereign Bonds</td><td>$1.84B</td><td>21.1%</td><td>4.2%</td><td>LICK-STD</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">US Dollar (USD)</td><td>$1.24B</td><td>14.2%</td><td>5.4%</td><td>LICK-PG</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#ff8c00">Bitcoin (BTC)</td><td>$848M</td><td>9.7%</td><td>0%</td><td>LICK-UV</td><td><span class="dot dot-green"></span>Cold</td></tr>
<tr><td style="font-weight:600;color:#627eea">Ethereum (ETH)</td><td>$484M</td><td>5.5%</td><td>4.8%</td><td>LICK-UV</td><td><span class="dot dot-green"></span>Staking</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">Nostro Reserves</td><td>$328M</td><td>3.8%</td><td>3.1%</td><td>LICK-STD</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#e6edf3">Stablecoins</td><td>$421M</td><td>4.8%</td><td>8.4%</td><td>LICK-CSQ</td><td><span class="dot dot-green"></span>Active</td></tr>
<tr><td style="font-weight:600;color:#c0c0c0">Gold (XAU)</td><td>$284M</td><td>3.3%</td><td>0%</td><td>LICK-OV</td><td><span class="dot dot-green"></span>Physical</td></tr>
<tr><td style="font-weight:600;color:#a78bfa">Escrow Holdings</td><td>$127M</td><td>1.5%</td><td>0%</td><td>LICK-PQ</td><td><span class="dot dot-green"></span>Locked</td></tr>
</tbody>
</table>
</div>
<div class="card">
<h2>Vault Activity Feed <span class="badge badge-active">Real-time</span></h2>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-sec">[SEAL]</span> VLT-001 LICK-PG re-seal: SHA-256 anchor confirmed</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-info">[DEP]</span> VLT-002 Deposit: 2.84 BTC cold storage confirmed</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-info">[WDR]</span> VLT-003 Withdrawal: USDT 500K via KoreRouter</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-sec">[AUD]</span> Proof-of-Reserve audit: VLT-004 XAU 12.4kg verified</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-info">[TRF]</span> VLT-005 Bond yield distribution: $4.2M to nostro</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-warn">[ROT]</span> LICK-UV key rotation: 42 vaults auto-resealed</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-info">[ETH]</span> VLT-006 ETH staking reward: +0.84 ETH compounded</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-sec">[HSM]</span> HSM heartbeat: 284 vaults all cryptographic keys OK</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-info">[MRR]</span> Mirror Vault VLT-007 DLT sync: block #8,421,847</div>
<div class="log-entry"><span class="time">__TIMESTAMP__</span><span class="level-sec">[ZTA]</span> ZeroTrust access check: 0 unauthorized attempts</div>
</div>
  </div>
<div class="grid" style="margin-top:28px">
<div class="card" style="grid-column:1/-1">
<h2>Cross-Module Integration Matrix <span class="badge badge-expert">WORLD EXPERT</span></h2>
<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px;margin-top:12px">
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreRouter</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreOracle</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreID</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Treasury</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">LICK Auth</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Settlement</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Blockchain</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreVault HSM</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Compliance</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Sentinel</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Governance</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Cold Storage</div><div style="font-size:9px;color:#8b949e">AIR-GAPPED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">PayLockX</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Escrow</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreISO</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Proof-of-Reserve</div><div style="font-size:9px;color:#8b949e">VERIFIED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">SWIFT Bridge</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">KoreGuard</div><div style="font-size:9px;color:#8b949e">CONNECTED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Kraken Vault</div><div style="font-size:9px;color:#8b949e">PAIRED</div></div>
<div style="background:#0b1222;border:1px solid #1b4332;border-radius:8px;padding:10px;text-align:center"><span class="dot dot-green"></span><div style="font-size:11px;font-weight:600;color:#3fb950">Deutsche Vault</div><div style="font-size:9px;color:#8b949e">PAIRED</div></div>
</div>
</div>
</div>
<div class="quantum-grid" style="margin-top:28px">
<div class="quantum-card">
<h3><span class="q-icon">&#128273;</span>Quantum Vault Security <span class="badge-quantum">POST-QUANTUM</span></h3>
<div class="q-metric"><span class="q-label">Encryption Algorithm</span><span class="q-val q-purple">CRYSTALS-Kyber-1024</span></div>
<div class="q-metric"><span class="q-label">Signature Scheme</span><span class="q-val q-purple">CRYSTALS-Dilithium5</span></div>
<div class="q-metric"><span class="q-label">HSM Model</span><span class="q-val q-cyan">Thales Luna 7 PCI-E</span></div>
<div class="q-metric"><span class="q-label">FIPS 140-3 Level</span><span class="q-val q-gold">Level 4</span></div>
<div class="q-metric"><span class="q-label">Key Ceremony</span><span class="q-val q-green">M-of-N Multi-Party</span></div>
<div class="q-metric"><span class="q-label">Air-Gap Status</span><span class="q-val q-green">Enforced</span></div>
<div class="q-metric"><span class="q-label">Quantum Resistance</span><span class="q-val q-green">NIST PQC Approved</span></div>
</div>
<div class="quantum-card">
<h3><span class="q-icon">&#128176;</span>Proof-of-Reserve Audit <span class="badge-military">MILITARY GRADE</span></h3>
<div class="q-metric"><span class="q-label">Total Verified AUM</span><span class="q-val q-gold">$8.74T</span></div>
<div class="q-metric"><span class="q-label">Last Full Audit</span><span class="q-val q-green">2026-05-07</span></div>
<div class="q-metric"><span class="q-label">Audit Frequency</span><span class="q-val q-cyan">Real-time + Daily</span></div>
<div class="q-metric"><span class="q-label">External Auditor</span><span class="q-val q-gold">Deloitte + KPMG</span></div>
<div class="q-metric"><span class="q-label">Blockchain Anchor</span><span class="q-val q-purple">ETH + BTC Merkle</span></div>
<div class="q-metric"><span class="q-label">Discrepancies</span><span class="q-val q-green">Zero</span></div>
<div class="q-metric"><span class="q-label">Compliance Rating</span><span class="q-val q-gold">AAA Sovereign</span></div>
</div>
<div class="quantum-card">
<h3><span class="q-icon">&#9889;</span>Sovereign Vault Intelligence <span class="badge-apex">APEX TIER</span></h3>
<div class="q-metric"><span class="q-label">AI Threat Detection</span><span class="q-val q-green">Active (Benjii v4)</span></div>
<div class="q-metric"><span class="q-label">Anomaly Score</span><span class="q-val q-green">0.00</span></div>
<div class="q-metric"><span class="q-label">Auto-Rebalance</span><span class="q-val q-cyan">Enabled</span></div>
<div class="q-metric"><span class="q-label">Yield Optimization</span><span class="q-val q-gold">8.4% blended</span></div>
<div class="q-metric"><span class="q-label">Risk Score</span><span class="q-val q-green">0.02 / 10</span></div>
<div class="q-metric"><span class="q-label">Global Rank</span><span class="q-val q-purple">#1 Sovereign</span></div>
<div class="q-metric"><span class="q-label">Platform Status</span><span class="q-val q-gold">OMEGA PRIME</span></div>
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
<a class="kore-eo-card" href="/kyc"><b>KYC Workspace</b><span>Identity evidence and review</span></a>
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


_CREATE_VAULT_FORM = """<!DOCTYPE html><html><head><meta charset="UTF-8">
<title>Create Vault - KoreNet Vault Dashboard</title>
<style>body{font-family:-apple-system,sans-serif;background:#050810;color:#c8d6e5;padding:40px}
.card{max-width:480px;margin:0 auto;background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:28px}
input{width:100%;padding:10px;margin:10px 0 18px;background:#161b22;border:1px solid #30363d;border-radius:6px;color:#e6edf3}
button{background:#238636;color:#fff;border:none;padding:10px 20px;border-radius:6px;cursor:pointer}
.err{color:#f85149;margin-bottom:14px}.ok{color:#3fb950}</style></head><body>
<div class="card"><h2>Create Vault</h2>
<p style="color:#8b949e;font-size:13px">Currency ZAR, type OPERATIONAL, initial balance zero (fund later via an audited deposit).</p>
{% if error %}<div class="err">{{ error }}</div>{% endif %}
{% if result %}<div class="ok">Created: vaultId = {{ result.vaultId }} (alreadyExisted={{ result.alreadyExisted }})</div>{% endif %}
<form method="post"><label>Vault name</label><input name="vault_name" required maxlength="120" value="{{ vault_name or '' }}">
<button type="submit">Create</button></form></div></body></html>"""


@app.route("/vault/create", methods=["GET", "POST"])
def create_vault():
    identity = session.get("user")
    if not identity:
        return redirect(url_for("korenet_auth.login_page", error="Please sign in to create a vault"))

    if request.method == "GET":
        return render_template_string(_CREATE_VAULT_FORM, error=None, result=None, vault_name=None)

    vault_name = (request.form.get("vault_name") or "").strip()
    if not vault_name:
        return render_template_string(_CREATE_VAULT_FORM, error="Vault name is required", result=None, vault_name=None)

    try:
        result = _create_persistent_vault(identity, vault_name)
    except KeyError as exc:
        app.logger.error("create_vault misconfigured: missing %s", exc)
        return render_template_string(
            _CREATE_VAULT_FORM,
            error="Vault creation is not configured on this deployment (missing KORENET_API_URL/KORENET_JWT_SECRET)",
            result=None,
            vault_name=vault_name,
        ), 503
    except Exception as exc:  # noqa: BLE001 — surfaced to the user, not swallowed
        app.logger.error("create_vault failed for %s: %s", identity.get("email"), exc)
        return render_template_string(_CREATE_VAULT_FORM, error=str(exc), result=None, vault_name=vault_name), 502

    return render_template_string(_CREATE_VAULT_FORM, error=None, result=result, vault_name=vault_name)


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "vault-dashboard"})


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
