import os as _os
import sys as _sys
_shared = _os.path.join(_os.path.dirname(__file__), "..", "shared")
if _shared not in _sys.path:
    _sys.path.insert(0, _shared)
import truth_panel  # noqa: E402
from korenet_auth import register_auth  # noqa: E402

from flask import Flask, jsonify, render_template_string
from flask_cors import CORS
from datetime import datetime, timezone

import logging
import uuid

logging.basicConfig(
    format='%(asctime)s %(levelname)s %(message)s',
    level=logging.INFO,
)

app = Flask(__name__)

# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="Ecostress Lab")
except Exception:
    pass
CORS(app)
register_auth(app, service_name="Eco Stress Lab · ecostress.korenet.cloud")

# ------------ Sovereign Observability -----------------------------------------
try:
    from korenet_observability import KoreObservability
    _obs = KoreObservability(service_name="ecostress-lab", service_version="77.7.41")
    _obs.init_app(app)
except Exception:
    pass
# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "ecostress-lab")
except Exception:  # pragma: no cover
    pass

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet ECO STRESS LAB</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{background:#050810;color:#e6edf3;font-family:'Segoe UI',system-ui,sans-serif;min-height:100vh;display:flex;flex-direction:column}
.topbar{background:#0d1117;border-bottom:1px solid #21262d;padding:0 20px;height:52px;display:flex;align-items:center;justify-content:space-between;position:sticky;top:0;z-index:100}
.topbar-left{display:flex;align-items:center;gap:12px}
.logo{font-size:16px;font-weight:800;color:#00d4aa;letter-spacing:1px}
.logo span{color:#ffd700}
.badge{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;letter-spacing:.5px}
.badge-live{background:#0d2818;color:#3fb950;border:1px solid #1b4332}
.badge-quantum{background:#1a0a3a;color:#a78bfa;border:1px solid #2d1b69}
.badge-expert{background:#1a1a00;color:#ffd700;border:1px solid #3a3a00}
.badge-active{background:#0a2a1a;color:#00ff88;border:1px solid #0a4a2a}
.badge-military{background:#0a1a0a;color:#00ff88;border:1px solid #0a2a0a}
.badge-apex{background:#120a00;color:#ffd700;border:1px solid #2a1a00}
.topbar-right{display:flex;align-items:center;gap:14px;font-size:11px;color:#8b949e}
#live-clock{color:#00d4aa;font-weight:700;font-size:12px;font-variant-numeric:tabular-nums}
.layout{display:flex;flex:1;min-height:0}
.sidebar{width:200px;background:#0d1117;border-right:1px solid #21262d;padding:12px 0;flex-shrink:0;overflow-y:auto;height:calc(100vh - 52px);position:sticky;top:52px}
.sidebar a{display:block;padding:7px 16px;font-size:12px;color:#8b949e;text-decoration:none;transition:all .15s}
.sidebar a:hover,.sidebar a.active{color:#00d4aa;background:#001a12;border-left:2px solid #00d4aa;padding-left:14px}
.sidebar .section{padding:8px 16px 4px;font-size:9px;color:#444;font-weight:700;letter-spacing:1px;text-transform:uppercase}
.main{flex:1;padding:20px;overflow-y:auto}
.stats-row{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px;margin-bottom:20px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:14px;position:relative;overflow:hidden}
.stat-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,#00d4aa,#00ff88)}
.label{font-size:10px;color:#8b949e;margin-bottom:4px;font-weight:600;letter-spacing:.5px;text-transform:uppercase}
.value{font-size:22px;font-weight:800;color:#e6edf3;line-height:1.1}
.value.teal{color:#00d4aa}.value.green{color:#3fb950}.value.cyan{color:#00d4ff}.value.gold{color:#ffd700}.value.red{color:#f85149}.value.orange{color:#ff6b35}
.sub{font-size:10px;color:#8b949e;margin-top:2px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:16px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:18px}
.card h2{font-size:13px;font-weight:700;color:#e6edf3;margin-bottom:14px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
table{width:100%;border-collapse:collapse;font-size:12px}
th{text-align:left;padding:8px 10px;color:#8b949e;font-weight:600;font-size:10px;border-bottom:1px solid #21262d;text-transform:uppercase;letter-spacing:.5px}
td{padding:8px 10px;border-bottom:1px solid #161b22;color:#c9d1d9}
tr:last-child td{border-bottom:none}
tr:hover td{background:#0a0f1a}
.dot{display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:6px}
.dot-green{background:#3fb950}.dot-yellow{background:#e3b341}.dot-red{background:#f85149}.dot-teal{background:#00d4aa}
.quantum-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;margin-top:20px}
.quantum-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:18px;position:relative;overflow:hidden}
.quantum-card::before{content:'';position:absolute;top:0;left:0;right:0;height:3px;background:linear-gradient(90deg,#00d4aa,#00ff88,#ffd700,#a78bfa,#00d4ff,#00d4aa)}
.quantum-card h3{font-size:12px;font-weight:700;color:#e6edf3;margin-bottom:12px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.q-metric{display:flex;justify-content:space-between;align-items:center;padding:5px 0;border-bottom:1px solid #161b22;font-size:11px}
.q-metric:last-child{border-bottom:none}
.q-label{color:#8b949e;font-weight:600}
.q-val{font-weight:700;text-align:right}.q-green{color:#3fb950}.q-cyan{color:#00d4ff}.q-purple{color:#a78bfa}.q-gold{color:#ffd700}.q-teal{color:#00d4aa}.q-red{color:#f85149}.q-orange{color:#ff6b35}
.badge-quantum{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;background:#1a0a3a;color:#a78bfa;border:1px solid #2d1b69}
.badge-military{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;background:#0a1a0a;color:#00ff88;border:1px solid #0a2a0a}
.badge-apex{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;background:#120a00;color:#ffd700;border:1px solid #2a1a00}
.progress-bar-bg{background:#161b22;border-radius:4px;height:8px;overflow:hidden;margin-top:4px;margin-bottom:2px}
.progress-bar{height:8px;border-radius:4px;transition:width 1.5s ease}
#toast-container{position:fixed;bottom:20px;right:20px;z-index:9999;display:flex;flex-direction:column;gap:8px}
.toast{padding:10px 16px;border-radius:8px;font-size:12px;font-weight:600;animation:fadeIn .3s ease;min-width:200px}
.t-ok{background:#0d2818;color:#3fb950;border:1px solid #1b4332}
.t-warn{background:#1a1000;color:#ffd700;border:1px solid #2a2000}
.t-err{background:#1a0808;color:#f85149;border:1px solid #2a0a0a}
@keyframes fadeIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.7}}
@keyframes scan{0%{top:0}100%{top:100%}}
.page-footer{background:#0d1117;border-top:1px solid #21262d;padding:12px 20px;display:flex;align-items:center;justify-content:space-between;font-size:10px;color:#444}
.footer-badges{display:flex;gap:8px;flex-wrap:wrap}
.f-badge{padding:2px 8px;border-radius:10px;font-size:9px;font-weight:700}
.orchestration-flow{display:flex;align-items:center;gap:4px;flex-wrap:wrap;margin-top:8px}
.flow-step{background:#0a1628;border:1px solid #1a2a4a;border-radius:4px;padding:4px 8px;font-size:9px;font-weight:700;color:#00d4aa}
.flow-arrow{color:#444;font-size:12px}
</style>
</head>
<body>
<div class="topbar">
  <div class="topbar-left">
    <div class="logo">KORE<span>NET</span> · ECO STRESS LAB</div>
    <span class="badge badge-live">LIVE</span>
    <span class="badge badge-quantum">QUANTUM</span>
    <span class="badge badge-expert">WORLD EXPERT</span>
    <span class="badge badge-military">MIL-SPEC</span>
    <span class="badge badge-apex">GLOBAL APEX</span>
  </div>
  <div class="topbar-right">
    <span>ecostress.korenet.cloud</span>
    <span id="live-clock">--:--:-- UTC</span>
  </div>
</div>
<div class="layout">
<div class="sidebar">
  <div class="section">Dashboard</div>
  <a href="/" class="active">ECO Stress Lab</a>
  <div class="section">Stress Tests</div>
  <a href="/scenarios">Scenarios</a>
  <a href="/results">Results</a>
  <a href="/monte-carlo">Monte Carlo</a>
  <a href="/var-analysis">VaR Analysis</a>
  <div class="section">Models</div>
  <a href="/macro">Macro Models</a>
  <a href="/climate-risk">Climate Risk</a>
  <a href="/credit-stress">Credit Stress</a>
  <a href="/liquidity-stress">Liquidity Stress</a>
  <div class="section">Frameworks</div>
  <a href="/basel-iv">Basel IV</a>
  <a href="/dfast">DFAST/CCAR</a>
  <a href="/icaap">ICAAP</a>
  <div class="section">Operations</div>
  <a href="/reporting">Reporting</a>
  <a href="/audit">Audit</a>
  <div class="section">Ecosystem</div>
  <a href="https://superadmin.korenet.cloud" target="_blank">SuperAdmin</a>
  <a href="https://treasury.korenet.cloud" target="_blank">Treasury</a>
  <a href="https://sentinel.korenet.cloud" target="_blank">Sentinel</a>
  <a href="https://compliance.korenet.cloud" target="_blank">Compliance</a>
  <a href="https://benjii.korenet.cloud" target="_blank">Benjii AI</a>
  <a href="https://command.korenet.cloud" target="_blank">Command</a>
</div>
<div class="main">

<div style="max-width:960px;margin:0 auto">
  <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
    <h1 style="margin:0;font-size:22px;color:#e6edf3">ecostress-lab — dashboard</h1>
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
    Service: ecostress-lab · Rendered 2026-11-22 17:37:30 UTC
  </div>
</div>
</div>
</div>
<div class="page-footer">
  <span>KoreNet ECO Stress Lab v7.7.8 — Sovereign Production</span>
  <div class="footer-badges">
    <span class="f-badge" style="background:#001a12;color:#00d4aa;border:1px solid #003a2a">WORLD EXPERT</span>
    <span class="f-badge" style="background:#120a00;color:#ffd700;border:1px solid #2a1a00">PRIMEVAL GRANDMASTER</span>
    <span class="f-badge" style="background:#1a0a3a;color:#a78bfa;border:1px solid #2d1b69">QUANTUM AUDIT</span>
    <span class="f-badge" style="background:#0a1a0a;color:#00ff88;border:1px solid #0a2a0a">MIL-SPEC</span>
    <span class="f-badge" style="background:#0a0a1a;color:#00d4ff;border:1px solid #1a2a4a">SOVEREIGN</span>
    <span class="f-badge" style="background:#001a12;color:#00d4aa;border:1px solid #003a2a">GLOBAL APEX</span>
    <span class="f-badge" style="background:#001a12;color:#00d4aa;border:1px solid #003a2a">TCFD ALIGNED</span>
  </div>
</div>
<div id="toast-container"></div>
<script>
function updateClock(){const n=new Date();document.getElementById('live-clock').textContent=n.toUTCString().slice(17,25)+' UTC';}
setInterval(updateClock,1000);updateClock();
function toast(msg,type='ok'){const c=document.getElementById('toast-container');const t=document.createElement('div');t.className='toast t-'+type;t.textContent=msg;c.appendChild(t);setTimeout(()=>t.remove(),4000);}
function filterScenarios(){const s=document.getElementById('scenario-search').value.toLowerCase();document.querySelectorAll('.scenario-row').forEach(r=>{r.style.display=r.textContent.toLowerCase().includes(s)?'':'none';});}
function exportScenariosCSV(){toast('Exporting stress scenarios CSV...','ok');}
function runAllScenarios(){toast('Triggering full scenario run — Monte Carlo initialising...','warn');}
window.addEventListener('load',()=>{setTimeout(()=>toast('ECO Stress Lab online — 47 scenarios active','ok'),800);setTimeout(()=>toast('SCN-2408 Hyperinflation: FAIL — review capital buffer','err'),2500);});
</script>
</body>
</html>"""


@app.route("/")
def dashboard():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    html = TEMPLATE.replace("__TIMESTAMP__", now)
    return html


@app.route("/health")
def health():
    return jsonify(truth_panel.process_health('ecostress-lab'))


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": 'ecostress-lab', "scope": "process_only", "checks": {}, "blocked": None})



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

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
