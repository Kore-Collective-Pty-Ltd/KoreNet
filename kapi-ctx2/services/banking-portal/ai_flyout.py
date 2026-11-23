"""
KoreNet Banking Portal — AI Enterprise Chat Flyout
==================================================

Right-rail chat panel scoped per ``customer_kore_id``. Builds a RAG
context bundle from the 360 view + ledger + ticket history + Sentinel
events + UV pipeline, then forwards to:
  1. ``african-ai-engine`` sidecar (primary), and
  2. ``kore-ai`` (secondary, used for governance/compliance answers).

Endpoints:
  POST /api/ai/chat              — chat turn, per-customer
  POST /api/ai/chat/global       — non-customer-scoped chat (operator)
  GET  /api/ai/health            — connectivity probe
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List

from customer360 import aggregate as aggregate_360
from flask import Blueprint, jsonify, request
from integration_registry import integration
from sovereign_stack import audit_anchor, enforce_omega_full

log = logging.getLogger("banking-portal.ai")

bp = Blueprint("ai_flyout", __name__, url_prefix="/api/ai")


def _corr() -> str:
    return request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())


def _build_context(kore_id: str, corr: str) -> Dict[str, Any]:
    """Assemble RAG bundle for the AI. Only ``ok`` sections are included."""
    if not kore_id:
        return {}
    full = aggregate_360(kore_id, correlation_id=corr)
    ctx: Dict[str, Any] = {"kore_id": kore_id, "sections": {}}
    for name, section in full.get("sections", {}).items():
        if section.get("status") == "ok":
            ctx["sections"][name] = section.get("data")
    return ctx


@bp.route("/health", methods=["GET"])
def ai_health():
    return jsonify(
        {
            "african_ai": integration.health("african-ai"),
            "kore_ai": integration.health("kore-ai"),
        }
    )


@bp.route("/chat", methods=["POST"])
@enforce_omega_full("LICK")
def chat():
    """Per-customer chat turn.

    Body: ``{kore_id, prompt, history?:[{role,content}], turn?:int}``
    """
    body = request.get_json(silent=True) or {}
    kore_id = (body.get("kore_id") or "").strip()
    prompt = (body.get("prompt") or "").strip()
    if not (kore_id and prompt):
        return jsonify({"error": "kore_id and prompt required"}), 400

    corr = _corr()
    context = _build_context(kore_id, corr)
    forward = {
        "prompt": prompt,
        "history": body.get("history", []),
        "context": context,
        "kore_id": kore_id,
        "turn": body.get("turn", 0),
    }
    primary = integration.post(
        "african-ai", "/chat", forward, correlation_id=corr, kore_id=kore_id
    )
    secondary = None
    if primary.get("status") != "ok":
        secondary = integration.post(
            "kore-ai", "/chat", forward, correlation_id=corr, kore_id=kore_id
        )

    audit_anchor.write(
        "ai_chat",
        {
            "kore_id": kore_id,
            "prompt": prompt[:300],
            "primary_status": primary.get("status"),
            "secondary_status": (secondary or {}).get("status"),
        },
        correlation_id=corr,
        kore_id=kore_id,
    )
    return jsonify(
        {
            "kore_id": kore_id,
            "primary": primary,
            "secondary": secondary,
            "correlation_id": corr,
        }
    )


@bp.route("/chat/global", methods=["POST"])
@enforce_omega_full("LICK")
def chat_global():
    body = request.get_json(silent=True) or {}
    prompt = (body.get("prompt") or "").strip()
    if not prompt:
        return jsonify({"error": "prompt required"}), 400
    corr = _corr()
    forward = {"prompt": prompt, "history": body.get("history", []), "kore_id": ""}
    primary = integration.post("african-ai", "/chat", forward, correlation_id=corr)
    secondary = integration.post("kore-ai", "/chat", forward, correlation_id=corr)
    audit_anchor.write(
        "ai_chat_global",
        {
            "prompt": prompt[:300],
            "primary_status": primary.get("status"),
            "secondary_status": secondary.get("status"),
        },
        correlation_id=corr,
    )
    return jsonify({"primary": primary, "secondary": secondary, "correlation_id": corr})


__all__ = ["bp"]
