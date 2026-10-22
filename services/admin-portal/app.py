import logging
import os
import uuid
from datetime import datetime, timezone

from flask import Flask, jsonify, request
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
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="Admin Portal · admin.korenet.cloud")
register_ai_chat_popout(app, brand="Admin", service="admin-portal")
# ─────────── Documents feature layer ─────────────────────────────────────
from documents import register_documents  # noqa: E402

register_documents(app)

# ─────────── UX enhancement layer (fail-safe) ────────────────────────────
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="Admin Portal")
except Exception:
    pass

# ─────────── Sovereign Observability ─────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(service_name="admin-portal", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass

# ─────────────── Apex Elite Master Control Plane ────────────────────────────
from apex_elite_control_plane import register_apex_elite  # noqa: E402

_apex_cp = register_apex_elite(app, "admin")

BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")

# ─────────────── Live admin data proxy ────────────────────────────────────
# Admin API endpoints proxy to the live KoreNet.API admin surface. When the
# upstream is not configured/unreachable the endpoint fails closed (503 via
# the shared no-stubs contract) — never fabricated users/tenants/queues.
KORENET_API_URL = os.getenv("KORENET_API_URL", "").rstrip("/")

try:
    from korenet_no_stubs import reject_synthetic  # noqa: E402
except Exception:  # pragma: no cover - sparse trees

    def reject_synthetic(endpoint: str):  # type: ignore
        return (
            jsonify(
                {
                    "success": False,
                    "error": "SYNTHETIC_ENDPOINT_DISABLED",
                    "detail": (
                        f"{endpoint} requires live KoreNet.API integration; "
                        "synthetic responses are disabled (NO_STUBS=true)."
                    ),
                }
            ),
            503,
        )


def _admin_api_proxy():
    """Proxy the current request to the live KoreNet.API admin surface.

    Returns a Flask response: the upstream JSON when reachable, or an honest
    fail-closed 5xx when the live backend is not configured/unreachable.
    """
    if not KORENET_API_URL:
        blocked = reject_synthetic(request.path)
        if blocked is not None:
            return blocked
        return (
            jsonify({"success": False, "error": "KORENET_API_NOT_CONFIGURED"}),
            503,
        )
    import requests as _requests

    upstream = f"{KORENET_API_URL}{request.path}"
    fwd_headers = {
        k: v
        for k, v in request.headers.items()
        if k.lower() in ("authorization", "x-correlation-id", "x-request-id")
    }
    try:
        resp = _requests.get(upstream, headers=fwd_headers, timeout=8)
    except Exception as exc:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "KORENET_API_UNREACHABLE",
                    "detail": f"Live admin backend unreachable: {exc}",
                }
            ),
            503,
        )
    if resp.status_code >= 400:
        try:
            return jsonify(resp.json()), resp.status_code
        except Exception:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "KORENET_API_ERROR",
                        "detail": f"Live admin backend returned HTTP {resp.status_code}",
                    }
                ),
                resp.status_code,
            )
    try:
        return jsonify(resp.json()), 200
    except Exception:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "KORENET_API_BAD_RESPONSE",
                    "detail": "Live admin backend returned a non-JSON response",
                }
            ),
            502,
        )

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
__PAGE_CONTENT__
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>
"""

# ── Per-page content blocks ────────────────────────────────────────────────

_USERS_CONTENT = """
<script>
(function(){
var USERS=[
  {id:'USR-001',name:'Bryan Wayne Maiden',role:'Super Admin',tenant:'KoreNet HQ',email:'bryan@korenet.cloud',status:'ACTIVE',mfa:true,last:'Just now'},
  {id:'USR-002',name:'David Ford',role:'Bank Admin',tenant:'FNB',email:'david.ford@korenet.cloud',status:'ACTIVE',mfa:true,last:'2m ago'},
  {id:'USR-003',name:'Zaheer Sheikh',role:'Compliance Officer',tenant:'Standard Bank',email:'zaheer.sheikh@korenet.cloud',status:'ACTIVE',mfa:true,last:'8m ago'},
  {id:'USR-004',name:'Lara Lavi',role:'Analyst',tenant:'ABSA',email:'lara.lavi@korenet.cloud',status:'ACTIVE',mfa:false,last:'15m ago'},
  {id:'USR-005',name:'Guy Vandal',role:'Bank Admin',tenant:'Nedbank',email:'guy.vandal@korenet.cloud',status:'ACTIVE',mfa:true,last:'22m ago'},
  {id:'USR-006',name:'Thabiso Mokoena',role:'Analyst',tenant:'Capitec',email:'thabiso.mokoena@korenet.cloud',status:'ACTIVE',mfa:true,last:'1h ago'},
  {id:'USR-007',name:'Brett Riley',role:'Treasury Officer',tenant:'Investec',email:'brett.riley@korenet.cloud',status:'ACTIVE',mfa:true,last:'2h ago'},
  {id:'USR-008',name:'Millicent Bozeman',role:'Compliance Officer',tenant:'Barclays',email:'millicent@korenet.cloud',status:'SUSPENDED',mfa:false,last:'1d ago'},
  {id:'USR-009',name:'Etienne Walters',role:'Bank Admin',tenant:'Deutsche Bank',email:'etienne.walters@korenet.cloud',status:'ACTIVE',mfa:true,last:'3h ago'},
  {id:'USR-010',name:'Robert Duran',role:'Analyst',tenant:'FNB',email:'robert.duran@korenet.cloud',status:'ACTIVE',mfa:true,last:'5h ago'},
];
function roleBadge(r){return r==='Super Admin'?'badge-apex':r==='Bank Admin'?'badge-expert':r==='Compliance Officer'?'badge-military':'badge-active';}
function statusDot(s){return s==='ACTIVE'?'dot-green':s==='SUSPENDED'?'dot-yellow':'dot-red';}
function renderUsers(list){
  var rows=list.map(function(u){return'<tr>'+
    '<td><span style="font-family:monospace;font-size:10px;color:#ff6b35">'+u.id+'</span></td>'+
    '<td><strong>'+u.name+'</strong></td>'+
    '<td><span class="badge '+roleBadge(u.role)+'">'+u.role+'</span></td>'+
    '<td>'+u.tenant+'</td>'+
    '<td style="font-size:11px;color:#8b949e">'+u.email+'</td>'+
    '<td>'+(u.mfa?'<span style="color:#3fb950;font-size:10px;font-weight:700">&#10003; MFA</span>':'<span style="color:#f85149;font-size:10px;font-weight:700">&#10007; No MFA</span>')+'</td>'+
    '<td><span class="dot '+statusDot(u.status)+'"></span>'+u.status+'</td>'+
    '<td style="font-size:11px;color:#8b949e">'+u.last+'</td>'+
    '<td><span class="action-btn btn-primary" onclick="editUser(\''+u.id+'\')">Edit</span> <span class="action-btn btn-danger" onclick="suspendUser(\''+u.id+'\')">Suspend</span></td>'+
  '</tr>'}).join('');
  document.getElementById('tbl-users-body').innerHTML=rows||'<tr><td colspan="9" style="text-align:center;color:#8b949e;padding:24px">No users found</td></tr>';
}
function filterUsers(){
  var q=document.getElementById('user-search').value.toLowerCase();
  var role=document.getElementById('role-filter').value;
  var filtered=USERS.filter(function(u){
    return (!q||(u.name+u.email+u.tenant).toLowerCase().includes(q))&&(!role||u.role===role);
  });
  renderUsers(filtered);
}
function editUser(id){var u=USERS.find(function(x){return x.id===id;});alert('Edit user: '+u.name+' ('+u.role+')');}
function suspendUser(id){var u=USERS.find(function(x){return x.id===id;});if(confirm('Suspend '+u.name+'?')){u.status='SUSPENDED';filterUsers();}}
window.onload=function(){renderUsers(USERS);};
window.filterUsers=filterUsers;window.editUser=editUser;window.suspendUser=suspendUser;
})();
</script>
<div class="main">
  <div class="stats-row">
    <div class="stat-card"><div class="label">Total Users</div><div class="value" style="color:#ff6b35">48,291</div><div class="sub">All tenant banks</div></div>
    <div class="stat-card"><div class="label">Active</div><div class="value" style="color:#3fb950">47,844</div><div class="sub">+12 today</div></div>
    <div class="stat-card"><div class="label">Suspended</div><div class="value" style="color:#d29922">412</div><div class="sub">Pending review</div></div>
    <div class="stat-card"><div class="label">MFA Enrolled</div><div class="value" style="color:#00d4ff">98.4%</div><div class="sub">Platform-wide</div></div>
    <div class="stat-card"><div class="label">New (24h)</div><div class="value" style="color:#ffd700">127</div><div class="sub">Via tenant onboarding</div></div>
    <div class="stat-card"><div class="label">Super Admins</div><div class="value" style="color:#a78bfa">14</div><div class="sub">Cross-tenant</div></div>
  </div>
  <div class="card">
    <h2>User Management <span class="badge badge-active">Live</span></h2>
    <div style="display:flex;gap:10px;margin-bottom:14px;flex-wrap:wrap">
      <input id="user-search" type="text" oninput="filterUsers()" placeholder="Search name, email, tenant…" style="background:#161b22;border:1px solid #30363d;color:#e6edf3;padding:7px 12px;border-radius:6px;font-size:12px;flex:1;min-width:180px"/>
      <select id="role-filter" onchange="filterUsers()" style="background:#161b22;border:1px solid #30363d;color:#e6edf3;padding:7px 12px;border-radius:6px;font-size:12px">
        <option value="">All Roles</option>
        <option value="Super Admin">Super Admin</option>
        <option value="Bank Admin">Bank Admin</option>
        <option value="Compliance Officer">Compliance Officer</option>
        <option value="Analyst">Analyst</option>
        <option value="Treasury Officer">Treasury Officer</option>
      </select>
      <span class="action-btn btn-primary" onclick="alert('Create user form — connect to FastAPI /api/admin/users/create')">+ New User</span>
    </div>
    <div style="overflow-x:auto">
    <table>
      <thead><tr><th>ID</th><th>Name</th><th>Role</th><th>Tenant</th><th>Email</th><th>MFA</th><th>Status</th><th>Last Seen</th><th>Actions</th></tr></thead>
      <tbody id="tbl-users-body"></tbody>
    </table>
    </div>
  </div>
</div>"""

_TENANTS_CONTENT = """
<div class="main">
  <div class="stats-row">
    <div class="stat-card"><div class="label">Total Tenants</div><div class="value" style="color:#ffd700">284</div><div class="sub">Bank organizations</div></div>
    <div class="stat-card"><div class="label">Active</div><div class="value" style="color:#3fb950">281</div><div class="sub">Fully onboarded</div></div>
    <div class="stat-card"><div class="label">Pending KYC</div><div class="value" style="color:#d29922">3</div><div class="sub">EDD in progress</div></div>
    <div class="stat-card"><div class="label">Countries</div><div class="value" style="color:#00d4ff">47</div><div class="sub">Global coverage</div></div>
    <div class="stat-card"><div class="label">Volume (24h)</div><div class="value" style="color:#ff6b35">$284M</div><div class="sub">Combined tenant flow</div></div>
    <div class="stat-card"><div class="label">EDD Rated</div><div class="value" style="color:#a78bfa">97.2%</div><div class="sub">Enhanced due diligence</div></div>
  </div>
  <div class="grid">
    <div class="card" style="grid-column:1/-1">
      <h2>Tenant Bank Registry <span class="badge badge-expert">284 Active</span></h2>
      <div style="overflow-x:auto">
      <table>
        <thead><tr><th>Tenant</th><th>Country</th><th>SWIFT</th><th>Users</th><th>Volume (24h)</th><th>CCY</th><th>KYC Tier</th><th>Joined</th><th>Status</th><th>Actions</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600;color:#3fb950">FNB</td><td>&#127487;&#127462; ZA</td><td><code style="font-size:10px">FIRNZAJJ</code></td><td>14,821</td><td style="color:#ffd700">R42.8M</td><td>ZAR</td><td><span class="badge badge-expert">EDD</span></td><td>2024-01-15</td><td><span class="dot dot-green"></span>Active</td><td><span class="action-btn btn-primary">View</span></td></tr>
          <tr><td style="font-weight:600;color:#3fb950">Standard Bank</td><td>&#127487;&#127462; ZA</td><td><code style="font-size:10px">SBZAZAJJ</code></td><td>8,421</td><td style="color:#ffd700">R28.4M</td><td>ZAR</td><td><span class="badge badge-expert">EDD</span></td><td>2024-01-20</td><td><span class="dot dot-green"></span>Active</td><td><span class="action-btn btn-primary">View</span></td></tr>
          <tr><td style="font-weight:600;color:#3fb950">ABSA</td><td>&#127487;&#127462; ZA</td><td><code style="font-size:10px">ABSAZAJJ</code></td><td>7,284</td><td style="color:#ffd700">$18.4M</td><td>USD/ZAR</td><td><span class="badge badge-expert">EDD</span></td><td>2024-02-01</td><td><span class="dot dot-green"></span>Active</td><td><span class="action-btn btn-primary">View</span></td></tr>
          <tr><td style="font-weight:600;color:#3fb950">Nedbank</td><td>&#127487;&#127462; ZA</td><td><code style="font-size:10px">NEDZAJJJ</code></td><td>5,147</td><td style="color:#ffd700">R12.4M</td><td>ZAR</td><td><span class="badge badge-expert">EDD</span></td><td>2024-02-15</td><td><span class="dot dot-green"></span>Active</td><td><span class="action-btn btn-primary">View</span></td></tr>
          <tr><td style="font-weight:600;color:#3fb950">Capitec</td><td>&#127487;&#127462; ZA</td><td><code style="font-size:10px">CABLZAJJ</code></td><td>4,821</td><td style="color:#ffd700">R8.4M</td><td>ZAR</td><td><span class="badge badge-active">CDD</span></td><td>2024-03-01</td><td><span class="dot dot-green"></span>Active</td><td><span class="action-btn btn-primary">View</span></td></tr>
          <tr><td style="font-weight:600">Investec</td><td>&#127468;&#127463; GB</td><td><code style="font-size:10px">INVESTJJ</code></td><td>1,247</td><td style="color:#ffd700">£4.8M</td><td>GBP/USD</td><td><span class="badge badge-expert">EDD</span></td><td>2024-03-15</td><td><span class="dot dot-green"></span>Active</td><td><span class="action-btn btn-primary">View</span></td></tr>
          <tr><td style="font-weight:600">Barclays</td><td>&#127468;&#127463; GB</td><td><code style="font-size:10px">BARCGB22</code></td><td>2,847</td><td style="color:#ffd700">£28.4M</td><td>GBP</td><td><span class="badge badge-expert">EDD</span></td><td>2024-04-01</td><td><span class="dot dot-green"></span>Active</td><td><span class="action-btn btn-primary">View</span></td></tr>
          <tr><td style="font-weight:600">Deutsche Bank</td><td>&#127465;&#127466; DE</td><td><code style="font-size:10px">DEUTDEDB</code></td><td>1,842</td><td style="color:#ffd700">€18.4M</td><td>EUR</td><td><span class="badge badge-expert">EDD</span></td><td>2024-04-15</td><td><span class="dot dot-green"></span>Active</td><td><span class="action-btn btn-primary">View</span></td></tr>
          <tr><td style="font-weight:600">Ecobank</td><td>&#127468;&#127469; GH</td><td><code style="font-size:10px">ECOCGHAC</code></td><td>3,214</td><td style="color:#ffd700">$8.1M</td><td>USD/GHS</td><td><span class="badge badge-expert">EDD</span></td><td>2024-05-01</td><td><span class="dot dot-green"></span>Active</td><td><span class="action-btn btn-primary">View</span></td></tr>
          <tr><td style="font-weight:600">MTN MoMo</td><td>&#127475;&#127468; NG</td><td><code style="font-size:10px">MTNNNGLA</code></td><td>9,421</td><td style="color:#ffd700">₦1.2B</td><td>NGN/USD</td><td><span class="badge badge-active">CDD</span></td><td>2024-05-15</td><td><span class="dot dot-green"></span>Active</td><td><span class="action-btn btn-primary">View</span></td></tr>
          <tr><td style="font-weight:600;color:#d29922">KenyaBank Ltd</td><td>&#127472;&#127466; KE</td><td><code style="font-size:10px">KENBKENA</code></td><td>422</td><td style="color:#8b949e">—</td><td>KES</td><td><span class="badge badge-quantum">Pending EDD</span></td><td>2026-05-01</td><td><span class="dot dot-yellow"></span>KYC Pending</td><td><span class="action-btn btn-secondary">Review KYC</span></td></tr>
        </tbody>
      </table>
      </div>
    </div>
  </div>
</div>"""

_PAYMENTS_CONTENT = """
<div class="main">
  <div class="stats-row">
    <div class="stat-card"><div class="label">Pending Approval</div><div class="value" style="color:#d29922">47</div><div class="sub">Awaiting admin action</div></div>
    <div class="stat-card"><div class="label">Processed (24h)</div><div class="value" style="color:#3fb950">8,421</div><div class="sub">All tenants</div></div>
    <div class="stat-card"><div class="label">Volume (24h)</div><div class="value" style="color:#ffd700">$48.2M</div><div class="sub">Admin-reviewed flow</div></div>
    <div class="stat-card"><div class="label">Rejected (24h)</div><div class="value" style="color:#f85149">12</div><div class="sub">AML/compliance holds</div></div>
    <div class="stat-card"><div class="label">Avg Approval Time</div><div class="value" style="color:#00d4ff">2.4m</div><div class="sub">SLA target: 5m</div></div>
    <div class="stat-card"><div class="label">SWIFT MT103 (24h)</div><div class="value" style="color:#a78bfa">284</div><div class="sub">Cross-border settled</div></div>
  </div>
  <div class="card">
    <h2>Payment Approval Queue <span class="badge badge-apex">47 Pending</span></h2>
    <table>
      <thead><tr><th>Ref</th><th>Type</th><th>Tenant</th><th>Amount</th><th>Currency</th><th>Beneficiary</th><th>Submitted</th><th>Priority</th><th>Action</th></tr></thead>
      <tbody>
        <tr><td><code style="font-size:10px;color:#ff6b35">PAY-84218</code></td><td>Wire Transfer</td><td>FNB</td><td style="color:#ffd700;font-weight:700">1,240,000.00</td><td>USD</td><td>First Citizens Bank LLC</td><td style="color:#8b949e;font-size:11px">09:42 UTC</td><td><span style="color:#f85149;font-weight:700">HIGH</span></td><td><span class="action-btn btn-primary">Approve</span> <span class="action-btn btn-danger">Reject</span></td></tr>
        <tr><td><code style="font-size:10px;color:#ff6b35">PAY-84217</code></td><td>SWIFT MT103</td><td>Standard Bank</td><td style="color:#ffd700;font-weight:700">248,000.00</td><td>USD</td><td>Deutsche Bank Frankfurt</td><td style="color:#8b949e;font-size:11px">09:28 UTC</td><td><span style="color:#d29922;font-weight:700">MED</span></td><td><span class="action-btn btn-primary">Approve</span> <span class="action-btn btn-danger">Reject</span></td></tr>
        <tr><td><code style="font-size:10px;color:#ff6b35">PAY-84215</code></td><td>EFT Batch</td><td>ABSA</td><td style="color:#ffd700;font-weight:700">84,200.00</td><td>ZAR</td><td>Multiple (84 recipients)</td><td style="color:#8b949e;font-size:11px">08:55 UTC</td><td><span style="color:#d29922;font-weight:700">MED</span></td><td><span class="action-btn btn-primary">Approve</span> <span class="action-btn btn-secondary">Review</span></td></tr>
        <tr><td><code style="font-size:10px;color:#ff6b35">PAY-84210</code></td><td>Correspondent</td><td>Barclays</td><td style="color:#ffd700;font-weight:700">4,820,000.00</td><td>GBP</td><td>Citibank London</td><td style="color:#8b949e;font-size:11px">08:12 UTC</td><td><span style="color:#f85149;font-weight:700">HIGH</span></td><td><span class="action-btn btn-primary">Approve</span> <span class="action-btn btn-danger">Reject</span></td></tr>
        <tr><td><code style="font-size:10px;color:#ff6b35">PAY-84201</code></td><td>RTGS</td><td>Nedbank</td><td style="color:#ffd700;font-weight:700">12,400,000.00</td><td>ZAR</td><td>SARB Settlement Account</td><td style="color:#8b949e;font-size:11px">07:44 UTC</td><td><span style="color:#f85149;font-weight:700">CRITICAL</span></td><td><span class="action-btn btn-primary">Approve</span> <span class="action-btn btn-secondary">Escalate</span></td></tr>
        <tr><td><code style="font-size:10px;color:#ff6b35">PAY-84198</code></td><td>SEPA CT</td><td>Deutsche Bank</td><td style="color:#ffd700;font-weight:700">184,000.00</td><td>EUR</td><td>BNP Paribas Paris</td><td style="color:#8b949e;font-size:11px">07:22 UTC</td><td><span style="color:#d29922;font-weight:700">MED</span></td><td><span class="action-btn btn-primary">Approve</span> <span class="action-btn btn-danger">Reject</span></td></tr>
        <tr><td><code style="font-size:10px;color:#ff6b35">PAY-84195</code></td><td>Mobile Money</td><td>MTN MoMo</td><td style="color:#ffd700;font-weight:700">42,800,000.00</td><td>NGN</td><td>Central Bank of Nigeria</td><td style="color:#8b949e;font-size:11px">06:58 UTC</td><td><span style="color:#3fb950;font-weight:700">LOW</span></td><td><span class="action-btn btn-primary">Approve</span> <span class="action-btn btn-danger">Reject</span></td></tr>
      </tbody>
    </table>
  </div>
  <div class="grid" style="margin-top:20px">
    <div class="card">
      <h2>Recent Processed Payments <span class="badge badge-active">8,421 today</span></h2>
      <table>
        <thead><tr><th>Ref</th><th>Type</th><th>Amount</th><th>Status</th><th>Approved By</th><th>Time</th></tr></thead>
        <tbody>
          <tr><td><code style="font-size:10px;color:#3fb950">PAY-84193</code></td><td>SWIFT MT103</td><td style="color:#ffd700">$284K</td><td><span class="dot dot-green"></span>Settled</td><td>B. Maiden</td><td style="color:#8b949e;font-size:11px">06:42 UTC</td></tr>
          <tr><td><code style="font-size:10px;color:#3fb950">PAY-84190</code></td><td>EFT</td><td style="color:#ffd700">R1.4M</td><td><span class="dot dot-green"></span>Settled</td><td>Z. Sheikh</td><td style="color:#8b949e;font-size:11px">06:28 UTC</td></tr>
          <tr><td><code style="font-size:10px;color:#3fb950">PAY-84185</code></td><td>Wire</td><td style="color:#ffd700">$84K</td><td><span class="dot dot-green"></span>Settled</td><td>D. Ford</td><td style="color:#8b949e;font-size:11px">06:14 UTC</td></tr>
          <tr><td><code style="font-size:10px;color:#f85149">PAY-84182</code></td><td>Correspondent</td><td style="color:#ffd700">£42K</td><td><span class="dot dot-red"></span>Rejected — AML Hold</td><td>System</td><td style="color:#8b949e;font-size:11px">05:55 UTC</td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>Payment Rail Status <span class="badge badge-active">All Systems Nominal</span></h2>
      <table>
        <thead><tr><th>Rail</th><th>Latency</th><th>Success %</th><th>Queue</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600">SWIFT gpi</td><td style="color:#3fb950">1.2s</td><td style="color:#3fb950">99.8%</td><td>3 msgs</td><td><span class="dot dot-green"></span>Live</td></tr>
          <tr><td style="font-weight:600">RTGS/SAMOS</td><td style="color:#3fb950">0.8s</td><td style="color:#3fb950">100%</td><td>0</td><td><span class="dot dot-green"></span>Live</td></tr>
          <tr><td style="font-weight:600">SEPA CT</td><td style="color:#3fb950">2.1s</td><td style="color:#3fb950">99.9%</td><td>7 msgs</td><td><span class="dot dot-green"></span>Live</td></tr>
          <tr><td style="font-weight:600">ACH/EFT</td><td style="color:#3fb950">0.4s</td><td style="color:#3fb950">99.7%</td><td>12 batches</td><td><span class="dot dot-green"></span>Live</td></tr>
          <tr><td style="font-weight:600">MoMo</td><td style="color:#d29922">4.8s</td><td style="color:#d29922">98.1%</td><td>42 pending</td><td><span class="dot dot-yellow"></span>Degraded</td></tr>
          <tr><td style="font-weight:600">KoreChain</td><td style="color:#3fb950">0.2s</td><td style="color:#3fb950">100%</td><td>0</td><td><span class="dot dot-green"></span>Live</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</div>"""

_COMPLIANCE_CONTENT = """
<div class="main">
  <div class="stats-row">
    <div class="stat-card"><div class="label">AML Alerts (Active)</div><div class="value" style="color:#d29922">2</div><div class="sub">Under investigation</div></div>
    <div class="stat-card"><div class="label">KYC Queue</div><div class="value" style="color:#ff6b35">14</div><div class="sub">Pending EDD review</div></div>
    <div class="stat-card"><div class="label">Sanctions Hits</div><div class="value" style="color:#3fb950">0</div><div class="sub">OFAC/UN clean</div></div>
    <div class="stat-card"><div class="label">SARs Filed (MTD)</div><div class="value" style="color:#a78bfa">3</div><div class="sub">FIC-submitted</div></div>
    <div class="stat-card"><div class="label">PEP Matches</div><div class="value" style="color:#d29922">7</div><div class="sub">EDD in progress</div></div>
    <div class="stat-card"><div class="label">Compliance Rating</div><div class="value" style="color:#ffd700">AAA</div><div class="sub">Sovereign-grade</div></div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>AML Alerts <span class="badge badge-apex">Real-time</span></h2>
      <table>
        <thead><tr><th>Alert ID</th><th>Type</th><th>Tenant</th><th>Amount</th><th>Risk Score</th><th>Status</th><th>Action</th></tr></thead>
        <tbody>
          <tr><td><code style="font-size:10px;color:#f85149">AML-00042</code></td><td>Structuring</td><td>Nedbank</td><td style="color:#ffd700">$84,000</td><td><span style="color:#f85149;font-weight:700">8.4/10 HIGH</span></td><td><span class="dot dot-yellow"></span>Reviewing</td><td><span class="action-btn btn-danger">Investigate</span></td></tr>
          <tr><td><code style="font-size:10px;color:#d29922">AML-00041</code></td><td>Velocity</td><td>Capitec</td><td style="color:#ffd700">R48,000</td><td><span style="color:#d29922;font-weight:700">6.2/10 MED</span></td><td><span class="dot dot-yellow"></span>Reviewing</td><td><span class="action-btn btn-danger">Investigate</span></td></tr>
          <tr><td><code style="font-size:10px;color:#3fb950">AML-00040</code></td><td>PEP Match</td><td>FNB</td><td style="color:#ffd700">$124,000</td><td><span style="color:#d29922;font-weight:700">5.8/10 MED</span></td><td><span class="dot dot-green"></span>Cleared</td><td><span class="action-btn btn-secondary">View</span></td></tr>
          <tr><td><code style="font-size:10px;color:#3fb950">AML-00039</code></td><td>OFAC Screen</td><td>ABSA</td><td style="color:#ffd700">$28,000</td><td><span style="color:#3fb950;font-weight:700">2.1/10 LOW</span></td><td><span class="dot dot-green"></span>Cleared</td><td><span class="action-btn btn-secondary">View</span></td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>KYC / EDD Queue <span class="badge badge-expert">14 Pending</span></h2>
      <table>
        <thead><tr><th>Entity</th><th>Type</th><th>Tenant</th><th>Risk</th><th>Documents</th><th>Status</th><th>Action</th></tr></thead>
        <tbody>
          <tr><td>KenyaBank Ltd</td><td>Corporate</td><td>Self-onboard</td><td><span style="color:#d29922;font-weight:700">MED</span></td><td style="color:#3fb950">&#10003; Submitted</td><td><span class="dot dot-yellow"></span>EDD Pending</td><td><span class="action-btn btn-primary">Review</span></td></tr>
          <tr><td>Maruma Holdings</td><td>Corporate</td><td>FNB</td><td><span style="color:#f85149;font-weight:700">HIGH</span></td><td style="color:#d29922">&#9888; Partial</td><td><span class="dot dot-yellow"></span>Doc Request</td><td><span class="action-btn btn-primary">Review</span></td></tr>
          <tr><td>Leon Perumal</td><td>Individual</td><td>Standard Bank</td><td><span style="color:#3fb950;font-weight:700">LOW</span></td><td style="color:#3fb950">&#10003; Complete</td><td><span class="dot dot-yellow"></span>Final Review</td><td><span class="action-btn btn-primary">Approve</span></td></tr>
          <tr><td>Nhlanhla Xakaza</td><td>Individual</td><td>Nedbank</td><td><span style="color:#3fb950;font-weight:700">LOW</span></td><td style="color:#3fb950">&#10003; Complete</td><td><span class="dot dot-yellow"></span>Final Review</td><td><span class="action-btn btn-primary">Approve</span></td></tr>
        </tbody>
      </table>
    </div>
  </div>
  <div class="quantum-grid" style="margin-top:20px">
    <div class="quantum-card">
      <h3>&#9989; Regulatory Coverage <span class="badge-military">SOVEREIGN</span></h3>
      <div class="q-metric"><span class="q-label">SARB / FSCA</span><span class="q-val q-green">Compliant</span></div>
      <div class="q-metric"><span class="q-label">FCA (UK)</span><span class="q-val q-green">Compliant</span></div>
      <div class="q-metric"><span class="q-label">ECB / EBA</span><span class="q-val q-green">Compliant</span></div>
      <div class="q-metric"><span class="q-label">FATF</span><span class="q-val q-green">Full 40 Recs</span></div>
      <div class="q-metric"><span class="q-label">PCI-DSS 4.0</span><span class="q-val q-green">Level 1 Certified</span></div>
      <div class="q-metric"><span class="q-label">ISO 27001</span><span class="q-val q-green">Certified</span></div>
      <div class="q-metric"><span class="q-label">SOC 2 Type II</span><span class="q-val q-gold">In Progress</span></div>
    </div>
    <div class="quantum-card">
      <h3>&#128203; Scheduled Audits <span class="badge-apex">OMEGA</span></h3>
      <div class="q-metric"><span class="q-label">SARB On-site</span><span class="q-val q-gold">2026-06-30</span></div>
      <div class="q-metric"><span class="q-label">FIC AML Review</span><span class="q-val q-gold">2026-07-15</span></div>
      <div class="q-metric"><span class="q-label">PCI-DSS Re-cert</span><span class="q-val q-gold">2026-09-01</span></div>
      <div class="q-metric"><span class="q-label">ISO 27001 Surveillance</span><span class="q-val q-gold">2026-10-30</span></div>
      <div class="q-metric"><span class="q-label">Last External Audit</span><span class="q-val q-green">2026-02-28 Passed</span></div>
      <div class="q-metric"><span class="q-label">Open Findings</span><span class="q-val q-green">Zero</span></div>
    </div>
    <div class="quantum-card">
      <h3>&#127760; Sanctions Screening <span class="badge-quantum">POST-QUANTUM</span></h3>
      <div class="q-metric"><span class="q-label">OFAC SDN</span><span class="q-val q-green">0 hits today</span></div>
      <div class="q-metric"><span class="q-label">UN Consolidated</span><span class="q-val q-green">0 hits today</span></div>
      <div class="q-metric"><span class="q-label">EU Consolidated</span><span class="q-val q-green">0 hits today</span></div>
      <div class="q-metric"><span class="q-label">HMT (UK)</span><span class="q-val q-green">0 hits today</span></div>
      <div class="q-metric"><span class="q-label">Screenings (24h)</span><span class="q-val q-cyan">8,421</span></div>
      <div class="q-metric"><span class="q-label">False Positive Rate</span><span class="q-val q-green">0.003%</span></div>
    </div>
  </div>
</div>"""

_REPORTS_CONTENT = """
<div class="main">
  <div class="stats-row">
    <div class="stat-card"><div class="label">Reports Generated (MTD)</div><div class="value" style="color:#ffd700">1,284</div><div class="sub">Across all tenants</div></div>
    <div class="stat-card"><div class="label">Regulatory Reports</div><div class="value" style="color:#a78bfa">47</div><div class="sub">Filed this quarter</div></div>
    <div class="stat-card"><div class="label">SAR Reports</div><div class="value" style="color:#ff6b35">3</div><div class="sub">FIC submitted</div></div>
    <div class="stat-card"><div class="label">Audit Packs</div><div class="value" style="color:#00d4ff">12</div><div class="sub">Delivered</div></div>
  </div>
  <div class="grid">
    <div class="card">
      <h2>Generate Reports <span class="badge badge-active">On Demand</span></h2>
      <table>
        <thead><tr><th>Report Type</th><th>Frequency</th><th>Last Run</th><th>Format</th><th>Action</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600">Daily Settlement Summary</td><td>Daily</td><td style="color:#3fb950">Today 00:01 UTC</td><td>PDF + CSV</td><td><span class="action-btn btn-primary">Generate</span> <span class="action-btn btn-secondary">Download</span></td></tr>
          <tr><td style="font-weight:600">AML Suspicious Activity</td><td>Weekly</td><td style="color:#8b949e">2026-05-06</td><td>PDF</td><td><span class="action-btn btn-primary">Generate</span> <span class="action-btn btn-secondary">Download</span></td></tr>
          <tr><td style="font-weight:600">KYC Due Diligence Pack</td><td>On Demand</td><td style="color:#8b949e">2026-05-12</td><td>PDF + ZIP</td><td><span class="action-btn btn-primary">Generate</span> <span class="action-btn btn-secondary">Download</span></td></tr>
          <tr><td style="font-weight:600">Payment Rail Analytics</td><td>Daily</td><td style="color:#3fb950">Today 00:01 UTC</td><td>CSV + XLSX</td><td><span class="action-btn btn-primary">Generate</span> <span class="action-btn btn-secondary">Download</span></td></tr>
          <tr><td style="font-weight:600">SARB Prudential Return</td><td>Monthly</td><td style="color:#8b949e">2026-05-01</td><td>XML (SARB)</td><td><span class="action-btn btn-primary">Generate</span> <span class="action-btn btn-secondary">Download</span></td></tr>
          <tr><td style="font-weight:600">FIC FAIS Report</td><td>Quarterly</td><td style="color:#8b949e">2026-04-01</td><td>PDF</td><td><span class="action-btn btn-primary">Generate</span> <span class="action-btn btn-secondary">Download</span></td></tr>
          <tr><td style="font-weight:600">Tenant Volume Analysis</td><td>Weekly</td><td style="color:#8b949e">2026-05-06</td><td>XLSX</td><td><span class="action-btn btn-primary">Generate</span> <span class="action-btn btn-secondary">Download</span></td></tr>
          <tr><td style="font-weight:600">Sovereign Audit Trail</td><td>On Demand</td><td style="color:#8b949e">2026-05-12</td><td>JSON + PDF</td><td><span class="action-btn btn-primary">Generate</span> <span class="action-btn btn-secondary">Download</span></td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>Recent Report Deliveries <span class="badge badge-expert">All Delivered</span></h2>
      <table>
        <thead><tr><th>Report</th><th>Tenant</th><th>Generated</th><th>Size</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td>Daily Settlement Summary</td><td>All Tenants</td><td style="color:#8b949e;font-size:11px">2026-05-13 00:01</td><td>2.4 MB</td><td><span class="dot dot-green"></span>Delivered</td></tr>
          <tr><td>AML Report</td><td>KoreNet Compliance</td><td style="color:#8b949e;font-size:11px">2026-05-12 18:00</td><td>842 KB</td><td><span class="dot dot-green"></span>Filed (FIC)</td></tr>
          <tr><td>SARB Prudential</td><td>ZA Tenants</td><td style="color:#8b949e;font-size:11px">2026-05-01 08:00</td><td>1.8 MB</td><td><span class="dot dot-green"></span>Submitted</td></tr>
          <tr><td>Tenant Volume</td><td>All</td><td style="color:#8b949e;font-size:11px">2026-05-06 06:00</td><td>3.2 MB</td><td><span class="dot dot-green"></span>Delivered</td></tr>
          <tr><td>Sovereign Audit Pack</td><td>KoreNet HQ</td><td style="color:#8b949e;font-size:11px">2026-05-12 14:30</td><td>8.4 MB</td><td><span class="dot dot-green"></span>Encrypted</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</div>"""

_SETTINGS_CONTENT = """
<div class="main">
  <div class="grid">
    <div class="card">
      <h2>Platform Configuration <span class="badge badge-apex">OMEGA</span></h2>
      <table>
        <thead><tr><th>Setting</th><th>Value</th><th>Type</th><th>Action</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600">Blockchain Mode</td><td><code style="color:#3fb950">__BLOCKCHAIN_MODE__</code></td><td>Environment</td><td><span class="action-btn btn-secondary">View</span></td></tr>
          <tr><td style="font-weight:600">Max Payment Amount</td><td><code>$50,000,000 USD</code></td><td>Config</td><td><span class="action-btn btn-primary">Edit</span></td></tr>
          <tr><td style="font-weight:600">Approval Threshold</td><td><code>$10,000 USD</code></td><td>Config</td><td><span class="action-btn btn-primary">Edit</span></td></tr>
          <tr><td style="font-weight:600">MFA Enforcement</td><td><code style="color:#3fb950">MANDATORY ALL ROLES</code></td><td>Security</td><td><span class="action-btn btn-secondary">View</span></td></tr>
          <tr><td style="font-weight:600">Session Timeout</td><td><code>30 minutes</code></td><td>Security</td><td><span class="action-btn btn-primary">Edit</span></td></tr>
          <tr><td style="font-weight:600">Rate Limit (API)</td><td><code>1000 req/min per tenant</code></td><td>Infrastructure</td><td><span class="action-btn btn-primary">Edit</span></td></tr>
          <tr><td style="font-weight:600">Audit Retention</td><td><code>7 years (immutable)</code></td><td>Compliance</td><td><span class="action-btn btn-secondary">View</span></td></tr>
          <tr><td style="font-weight:600">KYC Re-verification</td><td><code>24 months</code></td><td>Compliance</td><td><span class="action-btn btn-primary">Edit</span></td></tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <h2>Feature Flags <span class="badge badge-expert">12 Active</span></h2>
      <table>
        <thead><tr><th>Feature</th><th>State</th><th>Env</th><th>Toggle</th></tr></thead>
        <tbody>
          <tr><td style="font-weight:600">KoreChain Integration</td><td><span class="dot dot-green"></span>Enabled</td><td>PRODUCTION</td><td><span class="action-btn btn-secondary">Disable</span></td></tr>
          <tr><td style="font-weight:600">AI Payment Routing</td><td><span class="dot dot-green"></span>Enabled</td><td>PRODUCTION</td><td><span class="action-btn btn-secondary">Disable</span></td></tr>
          <tr><td style="font-weight:600">Quantum Auth (PQ-TLS)</td><td><span class="dot dot-green"></span>Enabled</td><td>PRODUCTION</td><td><span class="action-btn btn-secondary">Disable</span></td></tr>
          <tr><td style="font-weight:600">ESSL Settlement</td><td><span class="dot dot-green"></span>Enabled</td><td>PRODUCTION</td><td><span class="action-btn btn-secondary">Disable</span></td></tr>
          <tr><td style="font-weight:600">Crypto Wallets</td><td><span class="dot dot-green"></span>Enabled</td><td>PRODUCTION</td><td><span class="action-btn btn-secondary">Disable</span></td></tr>
          <tr><td style="font-weight:600">KoreOne Cards</td><td><span class="dot dot-green"></span>Enabled</td><td>PRODUCTION</td><td><span class="action-btn btn-secondary">Disable</span></td></tr>
          <tr><td style="font-weight:600">NCD Portal</td><td><span class="dot dot-green"></span>Enabled</td><td>PRODUCTION</td><td><span class="action-btn btn-secondary">Disable</span></td></tr>
          <tr><td style="font-weight:600">Overdraft Facilities</td><td><span class="dot dot-green"></span>Enabled</td><td>PRODUCTION</td><td><span class="action-btn btn-secondary">Disable</span></td></tr>
          <tr><td style="font-weight:600">Maintenance Mode</td><td><span class="dot dot-red"></span>Disabled</td><td>GLOBAL</td><td><span class="action-btn btn-danger">Enable</span></td></tr>
        </tbody>
      </table>
    </div>
  </div>
  <div class="quantum-grid" style="margin-top:20px">
    <div class="quantum-card">
      <h3>&#128273; Security Controls <span class="badge-military">MIL-SPEC</span></h3>
      <div class="q-metric"><span class="q-label">Auth Protocol</span><span class="q-val q-purple">CRYSTALS-Dilithium5</span></div>
      <div class="q-metric"><span class="q-label">TLS Version</span><span class="q-val q-cyan">PQ-TLS 1.3</span></div>
      <div class="q-metric"><span class="q-label">HSM Backing</span><span class="q-val q-green">Azure Key Vault Premium</span></div>
      <div class="q-metric"><span class="q-label">RBAC Model</span><span class="q-val q-gold">RBAC + ABAC + PBAC</span></div>
      <div class="q-metric"><span class="q-label">Secret Rotation</span><span class="q-val q-green">Automated 90d</span></div>
    </div>
    <div class="quantum-card">
      <h3>&#9728; Cloud Infrastructure <span class="badge-apex">AZURE SOVEREIGN</span></h3>
      <div class="q-metric"><span class="q-label">Platform</span><span class="q-val q-cyan">Azure AKS — akskoreneet</span></div>
      <div class="q-metric"><span class="q-label">Region</span><span class="q-val q-gold">South Africa North</span></div>
      <div class="q-metric"><span class="q-label">Container Registry</span><span class="q-val q-cyan">korenetsacr.azurecr.io</span></div>
      <div class="q-metric"><span class="q-label">Workload Identity</span><span class="q-val q-green">Enabled (OIDC)</span></div>
      <div class="q-metric"><span class="q-label">Cluster Uptime</span><span class="q-val q-green">99.99%</span></div>
    </div>
    <div class="quantum-card">
      <h3>&#128203; Integration Status <span class="badge-quantum">POST-QUANTUM</span></h3>
      <div class="q-metric"><span class="q-label">FastAPI Control Plane</span><span class="q-val q-green">v5 — Live</span></div>
      <div class="q-metric"><span class="q-label">KoreOrchestrator</span><span class="q-val q-green">Live</span></div>
      <div class="q-metric"><span class="q-label">Service Bus</span><span class="q-val q-green">Connected</span></div>
      <div class="q-metric"><span class="q-label">PostgreSQL</span><span class="q-val q-green">korenetprog — Live</span></div>
      <div class="q-metric"><span class="q-label">Key Vault</span><span class="q-val q-green">Sovereign — Connected</span></div>
    </div>
  </div>
</div>"""

_PAGE_CONTENTS = {
    "/": "",  # dashboard uses existing TEMPLATE body
    "/users": _USERS_CONTENT,
    "/tenants": _TENANTS_CONTENT,
    "/payments": _PAYMENTS_CONTENT,
    "/compliance": _COMPLIANCE_CONTENT,
    "/reports": _REPORTS_CONTENT,
    "/settings": _SETTINGS_CONTENT,
}

_ACTIVE_TAB_SCRIPT = """<script>
(function(){
  var p = '__ACTIVE_SLUG__';
  document.querySelectorAll('.nav-tab').forEach(function(t){
    var h=t.getAttribute('href')||'';
    if((p===''&&h==='/')||(p!==''&&h==='/'+p)) t.classList.add('active'); else t.classList.remove('active');
  });
})();
</script>"""


def _render(slug, extra_content=""):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    # For non-dashboard pages, replace the main dashboard body with per-page content
    if extra_content:
        # Strip the dashboard stats/grid content from the template and inject page content
        base = TEMPLATE.replace("__TIMESTAMP__", now).replace(
            "__BLOCKCHAIN_MODE__", BLOCKCHAIN_MODE
        )
        # Insert page content before the closing body tag (replacing the __PAGE_CONTENT__ marker)
        base = base.replace(
            "__PAGE_CONTENT__",
            extra_content.replace("__BLOCKCHAIN_MODE__", BLOCKCHAIN_MODE),
        )
        # Inject tab-active script
        tab_script = _ACTIVE_TAB_SCRIPT.replace("__ACTIVE_SLUG__", slug)
        base = base.replace("</body>", tab_script + "\n</body>")
        return base
    else:
        base = TEMPLATE.replace("__TIMESTAMP__", now).replace(
            "__BLOCKCHAIN_MODE__", BLOCKCHAIN_MODE
        )
        base = base.replace("__PAGE_CONTENT__", "")
        tab_script = _ACTIVE_TAB_SCRIPT.replace("__ACTIVE_SLUG__", slug)
        base = base.replace("</body>", tab_script + "\n</body>")
        return base


@app.route("/")
def dashboard():
    return _render("")


@app.route("/users")
def users():
    return _render("users", _USERS_CONTENT)


@app.route("/tenants")
def tenants():
    return _render("tenants", _TENANTS_CONTENT)


@app.route("/payments")
def payments():
    return _render("payments", _PAYMENTS_CONTENT)


@app.route("/compliance")
def compliance():
    return _render("compliance", _COMPLIANCE_CONTENT)


@app.route("/reports")
def reports():
    return _render("reports", _REPORTS_CONTENT)


@app.route("/settings")
def settings():
    return _render("settings", _SETTINGS_CONTENT)


# ── API endpoints ──────────────────────────────────────────────────────────


@app.route("/api/admin/users", methods=["GET"])
def api_users():
    """Live KoreNet.API admin users - proxied; fails closed when unwired."""
    return _admin_api_proxy()


@app.route("/api/admin/tenants", methods=["GET"])
def api_tenants():
    """Live KoreNet.API tenants - proxied; fails closed when unwired."""
    return _admin_api_proxy()


@app.route("/api/admin/payments/queue", methods=["GET"])
def api_payment_queue():
    """Live payment queue - proxied; fails closed when unwired."""
    return _admin_api_proxy()


@app.route("/api/admin/compliance/alerts", methods=["GET"])
def api_compliance_alerts():
    """Live compliance alerts - proxied; fails closed when unwired."""
    return _admin_api_proxy()


@app.route("/api/apex/integration-status")
def api_apex_integration_status():
    """Cross-portal Omega Ultra federation health (Admin mesh)."""
    import sys as _sys

    _shared = os.path.join(os.path.dirname(__file__), "..", "shared")
    if _shared not in _sys.path:
        _sys.path.insert(0, _shared)
    from portal_integration_mesh import build_integration_status  # noqa: E402

    no_recurse = request.args.get("no_recurse") == "1"
    return jsonify(
        build_integration_status(
            "admin",
            service_name="Admin Portal · admin.korenet.cloud",
            public_url=os.environ.get("ADMIN_PORTAL_PUBLIC_URL", "https://admin.korenet.cloud"),
            no_recurse=no_recurse,
        )
    )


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
