"""Omega Command desk: end-state operations console.

Functional desk — GET and POST. The browser calls the same-origin proxy at
``/api/omega-command/<source>/<path>``; this layer requires a portal session,
allow-lists upstream paths per method, LICK-signs every call with the operator
identity in ``X-Kore-Actor``, forwards ``X-Operator-Id``/``X-Operator-Permissions``
for the portal's operator-context write surface, and tags each call with an
``X-Correlation-Id``. Every POST is human-actioned from the desk UI.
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

NAV = [("Command", "Omega Command", "/omega-command")]

LICK_KEY_ENV = "OMEGA_COMMAND_DESK_LICK_KEY"

# Permissions forwarded for the portal's operator-context writes: verify covers
# evidence verification, audit covers MQSGA submissions.
_OPERATOR_PERMISSIONS = "verify,audit"

SOURCES: Dict[str, dict] = {
    "omega-portal": {
        "url_env": "OMEGA_PORTAL_URL",
        "label": "OmegaOmega.KoreNet.Portal (end-state / MQSGA / evidence)",
        "paths": {
            "health",
            "health/ready",
            "omega/catalogue",
            "omega/endstate",
            "omega/endstate/meta",
            "omega/evidence",
            "omega/graph",
            "omega/blockers",
            "omega/lights",
            "omega/remediation",
            "omega/mqsga/audits",
            "quest-hyperledger/state",
            "quest-hyperledger/diagnostics",
        },
        "patterns": (
            "omega/mqsga/audit/[A-Za-z0-9_.:-]{1,128}",
            "omega/mqsga/audit/[A-Za-z0-9_.:-]{1,128}/verify",
            "omega/mqsga/subject/[A-Za-z0-9_.:-]{1,128}",
            "omega/remediation/history/[A-Za-z0-9_.:-]{1,128}",
            "omega/endstate/[A-Za-z0-9_.:-]{1,128}",
        ),
        "post_paths": {
            "omega/endstate/evidence",
            "omega/endstate/verify",
            "omega/endstate/refresh",
            "omega/remediation/action",
            "omega/mqsga/audit",
            "quest-hyperledger/convert",
        },
        "post_patterns": (),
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

    @app.route("/omega-command")
    def omega_command_page():  # noqa: ANN202
        return page("Omega Command", "/omega-command", _BODY)

    @app.route("/api/omega-command/sources")
    def omega_command_sources():  # noqa: ANN202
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

    @app.route("/api/omega-command/<source>/<path:sub>", methods=["GET", "POST"])
    def omega_command_proxy(source: str, sub: str):  # noqa: ANN202
        user = _current_user()
        if not user or not (user.get("email") or user.get("sub")):
            return jsonify({"error": "unauthorized"}), 401
        src = SOURCES.get(source)
        if src is None or not _allowed(src, sub, request.method):
            return jsonify({"error": "not_found"}), 404
        # GET /omega/evidence accepts server-side filters; all other params are refused.
        query = ""
        if request.args:
            allowed_q = (
                {"catalogueId", "verification"}
                if sub == "omega/evidence" and request.method == "GET"
                else set()
            )
            if not set(request.args) <= allowed_q:
                return (
                    jsonify(
                        {
                            "error": "bad_query",
                            "detail": "query parameters are not allowed",
                        }
                    ),
                    400,
                )
            query = "?" + "&".join(
                f"{k}={request.args[k]}" for k in sorted(request.args)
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
        identity = user.get("email") or user.get("sub") or "operator"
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
            "X-Operator-Id": identity,
            "X-Operator-Permissions": _OPERATOR_PERMISSIONS,
        }
        try:
            upstream = client.request(
                request.method,
                cfg[src["url_env"]].strip().rstrip("/") + path + query,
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
.oc-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:14px}
.oc-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px;overflow:auto;min-width:0;overflow-wrap:anywhere}
.oc-kpi{font-size:24px;font-weight:700}
.oc-sec{margin:22px 0 8px;font-weight:600}
.oc-ok{color:#3fb950}.oc-err{color:#f85149}.oc-warn{color:#d29922}.oc-muted{color:#8b949e;font-size:12px}
.oc-btn{padding:6px 12px;border-radius:6px;border:1px solid rgba(255,255,255,.2);background:transparent;color:inherit;cursor:pointer;font-size:12px}
.oc-btn:hover{background:rgba(255,255,255,.08)}
.oc-btn:disabled{opacity:.4;cursor:default}
.oc-in{padding:5px 9px;border-radius:6px;border:1px solid rgba(255,255,255,.2);background:transparent;color:inherit;font-size:12px}
.oc-tbl{width:100%;border-collapse:collapse;font-size:12px}
.oc-tbl th{text-align:left;color:#8b949e;font-weight:600;padding:6px 8px;border-bottom:1px solid rgba(255,255,255,.15);position:sticky;top:0}
.oc-tbl td{padding:5px 8px;border-bottom:1px solid rgba(255,255,255,.06);vertical-align:top}
.oc-badge{display:inline-block;padding:1px 8px;border-radius:10px;font-size:11px;font-weight:600}
.oc-st8{background:#0d3b1e;color:#3fb950}.oc-st9{background:#3b2a0d;color:#d29922}
.oc-st10,.oc-st11{background:#3b0d0d;color:#f85149}.oc-stm{background:#11294a;color:#58a6ff}
.oc-row-actions button{margin-right:4px;padding:2px 8px;font-size:11px}
.oc-form{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px;margin:8px 0}
.oc-form label{font-size:11px;color:#8b949e;display:block}
.oc-res{font-size:12px;margin-top:6px}
.oc-tabs{display:flex;gap:4px;flex-wrap:wrap;margin:14px 0 10px}
.oc-tab{padding:5px 12px;border-radius:6px;border:1px solid rgba(255,255,255,.15);cursor:pointer;font-size:12px;background:transparent;color:#8b949e}
.oc-tab.on{color:#fff;border-color:#58a6ff;background:rgba(88,166,255,.12)}
.oc-pane{display:none}.oc-pane.on{display:block}
pre.oc-pre{white-space:pre-wrap;font-size:11px;margin:0;max-height:300px;overflow:auto}
</style>
<div class="oc-card" style="margin-bottom:14px">
  <b>Omega Command — operations console.</b> Reads and operator writes go to the
  OmegaOmega portal: evidence submission, verification decisions, remediation
  actions, MQSGA audits and end-state refresh. Every action is human-executed.
  <div style="margin-top:8px">
    <button class="oc-btn" id="oc-refresh">Refresh all</button>
    <span class="oc-muted" id="oc-updated"></span>
  </div>
</div>
<div class="oc-grid" id="oc-kpis"></div>
<div class="oc-tabs" id="oc-tabs"></div>
<div id="oc-panes"></div>
<script>
(function(){
const API='/api/omega-command/omega-portal/';
const STATES=['Discovered','Incomplete','RemediationRequired','Implemented','Integrated','Deployed','Operational','Verified','Certified','ExtDepBlocked','Noncompliant','Failed'];
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const stName=n=>STATES[n]??('State '+n);
const stCls=n=>n===8?'oc-st8':(n===9?'oc-st9':(n>=10?'oc-st10':'oc-stm'));
let sources={},reports=[],blockers=[],graph=null,lights=null,remediation=[],audits=[],evidence=[];
async function call(path,method,body){
  const opt={method:method||'GET',headers:{'X-Correlation-Id':crypto.randomUUID(),'Content-Type':'application/json'},credentials:'same-origin'};
  if(body!==undefined)opt.body=JSON.stringify(body);
  const r=await fetch(API+path,opt);
  const t=await r.text();let j=t;try{j=JSON.parse(t);}catch(e){}
  return {ok:r.ok,status:r.status,body:j,cid:r.headers.get('X-Correlation-Id')};
}
function badge(n){return '<span class="oc-badge '+stCls(n)+'">'+esc(stName(n))+'</span>';}
function okBox(r){return r.ok?'<div class="oc-ok oc-res">'+r.status+' — '+esc(JSON.stringify(r.body).slice(0,800))+'</div>':'<div class="oc-err oc-res">'+r.status+' — '+esc(JSON.stringify(r.body).slice(0,800))+'</div>';}
function tbl(cols,rows){
  return '<table class="oc-tbl"><thead><tr>'+cols.map(c=>'<th>'+esc(c)+'</th>').join('')+'</tr></thead><tbody>'+(rows.length?rows.join(''):'<tr><td colspan="'+cols.length+'" class="oc-muted">none</td></tr>')+'</tbody></table>';
}
/* ---------- tabs ---------- */
const TABS=[['overview','Overview'],['capabilities','Capabilities'],['evidence','Evidence'],['remediation','Remediation'],['mqsga','MQSGA'],['graph','Graph'],['quest','QUEST']];
document.getElementById('oc-tabs').innerHTML=TABS.map((t,i)=>'<button class="oc-tab" data-t="'+t[0]+'" id="oct-'+t[0]+'">'+esc(t[1])+'</button>').join('');
document.getElementById('oc-panes').innerHTML=TABS.map(t=>'<div class="oc-pane" id="ocp-'+t[0]+'"></div>').join('');
document.querySelectorAll('.oc-tab').forEach(b=>b.addEventListener('click',()=>{
  document.querySelectorAll('.oc-tab').forEach(x=>x.classList.remove('on'));
  document.querySelectorAll('.oc-pane').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');document.getElementById('ocp-'+b.dataset.t).classList.add('on');
}));
document.getElementById('oct-overview').classList.add('on');document.getElementById('ocp-overview').classList.add('on');
/* ---------- overview ---------- */
function renderOverview(){
  const el=document.getElementById('ocp-overview');
  if(!lights){el.innerHTML='<div class="oc-muted">Loading…</div>';return;}
  const by=lights.byState||{};
  let html='<div class="oc-grid">'
    +'<div class="oc-card"><div class="oc-kpi '+(lights.converged?'oc-ok':'oc-err')+'">'+(lights.converged?'CONVERGED':'NOT CONVERGED')+'</div><div class="oc-muted">convergence</div></div>'
    +'<div class="oc-card"><div class="oc-kpi">'+esc(lights.certified)+'/'+esc(lights.total)+'</div><div class="oc-muted">certified</div></div>'
    +'<div class="oc-card"><div class="oc-kpi '+(lights.openBlockers&&lights.openBlockers.length?'oc-warn':'oc-ok')+'">'+esc((lights.openBlockers||[]).length)+'</div><div class="oc-muted">open blockers</div></div>'
    +'<div class="oc-card"><div class="oc-kpi '+((lights.openFailures&&lights.openFailures.length)?'oc-err':'oc-ok')+'">'+esc((lights.openFailures||[]).length)+'</div><div class="oc-muted">open failures</div></div>'
    +'</div>';
  html+='<div class="oc-sec">By state</div><div class="oc-card">'+tbl(['State','Count'],Object.entries(by).map(([k,v])=>'<tr><td>'+badge(k)+'</td><td>'+esc(v)+'</td></tr>'))+'</div>';
  if((lights.openBlockers||[]).length)html+='<div class="oc-sec">Open blockers</div><div class="oc-card">'+tbl(['Blocker'],lights.openBlockers.map(b=>'<tr><td>'+esc(b)+'</td></tr>'))+'</div>';
  html+='<div class="oc-sec">Operator actions</div><div class="oc-card"><button class="oc-btn" id="oc-do-refresh">Trigger end-state refresh (POST /omega/endstate/refresh)</button><span class="oc-res" id="oc-refresh-out"></span></div>';
  el.innerHTML=html;
  document.getElementById('oc-do-refresh').addEventListener('click',async()=>{
    const o=document.getElementById('oc-refresh-out');o.innerHTML='…';o.innerHTML=okBox(await call('omega/endstate/refresh','POST',{}));refresh();
  });
}
/* ---------- capabilities ---------- */
let capFilter='';
function renderCaps(){
  const el=document.getElementById('ocp-capabilities');
  const q=capFilter.toLowerCase();
  const rows=reports.filter(r=>!q||JSON.stringify(r).toLowerCase().includes(q)).map(r=>{
    const unmet=(r.unmetCriteria||[]).length;
    return '<tr><td><b>'+esc(r.catalogueId)+'</b><div class="oc-muted">'+esc(r.name)+' · '+esc(r.tier)+'</div></td>'
      +'<td>'+badge(r.state)+'</td><td>'+badge(r.internalAttainment)+'</td>'
      +'<td>'+(unmet?'<span class="oc-warn">'+unmet+' unmet</span><div class="oc-muted">'+esc((r.unmetCriteria||[]).slice(0,4).join(', '))+(unmet>4?'…':'')+'</div>':'<span class="oc-ok">all met</span>')+'</td>'
      +'<td class="oc-row-actions">'
      +'<button class="oc-btn" data-a="dossier" data-id="'+esc(r.catalogueId)+'">dossier</button>'
      +'<button class="oc-btn" data-a="verify" data-id="'+esc(r.catalogueId)+'">verify</button>'
      +'<button class="oc-btn" data-a="remediate" data-id="'+esc(r.catalogueId)+'">remediate</button>'
      +'<button class="oc-btn" data-a="hist" data-id="'+esc(r.catalogueId)+'">history</button>'
      +'</td></tr>';
  });
  el.innerHTML='<div class="oc-card"><input class="oc-in" id="oc-cap-q" placeholder="filter capabilities…" value="'+esc(capFilter)+'"></div>'
    +'<div class="oc-card">'+tbl(['Capability','State','Attainment','Criteria','Actions'],rows)+'</div>'
    +'<div id="oc-cap-detail"></div>';
  document.getElementById('oc-cap-q').addEventListener('input',e=>{capFilter=e.target.value;renderCaps();});
  el.querySelectorAll('[data-a]').forEach(b=>b.addEventListener('click',()=>capAction(b.dataset.a,b.dataset.id)));
}
async function capAction(a,id){
  const d=document.getElementById('oc-cap-detail');
  if(a==='dossier'){d.innerHTML='<div class="oc-card">'+korePanel(await call('omega/endstate/'+encodeURIComponent(id)))+'</div>';}
  else if(a==='verify'){
    d.innerHTML='<div class="oc-card"><b>Verify evidence — '+esc(id)+'</b><div class="oc-form">'
      +'<div><label>Decision</label><select class="oc-in" id="ocv-app"><option value="true">Approve</option><option value="false">Reject</option></select></div>'
      +'<div><label>Reason / note</label><input class="oc-in" id="ocv-reason" placeholder="verification note"></div></div>'
      +'<button class="oc-btn" id="ocv-go">Submit verification</button><div class="oc-res" id="ocv-out"></div></div>';
    document.getElementById('ocv-go').addEventListener('click',async()=>{
      const o=document.getElementById('ocv-out');o.innerHTML='…';
      o.innerHTML=okBox(await call('omega/endstate/verify','POST',{catalogueId:id,approve:document.getElementById('ocv-app').value==='true',reason:document.getElementById('ocv-reason').value||null}));
      refresh();
    });
  }else if(a==='remediate'){
    d.innerHTML='<div class="oc-card"><b>Remediation action — '+esc(id)+'</b><div class="oc-form">'
      +'<div><label>Action</label><input class="oc-in" id="ocr-act" placeholder="e.g. restart_probe, rescan, escalate"></div>'
      +'<div><label>Outcome</label><input class="oc-in" id="ocr-out" placeholder="e.g. scheduled, completed, rejected"></div>'
      +'<div><label>Detail</label><input class="oc-in" id="ocr-det" placeholder="optional detail"></div></div>'
      +'<button class="oc-btn" id="ocr-go">Record remediation action</button><div class="oc-res" id="ocr-res"></div></div>';
    document.getElementById('ocr-go').addEventListener('click',async()=>{
      const o=document.getElementById('ocr-res');o.innerHTML='…';
      o.innerHTML=okBox(await call('omega/remediation/action','POST',{catalogueId:id,action:document.getElementById('ocr-act').value,outcome:document.getElementById('ocr-out').value,detail:document.getElementById('ocr-det').value||null}));
      refresh();
    });
  }else if(a==='hist'){
    d.innerHTML='<div class="oc-card"><b>Remediation history — '+esc(id)+'</b>'+korePanel(await call('omega/remediation/history/'+encodeURIComponent(id)))+'</div>';
  }
}
/* ---------- evidence ---------- */
function renderEvidence(){
  const el=document.getElementById('ocp-evidence');
  const rows=(evidence||[]).map(e=>{
    const acc=e.acceptance||{};const met=Object.values(acc).filter(v=>v===true).length;
    return '<tr><td><b>'+esc(e.catalogueId)+'</b></td><td>'+esc(e.implementation)+'</td><td>'+met+'/12</td>'
      +'<td>'+esc(e.verification)+'</td><td>'+esc(e.verifiedBy||e.submittedBy||'—')+'</td>'
      +'<td class="oc-muted">'+esc(e.source||'')+'</td><td class="oc-muted">'+esc(e.mqsgaAuditId||'')+'</td></tr>';
  });
  el.innerHTML='<div class="oc-card"><b>Browse evidence</b> '
    +'<input class="oc-in" id="oce-cid" placeholder="catalogueId filter"> '
    +'<select class="oc-in" id="oce-ver"><option value="">any verification</option><option>asserted</option><option>verified</option><option>rejected</option></select> '
    +'<button class="oc-btn" id="oce-go">Query</button></div>'
    +'<div class="oc-card">'+tbl(['Catalogue','Impl','Criteria met','Verification','By','Source','MQSGA audit'],rows)+'</div>'
    +'<div class="oc-sec">Submit evidence (operator POST)</div><div class="oc-card">'
    +'<div class="oc-form">'
    +'<div><label>Catalogue id*</label><input class="oc-in" id="oes-cid" placeholder="OMEGA-xx"></div>'
    +'<div><label>Assessed</label><select class="oc-in" id="oes-ass"><option>true</option><option>false</option></select></div>'
    +'<div><label>Implementation</label><select class="oc-in" id="oes-imp"><option value="2">Complete</option><option value="1">Partial</option><option value="0">None</option></select></div>'
    +'</div>'
    +'<div class="oc-muted">Acceptance criteria (check satisfied):</div>'
    +'<div class="oc-form" id="oes-acc"></div>'
    +'<div class="oc-form">'
    +'<div><label>External blockers (comma-sep)</label><input class="oc-in" id="oes-blk"></div>'
    +'<div><label>Compliance findings (comma-sep)</label><input class="oc-in" id="oes-cmp"></div>'
    +'<div><label>Failure findings (comma-sep)</label><input class="oc-in" id="oes-fail"></div>'
    +'<div><label>MQSGA audit ref</label><input class="oc-in" id="oes-aud" placeholder="audit id if MQSGA satisfied"></div>'
    +'</div>'
    +'<button class="oc-btn" id="oes-go">Submit evidence</button><div class="oc-res" id="oes-out"></div></div>';
  const ACC=['FunctionalityImplemented','DependenciesSatisfied','ApisFunctional','EventsPropagate','WorkflowsExecute','PermissionsEnforced','MonitoringOperational','AuditEvidencePresent','RecoveryVerified','DeploymentConfirmed','HumanAdministrationWorks','MqsgaRequirementsSatisfied'];
  document.getElementById('oes-acc').innerHTML=ACC.map(a=>'<div><label><input type="checkbox" data-acc="'+a+'"> '+a+'</label></div>').join('');
  document.getElementById('oce-go').addEventListener('click',async()=>{
    const p=[];const c=document.getElementById('oce-cid').value.trim();const v=document.getElementById('oce-ver').value;
    if(c)p.push('catalogueId='+encodeURIComponent(c));if(v)p.push('verification='+encodeURIComponent(v));
    let path='omega/evidence';if(p.length)path+='?'+p.join('&');
    const r=await call(path);if(r.ok){evidence=r.body;renderEvidence();}
  });
  document.getElementById('oes-go').addEventListener('click',async()=>{
    const o=document.getElementById('oes-out');
    const acc={};document.querySelectorAll('#oes-acc [data-acc]').forEach(cb=>acc[cb.dataset.acc]=cb.checked);
    const csv=id=>document.getElementById(id).value.split(',').map(s=>s.trim()).filter(Boolean);
    const body={evidence:{catalogueId:document.getElementById('oes-cid').value.trim(),
      assessed:document.getElementById('oes-ass').value==='true',
      implementation:parseInt(document.getElementById('oes-imp').value),
      acceptance:acc,externalBlockers:csv('#oes-blk'),complianceFindings:csv('#oes-cmp'),failureFindings:csv('#oes-fail'),
      source:'operator:dashboard',submittedBy:null,mqsgaAuditId:document.getElementById('oes-aud').value||null}};
    o.innerHTML='…';o.innerHTML=okBox(await call('omega/endstate/evidence','POST',body));refresh();
  });
}
/* ---------- remediation ---------- */
function renderRemediation(){
  const el=document.getElementById('ocp-remediation');
  const rows=(remediation||[]).map(r=>'<tr><td><b>'+esc(r.catalogueId||r.id||'')+'</b></td><td>'+esc(JSON.stringify(r).slice(0,400))+'</td></tr>');
  el.innerHTML='<div class="oc-card"><b>Remediation queue</b>'+tbl(['Entry','Detail'],rows)+'</div>'
    +'<div class="oc-sec">Record remediation action</div><div class="oc-card"><div class="oc-form">'
    +'<div><label>Catalogue id*</label><input class="oc-in" id="orm-cid" placeholder="OMEGA-xx"></div>'
    +'<div><label>Action*</label><input class="oc-in" id="orm-act" placeholder="restart_probe / rescan / escalate"></div>'
    +'<div><label>Outcome*</label><input class="oc-in" id="orm-out" placeholder="scheduled / completed / rejected"></div>'
    +'<div><label>Detail</label><input class="oc-in" id="orm-det"></div></div>'
    +'<button class="oc-btn" id="orm-go">Record action</button><div class="oc-res" id="orm-res"></div></div>';
  document.getElementById('orm-go').addEventListener('click',async()=>{
    const o=document.getElementById('orm-res');o.innerHTML='…';
    o.innerHTML=okBox(await call('omega/remediation/action','POST',{catalogueId:document.getElementById('orm-cid').value.trim(),action:document.getElementById('orm-act').value,outcome:document.getElementById('orm-out').value,detail:document.getElementById('orm-det').value||null}));
    refresh();
  });
}
/* ---------- mqsga ---------- */
function renderMqsga(){
  const el=document.getElementById('ocp-mqsga');
  const rows=(audits||[]).map(a=>'<tr><td><b>'+esc(a.auditId||'')+'</b></td><td>'+esc(a.subjectId||'')+'</td><td>'+esc(a.kind||'')+'</td><td>'+esc(a.outcome||'')+'</td><td>'+(a.sealValid===true?'<span class="oc-ok">sealed</span>':a.sealValid===false?'<span class="oc-err">unsealed</span>':'—')+'</td><td>'+esc(a.gatesPassed??'')+'/'+esc((a.gatesPassed||0)+(a.gatesFailed||0)+(a.gatesNotRun||0))+'</td></tr>');
  el.innerHTML='<div class="oc-card"><b>Audit register</b>'+tbl(['Audit','Subject','Kind','Outcome','Seal','Gates'],rows)+'</div>'
    +'<div class="oc-card"><input class="oc-in" id="ocm-id" placeholder="audit id / subject id"> '
    +'<button class="oc-btn" id="ocm-audit">Lookup audit</button> <button class="oc-btn" id="ocm-subj">Subject audits</button> <button class="oc-btn" id="ocm-ver">Verify seal</button>'
    +'<div id="ocm-out" style="margin-top:8px"></div></div>'
    +'<div class="oc-sec">Run MQSGA audit (operator POST)</div><div class="oc-card"><div class="oc-form">'
    +'<div><label>Subject id*</label><input class="oc-in" id="oca-sub" placeholder="OMEGA-xx"></div>'
    +'<div><label>Owner identity*</label><input class="oc-in" id="oca-own" placeholder="owner"></div>'
    +'<div><label>Signer identities (comma-sep)</label><input class="oc-in" id="oca-sig"></div>'
    +'<div><label>Auditor identity*</label><input class="oc-in" id="oca-aud" placeholder="independent auditor"></div>'
    +'<div><label>Auditor permissions</label><input class="oc-in" id="oca-perm" value="audit" placeholder="audit"></div>'
    +'<div><label>Kind*</label><input class="oc-in" id="oca-kind" placeholder="e.g. certification"></div>'
    +'</div><div class="oc-muted">Gates: one per line — gate|verdict|evidenceRefs,comma|findings,comma</div>'
    +'<textarea class="oc-in" id="oca-gates" rows="4" style="width:100%;font-family:monospace" placeholder="GateA|Passed|probe:x,events:y|"></textarea>'
    +'<div class="oc-form"><div><label>Exceptions (comma-sep)</label><input class="oc-in" id="oca-exc"></div><div><label>Limitations (comma-sep)</label><input class="oc-in" id="oca-lim"></div></div>'
    +'<button class="oc-btn" id="oca-go">Run audit</button><div class="oc-res" id="oca-out"></div></div>';
  const out=document.getElementById('ocm-out');
  document.getElementById('ocm-audit').addEventListener('click',async()=>{out.innerHTML=korePanel(await call('omega/mqsga/audit/'+encodeURIComponent(document.getElementById('ocm-id').value.trim())));});
  document.getElementById('ocm-subj').addEventListener('click',async()=>{out.innerHTML=korePanel(await call('omega/mqsga/subject/'+encodeURIComponent(document.getElementById('ocm-id').value.trim())));});
  document.getElementById('ocm-ver').addEventListener('click',async()=>{out.innerHTML=korePanel(await call('omega/mqsga/audit/'+encodeURIComponent(document.getElementById('ocm-id').value.trim())+'/verify'));});
  document.getElementById('oca-go').addEventListener('click',async()=>{
    const o=document.getElementById('oca-out');
    const gates=document.getElementById('oca-gates').value.split('\n').map(l=>l.trim()).filter(Boolean).map(l=>{const p=l.split('|');return {gate:p[0]||'',verdict:p[1]||'',evidenceRefs:(p[2]||'').split(',').filter(Boolean),findings:(p[3]||'').split(',').filter(Boolean)};});
    const csv=id=>document.getElementById(id).value.split(',').map(s=>s.trim()).filter(Boolean);
    const body={subjectId:document.getElementById('oca-sub').value.trim(),ownerIdentity:document.getElementById('oca-own').value.trim(),signerIdentities:csv('#oca-sig'),auditorIdentity:document.getElementById('oca-aud').value.trim(),auditorPermissions:csv('#oca-perm'),kind:document.getElementById('oca-kind').value.trim(),gates:gates,exceptions:csv('#oca-exc'),limitations:csv('#oca-lim')};
    o.innerHTML='…';o.innerHTML=okBox(await call('omega/mqsga/audit','POST',body));refresh();
  });
}
/* ---------- graph ---------- */
function renderGraph(){
  const el=document.getElementById('ocp-graph');
  if(!graph){el.innerHTML='<div class="oc-muted">Loading…</div>';return;}
  const nrows=(graph.nodes||[]).map(n=>'<tr><td><b>'+esc(n.catalogueId||n.id||'')+'</b></td><td>'+badge(n.state)+'</td><td>'+esc(n.implementedBy||'')+'</td><td class="oc-muted">'+esc((n.unmetCriteria||[]).join(', '))+'</td></tr>');
  const erows=(graph.edges||[]).map(e=>'<tr><td>'+esc(e.from||e.catalogueId||'')+'</td><td>→ '+esc(e.to||e.dependsOn||'')+'</td><td>'+(e.dependencyState!==undefined?badge(e.dependencyState):'')+'</td></tr>');
  el.innerHTML='<div class="oc-card"><b>Nodes ('+(graph.nodes||[]).length+')</b>'+tbl(['Node','State','Implemented by','Unmet'],nrows)+'</div>'
    +'<div class="oc-card"><b>Edges ('+(graph.edges||[]).length+')</b>'+tbl(['From','To','Dep state'],erows)+'</div>';
}
/* ---------- quest ---------- */
let questState=null;
function renderQuest(){
  const el=document.getElementById('ocp-quest');
  el.innerHTML='<div class="oc-card"><b>QUEST Hyperledger state</b>'+korePanel(questState?{ok:true,status:200,body:questState}:{ok:false,status:0,body:'loading'})+'</div>'
    +'<div class="oc-sec">Convert (operator POST)</div><div class="oc-card"><div class="oc-form">'
    +'<div><label>Amount*</label><input class="oc-in" id="ocq-amt" type="number" step="any" placeholder="100"></div>'
    +'<div><label>From*</label><input class="oc-in" id="ocq-from" placeholder="USD"></div>'
    +'<div><label>To*</label><input class="oc-in" id="ocq-to" placeholder="ZAR"></div></div>'
    +'<button class="oc-btn" id="ocq-go">Convert</button><div class="oc-res" id="ocq-out"></div></div>';
  document.getElementById('ocq-go').addEventListener('click',async()=>{
    const o=document.getElementById('ocq-out');o.innerHTML='…';
    o.innerHTML=okBox(await call('quest-hyperledger/convert','POST',{amount:parseFloat(document.getElementById('ocq-amt').value),from:document.getElementById('ocq-from').value.trim(),to:document.getElementById('ocq-to').value.trim()}));
  });
}
/* ---------- kpis + refresh ---------- */
function renderKpis(){
  const el=document.getElementById('oc-kpis');
  const src=Object.values(sources)[0];
  const conf=src?src.state:'unknown';
  el.innerHTML='<div class="oc-card"><div class="oc-kpi '+(conf==='configured'?'oc-ok':'oc-err')+'">'+esc(conf)+'</div><div class="oc-muted">upstream</div></div>'
    +'<div class="oc-card"><div class="oc-kpi">'+esc(reports.length)+'</div><div class="oc-muted">capabilities</div></div>'
    +'<div class="oc-card"><div class="oc-kpi">'+esc((graph&&graph.edges||[]).length)+'</div><div class="oc-muted">dep edges</div></div>'
    +'<div class="oc-card"><div class="oc-kpi">'+esc(audits.length)+'</div><div class="oc-muted">audits</div></div>';
}
async function refresh(){
  const sr=await fetch('/api/omega-command/sources',{credentials:'same-origin'});
  sources=sr.ok?await sr.json():{};
  const s=sources['omega-portal'];
  if(s&&s.state==='configured'){
    const [l,e,g,b,r,m,a,q]=await Promise.all([
      call('omega/lights'),call('omega/endstate'),call('omega/graph'),call('omega/blockers'),
      call('omega/remediation'),call('omega/remediation'),call('omega/mqsga/audits'),call('quest-hyperledger/state'),
      call('omega/evidence'),
    ]);
    if(l.ok)lights=l.body;
    if(e.ok)reports=Array.isArray(e.body)?e.body:(e.body.reports||e.body.entries||[]);
    if(g.ok)graph=g.body;
    if(b.ok)blockers=b.body;
    if(a.ok)audits=Array.isArray(a.body)?a.body:(a.body.audits||[]);
    if(q.ok)questState=q.body;
    const ev=await call('omega/evidence');if(ev.ok)evidence=Array.isArray(ev.body)?ev.body:(ev.body.evidence||[]);
    const rm=await call('omega/remediation');if(rm.ok)remediation=Array.isArray(rm.body)?rm.body:(rm.body.queue||[]);
  }
  renderKpis();renderOverview();renderCaps();renderEvidence();renderRemediation();renderMqsga();renderGraph();renderQuest();
  document.getElementById('oc-updated').textContent='Fetched '+new Date().toISOString();
}
document.getElementById('oc-refresh').addEventListener('click',refresh);
refresh();
})();
</script>
"""
