"""Enhancement #5 — Real-Time Bank Connectivity Adapter Layer.

Defines the interface every bank connector implements (real-time balance,
payment initiation, statement ingestion) plus a governed registry and a
ledger-backed **reference** adapter for development / integration testing.

IMPORTANT: the reference adapter (`LedgerReferenceAdapter`) is NOT a production
path — it operates against the internal clearing sub-ledger so the end-to-end
flow can be exercised without live bank credentials. It reports
`is_production_safe = False`; production deployments register real adapters that
implement `BankConnectivityAdapter` against live bank APIs, authenticating via
Workload Identity / Key Vault (never inline secrets). The registry can be put in
strict mode to refuse non-production-safe adapters.
"""

from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Dict, List, Optional

from .clearing import ClearingState
from .errors import TreasuryClearingError
from .iso20022 import CanonicalEntry
from .money import Money


class BankAdapterError(TreasuryClearingError):
    code = "BANK_ADAPTER_ERROR"
    category = "infrastructure"


@dataclass
class PaymentInstruction:
    source_account_ref: str
    beneficiary_ref: str
    amount: Money
    corridor: str = ""
    rail: str = ""
    uetr: str = ""
    remittance_info: str = ""


@dataclass
class PaymentInitiationResult:
    accepted: bool
    status: str                # ACSP (accepted) | RJCT (rejected) | PDNG
    provider_ref: str = ""
    uetr: str = ""
    clearing_id: str = ""
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "accepted": self.accepted,
            "status": self.status,
            "provider_ref": self.provider_ref,
            "uetr": self.uetr,
            "clearing_id": self.clearing_id,
            "reason": self.reason,
        }


class BankConnectivityAdapter(ABC):
    """The contract every bank connector implements."""

    #: Human bank id / BIC this adapter serves.
    bank_id: str = ""
    #: False for dev/test adapters; the registry can refuse these in strict mode.
    is_production_safe: bool = False

    @abstractmethod
    def get_balance(self, account_ref: str, currency: str) -> Money:
        """Real-time balance retrieval."""

    @abstractmethod
    def initiate_payment(self, instruction: PaymentInstruction) -> PaymentInitiationResult:
        """Payment initiation (pain.001-equivalent)."""

    @abstractmethod
    def fetch_statement(
        self, account_ref: str, currency: str, *, since: Optional[date] = None
    ) -> List[CanonicalEntry]:
        """Statement ingestion (camt.05x-equivalent) as canonical entries."""

    def capabilities(self) -> Dict[str, bool]:
        return {
            "real_time_balance": True,
            "payment_initiation": True,
            "statement_ingestion": True,
            "is_production_safe": self.is_production_safe,
        }


class LedgerReferenceAdapter(BankConnectivityAdapter):
    """Dev/test adapter backed by the internal clearing sub-ledger (NOT production).

    * balance      -> reads the treasury sub-ledger,
    * payment      -> runs a governed OUTBOUND flow through the clearing service,
    * statement    -> materializes the account's booked movements as canonical
                      entries so reconciliation (#13) can be exercised end to end.
    """

    is_production_safe = False

    def __init__(self, service, *, bank_id: str = "REFERENCE") -> None:
        self._service = service
        self.bank_id = bank_id

    def get_balance(self, account_ref: str, currency: str) -> Money:
        # Fail closed on an unknown account (registry lookup raises).
        self._service.registry.get(account_ref)
        return self._service.ledger.balance(account_ref, currency)

    def initiate_payment(self, instruction: PaymentInstruction) -> PaymentInitiationResult:
        try:
            inst = self._service.outbound(
                settlement_id=instruction.source_account_ref,
                external_ref=instruction.beneficiary_ref,
                amount=instruction.amount,
                uetr=instruction.uetr or None,
                corridor=instruction.corridor,
                rail=instruction.rail,
            )
        except Exception as exc:
            return PaymentInitiationResult(
                accepted=False, status="RJCT",
                reason=f"{type(exc).__name__}: {exc}",
            )
        accepted = inst.state is ClearingState.POSTED
        return PaymentInitiationResult(
            accepted=accepted,
            status="ACSP" if accepted else "RJCT",
            provider_ref=f"{self.bank_id}-{inst.clearing_id[:12]}",
            uetr=inst.uetr,
            clearing_id=inst.clearing_id,
            reason="" if accepted else f"not posted (state={inst.state.value})",
        )

    def fetch_statement(
        self, account_ref: str, currency: str, *, since: Optional[date] = None
    ) -> List[CanonicalEntry]:
        self._service.registry.get(account_ref)
        entries: List[CanonicalEntry] = []
        for m in self._service.ledger.movements(account_id=account_ref):
            if m.currency != currency.upper():
                continue
            if since is not None:
                try:
                    posted = datetime.fromisoformat(m.posted_at).date()
                    if posted < since:
                        continue
                except ValueError:
                    pass
            entries.append(
                CanonicalEntry(
                    amount=Money(m.amount_minor, m.currency),
                    credit_debit="CRDT" if m.direction == "CREDIT" else "DBIT",
                    uetr=m.uetr,
                    reference=m.clearing_id,
                )
            )
        return entries

    def capabilities(self) -> Dict[str, bool]:
        caps = super().capabilities()
        caps["instant_support"] = True
        caps["high_throughput"] = True
        return caps


class BankAdapterRegistry:
    """Thread-safe registry of bank connectivity adapters keyed by bank id / BIC."""

    def __init__(self, *, strict_production: bool = False) -> None:
        self._lock = threading.RLock()
        self._adapters: Dict[str, BankConnectivityAdapter] = {}
        self._strict = strict_production

    def register(self, adapter: BankConnectivityAdapter) -> BankConnectivityAdapter:
        if not adapter.bank_id:
            raise BankAdapterError("adapter must declare a bank_id")
        if self._strict and not adapter.is_production_safe:
            raise BankAdapterError(
                f"strict mode: refusing non-production-safe adapter '{adapter.bank_id}'"
            )
        with self._lock:
            self._adapters[adapter.bank_id.upper()] = adapter
        return adapter

    def get(self, bank_id: str) -> BankConnectivityAdapter:
        with self._lock:
            adapter = self._adapters.get(bank_id.upper())
        if adapter is None:
            raise BankAdapterError(f"no bank adapter registered for '{bank_id}'")
        return adapter

    def list_adapters(self) -> List[dict]:
        with self._lock:
            return [
                {"bank_id": a.bank_id, **a.capabilities()}
                for a in self._adapters.values()
            ]
