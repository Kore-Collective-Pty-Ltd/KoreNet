"""
ČSOB Slovakia ledger sync — bank statement into the common sovereign ledger.

Flow:
    camt.053 / MT940  ->  BankStatement  ->  CsobSkLedgerSync  ->  GlobalLedgerSync
                                                  |
                                                  +-> Service Bus sync events
                                                  +-> vault / ledger reconciliation

Safety properties, all fail-closed:

- An **unbalanced** statement is never posted. If ``opening + credits - debits``
  does not equal the bank's closing balance, the statement is rejected and a
  drift event is routed to ``korenet-settlement-errors``. A partially posted
  statement is worse than none.
- **Idempotent.** Entries are keyed by ``(statement_id, entry_ref)``. Replaying
  a statement posts nothing new and reports what it skipped, so a retried
  collection cannot double-credit a vault.
- **Exact arithmetic.** All money is ``Decimal``. The common ledger's dataclass
  stores floats, so every conversion is round-trip checked and raises rather
  than silently losing a cent.
- **Vault agreement.** After posting, the vault balance must equal the bank's
  closing balance. Disagreement is reported as drift; it is never "corrected".
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict, List, Optional, Sequence

from korenet_infrastructure.sovereign.ledger_sync import GlobalLedgerSync

from .bank_ledger_ingestion import BankStatement
from .csob_sk_connector import (
    CSOB_SK_BANK_NAME,
    CSOB_SK_BIC,
    CSOB_SK_COUNTRY,
    CSOB_SK_CURRENCY,
)

logger = logging.getLogger("KoreNet.BankingRails.CsobSk.LedgerSync")

#: Non-error lifecycle events. Errors route per the AGENTS.md table.
LEDGER_SYNC_TOPIC = "banking-rail-events"
SETTLEMENT_ERROR_TOPIC = "korenet-settlement-errors"

_CENTS = Decimal("0.01")


class CsobSkLedgerSyncError(RuntimeError):
    """The statement could not be posted to the common ledger."""


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _correlation_id() -> str:
    return os.environ.get("KORENET_CORRELATION_ID") or str(uuid.uuid4())


def _emit(topic: str, event_type: str, severity: str, detail: Dict[str, Any]) -> None:
    """Structured JSON log plus Service Bus publish. Never masks the caller's error."""
    correlation_id = detail.pop("correlationId", None) or _correlation_id()
    timestamp = _utcnow()
    payload = {
        "eventType": event_type,
        "source": "banking-rails-csob-sk-ledger-sync",
        "severity": severity,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestamp": timestamp,
        "timestampUtc": timestamp,
        "bic": CSOB_SK_BIC,
        **detail,
    }
    logger.info(json.dumps(payload))
    try:
        from korenet_infrastructure.middleware.event_bus_singleton import _publish

        _publish(topic, payload)
    except Exception as exc:
        logger.error(
            json.dumps(
                {
                    **payload,
                    "eventType": "EventRoutingFailed",
                    "exceptionType": type(exc).__name__,
                }
            )
        )


def _exact_float(value: Decimal, field_name: str) -> float:
    """Convert to float only when it round-trips exactly; otherwise fail closed."""
    as_float = float(value)
    if Decimal(str(as_float)) != value:
        raise CsobSkLedgerSyncError(
            f"{field_name} {value} cannot be represented exactly as a float; "
            "refusing to post an inexact money value to the common ledger"
        )
    return as_float


@dataclass
class LedgerSyncResult:
    """Outcome of syncing one statement."""

    statement_id: str
    vault_id: str
    account: str
    currency: str
    posted_entry_ids: List[str] = field(default_factory=list)
    skipped_entry_refs: List[str] = field(default_factory=list)
    credits: Decimal = Decimal("0.00")
    debits: Decimal = Decimal("0.00")
    closing_balance: Decimal = Decimal("0.00")
    vault_balance: Optional[Decimal] = None
    reconciled: Optional[bool] = None
    drift: Decimal = Decimal("0.00")
    correlation_id: str = field(default_factory=_correlation_id)
    synced_at: str = field(default_factory=_utcnow)

    @property
    def posted_count(self) -> int:
        return len(self.posted_entry_ids)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "statementId": self.statement_id,
            "vaultId": self.vault_id,
            "account": self.account,
            "currency": self.currency,
            "postedCount": self.posted_count,
            "postedEntryIds": self.posted_entry_ids,
            "skippedEntryRefs": self.skipped_entry_refs,
            "credits": str(self.credits),
            "debits": str(self.debits),
            "closingBalance": str(self.closing_balance),
            "vaultBalance": (
                str(self.vault_balance) if self.vault_balance is not None else None
            ),
            "reconciled": self.reconciled,
            "drift": str(self.drift),
            "correlationId": self.correlation_id,
            "syncedAt": self.synced_at,
        }


class CsobSkLedgerSync:
    """Merges ČSOB SK bank statements into the common sovereign ledger."""

    def __init__(
        self,
        ledger: Optional[GlobalLedgerSync] = None,
        *,
        vault_id: str = "",
        profile: Optional["BankProfile"] = None,
    ) -> None:
        from .bank_profiles import CSOB_SK_PROFILE

        self._profile = profile or CSOB_SK_PROFILE
        self._ledger = ledger if ledger is not None else GlobalLedgerSync()
        self._vault_id = vault_id or self._profile.vault_id
        #: (statement_id, entry_ref) already posted — the idempotency register.
        self._posted_keys: Dict[str, str] = {}

    @property
    def profile(self) -> "BankProfile":
        return self._profile

    @property
    def ledger(self) -> GlobalLedgerSync:
        return self._ledger

    @property
    def vault_id(self) -> str:
        return self._vault_id

    @staticmethod
    def entry_key(statement_id: str, entry_ref: str, bic: str = CSOB_SK_BIC) -> str:
        """Stable idempotency key for one statement line."""
        return hashlib.sha256(
            f"{bic}:{statement_id}:{entry_ref}".encode("utf-8")
        ).hexdigest()

    def sync_statement(self, statement: BankStatement) -> LedgerSyncResult:
        """
        Post a balanced statement into the common ledger.

        Raises :class:`CsobSkLedgerSyncError` if the statement does not balance
        or carries the wrong currency. Nothing is posted in that case.
        """
        correlation_id = _correlation_id()
        profile = self._profile

        if statement.currency != profile.currency:
            detail = {
                "correlationId": correlation_id,
                "error": {
                    "code": "BANK_LEDGER_CURRENCY_MISMATCH",
                    "message": (
                        f"statement currency {statement.currency} is not "
                        f"{profile.currency}"
                    ),
                },
                "context": {
                    "statementId": statement.statement_id,
                    "bic": profile.bic,
                },
            }
            _emit(SETTLEMENT_ERROR_TOPIC, "BankLedgerSyncRejected", "HIGH", detail)
            raise CsobSkLedgerSyncError(
                f"{profile.bic} statements must be {profile.currency}, "
                f"got {statement.currency}"
            )

        if not statement.is_balanced():
            expected = statement.expected_closing()
            drift = (statement.closing_balance - expected).quantize(
                _CENTS, rounding=ROUND_HALF_UP
            )
            detail = {
                "correlationId": correlation_id,
                "error": {
                    "code": "BANK_STATEMENT_UNBALANCED",
                    "message": (
                        "opening + credits - debits does not equal closing; "
                        "nothing was posted"
                    ),
                },
                "context": {
                    "statementId": statement.statement_id,
                    "bic": profile.bic,
                    "account": statement.account,
                    "opening": str(statement.opening_balance),
                    "credits": str(statement.credit_total()),
                    "debits": str(statement.debit_total()),
                    "expectedClosing": str(expected),
                    "reportedClosing": str(statement.closing_balance),
                    "drift": str(drift),
                },
            }
            _emit(SETTLEMENT_ERROR_TOPIC, "BankStatementUnbalanced", "CRITICAL", detail)
            raise CsobSkLedgerSyncError(
                f"statement {statement.statement_id} does not balance: expected "
                f"closing {expected}, bank reported {statement.closing_balance}"
            )

        result = LedgerSyncResult(
            statement_id=statement.statement_id,
            vault_id=self._vault_id,
            account=statement.account,
            currency=statement.currency,
            credits=statement.credit_total(),
            debits=statement.debit_total(),
            closing_balance=statement.closing_balance,
            correlation_id=correlation_id,
        )

        running = statement.opening_balance
        for entry in statement.entries:
            key = self.entry_key(statement.statement_id, entry.entry_ref, profile.bic)
            if key in self._posted_keys:
                result.skipped_entry_refs.append(entry.entry_ref)
                continue

            amount = Decimal(str(entry.amount)).quantize(_CENTS, rounding=ROUND_HALF_UP)
            running = running + amount if entry.is_credit else running - amount

            posted = self._ledger.post_entry(
                ledger_type=(
                    "BANK_STATEMENT_CREDIT"
                    if entry.is_credit
                    else "BANK_STATEMENT_DEBIT"
                ),
                country_name=profile.country_iso2,
                country_iso2=profile.country_iso2,
                vault_id=self._vault_id,
                account_id=statement.account,
                credit_local=_exact_float(amount, "credit") if entry.is_credit else 0.0,
                debit_local=0.0 if entry.is_credit else _exact_float(amount, "debit"),
                currency=profile.currency,
                local_currency=profile.currency,
                narration=entry.remittance or "",
                reference=entry.entry_ref,
                uetr_dashed=entry.uetr or "",
                counterparty=entry.counterparty or profile.bank_name,
                balance_local=_exact_float(running, "runningBalance"),
            )
            self._posted_keys[key] = posted.entry_id
            result.posted_entry_ids.append(posted.entry_id)

        _emit(
            LEDGER_SYNC_TOPIC,
            "BankLedgerSynced",
            "LOW",
            {"correlationId": correlation_id, "context": result.to_dict()},
        )
        return result

    def reconcile_vault(
        self, result: LedgerSyncResult, vault_balance: Decimal
    ) -> LedgerSyncResult:
        """
        Compare the vault against the bank's closing balance.

        Drift is reported, never corrected — silently adjusting a vault to match
        a bank statement destroys the evidence that they disagreed.
        """
        vault_balance = Decimal(str(vault_balance)).quantize(
            _CENTS, rounding=ROUND_HALF_UP
        )
        drift = (vault_balance - result.closing_balance).quantize(
            _CENTS, rounding=ROUND_HALF_UP
        )
        result.vault_balance = vault_balance
        result.drift = drift
        result.reconciled = drift == Decimal("0.00")

        if result.reconciled:
            _emit(
                LEDGER_SYNC_TOPIC,
                "CsobSkVaultReconciled",
                "LOW",
                {"correlationId": result.correlation_id, "context": result.to_dict()},
            )
        else:
            _emit(
                SETTLEMENT_ERROR_TOPIC,
                "CsobSkVaultDrift",
                "HIGH",
                {
                    "correlationId": result.correlation_id,
                    "error": {
                        "code": "CSOB_SK_VAULT_DRIFT",
                        "message": (
                            f"vault {self._vault_id} is {drift} away from the bank's "
                            "closing balance; not corrected automatically"
                        ),
                    },
                    "context": result.to_dict(),
                },
            )
        return result

    def vault_balance(self) -> Decimal:
        """Balance derived purely from posted ledger entries for this vault."""
        total = Decimal("0.00")
        for entry_id in self._ledger._by_vault.get(self._vault_id, []):
            entry = self._ledger._entries[entry_id]
            total += Decimal(str(entry.credit_local)) - Decimal(str(entry.debit_local))
        return total.quantize(_CENTS, rounding=ROUND_HALF_UP)

    def posted_entry_ids(self) -> Sequence[str]:
        return tuple(self._posted_keys.values())
