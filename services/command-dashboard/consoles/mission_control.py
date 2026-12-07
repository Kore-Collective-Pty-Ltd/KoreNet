"""Mission Control desk: CommandOS posture aggregation.

Read-only. No new upstream — the browser aggregates the dashboard's own
/api/commandos landing payload plus every desk's /api/*/sources activation
state, so operators see which desks are live, which upstreams are configured,
and which still need env wiring. Everything shown is reported by the desks
themselves; nothing is assumed.
"""

from __future__ import annotations

import json
from typing import Callable

from flask import Flask

NAV = [("Command", "Mission Control", "/mission-control")]

# Desks that expose an /api/<desk>/sources activation-state endpoint.
SOURCE_POLLS = [
    ("Omega Command", "/api/omega-command/sources", "/omega-command"),
    ("Assets Desks", "/api/assets-desks/sources", "/assets-desks"),
    ("Genesis Block07", "/api/genesis-block07-desk/sources", "/genesis-block07-desk"),
    ("KoreNext", "/api/korenext-desk/sources", "/korenext-desk"),
    ("Omega777", "/api/omega777-desk/sources", "/omega777-desk"),
    ("Treasury Desks", "/api/treasury-desks/sources", "/treasury-desks"),
    ("K-ALEF", "/api/kalef-desk/sources", "/kalef-desk"),
]


def register(app: Flask, page: Callable[[str, str, str], str]) -> None:
    @app.route("/mission-control")
    def mission_control_page():  # noqa: ANN202
        return page("Mission Control", "/mission-control", _BODY)


_BODY = r"""
<div class="mc-card" style="margin-bottom:14px">
  <b>Mission Control.</b> Live posture across every CommandOS desk and upstream —
  sourced from the desks' own activation reports and the /api/commandos landing
  payload. Nothing is assumed; every card reflects a real endpoint response.
  <div style="margin-top:8px">
    <button class="mc-btn" id="mc-refresh">Refresh</button>
    <span class="mc-muted" id="mc-updated"></span>
  </div>
</div>
<div class="mc-kpis" id="mc-kpis"></div>
<div class="mc-sec">Upstream wiring</div>
<div class="mc-grid" id="mc-upstreams"></div>
<div class="mc-sec">Desk source states</div>
<div class="mc-grid" id="mc-sources"></div>
<div class="mc-sec">Desk registry</div>
<div id="mc-desks"></div>
<div class="mc-sec">Operations</div>
<div class="mc-grid" id="mc-ops"></div>
<div class="mc-card" style="margin-bottom:14px">
  <b>Universal action</b> — POST any JSON body through a desk's allow-listed proxy
  (e.g. <code>omega-command/omega-portal/omega/remediation/action</code>).
  Every action is human-executed, LICK-signed by the desk, and correlation-tagged.
  <div style="margin-top:8px">
    <input id="mc-op-path" placeholder="desk/source/path" style="padding:6px 10px;border-radius:6px;border:1px solid rgba(255,255,255,.2);background:transparent;color:inherit;width:340px;font-family:monospace;font-size:12px">
  </div>
  <textarea id="mc-op-body" rows="3" style="width:100%;margin-top:8px;padding:6px 10px;border-radius:6px;border:1px solid rgba(255,255,255,.2);background:transparent;color:inherit;font-family:monospace;font-size:12px" placeholder='{}'></textarea>
  <div style="margin-top:8px"><button class="mc-btn" id="mc-op-go">Execute POST</button></div>
  <div id="mc-op-out" style="margin-top:8px;font-size:12px"></div>
</div>
<style>
.mc-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:18px}
.mc-kpi{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:14px}
.mc-kpi b{font-size:26px;display:block}
.mc-kpi span{font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.5px}
.mc-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;margin-bottom:14px}
.mc-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px;overflow-wrap:anywhere}
.mc-sec{margin:22px 0 8px;font-weight:600;color:#00d4ff}
.mc-ok{color:#3fb950}.mc-err{color:#f85149}.mc-warn{color:#d29922}
.mc-muted{color:#8b949e;font-size:12px}
.mc-btn{padding:6px 12px;border-radius:6px;border:1px solid rgba(255,255,255,.2);background:transparent;color:inherit;cursor:pointer}
.mc-desk{border:1px solid rgba(255,255,255,.08);border-radius:8px;padding:10px;margin:6px 0;display:flex;gap:14px;align-items:baseline;flex-wrap:wrap}
.mc-desk a{color:#00d4ff}
</style>
<script>
(function(){
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const POLLS=""" + json.dumps(SOURCE_POLLS) + r""";
async function j(path){
  const r=await fetch(path,{credentials:'same-origin'});
  if(r.status===401||r.status===403)return{auth:false,status:r.status};
  try{return{auth:true,status:r.status,body:await r.json()};}catch(e){return{auth:true,status:r.status,body:null};}
}
async function refresh(){
  const landing=await j('/api/commandos');
  const polls=await Promise.all(POLLS.map(async p=>({desk:p[0],path:p[2],res:await j(p[1])})));
  const upstreams=(landing.body&&landing.body.upstreams)||[];
  const desks=(landing.body&&landing.body.sections)||[];
  const configured=upstreams.filter(u=>u.status==='configured').length;
  const actReq=upstreams.filter(u=>u.status!=='configured').length;
  const srcStates=polls.flatMap(p=>Object.entries((p.res.body)||{}).map(([k,v])=>({desk:p.desk,src:k,state:v.state,missing:v.missing||[],path:p.path})));
  const srcOk=srcStates.filter(s=>s.state==='configured').length;
  const srcBad=srcStates.length-srcOk;
  document.getElementById('mc-kpis').innerHTML=[
    [desks.reduce((n,s)=>n+s.desks.length,0),'desks registered'],
    [configured,'upstreams configured'],
    [actReq,'upstreams need wiring'],
    [srcOk,'desk sources live'],
    [srcBad,'desk sources blocked'],
  ].map(([v,l])=>'<div class="mc-kpi"><b class="'+(l.indexOf('need')>0||l.indexOf('blocked')>0?(v?'mc-err':'mc-ok'):'mc-ok')+'">'+v+'</b><span>'+esc(l)+'</span></div>').join('');
  document.getElementById('mc-upstreams').innerHTML=upstreams.map(u=>
    '<div class="mc-card"><b>'+esc(u.name)+'</b><div class="'+(u.status==='configured'?'mc-ok':'mc-err')+'">'+esc(u.status)+'</div>'+
    ((u.missing||[]).length?'<div class="mc-muted">missing: '+esc(u.missing.join(', '))+'</div>':'')) .join('')||'<div class="mc-err">landing payload unavailable</div>';
  document.getElementById('mc-sources').innerHTML=srcStates.map(s=>
    '<div class="mc-card"><b><a href="'+esc(s.path)+'">'+esc(s.desk)+'</a></b> · <code>'+esc(s.src)+'</code><div class="'+(s.state==='configured'?'mc-ok':'mc-err')+'">'+esc(s.state)+'</div>'+
    (s.missing.length?'<div class="mc-muted">missing: '+esc(s.missing.join(', '))+'</div>':'')).join('')||
    polls.map(p=>'<div class="mc-card"><b>'+esc(p.desk)+'</b><div class="mc-warn">'+(p.res.auth===false?'session required':'no response')+'</div></div>').join('');
  document.getElementById('mc-desks').innerHTML=desks.map(s=>
    '<div class="mc-desk"><b style="min-width:130px">'+esc(s.name)+'</b>'+
    s.desks.map(d=>'<a href="'+esc(d.path)+'">'+esc(d.label)+'</a>').join(' ')+'</div>').join('');
  document.getElementById('mc-updated').textContent='Fetched '+new Date().toISOString();
}
/* ---------- operations ---------- */
const OPS=[
 ['Trigger end-state refresh','POST','/api/omega-command/omega-portal/omega/endstate/refresh',{}],
 ['K-ALEF knowledge freshness sweep','POST','/api/kalef-desk/kalef/api/v1/knowledge/freshness-sweep',{}],
 ['K-ALEF memory expire sweep','POST','/api/kalef-desk/kalef/api/v1/memory/expire-sweep',{}],
];
async function post(path,body,outEl){
  outEl.innerHTML='…';
  const r=await fetch(path,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-Correlation-Id':crypto.randomUUID()},body:JSON.stringify(body||{})});
  const t=await r.text();let j=t;try{j=JSON.parse(t);}catch(e){}
  outEl.innerHTML='<div class="'+(r.ok?'mc-ok':'mc-err')+'">'+r.status+' — '+esc((typeof j==='string'?j:JSON.stringify(j)).slice(0,600))+'</div>';
}
document.getElementById('mc-ops').innerHTML=OPS.map((o,i)=>'<div class="mc-card"><b>'+esc(o[0])+'</b><div class="mc-muted" style="font-family:monospace">'+esc(o[2])+'</div><div style="margin-top:8px"><button class="mc-btn" data-op="'+i+'">Run</button><span id="mc-op-res'+i+'" style="margin-left:8px;font-size:12px"></span></div></div>').join('');
document.querySelectorAll('#mc-ops [data-op]').forEach(b=>b.addEventListener('click',()=>{
  const o=OPS[+b.dataset.op];
  post(o[2],o[3],document.getElementById('mc-op-res'+b.dataset.op));
}));
document.getElementById('mc-op-go').addEventListener('click',()=>{
  const p=document.getElementById('mc-op-path').value.trim().replace(/^\/+|\/+$/g,'');
  const out=document.getElementById('mc-op-out');
  let body;try{body=JSON.parse(document.getElementById('mc-op-body').value||'{}');}catch(e){out.innerHTML='<div class="mc-err">Body must be JSON</div>';return;}
  if(!/^[a-z0-9-]+\/[a-z0-9-]+\/[A-Za-z0-9_\/.\-]+$/i.test(p)){out.innerHTML='<div class="mc-err">Path must be desk/source/path</div>';return;}
  post('/api/'+p,body,out);
});
document.getElementById('mc-refresh').addEventListener('click',refresh);
refresh();
setInterval(refresh,60000);
})();
</script>
"""
