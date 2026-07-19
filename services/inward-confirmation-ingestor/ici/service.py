"""Capture orchestration: parse -> persist -> emit. Capture-only.

Given a genuine inbound MT910 / camt.054 payload (or a gpi Tracker poll result),
persist the captured inward confirmation and emit an audit event. This module
performs NO ledger posting, NO reconciliation, NO payment state change.
"""

from __future__ import annotations

from typing import Optional

from .config import Settings
from .events import emit_error, emit_event
from .models import AckSource, InwardConfirmation
from .parsers import ParseError, parse_camt054, parse_mt910
from .security import lick_sign


class CaptureResult:
    def __init__(self, confirmation: InwardConfirmation, is_new: bool) -> None:
        self.confirmation = confirmation
        self.is_new = is_new

    def to_dict(self) -> dict:
        d = self.confirmation.evidence_dict()
        d["isNew"] = self.is_new
        return d


def _persist_and_emit(
    settings: Settings, store, conf: InwardConfirmation, correlation_id: str
) -> CaptureResult:
    is_new = store.upsert(conf)
    payload = conf.evidence_dict()
    sig = lick_sign(settings, payload)
    if sig:
        payload["lickSignature"] = sig
    emit_event(
        settings,
        event_type=(
            "InwardConfirmationCaptured" if is_new else "InwardConfirmationDuplicate"
        ),
        correlation_id=correlation_id,
        payload=payload,
    )
    return CaptureResult(conf, is_new)


def capture_message(
    settings: Settings,
    store,
    *,
    source: AckSource,
    raw: str,
    correlation_id: str,
    explicit_uetr: Optional[str] = None,
) -> CaptureResult:
    """Parse and capture a genuine inbound MT910 / camt.054 message."""
    try:
        if source == AckSource.MT910:
            conf = parse_mt910(raw, explicit_uetr=explicit_uetr)
        elif source == AckSource.CAMT_054:
            conf = parse_camt054(raw, explicit_uetr=explicit_uetr)
        else:
            raise ParseError(f"unsupported capture source: {source}")
    except ParseError as exc:
        emit_error(
            settings,
            code="INWARD_PARSE_FAILED",
            message=f"{source.value} parse failed: {exc}",
            correlation_id=correlation_id,
        )
        raise
    return _persist_and_emit(settings, store, conf, correlation_id)


def capture_gpi(
    settings: Settings, store, tracker, *, uetr: str, correlation_id: str
) -> Optional[CaptureResult]:
    """Pull the gpi Tracker for a UETR; capture only a real confirmation."""
    conf = tracker.poll(uetr)
    if conf is None:
        return None
    return _persist_and_emit(settings, store, conf, correlation_id)
