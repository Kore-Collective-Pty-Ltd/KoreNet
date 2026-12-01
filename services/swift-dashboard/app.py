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
from korenet_auth import register_auth  # noqa: E402
import truth_panel  # noqa: E402

app = Flask(__name__)
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="SWIFT Dashboard · swift.korenet.cloud")

# ─────────── UX enhancement layer (fail-safe) ────────────────────────────
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="SWIFT Dashboard")
except Exception:
    pass

# ─────────── Sovereign Observability ─────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="swift-dashboard", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass
# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "swift")
except Exception:  # pragma: no cover
    pass

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

GATEWAYS = [
    {
        "name": "ABSA",
        "swift": "ABSAZAJJ",
        "type": "Per-Bank",
        "msgs_24h": 847,
        "status": "active",
    },
    {
        "name": "FNB",
        "swift": "FIRNZAJJ",
        "type": "Per-Bank",
        "msgs_24h": 1241,
        "status": "active",
    },
    {
        "name": "Standard Bank",
        "swift": "SBZAZAJJ",
        "type": "Per-Bank",
        "msgs_24h": 692,
        "status": "active",
    },
    {
        "name": "Capitec",
        "swift": "CABLZAJJ",
        "type": "Per-Bank",
        "msgs_24h": 423,
        "status": "active",
    },
    {
        "name": "Nedbank",
        "swift": "NEDSZAJJ",
        "type": "Per-Bank",
        "msgs_24h": 518,
        "status": "active",
    },
    {
        "name": "HSBC",
        "swift": "HSBCGB2L",
        "type": "Per-Bank",
        "msgs_24h": 1892,
        "status": "active",
    },
    {
        "name": "Barclays",
        "swift": "BARCGB22",
        "type": "Per-Bank",
        "msgs_24h": 1124,
        "status": "active",
    },
    {
        "name": "Citibank",
        "swift": "CITIUS33",
        "type": "Per-Bank",
        "msgs_24h": 2341,
        "status": "active",
    },
    {
        "name": "Bank of America",
        "swift": "BOFAUS3N",
        "type": "Per-Bank",
        "msgs_24h": 1847,
        "status": "active",
    },
    {
        "name": "QNB",
        "swift": "QNBAQAQA",
        "type": "Per-Bank",
        "msgs_24h": 312,
        "status": "active",
    },
    {
        "name": "Lloyds",
        "swift": "LOYDGB2L",
        "type": "Per-Bank",
        "msgs_24h": 891,
        "status": "active",
    },
    {
        "name": "ABN AMRO",
        "swift": "ABNANL2A",
        "type": "Per-Bank",
        "msgs_24h": 647,
        "status": "active",
    },
]

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreSwiftNet - SWIFT Network Dashboard</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:#3b82f6;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#3b82f6,#2563eb);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#8b949e;display:flex;gap:20px;align-items:center}
.topbar .meta .env{color:#3fb950;font-weight:600}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0d1117;border-right:1px solid #21262d;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#8b949e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#161b22;color:#3b82f6;border-right:3px solid #3b82f6}
.sidebar .section{font-size:10px;color:#484f58;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:28px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.stat-card .label{font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px}
.stat-card .value{font-size:28px;font-weight:700;color:#e6edf3}
.stat-card .value.green{color:#3fb950}
.stat-card .value.blue{color:#3b82f6}
.stat-card .sub{font-size:11px;color:#8b949e;margin-top:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:20px;margin-bottom:28px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:20px}
.card h2{font-size:15px;color:#3b82f6;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center}
.card h2 .badge{font-size:10px;padding:3px 10px;border-radius:12px;font-weight:600}
.badge-active{background:#1b4332;color:#3fb950}
.badge-expert{background:#0a1a2a;color:#667eea;border:1px solid #1a3a5a}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:8px 10px;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #21262d}
td{padding:8px 10px;font-size:13px;border-bottom:1px solid #161b22}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}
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
    <span class="tier">SWIFTNET</span><span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea);margin-left:6px">WORLD EXPERT MILITARY QUANTUM APEX GLOBAL</span>
  </div>
  <div class="meta">
    <span>Mode: <span class="env">{{ blockchain_mode }}</span></span>
    <span>{{ timestamp }}</span>
  </div>
</div>
<div class="sidebar">
  <div class="section">Overview</div>
  <a href="/" class="active">Dashboard</a>
  <a href="/gateways">SWIFT Gateways</a>
  <a href="/messages">Messages</a>
  <div class="section">ISO 20022</div>
  <a href="/pain001">pain.001 (Payments)</a>
  <a href="/pacs008">pacs.008 (Clearing)</a>
  <a href="/camt053">camt.053 (Statements)</a>
  <a href="/mt103">MT103 (Transfers)</a>
  <div class="section">Operations</div>
  <a href="/routing">Message Routing</a>
  <a href="/uetr">UETR Tracking</a>
  <a href="/iban">IBAN Validation</a>
  <a href="/zerotrust">ZeroTrust</a>
  <div class="section">System</div>
  <a href="/blockchain-bridge">Blockchain Bridge</a>
  <a href="/monitoring">Monitoring</a>
  <a href="/audit">Audit Trail</a>
</div>
<div class="main">

<div style="max-width:960px;margin:0 auto">
  <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
    <h1 style="margin:0;font-size:22px;color:#e6edf3">swift-dashboard — dashboard</h1>
    <span style="display:inline-block;padding:2px 10px;border-radius:10px;font-size:11px;font-weight:700;letter-spacing:.06em;background:rgba(217,119,6,.15);color:#d97706;border:1px solid #d9770655">UNVERIFIED</span>
  </div>
  <div style="background:#141b2d;border:1px solid #2a3550;border-left:4px solid #d97706;
              border-radius:8px;padding:16px 18px;color:#cbd5e1;font-size:13px;line-height:1.6">
    <p style="margin:0 0 8px 0"><strong style="color:#fbbf24">State: unverified
    — blocked: wired telemetry source.</strong></p>
    <p style="margin:0">No wired telemetry source is wired to this view. Nothing on this page asserts live operational state. Any previously displayed metrics, uptime figures, status badges, volumes, or connectivity indicators were static placeholders and have been removed as non-evidential.</p>
  </div>
  <div style="margin-top:18px"><h2 style="font-size:14px;color:#e6edf3">Real endpoints exposed by this service</h2><table style="width:100%;border-collapse:collapse;margin-top:12px"><thead><tr><th style="text-align:left;font-size:11px;color:#6b7280;padding:4px 6px;border-bottom:1px solid #273045">Endpoint</th><th style="text-align:left;font-size:11px;color:#6b7280;padding:4px 6px;border-bottom:1px solid #273045">Description</th></tr></thead><tbody><tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/health</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/health/ready</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr></tbody></table></div>
  <div style="margin-top:18px;font-size:11px;color:#6b7280">
    Service: swift-dashboard · Rendered 2026-11-22 17:37:30 UTC
  </div>
</div>
</div>
</body>
</html>"""


@app.route("/")
def dashboard():
    return render_template_string(
        TEMPLATE,
        gateways=GATEWAYS,
        gateway_count=len(GATEWAYS),
        blockchain_mode=BLOCKCHAIN_MODE,
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        quantum_block=847291,
    )


HUB_LABEL = "SWIFT HUB"
SIDEBAR_LINKS = [
    (
        "SWIFT",
        [
            ("Dashboard", "/"),
            ("Gateways", "/gateways"),
            ("Messages", "/messages"),
            ("Transfers", "/transfers"),
            ("Tracking", "/tracking"),
        ],
    ),
    (
        "Standards",
        [
            ("pain.001", "/pain001"),
            ("pacs.008", "/pacs008"),
            ("camt.053", "/camt053"),
            ("MT103", "/mt103"),
            ("MT Msgs", "/mt-messages"),
            ("MX Msgs", "/mx-messages"),
        ],
    ),
    (
        "Operations",
        [
            ("Routing", "/routing"),
            ("UETR", "/uetr"),
            ("IBAN", "/iban"),
            ("gpi", "/gpi"),
            ("Partners", "/partners"),
        ],
    ),
    (
        "Security",
        [
            ("Zero Trust", "/zerotrust"),
            ("Blockchain Bridge", "/blockchain-bridge"),
            ("Sanctions", "/sanctions"),
        ],
    ),
    (
        "System",
        [
            ("Monitoring", "/monitoring"),
            ("Config", "/configuration"),
            ("Compliance", "/compliance"),
            ("Audit", "/audit"),
            ("Reports", "/reports"),
        ],
    ),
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
.topbar .brand{display:flex;align-items:center;gap:14px}.topbar .brand h1{font-size:20px;color:#00d4ff;letter-spacing:2px;font-weight:700}
.topbar .brand .tier{background:linear-gradient(135deg,#00d4ff,#00d4ff);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .meta{font-size:12px;color:#5a7a9e;display:flex;gap:20px;align-items:center}.topbar .meta .live{color:#00ff88;font-weight:600;animation:pulse 2s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.5}}
.sidebar{position:fixed;left:0;top:52px;width:220px;height:calc(100vh - 52px);background:#0a1628;border-right:1px solid #1a2a4a;padding:16px 0;overflow-y:auto}
.sidebar a{display:flex;align-items:center;gap:10px;padding:10px 20px;color:#5a7a9e;text-decoration:none;font-size:13px;transition:all .15s}
.sidebar a:hover,.sidebar a.active{background:#0d1f3c;color:#00d4ff;border-right:3px solid #00d4ff}
.sidebar .section{font-size:10px;color:#2a4a6a;text-transform:uppercase;letter-spacing:1.5px;padding:16px 20px 8px;font-weight:600}
.main{margin-left:220px;padding:28px}
.page-header{font-size:22px;font-weight:700;color:#00d4ff;margin-bottom:20px;letter-spacing:1px;display:flex;align-items:center;gap:12px}
.badge{font-size:10px;padding:4px 12px;border-radius:20px;font-weight:700;letter-spacing:1px}.badge-live{background:#0a2a1a;color:#00ff88;border:1px solid #1a4a3a}
.stats-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:24px}
.stat-card{background:#0a1628;border:1px solid #1a2a4a;border-radius:10px;padding:18px}
.stat-card .label{font-size:10px;color:#5a7a9e;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px}
.stat-card .value{font-size:24px;font-weight:700;color:#e6edf3}.stat-card .value.green{color:#00ff88}.stat-card .value.gold{color:#ffd700}.stat-card .value.red{color:#ff4444}.stat-card .value.cyan{color:#00d4ff}.stat-card .value.purple{color:#a78bfa}
.stat-card .sub{font-size:10px;color:#5a7a9e;margin-top:4px}
.card{background:#0a1628;border:1px solid #1a2a4a;border-radius:10px;padding:20px;margin-bottom:20px}.card h2{font-size:14px;color:#00d4ff;margin-bottom:14px;text-transform:uppercase;letter-spacing:1px}
table{width:100%;border-collapse:collapse}th{text-align:left;padding:8px 10px;font-size:10px;color:#5a7a9e;text-transform:uppercase;letter-spacing:.8px;border-bottom:1px solid #1a2a4a}
td{padding:8px 10px;font-size:12px;border-bottom:1px solid #0d1f3c}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}.dot-green{background:#00ff88}.dot-yellow{background:#ffd700}.dot-red{background:#ff4444}.dot-cyan{background:#00d4ff}
@media(max-width:900px){.sidebar{display:none}.main{margin-left:0}}
</style></head><body>
<div class="topbar"><div class="brand"><h1>KORENET</h1><span class="tier">{{hub_label}}</span><span class="tier" style="background:linear-gradient(135deg,#a78bfa,#667eea);margin-left:6px">SOVEREIGN</span></div>
<div class="meta"><span class="live" style="color:#fbbf24">UNVERIFIED</span><span>Mode: {{blockchain_mode}}</span><span>{{timestamp}}</span></div></div>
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
</div></body></html>"""


@app.route("/gateways")
def gateways_page():
    body = truth_panel.unverified_panel('Gateways', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Gateways", "/gateways", body)


@app.route("/messages")
def messages_page():
    body = truth_panel.unverified_panel('Messages', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Messages", "/messages", body)


@app.route("/transfers")
def transfers_page():
    body = truth_panel.unverified_panel('Transfers', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Transfers", "/transfers", body)


@app.route("/tracking")
def tracking_page():
    body = truth_panel.unverified_panel('Tracking', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Tracking", "/tracking", body)


@app.route("/pain001")
def pain001_page():
    body = truth_panel.unverified_panel('Pain001', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Pain001", "/pain001", body)


@app.route("/pacs008")
def pacs008_page():
    body = truth_panel.unverified_panel('Pacs008', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Pacs008", "/pacs008", body)


@app.route("/camt053")
def camt053_page():
    body = truth_panel.unverified_panel('Camt053', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Camt053", "/camt053", body)


@app.route("/mt103")
def mt103_page():
    body = truth_panel.unverified_panel('Mt103', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Mt103", "/mt103", body)


@app.route("/mt-messages")
def mt_messages_page():
    body = truth_panel.unverified_panel('Mt Messages', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Mt Messages", "/mt-messages", body)


@app.route("/mx-messages")
def mx_messages_page():
    body = truth_panel.unverified_panel('Mx Messages', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Mx Messages", "/mx-messages", body)


@app.route("/routing")
def routing_page():
    body = truth_panel.unverified_panel('Routing', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Routing", "/routing", body)


@app.route("/uetr")
def uetr_page():
    # Receiver-side UETR search. UETR is mandatory on every SWIFT transfer
    # and must be findable by any party holding it (sender, receiver,
    # correspondent). This page is the operator-facing entry point onto
    # the banking-portal /api/uetr/<uetr> endpoint.
    body = """
    <div class="page-header">UETR Search <span class="badge badge-live">Live</span></div>
    <div class="stats-row">
      <div class="stat-card"><div class="label">Format</div><div class="value cyan">UUID v4</div><div class="sub">lowercase, hyphenated, 36 chars</div></div>
      <div class="stat-card"><div class="label">Index</div><div class="value gold">gpi Tracker</div><div class="sub">SWIFT Block 3 {121:}</div></div>
      <div class="stat-card"><div class="label">Side</div><div class="value green">Receiver-searchable</div><div class="sub">/api/uetr/&lt;uetr&gt;</div></div>
    </div>
    <div class="card">
      <h2>Search a UETR</h2>
      <p style="color:#8b949e;font-size:13px;padding:8px 0">
        Enter the canonical SWIFT gpi UETR (UUID v4, lowercase, 36 chars with hyphens).
        The search returns settlement record + gpi tracker state + hub-node visibility chain.
      </p>
      <form id="uetr-search-form" style="display:flex;gap:8px;margin:8px 0 16px">
        <input id="uetr-input" type="text" name="uetr" placeholder="e.g. 550e8400-e29b-41d4-a716-446655440000"
               pattern="^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
               style="flex:1;padding:10px 12px;background:#0d1117;color:#c9d1d9;border:1px solid #30363d;border-radius:6px;font-family:monospace"
               required />
        <input id="bic-input" type="text" name="expected_bic" placeholder="Expected beneficiary BIC (optional)"
               maxlength="11"
               style="width:240px;padding:10px 12px;background:#0d1117;color:#c9d1d9;border:1px solid #30363d;border-radius:6px;font-family:monospace" />
        <button type="submit" style="padding:10px 16px;background:#238636;color:#fff;border:none;border-radius:6px;cursor:pointer">Search</button>
      </form>
      <pre id="uetr-result" style="background:#0d1117;color:#c9d1d9;padding:12px;border-radius:6px;border:1px solid #30363d;font-size:12px;max-height:480px;overflow:auto;display:none"></pre>
    </div>
    <script>
      (function(){
        var form = document.getElementById("uetr-search-form");
        var out  = document.getElementById("uetr-result");
        form.addEventListener("submit", function(e){
          e.preventDefault();
          var u = document.getElementById("uetr-input").value.trim().toLowerCase();
          var b = document.getElementById("bic-input").value.trim().toUpperCase();
          out.style.display = "block";
          out.textContent = "Searching " + u + (b ? " for BIC " + b : "") + " ...";
          var qs = b ? ("?expected_bic=" + encodeURIComponent(b)) : "";
          fetch("/banking-portal/api/uetr/" + encodeURIComponent(u) + qs, {
            headers: {"Accept": "application/json"}
          }).then(function(r){ return r.json(); })
            .then(function(d){ out.textContent = JSON.stringify(d, null, 2); })
            .catch(function(err){ out.textContent = "Error: " + err; });
        });
      })();
    </script>"""
    return _page("UETR Search", "/uetr", body)


@app.route("/iban")
def iban_page():
    body = truth_panel.unverified_panel('Iban', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Iban", "/iban", body)


@app.route("/gpi")
def gpi_page():
    body = truth_panel.unverified_panel('Gpi', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Gpi", "/gpi", body)


@app.route("/partners")
def partners_page():
    body = truth_panel.unverified_panel('Partners', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Partners", "/partners", body)


@app.route("/zerotrust")
def zerotrust_page():
    body = truth_panel.unverified_panel('Zerotrust', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Zerotrust", "/zerotrust", body)


@app.route("/blockchain-bridge")
def blockchain_bridge_page():
    body = truth_panel.unverified_panel('Blockchain Bridge', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Blockchain Bridge", "/blockchain-bridge", body)


@app.route("/sanctions")
def sanctions_page():
    body = truth_panel.unverified_panel('Sanctions', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Sanctions", "/sanctions", body)


@app.route("/monitoring")
def monitoring_page():
    body = truth_panel.unverified_panel('Monitoring', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Monitoring", "/monitoring", body)


@app.route("/configuration")
def configuration_page():
    body = truth_panel.unverified_panel('Configuration', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Configuration", "/configuration", body)


@app.route("/compliance")
def compliance_page():
    body = truth_panel.unverified_panel('Compliance', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Compliance", "/compliance", body)


@app.route("/audit")
def audit_page():
    body = truth_panel.unverified_panel('Audit', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Audit", "/audit", body)


@app.route("/reports")
def reports_page():
    body = truth_panel.unverified_panel('Reports', service='swift-dashboard', dependency='module telemetry source (no upstream API wired)')
    return _page("Reports", "/reports", body)


@app.route("/health")
def health():
    return jsonify(truth_panel.process_health('swift-dashboard'))


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": 'swift-dashboard', "scope": "process_only", "checks": {}, "blocked": None})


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
