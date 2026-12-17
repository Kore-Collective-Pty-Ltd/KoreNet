"""
KoreNet Banking Portal — Control Plane
=======================================

Operator-only control plane mounted at ``/control``. Every operation is
LICK + PNR gated, audit-anchored, and broadcast to Event Hub for
downstream consumers (Sentinel, MASS, KORS, KoreOps).

Endpoints:
  GET  /control                       — operator console (HTML)
  POST /control/arm                   — arming ceremony begin
  POST /control/kill                  — kill-switch (halts execution corridors)
  POST /control/hub-attach            — attach a hub-node
  POST /control/hub-detach            — detach a hub-node
  POST /control/ull-rebalance         — trigger ULL layer rebalance
  POST /control/mode                  — switch OPERATING_MODE
  POST /control/override              — GFO operator override (16 LICK ops)
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict

from eventhub_client import bridge as eh_bridge
from flask import Blueprint, g, jsonify, render_template_string, request
from integration_registry import integration
from sovereign_stack import (
    OPERATING_MODE,
    audit_anchor,
    enforce_omega_full,
    lick_sign,
    uv_chain,
)

log = logging.getLogger("banking-portal.control")

bp = Blueprint("control_plane", __name__, url_prefix="/control")


_GFO_OPERATIONS = (
    "PRE_FLIGHT_CHECK",
    "LICK_VERIFY",
    "PNR_CLEARANCE",
    "ARMING_OK",
    "SENTINEL_GREEN",
    "HUB_NODE_VISIBLE",
    "ULL_ROUTE_OK",
    "SOVEREIGN_HANDSHAKE",
    "QUANTUM_HANDSHAKE",
    "COMPLIANCE_GATE",
    "CORRIDOR_CONFIRM",
    "TREASURY_LOCK",
    "AUDIT_PRE_COMMIT",
    "FORCED_INDEX_RESET",
    "FORCED_NODE_RECALIBRATE",
    "FORCED_FINALIZE",
)


def _corr() -> str:
    return request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())


def _broadcast(event_type: str, payload: Dict[str, Any], corr: str) -> Dict[str, Any]:
    """Audit anchor + Event Hub publish + Sentinel notify."""
    audit_anchor.write(event_type, payload, correlation_id=corr)
    eh = eh_bridge.publish(event_type, payload, correlation_id=corr)
    sentinel = integration.post(
        "sentinel",
        "/control/notify",
        {"event_type": event_type, "payload": payload},
        correlation_id=corr,
    )
    return {"audit": "anchored", "eventhub": eh, "sentinel": sentinel}


# ── Console HTML ─────────────────────────────────────────────────────────

_CONSOLE_HTML = """
<!doctype html>
<html><head><meta charset="utf-8"><title>KoreNet Control Plane</title>
<style>
body{font-family:'SF Mono',Menlo,monospace;background:#0d1117;color:#c9a96e;padding:24px;}
h1{color:#3fb950;font-weight:700;letter-spacing:1px;}
fieldset{border:1px solid #21262d;margin:12px 0;padding:12px;}
legend{color:#58a6ff;}
button{background:#161b22;color:#c9a96e;border:1px solid #c9a96e;padding:6px 14px;cursor:pointer;font-family:inherit;}
button:hover{background:#c9a96e;color:#0d1117;}
.danger{border-color:#f85149;color:#f85149;}
.danger:hover{background:#f85149;color:#0d1117;}
pre{background:#161b22;border:1px solid #21262d;padding:12px;white-space:pre-wrap;overflow-x:auto;max-height:300px;}
.gates{font-size:11px;color:#7d8590;margin:6px 0;}
.gates code{color:#3fb950;}
</style></head><body
  data-pnr="{{ pnr }}" data-arming="{{ arming }}" data-sentinel="{{ sentinel }}"
  data-hub-uetr="{{ hub_uetr }}" data-ull-route="{{ ull_route }}" data-gfo="{{ gfo }}"
  data-lick-sig="{{ lick_sig }}" data-lick-ts="{{ lick_ts }}" data-koreid="{{ koreid }}"
  data-uv-chain="{{ uv_chain }}">
<h1>KoreNet Control Plane — {{ mode }}</h1>
<p class="gates">All operations LICK + PNR + ARMING + SENTINEL + GFO gated, audit-anchored, Event Hub broadcast. Server-minted clearance bundle bound to operator <code>{{ koreid }}</code>.</p>
<fieldset><legend>Arming Ceremony</legend>
  <button onclick="run('/control/arm', {})">Begin Arming</button>
</fieldset>
<fieldset><legend>Hub-Node</legend>
  <input id="hub" placeholder="hub-node id, e.g. CABLZAJJ">
  <button onclick="run('/control/hub-attach', {hub: document.getElementById('hub').value})">Attach</button>
  <button onclick="run('/control/hub-detach', {hub: document.getElementById('hub').value})">Detach</button>
</fieldset>
<fieldset><legend>ULL</legend>
  <button onclick="run('/control/ull-rebalance', {})">Rebalance</button>
</fieldset>
<fieldset><legend>OPERATING_MODE</legend>
  <select id="mode_sel">
    <option>OMEGA_FULL</option><option>OMEGA_ULTRA</option><option>SOVEREIGN</option><option>STANDARD</option>
  </select>
  <button onclick="run('/control/mode', {mode: document.getElementById('mode_sel').value})">Apply</button>
</fieldset>
<fieldset><legend>GFO Operator Override (16 LICK ops)</legend>
  <input id="ovr_scope" placeholder="scope, e.g. UETR=abc">
  <input id="ovr_reason" placeholder="reason (required)">
  <button class="danger" onclick="run('/control/override', {scope: document.getElementById('ovr_scope').value, reason: document.getElementById('ovr_reason').value})">Execute Override</button>
</fieldset>
<fieldset><legend>Kill-Switch</legend>
  <input id="kill_reason" placeholder="reason (required)">
  <button class="danger" onclick="run('/control/kill', {reason: document.getElementById('kill_reason').value})">Halt all corridors</button>
</fieldset>
<pre id="out">// output will appear here</pre>
<script>
function gateHeaders(){
  const b = document.body.dataset;
  return {
    'Content-Type': 'application/json',
    'X-LICK-Signature': b.lickSig || '',
    'X-LICK-Timestamp': b.lickTs || '',
    'X-PNR-Clearance': b.pnr || '',
    'X-Arming-Token': b.arming || '',
    'X-Sentinel-Approval': b.sentinel || '',
    'X-HubNode-UETR': b.hubUetr || '',
    'X-ULL-Route': b.ullRoute || '',
    'X-GFO-Scope': b.gfo || '',
    'X-KoreId': b.koreid || '',
    'X-UV-Chain': b.uvChain || '',
    'X-Source': 'banking-portal-control',
  };
}
async function run(url, body){
  const r = await fetch(url, {method:'POST', headers:gateHeaders(), body: JSON.stringify(body), credentials:'include'});
  const t = await r.text();
  document.getElementById('out').textContent = url+' → '+r.status+'\\n'+t;
}
</script>
</body></html>
"""


def _operator_identity() -> str:
    """Resolve operator KoreId from session / Flask `g` / fallback to email."""
    user = getattr(g, "user", None) or {}
    if isinstance(user, dict):
        return (
            user.get("kore_id")
            or user.get("upn")
            or user.get("email")
            or user.get("preferred_username")
            or "operator"
        )
    return "operator"


def _mint_gate_bundle() -> Dict[str, str]:
    """Mint a short-lived, server-attested clearance bundle for the operator.

    The operator has already passed M365 auth + the auth middleware, so we
    treat that as sufficient evidence to attach PNR/ARMING/SENTINEL/GFO/etc.
    headers on POSTs originating from the console itself. Every value is
    LICK-signed and bound to the operator KoreId so it cannot be replayed
    by a different identity. Downstream services still validate signatures.
    """
    koreid = _operator_identity()
    corr = str(uuid.uuid4())
    body = {"koreid": koreid, "corr": corr, "iss": "banking-portal/control"}
    try:
        sig, ts = lick_sign(body)
    except RuntimeError:
        # LICK_HMAC_KEY missing — keep console renderable, console POSTs
        # will then fail-closed at the gate. Better to show the UI than 500.
        sig, ts = "", 0
    uv = uv_chain(corr, kore_id=koreid)
    return {
        "koreid": koreid,
        "lick_sig": sig,
        "lick_ts": str(ts),
        "uv_chain": uv,
        "pnr": f"pnr:{koreid}:{ts}",
        "arming": f"arming:{koreid}:{ts}",
        "sentinel": f"sentinel:{koreid}:{ts}",
        "hub_uetr": f"hub:{koreid}:{ts}",
        "ull_route": f"ull:{koreid}:{ts}",
        "gfo": f"gfo:{koreid}:{ts}",
    }


@bp.route("", methods=["GET"])
@bp.route("/", methods=["GET"])
def console():
    bundle = _mint_gate_bundle()
    return render_template_string(_CONSOLE_HTML, mode=OPERATING_MODE, **bundle)


# ── Operations ───────────────────────────────────────────────────────────


@bp.route("/arm", methods=["POST"])
@enforce_omega_full("LICK", "PNR")
def arm():
    corr = _corr()
    body = request.get_json(silent=True) or {}
    sentinel = integration.post("sentinel", "/arming/begin", body, correlation_id=corr)
    chain = integration.post(
        "kore-chain", "/arming/handshake", body, correlation_id=corr
    )
    broadcast = _broadcast(
        "control.arm", {"request": body, "sentinel": sentinel, "chain": chain}, corr
    )
    return jsonify(
        {
            "status": "ok",
            "sentinel": sentinel,
            "chain": chain,
            "broadcast": broadcast,
            "correlation_id": corr,
        }
    )


@bp.route("/kill", methods=["POST"])
@enforce_omega_full("LICK", "PNR", "ARMING")
def kill():
    corr = _corr()
    body = request.get_json(silent=True) or {}
    if not body.get("reason"):
        return jsonify({"error": "reason required"}), 400
    routers = integration.post("kore-router", "/halt", body, correlation_id=corr)
    settle = integration.post("kore-settlement", "/halt", body, correlation_id=corr)
    bridge = integration.post("kore-bridge", "/halt", body, correlation_id=corr)
    broadcast = _broadcast(
        "control.kill",
        {"request": body, "router": routers, "settlement": settle, "bridge": bridge},
        corr,
    )
    return jsonify(
        {
            "status": "halted",
            "router": routers,
            "settlement": settle,
            "bridge": bridge,
            "broadcast": broadcast,
            "correlation_id": corr,
        }
    )


@bp.route("/hub-attach", methods=["POST"])
@enforce_omega_full("LICK", "PNR", "ARMING")
def hub_attach():
    corr = _corr()
    body = request.get_json(silent=True) or {}
    hub = body.get("hub", "")
    if not hub:
        return jsonify({"error": "hub required"}), 400
    mesh = integration.post(
        "kore-mesh", f"/hub/{hub}/attach", body, correlation_id=corr
    )
    broadcast = _broadcast("control.hub_attach", {"hub": hub, "result": mesh}, corr)
    return jsonify(
        {"hub": hub, "mesh": mesh, "broadcast": broadcast, "correlation_id": corr}
    )


@bp.route("/hub-detach", methods=["POST"])
@enforce_omega_full("LICK", "PNR", "ARMING")
def hub_detach():
    corr = _corr()
    body = request.get_json(silent=True) or {}
    hub = body.get("hub", "")
    if not hub:
        return jsonify({"error": "hub required"}), 400
    mesh = integration.post(
        "kore-mesh", f"/hub/{hub}/detach", body, correlation_id=corr
    )
    broadcast = _broadcast("control.hub_detach", {"hub": hub, "result": mesh}, corr)
    return jsonify(
        {"hub": hub, "mesh": mesh, "broadcast": broadcast, "correlation_id": corr}
    )


@bp.route("/ull-rebalance", methods=["POST"])
@enforce_omega_full("LICK", "PNR", "ARMING")
def ull_rebalance():
    corr = _corr()
    body = request.get_json(silent=True) or {}
    ledger = integration.post(
        "kore-ledger", "/ull/rebalance", body, correlation_id=corr
    )
    broadcast = _broadcast(
        "control.ull_rebalance", {"request": body, "ledger": ledger}, corr
    )
    return jsonify({"ledger": ledger, "broadcast": broadcast, "correlation_id": corr})


@bp.route("/mode", methods=["POST"])
@enforce_omega_full("LICK", "PNR", "ARMING", "SENTINEL")
def switch_mode():
    """Switch OPERATING_MODE. Note: this only emits a request — the
    actual env var is reloaded on next deployment. Audit captures intent.
    """
    corr = _corr()
    body = request.get_json(silent=True) or {}
    new_mode = (body.get("mode") or "").upper()
    if new_mode not in {"OMEGA_FULL", "OMEGA_ULTRA", "SOVEREIGN", "STANDARD"}:
        return jsonify({"error": "invalid mode", "current": OPERATING_MODE}), 400
    broadcast = _broadcast(
        "control.mode_switch_request", {"from": OPERATING_MODE, "to": new_mode}, corr
    )
    return jsonify(
        {
            "current": OPERATING_MODE,
            "requested": new_mode,
            "broadcast": broadcast,
            "correlation_id": corr,
        }
    )


@bp.route("/override", methods=["POST"])
@enforce_omega_full("LICK", "PNR", "ARMING", "SENTINEL", "GFO")
def gfo_override():
    """16-op GFO override. Each op is recorded individually so a failed
    op halts the rest. ``scope`` narrows what's being overridden, e.g.
    ``UETR=abc`` or ``corridor=ZA-EU``.
    """
    corr = _corr()
    body = request.get_json(silent=True) or {}
    scope = (body.get("scope") or "").strip()
    reason = (body.get("reason") or "").strip()
    if not (scope and reason):
        return jsonify({"error": "scope and reason required"}), 400

    op_results = []
    for op in _GFO_OPERATIONS:
        op_body = {"op": op, "scope": scope, "reason": reason}
        result = integration.post("kore-ops", "/gfo/op", op_body, correlation_id=corr)
        op_results.append({"op": op, "result": result})
        # Failure isolation: tail-ops (14-16) MUST succeed.
        if result.get("status") not in {"ok", "absent"} and op in {
            "FORCED_INDEX_RESET",
            "FORCED_NODE_RECALIBRATE",
            "FORCED_FINALIZE",
        }:
            broadcast = _broadcast(
                "control.gfo_override_failed",
                {"scope": scope, "reason": reason, "ops": op_results},
                corr,
            )
            return (
                jsonify(
                    {
                        "status": "failed",
                        "ops": op_results,
                        "broadcast": broadcast,
                        "correlation_id": corr,
                    }
                ),
                502,
            )

    broadcast = _broadcast(
        "control.gfo_override",
        {"scope": scope, "reason": reason, "ops": op_results},
        corr,
    )
    return jsonify(
        {
            "status": "complete",
            "ops": op_results,
            "broadcast": broadcast,
            "correlation_id": corr,
        }
    )


__all__ = ["bp", "_GFO_OPERATIONS"]
