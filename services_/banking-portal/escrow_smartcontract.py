"""
KoreNet Banking Portal — Escrow + Smart Contracts + Flash Mint + Loans
======================================================================

KoreChain-anchored escrow with LICK + PNR + arming gates on every fund
movement. Per knowledge note: KoreChain is the canonical anchor, not
Ethereum RPC.

Endpoints:
  POST  /api/escrow                — create escrow
  GET   /api/escrow/<id>           — status
  POST  /api/escrow/<id>/release   — release (LICK + PNR + ARMING + SENTINEL)
  POST  /api/escrow/<id>/refund    — refund (LICK + PNR + ARMING)
  POST  /api/flashmint             — initiate flash mint (LICK + PNR)
  POST  /api/flashmint/<id>/settle — settle flash mint
  POST  /api/loans                 — originate loan
  GET   /api/loans/<id>            — loan detail
  GET   /api/smart-contracts/<id>  — contract state
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict

from flask import Blueprint, jsonify, request
from integration_registry import integration
from sovereign_stack import audit_anchor, enforce_omega_full

log = logging.getLogger("banking-portal.escrow")

# ---------------------------------------------------------------------------
# W15-VAULT-RELEASE — durable payment idempotency on fund-moving endpoints
#
# Every POST below that moves or commits funds (escrow create/release/refund,
# flashmint initiate/settle, loan originate) now claims a durable
# (payment_id, instruction_hash) record BEFORE dispatch via the shared
# in-package guard ``korenet_infrastructure.payment.idempotency`` (which
# loads ``Scripts/payment_idempotency.py::PaymentGuard`` — the same guard
# the Scripts-layer executors use) and records
# acknowledged|rejected|indeterminate AFTER. payment_id is the stable
# economic leg identity (escrow/mint/loan identity — never timestamps or
# correlation ids); the full instruction is claimed so any mutation raises
# PaymentConflict (fail-closed). Guard unavailability or a duplicate /
# indeterminate claim refuses the dispatch — an unguarded fund movement is
# never sent. Read-only GETs pass through unguarded. The LICK+PNR+ARMING
# (+SENTINEL) gates are unchanged — this adds idempotency + truth, it does
# not open any path.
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


def _guarded_integration_post(
    service: str,
    path: str,
    body: Any,
    *,
    leg_key: str,
    correlation_id: str,
    kore_id: str = "",
) -> Dict[str, Any]:
    """Claim→dispatch→finish around ``integration.post`` for fund movement.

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
    leg_id = f"ESCROW-SC:{leg_key}"
    instruction = {"service": service, "path": path, "body": body}
    claim, claim_err = idem.claim_or_none(
        guard, leg_id, instruction, channel="banking-portal-escrow"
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
            "detail": f"Escrow leg {leg_id} not dispatched: {cdetail}",
        }
    try:
        result = integration.post(
            service, path, body, correlation_id=correlation_id, kore_id=kore_id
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
        # absent/error without a definitive 4xx — outcome ambiguous
        outcome = idem.STATUS_INDETERMINATE
    idem.finish_leg(
        guard, leg_id, instruction, outcome,
        detail=f"status={rstatus} http={http}",
    )
    return result

bp = Blueprint("escrow", __name__, url_prefix="/api")


def _corr() -> str:
    return request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())


# ── Escrow ───────────────────────────────────────────────────────────────


@bp.route("/escrow", methods=["POST"])
@enforce_omega_full("LICK", "PNR")
def escrow_create():
    body = request.get_json(silent=True) or {}
    required = ("from_kore_id", "to_kore_id", "amount", "currency")
    missing = [k for k in required if not body.get(k)]
    if missing:
        return jsonify({"error": "missing required fields", "missing": missing}), 400

    corr = _corr()
    body["anchor"] = "korechain"  # never default to ethereum-rpc
    result = _guarded_integration_post(
        "smart-contracts",
        "/escrow/create",
        body,
        leg_key=(
            f"escrow-create:{body['from_kore_id']}:{body['to_kore_id']}:"
            f"{body['amount']}:{body['currency']}"
        ),
        correlation_id=corr,
        kore_id=body["from_kore_id"],
    )

    if result.get("status") == "ok":
        anchor = integration.post(
            "kore-chain",
            "/anchor",
            {
                "event_type": "escrow_create",
                "payload": result.get("data", {}),
            },
            correlation_id=corr,
        )
        result["anchor_result"] = anchor

    audit_anchor.write(
        "escrow_create",
        {"request": body, "result": result},
        correlation_id=corr,
        kore_id=body["from_kore_id"],
    )
    return jsonify(result)


@bp.route("/escrow/<escrow_id>", methods=["GET"])
@enforce_omega_full("LICK")
def escrow_get(escrow_id: str):
    return jsonify(
        integration.get(
            "smart-contracts", f"/escrow/{escrow_id}", correlation_id=_corr()
        )
    )


@bp.route("/escrow/<escrow_id>/release", methods=["POST"])
@enforce_omega_full("LICK", "PNR", "ARMING", "SENTINEL")
def escrow_release(escrow_id: str):
    corr = _corr()
    body = request.get_json(silent=True) or {}
    result = _guarded_integration_post(
        "smart-contracts",
        f"/escrow/{escrow_id}/release",
        body,
        leg_key=f"escrow-release:{escrow_id}",
        correlation_id=corr,
    )
    if result.get("status") == "ok":
        anchor = integration.post(
            "kore-chain",
            "/anchor",
            {
                "event_type": "escrow_release",
                "escrow_id": escrow_id,
                "result": result.get("data", {}),
            },
            correlation_id=corr,
        )
        result["anchor_result"] = anchor
    audit_anchor.write(
        "escrow_release",
        {"escrow_id": escrow_id, "request": body, "result": result},
        correlation_id=corr,
    )
    return jsonify(result)


@bp.route("/escrow/<escrow_id>/refund", methods=["POST"])
@enforce_omega_full("LICK", "PNR", "ARMING")
def escrow_refund(escrow_id: str):
    corr = _corr()
    body = request.get_json(silent=True) or {}
    result = _guarded_integration_post(
        "smart-contracts",
        f"/escrow/{escrow_id}/refund",
        body,
        leg_key=f"escrow-refund:{escrow_id}",
        correlation_id=corr,
    )
    audit_anchor.write(
        "escrow_refund", {"escrow_id": escrow_id, "result": result}, correlation_id=corr
    )
    return jsonify(result)


# ── Flash Mint ───────────────────────────────────────────────────────────


@bp.route("/flashmint", methods=["POST"])
@enforce_omega_full("LICK", "PNR")
def flashmint_initiate():
    corr = _corr()
    body = request.get_json(silent=True) or {}
    result = _guarded_integration_post(
        "flash-mint",
        "/initiate",
        body,
        leg_key=(
            f"flashmint-initiate:{body.get('kore_id', '')}:"
            f"{body.get('amount', '')}:{body.get('currency', '')}"
        ),
        correlation_id=corr,
        kore_id=body.get("kore_id", ""),
    )
    audit_anchor.write(
        "flashmint_initiate",
        {"request": body, "result": result},
        correlation_id=corr,
        kore_id=body.get("kore_id", ""),
    )
    return jsonify(result)


@bp.route("/flashmint/<mint_id>/settle", methods=["POST"])
@enforce_omega_full("LICK", "PNR", "ARMING")
def flashmint_settle(mint_id: str):
    corr = _corr()
    body = request.get_json(silent=True) or {}
    result = _guarded_integration_post(
        "flash-mint",
        f"/settle/{mint_id}",
        body,
        leg_key=f"flashmint-settle:{mint_id}",
        correlation_id=corr,
    )
    audit_anchor.write(
        "flashmint_settle",
        {"mint_id": mint_id, "request": body, "result": result},
        correlation_id=corr,
    )
    return jsonify(result)


# ── Loans ────────────────────────────────────────────────────────────────


@bp.route("/loans", methods=["POST"])
@enforce_omega_full("LICK", "PNR")
def loan_originate():
    corr = _corr()
    body = request.get_json(silent=True) or {}
    result = _guarded_integration_post(
        "loans",
        "/originate",
        body,
        leg_key=(
            f"loan-originate:{body.get('kore_id', '')}:"
            f"{body.get('amount', '')}:{body.get('currency', '')}"
        ),
        correlation_id=corr,
        kore_id=body.get("kore_id", ""),
    )
    audit_anchor.write(
        "loan_originate",
        {"request": body, "result": result},
        correlation_id=corr,
        kore_id=body.get("kore_id", ""),
    )
    return jsonify(result)


@bp.route("/loans/<loan_id>", methods=["GET"])
@enforce_omega_full("LICK")
def loan_get(loan_id: str):
    return jsonify(integration.get("loans", f"/loan/{loan_id}", correlation_id=_corr()))


# ── Smart Contracts (read-through) ───────────────────────────────────────


@bp.route("/smart-contracts/<contract_id>", methods=["GET"])
@enforce_omega_full("LICK")
def smart_contract_get(contract_id: str):
    return jsonify(
        integration.get(
            "smart-contracts", f"/contracts/{contract_id}", correlation_id=_corr()
        )
    )


__all__ = ["bp"]
