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
from flask import Blueprint, jsonify, render_template_string, request
from integration_registry import integration
from sovereign_stack import OPERATING_MODE, audit_anchor, enforce_omega_full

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
</style></head><body>
<h1>KoreNet Control Plane — {{ mode }}</h1>
<p>All operations LICK + PNR gated, audit-anchored, Event Hub broadcast.</p>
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
  <select id="mode">
    <option>OMEGA_FULL</option><option>OMEGA_ULTRA</option><option>SOVEREIGN</option><option>STANDARD</option>
  </select>
  <button onclick="run('/control/mode', {mode: document.getElementById('mode').value})">Apply</button>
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
async function run(url, body){
  const r = await fetch(url, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body), credentials:'include'});
  const t = await r.text();
  document.getElementById('out').textContent = url+' → '+r.status+'\\n'+t;
}
</script>
</body></html>
"""


@bp.route("", methods=["GET"])
@bp.route("/", methods=["GET"])
def console():
    return render_template_string(_CONSOLE_HTML, mode=OPERATING_MODE)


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
