"""Workflow designer + template library console (OMEGA777 §2.2, §2.4).

Browses the Workflow Fabric governed-action registry as templates, composes a draft
definition (approval/signing gates followed by one registered non-financial action),
validates it and saves immutable versions in the fabric's MSSQL store through a signed
same-origin proxy to ``/api/v1/workflow/designer``. Saving a draft has no runtime
effect. Publishing is never done here directly: the page submits a
``workflow.definition.publish`` governed run through ``/api/workflow-fabric/runs`` with an
Idempotency-Key, and an independent approver must approve it in the Workflow Fabric console.
"""

from __future__ import annotations

import os
import re
import secrets
import time
import uuid
from typing import Callable, Optional

import requests
from flask import Flask, Response, jsonify, request
from workflow_fabric import _current_user, actor_assertion, sign

NAV = [("Operations", "Workflow Designer", "/workflow-designer")]

_GUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
_ROUTES = (
    ("GET", re.compile(r"^templates$")),
    ("GET", re.compile(r"^definitions$")),
    ("GET", re.compile(rf"^definitions/{_GUID}$")),
    ("POST", re.compile(r"^validate$")),
    ("POST", re.compile(r"^definitions$")),
    ("POST", re.compile(rf"^definitions/{_GUID}/versions$")),
)
_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
_UPSTREAM_PREFIX = "/api/v1/workflow/designer"


def _allowed(method: str, sub: str) -> Optional[bool]:
    """True if allowed, False if the path exists but not for this method, None if unknown."""
    known = [m for m, rx in _ROUTES if rx.match(sub)]
    if not known:
        return None
    return method in known


def register(
    app: Flask,
    page: Callable[[str, str, str], str],
    base_url: Optional[str] = None,
    hmac_key: Optional[str] = None,
    http: Optional[requests.Session] = None,
) -> None:
    base = (
        base_url if base_url is not None else os.getenv("WORKFLOW_FABRIC_URL", "")
    ).rstrip("/")
    key = (
        hmac_key if hmac_key is not None else os.getenv("WORKFLOW_FABRIC_LICK_KEY", "")
    )
    client = http or requests.Session()

    @app.route("/workflow-designer")
    def workflow_designer_page():  # noqa: ANN202
        return page("Workflow Designer", "/workflow-designer", _BODY)

    @app.route("/api/workflow-designer/<path:sub>", methods=["GET", "POST"])
    def workflow_designer_proxy(sub: str):  # noqa: ANN202
        user = _current_user()
        if not user:
            return jsonify({"error": "unauthorized"}), 401
        missing = [
            name
            for name, value in (
                ("WORKFLOW_FABRIC_URL", base),
                ("WORKFLOW_FABRIC_LICK_KEY", key),
            )
            if not value
        ]
        if missing:
            return (
                jsonify(
                    {
                        "error": "activation_required",
                        "missing": missing,
                        "detail": " and ".join(missing) + " must be configured",
                    }
                ),
                503,
            )
        allowed = _allowed(request.method, sub)
        if allowed is None:
            return jsonify({"error": "not_found"}), 404
        if not allowed:
            return jsonify({"error": "method_not_allowed"}), 405
        if not (user.get("email") or user.get("sub")):
            return (
                jsonify({"error": "unauthorized", "detail": "session has no subject"}),
                401,
            )

        correlation = request.headers.get("X-Correlation-Id", "")
        if not _CORRELATION.match(correlation):
            correlation = str(uuid.uuid4())
        body = request.get_data() if request.method == "POST" else b""
        path = f"{_UPSTREAM_PREFIX}/{sub}"
        ts = str(int(time.time()))
        nonce = secrets.token_hex(16)
        actor = actor_assertion(user)
        headers = {
            "X-Kore-LICK-Signature": sign(
                key, request.method, path, ts, nonce, body, actor
            ),
            "X-Kore-LICK-Timestamp": ts,
            "X-Kore-LICK-Nonce": nonce,
            "X-Kore-Actor": actor,
            "X-Correlation-Id": correlation,
        }
        if request.method == "POST":
            headers["Content-Type"] = "application/json"
        try:
            upstream = client.request(
                request.method,
                base + path,
                data=body or None,
                headers=headers,
                timeout=15,
            )
        except requests.RequestException:
            return (
                jsonify({"error": "fabric_unreachable", "correlationId": correlation}),
                502,
            )
        resp = Response(
            upstream.content, status=upstream.status_code, mimetype="application/json"
        )
        resp.headers["X-Correlation-Id"] = correlation
        return resp


_BODY = r"""
<style>
.wd-sec{margin:22px 0 8px;font-weight:600}
.wd-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px}
.wd-t{width:100%;border-collapse:collapse;font-size:13px}
.wd-t th,.wd-t td{border-bottom:1px solid rgba(255,255,255,.08);padding:6px 8px;text-align:left;vertical-align:top}
.wd-t code{font-size:11px}
.wd-btn{padding:4px 10px;border-radius:4px;border:1px solid #4a90d9;background:transparent;color:inherit;cursor:pointer;margin-right:4px}
.wd-btn:disabled{opacity:.45;cursor:not-allowed}
.wd-err{color:#ff8080}.wd-ok{color:#7fd98a}.wd-muted{opacity:.7;font-size:12px}
.wd-form input,.wd-form select,.wd-form textarea{width:100%;margin:3px 0 8px;padding:6px;background:rgba(0,0,0,.25);color:inherit;border:1px solid rgba(255,255,255,.15);border-radius:4px}
.wd-step{display:flex;gap:8px;align-items:center;margin:4px 0}
.wd-step select,.wd-step input{width:auto;margin:0}
#wd-detail pre{white-space:pre-wrap;font-size:11px;max-height:280px;overflow:auto}
</style>
<div id="wd-banner"></div>
<p class="wd-muted">Drafts are stored as immutable versions and have no runtime effect. Publishing submits a
<code>workflow.definition.publish</code> governed run; another approver must approve it in the
<a href="/workflow-fabric">Workflow Fabric</a> console. Only registered, non-financial fabric actions can be used.</p>

<div class="wd-sec">Template library (governed-action registry)</div>
<table class="wd-t"><thead><tr><th>Action</th><th>Category</th><th>Required gates</th><th>Parameters</th><th>Enabled</th><th></th></tr></thead><tbody id="wd-templates"><tr><td colspan="6">Loading…</td></tr></tbody></table>

<div class="wd-sec">Compose definition <span id="wd-editing" class="wd-muted"></span></div>
<div class="wd-card wd-form">
  <label>Name</label><input id="wd-name" maxlength="128" placeholder="e.g. Ops notice with dual approval">
  <label>Description</label><input id="wd-desc" maxlength="1024">
  <div><b>Gates</b> <span class="wd-muted">(run in order before the action)</span></div>
  <div id="wd-gates"></div>
  <button class="wd-btn" id="wd-add-approval">+ Approval gate</button><button class="wd-btn" id="wd-add-signing">+ Signing gate</button>
  <div style="margin-top:10px"><b>Action</b></div>
  <select id="wd-action"></select>
  <div id="wd-params"></div>
  <label>Change note</label><input id="wd-note" maxlength="1024">
  <button class="wd-btn" id="wd-validate">Validate</button>
  <button class="wd-btn" id="wd-save">Save draft version</button>
  <button class="wd-btn" id="wd-new">New definition</button>
  <div id="wd-result" style="margin-top:8px"></div>
</div>

<div class="wd-sec">Definitions</div>
<table class="wd-t"><thead><tr><th>Name</th><th>Latest</th><th>Published</th><th>Updated</th><th></th></tr></thead><tbody id="wd-defs"></tbody></table>
<div id="wd-detail" class="wd-card" style="display:none;margin-top:10px"></div>

<script>
(function(){
const API='/api/workflow-designer/';
const FABRIC='/api/workflow-fabric/';
const PUBLISH_KEY='workflow.definition.publish';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uid=()=>crypto.randomUUID();
let templates=[],publishAction=null,limits={maxSteps:10,maxQuorum:5},gates=[],editing=null,publishIdem={};
async function call(base,path,opts={}){
  const h={'X-Correlation-Id':uid()};
  if(opts.body!==undefined){h['Content-Type']='application/json';}
  if(opts.idem){h['Idempotency-Key']=opts.idem;}
  const r=await fetch(base+path,{method:opts.body!==undefined?'POST':'GET',headers:h,body:opts.body!==undefined?JSON.stringify(opts.body):undefined,credentials:'same-origin'});
  let j=null;try{j=await r.json();}catch(e){}
  if(!r.ok){const err=new Error((j&&(j.detail||j.error))||('HTTP '+r.status));err.body=j;throw err;}
  return j;
}
const api=(p,o)=>call(API,p,o);
function banner(msg,ok){document.getElementById('wd-banner').innerHTML=msg?'<div class="wd-card '+(ok?'wd-ok':'wd-err')+'">'+esc(msg)+'</div>':'';}
async function guarded(fn){try{await fn();}catch(e){banner(e.message,false);}}
function publishBlocker(){
  if(!publishAction||!publishAction.registered){return 'Publish disabled: governed action '+PUBLISH_KEY+' is not registered in the Workflow Fabric.';}
  if(!publishAction.enabled){return 'Publish disabled: governed action '+PUBLISH_KEY+' is disabled in the fabric action registry.';}
  return null;
}
function gatesLabel(t){const g=[];if(t.requiredApprovals){g.push(t.requiredApprovals+' approval ('+t.approverRole+')');}if(t.requiredSignatures){g.push(t.requiredSignatures+' signature ('+t.signerRole+')');}return g.join(', ')||'none (designer adds one approval)';}
async function loadTemplates(){
  const t=await api('templates');
  templates=t.templates||[];publishAction=t.publishAction;limits=t.limits||limits;
  document.getElementById('wd-templates').innerHTML=templates.length?templates.map(x=>'<tr><td><b>'+esc(x.displayName)+'</b><br><code>'+esc(x.key)+'</code> v'+esc(x.version)+'<br><small>'+esc(x.description)+'</small></td><td>'+esc(x.category)+'</td><td>'+esc(gatesLabel(x))+'</td><td>'+(x.parameters||[]).map(p=>'<code>'+esc(p.name)+'</code>'+(p.required?'*':'')).join(', ')+'</td><td>'+(x.enabled?'yes':'<span class="wd-err">disabled</span>')+'</td><td><button class="wd-btn" data-use="'+esc(x.key)+'"'+(x.enabled?'':' disabled title="Action is disabled in the fabric registry"')+'>Use template</button></td></tr>').join(''):'<tr><td colspan="6">The fabric registry has no composable actions.</td></tr>';
  document.getElementById('wd-action').innerHTML=templates.filter(x=>x.enabled).map(x=>'<option value="'+esc(x.key)+'">'+esc(x.displayName)+' ('+esc(x.key)+')</option>').join('');
  renderParams({});
}
function renderGates(){
  document.getElementById('wd-gates').innerHTML=gates.length?gates.map((g,i)=>'<div class="wd-step">'+(i+1)+'. <select data-gtype="'+i+'"><option value="approval"'+(g.type==='approval'?' selected':'')+'>Approval</option><option value="signing"'+(g.type==='signing'?' selected':'')+'>Signing</option></select> quorum <input type="number" min="1" max="'+esc(limits.maxQuorum)+'" value="'+esc(g.quorum)+'" data-gq="'+i+'" style="width:70px"><button class="wd-btn" data-gup="'+i+'">↑</button><button class="wd-btn" data-gdown="'+i+'">↓</button><button class="wd-btn" data-gdel="'+i+'">Remove</button></div>').join(''):'<div class="wd-muted">No gates yet.</div>';
}
function renderParams(values){
  const t=templates.find(x=>x.key===document.getElementById('wd-action').value);
  document.getElementById('wd-params').innerHTML=((t&&t.parameters)||[]).map(p=>'<label>'+esc(p.name)+' <small>'+esc(p.description)+(p.required?' (required at run time if left blank)':'')+'</small></label><input data-p="'+esc(p.name)+'" data-t="'+esc(p.type)+'" value="'+esc(values[p.name]??'')+'">').join('');
}
function definition(){
  const params={};
  document.querySelectorAll('#wd-params [data-p]').forEach(i=>{if(i.value!==''){params[i.dataset.p]=i.dataset.t==='number'?Number(i.value):(i.dataset.t==='boolean'?i.value==='true':i.value);}});
  return {steps:gates.map(g=>({type:g.type,quorum:Number(g.quorum)})).concat([{type:'action',actionKey:document.getElementById('wd-action').value,parameters:params}])};
}
function load(def){
  const steps=(def&&def.steps)||[];
  gates=steps.filter(s=>s.type!=='action').map(s=>({type:s.type,quorum:s.quorum}));
  const a=steps.find(s=>s.type==='action');
  if(a){document.getElementById('wd-action').value=a.actionKey;}
  renderGates();renderParams((a&&a.parameters)||{});
}
function showValidation(v){
  const el=document.getElementById('wd-result');
  el.innerHTML=v.valid?'<span class="wd-ok">Valid · digest <code>'+esc(v.digest)+'</code></span>'+(v.runtimeParameters&&v.runtimeParameters.length?'<br><small>Supplied when a run starts: '+v.runtimeParameters.map(esc).join(', ')+'</small>':''):'<span class="wd-err">Invalid:</span><ul>'+(v.errors||[]).map(e=>'<li class="wd-err">'+esc(e)+'</li>').join('')+'</ul>';
}
function setEditing(d){
  editing=d;
  document.getElementById('wd-editing').textContent=d?('editing "'+d.name+'", latest v'+d.latestVersion):'(new definition)';
  document.getElementById('wd-name').disabled=!!d;document.getElementById('wd-desc').disabled=!!d;
  if(d){document.getElementById('wd-name').value=d.name;document.getElementById('wd-desc').value=d.description||'';}
}
async function loadDefs(){
  const ds=await api('definitions');
  document.getElementById('wd-defs').innerHTML=ds.length?ds.map(d=>'<tr><td><a href="#" data-def="'+esc(d.id)+'">'+esc(d.name)+'</a><br><small>'+esc(d.description)+'</small></td><td>v'+esc(d.latestVersion)+'</td><td>'+(d.publishedVersion?'v'+esc(d.publishedVersion):'—')+'</td><td>'+esc(d.updatedAt)+'</td><td><button class="wd-btn" data-def="'+esc(d.id)+'">Open</button></td></tr>').join(''):'<tr><td colspan="5">No definitions saved yet.</td></tr>';
}
async function openDef(id){
  const d=await api('definitions/'+id);
  const blocker=publishBlocker();
  const el=document.getElementById('wd-detail');el.style.display='block';
  el.innerHTML='<b>'+esc(d.name)+'</b> · latest v'+esc(d.latestVersion)+' · published '+(d.publishedVersion?'v'+esc(d.publishedVersion):'none')+
    (blocker?'<div class="wd-err">'+esc(blocker)+'</div>':'')+
    '<table class="wd-t" style="margin-top:8px"><thead><tr><th>Version</th><th>Status</th><th>Action</th><th>Digest</th><th>Author</th><th>Note</th><th></th></tr></thead><tbody>'+
    d.versions.map(v=>'<tr><td>v'+esc(v.version)+'</td><td>'+esc(v.status)+(v.publishRunId?'<br><small>run <code>'+esc(v.publishRunId.slice(0,8))+'</code></small>':'')+'</td><td><code>'+esc(v.actionKey)+'</code></td><td><code>'+esc(v.digest.slice(0,16))+'</code></td><td>'+esc(v.createdBy)+'<br><small>'+esc(v.createdAt)+'</small></td><td>'+esc(v.changeNote)+'</td><td>'+
      '<button class="wd-btn" data-edit="'+esc(v.version)+'">Load</button>'+
      (v.status==='Draft'?'<button class="wd-btn" data-publish="'+esc(v.version)+'" data-digest="'+esc(v.digest)+'"'+(blocker?' disabled title="'+esc(blocker)+'"':'')+'>Request publish</button>':'')+'</td></tr>').join('')+'</tbody></table>'+
    '<div class="wd-sec">Publish runs</div>'+(d.publishRuns.length?'<table class="wd-t"><thead><tr><th>Run</th><th>Version</th><th>Status</th><th>Requested by</th><th>Updated</th></tr></thead><tbody>'+d.publishRuns.map(r=>'<tr><td><code>'+esc(r.id.slice(0,8))+'</code></td><td>v'+esc(r.version)+'</td><td>'+esc(r.status)+(r.lastError?'<br><small class="wd-err">'+esc(r.lastError)+'</small>':'')+'</td><td>'+esc(r.initiatedBy)+'</td><td>'+esc(r.updatedAt)+'</td></tr>').join('')+'</tbody></table>':'<div class="wd-muted">No publish requests yet.</div>');
  el.dataset.id=d.id;el._def=d;
}
document.addEventListener('click',e=>{const t=e.target.closest('[data-use],[data-gup],[data-gdown],[data-gdel],[data-def],[data-edit],[data-publish]');if(!t)return;e.preventDefault();
  guarded(async()=>{
    const d=t.dataset;
    if(d.use){const x=templates.find(y=>y.key===d.use);setEditing(null);document.getElementById('wd-name').value='';load(x.definition);document.getElementById('wd-result').innerHTML='';}
    else if(d.gup){const i=+d.gup;if(i>0){[gates[i-1],gates[i]]=[gates[i],gates[i-1]];renderGates();}}
    else if(d.gdown){const i=+d.gdown;if(i<gates.length-1){[gates[i+1],gates[i]]=[gates[i],gates[i+1]];renderGates();}}
    else if(d.gdel){gates.splice(+d.gdel,1);renderGates();}
    else if(d.def){await openDef(d.def);}
    else if(d.edit){const det=document.getElementById('wd-detail')._def;const v=det.versions.find(x=>String(x.version)===d.edit);setEditing(det);load(v.definition);document.getElementById('wd-result').innerHTML='<span class="wd-muted">Loaded v'+esc(v.version)+'; saving creates v'+esc(det.latestVersion+1)+'.</span>';}
    else if(d.publish){
      const det=document.getElementById('wd-detail')._def;
      const reason=prompt('Reason for publishing v'+d.publish+' of "'+det.name+'" (recorded in audit)');
      if(reason===null)return;
      const k=det.id+':'+d.publish+':'+d.digest;
      publishIdem[k]=publishIdem[k]||uid();
      const r=await call(FABRIC,'runs',{body:{actionKey:PUBLISH_KEY,parameters:{definitionId:det.id,version:Number(d.publish),definitionDigest:d.digest},reason:reason||null},idem:publishIdem[k]});
      delete publishIdem[k];
      banner('Publish run '+r.id+' submitted ('+r.status+'). An approver must approve it in the Workflow Fabric console.',true);
      await openDef(det.id);
    }
  });
});
document.addEventListener('change',e=>{const t=e.target;
  if(t.dataset.gtype!==undefined){gates[+t.dataset.gtype].type=t.value;}
  else if(t.dataset.gq!==undefined){gates[+t.dataset.gq].quorum=t.value;}
  else if(t.id==='wd-action'){renderParams({});}
});
function addGate(type){if(gates.length+1>=limits.maxSteps){banner('A definition has at most '+limits.maxSteps+' steps.',false);return;}gates.push({type:type,quorum:1});renderGates();}
document.getElementById('wd-add-approval').addEventListener('click',()=>addGate('approval'));
document.getElementById('wd-add-signing').addEventListener('click',()=>addGate('signing'));
document.getElementById('wd-new').addEventListener('click',()=>{setEditing(null);document.getElementById('wd-name').value='';document.getElementById('wd-desc').value='';gates=[];renderGates();renderParams({});document.getElementById('wd-result').innerHTML='';});
document.getElementById('wd-validate').addEventListener('click',()=>guarded(async()=>{showValidation(await api('validate',{body:{definition:definition()}}));}));
document.getElementById('wd-save').addEventListener('click',()=>guarded(async()=>{
  const note=document.getElementById('wd-note').value||null;
  try{
    const r=editing
      ?await api('definitions/'+editing.id+'/versions',{body:{expectedLatestVersion:editing.latestVersion,definition:definition(),changeNote:note}})
      :await api('definitions',{body:{name:document.getElementById('wd-name').value,description:document.getElementById('wd-desc').value||null,definition:definition(),changeNote:note}});
    banner('Saved draft v'+r.version+' (digest '+r.digest.slice(0,16)+'…).',true);
    document.getElementById('wd-note').value='';
    await loadDefs();await openDef(r.id);setEditing(document.getElementById('wd-detail')._def);
  }catch(e){if(e.body&&e.body.validation){showValidation(e.body.validation);}throw e;}
}));
setEditing(null);renderGates();
guarded(async()=>{await loadTemplates();await loadDefs();});
})();
</script>
"""
