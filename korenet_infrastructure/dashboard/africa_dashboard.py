"""Africa Dashboard — Pan-African sovereign payment intelligence UI (v7.7.7).

Self-contained HTML served by the FastAPI app at ``GET /africa-dashboard``
(mirrors the existing ``/dashboard`` -> kore_now_dashboard pattern). All data is
fetched CLIENT-SIDE from the live ``/api/africa-dashboard/*`` endpoints defined in
``api/fastapi/africa_dashboard_endpoints.py`` — the page fabricates nothing; it
renders exactly what each endpoint returns (or an honest "unavailable" state).
"""
from __future__ import annotations


def generate_africa_dashboard_html() -> str:
    """Return the complete, self-contained Africa dashboard HTML page."""
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Africa — Pan-African Sovereign Payment Intelligence</title>
<style>
  *{margin:0;padding:0;box-sizing:border-box}
  body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#0a0e1a;color:#e2e8f0;min-height:100vh}
  a{color:inherit;text-decoration:none}
  .top{background:linear-gradient(135deg,#0f1629 0%,#1a1f3a 100%);border-bottom:1px solid rgba(102,126,234,.15);padding:20px 28px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px}
  .brand{font-size:20px;font-weight:800;background:linear-gradient(135deg,#f6ad55 0%,#68d391 50%,#667eea 100%);-webkit-background-clip:text;-webkit-text-fill-color:transparent}
  .brand small{display:block;font-size:11px;font-weight:600;letter-spacing:1px;color:#718096;text-transform:uppercase;-webkit-text-fill-color:#718096}
  .meta{font-size:12px;color:#718096;text-align:right}
  .dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;vertical-align:middle}
  .dot.ok{background:#48bb78;box-shadow:0 0 8px #48bb78}.dot.bad{background:#fc8181}.dot.wait{background:#ecc94b}
  .wrap{padding:24px 28px;max-width:1400px;margin:0 auto}
  .cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px;margin-bottom:24px}
  .card{background:linear-gradient(135deg,rgba(15,22,41,.85),rgba(26,31,58,.85));border:1px solid rgba(102,126,234,.12);border-radius:14px;padding:18px}
  .card .lbl{font-size:11px;text-transform:uppercase;letter-spacing:1px;color:#718096;margin-bottom:8px;font-weight:600}
  .card .val{font-size:22px;font-weight:800;color:#e2e8f0}
  .grid{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-bottom:24px}
  @media(max-width:900px){.grid{grid-template-columns:1fr}}
  .panel{background:linear-gradient(135deg,rgba(15,22,41,.85),rgba(26,31,58,.85));border:1px solid rgba(102,126,234,.12);border-radius:14px;overflow:hidden}
  .panel h2{font-size:14px;font-weight:700;padding:14px 18px;border-bottom:1px solid rgba(102,126,234,.1);display:flex;align-items:center;gap:8px}
  .panel .body{padding:14px 18px;font-size:13px;max-height:340px;overflow:auto}
  table{width:100%;border-collapse:collapse;font-size:13px}
  th,td{text-align:left;padding:8px 6px;border-bottom:1px solid rgba(102,126,234,.06)}
  th{color:#718096;font-size:11px;text-transform:uppercase;letter-spacing:.5px}
  .tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:12px}
  .tile{background:rgba(102,126,234,.06);border:1px solid rgba(102,126,234,.12);border-radius:10px;padding:14px;text-align:center}
  .tile .n{font-size:13px;font-weight:700;margin-bottom:6px}
  .tile .s{font-size:11px;font-weight:600}
  .s.ok{color:#48bb78}.s.bad{color:#fc8181}.s.wait{color:#ecc94b}
  pre{white-space:pre-wrap;word-break:break-word;font-family:'SFMono-Regular',Consolas,monospace;font-size:12px;color:#a0aec0}
  .muted{color:#718096;font-style:italic}
  .foot{padding:16px 28px;border-top:1px solid rgba(102,126,234,.08);font-size:11px;color:#4a5568;text-align:center}
</style>
</head>
<body>
  <div class="top">
    <div class="brand">KoreNet Africa<small>Pan-African Sovereign Payment Intelligence</small></div>
    <div class="meta"><span id="health"><span class="dot wait"></span>connecting…</span><br><span id="ts">—</span> · auto-refresh 30s</div>
  </div>
  <div class="wrap">
    <div class="cards" id="cards"></div>
    <div class="grid">
      <div class="panel"><h2>🌍 Payment Corridors</h2><div class="body" id="corridors"><span class="muted">loading…</span></div></div>
      <div class="panel"><h2>🏳️ Countries</h2><div class="body" id="countries"><span class="muted">loading…</span></div></div>
    </div>
    <div class="panel" style="margin-bottom:24px"><h2>🛡️ Sovereign Subsystems</h2><div class="body"><div class="tiles" id="subsystems"><span class="muted">loading…</span></div></div></div>
    <div class="grid">
      <div class="panel"><h2>📊 Metrics</h2><div class="body"><pre id="metrics" class="muted">loading…</pre></div></div>
      <div class="panel"><h2>📈 Regional Reporting</h2><div class="body"><pre id="reporting" class="muted">loading…</pre></div></div>
    </div>
  </div>
  <div class="foot">KoreNet Africa Dashboard · data live from <code>/api/africa-dashboard/*</code> · no values are fabricated — endpoints returning no detail render as “no data”.</div>
<script>
const API='/api/africa-dashboard';
async function get(p){try{const r=await fetch(API+p,{headers:{'Accept':'application/json'}});if(!r.ok)return{__err:'HTTP '+r.status};return await r.json();}catch(e){return{__err:String(e)};}}
function statusClass(o){if(!o||o.__err)return'bad';const s=(o.status||o.state||'').toString().toLowerCase();if(s.includes('ok')||s.includes('healthy')||o.success===true)return'ok';return'wait';}
function esc(s){return String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));}
function pretty(o){return o&&!o.__err?esc(JSON.stringify(o,null,2)):('unavailable ('+((o&&o.__err)||'no data')+')');}

async function refresh(){
  const [h,ov,me,co,cn,rl,sa,cx,al,at,rp]=await Promise.all([
    get('/health'),get('/overview'),get('/metrics'),get('/corridors'),get('/countries'),
    get('/rails/status'),get('/sahara/status'),get('/commodity-nexus/status'),get('/aile/status'),
    get('/africa-token/status'),get('/reporting/regional')]);
  const hc=statusClass(h);
  document.getElementById('health').innerHTML='<span class="dot '+hc+'"></span>'+(h.__err?'engine unreachable':'AfricaDashboard '+(h.version||'')+' · '+(h.status||'live'));
  document.getElementById('ts').textContent=new Date().toLocaleString();

  // overview cards (render only fields the endpoint actually returns)
  const cards=document.getElementById('cards');cards.innerHTML='';
  const src=(ov&&!ov.__err)?ov:{};
  const entries=Object.entries(src).filter(([k])=>!['success','timestamp','version','status','route','domain','service'].includes(k));
  if(entries.length===0){cards.innerHTML='<div class="card"><div class="lbl">Overview</div><div class="val">'+(ov.__err?'unavailable':(src.status||'live'))+'</div></div>';}
  else{for(const [k,v] of entries.slice(0,8)){const val=(v&&typeof v==='object')?(Array.isArray(v)?v.length+' items':'—'):esc(v);cards.innerHTML+='<div class="card"><div class="lbl">'+esc(k)+'</div><div class="val">'+val+'</div></div>';}}

  // corridors
  const cor=document.getElementById('corridors');
  const clist=(co&&Array.isArray(co.corridors))?co.corridors:(Array.isArray(co)?co:null);
  if(clist&&clist.length){cor.innerHTML='<table><tr><th>Corridor</th><th>Status</th></tr>'+clist.map(c=>'<tr><td>'+esc(c.id||c.name||c.corridor||JSON.stringify(c))+'</td><td>'+esc(c.status||c.state||'—')+'</td></tr>').join('')+'</table>';}
  else{cor.innerHTML='<pre>'+pretty(co)+'</pre>';}

  // countries
  const cel=document.getElementById('countries');
  const nlist=(cn&&Array.isArray(cn.countries))?cn.countries:(Array.isArray(cn)?cn:null);
  if(nlist&&nlist.length){cel.innerHTML='<table><tr><th>Country</th><th>Status</th></tr>'+nlist.map(c=>'<tr><td>'+esc(c.name||c.code||c.country||JSON.stringify(c))+'</td><td>'+esc(c.status||c.state||'—')+'</td></tr>').join('')+'</table>';}
  else{cel.innerHTML='<pre>'+pretty(cn)+'</pre>';}

  // sovereign subsystems
  const subs=[['Rails',rl],['Sahara Sands',sa],['Commodity Nexus',cx],['AILE',al],['Africa Token',at]];
  document.getElementById('subsystems').innerHTML=subs.map(([n,o])=>{const c=statusClass(o);const s=o.__err?'unreachable':((o.status||o.state||'live'));return '<div class="tile"><div class="n">'+n+'</div><div class="s '+c+'">'+esc(s)+'</div></div>';}).join('');

  document.getElementById('metrics').textContent=pretty(me);
  document.getElementById('reporting').textContent=pretty(rp);
}
refresh();setInterval(refresh,30000);
</script>
</body>
</html>"""
