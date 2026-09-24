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
    bridge_res = integration.post(
        "kore-bridge", "/settle", body, correlation_id=corr, kore_id=body["kore_id"]
    )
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
