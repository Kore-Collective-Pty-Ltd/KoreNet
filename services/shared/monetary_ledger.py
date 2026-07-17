"""Sovereign monetary ledger for KoreNet (Genesis Block 07, E024).

A double-entry, KoreID-anchored monetary ledger for a single chartered unit. Every
posting is balanced (debits + credits sum to zero), exact (``decimal.Decimal``),
append-only, and lineage-linked (each journal entry's KoreID parents the previous
entry, extending the GENESIS-07 chain). Issuance is bounded by the constitutional
monetary charter and, when a ``ConstitutionKernel`` is supplied, every mint is also
run through the constitutional invariants (defence in depth, E002).

Doctrine: money is never rounded/auto-corrected silently -- amounts are validated
and quantised explicitly, and the balanced-posting invariant is asserted on every
transaction (NO_SILENT_FAILURES, fail-closed).

Pure standard library, deterministic, offline-testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Decimal, getcontext
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "LedgerError",
    "Posting",
    "JournalEntry",
    "MonetaryLedger",
    "ISSUER_ACCOUNT",
]

getcontext().prec = 34

_ENTRY_TYPE = "JRNL"
_DOMAIN = "LEDGER"

# The synthetic issuance account. Its balance is the negative of total supply:
# minting credits a holder and debits the issuer; total_supply == -issuer_balance.
ISSUER_ACCOUNT = "ISSUER"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LedgerError(Exception):
    """Raised on any monetary-ledger rule violation. Fail-closed."""


@dataclass(frozen=True)
class Posting:
    """A single debit/credit leg of a balanced journal entry."""

    account: str
    amount: Decimal  # signed: credit > 0, debit < 0

    def as_dict(self) -> Dict[str, Any]:
        return {"account": self.account, "amount": str(self.amount)}


@dataclass(frozen=True)
class JournalEntry:
    """An immutable, balanced, KoreID-anchored ledger transaction."""

    id: str
    kind: str  # mint | burn | transfer
    unit: str
    postings: Sequence[Posting]
    correlation_id: str
    parent: str
    at: datetime
    memo: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "unit": self.unit,
            "postings": [p.as_dict() for p in self.postings],
            "correlation_id": self.correlation_id,
            "parent": self.parent,
            "at": self.at.isoformat(),
            "memo": self.memo,
        }


class MonetaryLedger:
    """Double-entry ledger for one chartered monetary unit with a hard supply cap."""

    def __init__(
        self,
        unit: str,
        max_supply: int,
        *,
        quantum: Decimal = Decimal("0.01"),
        kernel: Any = None,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        if not unit or not unit.isupper():
            raise LedgerError("unit must be a non-empty UPPER token")
        if max_supply <= 0:
            raise LedgerError("max_supply must be positive")
        if quantum <= 0:
            raise LedgerError("quantum must be positive")
        self._unit = unit
        self._max_supply = Decimal(max_supply)
        self._quantum = quantum
        self._kernel = kernel
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._balances: Dict[str, Decimal] = {ISSUER_ACCOUNT: Decimal(0)}
        self._journal: List[JournalEntry] = []

    # ---- introspection ---------------------------------------------------

    @property
    def unit(self) -> str:
        return self._unit

    @property
    def max_supply(self) -> Decimal:
        return self._max_supply

    def total_supply(self) -> Decimal:
        return -self._balances[ISSUER_ACCOUNT]

    def balance(self, account: str) -> Decimal:
        return self._balances.get(account, Decimal(0))

    def accounts(self) -> Dict[str, str]:
        return {a: str(b) for a, b in self._balances.items()}

    def journal(self) -> List[Dict[str, Any]]:
        return [e.as_dict() for e in self._journal]

    # ---- account management ---------------------------------------------

    def open_account(self, account: str) -> str:
        koreid.validate(account)
        if account == ISSUER_ACCOUNT:
            raise LedgerError("ISSUER is a reserved system account")
        if account not in self._balances:
            self._balances[account] = Decimal(0)
            self._emit("ledger.account_opened", {"account": account})
        return account

    # ---- helpers ---------------------------------------------------------

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def _quantise(self, amount: Any) -> Decimal:
        try:
            value = Decimal(str(amount))
        except Exception as exc:  # noqa: BLE001
            raise LedgerError(f"invalid amount: {amount!r}") from exc
        if value <= 0:
            raise LedgerError("amount must be positive")
        # Reject sub-quantum precision rather than silently rounding it away.
        if value != value.quantize(self._quantum, rounding=ROUND_DOWN):
            raise LedgerError(f"amount {value} exceeds unit precision {self._quantum}")
        return value

    def _parent(self) -> str:
        return self._journal[-1].id if self._journal else koreid.GENESIS_ROOT

    def _commit(
        self,
        kind: str,
        postings: Sequence[Posting],
        correlation_id: str,
        memo: str,
    ) -> JournalEntry:
        # Balanced-posting invariant (fail-closed).
        net = sum((p.amount for p in postings), Decimal(0))
        if net != Decimal(0):
            raise LedgerError(f"unbalanced postings: net {net} != 0")
        if not correlation_id:
            raise LedgerError("correlation_id is required")

        when = self._clock().astimezone(timezone.utc)
        parent = self._parent()
        payload = {
            "kind": kind,
            "unit": self._unit,
            "postings": [p.as_dict() for p in postings],
            "correlation_id": correlation_id,
        }
        kid = koreid.mint(_ENTRY_TYPE, _DOMAIN, payload, parent=parent, when=when)
        entry = JournalEntry(
            id=kid,
            kind=kind,
            unit=self._unit,
            postings=tuple(postings),
            correlation_id=correlation_id,
            parent=parent,
            at=when,
            memo=memo,
        )
        # Apply postings only after minting succeeded.
        for p in postings:
            self._balances[p.account] = (
                self._balances.get(p.account, Decimal(0)) + p.amount
            )
        self._journal.append(entry)
        self._emit(f"ledger.{kind}", entry.as_dict())
        return entry

    # ---- operations ------------------------------------------------------

    def mint(
        self,
        to: str,
        amount: Any,
        correlation_id: str,
        *,
        memo: str = "",
    ) -> JournalEntry:
        """Issue new units to ``to``, bounded by the constitutional supply cap."""
        self.open_account(to)
        value = self._quantise(amount)
        new_supply = self.total_supply() + value
        if new_supply > self._max_supply:
            raise LedgerError(f"supply cap breached: {new_supply} > {self._max_supply}")
        # Defence in depth: constitutional invariant check (E002) when wired.
        if self._kernel is not None:
            self._kernel.check(
                {
                    "op": "mint",
                    "unit": self._unit,
                    "resulting_supply": int(new_supply),
                }
            )
        postings = [
            Posting(ISSUER_ACCOUNT, -value),
            Posting(to, value),
        ]
        return self._commit("mint", postings, correlation_id, memo)

    def burn(
        self,
        account: str,
        amount: Any,
        correlation_id: str,
        *,
        memo: str = "",
    ) -> JournalEntry:
        """Destroy units held by ``account`` (reduces total supply)."""
        koreid.validate(account)
        value = self._quantise(amount)
        if self.balance(account) < value:
            raise LedgerError("insufficient balance to burn")
        if self._kernel is not None:
            self._kernel.check({"op": "burn", "unit": self._unit})
        postings = [
            Posting(account, -value),
            Posting(ISSUER_ACCOUNT, value),
        ]
        return self._commit("burn", postings, correlation_id, memo)

    def transfer(
        self,
        src: str,
        dst: str,
        amount: Any,
        correlation_id: str,
        *,
        memo: str = "",
    ) -> JournalEntry:
        """Move units between two holder accounts (supply-neutral)."""
        koreid.validate(src)
        koreid.validate(dst)
        if src == dst:
            raise LedgerError("cannot transfer to the same account")
        value = self._quantise(amount)
        if self.balance(src) < value:
            raise LedgerError("insufficient balance to transfer")
        # Open the destination only after validation so a rejected transfer never
        # leaves an orphan zero-balance account behind.
        self.open_account(dst)
        postings = [
            Posting(src, -value),
            Posting(dst, value),
        ]
        return self._commit("transfer", postings, correlation_id, memo)

    # ---- integrity -------------------------------------------------------

    def validate(self) -> bool:
        """Re-derive every journal entry's KoreID and confirm the chain + balances.

        Verifies: each entry hashes to its committed inputs on its own date and
        parent (lineage), the running balances reconstruct exactly, and the
        conservation invariant (sum of all balances == 0) holds.
        """
        parent = koreid.GENESIS_ROOT
        replay: Dict[str, Decimal] = {ISSUER_ACCOUNT: Decimal(0)}
        for entry in self._journal:
            payload = {
                "kind": entry.kind,
                "unit": entry.unit,
                "postings": [p.as_dict() for p in entry.postings],
                "correlation_id": entry.correlation_id,
            }
            expected = koreid.mint(
                _ENTRY_TYPE, _DOMAIN, payload, parent=parent, when=entry.at
            )
            if expected != entry.id or entry.parent != parent:
                return False
            if sum((p.amount for p in entry.postings), Decimal(0)) != Decimal(0):
                return False
            for p in entry.postings:
                replay[p.account] = replay.get(p.account, Decimal(0)) + p.amount
            parent = entry.id
        if sum(replay.values(), Decimal(0)) != Decimal(0):
            return False  # conservation of value
        # Every known account must reconcile; accounts opened but never posted to
        # are legitimately zero and simply absent from the replay.
        for account, balance in self._balances.items():
            if replay.get(account, Decimal(0)) != balance:
                return False
        return True
