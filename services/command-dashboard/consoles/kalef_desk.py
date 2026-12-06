"""K-ALEF desk: agent evaluation, learning and routing operations console.

Functional desk — GET and POST. The browser calls the same-origin proxy at
``/api/kalef-desk/<source>/<path>``; this layer requires a portal session,
allow-lists upstream paths per method, LICK-signs every call with the operator
identity in ``X-Kore-Actor``, tags it with an ``X-Correlation-Id``, and forwards
JSON bodies on writes. Every POST is human-actioned from the desk UI.
"""

from __future__ import annotations

import os
import re
import secrets
import time
import uuid
from typing import Callable, Dict, Optional

import requests
from flask import Flask, Response, g, jsonify, request, session
from workflow_fabric import actor_assertion, sign

NAV = [("Command", "K-ALEF", "/kalef-desk")]

LICK_KEY_ENV = "KALEF_DESK_LICK_KEY"

_ID = r"[A-Za-z0-9_.:-]{1,128}"

SOURCES: Dict[str, dict] = {
    "kalef": {
        "url_env": "KALEF_URL",
        "label": "K-ALEF (agent registry / learning / evaluation / routing)",
        "paths": {
            "health",
            "api/v1/dashboard",
            "api/v1/agents",
            "api/v1/registry/participation",
            "api/v1/registry/match",
            "api/v1/knowledge/search",
            "api/v1/memory/contradictions",
            "api/v1/learning/collaboration",
            "api/v1/learning/specialists",
            "api/v1/predictions/drift",
            "api/v1/predictions/regressions",
            "api/v1/improvements",
            "api/v1/models",
            "api/v1/experiments",
            "api/v1/releases",
            "api/v1/approvals",
            "api/v1/mcp/tools",
        },
        "patterns": (
            f"api/v1/agents/{_ID}",
            f"api/v1/agents/{_ID}/capabilities",
            f"api/v1/agents/{_ID}/learning-status",
            f"api/v1/agents/{_ID}/evaluation-status",
            f"api/v1/learning/training-eligibility/{_ID}",
            f"api/v1/improvements/{_ID}/safety",
        ),
        "post_paths": {
            "api/v1/experiments",
            "api/v1/improvements",
            "api/v1/knowledge",
            "api/v1/knowledge/freshness-sweep",
            "api/v1/memory",
            "api/v1/memory/expire-sweep",
            "api/v1/models",
            "api/v1/releases",
            "api/v1/routing/route",
            "api/v1/outcomes",
            "api/v1/feedback",
            "api/v1/predictions",
            "api/v1/learning/share",
            "api/v1/learning/aggregation-plan",
            "api/v1/approvals",
            "api/v1/approvals/callback",
        },
        "post_patterns": (
            f"api/v1/agents/{_ID}/suspend",
            f"api/v1/experiments/{_ID}/metrics",
            f"api/v1/experiments/{_ID}/transition",
            f"api/v1/improvements/{_ID}/transition",
            f"api/v1/improvements/{_ID}/rollback",
            f"api/v1/knowledge/{_ID}/classify",
            f"api/v1/knowledge/{_ID}/index",
            f"api/v1/knowledge/{_ID}/validate",
            f"api/v1/models/{_ID}/evaluate",
            f"api/v1/releases/{_ID}/advance",
            f"api/v1/releases/{_ID}/rollback",
        ),
    }
}

_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")


def _current_user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def _missing(src: dict, env: Dict[str, str]) -> list:
    return [n for n in (src["url_env"], LICK_KEY_ENV) if not env.get(n, "").strip()]


def _allowed(src: dict, sub: str, method: str) -> bool:
    if method == "GET":
        return sub in src["paths"] or any(
            re.fullmatch(p, sub) for p in src.get("patterns", ())
        )
    return sub in src.get("post_paths", set()) or any(
        re.fullmatch(p, sub) for p in src.get("post_patterns", ())
    )


def register(
    app: Flask,
    page: Callable[[str, str, str], str],
    env: Optional[Dict[str, str]] = None,
    http: Optional[requests.Session] = None,
) -> None:
    cfg = env if env is not None else os.environ
    client = http or requests.Session()

    @app.route("/kalef-desk")
    def kalef_desk_page():  # noqa: ANN202
        return page("K-ALEF", "/kalef-desk", _BODY)

    @app.route("/api/kalef-desk/sources")
    def kalef_desk_sources():  # noqa: ANN202
        if not _current_user():
            return jsonify({"error": "unauthorized"}), 401
        out = {}
        for name, src in SOURCES.items():
            missing = _missing(src, cfg)
            out[name] = {
                "label": src["label"],
                "state": "activation_required" if missing else "configured",
                "missing": missing,
            }
        return jsonify(out)

    @app.route("/api/kalef-desk/<source>/<path:sub>", methods=["GET", "POST"])
    def kalef_desk_proxy(source: str, sub: str):  # noqa: ANN202
        user = _current_user()
        if not user or not (user.get("email") or user.get("sub")):
            return jsonify({"error": "unauthorized"}), 401
        src = SOURCES.get(source)
        if src is None or not _allowed(src, sub, request.method):
            return jsonify({"error": "not_found"}), 404
        if request.args:
            return (
                jsonify(
                    {"error": "bad_query", "detail": "query parameters are not allowed"}
                ),
                400,
            )
        body = request.get_data() if request.method == "POST" else b""
        if request.method == "POST" and body:
            try:
                import json as _json

                _json.loads(body)
            except ValueError:
                return (
                    jsonify({"error": "bad_body", "detail": "POST body must be JSON"}),
                    400,
                )
        missing = _missing(src, cfg)
        if missing:
            return (
                jsonify(
                    {
                        "error": "activation_required",
                        "source": source,
                        "missing": missing,
                        "detail": f"{', '.join(missing)} must be configured for {src['label']}",
                    }
                ),
                503,
            )
        correlation = request.headers.get("X-Correlation-Id", "")
        if not _CORRELATION.match(correlation):
            correlation = str(uuid.uuid4())
        path = f"/{sub}"
        ts = str(int(time.time()))
        nonce = secrets.token_hex(16)
        actor = actor_assertion(user)
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Kore-LICK-Signature": sign(
                cfg[LICK_KEY_ENV], request.method, path, ts, nonce, body, actor
            ),
            "X-Kore-LICK-Timestamp": ts,
            "X-Kore-LICK-Nonce": nonce,
            "X-Kore-Actor": actor,
            "X-Correlation-Id": correlation,
        }
        try:
            upstream = client.request(
                request.method,
                cfg[src["url_env"]].strip().rstrip("/") + path,
                headers=headers,
                data=body or None,
                timeout=30,
            )
        except requests.RequestException:
            return (
                jsonify(
                    {
                        "error": "upstream_unreachable",
                        "source": source,
                        "correlationId": correlation,
                    }
                ),
                502,
            )
        resp = Response(
            upstream.content,
            status=upstream.status_code,
            content_type=upstream.headers.get("Content-Type") or "application/json",
        )
        resp.headers["X-Correlation-Id"] = correlation
        return resp


_BODY = r"""
<style>
.kd-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:14px}
.kd-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px;overflow:auto;min-width:0;overflow-wrap:anywhere}
.kd-kpi{font-size:22px;font-weight:700}
.kd-sec{margin:20px 0 8px;font-weight:600}
.kd-ok{color:#3fb950}.kd-err{color:#f85149}.kd-warn{color:#d29922}.kd-muted{color:#8b949e;font-size:12px}
.kd-btn{padding:6px 12px;border-radius:6px;border:1px solid rgba(255,255,255,.2);background:transparent;color:inherit;cursor:pointer;font-size:12px}
.kd-btn:hover{background:rgba(255,255,255,.08)}
.kd-in{padding:5px 9px;border-radius:6px;border:1px solid rgba(255,255,255,.2);background:transparent;color:inherit;font-size:12px}
.kd-tbl{width:100%;border-collapse:collapse;font-size:12px}
.kd-tbl th{text-align:left;color:#8b949e;font-weight:600;padding:6px 8px;border-bottom:1px solid rgba(255,255,255,.15)}
.kd-tbl td{padding:5px 8px;border-bottom:1px solid rgba(255,255,255,.06);vertical-align:top}
.kd-form{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:8px;margin:8px 0}
.kd-form label{font-size:11px;color:#8b949e;display:block}
.kd-res{font-size:12px;margin-top:6px}
.kd-tabs{display:flex;gap:4px;flex-wrap:wrap;margin:14px 0 10px}
.kd-tab{padding:5px 12px;border-radius:6px;border:1px solid rgba(255,255,255,.15);cursor:pointer;font-size:12px;background:transparent;color:#8b949e}
.kd-tab.on{color:#fff;border-color:#58a6ff;background:rgba(88,166,255,.12)}
.kd-pane{display:none}.kd-pane.on{display:block}
.kd-badge{display:inline-block;padding:1px 8px;border-radius:10px;font-size:11px;font-weight:600;background:#11294a;color:#58a6ff}
.kd-badge.cert{background:#0d3b1e;color:#3fb950}.kd-badge.uncert{background:#3b2a0d;color:#d29922}
</style>
<div class="kd-card" style="margin-bottom:14px">
  <b>K-ALEF — evaluation &amp; learning operations.</b> Agent registry, participation,
  experiments, improvements, models, releases, knowledge, memory, routing, feedback,
  predictions and approvals. Every action is human-executed and LICK-signed.
  <div style="margin-top:8px">
    <button class="kd-btn" id="kd-refresh">Refresh all</button>
    <span class="kd-muted" id="kd-updated"></span>
  </div>
</div>
<div class="kd-grid" id="kd-kpis"></div>
<div class="kd-tabs" id="kd-tabs"></div>
<div id="kd-panes"></div>
<script>
(function(){
const API='/api/kalef-desk/kalef/';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let sources={},dash={},agents=[],participation={},models=[],experiments=[],improvements=[],releases=[],contradictions=[],collaboration=null;
async function call(path,method,body){
  const opt={method:method||'GET',headers:{'X-Correlation-Id':crypto.randomUUID(),'Content-Type':'application/json'},credentials:'same-origin'};
  if(body!==undefined)opt.body=JSON.stringify(body);
  const r=await fetch(API+path,opt);
  const t=await r.text();let j=t;try{j=JSON.parse(t);}catch(e){}
  return {ok:r.ok,status:r.status,body:j,cid:r.headers.get('X-Correlation-Id')};
}
function okBox(r){return r.ok?'<div class="kd-ok kd-res">'+r.status+' — '+esc(JSON.stringify(r.body).slice(0,900))+'</div>':'<div class="kd-err kd-res">'+r.status+' — '+esc(JSON.stringify(r.body).slice(0,900))+'</div>';}
function tbl(cols,rows){return '<table class="kd-tbl"><thead><tr>'+cols.map(c=>'<th>'+esc(c)+'</th>').join('')+'</tr></thead><tbody>'+(rows.length?rows.join(''):'<tr><td colspan="'+cols.length+'" class="kd-muted">none</td></tr>')+'</tbody></table>';}
/* generic action form: spec={title,method,path|pathFn,fields:[{n,l,t,req,ph,opts}]} */
let fid=0;
function actForm(spec){
  const id='kaf'+(++fid);
  const fields=spec.fields||[];
  const html='<div class="kd-card"><b>'+esc(spec.title)+'</b><div class="kd-form">'
    +fields.map(f=>{
      if(f.t==='check')return '<div><label><input type="checkbox" id="'+id+'-'+f.n+'"'+(f.d?' checked':'')+'> '+esc(f.l||f.n)+'</label></div>';
      if(f.t==='select')return '<div><label>'+esc(f.l||f.n)+(f.req?'*':'')+'</label><select class="kd-in" id="'+id+'-'+f.n+'">'+f.opts.map(o=>'<option>'+esc(o)+'</option>').join('')+'</select></div>';
      if(f.t==='json')return '<div style="grid-column:1/-1"><label>'+esc(f.l||f.n)+(f.req?'*':'')+' (JSON)</label><textarea class="kd-in" id="'+id+'-'+f.n+'" rows="3" style="width:100%;font-family:monospace" placeholder="'+esc(f.ph||'{}')+'"></textarea></div>';
      return '<div><label>'+esc(f.l||f.n)+(f.req?'*':'')+'</label><input class="kd-in" id="'+id+'-'+f.n+'" placeholder="'+esc(f.ph||'')+'"></div>';
    }).join('')+'</div><button class="kd-btn" id="'+id+'-go">Execute</button><div class="kd-res" id="'+id+'-out"></div></div>';
  const bind=()=>{
    document.getElementById(id+'-go').addEventListener('click',async()=>{
      const o=document.getElementById(id+'-out');o.innerHTML='…';
      const body={};let bad=false;
      fields.forEach(f=>{
        const v=document.getElementById(id+'-'+f.n);
        if(f.t==='check'){body[f.n]=v.checked;return;}
        let s=v.value.trim();
        if(f.t==='json'){if(s){try{body[f.n]=JSON.parse(s);}catch(e){o.innerHTML='<div class="kd-err">'+f.n+': invalid JSON</div>';bad=true;}}return;}
        if(f.t==='csv'){body[f.n]=s?s.split(',').map(x=>x.trim()).filter(Boolean):[];return;}
        if(f.t==='num'){body[f.n]=s?parseFloat(s):null;return;}
        if(f.t==='int'){body[f.n]=s?parseInt(s):null;return;}
        if(s)body[f.n]=s;else if(f.req){o.innerHTML='<div class="kd-err">'+f.n+' is required</div>';bad=true;}
      });
      if(bad)return;
      const path=spec.pathFn?spec.pathFn(body):spec.path;
      if(spec.pathFn)delete body.__id;
      o.innerHTML=okBox(await call(path,spec.method||'POST',body));
    });
  };
  return {html,bind};
}
const FORMS=[];
function mountForms(containerId,specs){
  const c=document.getElementById(containerId);
  const built=specs.map(actForm);
  c.innerHTML=built.map(b=>b.html).join('');
  built.forEach(b=>b.bind());
}
/* ---------- tabs ---------- */
const TABS=[['overview','Overview'],['agents','Agents'],['experiments','Experiments'],['improvements','Improvements'],['models','Models &amp; Routing'],['releases','Releases'],['knowledge','Knowledge &amp; Memory'],['signals','Signals'],['approvals','Approvals']];
document.getElementById('kd-tabs').innerHTML=TABS.map(t=>'<button class="kd-tab" data-t="'+t[0]+'" id="kdt-'+t[0]+'">'+t[1]+'</button>').join('');
document.getElementById('kd-panes').innerHTML=TABS.map(t=>'<div class="kd-pane" id="kdp-'+t[0]+'"></div>').join('');
document.querySelectorAll('.kd-tab').forEach(b=>b.addEventListener('click',()=>{
  document.querySelectorAll('.kd-tab').forEach(x=>x.classList.remove('on'));
  document.querySelectorAll('.kd-pane').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');document.getElementById('kdp-'+b.dataset.t).classList.add('on');
}));
document.getElementById('kdt-overview').classList.add('on');document.getElementById('kdp-overview').classList.add('on');
/* ---------- panes ---------- */
function renderOverview(){
  const el=document.getElementById('kdp-overview');
  const a=dash.agents||{},p=dash.participation||{},i=dash.improvements||{};
  el.innerHTML='<div class="kd-grid">'
    +'<div class="kd-card"><div class="kd-kpi">'+esc(a.total??'—')+'</div><div class="kd-muted">agents</div></div>'
    +'<div class="kd-card"><div class="kd-kpi kd-ok">'+esc(a.active??'—')+'</div><div class="kd-muted">active</div></div>'
    +'<div class="kd-card"><div class="kd-kpi">'+esc(a.learningEligible??'—')+'</div><div class="kd-muted">learning eligible</div></div>'
    +'<div class="kd-card"><div class="kd-kpi">'+esc(i.inPipeline??i.total??'—')+'</div><div class="kd-muted">improvements</div></div>'
    +'<div class="kd-card"><div class="kd-kpi">'+esc((dash.models||{}).registered??'—')+'</div><div class="kd-muted">models</div></div>'
    +'<div class="kd-card"><div class="kd-kpi">'+esc((dash.experiments||{}).total??'—')+'</div><div class="kd-muted">experiments</div></div>'
    +'<div class="kd-card"><div class="kd-kpi">'+esc((dash.approvals||{}).pending??'—')+'</div><div class="kd-muted">pending approvals</div></div>'
    +'<div class="kd-card"><div class="kd-kpi">'+esc((dash.releases||{}).active??'—')+'</div><div class="kd-muted">active releases</div></div>'
    +'</div>'
    +'<div class="kd-card"><b>Participation by learning mode</b>'+tbl(['Mode','Agents'],Object.entries(p.byLearningMode||{}).map(([k,v])=>'<tr><td><span class="kd-badge">'+esc(k)+'</span></td><td class="kd-muted">'+esc((v||[]).join(', '))+'</td></tr>'))+'</div>';
}
let agentFilter='';
function renderAgents(){
  const el=document.getElementById('kdp-agents');
  const q=agentFilter.toLowerCase();
  const rows=agents.filter(a=>!q||JSON.stringify(a).toLowerCase().includes(q)).map(a=>{
    const cert=(a.certificationStatus||'').toUpperCase();
    return '<tr><td><b>'+esc(a.agentId)+'</b><div class="kd-muted">'+esc(a.agentName||'')+'</div></td>'
      +'<td class="kd-muted">'+esc(a.agentRole||'')+'</td>'
      +'<td>'+(cert==='CERTIFIED'?'<span class="kd-badge cert">CERTIFIED</span>':'<span class="kd-badge uncert">'+esc(cert||'—')+'</span>')+'</td>'
      +'<td class="kd-muted">'+esc((a.capabilityTags||[]).join(', '))+'</td>'
      +'<td class="kd-muted">'+esc(a.lastSeenAt||'')+'</td>'
      +'<td><button class="kd-btn" data-st="'+esc(a.agentId)+'">status</button> <button class="kd-btn" data-sus="'+esc(a.agentId)+'">suspend</button></td></tr>';
  });
  el.innerHTML='<div class="kd-card"><input class="kd-in" id="kda-q" placeholder="filter agents…" value="'+esc(agentFilter)+'"></div>'
    +'<div class="kd-card">'+tbl(['Agent','Role','Certification','Capabilities','Last seen','Actions'],rows)+'</div><div id="kda-detail"></div>';
  document.getElementById('kda-q').addEventListener('input',e=>{agentFilter=e.target.value;renderAgents();});
  el.querySelectorAll('[data-st]').forEach(b=>b.addEventListener('click',async()=>{
    const id=b.dataset.st,d=document.getElementById('kda-detail');
    const parts=await Promise.all([call('api/v1/agents/'+encodeURIComponent(id)),call('api/v1/agents/'+encodeURIComponent(id)+'/capabilities'),call('api/v1/agents/'+encodeURIComponent(id)+'/learning-status'),call('api/v1/agents/'+encodeURIComponent(id)+'/evaluation-status'),call('api/v1/learning/training-eligibility/'+encodeURIComponent(id))]);
    d.innerHTML='<div class="kd-card"><b>'+esc(id)+'</b>'+parts.map((r,i)=>'<div class="kd-sec">'+['Agent','Capabilities','Learning','Evaluation','Training eligibility'][i]+'</div>'+korePanel(r)).join('')+'</div>';
  }));
  el.querySelectorAll('[data-sus]').forEach(b=>b.addEventListener('click',async()=>{
    const id=b.dataset.sus;if(!confirm('Suspend agent '+id+'?'))return;
    const d=document.getElementById('kda-detail');d.innerHTML=okBox(await call('api/v1/agents/'+encodeURIComponent(id)+'/suspend','POST',{}));refresh();
  }));
}
function renderExperiments(){
  const rows=(experiments||[]).map(x=>'<tr><td><b>'+esc(x.experimentId||x.id||x.name||'')+'</b></td><td>'+esc(x.name||'')+'</td><td>'+esc(x.stage||x.status||'')+'</td><td class="kd-muted">'+esc(x.championRef||'')+'</td><td class="kd-muted">'+esc(x.challengerRef||'')+'</td><td>'+esc(x.trafficPercent??'')+'%</td></tr>');
  document.getElementById('kdp-experiments').innerHTML='<div class="kd-card">'+tbl(['Id','Name','Stage','Champion','Challenger','Traffic'],rows)+'</div><div id="kdx-forms"></div>';
  mountForms('kdx-forms',[
    {title:'Create experiment (POST /api/v1/experiments)',path:'api/v1/experiments',fields:[
      {n:'name',l:'Name',req:1},{n:'championRef',l:'Champion ref',req:1},{n:'challengerRef',l:'Challenger ref',req:1},
      {n:'actor',l:'Actor',req:1,ph:'operator@korenet.cloud'},{n:'trafficPercent',l:'Traffic %',t:'int'},
      {n:'financialActionsAllowed',l:'Financial actions allowed',t:'check'},{n:'evaluationProfile',l:'Evaluation profile',t:'json'},{n:'correlationId',l:'Correlation id'}]},
    {title:'Transition experiment (POST …/{id}/transition)',pathFn:b=>'api/v1/experiments/'+encodeURIComponent(b.__id||'')+'/transition',fields:[
      {n:'__id',l:'Experiment id',req:1},{n:'toStage',l:'To stage',ph:'RAMP|SOAK|PROMOTE|CONCLUDE'},{n:'actor',l:'Actor'},{n:'notes',l:'Notes'}]},
    {title:'Record experiment metrics (POST …/{id}/metrics)',pathFn:b=>'api/v1/experiments/'+encodeURIComponent(b.__id||'')+'/metrics',fields:[
      {n:'__id',l:'Experiment id',req:1},{n:'metrics',l:'Metrics',t:'json',req:1,ph:'{"accuracy":0.98}'}]},
  ]);
}
function renderImprovements(){
  const rows=(improvements||[]).map(x=>'<tr><td><b>'+esc(x.improvementId||x.id||'')+'</b></td><td>'+esc(x.kind||'')+'</td><td>'+esc(x.title||'')+'</td><td>'+esc(x.stage||x.status||'')+'</td><td><button class="kd-btn" data-safe="'+esc(x.improvementId||x.id||'')+'">safety</button></td></tr>');
  document.getElementById('kdp-improvements').innerHTML='<div class="kd-card">'+tbl(['Id','Kind','Title','Stage',''],rows)+'</div><div id="kdi-out"></div><div id="kdi-forms"></div>';
  document.querySelectorAll('#kdp-improvements [data-safe]').forEach(b=>b.addEventListener('click',async()=>{
    document.getElementById('kdi-out').innerHTML='<div class="kd-card">'+korePanel(await call('api/v1/improvements/'+encodeURIComponent(b.dataset.safe)+'/safety'))+'</div>';
  }));
  mountForms('kdi-forms',[
    {title:'Submit improvement candidate (POST /api/v1/improvements)',path:'api/v1/improvements',fields:[
      {n:'kind',l:'Kind',req:1,ph:'PROMPT_PATCH|MODEL_SWAP|CONFIG'},{n:'title',l:'Title',req:1},{n:'gapDescription',l:'Gap description',req:1},
      {n:'targetAgentId',l:'Target agent'},{n:'riskClassification',l:'Risk',ph:'LOW|MED|HIGH'},{n:'simulationOnly',l:'Simulation only',t:'check',d:1},
      {n:'actor',l:'Actor',req:1},{n:'candidateDiff',l:'Candidate diff',t:'json'}]},
    {title:'Transition improvement (POST …/{id}/transition)',pathFn:b=>'api/v1/improvements/'+encodeURIComponent(b.__id||'')+'/transition',fields:[
      {n:'__id',l:'Improvement id',req:1},{n:'toStage',l:'To stage',req:1,ph:'CANDIDATE|SIMULATION|EVAL|SHADOW|CANARY|CERTIFIED'},{n:'actor',l:'Actor',req:1},{n:'approvalRef',l:'Approval ref'},{n:'notes',l:'Notes'},{n:'evidenceRefs',l:'Evidence refs',t:'csv'}]},
    {title:'Rollback improvement (POST …/{id}/rollback)',pathFn:b=>'api/v1/improvements/'+encodeURIComponent(b.__id||'')+'/rollback',fields:[
      {n:'__id',l:'Improvement id',req:1},{n:'reason',l:'Reason'},{n:'actor',l:'Actor'}]},
  ]);
}
function renderModels(){
  const rows=(models||[]).map(m=>'<tr><td><b>'+esc(m.modelId||'')+'</b></td><td>'+esc(m.provider||'')+'</td><td>'+esc(m.version||'')+'</td><td>'+esc(m.latencyClass||'')+'</td><td class="kd-muted">'+esc((m.capabilities||[]).join(', '))+'</td><td><button class="kd-btn" data-eval="'+esc(m.modelId||'')+'">evaluate</button></td></tr>');
  document.getElementById('kdp-models').innerHTML='<div class="kd-card"><b>Registered models</b>'+tbl(['Model','Provider','Version','Latency','Capabilities',''],rows)+'</div><div id="kdm-out"></div><div id="kdm-forms"></div>';
  document.querySelectorAll('#kdp-models [data-eval]').forEach(b=>b.addEventListener('click',async()=>{
    document.getElementById('kdm-out').innerHTML='<div class="kd-card">'+okBox(await call('api/v1/models/'+encodeURIComponent(b.dataset.eval)+'/evaluate','POST',{}))+'</div>';
  }));
  mountForms('kdm-forms',[
    {title:'Register model (POST /api/v1/models)',path:'api/v1/models',fields:[
      {n:'modelId',l:'Model id',req:1},{n:'provider',l:'Provider',req:1,ph:'azure|foundry|openai'},{n:'version',l:'Version',req:1},
      {n:'actor',l:'Actor',req:1},{n:'latencyClass',l:'Latency class',ph:'LOW|MED|HIGH'},{n:'maxDataClassification',l:'Max data classification'},
      {n:'capabilities',l:'Capabilities',t:'csv'},{n:'jurisdictions',l:'Jurisdictions',t:'csv'},{n:'costPerKToken',l:'Cost/1K tokens',t:'num'},
      {n:'trainingSupported',l:'Training supported',t:'check'},{n:'providerAllowsTraining',l:'Provider allows training',t:'check'},{n:'endpointRef',l:'Endpoint ref'}]},
    {title:'Route decision test (POST /api/v1/routing/route)',path:'api/v1/routing/route',fields:[
      {n:'taskComplexity',l:'Task complexity',ph:'LOW|MED|HIGH'},{n:'requiredCapabilities',l:'Required capabilities',t:'csv'},
      {n:'maxLatencyClass',l:'Max latency class'},{n:'maxCostPerKToken',l:'Max cost/1K',t:'num'},{n:'dataClassification',l:'Data classification'},
      {n:'jurisdiction',l:'Jurisdiction'},{n:'securityRequirements',l:'Security requirements',t:'csv'},{n:'agentId',l:'Agent id'}]},
  ]);
}
function renderReleases(){
  const rows=(releases||[]).map(r=>'<tr><td><b>'+esc(r.releaseId||r.id||'')+'</b></td><td>'+esc(r.name||'')+'</td><td>'+esc(r.stage||r.status||'')+'</td>'
    +'<td><button class="kd-btn" data-adv="'+esc(r.releaseId||r.id||'')+'">advance</button> <button class="kd-btn" data-rbk="'+esc(r.releaseId||r.id||'')+'">rollback</button></td></tr>');
  document.getElementById('kdp-releases').innerHTML='<div class="kd-card"><b>Releases</b>'+tbl(['Release','Name','Stage','Actions'],rows)+'</div><div id="kdr-out"></div><div id="kdr-forms"></div>';
  document.querySelectorAll('#kdp-releases [data-adv]').forEach(b=>b.addEventListener('click',async()=>{if(!confirm('Advance '+b.dataset.adv+'?'))return;document.getElementById('kdr-out').innerHTML='<div class="kd-card">'+okBox(await call('api/v1/releases/'+encodeURIComponent(b.dataset.adv)+'/advance','POST',{}))+'</div>';refresh();}));
  document.querySelectorAll('#kdp-releases [data-rbk]').forEach(b=>b.addEventListener('click',async()=>{if(!confirm('Rollback '+b.dataset.rbk+'?'))return;document.getElementById('kdr-out').innerHTML='<div class="kd-card">'+okBox(await call('api/v1/releases/'+encodeURIComponent(b.dataset.rbk)+'/rollback','POST',{}))+'</div>';refresh();}));
  mountForms('kdr-forms',[
    {title:'Create release (POST /api/v1/releases)',path:'api/v1/releases',fields:[
      {n:'name',l:'Name',req:1},{n:'modelRefs',l:'Model refs',t:'csv'},{n:'actor',l:'Actor'},{n:'metadata',l:'Metadata',t:'json'}]},
  ]);
}
function renderKnowledge(){
  const el=document.getElementById('kdp-knowledge');
  const crows=(contradictions||[]).map(c=>'<tr><td class="kd-muted">'+esc(JSON.stringify(c).slice(0,300))+'</td></tr>');
  el.innerHTML='<div class="kd-card"><b>Memory contradictions</b>'+tbl(['Contradiction'],crows)+'</div>'
    +'<div class="kd-card"><b>Knowledge search</b> <input class="kd-in" id="kdk-q" placeholder="query…"> <button class="kd-btn" id="kdk-go">Search</button><div id="kdk-out"></div></div>'
    +'<div id="kdk-forms"></div><div id="kdk-item"></div>';
  document.getElementById('kdk-go').addEventListener('click',async()=>{
    document.getElementById('kdk-out').innerHTML=korePanel(await call('api/v1/knowledge/search'));
  });
  mountForms('kdk-forms',[
    {title:'Submit knowledge (POST /api/v1/knowledge)',path:'api/v1/knowledge',fields:[
      {n:'sourceType',l:'Source type',req:1,ph:'RUNBOOK|DOC|TRACE'},{n:'title',l:'Title',req:1},{n:'content',l:'Content',req:1,t:'json'},
      {n:'actor',l:'Actor',req:1},{n:'artifactRef',l:'Artifact ref'},{n:'ownerAgent',l:'Owner agent'},{n:'classifications',l:'Classifications',t:'csv'},
      {n:'tenantId',l:'Tenant'},{n:'jurisdiction',l:'Jurisdiction'},{n:'validFrom',l:'Valid from'},{n:'validUntil',l:'Valid until'},{n:'provenance',l:'Provenance',t:'json'}]},
    {title:'Knowledge ops (classify / index / validate)',fields:[{n:'__id',l:'Knowledge id',req:1}],method:'POST',pathFn:b=>null},
    {title:'Write memory (POST /api/v1/memory)',path:'api/v1/memory',fields:[
      {n:'agentId',l:'Agent id',req:1},{n:'tier',l:'Tier',req:1,ph:'WORKING|EPISODIC|SEMANTIC'},{n:'key',l:'Key',req:1},
      {n:'content',l:'Content',req:1,t:'json'},{n:'relevance',l:'Relevance',t:'num'},{n:'ttlSeconds',l:'TTL seconds',t:'int'},
      {n:'sharedScope',l:'Shared scope'},{n:'tenantId',l:'Tenant'},{n:'actor',l:'Actor',req:1},{n:'provenance',l:'Provenance',t:'json'}]},
  ]);
  // replace the ops form with three explicit buttons
  const opsCard=document.querySelectorAll('#kdk-forms .kd-card')[1];
  opsCard.innerHTML='<b>Knowledge item ops</b><div class="kd-form"><div><label>Knowledge id*</label><input class="kd-in" id="kdk-id"></div></div>'
    +'<button class="kd-btn" data-op="classify">Classify</button> <button class="kd-btn" data-op="index">Index</button> <button class="kd-btn" data-op="validate">Validate</button> '
    +'<button class="kd-btn" id="kdk-sweep">Freshness sweep</button> <button class="kd-btn" id="kdk-expire">Memory expire sweep</button><div class="kd-res" id="kdk-ops-out"></div>';
  opsCard.querySelectorAll('[data-op]').forEach(b=>b.addEventListener('click',async()=>{
    const id=document.getElementById('kdk-id').value.trim();
    document.getElementById('kdk-ops-out').innerHTML=okBox(await call('api/v1/knowledge/'+encodeURIComponent(id)+'/'+b.dataset.op,'POST',{}));
  }));
  document.getElementById('kdk-sweep').addEventListener('click',async()=>{document.getElementById('kdk-ops-out').innerHTML=okBox(await call('api/v1/knowledge/freshness-sweep','POST',{}));});
  document.getElementById('kdk-expire').addEventListener('click',async()=>{document.getElementById('kdk-ops-out').innerHTML=okBox(await call('api/v1/memory/expire-sweep','POST',{}));});
}
function renderSignals(){
  const el=document.getElementById('kdp-signals');
  el.innerHTML='<div class="kd-card"><b>Predictions</b> <button class="kd-btn" id="kds-drift">Drift</button> <button class="kd-btn" id="kds-regr">Regressions</button><div id="kds-out"></div></div>'
    +'<div class="kd-card"><b>Learning collaboration</b><div id="kds-collab">'+korePanel({ok:true,status:200,body:collaboration})+'</div></div>'
    +'<div id="kds-forms"></div>';
  document.getElementById('kds-drift').addEventListener('click',async()=>{document.getElementById('kds-out').innerHTML=korePanel(await call('api/v1/predictions/drift'));});
  document.getElementById('kds-regr').addEventListener('click',async()=>{document.getElementById('kds-out').innerHTML=korePanel(await call('api/v1/predictions/regressions'));});
  mountForms('kds-forms',[
    {title:'Submit feedback (POST /api/v1/feedback)',path:'api/v1/feedback',fields:[
      {n:'agentId',l:'Agent id',req:1},{n:'channel',l:'Channel',req:1,ph:'desk|teams|cli'},{n:'submittedBy',l:'Submitted by',req:1},
      {n:'sentiment',l:'Sentiment'},{n:'outcomeClass',l:'Outcome class'},{n:'subjectRef',l:'Subject ref'},{n:'detail',l:'Detail'},{n:'evidenceRefs',l:'Evidence refs',t:'csv'},{n:'idempotencyKey',l:'Idempotency key'}]},
    {title:'Report outcome (POST /api/v1/outcomes)',path:'api/v1/outcomes',fields:[
      {n:'agentId',l:'Agent id',req:1},{n:'outcomeClass',l:'Outcome class',req:1},{n:'subjectRef',l:'Subject ref',req:1},{n:'reportedBy',l:'Reported by',req:1},
      {n:'verificationMethod',l:'Verification method'},{n:'verifier',l:'Verifier'},{n:'detail',l:'Detail'},{n:'evidenceRefs',l:'Evidence refs',t:'csv'},{n:'idempotencyKey',l:'Idempotency key'}]},
    {title:'Publish prediction (POST /api/v1/predictions)',path:'api/v1/predictions',fields:[
      {n:'subject',l:'Subject',req:1},{n:'subjectRef',l:'Subject ref',req:1},{n:'risk',l:'Risk',req:1},{n:'confidence',l:'Confidence',req:1,t:'num'},
      {n:'evidenceRefs',l:'Evidence refs',t:'csv',req:1},{n:'simulated',l:'Simulated',t:'check'},{n:'actor',l:'Actor',req:1}]},
    {title:'Learning share (POST /api/v1/learning/share)',path:'api/v1/learning/share',fields:[
      {n:'payload',l:'Share payload',t:'json'}]},
    {title:'Aggregation plan (POST /api/v1/learning/aggregation-plan)',path:'api/v1/learning/aggregation-plan',fields:[
      {n:'participantIds',l:'Participant ids',t:'csv',req:1}]},
  ]);
}
function renderApprovals(){
  document.getElementById('kdp-approvals').innerHTML='<div class="kd-card"><b>Pending approvals</b><div class="kd-muted">issue + callback are operator actions — approvals gate upstream actions in K-ALEF.</div></div><div id="kdap-forms"></div>';
  mountForms('kdap-forms',[
    {title:'Issue approval request (POST /api/v1/approvals)',path:'api/v1/approvals',fields:[
      {n:'approvalType',l:'Approval type',req:1},{n:'transactionOrChangeId',l:'Change id',req:1},{n:'environment',l:'Environment',req:1,ph:'production'},
      {n:'requestor',l:'Requestor',req:1},{n:'assignedApprover',l:'Assigned approver'},{n:'approverPool',l:'Approver pool',t:'csv'},
      {n:'description',l:'Description',req:1},{n:'riskClassification',l:'Risk',ph:'LOW|MED|HIGH'},{n:'affectedSystems',l:'Affected systems',t:'csv'},
      {n:'requiredAuthority',l:'Required authority'},{n:'approvalDeadlineSeconds',l:'Deadline seconds',t:'int'},{n:'evidenceReference',l:'Evidence ref'}]},
    {title:'Submit approval decision (POST /api/v1/approvals/callback)',path:'api/v1/approvals/callback',fields:[
      {n:'approvalId',l:'Approval id',req:1},{n:'actionNonce',l:'Action nonce',req:1},{n:'decision',l:'Decision',req:1,t:'select',opts:['APPROVE','REJECT']},
      {n:'responder',l:'Responder',req:1},{n:'signature',l:'Signature',req:1},{n:'comments',l:'Comments'}]},
  ]);
}
/* ---------- refresh ---------- */
function renderKpis(){
  const src=Object.values(sources)[0];const conf=src?src.state:'unknown';
  document.getElementById('kd-kpis').innerHTML='<div class="kd-card"><div class="kd-kpi '+(conf==='configured'?'kd-ok':'kd-err')+'">'+esc(conf)+'</div><div class="kd-muted">upstream</div></div>'
    +'<div class="kd-card"><div class="kd-kpi">'+esc(agents.length)+'</div><div class="kd-muted">registered agents</div></div>'
    +'<div class="kd-card"><div class="kd-kpi">'+esc(models.length)+'</div><div class="kd-muted">models</div></div>'
    +'<div class="kd-card"><div class="kd-kpi">'+esc((releases||[]).length)+'</div><div class="kd-muted">releases</div></div>';
}
async function refresh(){
  const sr=await fetch('/api/kalef-desk/sources',{credentials:'same-origin'});
  sources=sr.ok?await sr.json():{};
  const s=sources['kalef'];
  if(s&&s.state==='configured'){
    const [d,a,p,m,x,i,r,c,co]=await Promise.all([
      call('api/v1/dashboard'),call('api/v1/agents'),call('api/v1/registry/participation'),
      call('api/v1/models'),call('api/v1/experiments'),call('api/v1/improvements'),
      call('api/v1/releases'),call('api/v1/memory/contradictions'),call('api/v1/learning/collaboration')]);
    if(d.ok)dash=d.body;if(a.ok)agents=a.body.agents||[];if(p.ok)participation=p.body;
    if(m.ok)models=Array.isArray(m.body)?m.body:(m.body.models||[]);
    if(x.ok)experiments=Array.isArray(x.body)?x.body:(x.body.experiments||[]);
    if(i.ok)improvements=Array.isArray(i.body)?i.body:(i.body.improvements||[]);
    if(r.ok)releases=Array.isArray(r.body)?r.body:(r.body.releases||[]);
    if(c.ok)contradictions=Array.isArray(c.body)?c.body:(c.body.contradictions||[]);
    if(co.ok)collaboration=co.body;
  }
  renderKpis();renderOverview();renderAgents();renderExperiments();renderImprovements();renderModels();renderReleases();renderKnowledge();renderSignals();renderApprovals();
  document.getElementById('kd-updated').textContent='Fetched '+new Date().toISOString();
}
document.getElementById('kd-refresh').addEventListener('click',refresh);
refresh();
})();
</script>
"""
