"""
KoreNet Banking Portal — QUEST Upgrade
=======================================

QU.E.S.T. (Quantum-secured Universal Enterprise Settlement Transport)
upgrade surface with the five named operator hooks per the user's
retention notes:

  General Benjii      — strategic AI orchestrator, Q.U.E.S.T. command
  Admiral Togo        — fleet commander, multi-rail settlement
  Captain Benton      — tactical ops, anomaly detection
  King Kong           — bulk batch processing, large-scale settlement
  Hachiko             — watchdog, persistent monitoring

Plus KoreBridge 2.0 settlement (<500ms target), FATF/sanctions/KoreID 3.0
compliance, quantum lattice + HSM + MPC signing.

Endpoints:
  GET  /api/quest                       — full QUEST status across operators
  GET  /api/quest/operators             — list operator agents
  GET  /api/quest/operators/<name>      — single operator status
  POST /api/quest/settle                — KoreBridge 2.0 settlement (<500ms)
  POST /api/quest/sanctions/screen      — pre-settlement sanctions screen
  POST /api/quest/handshake             — quantum lattice handshake
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Dict

from flask import Blueprint, jsonify, request
from integration_registry import integration
from sovereign_stack import audit_anchor, enforce_omega_full

log = logging.getLogger("banking-portal.quest")

# ---------------------------------------------------------------------------
# W16-CLASSA-MIXED — durable payment idempotency on the settlement leg
#
# ``POST /api/quest/settle`` dispatches a KoreBridge 2.0 settlement through
# ``integration.post("kore-bridge", "/settle", ...)`` — a money-moving call.
# It now claims a durable (payment_id, instruction_hash) record BEFORE
# dispatch via the shared in-package guard
# ``korenet_infrastructure.payment.idempotency`` (same pattern as the
# sibling ``escrow_smartcontract.py`` W15-VAULT-RELEASE wiring) and records
# acknowledged|rejected|indeterminate AFTER. Guard unavailability, a
# duplicate, or an indeterminate prior claim refuses the dispatch — an
# unguarded settlement is never sent. The LICK+PNR+SENTINEL gates are
# unchanged; sanctions screen and quantum handshake are non-money and stay
# unguarded.
# ---------------------------------------------------------------------------
_IDEM = None
_IDEM_LOADED = False


def _payment_idempotency():
    """Lazily load the shared in-package idempotency helpers (W10 pattern)."""
    global _IDEM, _IDEM_LOADED
    if _IDEM_LOADED:
        return _IDEM
    _IDEM_LOADED = True
    try:
        from korenet_infrastructure.payment import idempotency as _idem_mod

        _IDEM = _idem_mod
    except Exception as exc:  # noqa: BLE001
        log.warning("payment idempotency helpers unavailable: %s", exc)
        _IDEM = None
    return _IDEM


def _guarded_settle_post(body: Dict[str, Any], *, correlation_id: str) -> Dict[str, Any]:
    """Claim→dispatch→finish around ``integration.post`` for /settle.

    Returns the integration result dict on a completed exchange; returns an
    honest error payload (never dispatches) when the guard is unavailable
    or the claim is duplicate/indeterminate.
    """
    idem = _payment_idempotency()
    guard = idem.new_payment_guard() if idem is not None else None
    if guard is None:
        return {
            "status": "error",
            "error": "IDEMPOTENCY_GUARD_UNAVAILABLE",
            "detail": "Durable payment idempotency guard unavailable; refusing dispatch",
        }
    leg_id = (
        f"QUEST-SETTLE:{body.get('kore_id', '')}:"
        f"{body.get('amount', '')}:{body.get('currency', '')}:"
        f"{body.get('from_bic', '')}>{body.get('to_bic', '')}"
    )
    instruction = {"service": "kore-bridge", "path": "/settle", "body": body}
    claim, claim_err = idem.claim_or_none(
        guard, leg_id, instruction, channel="banking-portal-quest"
    )
    cstatus = getattr(claim, "status", None) if claim is not None else None
    if claim is None or cstatus != "proceed":
        cdetail = (
            (getattr(claim, "detail", "") or claim_err or "")
            if claim is not None
            else (claim_err or "")
        )
        return {
            "status": "error",
            "error": f"IDEMPOTENT_{str(cstatus or 'error').upper()}",
            "detail": f"Quest settle leg {leg_id} not dispatched: {cdetail}",
        }
    try:
        result = integration.post(
            "kore-bridge", "/settle", body,
            correlation_id=correlation_id, kore_id=body.get("kore_id", ""),
        )
    except Exception as exc:  # noqa: BLE001 - transport failure = ambiguous
        idem.finish_leg(
            guard, leg_id, instruction, idem.STATUS_INDETERMINATE,
            detail=f"{type(exc).__name__}: {exc}",
        )
        raise
    http = result.get("http") if isinstance(result, dict) else None
    rstatus = result.get("status") if isinstance(result, dict) else None
    if rstatus == "ok":
        outcome = idem.STATUS_ACKNOWLEDGED
    elif isinstance(http, int) and 400 <= http < 500:
        outcome = idem.STATUS_REJECTED
    else:
        outcome = idem.STATUS_INDETERMINATE
    idem.finish_leg(
        guard, leg_id, instruction, outcome,
        detail=f"status={rstatus} http={http}",
    )
    return result


bp = Blueprint("quest", __name__, url_prefix="/api/quest")


# Named operator agents — full backend hookup via Sentinel & KoreOps.
OPERATORS = (
    {
        "name": "general-benjii",
        "title": "General Benjii",
        "role": "Strategic AI Orchestrator",
        "service": "kore-ops",
    },
    {
        "name": "admiral-togo",
        "title": "Admiral Togo",
        "role": "Fleet Settlement Commander",
        "service": "kore-router",
    },
    {
        "name": "captain-benton",
        "title": "Captain Benton",
        "role": "Tactical Anomaly Ops",
        "service": "sentinel",
    },
    {
        "name": "king-kong",
        "title": "King Kong",
        "role": "Bulk Batch Settlement",
        "service": "kore-settlement",
    },
    {
        "name": "hachiko",
        "title": "Hachiko",
        "role": "Persistent Watchdog",
        "service": "sentinel",
    },
)


def _corr() -> str:
    return request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())


@bp.route("", methods=["GET"])
@bp.route("/", methods=["GET"])
@enforce_omega_full("LICK")
def quest_summary():
    """Full status across all operators + bridge + compliance."""
    corr = _corr()
    operators_status = {}
    for op in OPERATORS:
        operators_status[op["name"]] = integration.get(
            op["service"],
            f"/quest/{op['name']}/status",
            correlation_id=corr,
        )

    bridge = integration.get("kore-bridge", "/version", correlation_id=corr)
    chain = integration.get("kore-chain", "/quantum/handshake", correlation_id=corr)
    compl = integration.get("kore-compliance", "/quest/policies", correlation_id=corr)
    koreid_v = integration.get("kore-id", "/version", correlation_id=corr)

    return jsonify(
        {
            "version": "QUEST/2.0",
            "korebridge": bridge,
            "korechain": chain,
            "compliance": compl,
            "koreid": koreid_v,
            "operators": operators_status,
            "correlation_id": corr,
        }
    )


@bp.route("/operators", methods=["GET"])
@enforce_omega_full("LICK")
def quest_operators():
    return jsonify({"operators": OPERATORS})


@bp.route("/operators/<name>", methods=["GET"])
@enforce_omega_full("LICK")
def quest_operator(name: str):
    op = next((o for o in OPERATORS if o["name"] == name), None)
    if not op:
        return (
            jsonify(
                {
                    "error": "unknown operator",
                    "available": [o["name"] for o in OPERATORS],
                }
            ),
            404,
        )
    corr = _corr()
    status = integration.get(
        op["service"], f"/quest/{name}/status", correlation_id=corr
    )
    return jsonify({"operator": op, "status": status, "correlation_id": corr})


@bp.route("/settle", methods=["POST"])
@enforce_omega_full("LICK", "PNR", "SENTINEL")
def quest_settle():
    """KoreBridge 2.0 settlement with <500ms target.

    Body: ``{from_bic, to_bic, amount, currency, kore_id, uetr}``
    """
    corr = _corr()
    body = request.get_json(silent=True) or {}
    required = ("from_bic", "to_bic", "amount", "currency", "kore_id")
    missing = [k for k in required if not body.get(k)]
    if missing:
        return jsonify({"error": "missing fields", "missing": missing}), 400

    t0 = time.perf_counter()
    bridge_res = _guarded_settle_post(body, correlation_id=corr)
    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    record = {
        "operation": "quest_settle",
        "request": body,
        "result": bridge_res,
        "elapsed_ms": elapsed_ms,
        "sla_met": elapsed_ms < 500,
        "correlation_id": corr,
    }
    audit_anchor.write(
        "quest_settle", record, correlation_id=corr, kore_id=body["kore_id"]
    )
    return jsonify(record)


@bp.route("/sanctions/screen", methods=["POST"])
@enforce_omega_full("LICK")
def quest_sanctions_screen():
    """FATF/sanctions/KoreID 3.0 pre-settlement screen."""
    corr = _corr()
    body = request.get_json(silent=True) or {}
    screen = integration.post(
        "kore-compliance",
        "/sanctions/screen",
        body,
        correlation_id=corr,
        kore_id=body.get("kore_id", ""),
    )
    audit_anchor.write(
        "quest_sanctions_screen",
        {"request": body, "result": screen},
        correlation_id=corr,
        kore_id=body.get("kore_id", ""),
    )
    return jsonify(screen)


@bp.route("/handshake", methods=["POST"])
@enforce_omega_full("LICK", "PNR")
def quest_handshake():
    """Quantum lattice handshake — required by KoreChain anchoring."""
    corr = _corr()
    body = request.get_json(silent=True) or {}
    h1 = integration.post("kore-chain", "/quantum/handshake", body, correlation_id=corr)
    h2 = integration.post(
        "quantum-satellite-mesh", "/handshake", body, correlation_id=corr
    )
    return jsonify(
        {"korechain_handshake": h1, "qsm_handshake": h2, "correlation_id": corr}
    )


__all__ = ["bp", "OPERATORS"]
