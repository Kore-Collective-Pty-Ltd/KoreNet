"""K-ALEF desk: agent registry, participation, learning/evaluation status.

Read-only. The browser calls the same-origin proxy at ``/api/kalef-desk/<source>/<path>``;
this layer requires a portal session, allows only GET on allow-listed upstream paths,
LICK-signs every call with the operator identity in ``X-Kore-Actor`` and tags it with an
``X-Correlation-Id``. Upstream responses are shown exactly as K-ALEF reports them.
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

SOURCES: Dict[str, dict] = {
    "kalef": {
        "url_env": "KALEF_URL",
        "label": "K-ALEF (agent registry / learning / evaluation)",
        "paths": {
            "health",
            "api/v1/agents",
            "api/v1/registry/participation",
        },
        "patterns": (
            "api/v1/agents/[A-Za-z0-9_.:-]{1,128}",
            "api/v1/agents/[A-Za-z0-9_.:-]{1,128}/capabilities",
            "api/v1/agents/[A-Za-z0-9_.:-]{1,128}/learning-status",
            "api/v1/agents/[A-Za-z0-9_.:-]{1,128}/evaluation-status",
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

    @app.route("/api/kalef-desk/<source>/<path:sub>", methods=["GET"])
    def kalef_desk_proxy(source: str, sub: str):  # noqa: ANN202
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
.kd-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-bottom:18px}
.kd-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px;overflow:auto;min-width:0;overflow-wrap:anywhere}
.kd-sec{margin:22px 0 8px;font-weight:600}
.kd-ok{color:#3fb950}.kd-err{color:#f85149}.kd-muted{color:#8b949e;font-size:12px}
.kd-btn{padding:6px 12px;border-radius:6px;border:1px solid rgba(255,255,255,.2);background:transparent;color:inherit;cursor:pointer}
</style>
<div class="kd-card" style="margin-bottom:14px">
  <b>Read-only desk.</b> K-ALEF agent registry, participation roster,
  capabilities, learning and evaluation status are shown exactly as the
  K-ALEF service reports them.
  <div style="margin-top:8px">
    <button class="kd-btn" id="kd-refresh">Refresh</button>
    <span class="kd-muted" id="kd-updated"></span>
  </div>
</div>
<div class="kd-sec">Sources</div>
<div class="kd-grid" id="kd-sources"></div>
<div id="kd-panels"></div>
<div class="kd-sec">Agent status lookup</div>
<div class="kd-card">
  <input id="kd-agent-id" placeholder="agent id" style="padding:6px 10px;border-radius:6px;border:1px solid rgba(255,255,255,.2);background:transparent;color:inherit;width:280px">
  <button class="kd-btn" id="kd-agent-go">Fetch status</button>
  <div id="kd-agent-out" style="margin-top:10px"></div>
</div>
<script>
(function(){
const API='/api/kalef-desk/';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const PANELS=[
 ['Service Health','health'],
 ['Agent Registry','api/v1/agents'],
 ['Registry Participation','api/v1/registry/participation'],
];
let sources={};
async function call(path){
  const r=await fetch(API+'kalef/'+path,{headers:{'X-Correlation-Id':crypto.randomUUID()},credentials:'same-origin'});
  const t=await r.text();let j=t;try{j=JSON.parse(t);}catch(e){}
  return {ok:r.ok,status:r.status,body:j,cid:r.headers.get('X-Correlation-Id')};
}
async function refresh(){
  const sr=await fetch(API+'sources',{credentials:'same-origin'});
  sources=sr.ok?await sr.json():{};
  document.getElementById('kd-sources').innerHTML=Object.entries(sources).map(([k,v])=>'<div class="kd-card"><b>'+esc(k)+'</b><div class="kd-muted">'+esc(v.label)+'</div><div class="'+(v.state==='configured'?'kd-ok':'kd-err')+'">'+esc(v.state)+(v.missing.length?': '+esc(v.missing.join(', ')):'')+'</div></div>').join('')||'<div class="kd-err">Session required.</div>';
  const panels=document.getElementById('kd-panels');
  panels.innerHTML=PANELS.map((p,i)=>'<div class="kd-sec">'+esc(p[0])+'</div><div class="kd-card" id="kd-p'+i+'">Loading…</div>').join('');
  await Promise.all(PANELS.map(async(p,i)=>{
    const el=document.getElementById('kd-p'+i);
    const s=sources['kalef'];
    if(s&&s.state!=='configured'){el.innerHTML='<div class="kd-err">activation_required: '+esc(s.missing.join(', '))+'</div>';return;}
    try{el.innerHTML=korePanel(await call(p[1]));}catch(e){el.innerHTML='<div class="kd-err">'+esc(e.message)+'</div>';}
  }));
  document.getElementById('kd-updated').textContent='Fetched '+new Date().toISOString();
}
document.getElementById('kd-agent-go').addEventListener('click',async()=>{
  const id=document.getElementById('kd-agent-id').value.trim();
  const out=document.getElementById('kd-agent-out');
  if(!/^[A-Za-z0-9_.:\-]{1,128}$/.test(id)){out.innerHTML='<div class="kd-err">Enter a valid agent id.</div>';return;}
  out.innerHTML='Loading…';
  try{
    const parts=await Promise.all([
      call('api/v1/agents/'+encodeURIComponent(id)),
      call('api/v1/agents/'+encodeURIComponent(id)+'/capabilities'),
      call('api/v1/agents/'+encodeURIComponent(id)+'/learning-status'),
      call('api/v1/agents/'+encodeURIComponent(id)+'/evaluation-status'),
    ]);
    const labels=['Agent','Capabilities','Learning status','Evaluation status'];
    out.innerHTML=parts.map((r,i)=>'<div class="kd-sec">'+labels[i]+'</div>'+korePanel(r)).join('');
  }catch(e){out.innerHTML='<div class="kd-err">'+esc(e.message)+'</div>';}
});
document.getElementById('kd-refresh').addEventListener('click',refresh);
refresh();
setInterval(refresh,30000);
})();
</script>
"""
