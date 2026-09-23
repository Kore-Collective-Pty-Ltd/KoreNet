"""Shared production fail-gate helpers for unified-API sovereign routers.

Used by life_ladder_router, atomic_settlement_router, and m1_token_router.

Provides:
- PNR preflight gate (state must be Armed, killSwitch must be clear) — fail-closed.
- LICK signing of response payloads.
- Structured error events routed to the correct Service Bus topic.

NO stubs, NO simulation, NO fallback data. When an upstream dependency is
unreachable, callers raise HTTP 503 with a structured error — never synthetic
success.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import HTTPException

from korenet_infrastructure.engines.lick_engine import LICKEngine
from korenet_infrastructure.runbook.http_auth import auth_headers

logger = logging.getLogger("KoreNet.SovereignGate")

PNR_PREFLIGHT_URL = os.environ.get("PNR_PREFLIGHT_URL", "https://pnr.korenet.cloud").rstrip("/")

# Error-category → Service Bus topic (matches AGENTS.md error routing table).
_ERROR_TOPICS = {
    "payment": "korenet-payment-errors",
    "settlement": "korenet-settlement-errors",
    "compliance": "korenet-compliance-errors",
    "infrastructure": "korenet-infrastructure-errors",
    "vault": "korenet-vault-errors",
    "auth": "korenet-vault-errors",
}

_lick = LICKEngine()


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def error_topic(category: str) -> str:
    return _ERROR_TOPICS.get(category, "korenet-infrastructure-errors")


def emit_error_event(
    *,
    code: str,
    message: str,
    category: str,
    correlation_id: str,
    source: str,
    severity: str = "HIGH",
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Log a structured error event and return it (caller routes to bus)."""
    event = {
        "correlationId": correlation_id,
        "severity": severity,
        "topic": error_topic(category),
        "source": source,
        "timestamp": utc_now(),
        "error": {"code": code, "message": message, "category": category},
        "context": context or {},
    }
    logger.error(json.dumps(event, ensure_ascii=False, default=str))
    return event


def lick_sign(payload: Dict[str, Any], variant: str = "any") -> Optional[Dict[str, str]]:
    """Return LICK signature headers for a payload, or None if no key is set."""
    try:
        sig = _lick.sign(payload, variant=variant)
        return {
            "x-lick-sig": sig.signature,
            "x-lick-ts": sig.timestamp,
            "x-lick-variant": sig.variant,
        }
    except ValueError as exc:
        # Key not configured — surface as a real configuration error, never silent.
        logger.warning("LICK signing unavailable: %s", exc)
        return None


def pnr_preflight(correlation_id: str, source: str) -> Dict[str, Any]:
    """Fail-closed PNR preflight gate.

    Raises HTTPException(503) unless PNR state is Armed and killSwitch is clear.
    Set PNR_PREFLIGHT_DISABLED=true (literal) only for governed dev environments.
    """
    if os.environ.get("PNR_PREFLIGHT_DISABLED", "").strip().lower() == "true":
        logger.warning("PNR_PREFLIGHT_DISABLED=true — gate skipped by operator policy")
        return {"state": "SKIPPED", "killSwitchArmed": False, "skipped": True}

    url = f"{PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status"
    headers = {"Accept": "application/json"}
    headers.update(auth_headers())
    req = urllib.request.Request(url, method="GET", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode())
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError, OSError) as exc:
        event = emit_error_event(
            code="PNR_PREFLIGHT_UNREACHABLE",
            message=f"PNR preflight endpoint unreachable: {exc}",
            category="infrastructure",
            correlation_id=correlation_id,
            source=source,
            severity="CRITICAL",
        )
        raise HTTPException(status_code=503, detail=event["error"]) from exc

    state_raw = body.get("state", body.get("State", "UNKNOWN"))
    kill = body.get("killSwitchArmed", body.get("KillSwitchArmed", True))
    armed = state_raw == 1 or str(state_raw).lower() == "armed"

    if kill:
        event = emit_error_event(
            code="PNR_KILLSWITCH_ARMED",
            message="PNR killSwitch is armed — execution refused",
            category="infrastructure",
            correlation_id=correlation_id,
            source=source,
            severity="CRITICAL",
        )
        raise HTTPException(status_code=423, detail=event["error"])

    if not armed:
        event = emit_error_event(
            code="PNR_NOT_ARMED",
            message=f"PNR state is '{state_raw}', expected Armed",
            category="infrastructure",
            correlation_id=correlation_id,
            source=source,
            severity="HIGH",
        )
        raise HTTPException(status_code=423, detail=event["error"])

    return {"state": "Armed", "killSwitchArmed": False, "skipped": False}


def require_pnr_armed(source: str, correlation_id: Optional[str] = None) -> None:
    """Refuse unless PNR is Armed and the kill-switch is clear.

    Thin fail-closed wrapper over :func:`pnr_preflight` for call sites that carry
    no correlation id. Returns ``None`` or raises; it deliberately hands back no
    verdict object, so a caller cannot mistake a refusal for a result.
    """
    pnr_preflight(correlation_id or f"pnr-gate-{uuid.uuid4().hex}", source)
