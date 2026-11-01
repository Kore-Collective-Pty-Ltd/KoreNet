"""Chat & Teams collaboration console (OMEGA777 §12).

Operator messages and alerts are submitted as Workflow Fabric governed runs of the
existing ``ops.notice.publish`` action (one independent approval, Idempotency-Key,
per-message correlation ID, hash-chained fabric audit record) through the existing
``/api/workflow-fabric`` proxy. This module adds no write path of its own.

Teams delivery uses the Microsoft Graph app registration contract of the existing
banking-portal Graph client (``services/banking-portal/graph_client.py``):
``AZURE_TENANT_ID`` / ``AZURE_CLIENT_ID`` / ``AZURE_CLIENT_SECRET`` plus
``TEAMS_TEAM_ID`` and ``TEAMS_<CHANNEL>_CHANNEL_ID`` from the ``teams-secrets``
secret. Here Graph is only read (channel metadata), never chat history. Direct
channel posts are governed runs of the fabric ``ops.teams.channel.post`` action
(one independent approval; the fabric posts to the channel's configured webhook).
The button is enabled only when the fabric reports that action registered and enabled.
"""

from __future__ import annotations

import os
import re
import threading
import time
import uuid
from typing import Callable, Dict, Mapping, Optional

import requests
from flask import Flask, g, jsonify, request, session

NAV = [("Operations", "Collaboration", "/collaboration")]

GRAPH_CREDENTIALS = ("AZURE_TENANT_ID", "AZURE_CLIENT_ID", "AZURE_CLIENT_SECRET")
TEAM_ENV = "TEAMS_TEAM_ID"
CHANNELS = {
    "ops": "TEAMS_OPS_CHANNEL_ID",
    "treasury": "TEAMS_TREASURY_CHANNEL_ID",
    "compliance": "TEAMS_COMPLIANCE_CHANNEL_ID",
    "bank-escalations": "TEAMS_BANK_ESCALATIONS_CHANNEL_ID",
}
NOTICE_ACTION = "ops.notice.publish"
TEAMS_POST_ACTION = "ops.teams.channel.post"
DIRECT_POST = {
    "action": TEAMS_POST_ACTION,
    "activation": "Workflow Fabric Fabric:Teams:Channels:<channel> webhook "
    "(Key Vault kwf-teams-<channel>-webhook); action must be registered and enabled",
}

_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
_GRAPH = "https://graph.microsoft.com/v1.0"
_LOGIN = "https://login.microsoftonline.com"


def _current_user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def missing_dependencies(env: Mapping[str, str]) -> list:
    return [k for k in GRAPH_CREDENTIALS + (TEAM_ENV,) if not env.get(k)]


class GraphReader:
    """Client-credentials Graph token, cached until 60s before expiry."""

    def __init__(self, env: Mapping[str, str], http) -> None:
        self._env = env
        self._http = http
        self._lock = threading.Lock()
        self._token = ""
        self._expires = 0.0

    def _get_token(self, correlation: str) -> str:
        with self._lock:
            if self._token and self._expires > time.time() + 60:
                return self._token
            resp = self._http.request(
                "POST",
                f"{_LOGIN}/{self._env['AZURE_TENANT_ID']}/oauth2/v2.0/token",
                data={
                    "client_id": self._env["AZURE_CLIENT_ID"],
                    "client_secret": self._env["AZURE_CLIENT_SECRET"],
                    "grant_type": "client_credentials",
                    "scope": "https://graph.microsoft.com/.default",
                },
                headers={"client-request-id": correlation},
                timeout=10,
            )
            if resp.status_code != 200:
                raise PermissionError(f"token endpoint returned {resp.status_code}")
            payload = resp.json()
            self._token = payload["access_token"]
            self._expires = time.time() + int(payload.get("expires_in", 3600))
            return self._token

    def channel(self, team_id: str, channel_id: str, correlation: str) -> dict:
        token = self._get_token(correlation)
        resp = self._http.request(
            "GET",
            f"{_GRAPH}/teams/{team_id}/channels/{channel_id}?$select=id,displayName,membershipType",
            headers={
                "Authorization": f"Bearer {token}",
                "client-request-id": correlation,
                "X-Correlation-Id": correlation,
            },
            timeout=15,
        )
        if resp.status_code == 200:
            body = resp.json()
            return {
                "state": "ready",
                "displayName": body.get("displayName"),
                "membershipType": body.get("membershipType"),
            }
        return {"state": "graph_error", "http": resp.status_code}


def register_collaboration(
    app: Flask,
    page: Callable[[str, str, str], str],
    env: Optional[Mapping[str, str]] = None,
    http=None,
) -> None:
    env = os.environ if env is None else env
    reader = GraphReader(env, http or requests.Session())

    @app.route("/collaboration")
    def collaboration_page():  # noqa: ANN202
        return page("Collaboration", "/collaboration", _BODY)

    @app.route("/api/collaboration/channels")
    def collaboration_channels():  # noqa: ANN202
        if not _current_user():
            return jsonify({"error": "unauthorized"}), 401
        correlation = request.headers.get("X-Correlation-Id", "")
        if not _CORRELATION.match(correlation):
            correlation = str(uuid.uuid4())
        base = {
            "correlationId": correlation,
            "noticeAction": NOTICE_ACTION,
            "directPost": DIRECT_POST,
        }
        missing = missing_dependencies(env)
        if missing:
            resp = jsonify(
                dict(
                    base,
                    error="activation_required",
                    detail="Microsoft Graph app credentials / Teams team not configured: "
                    + ", ".join(missing),
                    missing=missing,
                    channels={
                        k: {"env": v, "state": "unknown"} for k, v in CHANNELS.items()
                    },
                )
            )
            resp.status_code = 503
            resp.headers["X-Correlation-Id"] = correlation
            return resp
        channels: Dict[str, dict] = {}
        try:
            for key, var in CHANNELS.items():
                channel_id = env.get(var, "")
                if not channel_id:
                    channels[key] = {"env": var, "state": "activation_required"}
                    continue
                channels[key] = dict(
                    {"env": var},
                    **reader.channel(env[TEAM_ENV], channel_id, correlation),
                )
        except PermissionError as exc:
            resp = jsonify(dict(base, error="graph_auth_failed", detail=str(exc)))
            resp.status_code = 502
            resp.headers["X-Correlation-Id"] = correlation
            return resp
        except requests.RequestException:
            resp = jsonify(dict(base, error="graph_unreachable"))
            resp.status_code = 502
            resp.headers["X-Correlation-Id"] = correlation
            return resp
        resp = jsonify(dict(base, channels=channels))
        resp.headers["X-Correlation-Id"] = correlation
        return resp


def register(app: Flask, page: Callable[[str, str, str], str]) -> None:
    register_collaboration(app, page)


_BODY = r"""
<style>
.co-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-bottom:18px}
.co-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px}
.co-sec{margin:22px 0 8px;font-weight:600}
.co-t{width:100%;border-collapse:collapse;font-size:13px}
.co-t th,.co-t td{border-bottom:1px solid rgba(255,255,255,.08);padding:6px 8px;text-align:left;vertical-align:top}
.co-t code{font-size:11px}
.co-btn{padding:4px 10px;border-radius:4px;border:1px solid #4a90d9;background:transparent;color:inherit;cursor:pointer;margin-right:4px}
.co-btn[disabled]{opacity:.45;cursor:not-allowed}
.co-err{color:#ff8080}.co-ok{color:#7fd98a}
.co-small{font-size:12px;overflow-wrap:anywhere}
.co-form input,.co-form select,.co-form textarea{width:100%;margin:3px 0 8px;padding:6px;background:rgba(0,0,0,.25);color:inherit;border:1px solid rgba(255,255,255,.15);border-radius:4px}
</style>
<div id="co-banner"></div>

<div class="co-sec">Teams channels (Microsoft Graph)</div>
<div class="co-small" id="co-graph-msg"></div>
<div class="co-grid" id="co-channels"></div>

<div class="co-sec">Post an operator message or alert</div>
<div class="co-card co-form">
  <label>Target Teams channel (recorded in the run reason)</label><select id="co-channel"></select>
  <label>Severity</label><select id="co-severity"><option>info</option><option>warning</option><option>critical</option></select>
  <label>Title *</label><input id="co-title" maxlength="200">
  <label>Message *</label><textarea id="co-body" maxlength="4000" rows="5"></textarea>
  <label>Reason (recorded in audit)</label><input id="co-reason" maxlength="900">
  <button class="co-btn" id="co-submit">Submit as governed notice (ops.notice.publish)</button>
  <button class="co-btn" id="co-direct" disabled>Post to Teams channel (ops.teams.channel.post)</button>
  <div class="co-small" id="co-direct-reason"></div>
  <div id="co-submit-msg"></div>
</div>

<div class="co-sec">Recent notices (Workflow Fabric runs)</div>
<table class="co-t"><thead><tr><th>Run</th><th>Action</th><th>Status</th><th>Initiator</th><th>Reason</th><th>Correlation</th><th>Created</th></tr></thead><tbody id="co-runs"></tbody></table>

<div class="co-sec">Audit records</div>
<table class="co-t"><thead><tr><th>#</th><th>Event</th><th>Actor</th><th>Correlation</th><th>When</th><th>Hash</th></tr></thead><tbody id="co-audit"></tbody></table>

<script>
(function(){
const FABRIC='/api/workflow-fabric/';
const ACTION='ops.notice.publish';
const POST_ACTION='ops.teams.channel.post';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uid=()=>crypto.randomUUID();
async function call(url,opts={}){
  const h={'X-Correlation-Id':opts.corr||uid()};
  if(opts.body!==undefined){h['Content-Type']='application/json';}
  if(opts.idem){h['Idempotency-Key']=opts.idem;}
  const r=await fetch(url,{method:opts.body!==undefined?'POST':'GET',headers:h,body:opts.body!==undefined?JSON.stringify(opts.body):undefined,credentials:'same-origin'});
  let j=null;try{j=await r.json();}catch(e){}
  if(!r.ok){const e=new Error((j&&(j.detail||j.error))||('HTTP '+r.status));e.body=j;throw e;}
  return j;
}
function banner(msg,ok){document.getElementById('co-banner').innerHTML=msg?'<div class="co-card '+(ok?'co-ok':'co-err')+'">'+esc(msg)+'</div>':'';}
function renderChannels(j){
  const chs=(j&&j.channels)||{};
  document.getElementById('co-channel').innerHTML=Object.keys(chs).map(k=>'<option value="'+esc(k)+'">'+esc(k)+'</option>').join('');
  document.getElementById('co-channels').innerHTML=Object.entries(chs).map(([k,v])=>{const ok=v.state==='ready';
    return '<div class="co-card"><b>'+esc(k)+'</b>'+(v.displayName?' · '+esc(v.displayName):'')+'<div class="co-small '+(ok?'co-ok':'co-err')+'">'+esc(v.state)+(v.http?' (HTTP '+esc(v.http)+')':'')+'</div><div class="co-small"><code>'+esc(v.env)+'</code></div></div>';}).join('');
  if(j&&j.directPost){directActivation=j.directPost.activation;}
}
let directActivation='';
async function loadDirectPost(){
  const btn=document.getElementById('co-direct'),why=document.getElementById('co-direct-reason');
  try{
    const a=(await call(FABRIC+'actions')).find(x=>x.key===POST_ACTION);
    const ok=!!(a&&a.registered&&a.enabled);
    btn.disabled=!ok;
    why.textContent=ok?'Posts after one independent approval. Activation: '+directActivation:'Disabled: '+POST_ACTION+(a?(a.registered?' is disabled in the action registry':' is not registered in this fabric build'):' is not available in Workflow Fabric')+'.';
  }catch(e){btn.disabled=true;why.textContent='Disabled: Workflow Fabric unavailable ('+e.message+').';}
}
async function loadChannels(){
  const msg=document.getElementById('co-graph-msg');
  try{const j=await call('/api/collaboration/channels');renderChannels(j);msg.innerHTML='<span class="co-ok">Graph reachable · correlation <code>'+esc(j.correlationId)+'</code></span>';}
  catch(e){renderChannels(e.body);msg.innerHTML='<span class="co-err">'+esc(e.message)+'</span>';}
}
async function loadRuns(){
  const rs=(await call(FABRIC+'runs?take=200')).filter(r=>r.actionKey===ACTION||r.actionKey===POST_ACTION);
  document.getElementById('co-runs').innerHTML=rs.length?rs.map(r=>'<tr><td><code>'+esc(r.id.slice(0,8))+'</code></td><td>'+esc(r.actionKey)+'</td><td>'+esc(r.status)+'</td><td>'+esc(r.initiatedBy)+'</td><td class="co-small">'+esc(r.reason)+'</td><td><code>'+esc(r.correlationId)+'</code></td><td>'+esc(r.createdAt)+'</td></tr>').join(''):'<tr><td colspan="7">No notices yet.</td></tr>';
}
async function loadAudit(){
  const es=(await call(FABRIC+'audit?take=500')).filter(e=>e.eventType.startsWith('ops.notice.')||e.eventType.startsWith('ops.teams.'));
  document.getElementById('co-audit').innerHTML=es.length?es.map(e=>'<tr><td>'+esc(e.sequence)+'</td><td>'+esc(e.eventType)+'</td><td>'+esc(e.actor)+'</td><td><code>'+esc(e.correlationId)+'</code></td><td>'+esc(e.occurredAt)+'</td><td><code>'+esc(e.hash.slice(0,16))+'</code></td></tr>').join(''):'<tr><td colspan="6">No notice audit records.</td></tr>';
}
async function refresh(){try{await Promise.all([loadRuns(),loadAudit()]);}catch(e){banner('Workflow Fabric: '+e.message,false);}}
let pending=null;
async function submit(action){
  const out=document.getElementById('co-submit-msg');
  const title=document.getElementById('co-title').value.trim(),body=document.getElementById('co-body').value.trim();
  if(!title||!body){out.innerHTML='<span class="co-err">Title and message are required.</span>';return;}
  const channel=document.getElementById('co-channel').value;
  const reason=('teams-channel:'+channel+' '+document.getElementById('co-reason').value).trim();
  const parameters={title:title,body:body,severity:document.getElementById('co-severity').value};
  if(action===POST_ACTION){parameters.channel=channel;}
  const req={actionKey:action,parameters:parameters,reason:reason};
  const sig=JSON.stringify(req);
  if(!pending||pending.sig!==sig){pending={sig:sig,idem:uid(),corr:uid()};}
  try{
    const r=await call(FABRIC+'runs',{body:req,idem:pending.idem,corr:pending.corr});
    out.innerHTML='<span class="co-ok">Run '+esc(r.id)+' · '+esc(r.status)+' · correlation <code>'+esc(pending.corr)+'</code> · awaiting independent approval in Workflow Fabric</span>';
    pending=null;await refresh();
  }catch(e){out.innerHTML='<span class="co-err">'+esc(e.message)+' · correlation <code>'+esc(pending.corr)+'</code></span>';}
}
document.getElementById('co-submit').addEventListener('click',()=>submit(ACTION));
document.getElementById('co-direct').addEventListener('click',()=>submit(POST_ACTION));
loadChannels().then(loadDirectPost);refresh();setInterval(refresh,15000);
})();
</script>
"""
