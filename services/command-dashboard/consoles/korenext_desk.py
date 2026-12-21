"""KoreNext desk (OMEGA777 KoreOS/KoreNext): UETR / KoreID search and sync status.

Read-only. The browser calls the same-origin proxy at ``/api/korenext-desk/<source>/<path>``;
this layer requires a portal session, allows only GET on allow-listed upstream paths,
LICK-signs every call with the operator identity in ``X-Kore-Actor`` and tags it with an
``X-Correlation-Id``. Upstream responses are shown exactly as the source reports them.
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

NAV = [("Operations", "KoreNext Desk", "/korenext-desk")]

LICK_KEY_ENV = "KORENEXT_DESK_LICK_KEY"

SOURCES: Dict[str, dict] = {
    "korenext": {
        "url_env": "KORENEXT_URL",
        "label": "KoreNext.Module (KoreNextUetrSearchController)",
        "paths": {
            "api/v1/korenext/uetr/sync-status/ledger",
            "api/v1/korenext/uetr/sync-status/rail",
            "api/v1/korenext/uetr/sync-status/topology",
            "api/v1/korenext/uetr/sync-status/uetr",
            "api/v1/korenext/uetr/sync-status/uv",
            "health",
            "health/ready",
        },
        "patterns": (
            "api/v1/korenext/uetr/search/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
            "api/v1/korenext/uetr/search-by-kore-id/[A-Za-z0-9_.:-]{1,64}",
        ),
    }
}

_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")


def _current_user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def _missing(src: dict, env: Dict[str, str]) -> list:
    return [n for n in (src["url_env"], LICK_KEY_ENV) if not env.get(n, "").strip()]


def _allowed(src: dict, sub: str) -> bool:
    return sub in src["paths"] or any(
        re.fullmatch(p, sub) for p in src.get("patterns", ())
    )


def register(
    app: Flask,
    page: Callable[[str, str, str], str],
    env: Optional[Dict[str, str]] = None,
    http: Optional[requests.Session] = None,
) -> None:
    cfg = env if env is not None else os.environ
    client = http or requests.Session()

    @app.route("/korenext-desk")
    def korenext_desk_page():  # noqa: ANN202
        return page("KoreNext Desk", "/korenext-desk", _BODY)

    @app.route("/api/korenext-desk/sources")
    def korenext_desk_sources():  # noqa: ANN202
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

    @app.route("/api/korenext-desk/<source>/<path:sub>", methods=["GET"])
    def korenext_desk_proxy(source: str, sub: str):  # noqa: ANN202
        user = _current_user()
        if not user or not (user.get("email") or user.get("sub")):
            return jsonify({"error": "unauthorized"}), 401
        src = SOURCES.get(source)
        if src is None or not _allowed(src, sub):
            return jsonify({"error": "not_found"}), 404
        if request.args:
            return (
                jsonify(
                    {"error": "bad_query", "detail": "query parameters are not allowed"}
                ),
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
            "X-Kore-LICK-Signature": sign(
                cfg[LICK_KEY_ENV], "GET", path, ts, nonce, b"", actor
            ),
            "X-Kore-LICK-Timestamp": ts,
            "X-Kore-LICK-Nonce": nonce,
            "X-Kore-Actor": actor,
            "X-Correlation-Id": correlation,
        }
        try:
            upstream = client.request(
                "GET",
                cfg[src["url_env"]].strip().rstrip("/") + path,
                headers=headers,
                timeout=15,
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
.rd-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-bottom:18px}
.rd-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px;overflow:auto;min-width:0;overflow-wrap:anywhere}
.rd-sec{margin:22px 0 8px;font-weight:600}
.rd-ok{color:#3fb950}.rd-err{color:#f85149}.rd-muted{color:#8b949e;font-size:12px}
.rd-btn{padding:6px 12px;border-radius:6px;border:1px solid rgba(255,255,255,.2);background:transparent;color:inherit;cursor:pointer}
.rd-btn[disabled]{opacity:.45;cursor:not-allowed}
.rd-in{padding:6px;background:#0d1117;color:#e6edf3;border:1px solid #30363d;border-radius:6px;min-width:280px}
pre.rd-pre{white-space:pre-wrap;font-size:12px;margin:0}
</style>
<div class="rd-card" style="margin-bottom:14px">
  <b>Read-only desk.</b> UETR / KoreID lookups and sync status are shown exactly as KoreNext reports them.
  <div style="margin-top:8px">
    <button class="rd-btn" disabled title="Batch search is a POST endpoint and is not exposed by this read-only desk.">Batch search (disabled)</button>
    <button class="rd-btn" id="rd-refresh">Refresh</button>
    <span class="rd-muted" id="rd-updated"></span>
  </div>
</div>
<div class="rd-sec">Search</div>
<div class="rd-card"><input class="rd-in" id="rd-q" placeholder="UETR (UUID) or KoreID" maxlength="64"> <button class="rd-btn" id="rd-search">Search</button><div id="rd-result" style="margin-top:8px"></div></div>
<div class="rd-sec">Sources</div>
<div class="rd-grid" id="rd-sources"></div>
<div id="rd-panels"></div>
<script>
(function(){
const API='/api/korenext-desk/';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const PANELS=[['Readiness', 'korenext', 'health/ready'], ['UETR sync', 'korenext', 'api/v1/korenext/uetr/sync-status/uetr'], ['UV sync', 'korenext', 'api/v1/korenext/uetr/sync-status/uv'], ['Rail sync', 'korenext', 'api/v1/korenext/uetr/sync-status/rail'], ['Ledger sync', 'korenext', 'api/v1/korenext/uetr/sync-status/ledger'], ['Topology sync', 'korenext', 'api/v1/korenext/uetr/sync-status/topology']];
let sources={};
async function call(src,path){
  const r=await fetch(API+src+'/'+path,{headers:{'X-Correlation-Id':crypto.randomUUID()},credentials:'same-origin'});
  const t=await r.text();let j=t;try{j=JSON.parse(t);}catch(e){}
  return {ok:r.ok,status:r.status,body:j,cid:r.headers.get('X-Correlation-Id')};
}
function render(res,label){
  const b=res.body;
  if(!res.ok&&b&&b.error==='activation_required')return '<div class="rd-err">activation_required: '+esc((b.missing||[]).join(', '))+'</div>';
  const head=res.ok?'':'<div class="rd-err">HTTP '+esc(res.status)+(b&&b.error?' '+esc(b.error):'')+'</div>';
  return head+koreRender(b)+'<details class="kr-raw"><summary>raw payload</summary><pre>'+esc(JSON.stringify(b,null,2))+'</pre></details><div class="rd-muted">As reported by '+esc(label)+' · correlation '+esc(res.cid)+'</div>';
}
async function show(el,src,path){
  const s=sources[src];
  if(s&&s.state!=='configured'){el.innerHTML='<div class="rd-err">activation_required: '+esc(s.missing.join(', '))+'</div>';return;}
  try{el.innerHTML=render(await call(src,path),s?s.label:src);}catch(e){el.innerHTML='<div class="rd-err">'+esc(e.message)+'</div>';}
}
async function refresh(){
  const sr=await fetch(API+'sources',{credentials:'same-origin'});
  sources=sr.ok?await sr.json():{};
  document.getElementById('rd-sources').innerHTML=Object.entries(sources).map(([k,v])=>'<div class="rd-card"><b>'+esc(k)+'</b><div class="rd-muted">'+esc(v.label)+'</div><div class="'+(v.state==='configured'?'rd-ok':'rd-err')+'">'+esc(v.state)+(v.missing.length?': '+esc(v.missing.join(', ')):'')+'</div></div>').join('')||'<div class="rd-err">Session required.</div>';
  const panels=document.getElementById('rd-panels');
  panels.innerHTML=PANELS.map((p,i)=>'<div class="rd-sec">'+esc(p[0])+'</div><div class="rd-card" id="rd-p'+i+'">Loading…</div>').join('');
  await Promise.all(PANELS.map((p,i)=>show(document.getElementById('rd-p'+i),p[1],p[2])));
  document.getElementById('rd-updated').textContent='Fetched '+new Date().toISOString();
}
const UETR=/^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/, KID=/^[A-Za-z0-9_.:-]{1,64}$/;
document.getElementById('rd-search').addEventListener('click',async()=>{
  const q=document.getElementById('rd-q').value.trim(), el=document.getElementById('rd-result');
  if(!sources.korenext){const sr=await fetch(API+'sources',{credentials:'same-origin'});sources=sr.ok?await sr.json():{};}
  if(UETR.test(q))return show(el,'korenext','api/v1/korenext/uetr/search/'+q);
  if(KID.test(q))return show(el,'korenext','api/v1/korenext/uetr/search-by-kore-id/'+encodeURIComponent(q));
  el.innerHTML='<div class="rd-err">Enter a UETR (UUID) or a KoreID (letters, digits, . _ : -).</div>';
});
document.getElementById('rd-refresh').addEventListener('click',refresh);
refresh();
setInterval(refresh,30000);
})();
</script>
"""
