"""Durable internal-outcome decision log for reconcile verdicts.

Each CONFIRMED / UNCONFIRMED verdict is an internal outcome that can advance
workflow (confirmation fan-out, escalation, bank ACK chase). Before the
verdict is relied on, a KoreID-chained ``InternalOutcomeDecision``
(``payment_truth.OutcomeDecisionLog`` semantics) is appended to a JSONL store
so the decision survives restart and is auditable.

A decision is an internal opinion for its declared scope ONLY — it is never
evidence of any counterparty outcome and can never satisfy
``beneficiary_credit`` / ``end_to_end`` evidence requirements.

The vendored ``payment_truth`` module sits flat in the service image
(keep byte-identical with ``services/shared/payment_truth.py``); the same
import pattern as ``pcr/idempotency.py`` is used.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
from typing import Any, Dict, Optional

logger = logging.getLogger("pcr.decision_log")

try:
    import payment_truth as _pt
except ImportError:  # pragma: no cover - dev checkout layout
    _service_root = os.path.abspath(
        os.path.join(os.path.dirname(__file__), os.pardir)
    )
    if _service_root not in sys.path:
        sys.path.insert(0, _service_root)
    try:
        import payment_truth as _pt  # type: ignore[no-redef]
    except ImportError:
        _pt = None

_lock = threading.Lock()
_log: Optional[Any] = _pt.OutcomeDecisionLog() if _pt is not None else None


def decision_log_path(settings: Any) -> str:
    """JSONL path for decision records; honours PCR_DECISION_LOG_PATH then
    <PCR_DATA_DIR>/decisions.jsonl (same data dir as the dedupe store)."""
    explicit = (os.getenv("PCR_DECISION_LOG_PATH") or "").strip()
    if explicit:
        return explicit
    data_dir = (getattr(settings, "dedup_path", "") or "/var/lib/pcr/dedupe.jsonl")
    base = os.path.dirname(data_dir) or "/var/lib/pcr"
    return os.path.join(base, "decisions.jsonl")


def record_verdict_decision(
    *,
    settings: Any,
    uetr: str,
    status: str,
    correlation_id: str,
    evidence_ref: str = "",
    detail: str = "",
) -> Optional[Dict[str, Any]]:
    """Append an InternalOutcomeDecision for one reconcile verdict.

    Mapping (internal opinion, never settlement evidence):
      * CONFIRMED     -> accept_for_purpose (cites the bank reference)
      * UNCONFIRMED   -> fail_closed (likely dropped; escalate/ACK-chase)
      * anything else -> no record (PENDING/NOT_FOUND are not outcomes)

    Fail-open with a loud warning when payment_truth is unavailable or the
    append fails — this is an audit control on a monitoring path, not a gate;
    blocking reconciliation on a logging failure would hide the very gaps the
    monitor exists to surface.
    """
    status_u = (status or "").upper()
    if status_u not in ("CONFIRMED", "UNCONFIRMED"):
        return None
    if _log is None or _pt is None:
        logger.warning(
            "payment_truth unavailable — PCR verdict decisions are NOT being "
            "recorded (uetr=%s status=%s)", uetr, status_u,
        )
        return None

    decision = (
        _pt.DECISION_ACCEPT_FOR_PURPOSE
        if status_u == "CONFIRMED"
        else _pt.DECISION_FAIL_CLOSED
    )
    scope = f"pcr:reconcile:{uetr}"
    rule_id = (
        "KORENET.PCR.CONFIRMATION_VERIFIED"
        if status_u == "CONFIRMED"
        else "KORENET.PCR.CONFIRMATION_MISSING"
    )
    next_action = (
        "emit_confirmation_resolved"
        if status_u == "CONFIRMED"
        else "escalate_and_request_bank_ack"
    )
    ref = (evidence_ref or "").strip() or f"pcr-verdict:{correlation_id}:{uetr}"
    try:
        with _lock:
            rec = _log.record(
                decision=decision,
                scope=scope,
                rule_id=rule_id,
                rule_version="1",
                decider="korenet:payment-confirmation-reconciler",
                next_authorised_action=next_action,
                evidence_ref=ref,
            )
    except _pt.PaymentTruthError as exc:
        logger.warning("PCR verdict decision rejected (uetr=%s): %s", uetr, exc)
        return None

    body = rec.as_dict()
    body["detail"] = detail
    path = decision_log_path(settings)
    try:
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(body, sort_keys=True) + "\n")
    except OSError as exc:
        logger.error(
            "PCR decision log append failed (%s) — decision recorded in "
            "memory only (uetr=%s)", exc, uetr,
        )
    return body
