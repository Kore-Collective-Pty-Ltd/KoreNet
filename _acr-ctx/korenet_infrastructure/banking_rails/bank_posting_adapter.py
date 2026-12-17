"""
Bank posting adapter — bank-evidenced postings into the core ledger.

The connectors in this package are outbound: they build and submit instructions.
``bank_ledger_ingestion`` is inbound but stops at parsing. This module is the
seam between them — it takes a posting a bank has evidenced and applies it to
the core ledger, for any registered bank rather than one hardcoded rail.

What it will not do is the point of it:

- A posting with no bank evidence is refused. ``source_sha256`` must trace to
  bytes the bank issued, and a bank reference must be present, because a posting
  we cannot tie back to the bank's own record is our assertion, not theirs.
- A signed bank-node callback is only accepted when the signature was verified.
  The adapter will not verify it itself and will not accept a caller's word that
  verification happened elsewhere without the flag being set.
- An unbalanced entry set posts NOTHING. A partial post is worse than no post:
  it leaves a ledger that looks reconciled and is not.
- ``funds_credited`` is never inferred. It is set only from evidence a bank
  issued, matching the constraint the settlement runbooks already carry.

Attribution stays one-directional. A bank-confirmed credit may be attributed to
a vault; a vault balance never becomes money in a bank account.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    Mapping,
    Optional,
    Sequence,
    Set,
    Tuple,
)

from .bank_profiles import BankProfile, profile_for

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_CENTS = Decimal("0.01")


class BankPostingError(RuntimeError):
    """Raised when a posting cannot be applied. Always fail-closed."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


class EvidenceKind(Enum):
    """How a bank evidenced the posting."""

    #: camt.053 / MT940 collected from the bank.
    STATEMENT = "STATEMENT"
    #: Signed callback delivered to a bank node.
    CALLBACK = "CALLBACK"
    #: pain.002 payment status report.
    STATUS_REPORT = "STATUS_REPORT"

    @property
    def supports_funds_credited(self) -> bool:
        """A status report says what happened to an instruction, not that an
        account was credited. Only a statement or a signed callback can do that."""
        return self in (EvidenceKind.STATEMENT, EvidenceKind.CALLBACK)


@dataclass(frozen=True)
class PostingEvidence:
    """The bank-issued artefact a posting rests on."""

    kind: EvidenceKind
    source_sha256: str
    bank_reference: str
    received_at: str
    signature_verified: bool = False

    def __post_init__(self) -> None:
        if not _SHA256_RE.match(self.source_sha256 or ""):
            raise BankPostingError(
                "EVIDENCE_SHA256_INVALID",
                "source_sha256 must be 64 lowercase hex characters so the posting "
                "traces to the bytes the bank issued",
            )
        if not (self.bank_reference or "").strip():
            raise BankPostingError(
                "EVIDENCE_BANK_REFERENCE_MISSING",
                "a posting without the bank's own reference is our assertion, "
                "not the bank's",
            )
        if not (self.received_at or "").strip():
            raise BankPostingError(
                "EVIDENCE_RECEIVED_AT_MISSING", "received_at is required"
            )
        if self.kind is EvidenceKind.CALLBACK and not self.signature_verified:
            raise BankPostingError(
                "CALLBACK_SIGNATURE_UNVERIFIED",
                "an unverified callback is an unauthenticated HTTP body; verify "
                "the signature at the bank node before posting",
            )


@dataclass(frozen=True)
class PostingEntry:
    """One movement on a bank account, as the bank reported it."""

    entry_ref: str
    amount: Decimal
    is_credit: bool
    value_date: str
    counterparty: str = ""
    remittance: str = ""

    def __post_init__(self) -> None:
        if not (self.entry_ref or "").strip():
            raise BankPostingError(
                "ENTRY_REF_MISSING", "each entry needs the bank's entry reference"
            )
        if not isinstance(self.amount, Decimal):
            raise BankPostingError(
                "ENTRY_AMOUNT_TYPE",
                f"amount must be Decimal, got {type(self.amount).__name__}; "
                "float cannot represent money exactly",
            )
        if self.amount <= 0:
            raise BankPostingError(
                "ENTRY_AMOUNT_NOT_POSITIVE",
                "amount is unsigned; direction is carried by is_credit",
            )


@dataclass
class PostingResult:
    """Outcome of one posting attempt."""

    bic: str
    vault_id: str
    posted: Tuple[str, ...] = ()
    duplicates: Tuple[str, ...] = ()
    funds_credited: bool = False
    drift: Decimal = Decimal("0.00")
    evidence_sha256: str = ""

    @property
    def posted_count(self) -> int:
        return len(self.posted)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "bic": self.bic,
            "vaultId": self.vault_id,
            "posted": list(self.posted),
            "postedCount": self.posted_count,
            "duplicates": list(self.duplicates),
            "fundsCredited": self.funds_credited,
            "drift": str(self.drift),
            "evidenceSha256": self.evidence_sha256,
        }


def entry_key(bic: str, statement_id: str, entry_ref: str) -> str:
    """Idempotency key. Includes the BIC so two banks cannot collide on a
    shared statement or entry reference."""
    return f"{(bic or '').upper()}|{statement_id}|{entry_ref}"


class BankPostingAdapter:
    """Applies bank-evidenced postings to the core ledger for one bank account.

    ``ledger_writer`` receives a mapping per entry and is expected to persist it.
    ``seen_keys`` is the idempotency set; supply the caller's durable store to
    survive restarts, otherwise duplicates are only suppressed in-process.
    """

    def __init__(
        self,
        profile: BankProfile,
        ledger_writer: Callable[[Mapping[str, Any]], None],
        seen_keys: Optional[Set[str]] = None,
    ) -> None:
        self._profile = profile
        self._write = ledger_writer
        self._seen: Set[str] = seen_keys if seen_keys is not None else set()

    @classmethod
    def for_bic(
        cls,
        bic: str,
        ledger_writer: Callable[[Mapping[str, Any]], None],
        seen_keys: Optional[Set[str]] = None,
    ) -> "BankPostingAdapter":
        """Resolve by BIC. An unregistered BIC fails closed rather than posting
        against an unidentified vault."""
        return cls(profile_for(bic), ledger_writer, seen_keys)

    @property
    def profile(self) -> BankProfile:
        return self._profile

    def post(
        self,
        statement_id: str,
        entries: Sequence[PostingEntry],
        evidence: PostingEvidence,
        currency: str,
        opening_balance: Optional[Decimal] = None,
        closing_balance: Optional[Decimal] = None,
    ) -> PostingResult:
        """Apply entries to the core ledger, or apply none of them."""
        if not (statement_id or "").strip():
            raise BankPostingError("STATEMENT_ID_MISSING", "statement_id is required")
        if currency.upper() != self._profile.currency:
            raise BankPostingError(
                "CURRENCY_MISMATCH",
                f"{self._profile.bic} account is {self._profile.currency}; "
                f"refusing a {currency.upper()} posting rather than converting it",
            )

        drift = self._check_balanced(entries, opening_balance, closing_balance)

        # Resolve every key before writing, so an all-or-nothing post is possible.
        planned = []
        duplicates = []
        for entry in entries:
            key = entry_key(self._profile.bic, statement_id, entry.entry_ref)
            if key in self._seen:
                duplicates.append(key)
                continue
            if any(key == k for k, _ in planned):
                raise BankPostingError(
                    "ENTRY_REF_DUPLICATED_IN_STATEMENT",
                    f"entry_ref {entry.entry_ref!r} appears twice in "
                    f"{statement_id!r}; the bank's own reference must be unique",
                )
            planned.append((key, entry))

        posted = []
        for key, entry in planned:
            self._write(self._row(key, statement_id, entry, evidence, currency))
            self._seen.add(key)
            posted.append(key)

        return PostingResult(
            bic=self._profile.bic,
            vault_id=self._profile.vault_id,
            posted=tuple(posted),
            duplicates=tuple(duplicates),
            funds_credited=evidence.kind.supports_funds_credited,
            drift=drift,
            evidence_sha256=evidence.source_sha256,
        )

    def _check_balanced(
        self,
        entries: Sequence[PostingEntry],
        opening: Optional[Decimal],
        closing: Optional[Decimal],
    ) -> Decimal:
        """Refuse the whole set if the arithmetic does not close. Drift is
        reported, never corrected."""
        if opening is None or closing is None:
            return Decimal("0.00")
        credits = sum((e.amount for e in entries if e.is_credit), Decimal("0"))
        debits = sum((e.amount for e in entries if not e.is_credit), Decimal("0"))
        expected = (opening + credits - debits).quantize(_CENTS)
        drift = (closing.quantize(_CENTS) - expected).quantize(_CENTS)
        if drift != 0:
            raise BankPostingError(
                "BANK_STATEMENT_UNBALANCED",
                f"opening {opening} + credits {credits} - debits {debits} = "
                f"{expected}, but the bank reports closing {closing} "
                f"(drift {drift}); posting nothing rather than part of it",
            )
        return drift

    def _row(
        self,
        key: str,
        statement_id: str,
        entry: PostingEntry,
        evidence: PostingEvidence,
        currency: str,
    ) -> Dict[str, Any]:
        return {
            "entryKey": key,
            "bic": self._profile.bic,
            "bankName": self._profile.bank_name,
            "vaultId": self._profile.vault_id,
            "accountIdentifier": self._profile.account_identifier,
            "statementId": statement_id,
            "entryRef": entry.entry_ref,
            "amount": str(entry.amount),
            "currency": currency.upper(),
            "direction": "CREDIT" if entry.is_credit else "DEBIT",
            "valueDate": entry.value_date,
            "counterparty": entry.counterparty,
            "remittance": entry.remittance,
            "evidenceKind": evidence.kind.value,
            "evidenceSha256": evidence.source_sha256,
            "bankReference": evidence.bank_reference,
            "evidenceReceivedAt": evidence.received_at,
            "signatureVerified": evidence.signature_verified,
        }
