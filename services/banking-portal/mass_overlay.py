"""
KoreNet Banking Portal — MASS Surveillance Overlay
==================================================

MASS (Multi-Agent Surveillance System) signals pinned to the top of the
360 view: sanctions hits, behavioural anomalies, corridor anomalies.

Endpoints:
  GET  /api/mass/<kore_id>              — overlay for one customer
  GET  /api/mass/<kore_id>/sanctions    — sanctions detail
  GET  /api/mass/<kore_id>/behaviour    — behavioural anomalies
  GET  /api/mass/<kore_id>/corridors    — corridor anomaly detail
  POST /api/mass/<kore_id>/ack          — acknowledge an alert
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict

from flask import Blueprint, jsonify, request
from integration_registry import integration
from sovereign_stack import audit_anchor, enforce_omega_full

log = logging.getLogger("banking-portal.mass")

bp = Blueprint("mass", __name__, url_prefix="/api/mass")


def _corr() -> str:
    return request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())


@bp.route("/<kore_id>", methods=["GET"])
@enforce_omega_full("LICK")
def mass_overlay(kore_id: str):
    """Composite MASS overlay — pulls all three streams in one shot."""
    corr = _corr()
    sanctions = integration.get(
        "mass", f"/sanctions/{kore_id}", correlation_id=corr, kore_id=kore_id
    )
    behaviour = integration.get(
        "mass", f"/behaviour/{kore_id}", correlation_id=corr, kore_id=kore_id
    )
    corridor = integration.get(
        "mass", f"/corridors/{kore_id}", correlation_id=corr, kore_id=kore_id
    )

    score = _aggregate_risk(sanctions, behaviour, corridor)
    payload = {
        "kore_id": kore_id,
        "risk_score": score,
        "sanctions": sanctions,
        "behaviour": behaviour,
        "corridor": corridor,
        "correlation_id": corr,
    }
    audit_anchor.write(
        "mass_overlay_view",
        {"kore_id": kore_id, "risk_score": score},
        correlation_id=corr,
        kore_id=kore_id,
    )
    return jsonify(payload)


@bp.route("/<kore_id>/sanctions", methods=["GET"])
@enforce_omega_full("LICK")
def mass_sanctions(kore_id: str):
    return jsonify(
        integration.get(
            "mass", f"/sanctions/{kore_id}", correlation_id=_corr(), kore_id=kore_id
        )
    )


@bp.route("/<kore_id>/behaviour", methods=["GET"])
@enforce_omega_full("LICK")
def mass_behaviour(kore_id: str):
    return jsonify(
        integration.get(
            "mass", f"/behaviour/{kore_id}", correlation_id=_corr(), kore_id=kore_id
        )
    )


@bp.route("/<kore_id>/corridors", methods=["GET"])
@enforce_omega_full("LICK")
def mass_corridors(kore_id: str):
    return jsonify(
        integration.get(
            "mass", f"/corridors/{kore_id}", correlation_id=_corr(), kore_id=kore_id
        )
    )


@bp.route("/<kore_id>/ack", methods=["POST"])
@enforce_omega_full("LICK", "SENTINEL")
def mass_ack(kore_id: str):
    """Acknowledge an alert. Records who and when."""
    corr = _corr()
    body = request.get_json(silent=True) or {}
    result = integration.post(
        "mass", f"/ack/{kore_id}", body, correlation_id=corr, kore_id=kore_id
    )
    audit_anchor.write(
        "mass_ack",
        {"kore_id": kore_id, "request": body, "result": result},
        correlation_id=corr,
        kore_id=kore_id,
    )
    return jsonify(result)


def _aggregate_risk(
    sanctions: Dict[str, Any], behaviour: Dict[str, Any], corridor: Dict[str, Any]
) -> str:
    """Coarse risk band — RED if any stream RED, AMBER if any AMBER, else GREEN.

    Each upstream returns ``data.band`` in {"GREEN","AMBER","RED"} when
    available. Absent streams are treated as UNKNOWN (do not lower risk).
    """
    bands = []
    for source in (sanctions, behaviour, corridor):
        if source.get("status") == "ok":
            bands.append((source.get("data") or {}).get("band", "UNKNOWN"))
        else:
            bands.append("UNKNOWN")
    if "RED" in bands:
        return "RED"
    if "AMBER" in bands:
        return "AMBER"
    if all(b == "GREEN" for b in bands):
        return "GREEN"
    return "UNKNOWN"


__all__ = ["bp"]
