from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional
import uuid

MONEY_QUANT = Decimal("0.01")


@dataclass
class LedgerAccount:
    account_id: str
    currency: str
    balance: Decimal = Decimal("0")
    active: bool = True


@dataclass
class LedgerEntry:
    entry_id: str
    correlation_id: str
    reference: str
    debit_account: str
    credit_account: str
    amount: Decimal
    currency: str
    metadata: Dict[str, str] = field(default_factory=dict)
    timestamp_utc: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )


class LedgerEngine:
    def __init__(self) -> None:
        self._accounts: Dict[str, LedgerAccount] = {}
        self._entries: List[LedgerEntry] = []
        self._idempotency_index: Dict[str, str] = {}

    def create_account(self, account_id: str, currency: str) -> LedgerAccount:
        if account_id in self._accounts:
            return self._accounts[account_id]
        account = LedgerAccount(account_id=account_id, currency=currency.upper())
        self._accounts[account_id] = account
        return account

    def get_account(self, account_id: str) -> Optional[LedgerAccount]:
        return self._accounts.get(account_id)

    def post_double_entry(
        self,
        *,
        correlation_id: str,
        reference: str,
        debit_account: str,
        credit_account: str,
        amount: Decimal,
        idempotency_key: str,
        metadata: Optional[Dict[str, str]] = None,
    ) -> LedgerEntry:
        if idempotency_key in self._idempotency_index:
            existing_id = self._idempotency_index[idempotency_key]
            return next(e for e in self._entries if e.entry_id == existing_id)

        if amount <= 0:
            raise ValueError("Ledger amount must be positive")

        debit = self._require_active_account(debit_account)
        credit = self._require_active_account(credit_account)

        if debit.currency != credit.currency:
            raise ValueError("Ledger currency mismatch between debit and credit account")

        norm_amount = amount.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
        if debit.balance < norm_amount:
            raise ValueError("Insufficient funds on debit account")

        debit.balance -= norm_amount
        credit.balance += norm_amount

        entry = LedgerEntry(
            entry_id=str(uuid.uuid4()),
            correlation_id=correlation_id,
            reference=reference,
            debit_account=debit.account_id,
            credit_account=credit.account_id,
            amount=norm_amount,
            currency=debit.currency,
            metadata=metadata or {},
        )
        self._entries.append(entry)
        self._idempotency_index[idempotency_key] = entry.entry_id
        return entry

    def list_entries(self, reference: Optional[str] = None) -> List[LedgerEntry]:
        if reference is None:
            return list(self._entries)
        return [entry for entry in self._entries if entry.reference == reference]

    def trial_balance(self) -> Decimal:
        total = Decimal("0")
        for account in self._accounts.values():
            total += account.balance
        return total.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)

    def _require_active_account(self, account_id: str) -> LedgerAccount:
        account = self._accounts.get(account_id)
        if account is None:
            raise ValueError(f"Unknown ledger account: {account_id}")
        if not account.active:
            raise ValueError(f"Inactive ledger account: {account_id}")
        return account
