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
    result = integration.post(
        "smart-contracts",
        "/escrow/create",
        body,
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
    result = integration.post(
        "smart-contracts", f"/escrow/{escrow_id}/release", body, correlation_id=corr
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
    result = integration.post(
        "smart-contracts", f"/escrow/{escrow_id}/refund", body, correlation_id=corr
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
    result = integration.post(
        "flash-mint",
        "/initiate",
        body,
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
    result = integration.post(
        "flash-mint", f"/settle/{mint_id}", body, correlation_id=corr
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
    result = integration.post(
        "loans",
        "/originate",
        body,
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
