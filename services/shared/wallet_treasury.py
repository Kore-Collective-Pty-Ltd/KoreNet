"""Universal wallet & treasury orchestration for KoreNet (E027 / E028).

Two monetary-layer primitives built on ``monetary_ledger.MonetaryLedger``:

  * ``WalletService`` (E027) -- KoreID-bound wallets over the sovereign ledger.
    Every participant holds a wallet; transfers are ledger postings with an
    optional per-wallet spend policy (daily cap) enforced fail-closed.
  * ``Treasury`` (E028) -- a governed treasury account with named budget envelopes
    and N-of-M multisig disbursement. Funds can only leave an envelope after the
    approval quorum is met (mirrors the constitutional multisig gate, E014), and
    never beyond the envelope's remaining balance.

Pure standard library, deterministic, exact ``Decimal`` money, fail-closed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
    import monetary_ledger as ml
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]
    from . import monetary_ledger as ml  # type: ignore[no-redef]

__all__ = [
    "WalletError",
    "Wallet",
    "WalletService",
    "TreasuryError",
    "BudgetEnvelope",
    "Disbursement",
    "Treasury",
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# E027 - Universal wallet framework
# ---------------------------------------------------------------------------


class WalletError(Exception):
    """Raised on any wallet rule violation. Fail-closed."""


@dataclass
class Wallet:
    """A KoreID-bound wallet with an optional rolling daily spend cap."""

    owner: str
    daily_cap: Optional[Decimal] = None
    _spent_today: Decimal = field(default=Decimal(0), repr=False)
    _window_start: Optional[datetime] = field(default=None, repr=False)

    def as_dict(self, balance: Decimal) -> Dict[str, Any]:
        return {
            "owner": self.owner,
            "balance": str(balance),
            "daily_cap": str(self.daily_cap) if self.daily_cap is not None else None,
            "spent_today": str(self._spent_today),
        }


class WalletService:
    """Manages wallets and moves value through the underlying monetary ledger."""

    def __init__(
        self,
        ledger: "ml.MonetaryLedger",
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._ledger = ledger
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._wallets: Dict[str, Wallet] = {}

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def create(self, owner: str, *, daily_cap: Optional[Any] = None) -> Wallet:
        koreid.validate(owner)
        if owner in self._wallets:
            raise WalletError(f"wallet already exists for {owner}")
        cap = Decimal(str(daily_cap)) if daily_cap is not None else None
        if cap is not None and cap <= 0:
            raise WalletError("daily_cap must be positive")
        self._ledger.open_account(owner)
        wallet = Wallet(owner=owner, daily_cap=cap)
        self._wallets[owner] = wallet
        self._emit("wallet.created", wallet.as_dict(self._ledger.balance(owner)))
        return wallet

    def _require(self, owner: str) -> Wallet:
        if owner not in self._wallets:
            raise WalletError(f"no wallet for {owner}")
        return self._wallets[owner]

    def balance(self, owner: str) -> Decimal:
        self._require(owner)
        return self._ledger.balance(owner)

    def _check_and_track_cap(self, wallet: Wallet, amount: Decimal) -> None:
        if wallet.daily_cap is None:
            return
        now = self._clock().astimezone(timezone.utc)
        if wallet._window_start is None or now - wallet._window_start >= timedelta(
            days=1
        ):
            wallet._window_start = now
            wallet._spent_today = Decimal(0)
        if wallet._spent_today + amount > wallet.daily_cap:
            raise WalletError(
                f"daily spend cap exceeded: "
                f"{wallet._spent_today + amount} > {wallet.daily_cap}"
            )
        wallet._spent_today += amount

    def transfer(
        self, src: str, dst: str, amount: Any, correlation_id: str, *, memo: str = ""
    ) -> Dict[str, Any]:
        wallet = self._require(src)
        self._require(dst)
        value = Decimal(str(amount))
        self._check_and_track_cap(wallet, value)
        entry = self._ledger.transfer(src, dst, amount, correlation_id, memo=memo)
        self._emit("wallet.transfer", entry.as_dict())
        return entry.as_dict()

    def view(self, owner: str) -> Dict[str, Any]:
        wallet = self._require(owner)
        return wallet.as_dict(self._ledger.balance(owner))


# ---------------------------------------------------------------------------
# E028 - Treasury orchestration
# ---------------------------------------------------------------------------


class TreasuryError(Exception):
    """Raised on any treasury rule violation. Fail-closed."""


@dataclass
class BudgetEnvelope:
    """A named, capped budget line within the treasury."""

    name: str
    allocated: Decimal
    spent: Decimal = Decimal(0)

    @property
    def remaining(self) -> Decimal:
        return self.allocated - self.spent

    def as_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "allocated": str(self.allocated),
            "spent": str(self.spent),
            "remaining": str(self.remaining),
        }


@dataclass
class Disbursement:
    """A multisig-gated disbursement request from a budget envelope."""

    id: str
    envelope: str
    recipient: str
    amount: Decimal
    quorum: int
    correlation_id: str
    approvals: Dict[str, datetime] = field(default_factory=dict)
    status: str = "PENDING"  # PENDING | EXECUTED | REJECTED

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "envelope": self.envelope,
            "recipient": self.recipient,
            "amount": str(self.amount),
            "quorum": self.quorum,
            "approvals": sorted(self.approvals),
            "status": self.status,
        }


class Treasury:
    """A governed treasury with budget envelopes and multisig disbursement (E028)."""

    def __init__(
        self,
        account: str,
        ledger: "ml.MonetaryLedger",
        signers: Sequence[str],
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        koreid.validate(account)
        if len(signers) < 1:
            raise TreasuryError("at least one signer required")
        for s in signers:
            koreid.validate(s)
        if len(set(signers)) != len(signers):
            raise TreasuryError("duplicate signers")
        self._account = ledger.open_account(account)
        self._ledger = ledger
        self._signers = tuple(signers)
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._envelopes: Dict[str, BudgetEnvelope] = {}
        self._disbursements: Dict[str, Disbursement] = {}

    @property
    def account(self) -> str:
        return self._account

    @property
    def signers(self) -> Sequence[str]:
        return self._signers

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def balance(self) -> Decimal:
        return self._ledger.balance(self._account)

    def envelope(self, name: str) -> BudgetEnvelope:
        if name not in self._envelopes:
            raise TreasuryError(f"unknown envelope: {name}")
        return self._envelopes[name]

    def create_envelope(self, name: str, allocated: Any) -> BudgetEnvelope:
        if not name:
            raise TreasuryError("envelope name required")
        if name in self._envelopes:
            raise TreasuryError(f"envelope already exists: {name}")
        amount = Decimal(str(allocated))
        if amount <= 0:
            raise TreasuryError("allocation must be positive")
        committed = sum((e.allocated for e in self._envelopes.values()), Decimal(0))
        if committed + amount > self.balance():
            raise TreasuryError("allocation exceeds unallocated treasury balance")
        env = BudgetEnvelope(name=name, allocated=amount)
        self._envelopes[name] = env
        self._emit("treasury.envelope_created", env.as_dict())
        return env

    def request_disbursement(
        self,
        envelope: str,
        recipient: str,
        amount: Any,
        correlation_id: str,
        *,
        quorum: int,
    ) -> Disbursement:
        koreid.validate(recipient)
        env = self.envelope(envelope)
        value = Decimal(str(amount))
        if value <= 0:
            raise TreasuryError("disbursement amount must be positive")
        if value > env.remaining:
            raise TreasuryError("disbursement exceeds envelope remaining balance")
        if not (1 <= quorum <= len(self._signers)):
            raise TreasuryError("quorum must be within [1, len(signers)]")
        if not correlation_id:
            raise TreasuryError("correlation_id is required")

        payload = {
            "envelope": envelope,
            "recipient": recipient,
            "amount": str(value),
            "correlation_id": correlation_id,
        }
        kid = koreid.mint("DISB", "TREASURY", payload)
        disb = Disbursement(
            id=kid,
            envelope=envelope,
            recipient=recipient,
            amount=value,
            quorum=quorum,
            correlation_id=correlation_id,
        )
        self._disbursements[kid] = disb
        self._emit("treasury.disbursement_requested", disb.as_dict())
        return disb

    def approve(self, disbursement_id: str, signer: str) -> Disbursement:
        disb = self._require_pending(disbursement_id)
        koreid.validate(signer)
        if signer not in self._signers:
            raise TreasuryError("signer is not a treasury signer")
        if signer in disb.approvals:
            raise TreasuryError("signer already approved")
        disb.approvals[signer] = self._clock().astimezone(timezone.utc)
        self._emit(
            "treasury.disbursement_approved",
            {
                "id": disbursement_id,
                "approvals": len(disb.approvals),
                "quorum": disb.quorum,
            },
        )
        return disb

    def execute(self, disbursement_id: str) -> Dict[str, Any]:
        """Execute a disbursement iff quorum met; posts to the ledger, fail-closed."""
        disb = self._require_pending(disbursement_id)
        if len(disb.approvals) < disb.quorum:
            raise TreasuryError(f"quorum not met: {len(disb.approvals)}/{disb.quorum}")
        env = self.envelope(disb.envelope)
        if disb.amount > env.remaining:
            raise TreasuryError("envelope remaining balance changed; cannot execute")
        self._ledger.transfer(
            self._account,
            disb.recipient,
            disb.amount,
            disb.correlation_id,
            memo=f"treasury:{disb.envelope}",
        )
        env.spent += disb.amount
        disb.status = "EXECUTED"
        self._emit("treasury.disbursed", disb.as_dict())
        return disb.as_dict()

    def reject(self, disbursement_id: str, reason: str = "") -> Disbursement:
        disb = self._require_pending(disbursement_id)
        disb.status = "REJECTED"
        self._emit(
            "treasury.disbursement_rejected",
            {"id": disbursement_id, "reason": reason},
        )
        return disb

    def get(self, disbursement_id: str) -> Disbursement:
        if disbursement_id not in self._disbursements:
            raise TreasuryError(f"unknown disbursement: {disbursement_id}")
        return self._disbursements[disbursement_id]

    def _require_pending(self, disbursement_id: str) -> Disbursement:
        disb = self.get(disbursement_id)
        if disb.status != "PENDING":
            raise TreasuryError(f"disbursement is {disb.status}, not pending")
        return disb
