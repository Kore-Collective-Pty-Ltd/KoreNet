"""Capability-grounded ecosystem control-center contract.

The contract is deliberately read-only. It inventories local and peer surfaces,
reports gaps, and produces autoheal proposals. It never restarts workloads,
changes configuration, or invokes a financial or infrastructure operation.
"""

from __future__ import annotations

import hashlib
import html
import json
import logging
import os
import ssl
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping, Optional, Sequence

CONTRACT_VERSION = "1.0.0"
AUTOHEAL_RUNBOOK = "RB-PORTAL-AUTOHEAL-001"
PRODUCT_FABRIC_SCHEMA = "korenet.omegafinal-product-fabric/v1"
PRODUCT_FABRIC_ENV = "KORENET_OMEGAFINAL_PRODUCT_FABRIC_PATH"
logger = logging.getLogger("korenet.ecosystem_control_center")

PORTALS: Dict[str, Dict[str, str]] = {
    "kcm1": {
        "label": "KCM1 / CRM",
        "service": "crm-portal",
        "url": "https://kcm1.korenet.cloud",
    },
    "kcm2": {
        "label": "KCM2 / Card Management",
        "service": "cardportal",
        "url": "https://kcm2.korenet.cloud",
    },
    "ncd": {
        "label": "NCD Portal",
        "service": "ncd-portal",
        "url": "https://ncd.korenet.cloud",
    },
    "trading": {
        "label": "Tier One Trading Platform",
        "service": "trading-platform",
        "url": "https://trading.korenet.cloud",
    },
    "koretradex": {
        "label": "KoreTradeX Trade Finance",
        "service": "koretradex-platform",
        "url": "https://koretradex.korenet.cloud",
    },
}

CAPABILITY_GROUPS: Dict[str, Sequence[str]] = {
    "controlPlanes": (
        "apex-elite",
        "banking",
        "cards",
        "compliance",
        "ecosystem",
        "payments",
        "settlement",
        "trading",
        "treasury",
        "vault",
    ),
    "channels": (
        "eventbus",
        "event-grid",
        "event-hub",
        "fabric",
        "signalr",
        "teams-graph",
    ),
    "operations": (
        "audit",
        "autoheal-proposal",
        "fleet-heartbeats",
        "health",
        "readiness",
        "runbook-gate",
        "telemetry",
        "tool-catalogue",
    ),
}


def _estate_profile_projection():
    try:
        from omega_supreme_portal_profile import estate_profile_projection
        return estate_profile_projection()
    except ImportError:
        return {"status": "UNAVAILABLE", "runtimeState": "NOT_VERIFIED"}


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _autoheal_runbook_registered() -> bool:
    return os.environ.get("PORTAL_AUTOHEAL_RUNBOOK_REGISTERED", "").lower() == "true"


def _product_fabric_path() -> Path:
    configured = os.environ.get(PRODUCT_FABRIC_ENV)
    return Path(configured) if configured else Path(__file__).with_name(
        "omegafinal_product_fabric.v1.json"
    )


def load_product_fabric() -> Dict[str, Any]:
    path = _product_fabric_path()
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"OmegaFinal product fabric is unavailable: {path}") from error
    if not isinstance(document, dict) or document.get("schema") != PRODUCT_FABRIC_SCHEMA:
        raise RuntimeError("OmegaFinal product fabric schema is invalid")
    if document.get("mode") not in ("OMEGAFINAL", "OMEGA_FULL"):
        raise RuntimeError("unsupported product-fabric mode")
    if not isinstance(document.get("products"), list) or not document["products"]:
        raise RuntimeError("OmegaFinal product fabric has no product panels")
    document["operatingMode"] = "OMEGA_FULL"
    document["modeEvidenceScope"] = "CONFIGURATION_ONLY"
    return document


def build_product_fabric(
    portal_key: str,
    *,
    correlation_id: Optional[str] = None,
    causation_id: Optional[str] = None,
) -> Dict[str, Any]:
    if portal_key not in PORTALS:
        raise ValueError(f"unknown portal: {portal_key}")
    return {
        **_metadata("korenet.product.fabric.snapshot.v1", correlation_id, causation_id),
        **load_product_fabric(),
        "portal": {"key": portal_key, **PORTALS[portal_key]},
    }


def _metadata(
    event_type: str,
    correlation_id: Optional[str],
    causation_id: Optional[str],
) -> Dict[str, str]:
    return {
        "correlationId": correlation_id or str(uuid.uuid4()),
        "causationId": causation_id or "operator-request",
        "timestampUtc": _utcnow(),
        "eventType": event_type,
    }


def build_overview(
    portal_key: str,
    *,
    local_routes: Iterable[str],
    peer_status: Optional[Mapping[str, Mapping[str, Any]]] = None,
    correlation_id: Optional[str] = None,
    causation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Build one honest view of local capabilities and cross-portal peers."""
    if portal_key not in PORTALS:
        raise ValueError(f"unknown portal: {portal_key}")

    route_set = set(local_routes)
    peers = peer_status or {}
    portal_rows = []
    for key, portal in PORTALS.items():
        if key == portal_key:
            status = "AVAILABLE"
            evidence = "local-route-catalogue"
        else:
            peer = peers.get(key)
            if peer is None:
                status = "UNKNOWN"
                evidence = "peer-not-probed"
            elif peer.get("reachable") is True:
                status = "AVAILABLE"
                evidence = "bounded-health-probe"
            else:
                status = "DEGRADED"
                evidence = "bounded-health-probe"
        portal_rows.append(
            {"key": key, **portal, "status": status, "evidence": evidence}
        )

    required_routes = {
        "health": ("/health", "/healthz"),
        "readiness": ("/readyz", "/health/ready"),
        "controlCenter": ("/control-center",),
        "overview": ("/api/ecosystem-control/overview",),
        "gaps": ("/api/ecosystem-control/gaps",),
        "productFabric": ("/api/ecosystem-control/product-fabric",),
        "autohealProposal": ("/api/ecosystem-control/autoheal/proposals",),
    }
    if portal_key == "ncd":
        required_routes["readiness"] = (*required_routes["readiness"], "/ready")
        required_routes["evidenceMappingAssessment"] = (
            "/api/instruments/<ncd_id>/evidence-mapping",
        )
    local_capabilities = []
    for name, candidates in required_routes.items():
        matches = sorted(route for route in candidates if route in route_set)
        local_capabilities.append(
            {
                "name": name,
                "status": "AVAILABLE" if matches else "MISSING",
                "evidence": matches,
            }
        )

    metadata = _metadata(
        "korenet.portal.control.overview.v1", correlation_id, causation_id
    )
    return {
        **metadata,
        "contractVersion": CONTRACT_VERSION,
        "executionMode": "observe-and-propose-only",
        "portal": {"key": portal_key, **PORTALS[portal_key]},
        "portals": portal_rows,
        "capabilityGroups": CAPABILITY_GROUPS,
        "estateProfile": _estate_profile_projection(),
        "localCapabilities": local_capabilities,
        "governance": {
            "stateChanges": "RUNBOOK_REQUIRED",
            "financialExecution": "PROHIBITED",
            "autoheal": "PROPOSE_ONLY",
            "runbookRegistration": (
                "REGISTERED" if _autoheal_runbook_registered() else "MISSING"
            ),
            "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {AUTOHEAL_RUNBOOK}",
            "pnrPreflightRequired": True,
        },
    }


def build_gaps(overview: Mapping[str, Any]) -> Dict[str, Any]:
    gaps = [
        item
        for item in overview.get("localCapabilities", [])
        if item.get("status") != "AVAILABLE"
    ]
    degraded_peers = [
        item
        for item in overview.get("portals", [])
        if item.get("status") in {"DEGRADED", "UNKNOWN"}
    ]
    return {
        **_metadata(
            "korenet.portal.control.gaps.v1",
            overview.get("correlationId"),
            overview.get("causationId"),
        ),
        "portal": overview.get("portal"),
        "gaps": gaps,
        "peerGaps": degraded_peers,
        "count": len(gaps) + len(degraded_peers),
    }


def build_autoheal_proposal(
    portal_key: str,
    signals: Sequence[Mapping[str, Any]],
    *,
    correlation_id: Optional[str] = None,
    causation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Return an auditable proposal; this function has no execution surface."""
    if portal_key not in PORTALS:
        raise ValueError(f"unknown portal: {portal_key}")
    normalized = [
        {
            "component": str(signal.get("component", "unknown"))[:120],
            "status": str(signal.get("status", "unknown")).upper()[:40],
            "detail": str(signal.get("detail", ""))[:500],
        }
        for signal in signals
    ]
    digest = hashlib.sha256(
        json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    metadata = _metadata(
        "korenet.portal.autoheal.proposed.v1", correlation_id, causation_id
    )
    return {
        **metadata,
        "proposalId": f"AH-{digest[:20]}",
        "portal": {"key": portal_key, **PORTALS[portal_key]},
        "signals": normalized,
        "signalDigest": digest,
        "status": (
            "AWAITING_RUNBOOK_APPROVAL"
            if _autoheal_runbook_registered()
            else "BLOCKED_RUNBOOK_NOT_REGISTERED"
        ),
        "executionMode": "propose-only",
        "runbookId": AUTOHEAL_RUNBOOK,
        "runbookRegistered": _autoheal_runbook_registered(),
        "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {AUTOHEAL_RUNBOOK}",
        "pnrPreflightRequired": True,
        "executed": False,
    }


def _probe_one_portal(
    key: str, url: str, timeout_seconds: float, ssl_context: ssl.SSLContext
) -> Dict[str, Any]:
    request = urllib.request.Request(
        url,
        method="GET",
        headers={"Accept": "application/json", "User-Agent": "KoreNet-Control/1.0"},
    )
    with urllib.request.urlopen(
        request, timeout=timeout_seconds, context=ssl_context
    ) as response:
        return {
            "reachable": 200 <= response.status < 400,
            "statusCode": response.status,
            "url": url,
        }


def probe_portals(
    portal_key: str, *, timeout_seconds: float = 1.5
) -> Dict[str, Dict[str, Any]]:
    """Run bounded, TLS-verified health probes against the other portals."""
    if portal_key not in PORTALS:
        raise ValueError(f"unknown portal: {portal_key}")
    if timeout_seconds <= 0 or timeout_seconds > 5:
        raise ValueError("timeout_seconds must be greater than 0 and at most 5")

    result: Dict[str, Dict[str, Any]] = {}
    ssl_context = ssl.create_default_context()
    for key, portal in PORTALS.items():
        if key == portal_key:
            continue
        base = portal["url"].rstrip("/")
        # Peers advertise either path (see required_routes["health"]); try both
        # so a peer that only implements /healthz isn't reported unreachable.
        candidates = [f"{base}/health", f"{base}/healthz"]
        for attempt, url in enumerate(candidates):
            is_last_candidate = attempt == len(candidates) - 1
            try:
                result[key] = _probe_one_portal(key, url, timeout_seconds, ssl_context)
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 404 and not is_last_candidate:
                    continue
                result[key] = {
                    "reachable": False,
                    "statusCode": exc.code,
                    "url": url,
                    "error": str(exc.reason)[:200],
                }
                break
            except Exception as exc:  # bounded probe failure is returned as evidence
                if not is_last_candidate:
                    continue
                result[key] = {
                    "reachable": False,
                    "statusCode": None,
                    "url": url,
                    "error": str(exc)[:200],
                }
                logger.error(
                    json.dumps(
                        {
                            "correlationId": str(uuid.uuid4()),
                            "causationId": "ecosystem-health-probe",
                            "timestampUtc": _utcnow(),
                            "eventType": "korenet.portal.peer.probe.failed.v1",
                            "severity": "MEDIUM",
                            "source": portal_key,
                            "target": key,
                            "error": str(exc)[:200],
                        }
                    )
                )
    return result


def render_control_center_html(portal_key: str) -> str:
    """Render the shared control-center shell; data remains API-driven."""
    if portal_key not in PORTALS:
        raise ValueError(f"unknown portal: {portal_key}")
    portal = PORTALS[portal_key]
    title = html.escape(portal["label"])
    key = html.escape(portal_key)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} Control Center</title>
<style>
:root{{--ink:#12212b;--paper:#f5f7f4;--panel:#fff;--line:#cbd5cf;--ok:#13795b;--warn:#a15c00;--bad:#b42318;--accent:#005ea8}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:14px/1.45 'Segoe UI',sans-serif}}
header{{background:#102a33;color:#fff;padding:18px 24px;border-bottom:4px solid #e2b93b}}
header h1{{margin:0;font-size:24px;letter-spacing:0}}header p{{margin:4px 0 0;color:#cfe2e5}}
main{{max-width:1440px;margin:auto;padding:18px;display:grid;gap:14px}}
.bar{{display:flex;gap:8px;align-items:center;flex-wrap:wrap}}button{{border:1px solid #174d63;background:#fff;color:#174d63;padding:8px 12px;font-weight:700;cursor:pointer}}
button:hover{{background:#e8f2f5}}.pill{{padding:3px 7px;border:1px solid var(--line);font-size:12px;font-weight:700}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px}}
section{{background:var(--panel);border:1px solid var(--line);padding:14px}}h2{{font-size:16px;margin:0 0 10px}}h3{{font-size:14px;margin:0}}
.row{{display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-top:1px solid #e7ece9}}.row:first-child{{border-top:0}}
.AVAILABLE{{color:var(--ok)}}.DEGRADED,.UNKNOWN{{color:var(--warn)}}.MISSING{{color:var(--bad)}}
pre{{white-space:pre-wrap;overflow:auto;max-height:260px;background:#eef2ef;padding:10px;margin:0}}.muted{{color:#64736d}}
@media(max-width:600px){{header{{padding:14px}}main{{padding:10px}}}}
</style></head><body>
<header><h1>{title} Control Center</h1><p>Cross-portal operations, fleet visibility, control planes and governed recovery</p></header>
<main><div class="bar"><button id="refresh">Refresh &amp; probe</button><span id="mode" class="pill">observe-and-propose-only</span><span id="stamp" class="muted"></span></div>
<div class="grid"><section><h2>Portal mesh</h2><div id="portals"></div></section><section><h2>Local capabilities</h2><div id="local"></div></section><section><h2>Control domains</h2><div id="domains"></div></section><section><h2>Governance</h2><div id="governance"></div></section></div>
<section><h2>OmegaFinal product panels</h2><div id="products" class="grid"></div></section>
<section><h2>Regulators, rails and providers</h2><div id="integrations" class="grid"></div></section>
<section><h2>Integration gaps</h2><div id="gaps"></div></section>
<section><h2>Autoheal proposal</h2><div class="bar"><button id="propose">Prepare proposal from current gaps</button><span class="muted">Execution requires the registered runbook, exact confirmation phrase and PNR preflight.</span></div><pre id="proposal">No proposal prepared.</pre></section>
</main><script>
const api='/api/ecosystem-control';let current=null;
const row=(label,status,detail='')=>`<div class="row"><span>${{label}}</span><span class="${{status}}"><strong>${{status}}</strong>${{detail?`<br><small>${{detail}}</small>`:''}}</span></div>`;
async function load(){{const r=await fetch(`${{api}}/overview?probe=true`,{{credentials:'same-origin'}});if(!r.ok)throw new Error(`overview HTTP ${{r.status}}`);current=await r.json();
document.querySelector('#portals').innerHTML=current.portals.map(x=>row(x.label,x.status,x.evidence)).join('');
document.querySelector('#local').innerHTML=current.localCapabilities.map(x=>row(x.name,x.status,(x.evidence||[]).join(', '))).join('');
document.querySelector('#domains').innerHTML=Object.entries(current.capabilityGroups).map(([k,v])=>`<h3>${{k}}</h3><p>${{v.join(' · ')}}</p>`).join('');
document.querySelector('#governance').innerHTML=Object.entries(current.governance).map(([k,v])=>row(k,String(v),'')).join('');document.querySelector('#stamp').textContent=current.timestampUtc;
const f=await fetch(`${{api}}/product-fabric`,{{credentials:'same-origin'}});if(!f.ok)throw new Error(`product fabric HTTP ${{f.status}}`);const fabric=await f.json();
document.querySelector('#products').innerHTML=fabric.products.map(p=>`<article><h3>${{p.label}}</h3><p class="muted">${{p.lifecycle}}${{p.host?` · ${{p.host}}`:''}}</p><p>${{p.panels.join(' · ')}}</p>${{p.toggles.map(t=>row(t.key,t.mode,t.financial?'BPM/RBAC audited':'')).join('')}}</article>`).join('');
const integrations=Object.entries(fabric.integrationCatalog).filter(([k,v])=>Array.isArray(v)&&k!=='statusModel').flatMap(([group,items])=>items.map(item=>({{...item,group}})));
document.querySelector('#integrations').innerHTML=integrations.map(i=>`<article><h3>${{i.label}}</h3><p class="muted">${{i.group}} · ${{i.maturity}}</p><p>${{(i.panels||[]).join(' · ')}}</p>${{(i.blockingGaps||[]).map(g=>row('blocker','DEGRADED',g)).join('')}}</article>`).join('');
const g=await fetch(`${{api}}/gaps?probe=true`,{{credentials:'same-origin'}});const gaps=await g.json();document.querySelector('#gaps').innerHTML=gaps.count?gaps.gaps.concat(gaps.peerGaps).map(x=>row(x.name||x.label,x.status,x.evidence||'')).join(''):'<p class="AVAILABLE">No reported gaps.</p>';}}
async function propose(){{if(!current)return;const signals=current.localCapabilities.filter(x=>x.status!=='AVAILABLE').concat(current.portals.filter(x=>!['AVAILABLE'].includes(x.status))).map(x=>({{component:x.name||x.key,status:x.status,detail:x.evidence}}));
const r=await fetch(`${{api}}/autoheal/proposals`,{{method:'POST',credentials:'same-origin',headers:{{'Content-Type':'application/json','X-Correlation-Id':current.correlationId}},body:JSON.stringify({{signals}})}});document.querySelector('#proposal').textContent=JSON.stringify(await r.json(),null,2);}}
document.querySelector('#refresh').onclick=()=>load().catch(e=>document.querySelector('#gaps').textContent=e.message);document.querySelector('#propose').onclick=propose;load().catch(e=>document.querySelector('#gaps').textContent=e.message);
</script></body></html>"""


def register_flask_control_center(app: Any, portal_key: str, authorize: Any) -> None:
    """Register the shared contract on a Flask application."""
    from flask import jsonify, make_response, request

    def routes() -> Sequence[str]:
        return tuple(str(rule.rule) for rule in app.url_map.iter_rules())

    def overview_payload() -> Dict[str, Any]:
        probe = request.args.get("probe", "false").lower() == "true"
        return build_overview(
            portal_key,
            local_routes=routes(),
            peer_status=probe_portals(portal_key) if probe else None,
            correlation_id=request.headers.get("X-Correlation-Id"),
            causation_id=request.headers.get("X-Causation-Id"),
        )

    endpoint_prefix = f"ecosystem_control_{portal_key}"

    @app.route("/control-center", endpoint=f"{endpoint_prefix}_page")
    @authorize
    def control_center_page():
        return make_response(
            render_control_center_html(portal_key), 200, {"Content-Type": "text/html"}
        )

    @app.route(
        "/api/ecosystem-control/overview", endpoint=f"{endpoint_prefix}_overview"
    )
    @authorize
    def ecosystem_control_overview():
        return jsonify(overview_payload())

    @app.route("/api/ecosystem-control/gaps", endpoint=f"{endpoint_prefix}_gaps")
    @authorize
    def ecosystem_control_gaps():
        return jsonify(build_gaps(overview_payload()))

    @app.route(
        "/api/ecosystem-control/product-fabric",
        endpoint=f"{endpoint_prefix}_product_fabric",
    )
    @authorize
    def ecosystem_control_product_fabric():
        return jsonify(
            build_product_fabric(
                portal_key,
                correlation_id=request.headers.get("X-Correlation-Id"),
                causation_id=request.headers.get("X-Causation-Id"),
            )
        )

    @app.route(
        "/api/ecosystem-control/autoheal/proposals",
        methods=["POST"],
        endpoint=f"{endpoint_prefix}_autoheal",
    )
    @authorize
    def ecosystem_control_autoheal():
        correlation_id = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
        causation_id = request.headers.get("X-Causation-Id") or correlation_id

        def invalid_request(message):
            response = jsonify({
                "error": message,
                "correlationId": correlation_id,
                "causationId": causation_id,
            })
            response.headers["X-Correlation-Id"] = correlation_id
            return response, 400

        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return invalid_request("body must be a JSON object")
        signals = body.get("signals")
        if not isinstance(signals, list) or not signals:
            return invalid_request("signals must be a non-empty array")
        if not all(isinstance(signal, Mapping) for signal in signals):
            return invalid_request("each signal must be an object")
        return jsonify(
            build_autoheal_proposal(
                portal_key,
                signals,
                correlation_id=correlation_id,
                causation_id=causation_id,
            )
        )
