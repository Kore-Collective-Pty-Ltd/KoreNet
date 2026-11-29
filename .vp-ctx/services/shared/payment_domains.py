"""Segregated Payment Domain Model — KoreNet Treasury Topology keystone.

Implements the enforceable foundation for the target operating model:

    Treasury Core is the liquidity concentration / funding engine and MUST NOT
    carry operational transaction noise. A Clearing Control domain is mandatory
    and every inbound / outbound / payment / withdrawal / payroll flow MUST pass
    through it. Switch (collection) inflow, Settlement (payout) outflow, Payroll,
    Corporate Ops, Vault Liquidity, Nostro and Securities are separate operational
    domains. Payroll is ring-fenced and never mixes with Settlement or collections.
    End-of-day, non-core balances sweep back to Treasury Core via Clearing.

This module is the single, deterministic, fail-closed policy core the rest of the
topology migration (sweep/ZBA, prefunding, idle reallocation, clearing
orchestrator) builds on. It is pure standard library, offline-testable, and does
NOT itself move money — it decides whether a proposed move is topologically legal
and, if so, decomposes it into the clearing-routed legs that must be executed.

Doctrine honoured:
  * ENFORCE_KOREID / NO_FIELD_WITHOUT_KOREID_REJECT — every domain account carries
    a valid KoreID or it is rejected.
  * Fail-closed / NO_SILENT_FAILURES — an illegal move RAISES PaymentDomainError;
    a blocked evaluation returns a Decision with allowed=False and an explicit
    reason (never a silent pass).
  * Settle-before-post / no-bypass — Treasury Core purity and the mandatory
    clearing hop are enforced structurally, not by convention.
  * Money is Decimal end-to-end — never float, never implicitly rounded.
  * Additive + migration-safe — nothing here mutates existing flows; callers opt
    in behind a feature toggle.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import koreid

# Canonical payment-truth controls (services/shared, optional import): every
# domain-policy verdict on a proposed money move is recorded as an
# InternalOutcomeDecision — allowed moves are scoped accepts citing the
# policy evaluation, blocked moves are fail_closed. Policy verdicts are
# internal opinions, never settlement or beneficiary-credit evidence.
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - package-style import fallback
    try:
        from . import truth_wiring as _tw  # type: ignore[no-redef]
    except ImportError:
        _tw = None

_DECISIONS = (
    _tw.DecisionRecorder(
        "payment-domains",
        log_path=os.environ.get("PAYMENT_DOMAINS_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:shared-payment-domains",
    )
    if _tw is not None
    else None
)


def _record_decision(
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str = "",
    next_action: str = "",
) -> None:
    """Audit-only decision record; never blocks the policy evaluation."""
    if _DECISIONS is None:
        return
    try:
        _DECISIONS.record(
            scope=scope,
            decision=decision,
            rule_id=rule_id,
            evidence_ref=evidence_ref,
            next_authorised_action=next_action,
        )
    except Exception:  # noqa: BLE001 - audit must not break the policy engine
        pass

__all__ = [
    "PaymentDomainError",
    "AccountDomain",
    "MoveType",
    "DomainAccount",
    "AccountDomainRegistry",
    "MoveLeg",
    "Decision",
    "PaymentDomainPolicy",
]


class PaymentDomainError(Exception):
    """Raised on a fail-closed payment-domain violation (bad KoreID, bad config)."""


class AccountDomain(str, Enum):
    """The segregated operational domains of the target account topology."""

    TREASURY_CORE = (
        "TREASURY_CORE"  # liquidity concentration + funding engine (kept pure)
    )
    CLEARING = "CLEARING"  # mandatory pass-through; reconciles to zero daily
    SWITCH_INFLOW = "SWITCH_INFLOW"  # card / EFT / wallet collections (inbound)
    SETTLEMENT_OUT = (
        "SETTLEMENT_OUT"  # merchant payouts, partner settlement, withdrawals
    )
    PAYROLL = "PAYROLL"  # ring-fenced employee + payroll-tax flows
    CORPORATE_OPS = "CORPORATE_OPS"  # optional vendor / internal expense
    VAULT_LIQUIDITY = "VAULT_LIQUIDITY"  # institutional liquidity containers
    NOSTRO = "NOSTRO"  # correspondent / nostro positions
    SECURITIES = "SECURITIES"  # bonds / NCDs / T-bills inventory

    @classmethod
    def coerce(cls, value: "AccountDomain | str") -> "AccountDomain":
        if isinstance(value, AccountDomain):
            return value
        try:
            return cls(str(value).upper())
        except ValueError as exc:  # noqa: BLE001
            raise PaymentDomainError(f"unknown account domain: {value!r}") from exc


class MoveType(str, Enum):
    """Kinds of money movement the topology recognises."""

    COLLECTION = "COLLECTION"  # inbound funds landing in Switch Inflow
    PAYOUT = "PAYOUT"  # merchant / partner disbursement out
    WITHDRAWAL = "WITHDRAWAL"  # customer / treasury withdrawal out
    PREFUND = "PREFUND"  # fund an operating domain from Treasury Core
    SWEEP = "SWEEP"  # end-of-day concentration back to Treasury Core
    PAYROLL_FUND = "PAYROLL_FUND"  # fund the ring-fenced payroll domain
    PAYROLL_DISBURSE = "PAYROLL_DISBURSE"  # pay employees / payroll tax out
    VAULT_FUND = "VAULT_FUND"  # move approved vault liquidity to bank domain

    @classmethod
    def coerce(cls, value: "MoveType | str") -> "MoveType":
        if isinstance(value, MoveType):
            return value
        try:
            return cls(str(value).upper())
        except ValueError as exc:  # noqa: BLE001
            raise PaymentDomainError(f"unknown move type: {value!r}") from exc


# Domains that must never carry operational transaction noise directly. Every
# move touching one of these has to be a funding/sweep move routed via Clearing.
_PURE_DOMAINS = frozenset({AccountDomain.TREASURY_CORE})

# Domains that are ring-fenced: they may only interact with Clearing, never with
# another operational domain directly.
_RING_FENCED = frozenset({AccountDomain.PAYROLL})


@dataclass(frozen=True)
class DomainAccount:
    """A registered operating/treasury account bound to exactly one domain.

    Stores the account's domain role, owning bank, currency, corridor eligibility,
    funding + sweep rules and security posture — the Account/Domain Metadata
    Registry record the whole topology reasons over.
    """

    kore_id: str
    domain: AccountDomain
    bank: str
    currency: str
    label: str = ""
    corridor_eligibility: Tuple[str, ...] = ()
    sweep_target: Optional[str] = None  # kore_id of the account idle cash sweeps to
    sweepable: bool = True
    security_posture: str = "STANDARD"

    def __post_init__(self) -> None:
        # ENFORCE_KOREID: a domain account without a valid KoreID is rejected.
        if not koreid.is_valid(self.kore_id):
            raise PaymentDomainError(
                f"domain account {self.label or self.bank!r} has invalid KoreID: {self.kore_id!r}"
            )
        if not self.bank:
            raise PaymentDomainError(f"domain account {self.kore_id} missing bank")
        if not self.currency or len(self.currency) != 3:
            raise PaymentDomainError(
                f"domain account {self.kore_id} has invalid currency: {self.currency!r}"
            )

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "DomainAccount":
        return cls(
            kore_id=str(d["kore_id"]),
            domain=AccountDomain.coerce(d["domain"]),
            bank=str(d.get("bank", "")),
            currency=str(d.get("currency", "")).upper(),
            label=str(d.get("label", "")),
            corridor_eligibility=tuple(d.get("corridor_eligibility", ()) or ()),
            sweep_target=(str(d["sweep_target"]) if d.get("sweep_target") else None),
            sweepable=bool(d.get("sweepable", True)),
            security_posture=str(d.get("security_posture", "STANDARD")),
        )


class AccountDomainRegistry:
    """In-memory canonical registry of domain-bound accounts.

    Enforces that each account has exactly one domain role (an account cannot be
    reclassified silently) and that at most one Treasury Core account exists per
    currency (the concentration engine per currency).
    """

    def __init__(self) -> None:
        self._by_id: Dict[str, DomainAccount] = {}

    def register(self, account: DomainAccount) -> DomainAccount:
        existing = self._by_id.get(account.kore_id)
        if existing is not None and existing.domain != account.domain:
            raise PaymentDomainError(
                f"account {account.kore_id} already registered as {existing.domain.value}; "
                f"cannot silently reclassify to {account.domain.value}"
            )
        if account.domain is AccountDomain.TREASURY_CORE:
            clash = self._treasury_core_for(account.currency)
            if clash is not None and clash.kore_id != account.kore_id:
                raise PaymentDomainError(
                    f"a Treasury Core account for {account.currency} already exists "
                    f"({clash.kore_id}); topology allows one concentration account per currency"
                )
        self._by_id[account.kore_id] = account
        return account

    def get(self, kore_id: str) -> DomainAccount:
        account = self._by_id.get(kore_id)
        if account is None:
            raise PaymentDomainError(f"account not registered: {kore_id}")
        return account

    def _treasury_core_for(self, currency: str) -> Optional[DomainAccount]:
        for acct in self._by_id.values():
            if (
                acct.domain is AccountDomain.TREASURY_CORE
                and acct.currency == currency.upper()
            ):
                return acct
        return None

    def treasury_core_for(self, currency: str) -> DomainAccount:
        core = self._treasury_core_for(currency)
        if core is None:
            raise PaymentDomainError(
                f"no Treasury Core account configured for {currency}"
            )
        return core

    def clearing_for(self, currency: str) -> DomainAccount:
        for acct in self._by_id.values():
            if (
                acct.domain is AccountDomain.CLEARING
                and acct.currency == currency.upper()
            ):
                return acct
        raise PaymentDomainError(
            f"no Clearing Control account configured for {currency}"
        )

    def accounts(self) -> List[DomainAccount]:
        return list(self._by_id.values())


@dataclass(frozen=True)
class MoveLeg:
    """One clearing-routed leg of a decomposed move (debit -> credit)."""

    from_account: str
    to_account: str
    amount: Decimal
    sequence: int


@dataclass(frozen=True)
class Decision:
    """The fail-closed outcome of evaluating a proposed move."""

    allowed: bool
    move_type: MoveType
    legs: Tuple[MoveLeg, ...] = ()
    reason: str = ""

    def require(self) -> "Decision":
        """Fail-closed accessor: raise if the move was blocked."""
        if not self.allowed:
            raise PaymentDomainError(
                f"move blocked by payment-domain policy: {self.reason}"
            )
        return self


# Which (source_domain, destination_domain) pairs each move type may connect.
# Anything not listed is blocked — no-bypass by construction. Note every entry
# either originates or terminates at CLEARING (or is a Clearing hop itself),
# which is what forces all flows through the Clearing Control domain.
_LEGAL_ENDPOINTS: Dict[MoveType, Tuple[Tuple[AccountDomain, AccountDomain], ...]] = {
    MoveType.COLLECTION: ((AccountDomain.SWITCH_INFLOW, AccountDomain.CLEARING),),
    MoveType.PAYOUT: ((AccountDomain.CLEARING, AccountDomain.SETTLEMENT_OUT),),
    MoveType.WITHDRAWAL: ((AccountDomain.CLEARING, AccountDomain.SETTLEMENT_OUT),),
    MoveType.PREFUND: (
        (AccountDomain.TREASURY_CORE, AccountDomain.CLEARING),
        (AccountDomain.CLEARING, AccountDomain.SWITCH_INFLOW),
        (AccountDomain.CLEARING, AccountDomain.SETTLEMENT_OUT),
        (AccountDomain.CLEARING, AccountDomain.CORPORATE_OPS),
        (AccountDomain.CLEARING, AccountDomain.NOSTRO),
    ),
    MoveType.SWEEP: (
        (AccountDomain.SWITCH_INFLOW, AccountDomain.CLEARING),
        (AccountDomain.SETTLEMENT_OUT, AccountDomain.CLEARING),
        (AccountDomain.CORPORATE_OPS, AccountDomain.CLEARING),
        (AccountDomain.NOSTRO, AccountDomain.CLEARING),
        (AccountDomain.CLEARING, AccountDomain.TREASURY_CORE),
    ),
    MoveType.PAYROLL_FUND: (
        (AccountDomain.TREASURY_CORE, AccountDomain.CLEARING),
        (AccountDomain.CLEARING, AccountDomain.PAYROLL),
    ),
    MoveType.PAYROLL_DISBURSE: ((AccountDomain.PAYROLL, AccountDomain.CLEARING),),
    MoveType.VAULT_FUND: (
        (AccountDomain.VAULT_LIQUIDITY, AccountDomain.CLEARING),
        (AccountDomain.CLEARING, AccountDomain.TREASURY_CORE),
    ),
}


class PaymentDomainPolicy:
    """Evaluates whether a proposed move is topologically legal and, if so,
    decomposes it into the clearing-routed legs to execute.

    The policy never moves money; it returns a Decision. Callers execute the
    returned legs through the existing ledger / settlement path (settle before
    post), so no-bypass and Treasury Core purity are guaranteed structurally.
    """

    def __init__(
        self,
        registry: AccountDomainRegistry,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._registry = registry
        self._emit = event_sink or (lambda _t, _p: None)

    def evaluate(
        self,
        *,
        source_account: str,
        destination_account: str,
        move_type: "MoveType | str",
        amount: "Decimal | str | int",
    ) -> Decision:
        mtype = MoveType.coerce(move_type)
        try:
            amt = Decimal(str(amount))
        except Exception as exc:  # noqa: BLE001
            raise PaymentDomainError(f"invalid amount: {amount!r}") from exc
        if amt <= 0:
            return self._block(mtype, f"amount must be positive, got {amt}")

        src = self._registry.get(source_account)
        dst = self._registry.get(destination_account)

        if src.currency != dst.currency:
            return self._block(
                mtype,
                f"currency mismatch {src.currency}->{dst.currency}; cross-currency needs the "
                f"cross-currency settlement planner, not a same-currency domain move",
            )

        # Ring-fence: a ring-fenced domain may only touch Clearing.
        for acct in (src, dst):
            other = dst if acct is src else src
            if (
                acct.domain in _RING_FENCED
                and other.domain is not AccountDomain.CLEARING
            ):
                return self._block(
                    mtype,
                    f"{acct.domain.value} is ring-fenced and may only move via CLEARING, "
                    f"not directly with {other.domain.value}",
                )

        # Treasury purity: a pure domain may only take part in funding/sweep moves
        # (PREFUND/SWEEP/PAYROLL_FUND/VAULT_FUND) and only against Clearing.
        funding_moves = {
            MoveType.PREFUND,
            MoveType.SWEEP,
            MoveType.PAYROLL_FUND,
            MoveType.VAULT_FUND,
        }
        for acct in (src, dst):
            other = dst if acct is src else src
            if acct.domain in _PURE_DOMAINS:
                if mtype not in funding_moves:
                    return self._block(
                        mtype,
                        f"{acct.domain.value} must stay pure: operational move {mtype.value} "
                        f"may not touch Treasury Core directly",
                    )
                if other.domain is not AccountDomain.CLEARING:
                    return self._block(
                        mtype,
                        f"{acct.domain.value} may only fund/sweep via CLEARING, "
                        f"not directly with {other.domain.value}",
                    )

        legal = _LEGAL_ENDPOINTS.get(mtype, ())
        if (src.domain, dst.domain) not in legal:
            return self._block(
                mtype,
                f"illegal endpoints for {mtype.value}: {src.domain.value}->{dst.domain.value}; "
                f"flow must traverse the Clearing Control domain",
            )

        decision = Decision(
            allowed=True,
            move_type=mtype,
            legs=(MoveLeg(src.kore_id, dst.kore_id, amt, sequence=0),),
        )
        _record_decision(
            scope=(
                f"payment-domain:{mtype.value}:"
                f"{src.kore_id}->{dst.kore_id}"
            ),
            decision="accept_for_purpose",
            rule_id="payment_domain_policy.evaluate",
            evidence_ref=(
                f"PaymentDomainPolicy:{mtype.value}:"
                f"{src.domain.value}->{dst.domain.value}"
            ),
            next_action="execute returned clearing-routed legs via ledger/settlement path",
        )
        self._emit(
            "payment.domain.move.allowed",
            {
                "moveType": mtype.value,
                "from": src.kore_id,
                "fromDomain": src.domain.value,
                "to": dst.kore_id,
                "toDomain": dst.domain.value,
                "currency": src.currency,
                "amount": str(amt),
            },
        )
        return decision

    def plan_end_of_day_sweep(self, currency: str) -> List[MoveLeg]:
        """Compute the end-of-day concentration legs: every sweepable operating
        account with a positive intent sweeps to Treasury Core via Clearing.

        Returns the ordered legs (operating -> clearing, then clearing -> core).
        Balances are supplied by the caller via ``sweepable`` accounts; this plans
        the routing only (the caller injects actual balances when executing).
        """
        currency = currency.upper()
        core = self._registry.treasury_core_for(currency)
        clearing = self._registry.clearing_for(currency)
        legs: List[MoveLeg] = []
        seq = 0
        for acct in self._registry.accounts():
            if acct.currency != currency:
                continue
            if acct.domain in (AccountDomain.TREASURY_CORE, AccountDomain.CLEARING):
                continue
            if acct.domain in _RING_FENCED:
                # Payroll never sweeps to the general concentration account.
                continue
            if not acct.sweepable:
                continue
            legs.append(
                MoveLeg(acct.kore_id, clearing.kore_id, Decimal("0"), sequence=seq)
            )
            seq += 1
        if legs:
            legs.append(
                MoveLeg(clearing.kore_id, core.kore_id, Decimal("0"), sequence=seq)
            )
        return legs

    def _block(self, move_type: MoveType, reason: str) -> Decision:
        _record_decision(
            scope=f"payment-domain:{move_type.value}:blocked",
            decision="fail_closed",
            rule_id="payment_domain_policy.evaluate",
            next_action="do not execute the proposed move; remediate policy breach",
        )
        self._emit(
            "payment.domain.move.blocked",
            {"moveType": move_type.value, "reason": reason},
        )
        return Decision(allowed=False, move_type=move_type, reason=reason)
