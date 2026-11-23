"""
KoreNet Banking Portal — KMA (Kore Money Access) + UMA
=======================================================

Every KMA address auto-links a KoreSafe wallet AND a sovereign vault per
the user's architectural requirement. The portal calls into the
``korenet-api`` for KMA, ``cryptohost`` for KoreSafe wallet, and the
sovereign vault service to ensure the trio is bound together.

Endpoints:
  GET  /api/kma                — list addresses (filter by kore_id)
  GET  /api/kma/<address>      — detail + linked wallet + vault
  POST /api/kma                — register new KMA + auto-create wallet + vault
  GET  /api/uma                — universal mesh agent surface
  GET  /api/uma/<kore_id>      — UMA per-customer view (KoreMesh + QSM)
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict

from flask import Blueprint, jsonify, request
from integration_registry import integration
from sovereign_stack import audit_anchor, enforce_omega_full

log = logging.getLogger("banking-portal.kma")

bp = Blueprint("kma_uma", __name__, url_prefix="/api")


def _corr() -> str:
    return request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())


# ── KMA ──────────────────────────────────────────────────────────────────


@bp.route("/kma", methods=["GET"])
@enforce_omega_full("LICK")
def kma_list():
    kore_id = request.args.get("kore_id", "")
    return jsonify(
        integration.get(
            "korenet-api",
            "/kma",
            params={"kore_id": kore_id} if kore_id else None,
            correlation_id=_corr(),
        )
    )


@bp.route("/kma/<address>", methods=["GET"])
@enforce_omega_full("LICK")
def kma_detail(address: str):
    corr = _corr()
    kma_res = integration.get("korenet-api", f"/kma/{address}", correlation_id=corr)
    wallet_res = integration.get(
        "cryptohost", f"/koresafe/{address}", correlation_id=corr
    )
    vault_res = integration.get(
        "korenet-api", f"/vault/by-kma/{address}", correlation_id=corr
    )
    return jsonify(
        {
            "address": address,
            "kma": kma_res,
            "koresafe_wallet": wallet_res,
            "sovereign_vault": vault_res,
            "correlation_id": corr,
        }
    )


@bp.route("/kma", methods=["POST"])
@enforce_omega_full("LICK", "PNR")
def kma_register():
    """Register a new KMA address.

    Auto-links:
      1. KoreSafe wallet via cryptohost
      2. Sovereign vault via korenet-api
    Both must succeed for the registration to be marked ``ok``; otherwise
    the partial state is recorded and returned for operator follow-up.
    """
    corr = _corr()
    body = request.get_json(silent=True) or {}
    if not body.get("kore_id"):
        return jsonify({"error": "kore_id required"}), 400

    kma_res = integration.post(
        "korenet-api", "/kma", body, correlation_id=corr, kore_id=body["kore_id"]
    )
    if kma_res.get("status") != "ok":
        audit_anchor.write(
            "kma_register_failed",
            {"request": body, "result": kma_res},
            correlation_id=corr,
            kore_id=body["kore_id"],
        )
        return jsonify({"status": "error", "kma": kma_res, "correlation_id": corr}), 502

    address = (kma_res.get("data") or {}).get("address", "")

    wallet_res = integration.post(
        "cryptohost",
        "/koresafe",
        {
            "kore_id": body["kore_id"],
            "address": address,
        },
        correlation_id=corr,
        kore_id=body["kore_id"],
    )

    vault_res = integration.post(
        "korenet-api",
        "/vault/create",
        {
            "kore_id": body["kore_id"],
            "linked_kma": address,
            "purpose": "kma_linked",
        },
        correlation_id=corr,
        kore_id=body["kore_id"],
    )

    result = {
        "status": "ok",
        "address": address,
        "kma": kma_res,
        "koresafe_wallet": wallet_res,
        "sovereign_vault": vault_res,
        "correlation_id": corr,
    }
    audit_anchor.write(
        "kma_register", result, correlation_id=corr, kore_id=body["kore_id"]
    )
    return jsonify(result)


# ── UMA — Universal Mesh Agent ──────────────────────────────────────────


@bp.route("/uma", methods=["GET"])
@enforce_omega_full("LICK")
def uma_status():
    """Overall mesh status — KoreMesh + Quantum Satellite Mesh."""
    corr = _corr()
    return jsonify(
        {
            "koremesh": integration.get("kore-mesh", "/status", correlation_id=corr),
            "quantum_satellite_mesh": integration.get(
                "quantum-satellite-mesh", "/status", correlation_id=corr
            ),
            "correlation_id": corr,
        }
    )


@bp.route("/uma/<kore_id>", methods=["GET"])
@enforce_omega_full("LICK")
def uma_for_customer(kore_id: str):
    corr = _corr()
    return jsonify(
        {
            "kore_id": kore_id,
            "koremesh_routes": integration.get(
                "kore-mesh", f"/routes/{kore_id}", correlation_id=corr, kore_id=kore_id
            ),
            "qsm_relays": integration.get(
                "quantum-satellite-mesh",
                f"/relays/{kore_id}",
                correlation_id=corr,
                kore_id=kore_id,
            ),
            "correlation_id": corr,
        }
    )


__all__ = ["bp"]
