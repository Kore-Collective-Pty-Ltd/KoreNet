import logging
import uuid
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template_string, request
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
import truth_panel  # noqa: E402
from ai_chat_popout import register as register_ai_chat_popout  # noqa: E402

from korenet_auth import register_auth  # noqa: E402

app = Flask(__name__)

# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402

    register_ux(app, service_name="Overdraft Dashboard")
except Exception:
    pass
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="Overdraft Dashboard · overdraft.korenet.cloud")
register_ai_chat_popout(app, brand="Overdraft", service="overdraft-dashboard")

# ──────────── Sovereign Observability ────────────────────────────────────────
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(
        service_name="overdraft-dashboard", service_version="77.7.41"
    )
    _obs.init_app(app)
except Exception:
    pass
# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402

    _apex_cp = register_apex_elite(app, "overdraft")
except Exception:  # pragma: no cover
    pass

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Overdraft Hub</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{background:#050810;color:#e6edf3;font-family:'Segoe UI',system-ui,sans-serif;min-height:100vh;display:flex;flex-direction:column}
.topbar{background:#0d1117;border-bottom:1px solid #21262d;padding:0 20px;height:52px;display:flex;align-items:center;justify-content:space-between;position:sticky;top:0;z-index:100}
.topbar-left{display:flex;align-items:center;gap:12px}
.logo{font-size:16px;font-weight:800;color:#ff6b35;letter-spacing:1px}
.logo span{color:#ffd700}
.badge{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;letter-spacing:.5px}
.badge-live{background:#0d2818;color:#3fb950;border:1px solid #1b4332}
.badge-quantum{background:#1a0a3a;color:#a78bfa;border:1px solid #2d1b69}
.badge-expert{background:#1a1a00;color:#ffd700;border:1px solid #3a3a00}
.badge-active{background:#0a2a1a;color:#00ff88;border:1px solid #0a4a2a}
.badge-military{background:#0a1a0a;color:#00ff88;border:1px solid #0a2a0a}
.badge-apex{background:#120a00;color:#ffd700;border:1px solid #2a1a00}
.topbar-right{display:flex;align-items:center;gap:14px;font-size:11px;color:#8b949e}
#live-clock{color:#ff6b35;font-weight:700;font-size:12px;font-variant-numeric:tabular-nums}
.layout{display:flex;flex:1;min-height:0}
.sidebar{width:200px;background:#0d1117;border-right:1px solid #21262d;padding:12px 0;flex-shrink:0;overflow-y:auto;height:calc(100vh - 52px);position:sticky;top:52px}
.sidebar a{display:block;padding:7px 16px;font-size:12px;color:#8b949e;text-decoration:none;transition:all .15s}
.sidebar a:hover,.sidebar a.active{color:#ff6b35;background:#1a0a00;border-left:2px solid #ff6b35;padding-left:14px}
.sidebar .section{padding:8px 16px 4px;font-size:9px;color:#444;font-weight:700;letter-spacing:1px;text-transform:uppercase}
.main{flex:1;padding:20px;overflow-y:auto}
.stats-row{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px;margin-bottom:20px}
.stat-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:14px;position:relative;overflow:hidden}
.stat-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,#ff6b35,#ffd700)}
.label{font-size:10px;color:#8b949e;margin-bottom:4px;font-weight:600;letter-spacing:.5px;text-transform:uppercase}
.value{font-size:22px;font-weight:800;color:#e6edf3;line-height:1.1}
.value.orange{color:#ff6b35}.value.green{color:#3fb950}.value.cyan{color:#00d4ff}.value.gold{color:#ffd700}.value.red{color:#f85149}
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
.dot-green{background:#3fb950}.dot-yellow{background:#e3b341}.dot-red{background:#f85149}.dot-orange{background:#ff6b35}
.quantum-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;margin-top:20px}
.quantum-card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:18px;position:relative;overflow:hidden}
.quantum-card::before{content:'';position:absolute;top:0;left:0;right:0;height:3px;background:linear-gradient(90deg,#ff6b35,#ffd700,#a78bfa,#00d4ff,#00ff88,#ff6b35)}
.quantum-card h3{font-size:12px;font-weight:700;color:#e6edf3;margin-bottom:12px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.q-metric{display:flex;justify-content:space-between;align-items:center;padding:5px 0;border-bottom:1px solid #161b22;font-size:11px}
.q-metric:last-child{border-bottom:none}
.q-label{color:#8b949e;font-weight:600}
.q-val{font-weight:700;text-align:right}.q-green{color:#3fb950}.q-cyan{color:#00d4ff}.q-purple{color:#a78bfa}.q-gold{color:#ffd700}.q-orange{color:#ff6b35}.q-red{color:#f85149}
.badge-quantum{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;background:#1a0a3a;color:#a78bfa;border:1px solid #2d1b69}
.badge-military{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;background:#0a1a0a;color:#00ff88;border:1px solid #0a2a0a}
.badge-apex{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700;background:#120a00;color:#ffd700;border:1px solid #2a1a00}
.util-bar-bg{background:#161b22;border-radius:4px;height:6px;overflow:hidden;margin-top:4px}
.util-bar{height:6px;border-radius:4px;transition:width 1s ease}
#toast-container{position:fixed;bottom:20px;right:20px;z-index:9999;display:flex;flex-direction:column;gap:8px}
.toast{padding:10px 16px;border-radius:8px;font-size:12px;font-weight:600;animation:fadeIn .3s ease;min-width:200px}
.t-ok{background:#0d2818;color:#3fb950;border:1px solid #1b4332}
.t-warn{background:#1a1000;color:#ffd700;border:1px solid #2a2000}
.t-err{background:#1a0808;color:#f85149;border:1px solid #2a0a0a}
@keyframes fadeIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.7}}
.page-footer{background:#0d1117;border-top:1px solid #21262d;padding:12px 20px;display:flex;align-items:center;justify-content:space-between;font-size:10px;color:#444}
.footer-badges{display:flex;gap:8px;flex-wrap:wrap}
.f-badge{padding:2px 8px;border-radius:10px;font-size:9px;font-weight:700}
.orchestration-flow{display:flex;align-items:center;gap:4px;flex-wrap:wrap;margin-top:8px}
.flow-step{background:#0a1628;border:1px solid #1a2a4a;border-radius:4px;padding:4px 8px;font-size:9px;font-weight:700;color:#ff6b35}
.flow-arrow{color:#444;font-size:12px}
</style>
</head>
<body>
<div class="topbar">
  <div class="topbar-left">
    <div class="logo">KORE<span>NET</span> · OVERDRAFT HUB</div>
    <span class="badge badge-live">NO LIVE FEED</span>
    <span class="badge badge-quantum">QUANTUM</span>
    <span class="badge badge-expert">WORLD EXPERT</span>
    <span class="badge badge-military">MIL-SPEC</span>
    <span class="badge badge-apex">GLOBAL APEX</span>
  </div>
  <div class="topbar-right">
    <span>overdraft.korenet.cloud</span>
    <span id="live-clock">--:--:-- UTC</span>
  </div>
</div>
<div class="layout">
<div class="sidebar">
  <div class="section">Dashboard</div>
  <a href="/" class="active">Overdraft Hub</a>
  <div class="section">Facilities</div>
  <a href="/facilities">OD Facilities</a>
  <a href="/drawdowns">Drawdowns</a>
  <a href="/extensions">Extensions</a>
  <a href="/courtesy">Courtesy Deposits</a>
  <div class="section">Governor</div>
  <a href="/governor">Governor Engine</a>
  <a href="/releases">Releases</a>
  <a href="/limits">Limits & Controls</a>
  <div class="section">Risk</div>
  <a href="/credit-risk">Credit Risk</a>
  <a href="/utilization">Utilization</a>
  <a href="/provisions">Provisions</a>
  <div class="section">Operations</div>
  <a href="/reporting">Reporting</a>
  <a href="/audit">Audit</a>
  <div class="section">Ecosystem</div>
  <a href="https://superadmin.korenet.cloud" target="_blank">SuperAdmin</a>
  <a href="https://treasury.korenet.cloud" target="_blank">Treasury</a>
  <a href="https://lick.korenet.cloud" target="_blank">LICK</a>
  <a href="https://settlements.korenet.cloud" target="_blank">Settlements</a>
  <a href="https://sentinel.korenet.cloud" target="_blank">Sentinel</a>
  <a href="https://command.korenet.cloud" target="_blank">Command</a>
  <a href="https://compliance.korenet.cloud" target="_blank">Compliance</a>
  <a href="https://bank.korenet.cloud" target="_blank">Bank Rails</a>
</div>
<div class="main">

<div style="max-width:960px;margin:0 auto">
  <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
    <h1 style="margin:0;font-size:22px;color:#e6edf3">overdraft-dashboard — dashboard</h1>
    <span style="display:inline-block;padding:2px 10px;border-radius:10px;font-size:11px;font-weight:700;letter-spacing:.06em;background:rgba(217,119,6,.15);color:#d97706;border:1px solid #d9770655">UNVERIFIED</span>
  </div>
  <div style="background:#141b2d;border:1px solid #2a3550;border-left:4px solid #d97706;
              border-radius:8px;padding:16px 18px;color:#cbd5e1;font-size:13px;line-height:1.6">
    <p style="margin:0 0 8px 0"><strong style="color:#fbbf24">State: unverified
    — blocked: wired telemetry source.</strong></p>
    <p style="margin:0">No wired telemetry source is wired to this view. Nothing on this page asserts live operational state. Any previously displayed metrics, uptime figures, status badges, volumes, or connectivity indicators were static placeholders and have been removed as non-evidential.</p>
  </div>
  <div style="margin-top:18px"><h2 style="font-size:14px;color:#e6edf3">Real endpoints exposed by this service</h2><table style="width:100%;border-collapse:collapse;margin-top:12px"><thead><tr><th style="text-align:left;font-size:11px;color:#6b7280;padding:4px 6px;border-bottom:1px solid #273045">Endpoint</th><th style="text-align:left;font-size:11px;color:#6b7280;padding:4px 6px;border-bottom:1px solid #273045">Description</th></tr></thead><tbody><tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/overdraft/overview</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/overdraft/facilities</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/overdraft/drawdowns</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/overdraft/releases</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/overdraft/extensions</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/overdraft/courtesy</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/overdraft/limits</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/overdraft/credit-risk</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/overdraft/utilization</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/overdraft/provisions</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/api/overdraft/audit</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/health</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr>
<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">/health/ready</td><td style="font-size:11px;color:#9aa4b2">live service endpoint</td></tr></tbody></table></div>
  <div style="margin-top:18px;font-size:11px;color:#6b7280">
    Service: overdraft-dashboard · Rendered 2026-11-22 17:37:30 UTC
  </div>
</div>
</div>
</div>

<script>
window.OD=window.OD||(function(){
 function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c];});}
 function num(v){if(v==null||v===''||isNaN(v))return '\u2014';try{return Number(v).toLocaleString();}catch(e){return String(v);}}
 function money(v,cur){if(v==null||v===''||isNaN(v))return '\u2014';try{var s=Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});return (cur?cur+' ':'')+s;}catch(e){return String(v);}}
 function pct(v){if(v==null||v===''||isNaN(v))return '\u2014';try{return Number(v).toLocaleString()+'%';}catch(e){return String(v);}}
 function set(id,v){var e=document.getElementById(id);if(e)e.textContent=(v==null||v==='')?'\u2014':v;}
 async function get(u){var r=await fetch(u,{headers:{'Accept':'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);var ct=(r.headers.get('content-type')||'');if(ct.indexOf('json')<0)throw new Error('non-json');return r.json();}
 function note(elId,msg){var e=document.getElementById(elId);if(e)e.innerHTML='<div style="color:#8b949e;padding:14px;line-height:1.6">'+esc(msg)+'</div>';}
 function table(elId,rows,cols,empty){var e=document.getElementById(elId);if(!e)return;if(!rows||!rows.length){note(elId,empty||'No records recorded yet.');return;}var h='<table><thead><tr>'+cols.map(function(c){return '<th>'+esc(c.label)+'</th>';}).join('')+'</tr></thead><tbody>';rows.forEach(function(r){h+='<tr>'+cols.map(function(c){var v=r[c.key];if(c.money)v=money(v,r[c.cur]||r.currency);else if(c.pct)v=pct(v);else if(c.num)v=num(v);else v=(v==null||v==='')?'\u2014':esc(v);return '<td>'+v+'</td>';}).join('')+'</tr>';});h+='</tbody></table>';e.innerHTML=h;}
 async function load(url,onData,failEl){try{var d=await get(url);if(d&&d.db===false){note(failEl,'No live data source connected \u2014 '+(d.reason||'unavailable')+'. Figures are not shown rather than fabricated.');return null;}onData(d);return d;}catch(e){note(failEl,'Live data unavailable: '+esc(e.message));return null;}}
 return {esc:esc,num:num,money:money,pct:pct,set:set,get:get,note:note,table:table,load:load};
})();
</script>

<script>
(function(){
 async function load(){
   await OD.load('/api/overdraft/overview',function(o){
     OD.set('od-total-facilities',OD.num(o.totalFacilities));
     OD.set('od-active-facilities',(o.activeFacilities!=null?o.activeFacilities:'\u2014')+' active');
     OD.set('od-total-exposure',OD.money(o.totalExposure));
     OD.set('od-drawn',OD.money(o.drawnAmount));
     OD.set('od-available',OD.money(o.availableAmount));
     OD.set('od-util',OD.pct(o.utilizationPct));
     OD.set('od-pending',OD.num(o.pendingDrawdowns));
     OD.set('od-holds',OD.num(o.governorHolds));
     OD.set('od-provisions',OD.money(o.provisions));
     var s=document.getElementById('od-source'); if(s){s.textContent='Live';}
   },'od-facilities-body');
   await OD.load('/api/overdraft/facilities',function(d){
     OD.table('od-facilities-body',d.facilities,[
       {key:'facility_ref',label:'Facility'},{key:'client_name',label:'Client'},{key:'bank_name',label:'Bank'},
       {key:'currency',label:'CCY'},{key:'limit_amount',label:'Limit',money:true},{key:'drawn_amount',label:'Drawn',money:true},
       {key:'available_amount',label:'Available',money:true},{key:'utilization_pct',label:'Util',pct:true},
       {key:'expiry_date',label:'Expiry'},{key:'status',label:'Status'}],
       'No overdraft facilities recorded yet. Create one via POST /api/overdraft/facilities.');
   },'od-facilities-body');
 }
 load(); setInterval(load,30000);
})();
</script>
<div class="page-footer">
  <span>KoreNet Overdraft Hub v7.7.8 — Sovereign Production</span>
  <div class="footer-badges">
    <span class="f-badge" style="background:#1a0a00;color:#ff6b35;border:1px solid #2a1a00">WORLD EXPERT</span>
    <span class="f-badge" style="background:#120a00;color:#ffd700;border:1px solid #2a1a00">PRIMEVAL GRANDMASTER</span>
    <span class="f-badge" style="background:#1a0a3a;color:#a78bfa;border:1px solid #2d1b69">QUANTUM AUDIT</span>
    <span class="f-badge" style="background:#0a1a0a;color:#00ff88;border:1px solid #0a2a0a">MIL-SPEC</span>
    <span class="f-badge" style="background:#0a0a1a;color:#00d4ff;border:1px solid #1a2a4a">SOVEREIGN</span>
    <span class="f-badge" style="background:#120a00;color:#ffd700;border:1px solid #2a1a00">GLOBAL APEX</span>
  </div>
</div>
<div id="toast-container"></div>
<script>
function updateClock(){const n=new Date();document.getElementById('live-clock').textContent=n.toUTCString().slice(17,25)+' UTC';}
setInterval(updateClock,1000);updateClock();
function toast(msg,type='ok'){const c=document.getElementById('toast-container');const t=document.createElement('div');t.className='toast t-'+type;t.textContent=msg;c.appendChild(t);setTimeout(()=>t.remove(),4000);}
function filterOD(){const s=document.getElementById('od-search').value.toLowerCase();document.querySelectorAll('.od-row').forEach(r=>{r.style.display=r.textContent.toLowerCase().includes(s)?'':'none';});}
function exportODCSV(){toast('Exporting OD facilities CSV...','ok');}
window.addEventListener('load',()=>{setTimeout(()=>toast('Overdraft Hub online — data source not connected','ok'),800);setTimeout(()=>toast('No live governor feed','warn'),2000);});
fetch('/health').then(r=>r.json()).then(d=>console.log('overdraft-dashboard',d)).catch(e=>console.log(e));
</script>
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>"""


@app.route("/")
def dashboard():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    html = TEMPLATE.replace("__TIMESTAMP__", now)
    return html


def _page(title, active, body_html):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><title>{title} — KoreNet Overdraft</title>
<style>*{{margin:0;padding:0;box-sizing:border-box}}body{{background:#050810;color:#e6edf3;font-family:'Segoe UI',sans-serif}}
.topbar{{background:#0d1117;border-bottom:1px solid #21262d;padding:0 20px;height:52px;display:flex;align-items:center;gap:12px;position:sticky;top:0;z-index:100}}
.logo{{font-size:15px;font-weight:800;color:#ff6b35}}.logo span{{color:#ffd700}}
.layout{{display:flex;min-height:calc(100vh - 52px)}}
.sidebar{{width:200px;background:#0d1117;border-right:1px solid #21262d;padding:12px 0}}
.sidebar a{{display:block;padding:7px 16px;font-size:12px;color:#8b949e;text-decoration:none}}
.sidebar a:hover,.sidebar a.active{{color:#ff6b35;background:#1a0a00;border-left:2px solid #ff6b35;padding-left:14px}}
.sidebar .section{{padding:8px 16px 4px;font-size:9px;color:#444;font-weight:700;letter-spacing:1px;text-transform:uppercase}}
.main{{flex:1;padding:20px}}.page-header{{font-size:18px;font-weight:800;color:#ff6b35;margin-bottom:16px;display:flex;align-items:center;gap:10px}}
.badge{{font-size:9px;padding:2px 8px;border-radius:10px;font-weight:700}}.badge-live{{background:#0d2818;color:#3fb950;border:1px solid #1b4332}}
.stats-row{{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px;margin-bottom:20px}}
.stat-card{{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:14px}}
.label{{font-size:10px;color:#8b949e;margin-bottom:4px;font-weight:600;text-transform:uppercase}}.value{{font-size:22px;font-weight:800;color:#e6edf3}}.value.green{{color:#3fb950}}.value.cyan{{color:#00d4ff}}.value.gold{{color:#ffd700}}
.card{{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:18px;margin-bottom:16px}}
.card h2{{font-size:13px;font-weight:700;color:#e6edf3;margin-bottom:14px;display:flex;align-items:center;gap:8px}}
.dot{{display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:6px}}.dot-green{{background:#3fb950}}.dot-yellow{{background:#e3b341}}.dot-red{{background:#f85149}}
table{{width:100%;border-collapse:collapse;font-size:12px}}th{{text-align:left;padding:8px 10px;color:#8b949e;font-weight:600;font-size:10px;border-bottom:1px solid #21262d}}td{{padding:8px 10px;border-bottom:1px solid #161b22;color:#c9d1d9}}
</style></head><body>
<div class="topbar"><div class="logo">KORE<span>NET</span></div><span style="color:#8b949e;font-size:13px">Overdraft Hub — {title}</span><span style="margin-left:auto;color:#8b949e;font-size:11px">{now}</span></div>
<div class="layout">
<div class="sidebar">
  <div class="section">Dashboard</div><a href="/">Overdraft Hub</a>
  <div class="section">Facilities</div><a href="/facilities" class="{'active' if active=='/facilities' else ''}">OD Facilities</a><a href="/drawdowns" class="{'active' if active=='/drawdowns' else ''}">Drawdowns</a><a href="/extensions" class="{'active' if active=='/extensions' else ''}">Extensions</a><a href="/courtesy" class="{'active' if active=='/courtesy' else ''}">Courtesy Deposits</a>
  <div class="section">Governor</div><a href="/governor" class="{'active' if active=='/governor' else ''}">Governor Engine</a><a href="/releases" class="{'active' if active=='/releases' else ''}">Releases</a><a href="/limits" class="{'active' if active=='/limits' else ''}">Limits</a>
  <div class="section">Operations</div><a href="/reporting" class="{'active' if active=='/reporting' else ''}">Reporting</a><a href="/audit" class="{'active' if active=='/audit' else ''}">Audit</a>
</div>
<div class="main">{body_html}</div></div><style>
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


# ─────────── Overdraft data API (real PostgreSQL, CRM-compatible) ─────────
try:
    import overdraft_data as _odd
except Exception as _odd_exc:  # pragma: no cover
    _odd = None
    app.logger.error("overdraft_data import failed: %s", _odd_exc)


def _od_actor():
    from flask import g

    u = getattr(g, "_auth_user", None) or {}
    return u.get("email") or u.get("name") if isinstance(u, dict) else None


def _od_cid():
    from flask import g

    return getattr(g, "request_id", None)


def _od_down():
    return jsonify({"db": False, "reason": "overdraft_data module unavailable"})


@app.route("/api/overdraft/overview")
def api_od_overview():
    return _od_down() if _odd is None else jsonify(_odd.overview())


@app.route("/api/overdraft/facilities", methods=["GET", "POST"])
def api_od_facilities():
    if _odd is None:
        return _od_down()
    if request.method == "POST":
        return (
            jsonify(
                _odd.create_facility(
                    request.get_json(silent=True) or {}, _od_actor(), _od_cid()
                )
            ),
            201,
        )
    return jsonify(_odd.list_facilities())


@app.route("/api/overdraft/drawdowns", methods=["GET", "POST"])
def api_od_drawdowns():
    if _odd is None:
        return _od_down()
    if request.method == "POST":
        return (
            jsonify(
                _odd.create_drawdown(
                    request.get_json(silent=True) or {}, _od_actor(), _od_cid()
                )
            ),
            201,
        )
    return jsonify(_odd.list_drawdowns())


@app.route("/api/overdraft/releases", methods=["GET"])
def api_od_releases():
    return _od_down() if _odd is None else jsonify(_odd.list_releases())


@app.route("/api/overdraft/extensions", methods=["GET", "POST"])
def api_od_extensions():
    if _odd is None:
        return _od_down()
    if request.method == "POST":
        return (
            jsonify(
                _odd.create_extension(
                    request.get_json(silent=True) or {}, _od_actor(), _od_cid()
                )
            ),
            201,
        )
    return jsonify(_odd.list_extensions())


@app.route("/api/overdraft/courtesy", methods=["GET", "POST"])
def api_od_courtesy():
    if _odd is None:
        return _od_down()
    if request.method == "POST":
        return (
            jsonify(
                _odd.create_courtesy(
                    request.get_json(silent=True) or {}, _od_actor(), _od_cid()
                )
            ),
            201,
        )
    return jsonify(_odd.list_courtesy())


@app.route("/api/overdraft/limits")
def api_od_limits():
    return _od_down() if _odd is None else jsonify(_odd.limits())


@app.route("/api/overdraft/credit-risk")
def api_od_credit_risk():
    return _od_down() if _odd is None else jsonify(_odd.credit_risk())


@app.route("/api/overdraft/utilization")
def api_od_utilization():
    return _od_down() if _odd is None else jsonify(_odd.utilization())


@app.route("/api/overdraft/provisions")
def api_od_provisions():
    return _od_down() if _odd is None else jsonify(_odd.provisions())


@app.route("/api/overdraft/audit")
def api_od_audit():
    return _od_down() if _odd is None else jsonify(_odd.audit_log())


@app.route("/facilities")
def od_page_facilities():
    return _page(
        "Overdraft Facilities",
        "/facilities",
        "<div class=\"page-header\">Overdraft Facilities <span class=\"badge badge-live\">Live</span></div>\n<div class=\"card\"><h2>Overdraft Facilities</h2><div id=\"od-facilities-body\" style=\"overflow-x:auto\">Loading&hellip;</div></div>\n\n<script>\nwindow.OD=window.OD||(function(){\n function esc(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){return ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'})[c];});}\n function num(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString();}catch(e){return String(v);}}\n function money(v,cur){if(v==null||v===''||isNaN(v))return '\\u2014';try{var s=Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});return (cur?cur+' ':'')+s;}catch(e){return String(v);}}\n function pct(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString()+'%';}catch(e){return String(v);}}\n function set(id,v){var e=document.getElementById(id);if(e)e.textContent=(v==null||v==='')?'\\u2014':v;}\n async function get(u){var r=await fetch(u,{headers:{'Accept':'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);var ct=(r.headers.get('content-type')||'');if(ct.indexOf('json')<0)throw new Error('non-json');return r.json();}\n function note(elId,msg){var e=document.getElementById(elId);if(e)e.innerHTML='<div style=\"color:#8b949e;padding:14px;line-height:1.6\">'+esc(msg)+'</div>';}\n function table(elId,rows,cols,empty){var e=document.getElementById(elId);if(!e)return;if(!rows||!rows.length){note(elId,empty||'No records recorded yet.');return;}var h='<table><thead><tr>'+cols.map(function(c){return '<th>'+esc(c.label)+'</th>';}).join('')+'</tr></thead><tbody>';rows.forEach(function(r){h+='<tr>'+cols.map(function(c){var v=r[c.key];if(c.money)v=money(v,r[c.cur]||r.currency);else if(c.pct)v=pct(v);else if(c.num)v=num(v);else v=(v==null||v==='')?'\\u2014':esc(v);return '<td>'+v+'</td>';}).join('')+'</tr>';});h+='</tbody></table>';e.innerHTML=h;}\n async function load(url,onData,failEl){try{var d=await get(url);if(d&&d.db===false){note(failEl,'No live data source connected \\u2014 '+(d.reason||'unavailable')+'. Figures are not shown rather than fabricated.');return null;}onData(d);return d;}catch(e){note(failEl,'Live data unavailable: '+esc(e.message));return null;}}\n return {esc:esc,num:num,money:money,pct:pct,set:set,get:get,note:note,table:table,load:load};\n})();\n</script>\n<script>\n(function(){async function load(){\nawait OD.load('/api/overdraft/facilities',function(d){OD.table('od-facilities-body',d.facilities,[{key:'facility_ref',label:'Facility'},{key:'client_name',label:'Client'},{key:'bank_name',label:'Bank'},{key:'currency',label:'CCY'},{key:'limit_amount',label:'Limit',money:true},{key:'drawn_amount',label:'Drawn',money:true},{key:'available_amount',label:'Available',money:true},{key:'utilization_pct',label:'Util',pct:true},{key:'risk_rating',label:'Risk'},{key:'expiry_date',label:'Expiry'},{key:'status',label:'Status'}],'No overdraft facilities recorded yet.');},'od-facilities-body');\n}load();setInterval(load,30000);})();\n</script>",
    )


@app.route("/drawdowns")
def od_page_drawdowns():
    return _page(
        "Drawdown Requests",
        "/drawdowns",
        "<div class=\"page-header\">Drawdown Requests <span class=\"badge badge-live\">Live</span></div>\n<div class=\"card\"><h2>Drawdown Requests</h2><div id=\"od-drawdowns-body\" style=\"overflow-x:auto\">Loading&hellip;</div></div>\n\n<script>\nwindow.OD=window.OD||(function(){\n function esc(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){return ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'})[c];});}\n function num(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString();}catch(e){return String(v);}}\n function money(v,cur){if(v==null||v===''||isNaN(v))return '\\u2014';try{var s=Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});return (cur?cur+' ':'')+s;}catch(e){return String(v);}}\n function pct(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString()+'%';}catch(e){return String(v);}}\n function set(id,v){var e=document.getElementById(id);if(e)e.textContent=(v==null||v==='')?'\\u2014':v;}\n async function get(u){var r=await fetch(u,{headers:{'Accept':'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);var ct=(r.headers.get('content-type')||'');if(ct.indexOf('json')<0)throw new Error('non-json');return r.json();}\n function note(elId,msg){var e=document.getElementById(elId);if(e)e.innerHTML='<div style=\"color:#8b949e;padding:14px;line-height:1.6\">'+esc(msg)+'</div>';}\n function table(elId,rows,cols,empty){var e=document.getElementById(elId);if(!e)return;if(!rows||!rows.length){note(elId,empty||'No records recorded yet.');return;}var h='<table><thead><tr>'+cols.map(function(c){return '<th>'+esc(c.label)+'</th>';}).join('')+'</tr></thead><tbody>';rows.forEach(function(r){h+='<tr>'+cols.map(function(c){var v=r[c.key];if(c.money)v=money(v,r[c.cur]||r.currency);else if(c.pct)v=pct(v);else if(c.num)v=num(v);else v=(v==null||v==='')?'\\u2014':esc(v);return '<td>'+v+'</td>';}).join('')+'</tr>';});h+='</tbody></table>';e.innerHTML=h;}\n async function load(url,onData,failEl){try{var d=await get(url);if(d&&d.db===false){note(failEl,'No live data source connected \\u2014 '+(d.reason||'unavailable')+'. Figures are not shown rather than fabricated.');return null;}onData(d);return d;}catch(e){note(failEl,'Live data unavailable: '+esc(e.message));return null;}}\n return {esc:esc,num:num,money:money,pct:pct,set:set,get:get,note:note,table:table,load:load};\n})();\n</script>\n<script>\n(function(){async function load(){\nawait OD.load('/api/overdraft/drawdowns',function(d){OD.table('od-drawdowns-body',d.drawdowns,[{key:'drawdown_ref',label:'Request'},{key:'facility_ref',label:'Facility'},{key:'client_name',label:'Client'},{key:'amount',label:'Amount',money:true},{key:'purpose',label:'Purpose'},{key:'governor_status',label:'Governor'},{key:'status',label:'Status'},{key:'requested_at',label:'Requested'}],'No drawdown requests recorded yet.');},'od-drawdowns-body');\n}load();setInterval(load,30000);})();\n</script>",
    )


@app.route("/extensions")
def od_page_extensions():
    return _page(
        "Facility Extensions",
        "/extensions",
        "<div class=\"page-header\">Facility Extensions <span class=\"badge badge-live\">Live</span></div>\n<div class=\"card\"><h2>Facility Extensions</h2><div id=\"od-extensions-body\" style=\"overflow-x:auto\">Loading&hellip;</div></div>\n\n<script>\nwindow.OD=window.OD||(function(){\n function esc(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){return ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'})[c];});}\n function num(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString();}catch(e){return String(v);}}\n function money(v,cur){if(v==null||v===''||isNaN(v))return '\\u2014';try{var s=Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});return (cur?cur+' ':'')+s;}catch(e){return String(v);}}\n function pct(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString()+'%';}catch(e){return String(v);}}\n function set(id,v){var e=document.getElementById(id);if(e)e.textContent=(v==null||v==='')?'\\u2014':v;}\n async function get(u){var r=await fetch(u,{headers:{'Accept':'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);var ct=(r.headers.get('content-type')||'');if(ct.indexOf('json')<0)throw new Error('non-json');return r.json();}\n function note(elId,msg){var e=document.getElementById(elId);if(e)e.innerHTML='<div style=\"color:#8b949e;padding:14px;line-height:1.6\">'+esc(msg)+'</div>';}\n function table(elId,rows,cols,empty){var e=document.getElementById(elId);if(!e)return;if(!rows||!rows.length){note(elId,empty||'No records recorded yet.');return;}var h='<table><thead><tr>'+cols.map(function(c){return '<th>'+esc(c.label)+'</th>';}).join('')+'</tr></thead><tbody>';rows.forEach(function(r){h+='<tr>'+cols.map(function(c){var v=r[c.key];if(c.money)v=money(v,r[c.cur]||r.currency);else if(c.pct)v=pct(v);else if(c.num)v=num(v);else v=(v==null||v==='')?'\\u2014':esc(v);return '<td>'+v+'</td>';}).join('')+'</tr>';});h+='</tbody></table>';e.innerHTML=h;}\n async function load(url,onData,failEl){try{var d=await get(url);if(d&&d.db===false){note(failEl,'No live data source connected \\u2014 '+(d.reason||'unavailable')+'. Figures are not shown rather than fabricated.');return null;}onData(d);return d;}catch(e){note(failEl,'Live data unavailable: '+esc(e.message));return null;}}\n return {esc:esc,num:num,money:money,pct:pct,set:set,get:get,note:note,table:table,load:load};\n})();\n</script>\n<script>\n(function(){async function load(){\nawait OD.load('/api/overdraft/extensions',function(d){OD.table('od-extensions-body',d.extensions,[{key:'extension_ref',label:'Extension'},{key:'facility_ref',label:'Facility'},{key:'client_name',label:'Client'},{key:'old_limit',label:'Old Limit',money:true},{key:'new_limit',label:'New Limit',money:true},{key:'old_expiry',label:'Old Expiry'},{key:'new_expiry',label:'New Expiry'},{key:'status',label:'Status'}],'No facility extensions recorded yet.');},'od-extensions-body');\n}load();setInterval(load,30000);})();\n</script>",
    )


@app.route("/courtesy")
def od_page_courtesy():
    return _page(
        "Courtesy Deposits",
        "/courtesy",
        "<div class=\"page-header\">Courtesy Deposits <span class=\"badge badge-live\">Live</span></div>\n<div class=\"card\"><h2>Courtesy Deposits</h2><div id=\"od-courtesy-body\" style=\"overflow-x:auto\">Loading&hellip;</div></div>\n\n<script>\nwindow.OD=window.OD||(function(){\n function esc(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){return ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'})[c];});}\n function num(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString();}catch(e){return String(v);}}\n function money(v,cur){if(v==null||v===''||isNaN(v))return '\\u2014';try{var s=Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});return (cur?cur+' ':'')+s;}catch(e){return String(v);}}\n function pct(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString()+'%';}catch(e){return String(v);}}\n function set(id,v){var e=document.getElementById(id);if(e)e.textContent=(v==null||v==='')?'\\u2014':v;}\n async function get(u){var r=await fetch(u,{headers:{'Accept':'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);var ct=(r.headers.get('content-type')||'');if(ct.indexOf('json')<0)throw new Error('non-json');return r.json();}\n function note(elId,msg){var e=document.getElementById(elId);if(e)e.innerHTML='<div style=\"color:#8b949e;padding:14px;line-height:1.6\">'+esc(msg)+'</div>';}\n function table(elId,rows,cols,empty){var e=document.getElementById(elId);if(!e)return;if(!rows||!rows.length){note(elId,empty||'No records recorded yet.');return;}var h='<table><thead><tr>'+cols.map(function(c){return '<th>'+esc(c.label)+'</th>';}).join('')+'</tr></thead><tbody>';rows.forEach(function(r){h+='<tr>'+cols.map(function(c){var v=r[c.key];if(c.money)v=money(v,r[c.cur]||r.currency);else if(c.pct)v=pct(v);else if(c.num)v=num(v);else v=(v==null||v==='')?'\\u2014':esc(v);return '<td>'+v+'</td>';}).join('')+'</tr>';});h+='</tbody></table>';e.innerHTML=h;}\n async function load(url,onData,failEl){try{var d=await get(url);if(d&&d.db===false){note(failEl,'No live data source connected \\u2014 '+(d.reason||'unavailable')+'. Figures are not shown rather than fabricated.');return null;}onData(d);return d;}catch(e){note(failEl,'Live data unavailable: '+esc(e.message));return null;}}\n return {esc:esc,num:num,money:money,pct:pct,set:set,get:get,note:note,table:table,load:load};\n})();\n</script>\n<script>\n(function(){async function load(){\nawait OD.load('/api/overdraft/courtesy',function(d){OD.table('od-courtesy-body',d.deposits,[{key:'deposit_ref',label:'Deposit'},{key:'facility_ref',label:'Facility'},{key:'client_name',label:'Client'},{key:'amount',label:'Amount',money:true},{key:'purpose',label:'Purpose'},{key:'status',label:'Status'},{key:'created_at',label:'Recorded'}],'No courtesy deposits recorded yet.');},'od-courtesy-body');\n}load();setInterval(load,30000);})();\n</script>",
    )


@app.route("/governor")
def od_page_governor():
    return _page(
        "Governor Engine",
        "/governor",
        "<div class=\"page-header\">Governor Engine <span class=\"badge badge-live\">Live</span></div>\n<div class=\"card\"><h2>Governor Engine</h2><div id=\"od-governor-body\" style=\"overflow-x:auto\">Loading&hellip;</div></div>\n\n<script>\nwindow.OD=window.OD||(function(){\n function esc(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){return ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'})[c];});}\n function num(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString();}catch(e){return String(v);}}\n function money(v,cur){if(v==null||v===''||isNaN(v))return '\\u2014';try{var s=Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});return (cur?cur+' ':'')+s;}catch(e){return String(v);}}\n function pct(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString()+'%';}catch(e){return String(v);}}\n function set(id,v){var e=document.getElementById(id);if(e)e.textContent=(v==null||v==='')?'\\u2014':v;}\n async function get(u){var r=await fetch(u,{headers:{'Accept':'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);var ct=(r.headers.get('content-type')||'');if(ct.indexOf('json')<0)throw new Error('non-json');return r.json();}\n function note(elId,msg){var e=document.getElementById(elId);if(e)e.innerHTML='<div style=\"color:#8b949e;padding:14px;line-height:1.6\">'+esc(msg)+'</div>';}\n function table(elId,rows,cols,empty){var e=document.getElementById(elId);if(!e)return;if(!rows||!rows.length){note(elId,empty||'No records recorded yet.');return;}var h='<table><thead><tr>'+cols.map(function(c){return '<th>'+esc(c.label)+'</th>';}).join('')+'</tr></thead><tbody>';rows.forEach(function(r){h+='<tr>'+cols.map(function(c){var v=r[c.key];if(c.money)v=money(v,r[c.cur]||r.currency);else if(c.pct)v=pct(v);else if(c.num)v=num(v);else v=(v==null||v==='')?'\\u2014':esc(v);return '<td>'+v+'</td>';}).join('')+'</tr>';});h+='</tbody></table>';e.innerHTML=h;}\n async function load(url,onData,failEl){try{var d=await get(url);if(d&&d.db===false){note(failEl,'No live data source connected \\u2014 '+(d.reason||'unavailable')+'. Figures are not shown rather than fabricated.');return null;}onData(d);return d;}catch(e){note(failEl,'Live data unavailable: '+esc(e.message));return null;}}\n return {esc:esc,num:num,money:money,pct:pct,set:set,get:get,note:note,table:table,load:load};\n})();\n</script>\n<script>\n(function(){async function load(){\nawait OD.load('/api/overdraft/drawdowns',function(d){var g=(d.drawdowns||[]).filter(function(x){return x.status==='PENDING_GOV'||x.governor_status==='PENDING';});OD.table('od-governor-body',g,[{key:'drawdown_ref',label:'Request'},{key:'facility_ref',label:'Facility'},{key:'amount',label:'Amount',money:true},{key:'governor_status',label:'Governor'},{key:'status',label:'Status'},{key:'requested_at',label:'Requested'}],'No drawdowns awaiting governor authorisation.');},'od-governor-body');\n}load();setInterval(load,30000);})();\n</script>",
    )


@app.route("/releases")
def od_page_releases():
    return _page(
        "Governor Releases",
        "/releases",
        "<div class=\"page-header\">Governor Releases <span class=\"badge badge-live\">Live</span></div>\n<div class=\"card\"><h2>Governor Releases</h2><div id=\"od-releases-body\" style=\"overflow-x:auto\">Loading&hellip;</div></div>\n\n<script>\nwindow.OD=window.OD||(function(){\n function esc(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){return ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'})[c];});}\n function num(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString();}catch(e){return String(v);}}\n function money(v,cur){if(v==null||v===''||isNaN(v))return '\\u2014';try{var s=Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});return (cur?cur+' ':'')+s;}catch(e){return String(v);}}\n function pct(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString()+'%';}catch(e){return String(v);}}\n function set(id,v){var e=document.getElementById(id);if(e)e.textContent=(v==null||v==='')?'\\u2014':v;}\n async function get(u){var r=await fetch(u,{headers:{'Accept':'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);var ct=(r.headers.get('content-type')||'');if(ct.indexOf('json')<0)throw new Error('non-json');return r.json();}\n function note(elId,msg){var e=document.getElementById(elId);if(e)e.innerHTML='<div style=\"color:#8b949e;padding:14px;line-height:1.6\">'+esc(msg)+'</div>';}\n function table(elId,rows,cols,empty){var e=document.getElementById(elId);if(!e)return;if(!rows||!rows.length){note(elId,empty||'No records recorded yet.');return;}var h='<table><thead><tr>'+cols.map(function(c){return '<th>'+esc(c.label)+'</th>';}).join('')+'</tr></thead><tbody>';rows.forEach(function(r){h+='<tr>'+cols.map(function(c){var v=r[c.key];if(c.money)v=money(v,r[c.cur]||r.currency);else if(c.pct)v=pct(v);else if(c.num)v=num(v);else v=(v==null||v==='')?'\\u2014':esc(v);return '<td>'+v+'</td>';}).join('')+'</tr>';});h+='</tbody></table>';e.innerHTML=h;}\n async function load(url,onData,failEl){try{var d=await get(url);if(d&&d.db===false){note(failEl,'No live data source connected \\u2014 '+(d.reason||'unavailable')+'. Figures are not shown rather than fabricated.');return null;}onData(d);return d;}catch(e){note(failEl,'Live data unavailable: '+esc(e.message));return null;}}\n return {esc:esc,num:num,money:money,pct:pct,set:set,get:get,note:note,table:table,load:load};\n})();\n</script>\n<script>\n(function(){async function load(){\nawait OD.load('/api/overdraft/releases',function(d){OD.table('od-releases-body',d.releases,[{key:'release_ref',label:'Release'},{key:'facility_ref',label:'Facility'},{key:'drawdown_ref',label:'Drawdown'},{key:'amount',label:'Amount',money:true},{key:'auth_level',label:'Auth Level'},{key:'lick_signature',label:'LICK Sig'},{key:'status',label:'Status'},{key:'released_at',label:'Released'}],'No governor releases recorded yet.');},'od-releases-body');\n}load();setInterval(load,30000);})();\n</script>",
    )


@app.route("/limits")
def od_page_limits():
    return _page(
        "Limits & Controls",
        "/limits",
        "<div class=\"page-header\">Limits & Controls <span class=\"badge badge-live\">Live</span></div>\n<div class=\"card\"><h2>Limits & Controls</h2><div id=\"od-limits-body\" style=\"overflow-x:auto\">Loading&hellip;</div></div>\n\n<script>\nwindow.OD=window.OD||(function(){\n function esc(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){return ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'})[c];});}\n function num(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString();}catch(e){return String(v);}}\n function money(v,cur){if(v==null||v===''||isNaN(v))return '\\u2014';try{var s=Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});return (cur?cur+' ':'')+s;}catch(e){return String(v);}}\n function pct(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString()+'%';}catch(e){return String(v);}}\n function set(id,v){var e=document.getElementById(id);if(e)e.textContent=(v==null||v==='')?'\\u2014':v;}\n async function get(u){var r=await fetch(u,{headers:{'Accept':'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);var ct=(r.headers.get('content-type')||'');if(ct.indexOf('json')<0)throw new Error('non-json');return r.json();}\n function note(elId,msg){var e=document.getElementById(elId);if(e)e.innerHTML='<div style=\"color:#8b949e;padding:14px;line-height:1.6\">'+esc(msg)+'</div>';}\n function table(elId,rows,cols,empty){var e=document.getElementById(elId);if(!e)return;if(!rows||!rows.length){note(elId,empty||'No records recorded yet.');return;}var h='<table><thead><tr>'+cols.map(function(c){return '<th>'+esc(c.label)+'</th>';}).join('')+'</tr></thead><tbody>';rows.forEach(function(r){h+='<tr>'+cols.map(function(c){var v=r[c.key];if(c.money)v=money(v,r[c.cur]||r.currency);else if(c.pct)v=pct(v);else if(c.num)v=num(v);else v=(v==null||v==='')?'\\u2014':esc(v);return '<td>'+v+'</td>';}).join('')+'</tr>';});h+='</tbody></table>';e.innerHTML=h;}\n async function load(url,onData,failEl){try{var d=await get(url);if(d&&d.db===false){note(failEl,'No live data source connected \\u2014 '+(d.reason||'unavailable')+'. Figures are not shown rather than fabricated.');return null;}onData(d);return d;}catch(e){note(failEl,'Live data unavailable: '+esc(e.message));return null;}}\n return {esc:esc,num:num,money:money,pct:pct,set:set,get:get,note:note,table:table,load:load};\n})();\n</script>\n<script>\n(function(){async function load(){\nawait OD.load('/api/overdraft/limits',function(d){OD.table('od-limits-body',d.limits,[{key:'facility_ref',label:'Facility'},{key:'client_name',label:'Client'},{key:'currency',label:'CCY'},{key:'limit_amount',label:'Limit',money:true},{key:'drawn_amount',label:'Drawn',money:true},{key:'headroom',label:'Headroom',money:true},{key:'utilization_pct',label:'Utilization',pct:true},{key:'status',label:'Status'}],'No facility limits recorded yet.');},'od-limits-body');\n}load();setInterval(load,30000);})();\n</script>",
    )


@app.route("/credit-risk")
def od_page_credit_risk():
    return _page(
        "Credit Risk",
        "/credit-risk",
        "<div class=\"page-header\">Credit Risk <span class=\"badge badge-live\">Live</span></div>\n<div class=\"card\"><h2>Credit Risk</h2><div id=\"od-creditrisk-body\" style=\"overflow-x:auto\">Loading&hellip;</div></div>\n\n<script>\nwindow.OD=window.OD||(function(){\n function esc(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){return ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'})[c];});}\n function num(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString();}catch(e){return String(v);}}\n function money(v,cur){if(v==null||v===''||isNaN(v))return '\\u2014';try{var s=Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});return (cur?cur+' ':'')+s;}catch(e){return String(v);}}\n function pct(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString()+'%';}catch(e){return String(v);}}\n function set(id,v){var e=document.getElementById(id);if(e)e.textContent=(v==null||v==='')?'\\u2014':v;}\n async function get(u){var r=await fetch(u,{headers:{'Accept':'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);var ct=(r.headers.get('content-type')||'');if(ct.indexOf('json')<0)throw new Error('non-json');return r.json();}\n function note(elId,msg){var e=document.getElementById(elId);if(e)e.innerHTML='<div style=\"color:#8b949e;padding:14px;line-height:1.6\">'+esc(msg)+'</div>';}\n function table(elId,rows,cols,empty){var e=document.getElementById(elId);if(!e)return;if(!rows||!rows.length){note(elId,empty||'No records recorded yet.');return;}var h='<table><thead><tr>'+cols.map(function(c){return '<th>'+esc(c.label)+'</th>';}).join('')+'</tr></thead><tbody>';rows.forEach(function(r){h+='<tr>'+cols.map(function(c){var v=r[c.key];if(c.money)v=money(v,r[c.cur]||r.currency);else if(c.pct)v=pct(v);else if(c.num)v=num(v);else v=(v==null||v==='')?'\\u2014':esc(v);return '<td>'+v+'</td>';}).join('')+'</tr>';});h+='</tbody></table>';e.innerHTML=h;}\n async function load(url,onData,failEl){try{var d=await get(url);if(d&&d.db===false){note(failEl,'No live data source connected \\u2014 '+(d.reason||'unavailable')+'. Figures are not shown rather than fabricated.');return null;}onData(d);return d;}catch(e){note(failEl,'Live data unavailable: '+esc(e.message));return null;}}\n return {esc:esc,num:num,money:money,pct:pct,set:set,get:get,note:note,table:table,load:load};\n})();\n</script>\n<script>\n(function(){async function load(){\nawait OD.load('/api/overdraft/credit-risk',function(d){OD.table('od-creditrisk-body',d.ratings,[{key:'risk_rating',label:'Rating'},{key:'facilities',label:'Facilities',num:true},{key:'exposure',label:'Exposure',money:true},{key:'provisions',label:'Provisions',money:true}],'No rated facilities yet.');},'od-creditrisk-body');\n}load();setInterval(load,30000);})();\n</script>",
    )


@app.route("/utilization")
def od_page_utilization():
    return _page(
        "Utilization",
        "/utilization",
        "<div class=\"page-header\">Utilization <span class=\"badge badge-live\">Live</span></div>\n<div class=\"card\"><h2>Utilization</h2><div id=\"od-utilization-body\" style=\"overflow-x:auto\">Loading&hellip;</div></div>\n\n<script>\nwindow.OD=window.OD||(function(){\n function esc(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){return ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'})[c];});}\n function num(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString();}catch(e){return String(v);}}\n function money(v,cur){if(v==null||v===''||isNaN(v))return '\\u2014';try{var s=Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});return (cur?cur+' ':'')+s;}catch(e){return String(v);}}\n function pct(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString()+'%';}catch(e){return String(v);}}\n function set(id,v){var e=document.getElementById(id);if(e)e.textContent=(v==null||v==='')?'\\u2014':v;}\n async function get(u){var r=await fetch(u,{headers:{'Accept':'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);var ct=(r.headers.get('content-type')||'');if(ct.indexOf('json')<0)throw new Error('non-json');return r.json();}\n function note(elId,msg){var e=document.getElementById(elId);if(e)e.innerHTML='<div style=\"color:#8b949e;padding:14px;line-height:1.6\">'+esc(msg)+'</div>';}\n function table(elId,rows,cols,empty){var e=document.getElementById(elId);if(!e)return;if(!rows||!rows.length){note(elId,empty||'No records recorded yet.');return;}var h='<table><thead><tr>'+cols.map(function(c){return '<th>'+esc(c.label)+'</th>';}).join('')+'</tr></thead><tbody>';rows.forEach(function(r){h+='<tr>'+cols.map(function(c){var v=r[c.key];if(c.money)v=money(v,r[c.cur]||r.currency);else if(c.pct)v=pct(v);else if(c.num)v=num(v);else v=(v==null||v==='')?'\\u2014':esc(v);return '<td>'+v+'</td>';}).join('')+'</tr>';});h+='</tbody></table>';e.innerHTML=h;}\n async function load(url,onData,failEl){try{var d=await get(url);if(d&&d.db===false){note(failEl,'No live data source connected \\u2014 '+(d.reason||'unavailable')+'. Figures are not shown rather than fabricated.');return null;}onData(d);return d;}catch(e){note(failEl,'Live data unavailable: '+esc(e.message));return null;}}\n return {esc:esc,num:num,money:money,pct:pct,set:set,get:get,note:note,table:table,load:load};\n})();\n</script>\n<script>\n(function(){async function load(){\nawait OD.load('/api/overdraft/utilization',function(d){OD.table('od-utilization-body',d.facilities,[{key:'facility_ref',label:'Facility'},{key:'client_name',label:'Client'},{key:'utilization_pct',label:'Utilization',pct:true}],'No facilities to compute utilization.');},'od-utilization-body');\n}load();setInterval(load,30000);})();\n</script>",
    )


@app.route("/provisions")
def od_page_provisions():
    return _page(
        "Provisions",
        "/provisions",
        "<div class=\"page-header\">Provisions <span class=\"badge badge-live\">Live</span></div>\n<div class=\"card\"><h2>Provisions</h2><div id=\"od-provisions-body\" style=\"overflow-x:auto\">Loading&hellip;</div></div>\n\n<script>\nwindow.OD=window.OD||(function(){\n function esc(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){return ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'})[c];});}\n function num(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString();}catch(e){return String(v);}}\n function money(v,cur){if(v==null||v===''||isNaN(v))return '\\u2014';try{var s=Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});return (cur?cur+' ':'')+s;}catch(e){return String(v);}}\n function pct(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString()+'%';}catch(e){return String(v);}}\n function set(id,v){var e=document.getElementById(id);if(e)e.textContent=(v==null||v==='')?'\\u2014':v;}\n async function get(u){var r=await fetch(u,{headers:{'Accept':'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);var ct=(r.headers.get('content-type')||'');if(ct.indexOf('json')<0)throw new Error('non-json');return r.json();}\n function note(elId,msg){var e=document.getElementById(elId);if(e)e.innerHTML='<div style=\"color:#8b949e;padding:14px;line-height:1.6\">'+esc(msg)+'</div>';}\n function table(elId,rows,cols,empty){var e=document.getElementById(elId);if(!e)return;if(!rows||!rows.length){note(elId,empty||'No records recorded yet.');return;}var h='<table><thead><tr>'+cols.map(function(c){return '<th>'+esc(c.label)+'</th>';}).join('')+'</tr></thead><tbody>';rows.forEach(function(r){h+='<tr>'+cols.map(function(c){var v=r[c.key];if(c.money)v=money(v,r[c.cur]||r.currency);else if(c.pct)v=pct(v);else if(c.num)v=num(v);else v=(v==null||v==='')?'\\u2014':esc(v);return '<td>'+v+'</td>';}).join('')+'</tr>';});h+='</tbody></table>';e.innerHTML=h;}\n async function load(url,onData,failEl){try{var d=await get(url);if(d&&d.db===false){note(failEl,'No live data source connected \\u2014 '+(d.reason||'unavailable')+'. Figures are not shown rather than fabricated.');return null;}onData(d);return d;}catch(e){note(failEl,'Live data unavailable: '+esc(e.message));return null;}}\n return {esc:esc,num:num,money:money,pct:pct,set:set,get:get,note:note,table:table,load:load};\n})();\n</script>\n<script>\n(function(){async function load(){\nawait OD.load('/api/overdraft/provisions',function(d){OD.table('od-provisions-body',d.provisions,[{key:'facility_ref',label:'Facility'},{key:'client_name',label:'Client'},{key:'currency',label:'CCY'},{key:'limit_amount',label:'Limit',money:true},{key:'provision_amount',label:'Provision',money:true},{key:'risk_rating',label:'Risk'},{key:'status',label:'Status'}],'No credit-loss provisions recorded yet.');},'od-provisions-body');\n}load();setInterval(load,30000);})();\n</script>",
    )


@app.route("/reporting")
def od_page_reporting():
    return _page(
        "Reporting",
        "/reporting",
        "<div class=\"page-header\">Reporting <span class=\"badge badge-live\">Live</span></div>\n<div class=\"card\"><h2>Reporting</h2><div id=\"od-reporting-body\" style=\"overflow-x:auto\">Loading&hellip;</div></div>\n\n<script>\nwindow.OD=window.OD||(function(){\n function esc(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){return ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'})[c];});}\n function num(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString();}catch(e){return String(v);}}\n function money(v,cur){if(v==null||v===''||isNaN(v))return '\\u2014';try{var s=Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});return (cur?cur+' ':'')+s;}catch(e){return String(v);}}\n function pct(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString()+'%';}catch(e){return String(v);}}\n function set(id,v){var e=document.getElementById(id);if(e)e.textContent=(v==null||v==='')?'\\u2014':v;}\n async function get(u){var r=await fetch(u,{headers:{'Accept':'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);var ct=(r.headers.get('content-type')||'');if(ct.indexOf('json')<0)throw new Error('non-json');return r.json();}\n function note(elId,msg){var e=document.getElementById(elId);if(e)e.innerHTML='<div style=\"color:#8b949e;padding:14px;line-height:1.6\">'+esc(msg)+'</div>';}\n function table(elId,rows,cols,empty){var e=document.getElementById(elId);if(!e)return;if(!rows||!rows.length){note(elId,empty||'No records recorded yet.');return;}var h='<table><thead><tr>'+cols.map(function(c){return '<th>'+esc(c.label)+'</th>';}).join('')+'</tr></thead><tbody>';rows.forEach(function(r){h+='<tr>'+cols.map(function(c){var v=r[c.key];if(c.money)v=money(v,r[c.cur]||r.currency);else if(c.pct)v=pct(v);else if(c.num)v=num(v);else v=(v==null||v==='')?'\\u2014':esc(v);return '<td>'+v+'</td>';}).join('')+'</tr>';});h+='</tbody></table>';e.innerHTML=h;}\n async function load(url,onData,failEl){try{var d=await get(url);if(d&&d.db===false){note(failEl,'No live data source connected \\u2014 '+(d.reason||'unavailable')+'. Figures are not shown rather than fabricated.');return null;}onData(d);return d;}catch(e){note(failEl,'Live data unavailable: '+esc(e.message));return null;}}\n return {esc:esc,num:num,money:money,pct:pct,set:set,get:get,note:note,table:table,load:load};\n})();\n</script>\n<script>\n(function(){async function load(){\nawait OD.load('/api/overdraft/overview',function(o){var rows=[{metric:'Total Facilities',value:o.totalFacilities},{metric:'Active Facilities',value:o.activeFacilities},{metric:'Total Exposure',value:o.totalExposure},{metric:'Drawn',value:o.drawnAmount},{metric:'Available',value:o.availableAmount},{metric:'Utilization %',value:o.utilizationPct},{metric:'Pending Drawdowns',value:o.pendingDrawdowns},{metric:'Governor Holds',value:o.governorHolds},{metric:'Provisions',value:o.provisions}];OD.table('od-reporting-body',rows,[{key:'metric',label:'Metric'},{key:'value',label:'Value'}],'No data to report.');},'od-reporting-body');\n}load();setInterval(load,30000);})();\n</script>",
    )


@app.route("/audit")
def od_page_audit():
    return _page(
        "Audit Trail",
        "/audit",
        "<div class=\"page-header\">Audit Trail <span class=\"badge badge-live\">Live</span></div>\n<div class=\"card\"><h2>Audit Trail</h2><div id=\"od-audit-body\" style=\"overflow-x:auto\">Loading&hellip;</div></div>\n\n<script>\nwindow.OD=window.OD||(function(){\n function esc(s){return String(s==null?'':s).replace(/[&<>\"']/g,function(c){return ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'})[c];});}\n function num(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString();}catch(e){return String(v);}}\n function money(v,cur){if(v==null||v===''||isNaN(v))return '\\u2014';try{var s=Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});return (cur?cur+' ':'')+s;}catch(e){return String(v);}}\n function pct(v){if(v==null||v===''||isNaN(v))return '\\u2014';try{return Number(v).toLocaleString()+'%';}catch(e){return String(v);}}\n function set(id,v){var e=document.getElementById(id);if(e)e.textContent=(v==null||v==='')?'\\u2014':v;}\n async function get(u){var r=await fetch(u,{headers:{'Accept':'application/json'}});if(!r.ok)throw new Error('HTTP '+r.status);var ct=(r.headers.get('content-type')||'');if(ct.indexOf('json')<0)throw new Error('non-json');return r.json();}\n function note(elId,msg){var e=document.getElementById(elId);if(e)e.innerHTML='<div style=\"color:#8b949e;padding:14px;line-height:1.6\">'+esc(msg)+'</div>';}\n function table(elId,rows,cols,empty){var e=document.getElementById(elId);if(!e)return;if(!rows||!rows.length){note(elId,empty||'No records recorded yet.');return;}var h='<table><thead><tr>'+cols.map(function(c){return '<th>'+esc(c.label)+'</th>';}).join('')+'</tr></thead><tbody>';rows.forEach(function(r){h+='<tr>'+cols.map(function(c){var v=r[c.key];if(c.money)v=money(v,r[c.cur]||r.currency);else if(c.pct)v=pct(v);else if(c.num)v=num(v);else v=(v==null||v==='')?'\\u2014':esc(v);return '<td>'+v+'</td>';}).join('')+'</tr>';});h+='</tbody></table>';e.innerHTML=h;}\n async function load(url,onData,failEl){try{var d=await get(url);if(d&&d.db===false){note(failEl,'No live data source connected \\u2014 '+(d.reason||'unavailable')+'. Figures are not shown rather than fabricated.');return null;}onData(d);return d;}catch(e){note(failEl,'Live data unavailable: '+esc(e.message));return null;}}\n return {esc:esc,num:num,money:money,pct:pct,set:set,get:get,note:note,table:table,load:load};\n})();\n</script>\n<script>\n(function(){async function load(){\nawait OD.load('/api/overdraft/audit',function(d){OD.table('od-audit-body',d.events,[{key:'created_at',label:'Time'},{key:'entity_type',label:'Entity'},{key:'entity_ref',label:'Ref'},{key:'action',label:'Action'},{key:'actor',label:'Actor'},{key:'correlation_id',label:'CorrelationId'}],'No audit events recorded yet.');},'od-audit-body');\n}load();setInterval(load,30000);})();\n</script>",
    )


@app.route("/health")
def health():
    return jsonify(truth_panel.process_health('overdraft-dashboard'))


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": 'overdraft-dashboard', "scope": "process_only", "checks": {}, "blocked": None})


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
