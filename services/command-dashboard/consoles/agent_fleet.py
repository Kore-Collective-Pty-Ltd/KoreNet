"""Agent management + G.A.S. fleet view (OMEGA777 section 10). Read-only.

The registry is built from the declared sources of record:
``.github/agents/*.agent.md`` front matter (name, role, version, model, tool
grants as declared) and every ``config/fleet/*.option3.yaml`` entry that names
an agent (role, status, autonomy, posture modes, tier memberships). Live health
comes from KoreNet.API fleet endpoints through a signed same-origin proxy.

This console has no controls. Manifests, tool grants, RBAC scope, gate logic,
arming and the kill switch are changed only through reviewed PRs to the owner.
"""

from __future__ import annotations

import os
import re
import secrets
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from flask import Flask, Response, g, jsonify, request, session
from workflow_fabric import actor_assertion, sign

NAV = [("Operations", "Agent Fleet", "/agent-fleet")]

# Allow-listed KoreNet.API fleet reads (FleetController / FleetGovernanceController).
_HEALTH_PATHS = {
    "agents": "/api/v1/fleet/agents?status=all",
    "manifests": "/api/v1/fleet/manifests/health",
    "comms": "/api/v1/fleet/health",
}
_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
_FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*(\n|\Z)", re.S)
_POSTURE_KEYS = (
    "role",
    "status",
    "autonomy",
    "arming",
    "writes",
    "reportsTo",
    "delegatesTo",
    "stateChangeGate",
    "postureModes",
    "surface",
)
_MEMBERSHIP_KEYS = ("members", "delegatedAuthorities", "supports")


def _default_root() -> Path:
    parents = Path(__file__).resolve().parents
    return parents[3] if len(parents) > 3 else parents[0]


def _current_user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def _correlation() -> str:
    cid = request.headers.get("X-Correlation-Id", "")
    return cid if _CORRELATION.match(cid) else str(uuid.uuid4())


def _role(description: Any) -> str:
    text = " ".join(str(description or "").split())
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    return (m.group(1) if m else text)[:280]


def _walk_fleet_yaml(
    data: Any, rel: str, path: str, slugs: set, out: Dict[str, List[dict]]
) -> None:
    if isinstance(data, dict):
        slug = data.get("slug")
        agent_ref = data.get("agent")
        if not slug and isinstance(agent_ref, str):
            m = re.search(r"([a-z0-9\-]+)\.agent\.md$", agent_ref)
            slug = m.group(1) if m else None
        if isinstance(slug, str) and slug in slugs:
            declared = {k: data[k] for k in _POSTURE_KEYS if k in data}
            out[slug].append({"source": f"{rel}#{path or '/'}", "declared": declared})
        for key in _MEMBERSHIP_KEYS:
            members = data.get(key)
            if isinstance(members, list):
                for member in members:
                    if isinstance(member, str) and member in slugs:
                        out[member].append(
                            {
                                "source": f"{rel}#{path}.{key}".replace("#.", "#"),
                                "declared": {"listedIn": key},
                            }
                        )
        for key, value in data.items():
            _walk_fleet_yaml(
                value, rel, f"{path}.{key}" if path else str(key), slugs, out
            )
    elif isinstance(data, list):
        for i, item in enumerate(data):
            _walk_fleet_yaml(item, rel, f"{path}[{i}]", slugs, out)


def build_registry(root: Path) -> Dict[str, Any]:
    import yaml

    agents_dir = root / ".github" / "agents"
    fleet_dir = root / "config" / "fleet"
    errors: List[dict] = []
    agents: List[dict] = []
    for md in sorted(agents_dir.glob("*.agent.md")):
        rel = md.relative_to(root).as_posix()
        slug = md.name[: -len(".agent.md")]
        fm: dict = {}
        match = _FRONT_MATTER.match(md.read_text(encoding="utf-8"))
        if not match:
            errors.append({"source": rel, "error": "no front matter"})
        else:
            try:
                fm = yaml.safe_load(match.group(1)) or {}
            except yaml.YAMLError as exc:
                errors.append({"source": rel, "error": f"front matter: {exc}"[:300]})
        tools = fm.get("tools")
        agents.append(
            {
                "slug": slug,
                "name": fm.get("name") or slug,
                "role": _role(fm.get("description")),
                "version": fm.get("version"),
                "model": fm.get("model"),
                "file": rel,
                "grantsDeclared": tools is not None,
                "grants": [str(t) for t in tools] if isinstance(tools, list) else [],
                "posture": [],
            }
        )

    slugs = {a["slug"] for a in agents}
    by_slug: Dict[str, List[dict]] = {s: [] for s in slugs}
    fleet_posture: Dict[str, Any] = {}
    sources = [agents_dir.relative_to(root).as_posix() + "/*.agent.md"]
    for cfg in sorted(fleet_dir.glob("*.option3.yaml")):
        rel = cfg.relative_to(root).as_posix()
        sources.append(rel)
        try:
            data = yaml.safe_load(cfg.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            errors.append({"source": rel, "error": str(exc)[:300]})
            continue
        _walk_fleet_yaml(data, rel, "", slugs, by_slug)
        if not isinstance(data, dict):
            continue
        sp = data.get("sovereignPosture")
        if isinstance(sp, dict):
            fleet_posture[f"{rel}#sovereignPosture"] = {
                k: sp[k]
                for k in ("sovereigntyTier", "authority", "bypassesStateChangeGate")
                if k in sp
            }
        fleet = data.get("fleet")
        tier = (
            fleet.get("posture", {}).get("sovereigntyTier")
            if isinstance(fleet, dict) and isinstance(fleet.get("posture"), dict)
            else None
        )
        if isinstance(tier, dict):
            fleet_posture[f"{rel}#fleet.posture.sovereigntyTier"] = tier
        elif isinstance(fleet, dict) and isinstance(fleet.get("posture"), str):
            fleet_posture[f"{rel}#fleet.posture"] = fleet["posture"]
    for agent in agents:
        agent["posture"] = by_slug[agent["slug"]]
    return {
        "agents": agents,
        "count": len(agents),
        "fleetPosture": fleet_posture,
        "sources": sources,
        "errors": errors,
        "readOnly": True,
    }


def register(
    app: Flask,
    page,
    repo_root: Optional[str] = None,
    api_url: Optional[str] = None,
    api_key: Optional[str] = None,
    lick_key: Optional[str] = None,
    http: Optional[requests.Session] = None,
) -> None:
    client = http or requests.Session()

    def _cfg(explicit: Optional[str], env: str) -> str:
        return explicit if explicit is not None else os.getenv(env, "")

    @app.route("/agent-fleet")
    def agent_fleet_page():  # noqa: ANN202
        return page("Agent Fleet", "/agent-fleet", _BODY)

    @app.route("/api/agent-fleet/registry")
    def agent_fleet_registry():  # noqa: ANN202
        correlation = _correlation()
        if not _current_user():
            return jsonify({"error": "unauthorized"}), 401
        root_raw = _cfg(repo_root, "AGENT_FLEET_REPO_ROOT")
        root = Path(root_raw) if root_raw else _default_root()
        if (
            not (root / ".github" / "agents").is_dir()
            or not (root / "config" / "fleet").is_dir()
        ):
            return (
                jsonify(
                    {
                        "error": "activation_required",
                        "detail": "AGENT_FLEET_REPO_ROOT must point at a KoreNet checkout "
                        "containing .github/agents and config/fleet (the dashboard image copies "
                        "only services/command-dashboard)",
                        "correlationId": correlation,
                    }
                ),
                503,
            )
        try:
            import yaml  # noqa: F401
        except ImportError:
            return (
                jsonify(
                    {
                        "error": "activation_required",
                        "detail": "PyYAML is not installed in the dashboard image (pip package pyyaml)",
                        "correlationId": correlation,
                    }
                ),
                503,
            )
        body = build_registry(root)
        body["correlationId"] = correlation
        resp = jsonify(body)
        resp.headers["X-Correlation-Id"] = correlation
        return resp

    @app.route("/api/agent-fleet/health/<sub>")
    def agent_fleet_health(sub: str):  # noqa: ANN202
        correlation = _correlation()
        user = _current_user()
        if not user:
            return jsonify({"error": "unauthorized"}), 401
        if sub not in _HEALTH_PATHS:
            return jsonify({"error": "not_found"}), 404
        base = _cfg(api_url, "KORENET_API_URL").rstrip("/")
        if base.endswith("/api/v1"):
            base = base[: -len("/api/v1")]
        missing = [
            name
            for name, value in (
                ("KORENET_API_URL", base),
                ("KORENET_FLEET_API_KEY", _cfg(api_key, "KORENET_FLEET_API_KEY")),
                ("AGENT_FLEET_LICK_KEY", _cfg(lick_key, "AGENT_FLEET_LICK_KEY")),
            )
            if not value
        ]
        if missing:
            return (
                jsonify(
                    {
                        "error": "activation_required",
                        "detail": " and ".join(missing) + " must be configured",
                        "missing": missing,
                        "correlationId": correlation,
                    }
                ),
                503,
            )
        if not (user.get("email") or user.get("sub")):
            return (
                jsonify({"error": "unauthorized", "detail": "session has no subject"}),
                401,
            )
        path = _HEALTH_PATHS[sub]
        ts = str(int(time.time()))
        nonce = secrets.token_hex(16)
        actor = actor_assertion(user)
        headers = {
            "X-Api-Key": _cfg(api_key, "KORENET_FLEET_API_KEY"),
            "X-Kore-LICK-Signature": sign(
                _cfg(lick_key, "AGENT_FLEET_LICK_KEY"),
                "GET",
                path,
                ts,
                nonce,
                b"",
                actor,
            ),
            "X-Kore-LICK-Timestamp": ts,
            "X-Kore-LICK-Nonce": nonce,
            "X-Kore-Actor": actor,
            "X-Correlation-Id": correlation,
            "Accept": "application/json",
        }
        try:
            upstream = client.request("GET", base + path, headers=headers, timeout=15)
        except requests.RequestException:
            return (
                jsonify(
                    {
                        "error": "upstream_unreachable",
                        "upstream": "KoreNet.API " + path.split("?")[0],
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
.af-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:18px}
.af-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px;overflow-wrap:anywhere;font-size:12px}
.af-card b{display:block;font-size:20px}
.af-sec{margin:22px 0 8px;font-weight:600}
.af-t{width:100%;border-collapse:collapse;font-size:13px}
.af-t th,.af-t td{border-bottom:1px solid rgba(255,255,255,.08);padding:6px 8px;text-align:left;vertical-align:top}
.af-t code{font-size:11px}
.af-err{color:#ff8080}.af-ok{color:#7fd98a}.af-warn{color:#e6c35c}
.af-muted{opacity:.7;font-size:12px}
details summary{cursor:pointer}
#af-filter{width:100%;padding:6px;margin-bottom:8px;background:rgba(0,0,0,.25);color:inherit;border:1px solid rgba(255,255,255,.15);border-radius:4px}
</style>
<div class="af-card" style="margin-bottom:14px">Read-only view. Agent manifests, tool grants, RBAC scope, gate logic, arming and the kill switch are not editable here; they change only through owner-reviewed PRs.</div>
<div class="af-grid" id="af-summary"></div>
<div class="af-sec">Fleet posture (declared)</div>
<div class="af-grid" id="af-posture"></div>
<div class="af-sec">Live health (KoreNet.API)</div>
<div class="af-grid" id="af-health"></div>
<div class="af-sec">Agents</div>
<input id="af-filter" placeholder="Filter by name, slug, role or grant">
<table class="af-t"><thead><tr><th>Agent</th><th>Role</th><th>Posture (declared)</th><th>Grants (declared)</th><th>Health</th></tr></thead><tbody id="af-rows"></tbody></table>
<div class="af-sec">Sources</div>
<div id="af-sources" class="af-muted"></div>
<script>
(function(){
  const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const cid=()=>'af-'+(crypto.randomUUID?crypto.randomUUID():Date.now()+'-'+Math.random().toString(16).slice(2));
  async function get(path){
    const r=await fetch(path,{headers:{'X-Correlation-Id':cid(),'Accept':'application/json'},credentials:'same-origin'});
    let body={};try{body=await r.json();}catch(e){}
    return {status:r.status,body};
  }
  function state(res){
    const b=res.body||{};
    if(res.status===503&&b.error==='activation_required')return '<span class="af-warn">activation_required</span><br>'+esc(b.detail);
    if(res.status===502)return '<span class="af-err">unreachable</span> '+esc(b.upstream||'');
    if(res.status>=400)return '<span class="af-err">HTTP '+res.status+'</span> '+esc(b.error||b.detail||'');
    return null;
  }
  let registry=null, health={}, manifests={};
  function render(){
    if(!registry)return;
    const q=document.getElementById('af-filter').value.toLowerCase();
    const rows=registry.agents.filter(a=>!q||[a.slug,a.name,a.role].concat(a.grants).join(' ').toLowerCase().includes(q));
    document.getElementById('af-rows').innerHTML=rows.map(a=>{
      const posture=a.posture.length?a.posture.map(p=>'<div><code>'+esc(p.source)+'</code><br>'+Object.entries(p.declared).map(([k,v])=>esc(k)+': '+esc(typeof v==='object'?JSON.stringify(v):v)).join('<br>')+'</div>').join('<hr style="opacity:.15">'):'<span class="af-muted">inherits fleet posture</span>';
      const grants=!a.grantsDeclared?'<span class="af-muted">no tools key declared</span>':'<details><summary>'+a.grants.length+' declared</summary><code>'+a.grants.map(esc).join('<br>')+'</code></details>';
      const h=health[a.slug], m=manifests[a.slug];
      let hc='<span class="af-muted">no live record</span>';
      if(h||m){
        hc='';
        if(h)hc+='status: <span class="'+(h.status==='active'?'af-ok':'af-err')+'">'+esc(h.status)+'</span><br>heartbeat: '+esc(h.lastHeartbeat||'none');
        if(m)hc+=(hc?'<br>':'')+'manifest: <span class="'+(m.overallHealth==='healthy'?'af-ok':'af-err')+'">'+esc(m.overallHealth)+'</span>';
      }
      return '<tr><td><b>'+esc(a.name)+'</b><br><code>'+esc(a.slug)+'</code><br><span class="af-muted">'+esc(a.version||'')+' '+esc(a.model||'')+'</span></td><td>'+esc(a.role)+'</td><td>'+posture+'</td><td>'+grants+'</td><td>'+hc+'</td></tr>';
    }).join('')||'<tr><td colspan="5" class="af-muted">No agents match.</td></tr>';
  }
  async function loadRegistry(){
    const res=await get('/api/agent-fleet/registry');
    const s=state(res);
    if(s){document.getElementById('af-summary').innerHTML='<div class="af-card">Registry: '+s+'</div>';return;}
    registry=res.body;
    const withGrants=registry.agents.filter(a=>a.grantsDeclared).length;
    document.getElementById('af-summary').innerHTML=
      '<div class="af-card">Agents declared<b>'+registry.count+'</b></div>'+
      '<div class="af-card">With declared tool grants<b>'+withGrants+'</b></div>'+
      '<div class="af-card">Parse errors<b class="'+(registry.errors.length?'af-err':'af-ok')+'">'+registry.errors.length+'</b>'+registry.errors.map(e=>esc(e.source)+': '+esc(e.error)).join('<br>')+'</div>';
    document.getElementById('af-posture').innerHTML=Object.entries(registry.fleetPosture).map(([k,v])=>'<div class="af-card"><code>'+esc(k)+'</code><br>'+esc(typeof v==='object'?JSON.stringify(v):v)+'</div>').join('')||'<div class="af-card af-muted">No fleet posture block found.</div>';
    document.getElementById('af-sources').innerHTML=registry.sources.map(s=>'<code>'+esc(s)+'</code>').join('<br>');
    render();
  }
  async function loadHealth(){
    const [ag,mf,cm]=await Promise.all(['agents','manifests','comms'].map(s=>get('/api/agent-fleet/health/'+s)));
    const cards=[];
    const sa=state(ag);
    if(sa)cards.push('<div class="af-card">Agent heartbeats: '+sa+'</div>');
    else{(ag.body.agents||[]).forEach(a=>health[a.shortName]=a);cards.push('<div class="af-card">Active (API registry)<b>'+esc(ag.body.activeCount)+' / '+esc(ag.body.totalCount)+'</b></div>');}
    const sm=state(mf);
    if(sm)cards.push('<div class="af-card">Manifest health: '+sm+'</div>');
    else{const list=mf.body.agents||mf.body.agentHealth||[];list.forEach(a=>manifests[a.shortName]=a);cards.push('<div class="af-card">Manifests healthy<b>'+list.filter(a=>a.overallHealth==='healthy').length+' / '+list.length+'</b></div>');}
    if(cm.status===503&&cm.body&&cm.body.failClosed)cards.push('<div class="af-card">Comms plane<b class="af-err">'+esc(cm.body.overallStatus||'fail-closed')+'</b></div>');
    else{const sc=state(cm);cards.push('<div class="af-card">Comms plane'+(sc?': '+sc:'<b class="af-ok">'+esc(cm.body.overallStatus)+'</b>')+'</div>');}
    document.getElementById('af-health').innerHTML=cards.join('');
    render();
  }
  document.getElementById('af-filter').addEventListener('input',render);
  loadRegistry();loadHealth();
})();
</script>
"""
