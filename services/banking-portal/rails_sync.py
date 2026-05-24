"""
KoreNet Banking Portal — Rails Sync, UETR Sync, APO Heal
========================================================

POST /api/sync/rails  — fan out to every payment rail adapter (SARB RTGS,
                       PASA, SWIFT, FEDWIRE, CHAPS, RTP) and return a
                       digest of rail health + last-settled UETR per rail.
POST /api/sync/uetr   — given a UETR (36 chars, no hyphens per spec),
                       fetch the full hub-node visibility chain. Validates
                       the credit landing at the beneficiary bank (e.g.
                       Capitec) before reporting ``credited=true``.
POST /api/heal        — APO heal: walks every account in VISIBLE state
                       and advances it through DEPENDABLE → AVAILABLE →
                       SPENDABLE only after PASA node-desk crossing is
                       confirmed for the originating rail.

All three are LICK-signed, OPERATING_MODE-gated, and audit-anchored.
"""

from __future__ import annotations

import logging
import re
import uuid
from typing import Any, Dict, List

from flask import Blueprint, jsonify, request
from integration_registry import integration
from sovereign_stack import audit_anchor, enforce_omega_full

log = logging.getLogger("banking-portal.sync")

bp = Blueprint("rails_sync", __name__, url_prefix="/api")


# ── Rail catalog ──────────────────────────────────────────────────────────

RAILS = (
    {
        "id": "sarb-rtgs",
        "name": "SARB RTGS",
        "region": "ZA",
        "path": "/rails/sarb-rtgs/status",
    },
    {
        "id": "pasa",
        "name": "PASA Universal",
        "region": "ZA",
        "path": "/rails/pasa/status",
    },
    {"id": "swift", "name": "SWIFT GPI", "region": "GL", "path": "/rails/swift/status"},
    {
        "id": "fedwire",
        "name": "Fedwire",
        "region": "US",
        "path": "/rails/fedwire/status",
    },
    {"id": "chaps", "name": "CHAPS", "region": "UK", "path": "/rails/chaps/status"},
    {"id": "rtp", "name": "RTP", "region": "US", "path": "/rails/rtp/status"},
    {
        "id": "target2",
        "name": "TARGET2",
        "region": "EU",
        "path": "/rails/target2/status",
    },
    {
        "id": "samos",
        "name": "SAMOS RTGS",
        "region": "ZA",
        "path": "/rails/samos/status",
    },
)


# UETR format per spec: 36-char alphanumeric, no hyphens.
# Standard UUIDs with hyphens stripped also accepted on input.
_UETR_NORMALIZE = re.compile(r"-", flags=re.ASCII)
_UETR_VALIDATE = re.compile(r"^[0-9a-zA-Z]{36}$")


def normalize_uetr(value: str) -> str:
    """Strip hyphens and lower-case. Return empty string if invalid."""
    if not value:
        return ""
    cleaned = _UETR_NORMALIZE.sub("", value).strip()
    return cleaned if _UETR_VALIDATE.match(cleaned) else ""


# ── /api/sync/rails ───────────────────────────────────────────────────────


@bp.route("/sync/rails", methods=["POST", "GET"])
@enforce_omega_full("LICK")
def sync_rails():
    """Probe every rail and collect their last-settled UETR + health."""
    corr = request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())
    results: List[Dict[str, Any]] = []
    for rail in RAILS:
        probe = integration.get("korenet-api", rail["path"], correlation_id=corr)
        results.append(
            {
                "rail": rail["id"],
                "name": rail["name"],
                "region": rail["region"],
                **probe,
            }
        )

    digest = {
        "operation": "rails_sync",
        "correlation_id": corr,
        "rails": results,
        "summary": {
            "ok": sum(1 for r in results if r.get("status") == "ok"),
            "absent": sum(1 for r in results if r.get("status") == "absent"),
            "error": sum(1 for r in results if r.get("status") == "error"),
        },
    }
    audit_anchor.write("rails_sync", digest, correlation_id=corr)
    return jsonify(digest)


# ── /api/sync/uetr ────────────────────────────────────────────────────────


@bp.route("/sync/uetr", methods=["POST"])
@enforce_omega_full("LICK")
def sync_uetr():
    """Sync a single UETR through the hub-node visibility chain.

    Body: ``{"uetr": "<36-char no-hyphen>", "expected_bic": "CABLZAJJ"}``

    Returns:
        - ``credited``: bool — true only if the hub-node confirms a credit
          posting at the expected beneficiary BIC.
        - ``chain``: list of hop visibility records.
    """
    body = request.get_json(silent=True) or {}
    raw_uetr = body.get("uetr", "")
    uetr = normalize_uetr(raw_uetr)
    if not uetr:
        return (
            jsonify(
                {
                    "error": "invalid UETR — must be 36 alphanumeric chars (hyphens stripped)"
                }
            ),
            400,
        )

    expected_bic = (body.get("expected_bic") or "").upper()
    corr = request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())

    # Hub-node visibility chain (KoreMesh-routed).
    chain_res = integration.get(
        "kore-mesh",
        f"/uetr/{uetr}/chain",
        params={"expected_bic": expected_bic} if expected_bic else None,
        correlation_id=corr,
    )

    credited = False
    if chain_res.get("status") == "ok":
        chain_data = chain_res.get("data", {})
        for hop in chain_data.get("hops", []):
            if hop.get("bic") == expected_bic and hop.get("posting_state") in {
                "POSTED",
                "SETTLED",
                "CREDITED",
            }:
                credited = True
                break

    settlement_res = integration.get(
        "kore-settlement", f"/uetr/{uetr}", correlation_id=corr
    )
    oracle_res = integration.get("kore-oracle", f"/uetr/{uetr}", correlation_id=corr)

    payload = {
        "uetr": uetr,
        "expected_bic": expected_bic,
        "credited": credited,
        "hub_chain": chain_res,
        "settlement": settlement_res,
        "oracle": oracle_res,
        "correlation_id": corr,
    }
    audit_anchor.write(
        "uetr_sync",
        {"uetr": uetr, "credited": credited, "bic": expected_bic},
        correlation_id=corr,
    )
    return jsonify(payload)


# ── /api/heal ─────────────────────────────────────────────────────────────


@bp.route("/heal", methods=["POST"])
@enforce_omega_full("LICK", "PNR")
def apo_heal():
    """APO pipeline heal: VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE.

    Per PASA node-desk-crossing rule: do not advance ZA-region transactions
    out of VISIBLE until PASA confirms node-desk crossing. We poll PASA
    first and only then call the ledger's ``advance`` endpoint.
    """
    corr = request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())
    body = request.get_json(silent=True) or {}
    target_kore_id = (body.get("kore_id") or "").strip()
    if not target_kore_id:
        return jsonify({"error": "kore_id required"}), 400

    pasa = integration.get("korenet-api", "/rails/pasa/status", correlation_id=corr)
    pasa_crossed = (
        pasa.get("status") == "ok"
        and (pasa.get("data") or {}).get("node_desk_crossed") is True
    )

    advance_payload = {
        "kore_id": target_kore_id,
        "stages": ["VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE"],
        "pasa_crossed": pasa_crossed,
        "correlation_id": corr,
    }
    if not pasa_crossed:
        out = {
            "operation": "apo_heal",
            "kore_id": target_kore_id,
            "status": "blocked",
            "reason": "PASA node-desk not yet crossed — refusing to advance APO state",
            "pasa": pasa,
            "correlation_id": corr,
        }
        audit_anchor.write(
            "apo_heal_blocked", out, correlation_id=corr, kore_id=target_kore_id
        )
        return jsonify(out), 409

    advance_res = integration.post(
        "kore-ledger",
        f"/apo/advance/{target_kore_id}",
        advance_payload,
        correlation_id=corr,
        kore_id=target_kore_id,
    )

    out = {
        "operation": "apo_heal",
        "kore_id": target_kore_id,
        "status": advance_res.get("status", "unknown"),
        "advance": advance_res,
        "pasa": pasa,
        "correlation_id": corr,
    }
    audit_anchor.write("apo_heal", out, correlation_id=corr, kore_id=target_kore_id)
    return jsonify(out)


__all__ = ["bp", "normalize_uetr", "RAILS"]
