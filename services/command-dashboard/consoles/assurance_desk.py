"""Assurance desk: audit, risk, compliance and tracing (read-only).

Sources, all real or reported as ``activation_required``:

* Workflow Fabric audit hash chain via the existing signed ``/api/workflow-fabric``
  proxy (``audit`` and ``audit/verify``).
* Error event bus topic state from the Azure Service Bus management REST API
  (subscription active / dead-letter counts), authenticated with a SAS token derived
  from the Key Vault-injected connection string.
* Compliance evidence packs present in the repository's ``docs/`` and ``config/``
  trees, listed with size and SHA-256 only. Presence is not an attestation.
* OpenTelemetry traces by correlation ID from the Jaeger query API configured in
  ``Infrastructure/helm/monitoring-stack-values.yaml``.

Nothing here writes state.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import time
import urllib.parse
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import requests
from flask import Flask, g, jsonify, request, session

NAV = [("Monitoring", "Assurance Desk", "/assurance-desk")]

logger = logging.getLogger("korenet.assurance_desk")

SERVICEBUS_ENV_VARS = (
    "SERVICE_BUS_CONNECTION_STRING",
    "AZURE_SERVICEBUS_CONNECTION_STRING",
    "AZURE_SERVICE_BUS_CONNECTION_STRING",
    "KORENET_SERVICEBUS_CONNECTION_STRING",
    "SERVICEBUS_CONNECTION_STRING",
)
SERVICEBUS_SECRET = "Key Vault koreconfigsa secret SERVICEBUS-CONNECTION-STRING"
# korenet_infrastructure/services/error_event_bus.py topics plus the error topics
# archived by services/sb-event-archiver/k8s-archiver.yaml.
DEFAULT_ERROR_TOPICS = (
    "korenet-errors",
    "korenet-payment-errors",
    "korenet-compliance-errors",
    "korenet-infrastructure-errors",
    "korenet-settlement-errors",
    "korenet-vault-errors",
)
SB_API_VERSION = "2021-05"

# Roots (relative to the evidence root) and the category they are shown under.
EVIDENCE_DIRS = (
    ("docs/compliance", "Compliance"),
    ("docs/evidence", "Evidence receipts"),
    ("docs/audits", "Audits"),
    ("docs/runbooks/evidence", "Runbook shadow-run evidence"),
    ("docs/omegafinal/evidence", "OmegaFinal evidence"),
    ("config/certification/evidence", "Certification evidence"),
)
EVIDENCE_FILES = (
    ("docs/treasury/sovereign-liquidity/AUDIT_EVIDENCE_PACK.md", "Audit evidence pack"),
    (
        "docs/treasury/sovereign-liquidity/AUDIT_EVIDENCE_PACK_EXECUTION.md",
        "Audit evidence pack",
    ),
    ("docs/REGULATOR_BANK_DEFENCE_PACK.md", "Regulatory pack"),
    ("config/payroll/audit-pack.yaml", "Audit pack definition"),
    ("config/deals/finality-evidence-pack.yaml", "Audit pack definition"),
    ("config/omegafinal/evidence-retention.v1.yaml", "Evidence policy"),
    ("config/omegafinal/bank-evidence-access.v1.yaml", "Evidence policy"),
    ("config/omegafinal/bank-evidence-authority.v1.yaml", "Evidence policy"),
)
EVIDENCE_SUFFIXES = {".md", ".json", ".yaml", ".yml", ".csv", ".pdf", ".txt"}
MAX_DIGEST_BYTES = 25 * 1024 * 1024
MAX_EVIDENCE_FILES = 500

TRACE_TAG_KEYS = ("correlation.id", "correlationId")
_CORRELATION = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
_TRACE_ID = re.compile(r"^[0-9a-f]{16,32}$")
_TOPIC = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-/]{0,259}$")
_LOOKBACK = re.compile(r"^\d{1,3}[hd]$")
_SERVICE = re.compile(r"^[A-Za-z0-9._:\-/]{1,128}$")


def _current_user() -> Optional[dict]:
    return getattr(g, "_auth_user", None) or session.get("user")


def _correlation() -> str:
    value = request.headers.get("X-Correlation-Id", "")
    return value if _CORRELATION.match(value) else str(uuid.uuid4())


def _reply(payload: dict, status: int, correlation: str):
    resp = jsonify(dict(payload, correlationId=correlation))
    resp.status_code = status
    resp.headers["X-Correlation-Id"] = correlation
    return resp


def _activation(detail: str, missing: List[str], correlation: str):
    return _reply(
        {"error": "activation_required", "detail": detail, "missing": missing},
        503,
        correlation,
    )


# ── Service Bus ──────────────────────────────────────────────────────────────


def parse_servicebus_connection_string(raw: str) -> Optional[Dict[str, str]]:
    parts = {}
    for item in raw.split(";"):
        if "=" in item:
            k, v = item.split("=", 1)
            parts[k.strip().lower()] = v.strip()
    endpoint = parts.get("endpoint", "")
    host = urllib.parse.urlparse(endpoint).netloc if "://" in endpoint else ""
    name = parts.get("sharedaccesskeyname", "")
    key = parts.get("sharedaccesskey", "")
    if not (host and name and key):
        return None
    return {"host": host, "key_name": name, "key": key}


def sas_token(resource_uri: str, key_name: str, key: str, ttl: int = 300) -> str:
    expiry = str(int(time.time()) + ttl)
    encoded = urllib.parse.quote_plus(resource_uri)
    sig = base64.b64encode(
        hmac.new(key.encode(), f"{encoded}\n{expiry}".encode(), hashlib.sha256).digest()
    ).decode()
    return (
        f"SharedAccessSignature sr={encoded}&sig={urllib.parse.quote_plus(sig)}"
        f"&se={expiry}&skn={key_name}"
    )


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_subscriptions_feed(xml_text: bytes) -> List[dict]:
    root = ET.fromstring(xml_text)
    out = []
    for entry in (e for e in root.iter() if _local(e.tag) == "entry"):
        name = next(
            (c.text for c in entry if _local(c.tag) == "title" and c.text), None
        )
        desc = next(
            (e for e in entry.iter() if _local(e.tag) == "SubscriptionDescription"),
            None,
        )
        if name is None or desc is None:
            continue
        fields = {_local(c.tag): c for c in desc}
        counts = {
            _local(c.tag): c.text
            for c in (fields.get("CountDetails") or [])
            if c.text is not None
        }

        def _int(v: Optional[str]) -> Optional[int]:
            return int(v) if v is not None and v.isdigit() else None

        out.append(
            {
                "subscription": name,
                "status": getattr(fields.get("Status"), "text", None),
                "messageCount": _int(getattr(fields.get("MessageCount"), "text", None)),
                "activeMessageCount": _int(counts.get("ActiveMessageCount")),
                "deadLetterMessageCount": _int(counts.get("DeadLetterMessageCount")),
                "transferDeadLetterMessageCount": _int(
                    counts.get("TransferDeadLetterMessageCount")
                ),
                "accessedAt": getattr(fields.get("AccessedAt"), "text", None),
            }
        )
    return out


# ── Evidence packs ───────────────────────────────────────────────────────────


def _default_evidence_root() -> Optional[Path]:
    parents = Path(__file__).resolve().parents
    return parents[3] if len(parents) > 3 else None


def _digest(path: Path, size: int) -> Optional[str]:
    if size > MAX_DIGEST_BYTES:
        return None
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def list_evidence(root: Path) -> List[dict]:
    root = root.resolve()
    seen: Dict[str, Tuple[Path, str]] = {}
    for rel, category in EVIDENCE_DIRS:
        base = root / rel
        if base.is_dir():
            for p in sorted(base.rglob("*")):
                seen.setdefault(str(p), (p, category))
    for rel, category in EVIDENCE_FILES:
        p = root / rel
        seen.setdefault(str(p), (p, category))
    out = []
    for p, category in seen.values():
        if len(out) >= MAX_EVIDENCE_FILES:
            break
        if p.is_symlink() or not p.is_file():
            continue
        if p.suffix.lower() not in EVIDENCE_SUFFIXES:
            continue
        resolved = p.resolve()
        if root not in resolved.parents:
            continue
        size = resolved.stat().st_size
        out.append(
            {
                "path": resolved.relative_to(root).as_posix(),
                "category": category,
                "bytes": size,
                "sha256": _digest(resolved, size),
            }
        )
    return sorted(out, key=lambda e: (e["category"], e["path"]))


# ── Jaeger ───────────────────────────────────────────────────────────────────


def summarize_trace(trace: dict) -> dict:
    spans = trace.get("spans") or []
    processes = trace.get("processes") or {}
    services = sorted(
        {
            (processes.get(s.get("processID")) or {}).get("serviceName", "")
            for s in spans
        }
        - {""}
    )
    starts = [s.get("startTime") or 0 for s in spans]
    ends = [(s.get("startTime") or 0) + (s.get("duration") or 0) for s in spans]
    root = next(
        (s for s in spans if not s.get("references")), spans[0] if spans else {}
    )
    errors = sum(
        1
        for s in spans
        for t in s.get("tags") or []
        if t.get("key") == "error" and t.get("value") in (True, "true")
    )
    return {
        "traceId": trace.get("traceID"),
        "spans": len(spans),
        "services": services,
        "rootOperation": root.get("operationName"),
        "startTimeMicros": min(starts) if starts else None,
        "durationMicros": (max(ends) - min(starts)) if spans else None,
        "errorSpans": errors,
    }


def register(
    app: Flask,
    page: Callable[[str, str, str], str],
    http: Optional[requests.Session] = None,
    env: Optional[Dict[str, str]] = None,
) -> None:
    client = http or requests.Session()

    def _env(name: str) -> str:
        source = env if env is not None else os.environ
        return (source.get(name) or "").strip()

    @app.route("/assurance-desk")
    def assurance_desk_page():  # noqa: ANN202
        return page("Assurance Desk", "/assurance-desk", _BODY)

    @app.route("/api/assurance-desk/error-bus")
    def assurance_error_bus():  # noqa: ANN202
        correlation = _correlation()
        if not _current_user():
            return _reply({"error": "unauthorized"}, 401, correlation)
        raw = next((_env(n) for n in SERVICEBUS_ENV_VARS if _env(n)), "")
        parsed = (
            parse_servicebus_connection_string(raw) if raw and "${" not in raw else None
        )
        if not parsed:
            return _activation(
                "A Service Bus connection string with SharedAccessKeyName/SharedAccessKey "
                f"must be set in SERVICE_BUS_CONNECTION_STRING ({SERVICEBUS_SECRET})",
                ["SERVICE_BUS_CONNECTION_STRING"],
                correlation,
            )
        topics = [
            t.strip()
            for t in (
                _env("ASSURANCE_ERROR_TOPICS") or ",".join(DEFAULT_ERROR_TOPICS)
            ).split(",")
            if _TOPIC.match(t.strip())
        ]
        base = f"https://{parsed['host']}"
        token = sas_token(base + "/", parsed["key_name"], parsed["key"])
        results, unreachable = [], 0
        for topic in topics:
            url = f"{base}/{urllib.parse.quote(topic)}/subscriptions?api-version={SB_API_VERSION}"
            try:
                upstream = client.request(
                    "GET",
                    url,
                    headers={"Authorization": token, "X-Correlation-Id": correlation},
                    timeout=10,
                )
            except requests.RequestException as exc:
                unreachable += 1
                logger.warning(
                    "service bus unreachable topic=%s corr=%s: %s",
                    topic,
                    correlation,
                    exc,
                )
                results.append({"topic": topic, "state": "unreachable"})
                continue
            if upstream.status_code == 404:
                results.append({"topic": topic, "state": "not_found"})
                continue
            if upstream.status_code != 200:
                results.append(
                    {
                        "topic": topic,
                        "state": "error",
                        "httpStatus": upstream.status_code,
                    }
                )
                continue
            try:
                subs = parse_subscriptions_feed(upstream.content)
            except ET.ParseError:
                results.append({"topic": topic, "state": "unparseable"})
                continue
            results.append(
                {
                    "topic": topic,
                    "state": "readable",
                    "subscriptions": subs,
                    "deadLetterTotal": sum(
                        s["deadLetterMessageCount"] or 0 for s in subs
                    ),
                    "activeTotal": sum(s["activeMessageCount"] or 0 for s in subs),
                }
            )
        if topics and unreachable == len(topics):
            return _reply(
                {"error": "servicebus_unreachable", "namespace": parsed["host"]},
                502,
                correlation,
            )
        return _reply(
            {
                "namespace": parsed["host"],
                "source": "azure-servicebus-management",
                "topics": results,
            },
            200,
            correlation,
        )

    @app.route("/api/assurance-desk/evidence")
    def assurance_evidence():  # noqa: ANN202
        correlation = _correlation()
        if not _current_user():
            return _reply({"error": "unauthorized"}, 401, correlation)
        configured = _env("ASSURANCE_EVIDENCE_ROOT")
        root = Path(configured) if configured else _default_evidence_root()
        if not root or not ((root / "docs").is_dir() or (root / "config").is_dir()):
            return _activation(
                "ASSURANCE_EVIDENCE_ROOT must point at a read-only checkout of the KoreNet "
                "repository containing docs/ and config/",
                ["ASSURANCE_EVIDENCE_ROOT"],
                correlation,
            )
        return _reply(
            {
                "source": "repository",
                "note": "Files present in the repository. Size and SHA-256 only; presence is not an attestation and contents are not verified.",
                "packs": list_evidence(root),
            },
            200,
            correlation,
        )

    @app.route("/api/assurance-desk/traces")
    def assurance_traces():  # noqa: ANN202
        correlation = _correlation()
        if not _current_user():
            return _reply({"error": "unauthorized"}, 401, correlation)
        base = _env("JAEGER_QUERY_URL").rstrip("/")
        if not base:
            return _activation(
                "JAEGER_QUERY_URL (Jaeger query service from Infrastructure/helm/monitoring-stack-values.yaml) must be configured",
                ["JAEGER_QUERY_URL"],
                correlation,
            )
        wanted = request.args.get("correlationId", "").strip()
        if not _CORRELATION.match(wanted):
            return _reply({"error": "invalid_correlation_id"}, 400, correlation)
        service = request.args.get("service", "").strip()
        if service and not _SERVICE.match(service):
            return _reply({"error": "invalid_service"}, 400, correlation)
        lookback = request.args.get("lookback", "7d")
        if not _LOOKBACK.match(lookback):
            lookback = "7d"
        headers = {"X-Correlation-Id": correlation, "Accept": "application/json"}
        ui = (_env("JAEGER_UI_URL") or base).rstrip("/")

        def _get(path: str, params: Optional[dict] = None):
            return client.request(
                "GET", base + path, params=params, headers=headers, timeout=15
            )

        try:
            traces: Dict[str, dict] = {}
            if _TRACE_ID.match(wanted.lower()):
                r = _get(f"/api/traces/{wanted.lower()}")
                if r.status_code == 200:
                    for t in (r.json() or {}).get("data") or []:
                        traces[t.get("traceID")] = t
            if service:
                services = [service]
            else:
                r = _get("/api/services")
                if r.status_code != 200:
                    return _reply(
                        {"error": "jaeger_error", "httpStatus": r.status_code},
                        502,
                        correlation,
                    )
                services = sorted((r.json() or {}).get("data") or [])
            limit = int(_env("ASSURANCE_TRACE_SERVICE_LIMIT") or 25)
            searched = services[:limit]
            for svc in searched:
                for tag in TRACE_TAG_KEYS:
                    r = _get(
                        "/api/traces",
                        {
                            "service": svc,
                            "tags": json.dumps({tag: wanted}),
                            "lookback": lookback,
                            "limit": "20",
                        },
                    )
                    if r.status_code != 200:
                        continue
                    for t in (r.json() or {}).get("data") or []:
                        traces.setdefault(t.get("traceID"), t)
        except (requests.RequestException, ValueError) as exc:
            logger.warning("jaeger unreachable corr=%s: %s", correlation, exc)
            return _reply({"error": "jaeger_unreachable"}, 502, correlation)
        summaries = [
            dict(summarize_trace(t), url=f"{ui}/trace/{t.get('traceID')}")
            for t in traces.values()
        ]
        return _reply(
            {
                "source": "jaeger",
                "query": wanted,
                "tagKeys": list(TRACE_TAG_KEYS),
                "servicesSearched": searched,
                "servicesTruncated": len(services) > len(searched),
                "traces": sorted(
                    summaries, key=lambda s: s["startTimeMicros"] or 0, reverse=True
                ),
            },
            200,
            correlation,
        )


_BODY = r"""
<style>
.ad-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:14px}
.ad-card{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:12px}
.ad-card b{display:block;font-size:20px}
.ad-sec{margin:22px 0 8px;font-weight:600}
.ad-t{width:100%;border-collapse:collapse;font-size:13px}
.ad-t th,.ad-t td{border-bottom:1px solid rgba(255,255,255,.08);padding:6px;text-align:left;vertical-align:top}
.ad-btn{background:#1a3a6a;color:#fff;border:0;border-radius:4px;padding:4px 10px;cursor:pointer;margin-right:4px}
.ad-ok{color:#4ade80}.ad-err{color:#f87171}.ad-muted{color:#8aa0bf;font-size:12px}
.ad-in{background:#0b1a33;color:#fff;border:1px solid #1a3a6a;border-radius:4px;padding:4px 8px}
</style>
<p class="ad-muted">Read-only. Audit, error-bus, evidence and trace views. Nothing on this desk changes state.</p>

<div class="ad-sec">Workflow Fabric audit chain <button class="ad-btn" id="ad-verify">Verify hash chain</button> <span id="ad-verify-msg"></span></div>
<div id="ad-audit-msg"></div>
<table class="ad-t"><thead><tr><th>#</th><th>Event</th><th>Actor</th><th>Run</th><th>Correlation</th><th>When</th><th>Hash</th></tr></thead><tbody id="ad-audit"></tbody></table>
<button class="ad-btn" id="ad-older" style="margin-top:6px;display:none">Older</button>

<div class="ad-sec">Error event bus <button class="ad-btn" id="ad-bus-refresh">Refresh</button></div>
<div id="ad-bus-msg"></div>
<div class="ad-grid" id="ad-bus-cards"></div>
<table class="ad-t"><thead><tr><th>Topic</th><th>Subscription</th><th>Status</th><th>Active</th><th>Dead-letter</th><th>Last accessed</th></tr></thead><tbody id="ad-bus"></tbody></table>

<div class="ad-sec">Trace lookup (OpenTelemetry / Jaeger)</div>
<div class="ad-card">
  <input class="ad-in" id="ad-corr" placeholder="Correlation ID or trace ID" size="44">
  <input class="ad-in" id="ad-svc" placeholder="Service (optional)" size="22">
  <button class="ad-btn" id="ad-trace">Look up</button> <span id="ad-trace-msg"></span>
  <table class="ad-t" style="margin-top:8px"><thead><tr><th>Trace</th><th>Root operation</th><th>Services</th><th>Spans</th><th>Errors</th><th>Start</th><th>Duration</th></tr></thead><tbody id="ad-traces"></tbody></table>
</div>

<div class="ad-sec">Compliance evidence packs</div>
<div id="ad-ev-msg" class="ad-muted"></div>
<table class="ad-t"><thead><tr><th>Category</th><th>Path</th><th>Size</th><th>SHA-256</th></tr></thead><tbody id="ad-ev"></tbody></table>

<script>
(function(){
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uid=()=>crypto.randomUUID();
const $=id=>document.getElementById(id);
async function get(url){
  const r=await fetch(url,{headers:{'X-Correlation-Id':uid()},credentials:'same-origin'});
  let j=null;try{j=await r.json();}catch(e){}
  if(!r.ok){const e=new Error((j&&(j.detail||j.error))||('HTTP '+r.status));e.status=r.status;e.body=j;throw e;}
  return j;
}
function fail(el,e){
  const act=e.body&&e.body.error==='activation_required';
  $(el).innerHTML='<div class="ad-card ad-err">'+(act?'Activation required: ':'')+esc(e.message)+(e.body&&e.body.correlationId?' <span class="ad-muted">('+esc(e.body.correlationId)+')</span>':'')+'</div>';
}
let oldest=null;
async function loadAudit(more){
  try{
    const q='audit?take=50'+(more&&oldest!==null?'&before='+oldest:'');
    const es=await get('/api/workflow-fabric/'+q);
    $('ad-audit-msg').innerHTML='';
    const rows=es.map(e=>'<tr><td>'+esc(e.sequence)+'</td><td>'+esc(e.eventType)+'</td><td>'+esc(e.actor)+'</td><td><code>'+esc((e.runId||'').slice(0,8))+'</code></td><td>'+(e.correlationId?'<a href="#" data-corr="'+esc(e.correlationId)+'"><code>'+esc(e.correlationId)+'</code></a>':'')+'</td><td>'+esc(e.occurredAt)+'</td><td><code>'+esc((e.hash||'').slice(0,16))+'</code></td></tr>').join('');
    if(more){$('ad-audit').insertAdjacentHTML('beforeend',rows);}else{$('ad-audit').innerHTML=rows||'<tr><td colspan="7">No audit entries.</td></tr>';}
    if(es.length){oldest=es[es.length-1].sequence;}
    $('ad-older').style.display=es.length===50?'inline-block':'none';
  }catch(e){fail('ad-audit-msg',e);}
}
async function loadBus(){
  try{
    const b=await get('/api/assurance-desk/error-bus');
    $('ad-bus-msg').innerHTML='<span class="ad-muted">Namespace '+esc(b.namespace)+'</span>';
    $('ad-bus-cards').innerHTML=b.topics.map(t=>'<div class="ad-card">'+esc(t.topic)+(t.state==='readable'?'<b class="'+(t.deadLetterTotal?'ad-err':'ad-ok')+'">'+esc(t.deadLetterTotal)+' DLQ</b><span class="ad-muted">'+esc(t.activeTotal)+' active</span>':'<b class="ad-err">'+esc(t.state)+(t.httpStatus?' '+esc(t.httpStatus):'')+'</b>')+'</div>').join('');
    $('ad-bus').innerHTML=b.topics.flatMap(t=>(t.subscriptions||[]).map(s=>'<tr><td>'+esc(t.topic)+'</td><td>'+esc(s.subscription)+'</td><td>'+esc(s.status)+'</td><td>'+esc(s.activeMessageCount)+'</td><td class="'+(s.deadLetterMessageCount?'ad-err':'')+'">'+esc(s.deadLetterMessageCount)+'</td><td>'+esc(s.accessedAt)+'</td></tr>')).join('');
  }catch(e){$('ad-bus-cards').innerHTML='';$('ad-bus').innerHTML='';fail('ad-bus-msg',e);}
}
async function loadEvidence(){
  try{
    const ev=await get('/api/assurance-desk/evidence');
    $('ad-ev-msg').textContent=ev.note+' '+ev.packs.length+' files.';
    $('ad-ev').innerHTML=ev.packs.map(p=>'<tr><td>'+esc(p.category)+'</td><td><code>'+esc(p.path)+'</code></td><td>'+esc(p.bytes)+'</td><td><code>'+esc(p.sha256||'not hashed (size)')+'</code></td></tr>').join('')||'<tr><td colspan="4">No evidence files found.</td></tr>';
  }catch(e){fail('ad-ev-msg',e);}
}
async function lookup(){
  const c=$('ad-corr').value.trim();if(!c)return;
  $('ad-trace-msg').innerHTML='<span class="ad-muted">Searching…</span>';$('ad-traces').innerHTML='';
  try{
    const svc=$('ad-svc').value.trim();
    const t=await get('/api/assurance-desk/traces?correlationId='+encodeURIComponent(c)+(svc?'&service='+encodeURIComponent(svc):''));
    $('ad-trace-msg').innerHTML='<span class="ad-muted">'+esc(t.traces.length)+' trace(s), '+esc(t.servicesSearched.length)+' service(s) searched'+(t.servicesTruncated?' (truncated; name a service)':'')+'</span>';
    $('ad-traces').innerHTML=t.traces.map(x=>'<tr><td><a href="'+esc(x.url)+'" target="_blank" rel="noopener"><code>'+esc((x.traceId||'').slice(0,16))+'</code></a></td><td>'+esc(x.rootOperation)+'</td><td>'+esc(x.services.join(', '))+'</td><td>'+esc(x.spans)+'</td><td class="'+(x.errorSpans?'ad-err':'')+'">'+esc(x.errorSpans)+'</td><td>'+(x.startTimeMicros?esc(new Date(x.startTimeMicros/1000).toISOString()):'')+'</td><td>'+(x.durationMicros!==null?esc((x.durationMicros/1000).toFixed(1))+' ms':'')+'</td></tr>').join('')||'<tr><td colspan="7">No traces carry this correlation ID.</td></tr>';
  }catch(e){fail('ad-trace-msg',e);}
}
$('ad-verify').addEventListener('click',async()=>{
  try{const v=await get('/api/workflow-fabric/audit/verify');$('ad-verify-msg').innerHTML=v.valid?'<span class="ad-ok">Chain valid ('+esc(v.entriesChecked)+' entries)</span>':'<span class="ad-err">Chain broken at #'+esc(v.brokenAtSequence)+'</span>';}
  catch(e){$('ad-verify-msg').innerHTML='<span class="ad-err">'+esc(e.message)+'</span>';}
});
$('ad-older').addEventListener('click',()=>loadAudit(true));
$('ad-bus-refresh').addEventListener('click',loadBus);
$('ad-trace').addEventListener('click',lookup);
document.addEventListener('click',e=>{const a=e.target.closest('[data-corr]');if(!a)return;e.preventDefault();$('ad-corr').value=a.dataset.corr;lookup();});
loadAudit(false);loadBus();loadEvidence();
})();
</script>
"""
