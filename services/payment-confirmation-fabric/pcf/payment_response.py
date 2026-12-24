"""Failed-payment response handling and per-payment coverage matrix.

Omega 7.7.7 v1.4 operating contract:

* every submitted payment remains represented in the coverage matrix until an
  authenticated provider outcome exists or an exception has been assigned;
* conflicting gpi/pacs.002/statement/bank-native evidence is preserved in full,
  puts the payment on HOLD, blocks FINAL and opens reconciliation evidence —
  never an automatic resend;
* failed/rejected/returned outcomes, material evidence conflicts and overdue
  provider responses emit deterministic, deduplicated incident envelopes onto
  the payment or settlement error topics for Teams routing.

This module has no payment-execution authority. It writes only operational
evidence state through the existing PCF generic state store and emits audit /
incident events. It never reconstructs, retransmits or resubmits a payment.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
)

logger = logging.getLogger("pcf.payment_response")

COVERAGE_DOMAIN = "PAYMENT_COVERAGE"
INCIDENT_DOMAIN = "FAILED_RESPONSE_INCIDENT"

PAYMENT_ERROR_TOPIC = os.environ.get(
    "PCF_PAYMENT_ERROR_TOPIC", "korenet-payment-errors"
)
SETTLEMENT_ERROR_TOPIC = os.environ.get(
    "PCF_SETTLEMENT_ERROR_TOPIC", "korenet-settlement-errors"
)
INFRASTRUCTURE_ERROR_TOPIC = os.environ.get(
    "PCF_INFRASTRUCTURE_ERROR_TOPIC", "korenet-infrastructure-errors"
)

NEGATIVE_OUTCOMES = frozenset({"REJECTED", "FAILED", "RETURNED", "REVERSED"})
POSITIVE_OUTCOMES = frozenset({"ACCEPTED", "SETTLED", "CREDITED", "POSTED"})
TERMINAL_OUTCOMES = NEGATIVE_OUTCOMES | {"CREDITED", "SETTLED"}

_REJECT_TOKENS = {"RJCT", "REJECTED", "REJECT", "DENIED", "DECLINED"}
_FAILED_TOKENS = {"FAILED", "FAIL", "ERROR", "ABORT", "NAK", "CANCELLED", "CANCELED"}
_RETURNED_TOKENS = {"RETURNED", "RETURN", "RETN", "RTND"}
_REVERSED_TOKENS = {"REVERSED", "REVERSAL", "RVSL", "CHARGEBACK"}
_ACCEPT_TOKENS = {"ACCEPTED", "ACCP", "ACSC", "ACSP", "ACK", "PDNG_ACCEPTED"}
_SETTLED_TOKENS = {"SETTLED", "SETTLEMENT_FINAL", "CONFIRMED", "COMPLETED"}
_CREDIT_TOKENS = {"ACCC", "CREDITED", "CREDIT_CONFIRMED", "CRDT_CONFIRMED", "POSTED"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso_now() -> str:
    return utcnow().isoformat()


def parse_ts(value: Any) -> Optional[datetime]:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        if not text:
            return None
        try:
            dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            try:
                dt = datetime.fromisoformat(
                    text.replace(" ", "T", 1).replace("Z", "+00:00")
                )
            except ValueError:
                return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def canonical_json(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False
    )


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def stable_id(prefix: str, *parts: Any, length: int = 32) -> str:
    return prefix + sha256_text(canonical_json(parts))[:length].upper()


def _first(row: Mapping[str, Any], *keys: str) -> Any:
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return value
    return None


def _norm_status(value: Any) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", str(value or "").upper()).strip("_")


def _tokens(value: Any) -> set[str]:
    status = _norm_status(value)
    return {status, *status.split("_")} if status else set()


def _raw_status_text(row: Mapping[str, Any]) -> str:
    parts = [
        _first(row, "ack_status", "status", "transaction_status", "response_status"),
        _first(row, "reason_code", "reject_reason", "return_reason", "status_reason"),
    ]
    explicit = " ".join(str(p) for p in parts if p not in (None, ""))
    if explicit:
        return explicit
    raw = row.get("raw_payload")
    if isinstance(raw, str) and len(raw) <= 20000:
        return raw
    return ""


def classify_status(
    status_text: Any, *, credit_debit: Any = None, reversal: bool = False
) -> str:
    """Classify a provider response without translating beyond its meaning."""
    if reversal:
        return "REVERSED"
    tokens = _tokens(status_text)
    dc = str(credit_debit or "").upper()
    if tokens & _REVERSED_TOKENS:
        return "REVERSED"
    if tokens & _RETURNED_TOKENS:
        return "RETURNED"
    if tokens & _REJECT_TOKENS:
        return "REJECTED"
    if tokens & _FAILED_TOKENS:
        return "FAILED"
    if tokens & _CREDIT_TOKENS or dc in ("C", "CRDT", "CREDIT"):
        return "CREDITED"
    if tokens & _SETTLED_TOKENS:
        return "SETTLED"
    if tokens & _ACCEPT_TOKENS:
        return "ACCEPTED"
    if tokens & {"PDNG", "PENDING", "IN_TRANSIT", "ACWP", "RCVD"}:
        return "PENDING"
    return "UNKNOWN"


def _decimal(value: Any) -> Optional[Decimal]:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _row_hash(row: Mapping[str, Any]) -> str:
    redacted = {
        key: value
        for key, value in row.items()
        if key not in {"raw_payload", "rawPayload"}
    }
    return sha256_text(canonical_json(redacted))


def _evidence_ref(row: Mapping[str, Any], table: str) -> str:
    explicit = _first(row, "evidence_ref", "evidenceRef", "evidence_reference")
    if explicit:
        return str(explicit)
    row_id = _first(row, "id", "statement_pk", "entry_ref", "payment_id", "uetr")
    return f"{table}:{row_id if row_id is not None else _row_hash(row)[:16]}"


def _is_authenticated(row: Mapping[str, Any]) -> bool:
    """Whether a row is provider evidence rather than an internal claim.

    The settlement evidence tables are written only by the authenticated
    ingestor path. A raw/content hash or evidence reference is strong proof;
    a bank-assigned reference plus bank/source identity is accepted for rows
    captured before raw-hash retention existed.
    """
    if any(
        row.get(key)
        for key in (
            "content_hash",
            "raw_payload_hash",
            "rawPayloadSha256",
            "source_sha256",
        )
    ):
        return True
    if row.get("evidence_ref") or row.get("evidenceRef"):
        return True
    bank_ref = _first(
        row, "bank_reference", "bankReference", "account_servicer_reference"
    )
    source = _first(row, "source", "source_channel", "swift", "bank_bic")
    return bool(bank_ref and source)


@dataclass(frozen=True)
class ResponseEvidence:
    evidence_id: str
    table: str
    source: str
    outcome: str
    status: str
    bank_reference: Optional[str]
    captured_at: Optional[str]
    evidence_ref: str
    authenticated: bool
    row_hash: str
    amount: Optional[str] = None
    currency: Optional[str] = None
    provider: Optional[str] = None
    rail: Optional[str] = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "evidenceId": self.evidence_id,
            "table": self.table,
            "source": self.source,
            "outcome": self.outcome,
            "status": self.status,
            "bankReference": self.bank_reference,
            "capturedAt": self.captured_at,
            "evidenceRef": self.evidence_ref,
            "authenticated": self.authenticated,
            "rowHash": self.row_hash,
            "amount": self.amount,
            "currency": self.currency,
            "provider": self.provider,
            "rail": self.rail,
        }


@dataclass(frozen=True)
class ResponseConflict:
    kind: str
    detail: str
    evidence_ids: Tuple[str, ...]
    bank_references: Tuple[str, ...]
    severity: str = "CRITICAL"
    settlement_conflict: bool = True

    @property
    def fingerprint(self) -> str:
        return sha256_text(canonical_json([self.kind]))[:24]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind,
            "detail": self.detail,
            "evidenceIds": list(self.evidence_ids),
            "bankReferences": list(self.bank_references),
            "severity": self.severity,
            "settlementConflict": self.settlement_conflict,
            "fingerprint": self.fingerprint,
        }


@dataclass(frozen=True)
class PaymentResponseAnalysis:
    payment_key: str
    outcome: str
    evidence: Tuple[ResponseEvidence, ...]
    authenticated_evidence: Tuple[ResponseEvidence, ...]
    conflicts: Tuple[ResponseConflict, ...]
    negative_events: Tuple[ResponseEvidence, ...]
    positive_events: Tuple[ResponseEvidence, ...]
    authenticated_outcome: bool
    response_overdue: bool
    submitted_at: Optional[str]
    response_deadline: Optional[str]
    response_sla_seconds: int
    provider: str
    rail: str
    original_uetr: Optional[str]
    original_bank_reference: Optional[str]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "paymentKey": self.payment_key,
            "outcome": self.outcome,
            "evidence": [e.as_dict() for e in self.evidence],
            "authenticatedEvidence": [e.as_dict() for e in self.authenticated_evidence],
            "conflicts": [c.as_dict() for c in self.conflicts],
            "negativeEvents": [e.as_dict() for e in self.negative_events],
            "positiveEvents": [e.as_dict() for e in self.positive_events],
            "authenticatedOutcome": self.authenticated_outcome,
            "responseOverdue": self.response_overdue,
            "submittedAt": self.submitted_at,
            "responseDeadline": self.response_deadline,
            "responseSlaSeconds": self.response_sla_seconds,
            "provider": self.provider,
            "rail": self.rail,
            "originalUetr": self.original_uetr,
            "originalBankReference": self.original_bank_reference,
        }


def payment_key(payment: Mapping[str, Any]) -> str:
    key = _first(payment, "uetr", "kore_id", "id", "payment_id")
    return str(key) if key not in (None, "") else "unknown"


def provider_and_rail(payment: Mapping[str, Any]) -> Tuple[str, str]:
    provider = _first(
        payment,
        "provider",
        "payment_provider",
        "clearing_system",
        "settlement_provider",
        "network_provider",
    )
    rail = _first(
        payment,
        "rail",
        "payment_rail",
        "settlement_rail",
        "scheme",
        "network",
        "clearing_system",
    )
    return (
        str(provider or rail or "USETTL").upper(),
        str(rail or provider or "USETTL").upper(),
    )


def collect_response_evidence(
    ev: Mapping[str, Sequence[Mapping[str, Any]]]
) -> Tuple[ResponseEvidence, ...]:
    """Project heterogeneous estate evidence rows into response records."""
    out: List[ResponseEvidence] = []

    def add(row: Mapping[str, Any], *, table: str, default_source: str) -> None:
        status_text = _raw_status_text(row)
        outcome = classify_status(
            status_text,
            credit_debit=_first(row, "credit_debit", "debit_credit_indicator"),
            reversal=bool(row.get("is_reversal")),
        )
        source = str(
            _first(row, "source", "source_channel", "message_type") or default_source
        )
        bank_ref = _first(
            row,
            "bank_reference",
            "bankReference",
            "account_servicer_reference",
            "ack_ref",
            "reference",
            "clearing_ref",
            "settlement_ref",
            "related_reference",
        )
        captured = _first(
            row,
            "captured_at",
            "capturedAt",
            "confirmed_at",
            "ack_at",
            "created_at",
            "value_date",
            "entry_date",
        )
        amount = _first(row, "amount", "settlement_amount", "instructed_amount")
        currency = _first(row, "currency", "settlement_currency", "instructed_currency")
        evidence_ref = _evidence_ref(row, table)
        row_id = _first(row, "id", "statement_pk", "entry_ref")
        evidence_id = f"{table}:{row_id if row_id is not None else _row_hash(row)[:16]}"
        out.append(
            ResponseEvidence(
                evidence_id=evidence_id,
                table=table,
                source=source,
                outcome=outcome,
                status=_norm_status(
                    _first(
                        row,
                        "ack_status",
                        "status",
                        "transaction_status",
                        "response_status",
                    )
                    or outcome
                ),
                bank_reference=str(bank_ref) if bank_ref not in (None, "") else None,
                captured_at=str(captured) if captured not in (None, "") else None,
                evidence_ref=str(evidence_ref),
                authenticated=_is_authenticated(row),
                row_hash=_row_hash(row),
                amount=str(amount) if amount not in (None, "") else None,
                currency=str(currency).upper() if currency not in (None, "") else None,
                provider=str(_first(row, "provider", "clearing_system") or "") or None,
                rail=str(_first(row, "rail", "scheme", "clearing_system") or "")
                or None,
            )
        )

    for row in ev.get("bank_acks", []) or []:
        add(row, table="settlement.bank_ack", default_source="bank_ack")
    for row in ev.get("inward_confirmations", []) or []:
        add(
            row,
            table="settlement.inward_confirmations",
            default_source="inward_confirmation",
        )
    for row in ev.get("settlement_confirmations", []) or []:
        add(
            row,
            table="settlement.settlement_confirmation",
            default_source="settlement_confirmation",
        )
    for row in ev.get("statement_entries", []) or []:
        add(
            row,
            table="settlement.inward_statement_entries",
            default_source=str(row.get("source_channel") or "bank_statement"),
        )
    for row in ev.get("reversals", []) or []:
        copied = dict(row)
        copied.setdefault("status", "REVERSED")
        add(copied, table="railsync.reversal", default_source="reversal_register")
    return tuple(out)


def detect_response_conflicts_from_evidence(
    evidence: Iterable[ResponseEvidence],
) -> Tuple[ResponseConflict, ...]:
    """Sequence-aware material contradiction detection."""
    rows = sorted(
        evidence,
        key=lambda e: (
            parse_ts(e.captured_at) or datetime.min.replace(tzinfo=timezone.utc),
            e.evidence_id,
        ),
    )
    positives = [e for e in rows if e.outcome in POSITIVE_OUTCOMES]
    negatives = [e for e in rows if e.outcome in NEGATIVE_OUTCOMES]
    conflicts: List[ResponseConflict] = []

    hard_negative = [e for e in negatives if e.outcome in ("REJECTED", "FAILED")]
    if hard_negative and positives:
        refs = tuple(
            sorted(
                {
                    e.bank_reference
                    for e in hard_negative + positives
                    if e.bank_reference
                }
            )
        )
        conflicts.append(
            ResponseConflict(
                "STATUS_CONTRADICTION",
                "provider rejection/failure evidence exists alongside positive execution evidence",
                tuple(sorted(e.evidence_id for e in hard_negative + positives)),
                refs,
            )
        )

    returns = [e for e in negatives if e.outcome in ("RETURNED", "REVERSED")]
    for neg in returns:
        neg_ts = parse_ts(neg.captured_at)
        later_positive = [
            pos
            for pos in positives
            if pos.outcome in ("CREDITED", "SETTLED", "POSTED")
            and neg_ts is not None
            and parse_ts(pos.captured_at) is not None
            and parse_ts(pos.captured_at) > neg_ts
        ]
        if later_positive:
            refs = tuple(
                sorted(
                    {
                        e.bank_reference
                        for e in [neg, *later_positive]
                        if e.bank_reference
                    }
                )
            )
            conflicts.append(
                ResponseConflict(
                    "TERMINAL_OUTCOME_SUPERSEDED",
                    f"{neg.outcome} is contradicted by later positive posting/credit evidence",
                    tuple(sorted(e.evidence_id for e in [neg, *later_positive])),
                    refs,
                )
            )

    movement = [
        e
        for e in rows
        if e.authenticated and e.outcome in POSITIVE_OUTCOMES | NEGATIVE_OUTCOMES
    ]
    amounts = {
        (e.currency or "", _decimal(e.amount)) for e in movement if e.amount is not None
    }
    currencies = {currency for currency, _ in amounts if currency}
    if len(currencies) > 1:
        conflicts.append(
            ResponseConflict(
                "CURRENCY_MISMATCH",
                "authenticated provider evidence carries more than one currency for the same original payment",
                tuple(sorted(e.evidence_id for e in movement)),
                tuple(sorted({e.bank_reference for e in movement if e.bank_reference})),
            )
        )
    else:
        exact_amounts = {amount for _, amount in amounts if amount is not None}
        if len(exact_amounts) > 1:
            conflicts.append(
                ResponseConflict(
                    "AMOUNT_MISMATCH",
                    "authenticated provider evidence carries inconsistent amounts for the same original payment",
                    tuple(sorted(e.evidence_id for e in movement)),
                    tuple(
                        sorted({e.bank_reference for e in movement if e.bank_reference})
                    ),
                )
            )

    unique: Dict[Tuple[str, str], ResponseConflict] = {}
    for conflict in conflicts:
        unique[(conflict.kind, conflict.fingerprint)] = conflict
    return tuple(unique.values())


def detect_response_conflicts(
    ev: Mapping[str, Sequence[Mapping[str, Any]]]
) -> Tuple[ResponseConflict, ...]:
    return detect_response_conflicts_from_evidence(collect_response_evidence(ev))


def _submitted_at(payment: Mapping[str, Any]) -> Optional[datetime]:
    return parse_ts(
        _first(
            payment,
            "submitted_at",
            "dispatched_at",
            "sent_at",
            "created_at",
            "instruction_created_at",
            "updated_at",
        )
    )


def response_sla_seconds(payment: Mapping[str, Any], profile: Any = None) -> int:
    """Resolve the configured initial-response SLA for the payment rail.

    ``PCF_RESPONSE_SLA_SECONDS`` may be a JSON object keyed by rail/provider
    (or ``default``), or an integer number of seconds. The fallback is a
    KoreNet operational detection threshold, never a bank contractual SLA.
    """
    _, rail = provider_and_rail(payment)
    raw = os.environ.get("PCF_RESPONSE_SLA_SECONDS", "").strip()
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                lookup = {str(k).upper(): int(v) for k, v in parsed.items()}
                for key in (rail, rail.split(".", 1)[0], "DEFAULT"):
                    if key in lookup and lookup[key] > 0:
                        return lookup[key]
            elif int(parsed) > 0:
                return int(parsed)
        except (TypeError, ValueError, json.JSONDecodeError):
            logger.error(
                "invalid PCF_RESPONSE_SLA_SECONDS — using default fail-closed threshold"
            )
    value = getattr(profile, "response_sla_seconds", None)
    if value:
        try:
            seconds = int(value)
            if seconds > 0:
                return seconds
        except (TypeError, ValueError):
            pass
    try:
        return max(60, int(os.environ.get("PCF_RESPONSE_SLA_DEFAULT_S", "1800")))
    except ValueError:
        return 1800


def analyze_payment_response(
    payment: Mapping[str, Any],
    ev: Mapping[str, Sequence[Mapping[str, Any]]],
    *,
    profile: Any = None,
    now: Optional[datetime] = None,
) -> PaymentResponseAnalysis:
    now = now or utcnow()
    evidence = collect_response_evidence(ev)
    authenticated = tuple(
        e
        for e in evidence
        if e.authenticated and e.outcome in TERMINAL_OUTCOMES | {"ACCEPTED"}
    )
    conflicts = detect_response_conflicts_from_evidence(evidence)
    negative = tuple(e for e in evidence if e.outcome in NEGATIVE_OUTCOMES)
    positive = tuple(e for e in evidence if e.outcome in POSITIVE_OUTCOMES)
    submitted = _submitted_at(payment)
    sla = response_sla_seconds(payment, profile)
    deadline = submitted + timedelta(seconds=sla) if submitted else None
    has_authenticated_terminal = any(
        e.outcome in TERMINAL_OUTCOMES for e in authenticated
    )
    overdue = bool(deadline and now > deadline and not has_authenticated_terminal)

    if conflicts:
        outcome = "CONFLICTED"
    elif negative:
        outcome = sorted(
            negative,
            key=lambda e: (
                parse_ts(e.captured_at) or datetime.min.replace(tzinfo=timezone.utc),
                e.evidence_id,
            ),
        )[-1].outcome
    elif any(e.outcome == "CREDITED" for e in positive):
        outcome = "CREDITED"
    elif any(e.outcome == "SETTLED" for e in positive):
        outcome = "SETTLED"
    elif any(e.outcome == "ACCEPTED" for e in positive):
        outcome = "ACCEPTED"
    elif overdue:
        outcome = "RESPONSE_OVERDUE"
    elif positive:
        outcome = "PENDING"
    else:
        outcome = "UNKNOWN"

    provider, rail = provider_and_rail(payment)
    key = payment_key(payment)
    original_bank_reference = _first(
        payment,
        "bank_reference",
        "bankReference",
        "inward_reference",
        "account_servicer_reference",
        "settlement_reference",
    )
    if original_bank_reference is None:
        original_bank_reference = next(
            (e.bank_reference for e in evidence if e.bank_reference), None
        )
    return PaymentResponseAnalysis(
        payment_key=key,
        outcome=outcome,
        evidence=evidence,
        authenticated_evidence=authenticated,
        conflicts=conflicts,
        negative_events=negative,
        positive_events=positive,
        authenticated_outcome=has_authenticated_terminal,
        response_overdue=overdue,
        submitted_at=submitted.isoformat() if submitted else None,
        response_deadline=deadline.isoformat() if deadline else None,
        response_sla_seconds=sla,
        provider=provider,
        rail=rail,
        original_uetr=str(payment.get("uetr") or "") or None,
        original_bank_reference=(
            str(original_bank_reference) if original_bank_reference else None
        ),
    )


# ---------------------------------------------------------------------------
# Incident contract and privacy-safe rendering
# ---------------------------------------------------------------------------


def mask_value(value: Any) -> Optional[str]:
    if value in (None, ""):
        return None
    text = str(value)
    if len(text) <= 4:
        return "****"
    return f"{text[:2]}…{text[-2:]}"


def masked_payment_details(payment: Mapping[str, Any]) -> Dict[str, Any]:
    amount = _first(payment, "amount", "instructed_amount", "settlement_amount")
    currency = _first(payment, "currency", "instructed_currency", "settlement_currency")
    return {
        "amount": str(amount) if amount not in (None, "") else None,
        "currency": str(currency).upper() if currency not in (None, "") else None,
        "debtorAccount": mask_value(
            _first(
                payment,
                "payer_account",
                "debtor_account",
                "source_account",
                "receiving_account",
            )
        ),
        "creditorAccount": mask_value(
            _first(payment, "payee_account", "beneficiary_account", "creditor_account")
        ),
        "debtorBic": mask_value(
            _first(payment, "payer_bic", "sender_bic", "debtor_bic")
        ),
        "creditorBic": mask_value(
            _first(payment, "payee_bic", "receiver_institution", "beneficiary_bic")
        ),
        "endToEndId": mask_value(_first(payment, "end_to_end_id", "endToEndId", "trn")),
    }


def _exception_id(
    payment: Mapping[str, Any], incident_type: str, fingerprint: str
) -> str:
    return stable_id(
        "EXC-", payment_key(payment), incident_type, fingerprint, length=24
    )


def _incident_id(
    payment: Mapping[str, Any], incident_type: str, fingerprint: str
) -> str:
    return stable_id(
        "INC-", payment_key(payment), incident_type, fingerprint, length=24
    )


def _next_check(now: datetime) -> str:
    try:
        seconds = max(60, int(os.environ.get("PCF_INCIDENT_NEXT_CHECK_S", "900")))
    except ValueError:
        seconds = 900
    return (now + timedelta(seconds=seconds)).isoformat()


def build_incident_envelope(
    payment: Mapping[str, Any],
    analysis: PaymentResponseAnalysis,
    *,
    incident_type: str,
    fingerprint: str,
    discrepancy: str,
    evidence_refs: Sequence[str],
    bank_references: Sequence[str],
    settlement_conflict: bool,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Build the v1.4 Teams/EventBus incident contract."""
    now = now or utcnow()
    key = payment_key(payment)
    incident_id = _incident_id(payment, incident_type, fingerprint)
    exception_id = _exception_id(payment, incident_type, fingerprint)
    topic = SETTLEMENT_ERROR_TOPIC if settlement_conflict else PAYMENT_ERROR_TOPIC
    correlation = str(
        payment.get("correlation_id") or payment.get("correlationId") or key
    )
    evidence_link = evidence_refs[0] if evidence_refs else f"/payments/{key}/evidence"
    owner = (
        os.environ.get("PCF_SETTLEMENT_INCIDENT_OWNER", "SETTLEMENT_OPERATIONS")
        if settlement_conflict
        else os.environ.get("PCF_PAYMENT_INCIDENT_OWNER", "PAYMENT_OPERATIONS")
    )
    return {
        "eventType": "payment.response.incident",
        "incidentId": incident_id,
        "exceptionId": exception_id,
        "dedupeKey": f"{key}|{incident_type}|{fingerprint}",
        "correlationId": correlation,
        "causationId": key,
        "timestampUtc": now.isoformat(),
        "severity": "CRITICAL" if incident_type == "EVIDENCE_CONFLICT" else "HIGH",
        "source": "payment-confirmation-fabric",
        "paymentId": str(payment.get("kore_id") or payment.get("id") or key),
        "uetr": payment.get("uetr") or analysis.original_uetr,
        "paymentKey": key,
        "incidentType": incident_type,
        "outcome": analysis.outcome,
        "maskedDetails": masked_payment_details(payment),
        "provider": analysis.provider,
        "rail": analysis.rail,
        "bankReference": next(iter(bank_references), None)
        or analysis.original_bank_reference,
        "bankReferences": sorted(set(bank_references)),
        "originalUetr": analysis.original_uetr,
        "originalBankReference": analysis.original_bank_reference,
        "discrepancy": discrepancy,
        "evidenceLink": evidence_link,
        "evidenceRefs": sorted(set(evidence_refs)),
        "evidenceHashes": sorted({e.row_hash for e in analysis.evidence}),
        "owner": owner,
        "nextCheck": _next_check(now),
        "investigation": {
            "required": True,
            "originalUetr": analysis.original_uetr,
            "originalBankReference": analysis.original_bank_reference,
            "reconcileKoreLedgerFabric": True,
        },
        "hold": {
            "state": "HOLD" if incident_type == "EVIDENCE_CONFLICT" else "NONE",
            "finalityBlocked": incident_type == "EVIDENCE_CONFLICT",
            "automaticResend": "NEVER",
        },
        "routing": {
            "topic": topic,
            "teamsChannel": (
                "Settlement Errors" if settlement_conflict else "Payment Errors"
            ),
            "deliveryReceiptRequired": True,
        },
        "responseDeadline": analysis.response_deadline,
        "responseSlaSeconds": analysis.response_sla_seconds,
    }


# ---------------------------------------------------------------------------
# Publication and durable coordination
# ---------------------------------------------------------------------------


class IncidentPublisher:
    """Service Bus incident publisher. Broker acceptance is never inferred."""

    def __init__(self) -> None:
        self._client = None
        conn = (
            os.environ.get("SERVICE_BUS_CONNECTION_STRING")
            or os.environ.get("SERVICEBUS_CONNECTION_STRING")
            or os.environ.get("AZURE_SERVICEBUS_CONNECTION_STRING")
        )
        fqdn = os.environ.get("SERVICE_BUS_NAMESPACE_FQDN") or os.environ.get(
            "SERVICE_BUS_FQDN"
        )
        try:
            from azure.servicebus import ServiceBusClient

            if fqdn:
                from azure.identity import DefaultAzureCredential

                self._client = ServiceBusClient(
                    fqdn, credential=DefaultAzureCredential()
                )
            elif conn:
                self._client = ServiceBusClient.from_connection_string(conn)
        except Exception as exc:  # pragma: no cover - deployment transport
            logger.error("incident publisher service bus init failed: %s", exc)
            self._client = None

    @property
    def configured(self) -> bool:
        return self._client is not None

    def publish(
        self, topic: str, envelope: Mapping[str, Any], message_id: str
    ) -> Tuple[bool, str]:
        if self._client is None:
            return False, "Service Bus transport not configured"
        try:
            from azure.servicebus import ServiceBusMessage

            with self._client.get_topic_sender(topic) as sender:
                sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(
                            envelope, sort_keys=True, separators=(",", ":"), default=str
                        ),
                        message_id=message_id,
                        correlation_id=str(
                            envelope.get("correlationId")
                            or envelope.get("paymentKey")
                            or message_id
                        ),
                        subject=str(
                            envelope.get("eventType") or "payment.response.incident"
                        ),
                        application_properties={
                            "incidentId": str(envelope.get("incidentId")),
                            "incidentType": str(envelope.get("incidentType")),
                            "dedupeKey": str(envelope.get("dedupeKey")),
                            "teamsChannel": str(
                                (envelope.get("routing") or {}).get("teamsChannel")
                                or ""
                            ),
                            "deliveryReceiptRequired": True,
                        },
                    )
                )
            return True, ""
        except Exception as exc:  # pragma: no cover - transport dependent
            return False, str(exc)[:500]


class MemoryOperationalStore:
    """Small test/dev implementation of the PCF state-store protocol."""

    def __init__(self) -> None:
        self.rows: Dict[Tuple[str, str], Tuple[int, Dict[str, Any]]] = {}

    def load(self, domain: str, record_id: str):
        return self.rows.get((domain, record_id))

    def records(self, domain: str):
        return [self.rows[key] for key in sorted(self.rows) if key[0] == domain]

    def record_items(self, domain: str):
        return [
            (record_id, version, payload)
            for (dom, record_id), (version, payload) in sorted(self.rows.items())
            if dom == domain
        ]

    def save(
        self,
        domain: str,
        record_id: str,
        payload: dict,
        *,
        expected_version: int,
        operation_id: str,
        correlation_id: str,
    ) -> int:
        current = self.rows.get((domain, record_id), (0, None))[0]
        if current != expected_version:
            raise RuntimeError("stale state version")
        version = current + 1
        self.rows[(domain, record_id)] = (
            version,
            json.loads(json.dumps(payload, default=str)),
        )
        return version


def _store_load(store: Any, domain: str, record_id: str):
    return store.load(domain, record_id)


def _store_save(
    store: Any,
    domain: str,
    record_id: str,
    payload: Dict[str, Any],
    version: int,
    correlation_id: str,
) -> int:
    return store.save(
        domain,
        record_id,
        payload,
        expected_version=version,
        operation_id=str(uuid.uuid4()),
        correlation_id=correlation_id,
    )


@dataclass
class ProcessResult:
    coverage: Dict[str, Any]
    incidents: List[Dict[str, Any]] = field(default_factory=list)
    discrepancies_recorded: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "coverage": self.coverage,
            "incidents": self.incidents,
            "discrepanciesRecorded": self.discrepancies_recorded,
            "errors": self.errors,
        }


class FailedResponseCoordinator:
    """Coordinate coverage retention, hold evidence and incident dedupe."""

    def __init__(
        self,
        *,
        store: Any,
        publisher: Any,
        discrepancy_register: Any = None,
        case_register: Any = None,
        publish_escalation: Optional[
            Callable[[Mapping[str, Any]], Tuple[bool, str]]
        ] = None,
        escalate_after_attempts: Optional[int] = None,
    ) -> None:
        self.store = store
        self.publisher = publisher
        self.discrepancy_register = discrepancy_register
        self.case_register = case_register
        self.publish_escalation = publish_escalation
        if escalate_after_attempts is None:
            try:
                escalate_after_attempts = int(
                    os.environ.get("PCF_INCIDENT_ESCALATE_AFTER_ATTEMPTS", "3")
                )
            except ValueError:
                escalate_after_attempts = 3
        self.escalate_after_attempts = max(1, escalate_after_attempts)

    def _coverage_payload(
        self,
        prior: Optional[Mapping[str, Any]],
        payment: Mapping[str, Any],
        analysis: PaymentResponseAnalysis,
        *,
        now: datetime,
    ) -> Dict[str, Any]:
        key = analysis.payment_key
        first_seen = (prior or {}).get("firstSeenAt") or now.isoformat()
        incident_ids = sorted(set((prior or {}).get("incidentIds") or []))
        exception_id = (prior or {}).get("exceptionId")
        authenticated = analysis.authenticated_outcome
        conflict = bool(analysis.conflicts)
        if conflict:
            coverage_state = "HELD_CONFLICT"
        elif authenticated:
            coverage_state = "AUTHENTICATED_OUTCOME"
        elif exception_id:
            coverage_state = "EXCEPTION_ASSIGNED"
        else:
            coverage_state = "ACTIVE_COVERAGE"
        return {
            "recordKind": "PAYMENT_COVERAGE_MATRIX_ENTRY",
            "schemaVersion": "usetl-failed-response-v1.4",
            "paymentKey": key,
            "paymentId": str(payment.get("kore_id") or payment.get("id") or key),
            "uetr": payment.get("uetr") or analysis.original_uetr,
            "koreId": payment.get("kore_id"),
            "firstSeenAt": first_seen,
            "lastSeenAt": now.isoformat(),
            "submittedAt": analysis.submitted_at,
            "coverageState": coverage_state,
            "coverageRequired": not (authenticated or exception_id),
            "retained": True,
            "retentionRule": "RETAIN_UNTIL_AUTHENTICATED_PROVIDER_OUTCOME_OR_ASSIGNED_EXCEPTION",
            "releaseReason": (
                "AUTHENTICATED_PROVIDER_OUTCOME"
                if authenticated
                else ("ASSIGNED_EXCEPTION" if exception_id else None)
            ),
            "authenticatedOutcome": authenticated,
            "providerOutcome": analysis.outcome,
            "provider": analysis.provider,
            "rail": analysis.rail,
            "responseDeadline": analysis.response_deadline,
            "responseOverdue": analysis.response_overdue,
            "hold": {
                "state": "HOLD" if conflict else "NONE",
                "reason": (
                    "CONFLICTING_AUTHENTICATED_PAYMENT_RESPONSE" if conflict else None
                ),
                "finalityBlocked": conflict,
                "automaticResend": "NEVER",
            },
            "conflicts": [c.as_dict() for c in analysis.conflicts],
            "evidence": [e.as_dict() for e in analysis.evidence],
            "incidentIds": incident_ids,
            "exceptionId": exception_id,
            "lastAnalysisHash": sha256_text(canonical_json(analysis.as_dict())),
        }

    def _record_discrepancies(
        self, payment: Mapping[str, Any], analysis: PaymentResponseAnalysis
    ) -> List[str]:
        if self.discrepancy_register is None:
            return []
        recorded: List[str] = []
        try:
            from .truth_mesh import Discrepancy, DiscrepancyKind, Severity
        except Exception:  # pragma: no cover
            return []
        for conflict in analysis.conflicts:
            refs = tuple(sorted(conflict.evidence_ids))
            item = Discrepancy(
                discrepancy_id=stable_id(
                    "LD-", analysis.payment_key, conflict.kind, refs, length=32
                ),
                kind=DiscrepancyKind.CONTRADICTION,
                severity=Severity.CRITICAL,
                subject=f"uetr:{analysis.original_uetr or analysis.payment_key}",
                source="pcf.failed-payment-response",
                references=refs,
                detail=(
                    f"{conflict.kind}: {conflict.detail}; investigate original UETR "
                    f"{analysis.original_uetr or 'UNKNOWN'} bank reference "
                    f"{analysis.original_bank_reference or 'UNKNOWN'}; reconcile KoreLedger/Fabric"
                ),
            )
            try:
                if self.discrepancy_register.record(item):
                    recorded.append(item.discrepancy_id)
            except Exception as exc:
                logger.error(
                    "failed-response discrepancy persistence failed for %s: %s",
                    analysis.payment_key,
                    exc,
                )
        return recorded

    def _open_conflict_case(
        self, payment: Mapping[str, Any], analysis: PaymentResponseAnalysis
    ) -> None:
        if self.case_register is None or not analysis.conflicts:
            return
        try:
            self.case_register.open(
                analysis.payment_key,
                protected_entity="PAYMENT_FINALITY",
                actor="pcf.failed-payment-response",
            )
        except Exception as exc:
            logger.error(
                "failed-response case open failed for %s: %s", analysis.payment_key, exc
            )

    def _escalate_notification_failure(
        self, incident: Mapping[str, Any], reason: str
    ) -> None:
        escalation = {
            "eventType": "payment.response.notification.failure",
            "correlationId": incident.get("correlationId"),
            "causationId": incident.get("incidentId"),
            "timestampUtc": iso_now(),
            "severity": "CRITICAL",
            "source": "payment-confirmation-fabric",
            "originalIncidentId": incident.get("incidentId"),
            "paymentKey": incident.get("paymentKey"),
            "paymentId": incident.get("paymentId"),
            "error": {
                "code": "TEAMS_NOTIFICATION_DELIVERY_UNVERIFIED",
                "message": reason[:500],
            },
            "owner": incident.get("owner"),
            "nextCheck": incident.get("nextCheck"),
            "routing": {
                "topic": INFRASTRUCTURE_ERROR_TOPIC,
                "teamsChannel": "Infrastructure Errors",
                "deliveryReceiptRequired": True,
            },
        }
        if self.publish_escalation is not None:
            ok, detail = self.publish_escalation(escalation)
        else:
            ok, detail = self.publisher.publish(
                INFRASTRUCTURE_ERROR_TOPIC,
                escalation,
                stable_id(
                    "MSG-",
                    escalation["eventType"],
                    incident.get("incidentId"),
                    length=40,
                ),
            )
        if not ok:
            logger.error(
                "failed-response notification escalation could not be published for %s: %s",
                incident.get("incidentId"),
                detail,
            )

    def _publish_incident(
        self, envelope: Dict[str, Any], *, now: datetime
    ) -> Dict[str, Any]:
        incident_id = envelope["incidentId"]
        stored = _store_load(self.store, INCIDENT_DOMAIN, incident_id)
        version, prior = stored if stored else (0, {})
        attempts = int((prior or {}).get("publishAttempts") or 0)
        already_published = (prior or {}).get("notification", {}).get(
            "status"
        ) == "PUBLISHED"
        if already_published:
            return dict(prior)
        attempts += 1
        topic = envelope["routing"]["topic"]
        message_id = stable_id("MSG-", envelope["dedupeKey"], length=48)
        ok, detail = self.publisher.publish(topic, envelope, message_id)
        notification = {
            "status": "PUBLISHED" if ok else "PUBLISH_FAILED",
            "topic": topic,
            "teamsChannel": envelope["routing"]["teamsChannel"],
            "messageId": message_id,
            "lastAttemptAt": now.isoformat(),
            "lastError": None if ok else detail,
            "deliveryReceiptRequired": True,
            "graphDeliveryReceipt": (prior or {})
            .get("notification", {})
            .get("graphDeliveryReceipt"),
        }
        payload = {
            "recordKind": "FAILED_PAYMENT_RESPONSE_INCIDENT",
            "schemaVersion": "usetl-failed-response-v1.4",
            "incident": envelope,
            "publishAttempts": attempts,
            "notification": notification,
            "escalated": bool((prior or {}).get("escalated")),
            "createdAt": (prior or {}).get("createdAt") or now.isoformat(),
            "updatedAt": now.isoformat(),
        }
        _store_save(
            self.store, INCIDENT_DOMAIN, incident_id, payload, version, incident_id
        )
        if (
            not ok
            and attempts >= self.escalate_after_attempts
            and not payload["escalated"]
        ):
            self._escalate_notification_failure(envelope, detail)
            payload["escalated"] = True
            latest = _store_load(self.store, INCIDENT_DOMAIN, incident_id)
            if latest:
                _store_save(
                    self.store,
                    INCIDENT_DOMAIN,
                    incident_id,
                    payload,
                    latest[0],
                    incident_id,
                )
        return payload

    def process(
        self,
        payment: Mapping[str, Any],
        ev: Mapping[str, Sequence[Mapping[str, Any]]],
        *,
        profile: Any = None,
        now: Optional[datetime] = None,
    ) -> ProcessResult:
        """Evaluate one submitted payment and persist/emit required evidence."""
        now = now or utcnow()
        analysis = analyze_payment_response(payment, ev, profile=profile, now=now)
        key = analysis.payment_key
        stored_coverage = _store_load(self.store, COVERAGE_DOMAIN, key)
        coverage_version, prior_coverage = (
            stored_coverage if stored_coverage else (0, None)
        )
        coverage = self._coverage_payload(prior_coverage, payment, analysis, now=now)
        incidents: List[Dict[str, Any]] = []
        incident_specs: List[Tuple[str, str, str, List[str], List[str], bool]] = []

        if analysis.conflicts:
            for conflict in analysis.conflicts:
                refs = sorted(
                    {
                        e.evidence_ref
                        for e in analysis.evidence
                        if e.evidence_id in conflict.evidence_ids
                    }
                )
                incident_specs.append(
                    (
                        "EVIDENCE_CONFLICT",
                        conflict.fingerprint,
                        conflict.detail,
                        refs,
                        list(conflict.bank_references),
                        conflict.settlement_conflict,
                    )
                )
        else:
            latest_negative = (
                sorted(
                    analysis.negative_events,
                    key=lambda e: (
                        parse_ts(e.captured_at)
                        or datetime.min.replace(tzinfo=timezone.utc),
                        e.evidence_id,
                    ),
                )[-1]
                if analysis.negative_events
                else None
            )
            if latest_negative:
                incident_specs.append(
                    (
                        f"PAYMENT_{latest_negative.outcome}",
                        sha256_text(canonical_json([latest_negative.outcome]))[:24],
                        f"authenticated provider outcome {latest_negative.outcome} ({latest_negative.status})",
                        [latest_negative.evidence_ref],
                        (
                            [latest_negative.bank_reference]
                            if latest_negative.bank_reference
                            else []
                        ),
                        latest_negative.table == "settlement.settlement_confirmation",
                    )
                )
            elif analysis.response_overdue:
                incident_specs.append(
                    (
                        "RESPONSE_OVERDUE",
                        sha256_text(f"{key}|{analysis.response_deadline}")[:24],
                        f"no authenticated provider response by configured rail SLA deadline {analysis.response_deadline}",
                        [],
                        (
                            [analysis.original_bank_reference]
                            if analysis.original_bank_reference
                            else []
                        ),
                        False,
                    )
                )

        if analysis.conflicts:
            coverage["discrepancyIds"] = self._record_discrepancies(payment, analysis)
            self._open_conflict_case(payment, analysis)
        else:
            coverage["discrepancyIds"] = list(
                (prior_coverage or {}).get("discrepancyIds") or []
            )

        for (
            incident_type,
            fingerprint,
            discrepancy,
            refs,
            bank_refs,
            settlement_conflict,
        ) in incident_specs:
            envelope = build_incident_envelope(
                payment,
                analysis,
                incident_type=incident_type,
                fingerprint=fingerprint,
                discrepancy=discrepancy,
                evidence_refs=refs,
                bank_references=bank_refs,
                settlement_conflict=settlement_conflict,
                now=now,
            )
            incident_record = self._publish_incident(envelope, now=now)
            incidents.append(incident_record)
            if envelope["incidentId"] not in coverage["incidentIds"]:
                coverage["incidentIds"].append(envelope["incidentId"])
            coverage["exceptionId"] = envelope["exceptionId"]
            coverage["coverageRequired"] = False
            coverage["releaseReason"] = "ASSIGNED_EXCEPTION"
            if coverage["coverageState"] == "ACTIVE_COVERAGE":
                coverage["coverageState"] = "EXCEPTION_ASSIGNED"

        coverage["incidentIds"] = sorted(set(coverage["incidentIds"]))
        _store_save(self.store, COVERAGE_DOMAIN, key, coverage, coverage_version, key)
        return ProcessResult(
            coverage=coverage,
            incidents=incidents,
            discrepancies_recorded=coverage.get("discrepancyIds") or [],
        )


def coordinator_from_env(
    store: Any, *, discrepancy_register: Any = None, case_register: Any = None
) -> FailedResponseCoordinator:
    return FailedResponseCoordinator(
        store=store,
        publisher=IncidentPublisher(),
        discrepancy_register=discrepancy_register,
        case_register=case_register,
    )
