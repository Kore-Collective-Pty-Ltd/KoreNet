"""Shared production fail-gate helpers for unified-API sovereign routers.

Used by life_ladder_router, atomic_settlement_router, and m1_token_router.

Provides:
- PNR preflight gate (state must be Armed, killSwitch must be clear) — fail-closed.
- LICK signing of response payloads.
- Structured error events written to the transactional outbox and published
  to the correct Service Bus topic; the topic's Teams operations channel is
  notified by the subscribed auto-router (or directly when the bus is down).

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
    """Log a structured error event, route it, and return it.

    Routing (best-effort, never raises — this runs inside error paths):
    1. Transactional outbox — the durable append-only event store.
    2. Service Bus — the category-mapped korenet-*-errors topic. The topic's
       Teams operations channel is notified by the subscribed auto-router.
    3. Teams fallback — a direct channel post when the bus publish could not
       be acknowledged, so a broker outage never silences the failure.
    """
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
    _route_error_event(event)
    return event


def _route_error_event(event: Dict[str, Any]) -> None:
    """Outbox + Service Bus + Teams routing for a structured error event."""
    topic = str(event.get("topic") or "korenet-infrastructure-errors")
    error = event.get("error") or {}

    # 1. Transactional outbox — durable, fail-closed-aware commit. Failures
    #    here are logged loudly; the event is already logged above so it is
    #    never silent, but a missing outbox row means no replay path.
    try:
        from korenet_infrastructure.api.business_module_base import persist_event

        persist_event(
            "sovereign-error-events",
            f"ERROR:{error.get('code', 'UNKNOWN')}",
            str(event.get("correlationId") or error.get("code") or "unknown"),
            event,
        )
    except Exception as exc:  # noqa: BLE001 - never raise from an error path
        logger.critical("Error-event outbox write failed: %s", exc)

    # 2. Service Bus publish to the category-mapped topic.
    delivered = False
    try:
        from korenet_infrastructure.middleware import event_bus_singleton

        bus = event_bus_singleton.get_event_bus()
        if bus is not None:
            result = bus.publish(topic, event)
            delivered = isinstance(result, dict) and result.get("status") == "OK"
    except Exception as exc:  # noqa: BLE001
        logger.error("Error-event Service Bus publish failed topic=%s: %s", topic, exc)

    if delivered:
        return

    # 3. Direct Teams post to the topic's ops channel when the bus path could
    #    not confirm delivery (broker down / no conn string / SDK missing).
    try:
        from korenet_infrastructure.middleware import event_bus_singleton
        from korenet_infrastructure.middleware.event_bus_connector import (
            TOPIC_CHANNEL_MAP,
        )

        channel = TOPIC_CHANNEL_MAP.get(topic)
        teams = event_bus_singleton.get_teams()
        if channel and teams is not None:
            teams.send_to_teams(
                channel,
                f"[{event.get('severity', 'HIGH')}] {error.get('code', 'ERROR')}: "
                f"{error.get('message', '')} (source={event.get('source')}, "
                f"correlationId={event.get('correlationId')})",
            )
    except Exception as exc:  # noqa: BLE001
        logger.error("Error-event Teams fallback failed topic=%s: %s", topic, exc)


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
