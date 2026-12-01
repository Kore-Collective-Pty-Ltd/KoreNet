"""CRM desk console: read views over the crm-portal API (crm.korenet.cloud).

Reads go through a same-origin, GET-only proxy that requires a portal session,
allow-lists the crm-portal paths and query parameters it may call, authenticates
with the crm-portal service key (``X-KoreNet-Service-Key``), LICK-signs the
request and asserts the operator in ``X-Kore-Actor``. Bank account identifiers
are masked before they reach the browser.

This module has no write path. CRM changes are offered only as Workflow Fabric
governed runs (``POST /api/workflow-fabric/runs`` with an Idempotency-Key); an
action whose fabric registration is missing or disabled is shown disabled.
Payroll, payments, beneficiaries and bank-account writes are out of scope.
"""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import time
import uuid
from typing import Callable, Dict, List, Optional
from urllib.parse import urlencode

import requests
from flask import Flask, Response, g, jsonify, request, session
from workflow_fabric import actor_assertion, sign

NAV = [("Business", "CRM Desk", "/crm-desk")]

log = logging.getLogger("command-dashboard.crm-desk")

_ID = r"[A-Za-z0-9][A-Za-z0-9_\-]{0,63}"
_ALLOWED = re.compile(
    rf"^(accounts|contacts|contacts/{_ID}|pipelines/stages|pipelines/deals"
    rf"|cases|cases/config|cases/{_ID}|incidents|desks|desks/summary)$"
)
_QUERY_KEYS = frozenset(
    {
        "q",
        "status",
        "type",
        "page",
        "page_size",
        "desk",
        "priority",
        "assignee",
        "overdue",
        "kind",
        "stage_id",
        "owner",
        "pipeline",
        "currency",
        "account_type",
    }
)
_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
_MASKED_FIELDS = ("account_number", "iban", "routing_number")

# CRM writes the console can offer once Workflow Fabric registers a governed
# action with the matching key. Each maps to an existing, non-financial
# crm-portal endpoint; nothing here calls the CRM directly.
WRITE_ACTIONS: List[Dict[str, str]] = [
    {
        "key": "crm.ticket.create",
        "label": "Open ticket",
        "entity": "tickets",
        "crmEndpoint": "POST /api/cases",
    },
    {
        "key": "crm.ticket.comment",
        "label": "Comment on ticket",
        "entity": "tickets",
        "crmEndpoint": "POST /api/cases/{id}/comment",
    },
    {
        "key": "crm.ticket.assign",
        "label": "Assign ticket",
        "entity": "tickets",
        "crmEndpoint": "POST /api/cases/{id}/assign",
    },
    {
        "key": "crm.ticket.status",
        "label": "Change ticket status",
        "entity": "tickets",
        "crmEndpoint": "POST /api/cases/{id}/status",
    },
    {
        "key": "crm.ticket.escalate",
        "label": "Escalate ticket",
        "entity": "tickets",
        "crmEndpoint": "POST /api/cases/{id}/escalate",
    },
    {
        "key": "crm.ticket.close",
        "label": "Close ticket",
        "entity": "tickets",
        "crmEndpoint": "POST /api/cases/{id}/close",
    },
    {
        "key": "crm.contact.create",
        "label": "Create contact",
        "entity": "contacts",
        "crmEndpoint": "POST /api/contacts",
    },
    {
        "key": "crm.contact.update",
        "label": "Update contact",
        "entity": "contacts",
        "crmEndpoint": "PATCH /api/contacts/{id}",
    },
    {
        "key": "crm.deal.stage.update",
        "label": "Move deal to stage",
        "entity": "pipeline",
        "crmEndpoint": "PATCH /api/pipelines/deals/{id}",
    },
]


def _current_user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def _mask(value):
    if not isinstance(value, str) or not value:
        return value
    tail = value[-4:] if len(value) > 4 else ""
    return "\u2022\u2022\u2022\u2022" + tail


def mask_accounts(payload):
    if not isinstance(payload, dict):
        return payload
    for key in ("data", "accounts"):
        rows = payload.get(key)
        if isinstance(rows, list):
            for row in rows:
                if isinstance(row, dict):
                    for field in _MASKED_FIELDS:
                        if field in row:
                            row[field] = _mask(row[field])
    return payload


def _filtered_query() -> str:
    pairs = []
    for k in sorted(request.args.keys()):
        if k not in _QUERY_KEYS:
            continue
        v = request.args.get(k, "")
        if v and len(v) <= 128:
            pairs.append((k, v))
    return urlencode(pairs)


def register(
    app: Flask,
    page: Callable[[str, str, str], str],
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    lick_key: Optional[str] = None,
    http: Optional[requests.Session] = None,
) -> None:
    base = (base_url if base_url is not None else os.getenv("CRM_BASE_URL", "")).rstrip(
        "/"
    )
    key = api_key if api_key is not None else os.getenv("CRM_API_KEY", "")
    lick = (
        lick_key
        if lick_key is not None
        else (os.getenv("CRM_LICK_KEY") or os.getenv("UNIVERSAL_LICK_HMAC_KEY", ""))
    )
    client = http or requests.Session()

    def missing() -> List[str]:
        out = []
        if not base:
            out.append("CRM_BASE_URL")
        if not key:
            out.append("CRM_API_KEY")
        if not lick:
            out.append("CRM_LICK_KEY (or UNIVERSAL_LICK_HMAC_KEY)")
        return out

    def activation_required():
        need = missing()
        return (
            jsonify(
                {
                    "error": "activation_required",
                    "missing": need,
                    "detail": " and ".join(need) + " must be configured",
                }
            ),
            503,
        )

    def correlation_id() -> str:
        c = request.headers.get("X-Correlation-Id", "")
        return c if _CORRELATION.match(c) else str(uuid.uuid4())

    def signed_headers(user: dict, path: str, correlation: str) -> dict:
        ts = str(int(time.time()))
        nonce = secrets.token_hex(16)
        actor = actor_assertion(user)
        return {
            "X-KoreNet-Service-Key": key,
            "X-Kore-LICK-Signature": sign(lick, "GET", path, ts, nonce, b"", actor),
            "X-Kore-LICK-Timestamp": ts,
            "X-Kore-LICK-Nonce": nonce,
            "X-Kore-Actor": actor,
            "X-Correlation-Id": correlation,
            "Accept": "application/json",
        }

    @app.route("/crm-desk")
    def crm_desk_page():  # noqa: ANN202
        return page(
            "CRM Desk",
            "/crm-desk",
            _BODY.replace("__WRITE_ACTIONS__", json.dumps(WRITE_ACTIONS)),
        )

    @app.route("/api/crm-desk/status", methods=["GET"])
    def crm_desk_status():  # noqa: ANN202
        user = _current_user()
        if not user:
            return jsonify({"error": "unauthorized"}), 401
        deps = {
            "CRM_BASE_URL": "configured" if base else "missing",
            "CRM_API_KEY": "configured" if key else "missing",
            "CRM_LICK_KEY": "configured" if lick else "missing",
        }
        correlation = correlation_id()
        if base:
            try:
                r = client.request(
                    "GET",
                    base + "/health",
                    headers={"X-Correlation-Id": correlation},
                    timeout=5,
                    allow_redirects=False,
                )
                deps["crm-portal /health"] = (
                    "ready" if r.status_code == 200 else f"HTTP {r.status_code}"
                )
            except requests.RequestException:
                deps["crm-portal /health"] = "unreachable"
        resp = jsonify(
            {
                "dependencies": deps,
                "missing": missing(),
                "writeActions": WRITE_ACTIONS,
                "correlationId": correlation,
            }
        )
        resp.headers["X-Correlation-Id"] = correlation
        return resp

    @app.route("/api/crm-desk/<path:sub>", methods=["GET"])
    def crm_desk_proxy(sub: str):  # noqa: ANN202
        user = _current_user()
        if not user:
            return jsonify({"error": "unauthorized"}), 401
        if missing():
            return activation_required()
        if not _ALLOWED.match(sub):
            return jsonify({"error": "not_found"}), 404
        if not (user.get("email") or user.get("sub")):
            return (
                jsonify({"error": "unauthorized", "detail": "session has no subject"}),
                401,
            )
        correlation = correlation_id()
        query = _filtered_query()
        path = f"/api/{sub}" + (f"?{query}" if query else "")
        try:
            upstream = client.request(
                "GET",
                base + path,
                headers=signed_headers(user, path, correlation),
                timeout=15,
                allow_redirects=False,
            )
        except requests.RequestException:
            log.warning(
                "crm-desk upstream unreachable path=%s correlationId=%s",
                sub,
                correlation,
            )
            return (
                jsonify({"error": "crm_unreachable", "correlationId": correlation}),
                502,
            )
        try:
            payload = json.loads(upstream.content or b"null")
        except ValueError:
            payload = None
        if payload is None or 300 <= upstream.status_code < 400:
            log.warning(
                "crm-desk invalid upstream response path=%s status=%s correlationId=%s",
                sub,
                upstream.status_code,
                correlation,
            )
            return (
                jsonify(
                    {
                        "error": "crm_invalid_response",
                        "status": upstream.status_code,
                        "correlationId": correlation,
                    }
                ),
                502,
            )
        if sub == "accounts":
            payload = mask_accounts(payload)
        log.info(
            "crm-desk read path=%s status=%s actor=%s correlationId=%s",
            sub,
            upstream.status_code,
            user.get("email") or user.get("sub"),
            correlation,
        )
        resp = Response(
            json.dumps(payload),
            status=upstream.status_code,
            mimetype="application/json",
        )
        resp.headers["X-Correlation-Id"] = correlation
        return resp


_BODY = r"""
<style>
.crm-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:18px}
.crm-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px}
.crm-card b{display:block;font-size:22px}
.crm-sec{margin:22px 0 8px;font-weight:600}
.crm-t{width:100%;border-collapse:collapse;font-size:13px}
.crm-t th,.crm-t td{border-bottom:1px solid rgba(255,255,255,.08);padding:6px;text-align:left;vertical-align:top}
.crm-btn{background:#1a3a6a;color:#fff;border:0;border-radius:4px;padding:4px 10px;margin:2px;cursor:pointer}
.crm-btn[disabled]{opacity:.45;cursor:not-allowed}
.crm-err{color:#ff8080}.crm-ok{color:#7fd88f}.crm-muted{opacity:.7;font-size:12px}
.crm-dep{overflow-wrap:anywhere;font-size:12px}
.crm-tabs button.active{background:#2e5c9a}
.crm-form input,.crm-form select,.crm-form textarea{width:100%;margin:3px 0 8px;padding:6px;background:rgba(0,0,0,.25);color:inherit;border:1px solid rgba(255,255,255,.15);border-radius:4px}
.crm-filters input,.crm-filters select{padding:5px;margin-right:6px;background:rgba(0,0,0,.25);color:inherit;border:1px solid rgba(255,255,255,.15);border-radius:4px}
#crm-detail pre{white-space:pre-wrap;font-size:11px;max-height:320px;overflow:auto}
</style>
<div id="crm-banner"></div>
<div class="crm-sec">Activation dependencies</div>
<div class="crm-grid" id="crm-deps"></div>

<div class="crm-tabs">
  <button class="crm-btn active" data-tab="tickets">Tickets</button>
  <button class="crm-btn" data-tab="contacts">Contacts</button>
  <button class="crm-btn" data-tab="accounts">Accounts</button>
  <button class="crm-btn" data-tab="pipeline">Pipeline</button>
</div>

<div data-pane="tickets">
  <div class="crm-sec">Desks</div>
  <div class="crm-grid" id="crm-desks"></div>
  <div class="crm-filters">
    <input id="crm-t-q" placeholder="Search reference / subject">
    <select id="crm-t-status"><option value="">Any status</option><option>OPEN</option><option>IN_PROGRESS</option><option>ON_HOLD</option><option>RESOLVED</option><option>CLOSED</option><option>CANCELLED</option></select>
    <select id="crm-t-desk"><option value="">Any desk</option></select>
    <button class="crm-btn" data-load="tickets">Search</button>
  </div>
  <table class="crm-t"><thead><tr><th>Reference</th><th>Kind</th><th>Subject</th><th>Desk</th><th>Priority</th><th>Status</th><th>Assignee</th><th>SLA due</th></tr></thead><tbody id="crm-tickets"></tbody></table>
  <div class="crm-muted" id="crm-tickets-page"></div>
  <div id="crm-detail" class="crm-card" style="display:none;margin-top:10px"></div>
</div>

<div data-pane="contacts" style="display:none">
  <div class="crm-filters" style="margin-top:12px">
    <input id="crm-c-q" placeholder="Search name / email / company">
    <button class="crm-btn" data-load="contacts">Search</button>
  </div>
  <table class="crm-t"><thead><tr><th>Name</th><th>Email</th><th>Phone</th><th>Company</th><th>Type</th><th>Status</th></tr></thead><tbody id="crm-contacts"></tbody></table>
  <div class="crm-muted" id="crm-contacts-page"></div>
</div>

<div data-pane="accounts" style="display:none">
  <div class="crm-filters" style="margin-top:12px">
    <input id="crm-a-q" placeholder="Search bank / beneficiary / BIC">
    <button class="crm-btn" data-load="accounts">Search</button>
    <span class="crm-muted">Read-only. Account numbers and IBANs are masked.</span>
  </div>
  <table class="crm-t"><thead><tr><th>Beneficiary</th><th>Bank</th><th>BIC</th><th>Type</th><th>Currency</th><th>Account</th><th>IBAN</th><th>Primary</th></tr></thead><tbody id="crm-accounts"></tbody></table>
  <div class="crm-muted" id="crm-accounts-page"></div>
</div>

<div data-pane="pipeline" style="display:none">
  <div class="crm-sec">Stages</div>
  <div class="crm-grid" id="crm-stages"></div>
  <table class="crm-t"><thead><tr><th>Deal</th><th>Stage</th><th>Status</th><th>Owner</th><th>Expected close</th></tr></thead><tbody id="crm-deals"></tbody></table>
  <div class="crm-muted" id="crm-deals-page"></div>
</div>

<div class="crm-sec">Governed CRM actions (Workflow Fabric)</div>
<div class="crm-muted">Changes are submitted as Workflow Fabric runs and execute only after the fabric's approval gates. Track them in <a href="/workflow-fabric">Workflow Fabric</a>.</div>
<table class="crm-t"><thead><tr><th>Action</th><th>Fabric key</th><th>CRM endpoint</th><th>State</th><th></th></tr></thead><tbody id="crm-actions"></tbody></table>
<div class="crm-card crm-form" id="crm-action-form" style="display:none;margin-top:10px"></div>

<script>
(function(){
const API='/api/crm-desk/';
const WRITE_ACTIONS=__WRITE_ACTIONS__;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uid=()=>crypto.randomUUID();
const pages={tickets:1,contacts:1,accounts:1,deals:1};
let fabricActions={};
async function call(url,opts={}){
  const h={'X-Correlation-Id':uid()};
  if(opts.body!==undefined){h['Content-Type']='application/json';}
  if(opts.idem){h['Idempotency-Key']=opts.idem;}
  const r=await fetch(url,{method:opts.body!==undefined?'POST':'GET',headers:h,body:opts.body!==undefined?JSON.stringify(opts.body):undefined,credentials:'same-origin'});
  let j=null;try{j=await r.json();}catch(e){}
  if(!r.ok){throw new Error((j&&(j.detail||j.error))||('HTTP '+r.status));}
  return j;
}
function banner(msg,ok){document.getElementById('crm-banner').innerHTML=msg?'<div class="crm-card '+(ok?'crm-ok':'crm-err')+'">'+esc(msg)+'</div>':'';}
async function guarded(fn){try{await fn();}catch(e){banner(e.message,false);}}
function qs(o){return Object.entries(o).filter(([,v])=>v!==''&&v!=null).map(([k,v])=>encodeURIComponent(k)+'='+encodeURIComponent(v)).join('&');}
function rows(j,k){return (j&&(j[k]||j.data))||[];}
function pager(id,j,name){const total=j&&j.total;const p=pages[name];document.getElementById(id).innerHTML=(total!=null?esc(total)+' total · ':'')+'page '+esc(p)+' <button class="crm-btn" data-page="'+name+'" data-dir="-1"'+(p<=1?' disabled':'')+'>Prev</button><button class="crm-btn" data-page="'+name+'" data-dir="1">Next</button>';}
function empty(cols,msg){return '<tr><td colspan="'+cols+'">'+esc(msg)+'</td></tr>';}
async function loadStatus(){
  const s=await call(API+'status');
  document.getElementById('crm-deps').innerHTML=Object.entries(s.dependencies||{}).map(([k,v])=>{const ok=v==='ready'||v==='configured';return '<div class="crm-card">'+esc(k)+'<div class="crm-dep '+(ok?'crm-ok':'crm-err')+'">'+esc(v)+'</div></div>';}).join('');
  if((s.missing||[]).length){banner('activation_required: '+s.missing.join(', ')+' must be configured',false);}
  return s;
}
async function loadDesks(){
  const j=await call(API+'desks/summary');
  const desks=(j&&j.desks)||{};
  document.getElementById('crm-desks').innerHTML=Object.entries(desks).map(([k,d])=>'<div class="crm-card">'+esc(d.label||k)+'<b>'+esc(d.open)+'</b><span class="crm-muted">open · '+esc(d.in_progress)+' in progress · <span class="crm-err">'+esc(d.overdue)+' overdue</span></span></div>').join('');
  const sel=document.getElementById('crm-t-desk');
  if(sel.options.length<=1){sel.innerHTML+=Object.entries(desks).map(([k,d])=>'<option value="'+esc(k)+'">'+esc(d.label||k)+'</option>').join('');}
}
async function loadTickets(){
  const j=await call(API+'cases?'+qs({q:document.getElementById('crm-t-q').value,status:document.getElementById('crm-t-status').value,desk:document.getElementById('crm-t-desk').value,page:pages.tickets,page_size:50}));
  const rs=rows(j,'cases');
  document.getElementById('crm-tickets').innerHTML=rs.length?rs.map(c=>'<tr><td><a href="#" data-case="'+esc(c.reference||c.id)+'"><code>'+esc(c.reference||c.id)+'</code></a></td><td>'+esc(c.kind)+'</td><td>'+esc(c.subject)+'</td><td>'+esc(c.desk)+'</td><td>'+esc(c.priority)+'</td><td>'+esc(c.status)+'</td><td>'+esc(c.assignee_email)+'</td><td>'+esc(c.sla_due_at)+'</td></tr>').join(''):empty(8,'No tickets match.');
  pager('crm-tickets-page',j,'tickets');
}
async function loadContacts(){
  const j=await call(API+'contacts?'+qs({q:document.getElementById('crm-c-q').value,page:pages.contacts,page_size:50}));
  const rs=rows(j,'contacts');
  document.getElementById('crm-contacts').innerHTML=rs.length?rs.map(c=>'<tr><td>'+esc(c.name)+'</td><td>'+esc(c.email)+'</td><td>'+esc(c.phone)+'</td><td>'+esc(c.company)+'</td><td>'+esc(c.contact_type)+'</td><td>'+esc(c.status)+'</td></tr>').join(''):empty(6,'No contacts match.');
  pager('crm-contacts-page',j,'contacts');
}
async function loadAccounts(){
  const j=await call(API+'accounts?'+qs({q:document.getElementById('crm-a-q').value,page:pages.accounts,page_size:50}));
  const rs=rows(j,'accounts');
  document.getElementById('crm-accounts').innerHTML=rs.length?rs.map(a=>'<tr><td>'+esc(a.beneficiary_name)+'</td><td>'+esc(a.bank_name)+'</td><td>'+esc(a.swift_bic||a.bic)+'</td><td>'+esc(a.account_type)+'</td><td>'+esc(a.currency)+'</td><td><code>'+esc(a.account_number)+'</code></td><td><code>'+esc(a.iban)+'</code></td><td>'+(a.is_primary?'yes':'')+'</td></tr>').join(''):empty(8,'No accounts match.');
  pager('crm-accounts-page',j,'accounts');
}
async function loadPipeline(){
  const [st,dj]=await Promise.all([call(API+'pipelines/stages'),call(API+'pipelines/deals?'+qs({page:pages.deals,page_size:50}))]);
  const stages=rows(st,'stages');const deals=rows(dj,'deals');
  const names={};stages.forEach(s=>{names[s.id]=s.name||s.stage_name;});
  const count={};deals.forEach(d=>{count[d.stage_id]=(count[d.stage_id]||0)+1;});
  document.getElementById('crm-stages').innerHTML=stages.length?stages.map(s=>'<div class="crm-card">'+esc(s.name||s.stage_name)+'<b>'+esc(count[s.id]||0)+'</b><span class="crm-muted">deals on this page</span></div>').join(''):'<div class="crm-card">No stages defined.</div>';
  document.getElementById('crm-deals').innerHTML=deals.length?deals.map(d=>'<tr><td>'+esc(d.title||d.name)+'</td><td>'+esc(d.stage_name||names[d.stage_id]||d.stage_id)+'</td><td>'+esc(d.status)+'</td><td>'+esc(d.owner_name||d.owner_email||d.owner_m365_id)+'</td><td>'+esc(d.expected_close)+'</td></tr>').join(''):empty(5,'No deals.');
  pager('crm-deals-page',dj,'deals');
}
const loaders={tickets:async()=>{await Promise.all([loadDesks(),loadTickets()]);},contacts:loadContacts,accounts:loadAccounts,pipeline:loadPipeline,deals:loadPipeline};
async function loadFabric(){
  let reason=null;
  try{const as=await call('/api/workflow-fabric/actions');fabricActions={};(as||[]).forEach(a=>{fabricActions[a.key]=a;});}
  catch(e){reason='Workflow Fabric unavailable: '+e.message;}
  document.getElementById('crm-actions').innerHTML=WRITE_ACTIONS.map(w=>{
    const a=fabricActions[w.key];
    let why=reason;
    if(!why&&!a){why='No Workflow Fabric governed action "'+w.key+'" is registered; this console does not write to the CRM directly.';}
    else if(!why&&!a.registered){why='Fabric action "'+w.key+'" has no handler deployed.';}
    else if(!why&&!a.enabled){why='Fabric action "'+w.key+'" is disabled in Workflow Fabric.';}
    return '<tr><td>'+esc(w.label)+'</td><td><code>'+esc(w.key)+'</code></td><td><code>'+esc(w.crmEndpoint)+'</code></td><td class="'+(why?'crm-err':'crm-ok')+'">'+esc(why||'available')+'</td><td><button class="crm-btn" data-action="'+esc(w.key)+'"'+(why?' disabled':'')+'>Submit run</button></td></tr>';
  }).join('');
}
let pendingIdem=null;
function openForm(k){
  const a=fabricActions[k];if(!a)return;
  const ps=(a.descriptor&&a.descriptor.parameters)||[];
  pendingIdem=null;
  const el=document.getElementById('crm-action-form');el.style.display='block';
  el.innerHTML='<b>'+esc(a.displayName||k)+'</b> <code>'+esc(k)+'</code>'+ps.map(p=>'<label>'+esc(p.name)+(p.required?' *':'')+' <small>'+esc(p.description)+'</small></label>'+(p.maxLength>300?'<textarea data-p="'+esc(p.name)+'" data-t="'+esc(p.type)+'"></textarea>':'<input data-p="'+esc(p.name)+'" data-t="'+esc(p.type)+'">')).join('')+
    '<input id="crm-run-reason" placeholder="Reason (recorded in audit)"><button class="crm-btn" data-submit="'+esc(k)+'">Submit governed run</button> <span id="crm-run-msg"></span>';
}
async function submitRun(k){
  const params={};
  document.querySelectorAll('#crm-action-form [data-p]').forEach(i=>{if(i.value!==''){params[i.dataset.p]=i.dataset.t==='number'?Number(i.value):(i.dataset.t==='boolean'?i.value==='true':i.value);}});
  pendingIdem=pendingIdem||uid();
  const r=await call('/api/workflow-fabric/runs',{body:{actionKey:k,parameters:params,reason:document.getElementById('crm-run-reason').value||null},idem:pendingIdem});
  pendingIdem=null;
  document.getElementById('crm-run-msg').innerHTML='<span class="crm-ok">Run '+esc(r.id)+' · '+esc(r.status)+'</span> <a href="/workflow-fabric">track</a>';
}
let tab='tickets';
document.addEventListener('click',e=>{
  const t=e.target.closest('[data-tab],[data-load],[data-page],[data-case],[data-action],[data-submit]');if(!t)return;e.preventDefault();
  const d=t.dataset;
  guarded(async()=>{
    if(d.tab){tab=d.tab;document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('active',b.dataset.tab===tab));document.querySelectorAll('[data-pane]').forEach(p=>{p.style.display=p.dataset.pane===tab?'':'none';});banner('');await loaders[tab]();}
    else if(d.load){pages[d.load]=1;await loaders[d.load]();}
    else if(d.page){pages[d.page]=Math.max(1,pages[d.page]+Number(d.dir));await loaders[d.page]();}
    else if(d.case){const x=await call(API+'cases/'+encodeURIComponent(d.case));const el=document.getElementById('crm-detail');el.style.display='block';el.innerHTML='<b>'+esc(x.reference||x.id)+'</b> · '+esc(x.status)+' · '+esc(x.subject)+'<pre>'+esc(JSON.stringify({description:x.description,desk:x.desk,priority:x.priority,assignee:x.assignee_email,correlation:x.correlation_id,events:x.events},null,2))+'</pre>';}
    else if(d.action){openForm(d.action);}
    else if(d.submit){await submitRun(d.submit);}
  });
});
guarded(async()=>{const s=await loadStatus();await loadFabric();if(!(s.missing||[]).length){await loaders[tab]();}});
})();
</script>
"""
