"""Unified approvals and signing inbox (OMEGA777 workstream 21).

Merges two real queues into one operator inbox:

* Workflow Fabric gates, read and decided through the existing signed proxy at
  ``/api/workflow-fabric/gates`` and ``/api/workflow-fabric/gates/<id>/decision``. The
  fabric keeps enforcing roles, tenant, separation of duties, quorum and ECDSA signatures;
  signing reuses the browser-held key the Workflow Fabric console registered.
* KoreApprovals pending approvals. ``KoreApprovals.Module`` only declares
  ``IKoreApprovalsService``; the HTTP host that serves it is ``KoreNet.Approvals.Host``
  (``korenet-approvals`` deployment, ``/api/v1/approvals``). Its approve endpoint enforces
  four-eyes against the JWT actor, so this proxy mints a short-lived JWT for the signed-in
  operator and never forwards a client-supplied ``actorName``.

No decision is taken here: every action calls the owning system's decision endpoint.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import re
import secrets
import time
import uuid
from typing import Callable, Optional

import jwt as pyjwt
import requests
from flask import Flask, Response, g, jsonify, request, session
from workflow_fabric import actor_assertion, sign

NAV = [("Orchestration", "Approvals Inbox", "/approvals-inbox")]

DECIDER_ROLE = "workflow.approver"
_GUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
_ITEM = re.compile(rf"^queue/({_GUID})$")
_DECISION = re.compile(rf"^({_GUID})/(approve|reject)$")
_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
_IDEMPOTENCY = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
_REQUIRED_ENV = (
    "KOREAPPROVALS_URL",
    "KOREAPPROVALS_JWT_SECRET",
    "KOREAPPROVALS_LICK_KEY",
)
_UPSTREAM_PREFIX = "/api/v1/approvals"
_TOKEN_TTL_SECONDS = 120

log = logging.getLogger("korenet.approvals_inbox")


def _current_user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def _subject(user: dict) -> str:
    return (user.get("email") or user.get("sub") or "").strip()


def _key_bytes(secret: str) -> bytes:
    # Mirrors Common.Fabric.Auth.JwtValidationOptions.GetKeyBytes.
    if secret.startswith("base64:"):
        return base64.b64decode(secret[len("base64:") :])
    return secret.encode("utf-8")


def _key_id(key: bytes) -> str:
    # Mirrors JwtValidationOptions.DeriveKeyId.
    return (
        base64.b64encode(hashlib.sha256(key).digest()[:8])
        .decode()
        .replace("+", "-")
        .replace("/", "_")
        .rstrip("=")
    )


def operator_token(
    secret: str, subject: str, issuer: str, audience: str, now: Optional[int] = None
) -> str:
    """Short-lived HS256 JWT naming only the operator, so the host's ResolveActor is them."""
    key = _key_bytes(secret)
    issued = int(now if now is not None else time.time())
    claims = {
        "iss": issuer,
        "aud": audience,
        "sub": subject,
        "unique_name": subject,
        "preferred_username": subject,
        "email": subject,
        "iat": issued,
        "nbf": issued,
        "exp": issued + _TOKEN_TTL_SECONDS,
        "jti": uuid.uuid4().hex,
    }
    return pyjwt.encode(claims, key, algorithm="HS256", headers={"kid": _key_id(key)})


def _activation(missing: list) -> tuple:
    return (
        jsonify(
            {
                "error": "activation_required",
                "source": "koreapprovals",
                "missing": missing,
                "detail": " and ".join(missing)
                + " must be configured (Key Vault references; KOREAPPROVALS_URL is the"
                " korenet-approvals service, e.g. http://korenet-approvals:8080)",
            }
        ),
        503,
    )


def register(
    app: Flask,
    page: Callable[[str, str, str], str],
    env: Optional[dict] = None,
    http: Optional[requests.Session] = None,
) -> None:
    source = env if env is not None else os.environ
    client = http or requests.Session()

    def cfg(name: str, default: str = "") -> str:
        return (source.get(name) or default).strip()

    @app.route("/approvals-inbox")
    def approvals_inbox_page():  # noqa: ANN202
        return page("Approvals Inbox", "/approvals-inbox", _BODY)

    @app.route("/api/approvals-inbox/me")
    def approvals_inbox_me():  # noqa: ANN202
        user = _current_user()
        if not user:
            return jsonify({"error": "unauthorized"}), 401
        roles = list(user.get("roles") or [])
        return jsonify(
            {
                "subject": _subject(user),
                "canDecideKoreApprovals": DECIDER_ROLE in roles,
                "deciderRole": DECIDER_ROLE,
            }
        )

    @app.route("/api/approvals-inbox/koreapprovals/<path:sub>", methods=["GET", "POST"])
    def koreapprovals_proxy(sub: str):  # noqa: ANN202
        user = _current_user()
        if not user:
            return jsonify({"error": "unauthorized"}), 401
        subject = _subject(user)
        if not subject:
            return (
                jsonify({"error": "unauthorized", "detail": "session has no subject"}),
                401,
            )
        missing = [name for name in _REQUIRED_ENV if not cfg(name)]
        if missing:
            return _activation(missing)

        decision = _DECISION.match(sub) if request.method == "POST" else None
        item = _ITEM.match(sub) if request.method == "GET" else None
        if request.method == "GET" and sub == "pending":
            try:
                limit = max(1, min(int(request.args.get("limit", "100")), 200))
            except ValueError:
                limit = 100
            path = f"{_UPSTREAM_PREFIX}/queue?status=Pending&limit={limit}"
            body = b""
        elif item:
            path = f"{_UPSTREAM_PREFIX}/queue/{item.group(1).lower()}"
            body = b""
        elif decision:
            if DECIDER_ROLE not in (user.get("roles") or []):
                return (
                    jsonify({"error": "forbidden", "required_roles": [DECIDER_ROLE]}),
                    403,
                )
            payload = request.get_json(silent=True) or {}
            reason = payload.get("reason")
            if reason is not None and (
                not isinstance(reason, str) or len(reason) > 1000
            ):
                return jsonify({"error": "invalid_reason"}), 400
            # Only the reason is forwarded: the host would otherwise take actorName as the approver.
            path = f"{_UPSTREAM_PREFIX}/{decision.group(1).lower()}/{decision.group(2)}"
            body = json.dumps({"reason": reason}, separators=(",", ":")).encode()
        else:
            return jsonify({"error": "not_found"}), 404

        correlation = request.headers.get("X-Correlation-Id", "")
        if not _CORRELATION.match(correlation):
            correlation = str(uuid.uuid4())
        ts = str(int(time.time()))
        nonce = secrets.token_hex(16)
        actor = actor_assertion(user)
        headers = {
            "Authorization": "Bearer "
            + operator_token(
                cfg("KOREAPPROVALS_JWT_SECRET"),
                subject,
                cfg("KOREAPPROVALS_JWT_ISSUER", "korenet.cloud"),
                cfg("KOREAPPROVALS_JWT_AUDIENCE", "api.korenet.cloud"),
            ),
            "X-Kore-LICK-Signature": sign(
                cfg("KOREAPPROVALS_LICK_KEY"),
                request.method,
                path,
                ts,
                nonce,
                body,
                actor,
            ),
            "X-Kore-LICK-Timestamp": ts,
            "X-Kore-LICK-Nonce": nonce,
            "X-Kore-Actor": actor,
            "X-Correlation-Id": correlation,
            "Accept": "application/json",
        }
        if body:
            headers["Content-Type"] = "application/json"
            idem = request.headers.get("Idempotency-Key", "")
            if _IDEMPOTENCY.match(idem):
                headers["Idempotency-Key"] = idem
        try:
            upstream = client.request(
                request.method,
                cfg("KOREAPPROVALS_URL").rstrip("/") + path,
                data=body or None,
                headers=headers,
                timeout=15,
            )
        except requests.RequestException:
            if decision:
                log.warning(
                    "koreapprovals decision unreachable correlation=%s actor=%s approval=%s action=%s",
                    correlation,
                    subject,
                    decision.group(1),
                    decision.group(2),
                )
            return (
                jsonify(
                    {"error": "koreapprovals_unreachable", "correlationId": correlation}
                ),
                502,
            )
        if decision:
            log.info(
                "koreapprovals decision correlation=%s actor=%s approval=%s action=%s status=%s",
                correlation,
                subject,
                decision.group(1),
                decision.group(2),
                upstream.status_code,
            )
        content = upstream.content
        try:
            json.loads(content or b"null")
        except ValueError:
            content = json.dumps(
                {"error": "koreapprovals_error", "status": upstream.status_code}
            ).encode()
        if upstream.status_code >= 500 and not content.strip():
            content = json.dumps(
                {"error": "koreapprovals_error", "status": upstream.status_code}
            ).encode()
        resp = Response(
            content, status=upstream.status_code, mimetype="application/json"
        )
        resp.headers["X-Correlation-Id"] = correlation
        return resp


_BODY = r"""
<style>
.ai-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;margin-bottom:18px}
.ai-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px}
.ai-card b{display:block;font-size:22px}
.ai-sec{margin:22px 0 8px;font-weight:600}
.ai-t{width:100%;border-collapse:collapse;font-size:13px}
.ai-t th,.ai-t td{border-bottom:1px solid rgba(255,255,255,.08);padding:6px;text-align:left;vertical-align:top}
.ai-btn{background:#1f6feb;color:#fff;border:0;border-radius:4px;padding:4px 10px;cursor:pointer;margin:2px}
.ai-btn.danger{background:#a4262c}
.ai-btn[disabled]{background:#444;cursor:not-allowed}
.ai-err{color:#ff8080}.ai-ok{color:#7ee787}.ai-muted{opacity:.7;font-size:12px}
.ai-dep{overflow-wrap:anywhere;font-size:12px}
</style>
<div id="ai-banner"></div>
<div class="ai-sec">Sources</div>
<div class="ai-grid" id="ai-sources"></div>
<div class="ai-sec">Inbox <button class="ai-btn" id="ai-refresh">Refresh</button></div>
<table class="ai-t"><thead><tr><th>Source</th><th>Item</th><th>Requested by</th><th>Requirement</th><th>Detail</th><th></th></tr></thead><tbody id="ai-items"></tbody></table>
<p class="ai-muted">Decisions go to each system's own decision endpoint, which re-checks separation of duties, quorum and signatures. Fabric signatures use the key registered in the Workflow Fabric console from this browser.</p>
<script>
(function(){
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uid=()=>crypto.randomUUID();
let me={subject:'',canDecideKoreApprovals:false,deciderRole:''};
const pendingIdem={};
async function call(url,opts={}){
  const h={'X-Correlation-Id':uid()};
  if(opts.body!==undefined){h['Content-Type']='application/json';}
  if(opts.idem){h['Idempotency-Key']=opts.idem;}
  const r=await fetch(url,{method:opts.body!==undefined?'POST':'GET',headers:h,body:opts.body!==undefined?JSON.stringify(opts.body):undefined,credentials:'same-origin'});
  let j=null;try{j=await r.json();}catch(e){}
  if(!r.ok){const err=new Error((j&&(j.detail||j.error))||('HTTP '+r.status));err.status=r.status;err.body=j;throw err;}
  return j;
}
function banner(msg,ok){document.getElementById('ai-banner').innerHTML=msg?'<div class="ai-card '+(ok?'ai-ok':'ai-err')+'">'+esc(msg)+'</div>':'';}
function sourceState(e){
  if(!e){return {cls:'ai-ok',text:'connected'};}
  if(e.status===503&&e.body&&e.body.error==='activation_required'){return {cls:'ai-err',text:'activation_required: '+(e.body.detail||'')};}
  if(e.status===502){return {cls:'ai-err',text:'unreachable'+(e.body&&e.body.correlationId?' (correlation '+e.body.correlationId+')':'')};}
  return {cls:'ai-err',text:e.message};
}
function renderSources(states){
  document.getElementById('ai-sources').innerHTML=states.map(s=>'<div class="ai-card">'+esc(s.name)+'<b>'+(s.count===null?'–':esc(s.count))+'</b><div class="ai-dep '+s.state.cls+'">'+esc(s.state.text)+'</div></div>').join('');
}
function fabricRow(x){
  const self=me.subject&&x.initiatedBy&&x.initiatedBy.toLowerCase()===me.subject.toLowerCase();
  const why=self?'Separation of duties: you initiated this run':'';
  const main=x.kind==='Signing'
    ?'<button class="ai-btn" data-fsign="'+esc(x.id)+'" data-str="'+esc(x.signingString)+'"'+(self?' disabled title="'+esc(why)+'"':'')+'>Sign</button>'
    :'<button class="ai-btn" data-fapprove="'+esc(x.id)+'"'+(self?' disabled title="'+esc(why)+'"':'')+'>Approve</button>';
  return '<tr><td>Workflow Fabric<br><small>'+esc(x.kind)+' gate</small></td><td><code>'+esc(x.id)+'</code><br>'+esc(x.actionKey)+'</td><td>'+esc(x.initiatedBy)+'<br><small>'+esc(x.createdAt)+'</small></td><td>'+esc(x.approvals)+' / '+esc(x.requiredCount)+'<br><small>role '+esc(x.requiredRole)+'</small></td><td><small>'+esc(x.reason)+'</small><br><small>digest <code>'+esc(x.payloadDigest)+'</code></small></td><td>'+main+
    '<button class="ai-btn danger" data-freject="'+esc(x.id)+'">Reject</button>'+(why?'<br><small class="ai-muted">'+esc(why)+'</small>':'')+'</td></tr>';
}
function koreRow(x){
  const self=me.subject&&x.requestedBy&&x.requestedBy.toLowerCase()===me.subject.toLowerCase();
  const role=!me.canDecideKoreApprovals?'Requires role '+me.deciderRole:'';
  const why=role||(self?'Four-eyes: you requested this approval':'');
  const dis=t=>t?' disabled title="'+esc(t)+'"':'';
  const blockers=(x.blockers||[]).map(b=>'<div class="ai-err"><small>'+esc(b)+'</small></div>').join('');
  const detail=[x.requestMode,x.amount&&(x.amount+' '+(x.currency||'')),x.beneficiary&&('to '+x.beneficiary),x.destinationBic].filter(Boolean).map(esc).join(' · ');
  return '<tr><td>KoreApprovals<br><small>'+esc(x.policyKey)+'</small></td><td><code>'+esc(x.id)+'</code><br><small>'+esc(x.requestId)+'</small></td><td>'+esc(x.requestedBy)+'<br><small>'+esc(x.createdAt)+'</small></td><td>'+esc(x.status)+'<br><small>'+(x.expiresAt?'expires '+esc(x.expiresAt):'')+'</small></td><td><small>'+detail+'</small>'+blockers+'<br><small>'+esc(x.complianceSummary)+'</small></td><td>'+
    '<button class="ai-btn"'+dis(why)+' data-kapprove="'+esc(x.id)+'">Approve</button><button class="ai-btn danger"'+dis(role)+' data-kreject="'+esc(x.id)+'">Reject</button><button class="ai-btn" disabled title="KoreApprovals has no signing step">Sign</button>'+
    (why?'<br><small class="ai-muted">'+esc(why)+'</small>':'')+'</td></tr>';
}
async function refresh(){
  banner('');
  const [fab,kor]=await Promise.allSettled([call('/api/workflow-fabric/gates'),call('/api/approvals-inbox/koreapprovals/pending')]);
  const fItems=fab.status==='fulfilled'?(fab.value||[]):[];
  const kItems=kor.status==='fulfilled'?(kor.value||[]):[];
  renderSources([
    {name:'Workflow Fabric gates',count:fab.status==='fulfilled'?fItems.length:null,state:sourceState(fab.reason)},
    {name:'KoreApprovals pending',count:kor.status==='fulfilled'?kItems.length:null,state:sourceState(kor.reason)},
  ]);
  const rows=fItems.map(x=>({t:x.createdAt,h:fabricRow(x)})).concat(kItems.map(x=>({t:x.createdAt,h:koreRow(x)})));
  rows.sort((a,b)=>String(a.t).localeCompare(String(b.t)));
  document.getElementById('ai-items').innerHTML=rows.length?rows.map(r=>r.h).join(''):'<tr><td colspan="6">Nothing awaiting your decision from the connected sources.</td></tr>';
}
function idb(){return new Promise((res,rej)=>{const r=indexedDB.open('kwf-signer',1);r.onupgradeneeded=()=>r.result.createObjectStore('keys');r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error);});}
async function idbGet(k){const db=await idb();return new Promise((res,rej)=>{const q=db.transaction('keys').objectStore('keys').get(k);q.onsuccess=()=>res(q.result);q.onerror=()=>rej(q.error);});}
const b64=buf=>btoa(String.fromCharCode(...new Uint8Array(buf)));
function idemFor(k){pendingIdem[k]=pendingIdem[k]||uid();return pendingIdem[k];}
async function fabricDecide(id,approve,extra){
  const comment=prompt(approve?'Approval comment (optional)':'Rejection reason');
  if(comment===null)return;
  const k='f:'+id+':'+approve;
  await call('/api/workflow-fabric/gates/'+id+'/decision',{body:Object.assign({approve:approve,comment:comment},extra||{}),idem:idemFor(k)});
  delete pendingIdem[k];
  banner(approve?'Fabric decision recorded.':'Fabric gate rejected.',true);
}
async function koreDecide(id,action){
  const reason=prompt(action==='approve'?'Approval reason (optional)':'Rejection reason');
  if(reason===null)return;
  const k='k:'+id+':'+action;
  await call('/api/approvals-inbox/koreapprovals/'+id+'/'+action,{body:{reason:reason||null},idem:idemFor(k)});
  delete pendingIdem[k];
  banner(action==='approve'?'KoreApprovals approval recorded.':'KoreApprovals request rejected.',true);
}
document.addEventListener('click',e=>{
  const t=e.target.closest('[data-fapprove],[data-freject],[data-fsign],[data-kapprove],[data-kreject]');
  if(!t||t.disabled)return;e.preventDefault();
  (async()=>{
    const d=t.dataset;
    if(d.fapprove){await fabricDecide(d.fapprove,true);}
    else if(d.freject){await fabricDecide(d.freject,false);}
    else if(d.fsign){
      const rec=await idbGet('active');
      if(!rec){throw new Error('No signing key in this browser. Register one in the Workflow Fabric console; another admin must activate it.');}
      const sig=await crypto.subtle.sign({name:'ECDSA',hash:'SHA-256'},rec.privateKey,new TextEncoder().encode(d.str));
      await fabricDecide(d.fsign,true,{signerKeyId:rec.id,signature:b64(sig)});
    }
    else if(d.kapprove){await koreDecide(d.kapprove,'approve');}
    else if(d.kreject){await koreDecide(d.kreject,'reject');}
    await refresh();
  })().catch(err=>banner(err.message,false));
});
document.getElementById('ai-refresh').addEventListener('click',()=>refresh().catch(err=>banner(err.message,false)));
call('/api/approvals-inbox/me').then(m=>{me=m;}).catch(err=>banner(err.message,false)).finally(()=>refresh().catch(err=>banner(err.message,false)));
setInterval(()=>refresh().catch(()=>{}),20000);
})();
</script>
"""
