"""Standard Bank on-us pilot routing and bank evidence contract."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Protocol

from .errors import SettlementBlocked

BANK_BIC = "SBZAZAJJ"
TRIAL_AMOUNT = Decimal("7777.77")
PAYROLL_LIMIT = Decimal("10000000.00")
ROUTES = frozenset(
    {
        "STANDARD_BANK_DLT_BROADCAST",
        "STANDARD_BANK_DLT_NATIVE",
        "STANDARD_BANK_H2H",
    }
)


@dataclass(frozen=True)
class BankPayment:
    reference: str
    route: str
    purpose: str
    debit_account: str
    beneficiary_account: str
    amount: Decimal
    currency: str = "ZAR"


class StandardBankRouteAdapter(Protocol):
    """Bind one bank-approved transport to one route.

    submit sends a DLT instruction commit, a native deposit transfer, or an
    H2H book transfer, depending on the route the adapter is bound to.
    All calls preserve the same end-to-end reference. Acknowledgements carry
    no availability authority.
    """

    def approval(self, payment: BankPayment) -> dict[str, Any] | None: ...
    def submit(self, payment: BankPayment) -> None: ...
    def availability(self, payment: BankPayment) -> dict[str, Any] | None: ...


class SubmissionJournal(Protocol):
    def claim(self, payment: BankPayment, trial_scope: str | None) -> bool: ...


class SqliteSubmissionJournal:
    """Durable single-database implementation for one Node Desk deployment."""

    def __init__(self, path: Path):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS standard_bank_submissions "
                "(reference TEXT PRIMARY KEY NOT NULL, terms_digest TEXT NOT NULL, trial_scope TEXT UNIQUE)"
            )

    def claim(self, payment: BankPayment, trial_scope: str | None) -> bool:
        terms = [
            payment.route,
            payment.purpose,
            payment.debit_account,
            payment.beneficiary_account,
            format(payment.amount, ".2f"),
            payment.currency,
        ]
        digest = hashlib.sha256(json.dumps(terms).encode()).hexdigest()
        with closing(sqlite3.connect(self.path)) as db, db:
            inserted = db.execute(
                "INSERT INTO standard_bank_submissions VALUES (?, ?, ?) "
                "ON CONFLICT DO NOTHING",
                (payment.reference, digest, trial_scope),
            ).rowcount
            if inserted == 1:
                return True
            existing = db.execute(
                "SELECT terms_digest FROM standard_bank_submissions WHERE reference = ?",
                (payment.reference,),
            ).fetchone()
            if existing == (digest,):
                return False
            raise reject(
                "STANDARD_BANK_DUPLICATE_SUBMISSION",
                "a conflicting route, payment or trial has already been claimed",
            )


def reject(
    code: str,
    detail: str,
    *,
    rule: str = "BLOCK_IF_PAYMENT_NOT_AUTHORIZED",
    category: str = "PAYMENT",
) -> SettlementBlocked:
    return SettlementBlocked(rule, code, detail, category=category, review=True)


def transport_failure(code: str, detail: str) -> SettlementBlocked:
    """Non-blocking error for an uncertain bank handoff or lookup; the payment stays pending."""
    return SettlementBlocked(
        "BLOCK_IF_ROUTE_IS_NOT_ELIGIBLE",
        code,
        detail,
        category="INFRASTRUCTURE",
        retryable=True,
        review=False,
    )


def parse_amount(value: Any, *, limit: Decimal | None = PAYROLL_LIMIT) -> Decimal:
    try:
        amount = Decimal(str(value))
        if amount.is_finite() and amount > 0 and (limit is None or amount <= limit):
            if amount == amount.quantize(Decimal("0.01")):
                return amount
    except InvalidOperation:
        pass
    raise reject(
        "STANDARD_BANK_AMOUNT_INVALID",
        "expected a positive ZAR amount within the pilot cap",
    )


def _matches(payload: dict[str, Any], **fields: Any) -> bool:
    return all(payload.get(key) == value for key, value in fields.items())


class StandardBankPilot:
    def __init__(
        self,
        adapters: dict[str, StandardBankRouteAdapter],
        journal: SubmissionJournal,
        *,
        bank_evidence_source: str,
    ):
        if not bank_evidence_source.strip():
            raise ValueError("Standard Bank evidence source must be configured")
        self.adapters = dict(adapters)
        self.journal = journal
        self.bank_evidence_source = bank_evidence_source

    def _authenticate(self, payload, verifier):
        return (
            isinstance(payload, dict)
            and payload.get("source") == self.bank_evidence_source
            and verifier is not None
            and verifier.authenticate(self.bank_evidence_source, payload)
            and verifier.verify_evidence_hash(payload)
        )

    def submit(self, payment: BankPayment, verifier) -> SettlementBlocked | None:
        """Hand the payment to its route adapter once.

        Returns a transport error to report when the handoff outcome is uncertain.
        """
        adapter = self.adapters.get(payment.route)
        if adapter is None:
            raise reject(
                "STANDARD_BANK_ADAPTER_MISSING",
                "selected route has no configured bank adapter",
            )
        try:
            approval = adapter.approval(payment)
        except (TimeoutError, ConnectionError) as exc:
            raise reject(
                "STANDARD_BANK_APPROVAL_UNAVAILABLE",
                "bank approval could not be retrieved",
            ) from exc
        if (
            not self._authenticate(approval, verifier)
            or not _matches(
                approval,
                bank_bic=BANK_BIC,
                route=payment.route,
                debit_account=payment.debit_account,
                beneficiary_account=payment.beneficiary_account,
                currency=payment.currency,
                purpose=payment.purpose,
                reference=payment.reference,
            )
            or approval.get("approved") is not True
            or not approval.get("mandate_id")
        ):
            raise reject(
                "STANDARD_BANK_APPROVAL_MISSING",
                "authenticated approval for these payment terms is required",
            )

        try:
            expires = datetime.fromisoformat(approval["expires_at"])
            current = expires.tzinfo is not None and expires > datetime.now(
                timezone.utc
            )
        except (KeyError, TypeError, ValueError):
            current = False
        if (
            not current
            or payment.amount != parse_amount(approval.get("amount"))
            or payment.amount
            > parse_amount(approval.get("transaction_limit"), limit=None)
        ):
            raise reject(
                "STANDARD_BANK_APPROVAL_LIMIT",
                "bank approval is expired or its limit is insufficient",
            )

        trial_scope = None
        if payment.purpose == "TRIAL":
            if payment.amount != TRIAL_AMOUNT:
                raise reject(
                    "STANDARD_BANK_TRIAL_AMOUNT", "trial amount must be ZAR 7777.77"
                )
            trial_scope = f"{payment.route}:{payment.debit_account}"
        else:
            trial_reference = approval.get("trial_reference")
            if (
                not trial_reference
                or trial_reference == payment.reference
                or not _matches(
                    approval,
                    trial_status="AVAILABLE",
                    trial_amount=str(TRIAL_AMOUNT),
                    trial_route=payment.route,
                    trial_debit_account=payment.debit_account,
                )
            ):
                raise reject(
                    "STANDARD_BANK_TRIAL_UNVERIFIED",
                    "bank approval must attest to the completed route trial",
                )

        if not self.journal.claim(payment, trial_scope):
            # A restarted engine can recover this reference through availability().
            return None
        # Claim before handoff. A timeout leaves the claim intact across routes.
        try:
            adapter.submit(payment)
        except (TimeoutError, ConnectionError) as exc:
            return transport_failure(
                "STANDARD_BANK_HANDOFF_UNCERTAIN",
                f"bank handoff outcome unknown ({type(exc).__name__})",
            )
        return None

    def is_available(self, payment: BankPayment, payload, verifier) -> bool:
        if not self._authenticate(payload, verifier) or not _matches(
            payload,
            bank_bic=BANK_BIC,
            route=payment.route,
            reference=payment.reference,
            debit_account=payment.debit_account,
            beneficiary_account=payment.beneficiary_account,
            currency=payment.currency,
            availability_status="AVAILABLE",
        ):
            return False
        try:
            return (
                parse_amount(payload.get("amount")) == payment.amount
                and bool(payload.get("booking_reference"))
                and bool(payload.get("debit_reference"))
            )
        except SettlementBlocked:
            return False
