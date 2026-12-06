"""Omega Command desk: end-state, capability registry, MQSGA and evidence surfaces.

Read-only. The browser calls the same-origin proxy at ``/api/omega-command/<source>/<path>``;
this layer requires a portal session, allows only GET on allow-listed upstream paths,
LICK-signs every call with the operator identity in ``X-Kore-Actor`` and tags it with an
``X-Correlation-Id``. Upstream responses are shown exactly as the OmegaOmega portal
reports them.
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

    @app.route("/api/omega-command/<source>/<path:sub>", methods=["GET"])
    def omega_command_proxy(source: str, sub: str):  # noqa: ANN202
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
.oc-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-bottom:18px}
.oc-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px;overflow:auto;min-width:0;overflow-wrap:anywhere}
.oc-sec{margin:22px 0 8px;font-weight:600}
.oc-ok{color:#3fb950}.oc-err{color:#f85149}.oc-muted{color:#8b949e;font-size:12px}
.oc-btn{padding:6px 12px;border-radius:6px;border:1px solid rgba(255,255,255,.2);background:transparent;color:inherit;cursor:pointer}
pre.oc-pre{white-space:pre-wrap;font-size:12px;margin:0}
</style>
<div class="oc-card" style="margin-bottom:14px">
  <b>Read-only desk.</b> Omega end-state evaluation, capability registry, MQSGA audits,
  evidence, remediation queue and lights-on status are shown exactly as the
  OmegaOmega portal reports them.
  <div style="margin-top:8px">
    <button class="oc-btn" id="oc-refresh">Refresh</button>
    <span class="oc-muted" id="oc-updated"></span>
  </div>
</div>
<div class="oc-sec">Capability dossier</div>
<div class="oc-card" style="margin-bottom:14px">
  <input id="oc-dossier-id" placeholder="catalogue id — e.g. OMEGA-A17" style="padding:6px 10px;border-radius:6px;border:1px solid rgba(255,255,255,.2);background:transparent;color:inherit;width:260px">
  <button class="oc-btn" id="oc-dossier-go">Fetch dossier</button>
  <div id="oc-dossier-out" style="margin-top:10px"></div>
</div>
<div class="oc-sec">Sources</div>
<div class="oc-grid" id="oc-sources"></div>
<div id="oc-panels"></div>
<script>
(function(){
const API='/api/omega-command/';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const PANELS=[
 ['Capability Registry','omega/catalogue'],
 ['End-State Evaluation','omega/endstate'],
 ['End-State Meta','omega/endstate/meta'],
 ['Integration Graph','omega/graph'],
 ['External Blockers','omega/blockers'],
 ['MQSGA Audits','omega/mqsga/audits'],
 ['Evidence Store','omega/evidence'],
 ['Remediation Queue','omega/remediation'],
 ['Lights-On','omega/lights'],
 ['QUEST Hyperledger State','quest-hyperledger/state'],
];
let sources={};
async function call(path){
  const r=await fetch(API+'omega-portal/'+path,{headers:{'X-Correlation-Id':crypto.randomUUID()},credentials:'same-origin'});
  const t=await r.text();let j=t;try{j=JSON.parse(t);}catch(e){}
  return {ok:r.ok,status:r.status,body:j,cid:r.headers.get('X-Correlation-Id')};
}
function render(res){
  return korePanel(res);
}
async function refresh(){
  const sr=await fetch(API+'sources',{credentials:'same-origin'});
  sources=sr.ok?await sr.json():{};
  document.getElementById('oc-sources').innerHTML=Object.entries(sources).map(([k,v])=>'<div class="oc-card"><b>'+esc(k)+'</b><div class="oc-muted">'+esc(v.label)+'</div><div class="'+(v.state==='configured'?'oc-ok':'oc-err')+'">'+esc(v.state)+(v.missing.length?': '+esc(v.missing.join(', ')):'')+'</div></div>').join('')||'<div class="oc-err">Session required.</div>';
  const panels=document.getElementById('oc-panels');
  panels.innerHTML=PANELS.map((p,i)=>'<div class="oc-sec">'+esc(p[0])+'</div><div class="oc-card" id="oc-p'+i+'">Loading…</div>').join('');
  await Promise.all(PANELS.map(async(p,i)=>{
    const el=document.getElementById('oc-p'+i);
    const s=sources['omega-portal'];
    if(s&&s.state!=='configured'){el.innerHTML='<div class="oc-err">activation_required: '+esc(s.missing.join(', '))+'</div>';return;}
    try{el.innerHTML=render(await call(p[1]));}catch(e){el.innerHTML='<div class="oc-err">'+esc(e.message)+'</div>';}
  }));
  document.getElementById('oc-updated').textContent='Fetched '+new Date().toISOString();
}
document.getElementById('oc-dossier-go').addEventListener('click',async()=>{
  const id=document.getElementById('oc-dossier-id').value.trim();
  const out=document.getElementById('oc-dossier-out');
  if(!/^[A-Za-z0-9_.:\-]{1,128}$/.test(id)){out.innerHTML='<div class="oc-err">Enter a valid catalogue id.</div>';return;}
  out.innerHTML='Loading…';
  try{out.innerHTML=korePanel(await call('omega/endstate/'+encodeURIComponent(id)));}catch(e){out.innerHTML='<div class="oc-err">'+esc(e.message)+'</div>';}
});
document.getElementById('oc-refresh').addEventListener('click',refresh);
refresh();
setInterval(refresh,30000);
})();
</script>
"""
