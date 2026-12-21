# -*- coding: utf-8 -*-
"""Live domain views for KoreNet Commandos pages.

Every page renders the real state of its in-cluster upstream: reachability,
the actual health payload, the upstream's OpenAPI GET surface, and
fetch-on-demand JSON through a server-side GET proxy. Nothing is synthetic —
unreachable upstreams are reported as unreachable.

``body(key)`` emits the shared page fragment; ``register(app)`` mounts the
session-gated JSON endpoints the fragments call.
"""
from __future__ import annotations

import html
import json
import os
import re
from typing import Any, Dict, List, Optional

import requests
from flask import Flask, g, jsonify, request, session

DOMAINS: Dict[str, Dict[str, Any]] = {
    "registry": {
        "title": "Service Registry",
        "env": "REGISTRY_API_URL",
        "default": "http://korenet-infrastructure-fastapi:8000",
    },
    "deployments": {
        "title": "Deployments",
        "env": "DEPLOYMENTS_API_URL",
        "default": "http://korenet-infrastructure-fastapi:8000",
    },
    "treasury": {
        "title": "Treasury",
        "env": "TREASURY_URL",
        "default": "http://koretreasury",
        "featured": ["/api/v1/treasury-mirror/snapshot"],
    },
    "corridors": {
        "title": "Corridors",
        "env": "CORRIDOR_URL",
        "default": "http://corridor",
    },
    "nostro": {
        "title": "Nostro / Vostro",
        "env": "NOSTRO_URL",
        "default": "http://nostro",
    },
    "escrow": {
        "title": "Escrow",
        "env": "ESCROW_URL",
        "default": "http://escrow",
    },
    "rails": {
        "title": "Payment Rails",
        "env": "RAILS_URL",
        "default": "http://korenet-rails",
    },
    "sentinel": {
        "title": "Sentinel",
        "env": "SENTINEL_API_URL",
        "default": "http://sentinel-api",
    },
    "watchdog": {
        "title": "Watchdog",
        "env": "WATCHDOG_URL",
        "default": "http://watchdog",
    },
    "alerts": {
        "title": "Alerts",
        "env": "ALERTS_URL",
        "default": "http://watchdog",
    },
    "blockchain": {
        "title": "Blockchain",
        "env": "KORECHAIN_API_URL",
        "default": "http://korechain-api:8080",
    },
    "mesh": {
        "title": "Global Mesh",
        "env": "GLOBALMESH_URL",
        "default": "http://globalmesh",
    },
    "bridges": {
        "title": "Bridges",
        "env": "BRIDGES_URL",
        "default": "http://korebridge",
    },
    "gateways": {
        "title": "Gateways",
        "env": "GATEWAYS_URL",
        "default": "http://bank-core-gateway",
    },
    "reconcile": {
        "title": "Reconciliation",
        "env": "NOSTRO_RECONCILE_URL",
        "default": "http://nostro-reconcile:8080",
    },
}

_PROBE_PATHS = ("/health", "/healthz", "/health/ready", "/ready", "/")
_HTTP = requests.Session()
_TIMEOUT = 6
_FETCH_TIMEOUT = 12
_MAX_FETCH = 200_000
_PATH_RE = re.compile(r"^/[A-Za-z0-9._~!$&'()*+,;=:@%?/-]{0,399}$")


def _user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def _base(key: str) -> str:
    spec = DOMAINS[key]
    return (os.environ.get(spec["env"], "").strip() or spec["default"]).rstrip("/")


def _health(key: str) -> Dict[str, Any]:
    base = _base(key)
    for path in _PROBE_PATHS:
        try:
            resp = _HTTP.get(base + path, timeout=_TIMEOUT)
        except requests.RequestException:
            continue
        if resp.status_code >= 500:
            continue
        payload: Any = None
        text: Optional[str] = None
        try:
            payload = resp.json()
        except ValueError:
            text = resp.text[:1500]
        return {"path": path, "status": resp.status_code, "json": payload, "text": text}
    return {"path": None, "status": None}


def _openapi_gets(key: str) -> List[Dict[str, str]]:
    try:
        resp = _HTTP.get(_base(key) + "/openapi.json", timeout=_TIMEOUT)
    except requests.RequestException:
        return []
    if resp.status_code != 200:
        return []
    try:
        spec = resp.json()
    except ValueError:
        return []
    out: List[Dict[str, str]] = []
    for path, ops in (spec.get("paths") or {}).items():
        if isinstance(ops, dict) and isinstance(ops.get("get"), dict):
            op = ops["get"]
            out.append(
                {
                    "path": path,
                    "summary": op.get("summary") or op.get("operationId") or "",
                }
            )
        if len(out) >= 80:
            break
    return out


def status(key: str, *, deep: bool = True) -> Dict[str, Any]:
    spec = DOMAINS[key]
    health = _health(key)
    out: Dict[str, Any] = {
        "key": key,
        "title": spec["title"],
        "urlEnv": spec["env"],
        "base": _base(key),
        "reachable": health.get("status") is not None,
        "probe": health,
        "featured": spec.get("featured", []),
    }
    if deep and out["reachable"]:
        out["openapi_gets"] = _openapi_gets(key)
    return out


def fetch_path(key: str, path: str) -> Dict[str, Any]:
    if key not in DOMAINS:
        return {"error": "unknown_domain"}
    if not _PATH_RE.fullmatch(path) or ".." in path:
        return {"error": "bad_path"}
    url = _base(key) + path
    try:
        resp = _HTTP.get(url, timeout=_FETCH_TIMEOUT, stream=True)
    except requests.RequestException as exc:
        return {"error": "upstream_unreachable", "detail": str(exc)[:200]}
    chunks: List[bytes] = []
    total = 0
    truncated = False
    for chunk in resp.iter_content(65536):
        total += len(chunk)
        if total > _MAX_FETCH:
            truncated = True
            break
        chunks.append(chunk)
    body = b"".join(chunks).decode("utf-8", "replace")
    payload: Any = None
    try:
        payload = json.loads(body)
    except ValueError:
        pass
    return {
        "url": url,
        "status": resp.status_code,
        "contentType": resp.headers.get("Content-Type", ""),
        "json": payload,
        "text": body[:4000] if payload is None else None,
        "truncated": truncated,
    }


def register(app: Flask) -> None:
    @app.route("/api/commandos/domains")
    def _domains():  # noqa: ANN202
        if not _user():
            return jsonify({"error": "unauthorized"}), 401
        return jsonify({k: status(k, deep=False) for k in DOMAINS})

    @app.route("/api/commandos/domain/<key>")
    def _domain(key: str):  # noqa: ANN202
        if not _user():
            return jsonify({"error": "unauthorized"}), 401
        if key not in DOMAINS:
            return jsonify({"error": "unknown_domain"}), 404
        return jsonify(status(key))

    @app.route("/api/commandos/domain/<key>/fetch")
    def _domain_fetch(key: str):  # noqa: ANN202
        if not _user():
            return jsonify({"error": "unauthorized"}), 401
        result = fetch_path(key, request.args.get("path", ""))
        if "error" in result:
            return jsonify(result), 502
        return jsonify(result)


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def body(key: str, *, note: str = "") -> str:
    """Page fragment: live upstream view for one domain."""
    if key not in DOMAINS:
        raise KeyError(key)
    return _PAGE_JS + (
        '<div id="dv" data-domain="' + _esc(key) + '">'
        '<div class="card"><h2 id="dv-head">Live upstream <span class="badge badge-expert" id="dv-state">probing…</span></h2>'
        '<div id="dv-meta" class="oc-muted"></div>'
        '<div id="dv-health" style="margin-top:12px"></div></div>'
        '<div class="card" id="dv-featured-card" style="display:none;margin-top:20px"><h2>Live data</h2><div id="dv-featured"></div></div>'
        '<div class="card" id="dv-api-card" style="display:none;margin-top:20px"><h2>Upstream GET endpoints</h2><div id="dv-apis"></div>'
        '<div id="dv-out" style="margin-top:14px"></div></div></div>'
        + ('<div class="card" style="margin-top:20px">' + note + "</div>" if note else "")
        + "<script>initDomainView(document.getElementById('dv').dataset.domain)</script>"
    )


def all_status_body() -> str:
    """Page fragment: live reachability matrix across all domains."""
    return _PAGE_JS + (
        '<div class="card"><h2>Live upstream matrix</h2>'
        '<table><thead><tr><th>Domain</th><th>Upstream</th><th>Probe</th><th>HTTP</th><th>State</th></tr></thead>'
        '<tbody id="dv-matrix"></tbody></table></div>'
        "<script>initDomainMatrix()</script>"
    )


def dashboard_strip() -> str:
    """Compact live-status strip for the landing page."""
    return (
        '<div class="card" style="margin-bottom:20px"><h2>Live upstream status '
        '<span class="badge badge-expert" id="dv-count">probing…</span></h2>'
        '<div id="dv-strip" class="svc-grid"></div></div>'
        + _PAGE_JS
        + "<script>initDomainStrip()</script>"
    )


_PAGE_JS = """<script>
function dvEsc(s){const d=document.createElement('div');d.textContent=String(s);return d.innerHTML}
function dvJson(v){
 if(v===null||v===undefined)return '<span style="color:#5a7a9e">null</span>';
 if(typeof v!=='object')return '<span style="color:#e6edf3">'+dvEsc(JSON.stringify(v))+'</span>';
 if(Array.isArray(v)){
  if(!v.length)return '<span style="color:#5a7a9e">[]</span>';
  if(typeof v[0]!=='object'||v[0]===null)return '<div class="q-metric"><span class="q-val">'+dvEsc(v.slice(0,30).join(', '))+(v.length>30?' …':'')+'</span></div>';
  const cols=[...new Set(v.slice(0,25).flatMap(o=>Object.keys(o)))].slice(0,8);
  let h='<table><thead><tr>'+cols.map(c=>'<th>'+dvEsc(c)+'</th>').join('')+'</tr></thead><tbody>';
  v.slice(0,25).forEach(o=>{h+='<tr>'+cols.map(c=>'<td style="font-size:11px">'+dvEsc(o[c]===undefined?'':(typeof o[c]==='object'?JSON.stringify(o[c]):o[c]))+'</td>').join('')+'</tr>'});
  return h+'</tbody></table><div style="font-size:10px;color:#5a7a9e;margin-top:6px">'+Math.min(v.length,25)+' of '+v.length+' rows</div>';
 }
 const ks=Object.keys(v);
 if(!ks.length)return '<span style="color:#5a7a9e">{}</span>';
 return ks.slice(0,40).map(k=>'<div class="q-metric"><span class="q-label">'+dvEsc(k)+'</span><span class="q-val">'+dvJson(v[k])+'</span></div>').join('');
}
async function dvCall(u){const r=await fetch(u,{headers:{'Accept':'application/json'}});return r.json()}
async function dvFetch(key,path,out){
 out.innerHTML='<div style="color:#5a7a9e">fetching '+dvEsc(path)+'…</div>';
 const d=await dvCall('/api/commandos/domain/'+key+'/fetch?path='+encodeURIComponent(path));
 let h='<div class="q-metric"><span class="q-label">GET '+dvEsc(path)+'</span><span class="q-val '+(d.status===200?'q-green':(d.status?'q-gold':'q-red'))+'">'+(d.status||d.error||'ERR')+'</span></div>';
 if(d.json!==null&&d.json!==undefined)h+=dvJson(d.json);else if(d.text)h+='<pre style="font-size:11px;color:#9aa4b2;white-space:pre-wrap;max-height:300px;overflow:auto">'+dvEsc(d.text)+'</pre>';
 if(d.truncated)h+='<div style="font-size:10px;color:#ffd700">response truncated at 200KB</div>';
 out.innerHTML=h;
}
async function initDomainView(key){
 const head=document.getElementById('dv-state'),meta=document.getElementById('dv-meta'),hd=document.getElementById('dv-health');
 const d=await dvCall('/api/commandos/domain/'+key);
 if(d.error){hd.innerHTML='<div style="color:#ff4444">'+dvEsc(d.error)+'</div>';return}
 const live=d.reachable&&d.probe.status<500;
 head.textContent=live?(d.probe.status<400?'LIVE':'DEGRADED'):'UNREACHABLE';
 head.className='badge '+(live&&d.probe.status<400?'badge-live':'badge-warn');
 meta.innerHTML='<div class="q-metric"><span class="q-label">Upstream</span><span class="q-val" style="color:#8ab4f8">'+dvEsc(d.base)+'</span></div>'
  +'<div class="q-metric"><span class="q-label">Override env</span><span class="q-val">'+dvEsc(d.urlEnv)+'</span></div>'
  +'<div class="q-metric"><span class="q-label">Probe</span><span class="q-val">'+(d.probe.path?dvEsc(d.probe.path)+' → HTTP '+d.probe.status:'no response on '+dvEsc(d.base))+'</span></div>';
 if(d.probe.json!==null&&d.probe.json!==undefined)hd.innerHTML='<h2 style="margin-top:14px">Health payload</h2>'+dvJson(d.probe.json);
 else if(d.probe.text)hd.innerHTML='<pre style="font-size:11px;color:#9aa4b2;white-space:pre-wrap;max-height:200px;overflow:auto;margin-top:14px">'+dvEsc(d.probe.text)+'</pre>';
 const out=document.getElementById('dv-out');
 if(d.featured&&d.featured.length){
  document.getElementById('dv-featured-card').style.display='';
  const fc=document.getElementById('dv-featured');
  for(const p of d.featured){const slot=document.createElement('div');fc.appendChild(slot);dvFetch(key,p,slot)}
 }
 if(d.openapi_gets&&d.openapi_gets.length){
  document.getElementById('dv-api-card').style.display='';
  document.getElementById('dv-apis').innerHTML=d.openapi_gets.map(o=>'<div class="q-metric" style="cursor:pointer" onclick="dvFetch(\\''+key+'\\',\\''+dvEsc(o.path)+'\\',document.getElementById(\\'dv-out\\'))"><span class="q-label" style="font-family:monospace;color:#8ab4f8">'+dvEsc(o.path)+'</span><span class="q-val" style="color:#5a7a9e;font-size:11px">'+dvEsc(o.summary)+'</span></div>').join('')
   +'<div style="font-size:10px;color:#5a7a9e;margin-top:8px">click an endpoint to fetch live</div>';
 }
}
async function initDomainMatrix(){
 const d=await dvCall('/api/commandos/domains');
 const tb=document.getElementById('dv-matrix');
 tb.innerHTML=Object.values(d).map(v=>{
  const live=v.reachable&&v.probe&&v.probe.status<400;
  return '<tr><td style="font-weight:600;color:#e6edf3">'+dvEsc(v.title)+'</td><td style="font-family:monospace;font-size:11px;color:#8ab4f8">'+dvEsc(v.base)+'</td><td>'+dvEsc(v.probe&&v.probe.path||'—')+'</td><td>'+dvEsc(v.probe&&v.probe.status||'—')+'</td><td><span class="dot '+(live?'dot-green':(v.reachable?'dot-yellow':'dot-red'))+'"></span>'+(live?'live':(v.reachable?'degraded':'unreachable'))+'</td></tr>';
 }).join('');
}
async function initDomainStrip(){
 const d=await dvCall('/api/commandos/domains');
 const vs=Object.values(d);
 const live=vs.filter(v=>v.reachable&&v.probe&&v.probe.status<400).length;
 document.getElementById('dv-count').textContent=live+'/'+vs.length+' live';
 document.getElementById('dv-strip').innerHTML=vs.map(v=>{
  const ok=v.reachable&&v.probe&&v.probe.status<400;
  return '<div class="svc-item"><span class="dot '+(ok?'dot-green':(v.reachable?'dot-yellow':'dot-red'))+'"></span><div><div class="name">'+dvEsc(v.title)+'</div><div class="type">'+dvEsc(v.probe&&v.probe.status||'unreachable')+'</div></div></div>';
 }).join('');
}
</script>"""
