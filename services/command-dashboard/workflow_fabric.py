"""Workflow Fabric management console + signed proxy to the KoreWorkflow.Fabric service.

The browser never talks to the fabric directly. Every call goes through this proxy,
which requires an authenticated portal session, asserts the operator identity in
``X-Kore-Actor`` and LICK-signs the request (HMAC-SHA256 over method, path, timestamp,
nonce, body digest and actor). The fabric re-checks roles, tenant, separation of
duties, quorum and signatures; this layer holds no workflow state.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import uuid
from typing import Callable, Optional

import requests
from flask import Flask, Response, g, jsonify, request, session

_ALLOWED = re.compile(
    r"^(me|summary|actions|actions/[a-z0-9.\-]+/enabled|runs|runs/[0-9a-f\-]{36}"
    r"|runs/[0-9a-f\-]{36}/cancel|gates|gates/[0-9a-f\-]{36}/decision|dead-letters"
    r"|dead-letters/[0-9a-f\-]{36}/(retry|discard)|signer-keys|signer-keys/[0-9a-f]{32}/(activate|revoke)"
    r"|audit|audit/verify|readyz)$"
)
_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")


def sign(
    key: str,
    method: str,
    path_and_query: str,
    timestamp: str,
    nonce: str,
    body: bytes,
    actor: str,
) -> str:
    canonical = "\n".join(
        [
            method.upper(),
            path_and_query,
            timestamp,
            nonce,
            hashlib.sha256(body).hexdigest(),
            actor,
        ]
    )
    return hmac.new(key.encode(), canonical.encode(), hashlib.sha256).hexdigest()


def actor_assertion(user: dict) -> str:
    claims = {
        "sub": (user.get("email") or user.get("sub") or "").strip(),
        "name": user.get("name"),
        "email": user.get("email"),
        "tenant": user.get("tenant") or "platform",
        "roles": list(user.get("roles") or []),
    }
    raw = json.dumps(claims, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _current_user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def register_workflow_fabric(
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

    @app.route("/workflow-fabric")
    def workflow_fabric_page():  # noqa: ANN202
        return page("Workflow Fabric", "/workflow-fabric", _BODY)

    @app.route("/api/workflow-fabric/<path:sub>", methods=["GET", "POST"])
    def workflow_fabric_proxy(sub: str):  # noqa: ANN202
        user = _current_user()
        if not user:
            return jsonify({"error": "unauthorized"}), 401
        if not base or not key:
            return (
                jsonify(
                    {
                        "error": "activation_required",
                        "detail": "WORKFLOW_FABRIC_URL and WORKFLOW_FABRIC_LICK_KEY must be configured",
                    }
                ),
                503,
            )
        if not _ALLOWED.match(sub):
            return jsonify({"error": "not_found"}), 404
        if not (user.get("email") or user.get("sub")):
            return (
                jsonify({"error": "unauthorized", "detail": "session has no subject"}),
                401,
            )

        correlation = request.headers.get("X-Correlation-Id", "")
        if not _CORRELATION.match(correlation):
            correlation = str(uuid.uuid4())
        body = request.get_data() if request.method == "POST" else b""
        query = request.query_string.decode()
        # readyz is the service's anonymous probe; it still reports dependencies when MSSQL (and so LICK nonce storage) is down.
        prefix = "" if sub == "readyz" else "/api/v1/workflow"
        path = f"{prefix}/{sub}" + (f"?{query}" if query else "")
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
        idem = request.headers.get("Idempotency-Key")
        if idem:
            headers["Idempotency-Key"] = idem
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
        if "Idempotent-Replayed" in upstream.headers:
            resp.headers["Idempotent-Replayed"] = upstream.headers[
                "Idempotent-Replayed"
            ]
        return resp


_BODY = r"""
<style>
.wf-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:18px}
.wf-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px}
.wf-card b{display:block;font-size:22px}
.wf-sec{margin:22px 0 8px;font-weight:600}
.wf-t{width:100%;border-collapse:collapse;font-size:13px}
.wf-t th,.wf-t td{border-bottom:1px solid rgba(255,255,255,.08);padding:6px 8px;text-align:left;vertical-align:top}
.wf-t code{font-size:11px}
.wf-btn{padding:4px 10px;border-radius:4px;border:1px solid #4a90d9;background:transparent;color:inherit;cursor:pointer;margin-right:4px}
.wf-btn.danger{border-color:#d9534f}
.wf-err{color:#ff8080}.wf-ok{color:#7fd98a}
.wf-dep{overflow-wrap:anywhere;font-size:12px}
#wf-detail pre{white-space:pre-wrap;font-size:11px;max-height:320px;overflow:auto}
.wf-form input,.wf-form select,.wf-form textarea{width:100%;margin:3px 0 8px;padding:6px;background:rgba(0,0,0,.25);color:inherit;border:1px solid rgba(255,255,255,.15);border-radius:4px}
</style>
<div id="wf-banner"></div>
<div class="wf-grid" id="wf-summary"></div>

<div class="wf-sec">Activation dependencies</div>
<div class="wf-grid" id="wf-deps"></div>

<div class="wf-sec">Start a governed action</div>
<div class="wf-card wf-form">
  <select id="wf-action"></select>
  <div id="wf-params"></div>
  <input id="wf-reason" placeholder="Reason (recorded in audit)">
  <button class="wf-btn" id="wf-start">Start run</button> <span id="wf-start-msg"></span>
</div>

<div class="wf-sec">Pending approvals &amp; signatures</div>
<table class="wf-t"><thead><tr><th>Gate</th><th>Action</th><th>Initiator</th><th>Quorum</th><th>Payload digest</th><th></th></tr></thead><tbody id="wf-gates"></tbody></table>

<div class="wf-sec">Dead letters</div>
<table class="wf-t"><thead><tr><th>Run</th><th>Action</th><th>Error</th><th>Attempts</th><th>Created</th><th></th></tr></thead><tbody id="wf-dlq"></tbody></table>

<div class="wf-sec">Runs</div>
<table class="wf-t"><thead><tr><th>Run</th><th>Action</th><th>Status</th><th>Initiator</th><th>Attempts</th><th>Updated</th><th></th></tr></thead><tbody id="wf-runs"></tbody></table>
<div id="wf-detail" class="wf-card" style="display:none;margin-top:10px"></div>

<div class="wf-sec">Action registry</div>
<table class="wf-t"><thead><tr><th>Key</th><th>Name</th><th>Approvals</th><th>Signatures</th><th>Retries</th><th>Enabled</th><th></th></tr></thead><tbody id="wf-actions"></tbody></table>

<div class="wf-sec">Signer keys (ECDSA P-256, private key stays in this browser)</div>
<div class="wf-card">
  <button class="wf-btn" id="wf-genkey">Generate &amp; register my signing key</button> <span id="wf-key-msg"></span>
  <table class="wf-t" style="margin-top:8px"><thead><tr><th>Key id</th><th>Owner</th><th>Active</th><th>Activated by</th><th></th></tr></thead><tbody id="wf-keys"></tbody></table>
</div>

<div class="wf-sec">Audit trail <button class="wf-btn" id="wf-verify">Verify hash chain</button> <span id="wf-verify-msg"></span></div>
<table class="wf-t"><thead><tr><th>#</th><th>Event</th><th>Actor</th><th>Run</th><th>When</th><th>Hash</th></tr></thead><tbody id="wf-audit"></tbody></table>

<script>
(function(){
const API='/api/workflow-fabric/';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uid=()=>crypto.randomUUID();
let actions=[];
async function call(path,opts={}){
  const h={'X-Correlation-Id':uid()};
  if(opts.body!==undefined){h['Content-Type']='application/json';}
  if(opts.idem){h['Idempotency-Key']=opts.idem;}
  const r=await fetch(API+path,{method:opts.body!==undefined?'POST':'GET',headers:h,body:opts.body!==undefined?JSON.stringify(opts.body):undefined,credentials:'same-origin'});
  let j=null;try{j=await r.json();}catch(e){}
  if(!r.ok){throw new Error((j&&(j.detail||j.error))||('HTTP '+r.status));}
  return j;
}
function banner(msg,ok){document.getElementById('wf-banner').innerHTML=msg?'<div class="wf-card '+(ok?'wf-ok':'wf-err')+'">'+esc(msg)+'</div>':'';}
async function guarded(fn){try{await fn();}catch(e){banner(e.message,false);}}
function renderDeps(deps){
  document.getElementById('wf-deps').innerHTML=Object.entries(deps||{}).map(([k,v])=>{const ok=v==='ready'||v==='configured';return '<div class="wf-card">'+esc(k)+'<div class="wf-dep '+(ok?'wf-ok':'wf-err')+'">'+esc(v)+'</div></div>';}).join('');
}
async function loadSummary(){
  let s;
  try{s=await call('summary');}
  catch(e){
    try{const r=await fetch(API+'readyz',{headers:{'X-Correlation-Id':uid()},credentials:'same-origin'});const j=await r.json();renderDeps(j.dependencies);}catch(_){}
    throw e;
  }
  const cards=[['Open gates',s.openGates],['Dead letters',s.openDeadLetters],['Undispatched events',s.undispatchedEvents]]
    .concat(Object.entries(s.runs||{}).map(([k,v])=>[k,v]));
  document.getElementById('wf-summary').innerHTML=cards.map(([k,v])=>'<div class="wf-card">'+esc(k)+'<b>'+esc(v)+'</b></div>').join('');
  renderDeps(s.dependencies);
}
function renderParams(){
  const a=actions.find(x=>x.key===document.getElementById('wf-action').value);
  const ps=(a&&a.descriptor&&a.descriptor.parameters)||[];
  document.getElementById('wf-params').innerHTML=ps.map(p=>'<label>'+esc(p.name)+(p.required?' *':'')+' <small>'+esc(p.description)+'</small></label>'+
    (p.maxLength>300?'<textarea data-p="'+esc(p.name)+'" data-t="'+esc(p.type)+'"></textarea>':'<input data-p="'+esc(p.name)+'" data-t="'+esc(p.type)+'">')).join('');
}
async function loadActions(){
  actions=await call('actions');
  const sel=document.getElementById('wf-action');
  sel.innerHTML=actions.filter(a=>a.enabled&&a.registered).map(a=>'<option value="'+esc(a.key)+'">'+esc(a.displayName)+' ('+esc(a.key)+')</option>').join('');
  renderParams();
  document.getElementById('wf-actions').innerHTML=actions.map(a=>{const d=a.descriptor||{};return '<tr><td><code>'+esc(a.key)+'</code></td><td>'+esc(a.displayName)+'</td><td>'+esc(d.requiredApprovals)+'</td><td>'+esc(d.requiredSignatures)+'</td><td>'+esc(d.maxAttempts)+'</td><td>'+(a.enabled?'yes':'no')+'</td><td><button class="wf-btn" data-toggle="'+esc(a.key)+'" data-en="'+(a.enabled?'0':'1')+'">'+(a.enabled?'Disable':'Enable')+'</button></td></tr>';}).join('');
}
async function loadGates(){
  const gs=await call('gates');
  document.getElementById('wf-gates').innerHTML=gs.length?gs.map(x=>'<tr><td>'+esc(x.kind)+'<br><code>'+esc(x.id)+'</code></td><td>'+esc(x.actionKey)+'<br><small>'+esc(x.reason)+'</small></td><td>'+esc(x.initiatedBy)+'</td><td>'+esc(x.approvals)+' / '+esc(x.requiredCount)+'<br><small>'+esc(x.requiredRole)+'</small></td><td><code>'+esc(x.payloadDigest)+'</code></td><td>'+
    (x.kind==='Signing'?'<button class="wf-btn" data-sign="'+esc(x.id)+'" data-str="'+esc(x.signingString)+'">Sign</button>':'<button class="wf-btn" data-approve="'+esc(x.id)+'">Approve</button>')+
    '<button class="wf-btn danger" data-reject="'+esc(x.id)+'">Reject</button></td></tr>').join(''):'<tr><td colspan="6">No open gates.</td></tr>';
}
async function loadDlq(){
  const ds=await call('dead-letters');
  document.getElementById('wf-dlq').innerHTML=ds.length?ds.map(d=>'<tr><td><code>'+esc(d.runId)+'</code></td><td>'+esc(d.actionKey)+'</td><td class="wf-err">'+esc(d.error)+'</td><td>'+esc(d.attempts)+'</td><td>'+esc(d.createdAt)+'</td><td><button class="wf-btn" data-retry="'+esc(d.id)+'">Retry</button><button class="wf-btn danger" data-discard="'+esc(d.id)+'">Discard</button></td></tr>').join(''):'<tr><td colspan="6">No open dead letters.</td></tr>';
}
let lastStartedRun=null;
async function loadRuns(){
  const rs=await call('runs?take=50');
  if(lastStartedRun){
    const msg=document.getElementById('wf-start-msg');
    let started=rs.find(r=>r.id===lastStartedRun);
    if(!started){try{started=(await call('runs/'+lastStartedRun)).run;}catch(e){msg.innerHTML='<span class="wf-err">Run '+esc(lastStartedRun)+' · '+esc(e.message)+'</span>';}}
    if(started){msg.innerHTML='<span class="wf-ok">Run '+esc(started.id)+' · '+esc(started.status)+'</span>';}
  }
  document.getElementById('wf-runs').innerHTML=rs.length?rs.map(r=>'<tr><td><a href="#" data-run="'+esc(r.id)+'"><code>'+esc(r.id.slice(0,8))+'</code></a></td><td>'+esc(r.actionKey)+'</td><td>'+esc(r.status)+(r.lastError?'<br><small class="wf-err">'+esc(r.lastError)+'</small>':'')+'</td><td>'+esc(r.initiatedBy)+'</td><td>'+esc(r.attemptCount)+'</td><td>'+esc(r.updatedAt)+'</td><td>'+
    (['Pending','AwaitingApproval','AwaitingSignature','DeadLettered'].includes(r.status)?'<button class="wf-btn danger" data-cancel="'+esc(r.id)+'">Cancel</button>':'')+'</td></tr>').join(''):'<tr><td colspan="7">No runs yet.</td></tr>';
}
async function loadKeys(){
  const ks=await call('signer-keys');
  document.getElementById('wf-keys').innerHTML=ks.length?ks.map(k=>'<tr><td><code>'+esc(k.id)+'</code></td><td>'+esc(k.owner)+'</td><td>'+(k.revokedAt?'revoked':(k.active?'yes':'pending activation'))+'</td><td>'+esc(k.activatedBy)+'</td><td>'+
    (!k.active&&!k.revokedAt?'<button class="wf-btn" data-activate="'+esc(k.id)+'">Activate</button>':'')+(!k.revokedAt?'<button class="wf-btn danger" data-revoke="'+esc(k.id)+'">Revoke</button>':'')+'</td></tr>').join(''):'<tr><td colspan="5">No signer keys registered.</td></tr>';
}
async function loadAudit(){
  const es=await call('audit?take=50');
  document.getElementById('wf-audit').innerHTML=es.map(e=>'<tr><td>'+esc(e.sequence)+'</td><td>'+esc(e.eventType)+'</td><td>'+esc(e.actor)+'</td><td><code>'+esc((e.runId||'').slice(0,8))+'</code></td><td>'+esc(e.occurredAt)+'</td><td><code>'+esc(e.hash.slice(0,16))+'</code></td></tr>').join('');
}
async function refresh(){await guarded(async()=>{await Promise.all([loadSummary(),loadGates(),loadDlq(),loadRuns(),loadKeys(),loadAudit()]);});}
function idb(){return new Promise((res,rej)=>{const r=indexedDB.open('kwf-signer',1);r.onupgradeneeded=()=>r.result.createObjectStore('keys');r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error);});}
async function idbPut(k,v){const db=await idb();return new Promise((res,rej)=>{const t=db.transaction('keys','readwrite');t.objectStore('keys').put(v,k);t.oncomplete=res;t.onerror=()=>rej(t.error);});}
async function idbGet(k){const db=await idb();return new Promise((res,rej)=>{const q=db.transaction('keys').objectStore('keys').get(k);q.onsuccess=()=>res(q.result);q.onerror=()=>rej(q.error);});}
const b64=buf=>btoa(String.fromCharCode(...new Uint8Array(buf)));
async function decide(gate,approve,extra){
  const comment=prompt(approve?'Approval comment (optional)':'Rejection reason');
  if(comment===null)return;
  await call('gates/'+gate+'/decision',{body:Object.assign({approve:approve,comment:comment},extra||{})});
  banner(approve?'Decision recorded.':'Gate rejected.',true);await refresh();
}
document.addEventListener('click',e=>{const t=e.target.closest('[data-approve],[data-reject],[data-sign],[data-retry],[data-discard],[data-cancel],[data-run],[data-toggle],[data-activate],[data-revoke]');if(!t)return;e.preventDefault();
  guarded(async()=>{
    const d=t.dataset;
    if(d.approve){await decide(d.approve,true);}
    else if(d.reject){await decide(d.reject,false);}
    else if(d.sign){
      const rec=await idbGet('active');
      if(!rec){throw new Error('No signing key in this browser. Generate and register one first; another admin must activate it.');}
      const sig=await crypto.subtle.sign({name:'ECDSA',hash:'SHA-256'},rec.privateKey,new TextEncoder().encode(d.str));
      await decide(d.sign,true,{signerKeyId:rec.id,signature:b64(sig)});
    }
    else if(d.retry){if(confirm('Retry this dead-lettered action?')){await call('dead-letters/'+d.retry+'/retry',{body:{}});await refresh();}}
    else if(d.discard){if(confirm('Discard (abandon) this run?')){await call('dead-letters/'+d.discard+'/discard',{body:{}});await refresh();}}
    else if(d.cancel){const why=prompt('Cancellation reason');if(why!==null){await call('runs/'+d.cancel+'/cancel',{body:{reason:why}});await refresh();}}
    else if(d.toggle){await call('actions/'+d.toggle+'/enabled',{body:{enabled:d.en==='1'}});await loadActions();await refresh();}
    else if(d.activate){await call('signer-keys/'+d.activate+'/activate',{body:{}});await loadKeys();}
    else if(d.revoke){if(confirm('Revoke this signer key?')){await call('signer-keys/'+d.revoke+'/revoke',{body:{}});await loadKeys();}}
    else if(d.run){const x=await call('runs/'+d.run);const el=document.getElementById('wf-detail');el.style.display='block';el.innerHTML='<b>Run '+esc(x.run.id)+'</b> · '+esc(x.run.status)+' · correlation <code>'+esc(x.run.correlationId)+'</code><pre>'+esc(JSON.stringify({parameters:x.parameters,gates:x.gates,attempts:x.attempts,deadLetters:x.deadLetters,result:x.run.resultJson,audit:x.audit},null,2))+'</pre>';}
  });
});
document.getElementById('wf-action').addEventListener('change',renderParams);
let pendingIdem=null;
document.getElementById('wf-start').addEventListener('click',()=>guarded(async()=>{
  const params={};
  document.querySelectorAll('#wf-params [data-p]').forEach(i=>{if(i.value!==''){params[i.dataset.p]=i.dataset.t==='number'?Number(i.value):(i.dataset.t==='boolean'?i.value==='true':i.value);}});
  pendingIdem=pendingIdem||uid();
  const r=await call('runs',{body:{actionKey:document.getElementById('wf-action').value,parameters:params,reason:document.getElementById('wf-reason').value||null},idem:pendingIdem});
  pendingIdem=null;
  lastStartedRun=r.id;
  document.getElementById('wf-start-msg').innerHTML='<span class="wf-ok">Run '+esc(r.id)+' · '+esc(r.status)+'</span>';
  await refresh();
}));
document.getElementById('wf-genkey').addEventListener('click',()=>guarded(async()=>{
  const kp=await crypto.subtle.generateKey({name:'ECDSA',namedCurve:'P-256'},false,['sign','verify']);
  const spki=b64(await crypto.subtle.exportKey('spki',kp.publicKey));
  const r=await call('signer-keys',{body:{publicKeySpki:spki}});
  await idbPut('active',{id:r.id,privateKey:kp.privateKey});
  document.getElementById('wf-key-msg').innerHTML='<span class="wf-ok">Registered key '+esc(r.id)+' (pending activation by another admin)</span>';
  await loadKeys();
}));
document.getElementById('wf-verify').addEventListener('click',()=>guarded(async()=>{
  const v=await call('audit/verify');
  document.getElementById('wf-verify-msg').innerHTML=v.valid?'<span class="wf-ok">Chain valid ('+esc(v.entriesChecked)+' entries)</span>':'<span class="wf-err">Chain broken at #'+esc(v.brokenAtSequence)+'</span>';
}));
guarded(async()=>{await call('me');await loadActions();await refresh();});
setInterval(refresh,15000);
})();
</script>
"""
