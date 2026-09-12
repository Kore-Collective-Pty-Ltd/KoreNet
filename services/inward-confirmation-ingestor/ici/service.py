"""Capture orchestration: parse -> persist -> emit. Capture-only.

Given a genuine inbound MT910 / camt.054 payload (or a gpi Tracker poll result),
persist the captured inward confirmation and emit an audit event. This module
performs NO ledger posting, NO reconciliation, NO payment state change.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Optional

from .config import Settings
from .events import emit_error, emit_event
from .models import AckSource, InwardConfirmation, InwardStatement, SystemAck
from .parsers import (
    ParseError,
    parse_bank_api_statement,
    parse_camt029,
    parse_camt052,
    parse_camt053,
    parse_camt054,
    parse_camt056,
    parse_mt012,
    parse_mt019,
    parse_mt19x,
    parse_mt900,
    parse_mt910,
    parse_mt940,
    parse_mt942,
    parse_mt950,
    parse_pacs002,
    parse_pain002,
)
from .security import lick_sign

# Messages that correlate on UETR and land in the confirmations store.
_CONFIRMATION_PARSERS = {
    AckSource.MT900: parse_mt900,
    AckSource.MT910: parse_mt910,
    AckSource.MT199: parse_mt19x,
    AckSource.MT299: parse_mt19x,
    AckSource.CAMT_054: parse_camt054,
    AckSource.PACS_002: parse_pacs002,
    AckSource.PAIN_002: parse_pain002,
    AckSource.CAMT_029: parse_camt029,
    AckSource.CAMT_056: parse_camt056,
}

# Multi-entry account statements — no per-message UETR.
_STATEMENT_PARSERS = {
    AckSource.MT940: parse_mt940,
    AckSource.MT942: parse_mt942,
    AckSource.MT950: parse_mt950,
    AckSource.CAMT_052: parse_camt052,
    AckSource.CAMT_053: parse_camt053,
    AckSource.BANK_API: parse_bank_api_statement,
}

# SWIFT network system messages — correlate by MIR/MUR.
_SYSTEM_ACK_PARSERS = {
    AckSource.MT012: parse_mt012,
    AckSource.MT019: parse_mt019,
}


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
    """Parse and capture a genuine inbound UETR-correlated confirmation."""
    parser = _CONFIRMATION_PARSERS.get(source)
    if parser is None:
        raise ParseError(f"unsupported capture source: {source}")
    try:
        conf = parser(raw, explicit_uetr=explicit_uetr)
    except ParseError as exc:
        emit_error(
            settings,
            code="INWARD_PARSE_FAILED",
            message=f"{source.value} parse failed: {exc}",
            correlation_id=correlation_id,
        )
        raise
    return _persist_and_emit(
        settings, store, replace(conf, raw_payload=raw), correlation_id
    )


class StatementCaptureResult:
    def __init__(self, statement: InwardStatement, is_new: bool) -> None:
        self.statement = statement
        self.is_new = is_new

    def to_dict(self) -> dict:
        d = self.statement.to_dict()
        d["isNew"] = self.is_new
        return d


def capture_statement(
    settings: Settings,
    store,
    *,
    source: AckSource,
    raw: str,
    correlation_id: str,
) -> StatementCaptureResult:
    """Parse and capture an inbound account statement (MT940/942/950, camt.053)."""
    parser = _STATEMENT_PARSERS.get(source)
    if parser is None:
        raise ParseError(f"unsupported statement source: {source}")
    try:
        stmt = parser(raw)
    except ParseError as exc:
        emit_error(
            settings,
            code="INWARD_STATEMENT_PARSE_FAILED",
            message=f"{source.value} parse failed: {exc}",
            correlation_id=correlation_id,
        )
        raise

    stmt = replace(stmt, raw_payload=raw)
    is_new = store.upsert_statement(stmt)
    payload = stmt.to_dict()
    sig = lick_sign(settings, payload)
    if sig:
        payload["lickSignature"] = sig
    emit_event(
        settings,
        event_type=(
            "InwardStatementCaptured" if is_new else "InwardStatementDuplicate"
        ),
        correlation_id=correlation_id,
        payload=payload,
    )
    return StatementCaptureResult(stmt, is_new)


class SystemAckCaptureResult:
    def __init__(self, ack: SystemAck, is_new: bool) -> None:
        self.ack = ack
        self.is_new = is_new

    def to_dict(self) -> dict:
        d = self.ack.to_dict()
        d["isNew"] = self.is_new
        return d


def capture_system_ack(
    settings: Settings,
    store,
    *,
    source: AckSource,
    raw: str,
    correlation_id: str,
) -> SystemAckCaptureResult:
    """Capture a SWIFT network system message (MT012 delivery / MT019 abort).

    An MT019 means the original message was NOT delivered. It is routed as a
    settlement error so the failure is surfaced rather than silently stored.
    """
    parser = _SYSTEM_ACK_PARSERS.get(source)
    if parser is None:
        raise ParseError(f"unsupported system-ack source: {source}")
    try:
        ack = parser(raw)
    except ParseError as exc:
        emit_error(
            settings,
            code="INWARD_SYSTEM_ACK_PARSE_FAILED",
            message=f"{source.value} parse failed: {exc}",
            correlation_id=correlation_id,
        )
        raise

    ack = replace(ack, raw_payload=raw)
    is_new = store.upsert_system_ack(ack)
    payload = ack.to_dict()
    sig = lick_sign(settings, payload)
    if sig:
        payload["lickSignature"] = sig
    emit_event(
        settings,
        event_type=(
            "InwardSystemAckCaptured" if is_new else "InwardSystemAckDuplicate"
        ),
        correlation_id=correlation_id,
        payload=payload,
    )
    if not ack.delivered:
        emit_error(
            settings,
            code="SWIFT_MESSAGE_ABORTED",
            message=(
                f"{source.value} abort for MIR={ack.mir or '-'} MUR={ack.mur or '-'} "
                f"reason={ack.reason_code or 'unstated'}: the original message was "
                "NOT delivered"
            ),
            correlation_id=correlation_id,
        )
    return SystemAckCaptureResult(ack, is_new)


def capture_gpi(
    settings: Settings, store, tracker, *, uetr: str, correlation_id: str
) -> Optional[CaptureResult]:
    """Pull the gpi Tracker for a UETR; capture only a real confirmation."""
    conf = tracker.poll(uetr)
    if conf is None:
        return None
    return _persist_and_emit(settings, store, conf, correlation_id)
