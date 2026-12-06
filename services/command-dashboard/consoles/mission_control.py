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
document.getElementById('mc-refresh').addEventListener('click',refresh);
refresh();
setInterval(refresh,60000);
})();
</script>
"""
