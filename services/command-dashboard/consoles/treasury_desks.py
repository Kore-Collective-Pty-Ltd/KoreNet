"""Treasury, payments, settlement, ledger and nostro desks (OMEGA777 §7, §8).

Read-only observability over existing KoreNet services. The browser calls the
same-origin proxy at ``/api/treasury-desks/<source>/<path>``; this layer requires
a portal session, allows only GET on allow-listed upstream paths, LICK-signs
every call with the operator identity in ``X-Kore-Actor`` and tags it with an
``X-Correlation-Id``. It never moves funds, settles, writes ledgers or vaults,
or instructs banks, and it shows statuses exactly as the source reports them.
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

NAV = [("Treasury", "Treasury & Settlement Desks", "/treasury-desks")]

LICK_KEY_ENV = "TREASURY_DESKS_LICK_KEY"

# source -> (base URL env var, extra credential env var or None, label, allowed paths)
SOURCES: Dict[str, dict] = {
    "treasury": {
        "url_env": "KORETREASURY_URL",
        "label": "koretreasury (services/koretreasury)",
        "paths": {"readyz", "api/v1/treasury-mirror/snapshot"},
    },
    "settlement": {
        "url_env": "KORESETTLE_URL",
        "label": "koresettle (services/koresettle)",
        "paths": {"readyz", "api/v1/settlements", "api/v1/queue", "api/v1/exposure"},
    },
    "settlement-reporting": {
        "url_env": "KORENET_API_URL",
        "key_env": "KORENET_API_AGENT_KEY",
        "label": "KoreNet.API SettlementReportingController",
        "paths": {
            "api/v1/settlement/totals",
            "api/v1/settlement/pending",
            "api/v1/settlement/exceptions",
            "api/v1/settlement/reconciliation",
            "api/v1/settlement/sla",
        },
    },
    "nostro-recon": {
        "url_env": "KORENET_API_URL",
        "key_env": "KORENET_API_AGENT_KEY",
        "label": "KoreNet.API ReconcileController",
        "paths": {"api/reconcile/stats", "api/reconcile/incidents"},
    },
    "recon-cases": {
        "url_env": "KORERECON_OPS_URL",
        "label": "korerecon-ops (services/korerecon-ops)",
        "paths": {"readyz", "api/v1/cases"},
    },
    "ledger-sync": {
        "url_env": "GLOBAL_LEDGER_SYNC_URL",
        "label": "global ledger sync (korenet_infrastructure/global_sync)",
        "paths": {
            "health",
            "api/v1/sync/status",
            "api/v1/sync/diverged",
            "api/v1/sync/reconciliations",
        },
    },
}

_QUERY_KEYS = {
    "status",
    "severity",
    "category",
    "window",
    "currency",
    "limit",
    "drift_filter",
}
_QUERY_VALUE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")
_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")


def _current_user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def _missing(src: dict, env: Dict[str, str]) -> list:
    needed = [src["url_env"], LICK_KEY_ENV] + (
        [src["key_env"]] if src.get("key_env") else []
    )
    return [n for n in needed if not env.get(n, "").strip()]


def _base(url: str) -> str:
    url = url.strip().rstrip("/")
    return url[: -len("/api/v1")] if url.endswith("/api/v1") else url


def register(
    app: Flask,
    page: Callable[[str, str, str], str],
    env: Optional[Dict[str, str]] = None,
    http: Optional[requests.Session] = None,
) -> None:
    cfg = env if env is not None else os.environ
    client = http or requests.Session()

    @app.route("/treasury-desks")
    def treasury_desks_page():  # noqa: ANN202
        return page("Treasury & Settlement Desks", "/treasury-desks", _BODY)

    @app.route("/api/treasury-desks/sources")
    def treasury_desks_sources():  # noqa: ANN202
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

    @app.route("/api/treasury-desks/<source>/<path:sub>", methods=["GET"])
    def treasury_desks_proxy(source: str, sub: str):  # noqa: ANN202
        user = _current_user()
        if not user:
            return jsonify({"error": "unauthorized"}), 401
        src = SOURCES.get(source)
        if src is None or sub not in src["paths"]:
            return jsonify({"error": "not_found"}), 404
        if not (user.get("email") or user.get("sub")):
            return (
                jsonify({"error": "unauthorized", "detail": "session has no subject"}),
                401,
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
        params = []
        for k, v in request.args.items(multi=True):
            if k not in _QUERY_KEYS or not _QUERY_VALUE.match(v):
                return (
                    jsonify(
                        {"error": "bad_query", "detail": f"parameter {k!r} not allowed"}
                    ),
                    400,
                )
            params.append((k, v))

        correlation = request.headers.get("X-Correlation-Id", "")
        if not _CORRELATION.match(correlation):
            correlation = str(uuid.uuid4())
        query = "&".join(f"{k}={v}" for k, v in params)
        path = f"/{sub}" + (f"?{query}" if query else "")
        ts = str(int(time.time()))
        nonce = secrets.token_hex(16)
        actor = actor_assertion(user)
        headers = {
            "Accept": "application/json",
            "X-Kore-LICK-Signature": sign(
                cfg[LICK_KEY_ENV], "GET", path, ts, nonce, b"", actor
            ),
            "X-Kore-LICK-Timestamp": ts,
            "X-Kore-LICK-Nonce": nonce,
            "X-Kore-Actor": actor,
            "X-Correlation-Id": correlation,
        }
        if src.get("key_env"):
            headers["X-Api-Key"] = cfg[src["key_env"]]
        try:
            upstream = client.request(
                "GET", _base(cfg[src["url_env"]]) + path, headers=headers, timeout=15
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
            upstream.content, status=upstream.status_code, mimetype="application/json"
        )
        resp.headers["X-Correlation-Id"] = correlation
        return resp


_BODY = r"""
<style>
.td-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-bottom:18px}
.td-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px;overflow:auto}
.td-sec{margin:22px 0 8px;font-weight:600}
.td-t{width:100%;border-collapse:collapse;font-size:12px}
.td-t th,.td-t td{border-bottom:1px solid rgba(255,255,255,.08);padding:5px 8px;text-align:left;vertical-align:top}
.td-ok{color:#3fb950}.td-err{color:#f85149}.td-muted{color:#8b949e;font-size:12px}
.td-btn{padding:6px 12px;border-radius:6px;border:1px solid rgba(255,255,255,.2);background:transparent;color:inherit;cursor:pointer}
.td-btn[disabled]{opacity:.45;cursor:not-allowed}
pre.td-pre{white-space:pre-wrap;font-size:12px;margin:0}
</style>
<div class="td-card" style="margin-bottom:14px">
  <b>Read-only desk.</b> Balances, positions, payment/settlement status, ledger sync state and nostro breaks are shown exactly as each source reports them.
  The portal never marks anything final or confirmed.
  <div style="margin-top:8px">
    <button class="td-btn" disabled title="No governed Workflow Fabric action exists for treasury execution; money movement, settlement and bank instructions are gated outside this console.">Move funds / settle / instruct bank (disabled)</button>
    <button class="td-btn" id="td-refresh">Refresh</button>
    <span class="td-muted" id="td-updated"></span>
  </div>
</div>
<div class="td-sec">Sources</div>
<div class="td-grid" id="td-sources"></div>
<div id="td-panels"></div>
<script>
(function(){
const API='/api/treasury-desks/';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const PANELS=[
 ['Balances & positions','treasury','api/v1/treasury-mirror/snapshot'],
 ['Settlement instructions','settlement','api/v1/settlements'],
 ['Settlement queue','settlement','api/v1/queue'],
 ['Settlement exposure','settlement','api/v1/exposure'],
 ['Settlement totals','settlement-reporting','api/v1/settlement/totals'],
 ['Pending settlements','settlement-reporting','api/v1/settlement/pending'],
 ['Settlement exceptions','settlement-reporting','api/v1/settlement/exceptions'],
 ['Settlement reconciliation','settlement-reporting','api/v1/settlement/reconciliation'],
 ['Settlement SLA','settlement-reporting','api/v1/settlement/sla'],
 ['Payment reconciliation states','nostro-recon','api/reconcile/stats'],
 ['Nostro reconciliation incidents (open)','nostro-recon','api/reconcile/incidents'],
 ['Reconciliation break cases','recon-cases','api/v1/cases'],
 ['Ledger sync loop','ledger-sync','api/v1/sync/status'],
 ['Ledger mesh divergences','ledger-sync','api/v1/sync/diverged'],
];
async function call(src,path){
  const r=await fetch(API+src+'/'+path,{headers:{'X-Correlation-Id':crypto.randomUUID()},credentials:'same-origin'});
  let j=null;try{j=await r.json();}catch(e){}
  return {ok:r.ok,status:r.status,body:j,cid:r.headers.get('X-Correlation-Id')};
}
function firstList(o){
  if(Array.isArray(o))return o;
  if(o&&typeof o==='object'){for(const v of Object.values(o)){if(Array.isArray(v)&&v.length&&typeof v[0]==='object')return v;}}
  return null;
}
function table(rows){
  const cols=[...new Set(rows.slice(0,50).flatMap(r=>Object.keys(r||{})))].slice(0,10);
  const cell=v=>v!==null&&typeof v==='object'?'<code>'+esc(JSON.stringify(v))+'</code>':esc(v);
  return '<table class="td-t"><thead><tr>'+cols.map(c=>'<th>'+esc(c)+'</th>').join('')+'</tr></thead><tbody>'+
    rows.slice(0,200).map(r=>'<tr>'+cols.map(c=>'<td>'+cell(r[c])+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
}
function render(res,label){
  if(!res.ok){
    const b=res.body||{};
    const msg=b.error==='activation_required'?'activation_required: '+(b.missing||[]).join(', '):(b.error||b.detail||('HTTP '+res.status));
    return '<div class="td-err">'+esc(msg)+'</div><div class="td-muted">correlation '+esc(res.cid)+'</div>';
  }
  const list=firstList(res.body);
  const inner=list?(list.length?table(list):'<div class="td-muted">Source reported no rows.</div>'):koreRender(res.body)+'<details class="kr-raw"><summary>raw payload</summary><pre>'+esc(JSON.stringify(res.body,null,2))+'</pre></details>';
  return inner+'<div class="td-muted">As reported by '+esc(label)+' · correlation '+esc(res.cid)+'</div>';
}
async function refresh(){
  const sr=await fetch(API+'sources',{credentials:'same-origin'});
  const sources=sr.ok?await sr.json():{};
  document.getElementById('td-sources').innerHTML=Object.entries(sources).map(([k,v])=>'<div class="td-card"><b>'+esc(k)+'</b><div class="td-muted">'+esc(v.label)+'</div><div class="'+(v.state==='configured'?'td-ok':'td-err')+'">'+esc(v.state)+(v.missing.length?': '+esc(v.missing.join(', ')):'')+'</div></div>').join('')||'<div class="td-err">Session required.</div>';
  const panels=document.getElementById('td-panels');
  panels.innerHTML=PANELS.map((p,i)=>'<div class="td-sec">'+esc(p[0])+'</div><div class="td-card" id="td-p'+i+'">Loading…</div>').join('');
  await Promise.all(PANELS.map(async(p,i)=>{
    const el=document.getElementById('td-p'+i);
    const s=sources[p[1]];
    if(s&&s.state!=='configured'){el.innerHTML='<div class="td-err">activation_required: '+esc(s.missing.join(', '))+'</div>';return;}
    try{el.innerHTML=render(await call(p[1],p[2]),s?s.label:p[1]);}catch(e){el.innerHTML='<div class="td-err">'+esc(e.message)+'</div>';}
  }));
  document.getElementById('td-updated').textContent='Fetched '+new Date().toISOString();
}
document.getElementById('td-refresh').addEventListener('click',refresh);
refresh();
setInterval(refresh,30000);
})();
</script>
"""
