"""KoreNet = LIFE invariant for the Sovereign Business Suite.

Cosmic universal rule (immutable):

    KoreNet = LIFE. There is no KoreNet without LIFE, and no LIFE without
    KoreNet.

This module turns that rule into enforceable, verifiable code that is woven
through the single ``BusinessEventPublisher.publish()`` chokepoint every module
write already passes through. Concretely, every state-changing business event:

  1. Is evaluated against the LIFE ladder (Liquidity / Identity / Finality /
     Evidence) via the canonical PNR preflight + sovereign gate.
  2. Carries a LICK-anchored ``__life__`` envelope embedded in the persisted,
     immutable event record, so the LIFE proof is part of the audit trail.
  3. In ``enforce`` mode, is gated FAIL-CLOSED: if LIFE is not green (PNR not
     Armed, kill-switch armed, or PNR unreachable) the write is refused with a
     real HTTP error rather than silently degraded.

Modes (env ``BUSINESS_SUITE_LIFE_MODE``):

  * ``off``     - stamp only, no gate (local unit tests).
  * ``audit``   - default; best-effort LIFE state is stamped, writes proceed,
                  RED is logged + error-routed but not blocked.
  * ``enforce`` - production posture; state-changing writes are blocked unless
                  LIFE is green. This is the fail-gated, no-fallback path.

The authoritative gate reuses ``korenet_infrastructure.api._sovereign_gate``
(the same primitive the runbook executor uses), so the suite cannot be more
permissive than the rest of the platform.
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from typing import Any, Dict, Optional

from fastapi import HTTPException

logger = logging.getLogger("KoreNet.BusinessSuite.LIFE")

LIFE_RULE = "KoreNet=LIFE"
LIFE_SOURCE_PREFIX = "business-suite"

# Cache LIFE state briefly so a burst of writes does not hammer PNR. The
# authoritative enforce-mode gate always re-checks PNR directly.
_LIFE_STATE_TTL_S = int(os.environ.get("BUSINESS_SUITE_LIFE_STATE_TTL", "5"))
_state_cache: Dict[str, Any] = {"at": 0.0, "value": None}


def life_mode() -> str:
    """Return the active LIFE enforcement mode (off | audit | enforce)."""
    return os.environ.get("BUSINESS_SUITE_LIFE_MODE", "audit").strip().lower()


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def new_correlation_id(payload: Optional[Dict[str, Any]] = None) -> str:
    """Derive a correlationId from the payload or mint a fresh one."""
    if payload:
        for key in ("correlationId", "correlation_id", "corrId"):
            val = payload.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    return f"life-{uuid.uuid4().hex[:24]}"


def _life_state_uncached(correlation_id: str, source: str) -> Dict[str, Any]:
    """Best-effort, non-raising snapshot of the LIFE state for stamping.

    Maps the canonical PNR preflight result onto the LIFE ladder rungs:
      * GREEN  - PNR Armed, kill-switch clear (full LIFE).
      * SKIPPED- PNR gate disabled by governed operator policy.
      * RED     - kill-switch armed, not Armed, or PNR unreachable.
    """
    try:
        from .._sovereign_gate import pnr_preflight

        pnr = pnr_preflight(correlation_id, source)
        if pnr.get("skipped"):
            return {
                "state": "SKIPPED",
                "rungs": {"liquidity": "skip", "identity": "skip",
                          "finality": "skip", "evidence": "ok"},
                "pnr": "SKIPPED",
                "killSwitchArmed": False,
                "reachable": True,
            }
        return {
            "state": "GREEN",
            "rungs": {"liquidity": "ok", "identity": "ok",
                      "finality": "ok", "evidence": "ok"},
            "pnr": pnr.get("state", "Armed"),
            "killSwitchArmed": bool(pnr.get("killSwitchArmed", False)),
            "reachable": True,
        }
    except HTTPException as exc:
        detail = exc.detail
        code = None
        if isinstance(detail, dict):
            code = detail.get("code") or detail.get("error", {}).get("code") \
                if isinstance(detail.get("error"), dict) else detail.get("code")
        kill = exc.status_code == 423
        return {
            "state": "RED",
            "rungs": {"liquidity": "fail", "identity": "unknown",
                      "finality": "fail", "evidence": "ok"},
            "pnr": "KILLSWITCH" if kill else "NOT_ARMED_OR_UNREACHABLE",
            "killSwitchArmed": kill,
            "reachable": exc.status_code != 503,
            "status": exc.status_code,
            "reason": code or "pnr-gate-closed",
        }
    except Exception as exc:  # noqa: BLE001 - stamping must never raise
        return {
            "state": "RED",
            "rungs": {"liquidity": "unknown", "identity": "unknown",
                      "finality": "unknown", "evidence": "ok"},
            "pnr": "ERROR",
            "killSwitchArmed": False,
            "reachable": False,
            "reason": str(exc)[:160],
        }


def life_state(correlation_id: str, source: str, *, fresh: bool = False) -> Dict[str, Any]:
    """Cached (TTL ~5s) best-effort LIFE state snapshot."""
    now = time.time()
    if not fresh and _state_cache["value"] is not None \
            and (now - _state_cache["at"]) < _LIFE_STATE_TTL_S:
        return dict(_state_cache["value"])
    value = _life_state_uncached(correlation_id, source)
    _state_cache["value"] = value
    _state_cache["at"] = now
    return dict(value)


def life_stamp(
    module: str,
    action: str,
    correlation_id: str,
    *,
    fresh: bool = False,
) -> Dict[str, Any]:
    """Build the LICK-anchored ``__life__`` envelope embedded in every event."""
    source = f"{LIFE_SOURCE_PREFIX}/{module}"
    state = life_state(correlation_id, source, fresh=fresh)
    envelope: Dict[str, Any] = {
        "rule": LIFE_RULE,
        "mode": life_mode(),
        "state": state.get("state"),
        "rungs": state.get("rungs"),
        "pnr": state.get("pnr"),
        "killSwitchArmed": state.get("killSwitchArmed", False),
        "module": module,
        "action": action,
        "correlationId": correlation_id,
        "at": _now_iso(),
        "anchored": False,
    }
    # LICK-anchor the LIFE envelope so its integrity is verifiable downstream.
    try:
        from .._sovereign_gate import lick_sign

        sig = lick_sign(
            {"rule": LIFE_RULE, "module": module, "action": action,
             "correlationId": correlation_id, "state": envelope["state"]},
            variant="sovereign",
        )
        if sig:
            envelope["lick"] = sig
            envelope["anchored"] = True
    except Exception as exc:  # noqa: BLE001 - anchoring is best-effort
        logger.debug("LIFE LICK anchoring unavailable: %s", exc)
    return envelope


def enforce_life(
    module: str,
    action: str,
    correlation_id: str,
    *,
    state_changing: bool = True,
) -> Dict[str, Any]:
    """Gate + stamp a business operation against the KoreNet = LIFE invariant.

    Returns the ``__life__`` envelope to embed in the event. In ``enforce`` mode
    a state-changing operation is refused FAIL-CLOSED via the canonical PNR
    preflight gate (raising HTTPException 423/503) when LIFE is not green.
    """
    mode = life_mode()
    source = f"{LIFE_SOURCE_PREFIX}/{module}"

    if mode == "enforce" and state_changing:
        # Authoritative, fail-closed check: pnr_preflight raises on RED.
        from .._sovereign_gate import pnr_preflight

        pnr_preflight(correlation_id, source)  # raises 423/503 if not green
        # Invalidate cached snapshot so the stamp reflects the just-verified state.
        return life_stamp(module, action, correlation_id, fresh=True)

    envelope = life_stamp(module, action, correlation_id)
    if mode == "audit" and state_changing and envelope.get("state") == "RED":
        # Audit mode never blocks, but a RED LIFE state on a write is a real
        # signal that must be error-routed, never silently swallowed.
        try:
            from .._sovereign_gate import emit_error_event

            emit_error_event(
                code="LIFE_STATE_RED",
                message=f"{module}.{action} proceeded with RED LIFE state (audit mode)",
                category="infrastructure",
                correlation_id=correlation_id,
                source=source,
                severity="HIGH",
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("LIFE RED audit-route failed: %s", exc)
    return envelope


def life_status() -> Dict[str, Any]:
    """Operator-facing LIFE invariant status for the suite (no gate side-effects)."""
    cid = new_correlation_id()
    state = life_state(cid, f"{LIFE_SOURCE_PREFIX}/status")
    mode = life_mode()
    return {
        "rule": LIFE_RULE,
        "statement": "There is no KoreNet without LIFE, and no LIFE without KoreNet.",
        "mode": mode,
        "enforced": mode == "enforce",
        "state": state.get("state"),
        "rungs": state.get("rungs"),
        "pnr": state.get("pnr"),
        "killSwitchArmed": state.get("killSwitchArmed", False),
        "reachable": state.get("reachable"),
        "stateTtlSeconds": _LIFE_STATE_TTL_S,
        "checkedAt": _now_iso(),
    }
