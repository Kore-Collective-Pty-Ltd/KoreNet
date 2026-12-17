"""Bounded, read-only reconciliation of explicitly supplied snapshots."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from matching import ReconError, reconcile
from money import CURRENCY_MINOR_UNITS, Money

MAX_RECORDS = 10000
MAX_TEXT = 512
MAX_AMOUNT_DIGITS = 128


@dataclass(frozen=True)
class ReconciliationRecord:
    id: str
    key: str
    amount: str


@dataclass(frozen=True)
class SourceSnapshot:
    organization_id: str
    entity_id: str
    source_system: str
    evidence_reference: str
    window_start_utc: datetime
    window_end_utc: datetime
    observed_at_utc: datetime
    complete: bool
    currency: str
    records: tuple[ReconciliationRecord, ...]


@dataclass(frozen=True)
class ReconciliationRequest:
    correlation_id: str
    causation_id: str
    organization_id: str
    entity_id: str
    currency: str
    evaluated_at_utc: datetime
    tolerance: str
    tolerance_policy_reference: str
    internal: SourceSnapshot
    external: SourceSnapshot


def _text(value: Any) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT:
        raise ReconError("Bounded nonblank context is required")
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ReconError("Control characters are not permitted in context")


def _utc(value: Any) -> None:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ReconError("Explicit UTC timestamps are required")


def _money(value: Any, currency: str) -> Money:
    if not isinstance(value, str) or len(value) > MAX_AMOUNT_DIGITS + 2:
        raise ReconError("Amount must be a bounded decimal string")
    if re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", value) is None:
        raise ReconError("Amount must use decimal notation without normalization")
    if sum(character.isdigit() for character in value) > MAX_AMOUNT_DIGITS:
        raise ReconError("Amount precision exceeds the comparison contract")
    try:
        return Money.of(value, currency)
    except Exception:
        raise ReconError("Invalid amount or currency scale") from None


def _snapshot(snapshot: SourceSnapshot, request: ReconciliationRequest) -> list[dict[str, Any]]:
    if not isinstance(snapshot, SourceSnapshot):
        raise ReconError("Typed source snapshots are required")
    for value in (snapshot.organization_id, snapshot.entity_id, snapshot.source_system, snapshot.evidence_reference):
        _text(value)
    if (snapshot.organization_id, snapshot.entity_id, snapshot.currency) != (
        request.organization_id, request.entity_id, request.currency
    ):
        raise ReconError("Source context does not match request")
    if snapshot.complete is not True:
        raise ReconError("Source completeness must be explicitly asserted")
    for value in (snapshot.window_start_utc, snapshot.window_end_utc, snapshot.observed_at_utc):
        _utc(value)
    if not snapshot.window_start_utc < snapshot.window_end_utc <= snapshot.observed_at_utc <= request.evaluated_at_utc:
        raise ReconError("Invalid source observation window")
    if not isinstance(snapshot.records, tuple) or len(snapshot.records) > MAX_RECORDS:
        raise ReconError("Source records must be a bounded immutable sequence")
    result = []
    for record in snapshot.records:
        if not isinstance(record, ReconciliationRecord):
            raise ReconError("Typed reconciliation records are required")
        _text(record.id)
        _text(record.key)
        result.append({"id": record.id, "key": record.key, "amount": _money(record.amount, request.currency)})
    return result


def compare_snapshots(request: ReconciliationRequest) -> dict[str, Any]:
    """Compare caller-supplied evidence; does not persist or authenticate it."""
    if not isinstance(request, ReconciliationRequest):
        raise ReconError("Typed reconciliation request is required")
    for value in (request.correlation_id, request.causation_id, request.organization_id,
                  request.entity_id, request.tolerance_policy_reference):
        _text(value)
    _utc(request.evaluated_at_utc)
    if not isinstance(request.currency, str) or request.currency not in CURRENCY_MINOR_UNITS:
        raise ReconError("An explicit supported uppercase currency is required")
    tolerance = _money(request.tolerance, request.currency)
    internal = _snapshot(request.internal, request)
    external = _snapshot(request.external, request)
    if request.internal.evidence_reference == request.external.evidence_reference:
        raise ReconError("Distinct source evidence references are required")
    if (request.internal.window_start_utc, request.internal.window_end_utc) != (
        request.external.window_start_utc, request.external.window_end_utc
    ):
        raise ReconError("Source observation windows must match")
    result = reconcile(internal, external, tolerance, request.currency)
    return {
        "contractVersion": "1.0.0",
        "correlationId": request.correlation_id,
        "causationId": request.causation_id,
        "timestampUtc": request.evaluated_at_utc.isoformat(),
        "scope": "supplied-snapshot-comparison",
        "provenance": "caller-supplied-unverified",
        "sourceAuthenticityVerified": False,
        "sourceCompletenessVerified": False,
        "tolerancePolicyVerified": False,
        "settlementVerified": False,
        "result": result,
    }