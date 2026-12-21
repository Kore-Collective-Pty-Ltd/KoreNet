#!/usr/bin/env python3
"""Apex Elite Console — dedicated master control-plane front-end.

A standalone module that mounts the Apex Elite Master Control Plane
(``register_apex_elite``) so it owns the ``/api/apex-elite/*`` JSON API
locally, and renders a dedicated **view per control plane** plus a master
overview. Every view is driven by the live API — no figures are fabricated;
when the API is unavailable a view shows an explicit "unavailable" state.

Read-only by default: the console renders control-plane state. State-changing
toggles remain behind the existing gated ``/api/apex-elite/*`` POST endpoints
and are not wired into the read views.
"""

import os
import sys

from flask import Flask, Response, jsonify
from flask_cors import CORS

# shared/ is copied next to this module in the image; also support repo layout.
_shared = os.path.join(os.path.dirname(__file__), "shared")
if not os.path.isdir(_shared):
    _shared = os.path.join(os.path.dirname(__file__), "..", "shared")
if _shared not in sys.path:
    sys.path.insert(0, _shared)

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": ["https://apex.korenet.cloud", "https://api.korenet.cloud"]}})

# Authentication and the control plane are mandatory runtime dependencies for
# this console. If either cannot be initialised the service must fail closed
# rather than expose an unauthenticated or falsely empty operational surface.
from korenet_auth import register_auth  # noqa: E402

register_auth(
    app,
    service_name="Apex Elite Console — apex.korenet.cloud",
    observability_service="apex-elite-console",
)

# Mount the Apex Elite control plane so this app owns /api/apex-elite/* locally.
from apex_elite_control_plane import register_apex_elite  # noqa: E402

_apex_cp = register_apex_elite(app, "apex-console")


# key -> (label, group, dedicated GET api path or None). Keys match the
# master-dashboard control_planes payload; the per-plane view sources that
# slice as the uniform truth and links the dedicated feed where one exists.
PLANES = [
    ("bank_rails", "Bank Rails", "Payments & Settlement", "/api/apex-elite/bank-rails"),
    ("payments", "Payments", "Payments & Settlement", "/api/apex-elite/payments"),
    ("reconciliation", "Reconciliation", "Payments & Settlement", "/api/apex-elite/reconciliation"),
    ("swift_messaging", "SWIFT Messaging", "Payments & Settlement", "/api/apex-elite/swift"),
    ("fx_treasury", "FX & Treasury", "Payments & Settlement", "/api/apex-elite/fx-treasury"),
    ("escrow_smart_contracts", "Escrow / Smart Contracts", "Payments & Settlement", "/api/apex-elite/escrow"),
    ("bonds", "Bonds", "Markets", "/api/apex-elite/bonds"),
    ("trading", "Trading", "Markets", "/api/apex-elite/trading"),
    ("crypto", "Crypto", "Markets", "/api/apex-elite/crypto"),
    ("korechain", "KoreChain", "Markets", "/api/apex-elite/korechain"),
    ("stablecoins", "Stablecoins", "Markets", "/api/apex-elite/stablecoins"),
    ("vaults", "Vaults", "Markets", "/api/apex-elite/vaults"),
    ("cards", "Cards", "Markets", "/api/apex-elite/cards"),
    ("kcm1", "KCM1", "Platform", "/api/apex-elite/kcm1"),
    ("fleet_mesh", "Fleet Mesh", "Platform", "/api/apex-elite/fleet"),
    ("ecosystem", "Ecosystem", "Platform", "/api/apex-elite/ecosystem"),
    ("toggles", "Feature Toggles", "Platform", "/api/apex-elite/toggles"),
    ("accounts", "Accounts", "Platform", "/api/apex-elite/accounts"),
    ("orchestrators", "Orchestrators", "Platform", "/api/apex-elite/orchestrators"),
    ("operator_registry", "Operator Registry", "Platform", "/api/apex-elite/operators"),
    ("topology_hydration", "Topology Hydration", "Platform", "/api/apex-elite/topology"),
    ("tracking_tracing", "Tracking & Tracing", "Platform", "/api/apex-elite/tracking"),
    ("autonomy_arming", "Autonomy Arming", "Platform", "/api/apex-elite/autonomy"),
    ("training", "Training", "Platform", "/api/apex-elite/training"),
    ("compliance_risk", "Compliance & Risk", "Governance", "/api/apex-elite/compliance"),
    ("kyc_onboarding", "KYC Onboarding", "Governance", "/api/apex-elite/kyc-onboarding"),
    ("audit_trail", "Audit Trail", "Governance", "/api/apex-elite/audit-trail"),
    ("reporting_analytics", "Reporting & Analytics", "Governance", "/api/apex-elite/reporting"),
    ("notifications", "Notifications", "Governance", "/api/apex-elite/notifications"),
    ("teams_response_cards", "Teams Response Cards", "Governance", "/api/apex-elite/teams-cards"),
]

_PLANE_KEYS = {k for k, _, _, _ in PLANES}


def _shell(active_key: str) -> str:
    """Render the console shell with the active view injected."""
    import json as _json

    planes_js = _json.dumps([{"key": k, "label": l, "group": g, "api": a} for k, l, g, a in PLANES])
    active = _json.dumps(active_key)
    return _CONSOLE_HTML.replace("__PLANES_JSON__", planes_js).replace("__ACTIVE__", active)


@app.route("/ready")
def ready():
    # /health, /healthz, /readyz and /metrics are owned by the shared
    # observability contract registered through korenet_auth. This endpoint adds
    # the console-specific control-plane count without replacing that contract.
    return jsonify(
        {
            "status": "ready",
            "service": "apex-elite-console",
            "scope": "process_control_plane_only",
            "planes": len(PLANES),
            "controlPlanes": len(PLANES),
        }
    )


@app.route("/")
def overview():
    return Response(_shell("__overview__"), mimetype="text/html")


@app.route("/channels")
def channels_view():
    return Response(_shell("__channels__"), mimetype="text/html")


@app.route("/plane/<key>")
def plane_view(key):
    active = key if key in _PLANE_KEYS else "__overview__"
    return Response(_shell(active), mimetype="text/html")


_CONSOLE_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Apex Elite Console</title>
<style>
  :root { --bg:#050810; --panel:#0d1117; --panel2:#111a2b; --border:#22304a; --gold:#ffd166;
          --accent:#58a6ff; --ok:#3fd07f; --warn:#ffb454; --bad:#ff6b6b; --muted:#8b949e; --text:#c8d6e5; }
  * { margin:0; padding:0; box-sizing:border-box; }
  body { font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
         background:var(--bg); color:var(--text); display:flex; min-height:100vh; }
  aside { width:250px; background:var(--panel); border-right:1px solid var(--border);
          padding:18px 0; position:sticky; top:0; height:100vh; overflow-y:auto; flex-shrink:0; }
  aside .brand { padding:0 20px 14px; }
  aside .brand h1 { font-size:15px; letter-spacing:1px; }
  aside .brand .g { font-size:9px; letter-spacing:1.5px; color:var(--gold); text-transform:uppercase; margin-top:3px; }
  nav a { display:block; padding:8px 20px; font-size:13px; color:var(--text); text-decoration:none;
          border-left:3px solid transparent; }
  nav a:hover { background:var(--panel2); }
  nav a.active { border-left-color:var(--accent); background:var(--panel2); color:#fff; }
  nav .grp { padding:14px 20px 4px; font-size:10px; letter-spacing:1.5px; color:var(--muted); text-transform:uppercase; }
  main { flex:1; padding:26px 30px; overflow-x:hidden; }
  header { display:flex; align-items:center; gap:14px; margin-bottom:6px; flex-wrap:wrap; }
  header h2 { font-size:21px; }
  .dot { width:10px; height:10px; border-radius:50%; display:inline-block; }
  .dot.ok{background:var(--ok);} .dot.warn{background:var(--warn);} .dot.bad{background:var(--bad);} .dot.unk{background:var(--muted);}
  .meta { font-size:12px; color:var(--muted); margin-bottom:20px; }
  .meta span { margin-right:16px; }
  button { cursor:pointer; background:#161b22; color:var(--text); border:1px solid var(--border);
           border-radius:8px; padding:7px 13px; font-size:12px; }
  button:hover { border-color:var(--accent); }
  .err { background:rgba(255,107,107,.12); border:1px solid rgba(255,107,107,.4); color:#ffb3b3;
         padding:14px 16px; border-radius:8px; margin:14px 0; }
  .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(250px,1fr)); gap:14px; }
  .card { background:var(--panel); border:1px solid var(--border); border-radius:10px; padding:16px; text-decoration:none; color:inherit; display:block; }
  a.card:hover { border-color:var(--accent); }
  .card h3 { font-size:13px; margin-bottom:10px; display:flex; align-items:center; gap:8px; }
  .kv { font-size:12px; color:var(--muted); display:flex; justify-content:space-between; padding:3px 0; gap:12px; }
  .kv b { color:var(--text); font-weight:600; text-align:right; word-break:break-word; }
  .plane-detail .kv { padding:6px 0; border-bottom:1px solid rgba(255,255,255,.05); }
  details { margin-top:14px; } summary { font-size:12px; color:var(--accent); cursor:pointer; }
  pre { font-size:11px; background:#080b12; border:1px solid var(--border); border-radius:6px;
        padding:12px; margin-top:8px; overflow:auto; max-height:340px; color:#9fb3c8; }
  .loading { color:var(--muted); font-size:13px; padding:22px 0; }
  .feedlink { font-size:11px; color:var(--accent); }
</style>
</head>
<body>
  <aside>
    <div class="brand"><h1>Apex Elite Console</h1><div class="g" id="grade"></div></div>
    <nav id="nav"></nav>
  </aside>
  <main>
    <header>
      <h2 id="title">Master Overview</h2>
      <button onclick="render()" style="margin-left:auto">↻ Refresh</button>
    </header>
    <div class="meta" id="meta"></div>
    <div id="err"></div>
    <div id="body"><div class="loading">Loading live control-plane state…</div></div>
  </main>

<script>
const PLANES = __PLANES_JSON__;
const ACTIVE = __ACTIVE__;
let DASH = null;

function esc(s){ return String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }
function health(v){
  if (v && typeof v === 'object'){
    if (v.healthy === true || v.status === 'ACTIVE' || v.enabled === true || v.configured === true || v.graph_configured === true) return 'ok';
    if (v.healthy === false || v.status === 'DOWN' || v.status === 'ERROR') return 'bad';
    if (v.enabled === false || v.configured === false) return 'warn';
  }
  return 'unk';
}
function rows(v, all){
  if (!v || typeof v !== 'object') return '<div class="kv"><span>value</span><b>'+esc(v)+'</b></div>';
  const pref = ['status','enabled','configured','graph_configured','healthy','mode','tier','count','total'];
  let keys = all ? Object.keys(v) : pref.filter(k => v[k] !== undefined);
  let out = '';
  keys.forEach(k => {
    const val = v[k];
    if (typeof val === 'object' && val !== null) return;
    out += '<div class="kv"><span>'+esc(k)+'</span><b>'+esc(val)+'</b></div>';
  });
  return out || '<div class="kv"><span>state</span><b>—</b></div>';
}
function buildNav(){
  const nav = document.getElementById('nav');
  let html = '<a href="/" class="'+(ACTIVE==='__overview__'?'active':'')+'">◆ Master Overview</a>'
           + '<a href="/channels" class="'+(ACTIVE==='__channels__'?'active':'')+'">◆ Channels</a>';
  const groups = {};
  PLANES.forEach(p => { (groups[p.group] = groups[p.group] || []).push(p); });
  Object.keys(groups).forEach(g => {
    html += '<div class="grp">'+esc(g)+'</div>';
    groups[g].forEach(p => {
      html += '<a href="/plane/'+encodeURIComponent(p.key)+'" class="'+(ACTIVE===p.key?'active':'')+'">'+esc(p.label)+'</a>';
    });
  });
  nav.innerHTML = html;
}
function renderOverview(){
  document.getElementById('title').textContent = 'Master Overview';
  const cp = (DASH && DASH.control_planes) || {};
  const ch = (DASH && DASH.channels) || {};
  let html = '<h3 style="margin:8px 0 10px;font-size:13px;color:var(--muted);text-transform:uppercase;letter-spacing:1px">Channels ('+Object.keys(ch).length+')</h3><div class="grid">';
  Object.keys(ch).forEach(name => {
    html += '<a class="card" href="/channels"><h3><span class="dot '+health(ch[name])+'"></span>'+esc(name)+'</h3>'+rows(ch[name])+'</a>';
  });
  html += '</div><h3 style="margin:22px 0 10px;font-size:13px;color:var(--muted);text-transform:uppercase;letter-spacing:1px">Control planes ('+Object.keys(cp).length+')</h3><div class="grid">';
  PLANES.forEach(p => {
    const v = cp[p.key];
    if (v === undefined) return;
    html += '<a class="card" href="/plane/'+encodeURIComponent(p.key)+'"><h3><span class="dot '+health(v)+'"></span>'+esc(p.label)+'</h3>'+rows(v)+'</a>';
  });
  document.getElementById('body').innerHTML = html + '</div>';
}
function renderChannels(){
  document.getElementById('title').textContent = 'Channels';
  const ch = (DASH && DASH.channels) || {};
  let html = '<div class="grid">';
  Object.keys(ch).forEach(name => {
    html += '<div class="card"><h3><span class="dot '+health(ch[name])+'"></span>'+esc(name)+'</h3>'+rows(ch[name], true)
          + '<details><summary>raw</summary><pre>'+esc(JSON.stringify(ch[name],null,2))+'</pre></details></div>';
  });
  document.getElementById('body').innerHTML = html + '</div>';
}
async function renderPlane(key){
  const p = PLANES.find(x => x.key === key);
  document.getElementById('title').textContent = p ? p.label : key;
  const fallback = (DASH && DASH.control_planes && DASH.control_planes[key]);
  let html = '';
  if (p && p.api) html += '<p style="margin-bottom:14px"><a class="feedlink" href="'+esc(p.api)+'" target="_blank" rel="noopener">Live JSON feed: '+esc(p.api)+'</a></p>';
  let live = fallback, feedError = null;
  if (p && p.api){
    try {
      const rr = await fetch(p.api, { headers:{'Accept':'application/json'} });
      if (!rr.ok) throw new Error('dedicated feed returned HTTP '+rr.status);
      live = await rr.json();
    } catch(e) { feedError = e.message; }
  }
  if (live === undefined || live === null){
    html += '<div class="err">No live data for this control plane (not present in master-dashboard). No placeholder values are shown.</div>';
  } else {
    if (feedError) html += '<div class="err">Dedicated feed unavailable: '+esc(feedError)+'. Showing the master-dashboard slice.</div>';
    html += '<div class="card plane-detail" style="max-width:760px"><h3><span class="dot '+health(live)+'"></span>'+esc(p?p.label:key)+'</h3>'
          + rows(live, true)
          + '<details open><summary>raw payload</summary><pre>'+esc(JSON.stringify(live,null,2))+'</pre></details></div>';
  }
  if (key === 'tracking_tracing'){
    html += '<div class="card" style="max-width:760px"><h3>UETR lookup</h3>'
          + '<p class="meta">Query the live tracking registry and governed KoreNet API fallback. Missing or unreachable evidence is shown explicitly.</p>'
          + '<form id="uetr-lookup"><input id="uetr-input" pattern="[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}" placeholder="00000000-0000-0000-0000-000000000000" required style="width:min(440px,100%);padding:9px;border-radius:7px;border:1px solid var(--border);background:#080b12;color:var(--text)"> '
          + '<button type="submit">Track</button></form><div id="uetr-result" style="margin-top:12px"></div></div>';
  }
  document.getElementById('body').innerHTML = html;
  if (key === 'tracking_tracing'){
    document.getElementById('uetr-lookup').onsubmit = async e => {
      e.preventDefault();
      const out = document.getElementById('uetr-result');
      const uetr = document.getElementById('uetr-input').value.trim();
      out.innerHTML = '<div class="loading">Tracking…</div>';
      const r = await fetch('/api/apex-elite/tracking/uetr/'+encodeURIComponent(uetr), {headers:{'Accept':'application/json'}});
      const data = await r.json().catch(() => ({error:'non-JSON response',status:r.status}));
      out.innerHTML = '<pre>'+esc(JSON.stringify(data,null,2))+'</pre>';
    };
  }
}
async function render(){
  const err = document.getElementById('err'), body = document.getElementById('body');
  err.innerHTML = ''; body.innerHTML = '<div class="loading">Loading live control-plane state…</div>';
  try {
    const r = await fetch('/api/apex-elite/master-dashboard', { headers:{'Accept':'application/json'} });
    if (!r.ok) throw new Error('master-dashboard endpoint returned HTTP '+r.status);
    DASH = await r.json();
    document.getElementById('grade').textContent = DASH.apex_elite_grade || '';
    document.getElementById('meta').innerHTML =
        '<span>Portal: <b>'+esc(DASH.portal||'—')+'</b></span>'
      + '<span>Version: '+esc(DASH.version||'—')+'</span>'
      + '<span>Generated: '+esc(DASH.generated_at||'—')+'</span>';
    if (ACTIVE === '__overview__') renderOverview();
    else if (ACTIVE === '__channels__') renderChannels();
    else await renderPlane(ACTIVE);
  } catch(e){
    body.innerHTML = '';
    err.innerHTML = 'Live control-plane data unavailable: '+esc(e.message)+'. No placeholder values are shown.';
  }
}
buildNav();
render();
setInterval(render, 30000);
</script>
</body>
</html>
"""

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
