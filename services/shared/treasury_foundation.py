"""Treasury Foundation engine — KoreNet Top-50 (#5–#10).

A single, deterministic, fail-closed, offline-testable core that completes the
Treasury Foundation cluster on top of the existing segregated-domain topology
(``payment_domains``) and liquidity-risk limits (``liquidity_risk``).  It does
**not** move money — it decides funding legality, plans funding waterfalls,
manages reserve pools, preserves multi-entity governance + Treasury Core purity,
consolidates cash positions and produces the command-center snapshot.

Enhancements implemented here:

  * #5  Treasury Policy Decision Engine        -> :class:`TreasuryPolicyEngine`
  * #6  Treasury Reserve Management Service     -> :class:`ReserveManager`
  * #7  Treasury Funding Hierarchy Engine        -> :class:`FundingHierarchyEngine`
  * #8  Multi-Entity Treasury Framework          -> :class:`MultiEntityTreasury`
  * #9  Enterprise Cash Position Consolidation    -> :class:`CashPositionConsolidator`
  * #10 Treasury Command Center                    -> :class:`TreasuryCommandCenter`

The high-level :class:`TreasuryFoundationEngine` wires these together so the HTTP
surface (services/koretreasury-foundation) stays thin.

Mandatory architectural controls enforced structurally (not by convention):

    * Fail Closed                    — every illegal funding / reserve action RAISES.
    * Treasury Core Purity           — operational transactions never post to Treasury Core.
    * Payroll Ring-Fencing           — Payroll is a first-class isolated domain; never a
                                       funding SOURCE for non-payroll needs.
    * Governance Before Execution    — a funding proposal must pass every policy first.
    * Intraday Liquidity Awareness    — floors are honoured on every draw / reserve release.
    * Money is ``Decimal`` end to end — never float, never implicit rounding.

Pure standard library. No network I/O, no floats.
"""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

try:  # services/shared on sys.path (tests + runtime container)
    import koreid
    from liquidity_risk import ConcentrationLimitEngine, LimitDimension
    from payment_domains import AccountDomain
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]
    from .liquidity_risk import (  # type: ignore[no-redef]
        ConcentrationLimitEngine,
        LimitDimension,
    )
    from .payment_domains import AccountDomain  # type: ignore[no-redef]

# Canonical payment-truth controls (services/shared, optional import): policy
# verdicts and reserve-pool mutations are internal treasury outcomes recorded
# as InternalOutcomeDecisions; reporting surfaces carry
# canonicalEvidenceClass=None — internal positions are NEVER
# beneficiary_credit / end_to_end evidence.
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - package-style import fallback
    try:
        from . import truth_wiring as _tw  # type: ignore[no-redef]
    except ImportError:
        _tw = None

_DECISIONS = (
    _tw.DecisionRecorder(
        "treasury-foundation",
        log_path=os.environ.get("TREASURY_FOUNDATION_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:shared-treasury-foundation",
    )
    if _tw is not None
    else None
)

_TREASURY_TRUTH_NOTE = (
    "internal treasury policy/reserve outcome — not rail-settlement, "
    "destination-posting, or beneficiary-credit evidence"
)


def _record_decision(
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str = "",
    next_action: str = "",
) -> None:
    """Audit-only decision record; never blocks the treasury operation."""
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
    except Exception:  # noqa: BLE001 - audit must not break the engine
        pass

__all__ = [
    "TreasuryError",
    "PolicyViolation",
    "FundingError",
    "ReserveError",
    "EntityError",
    "LimitType",
    "TreasuryPolicy",
    "PolicyEvaluation",
    "TreasuryPolicyEngine",
    "ReservePool",
    "ReserveManager",
    "FundingSource",
    "FundingLeg",
    "FundingPlan",
    "FundingHierarchyEngine",
    "LegalEntity",
    "EntityAccount",
    "MultiEntityTreasury",
    "CashPositionConsolidator",
    "TreasuryCommandCenter",
    "TreasuryFoundationEngine",
]


# --------------------------------------------------------------------------- errors
class TreasuryError(Exception):
    """Base fail-closed treasury-foundation error."""


class PolicyViolation(TreasuryError):
    """Raised when a proposal is denied by the treasury policy engine."""


class FundingError(TreasuryError):
    """Raised on a funding-hierarchy rule violation."""


class ReserveError(TreasuryError):
    """Raised on a reserve-management rule violation."""


class EntityError(TreasuryError):
    """Raised on a multi-entity governance violation."""


# --------------------------------------------------------------------------- helpers
def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _money(
    value: Any, *, field_name: str = "amount", allow_negative: bool = False
) -> Decimal:
    try:
        amount = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:  # noqa: BLE001
        raise TreasuryError(f"{field_name} is not a valid decimal: {value!r}") from exc
    if amount != amount:  # NaN guard
        raise TreasuryError(f"{field_name} must not be NaN")
    if amount < 0 and not allow_negative:
        raise TreasuryError(f"{field_name} must not be negative: {amount}")
    return amount


def _currency(value: Any) -> str:
    cur = str(value).upper()
    if len(cur) != 3 or not cur.isalpha():
        raise TreasuryError(f"currency must be a 3-letter ISO code: {value!r}")
    return cur


# The operational domains that must never be funded FROM (Treasury Core purity /
# payroll ring-fencing) or posted TO as an operational transaction sink.
_PURE_CORE = AccountDomain.TREASURY_CORE
_RING_FENCED = AccountDomain.PAYROLL


# ---------------------------------------------------------- #5 policy decision engine
class LimitType(str, Enum):
    """The policy-as-code limit categories (#5)."""

    FUNDING = "FUNDING"  # max single funding amount
    COUNTERPARTY = "COUNTERPARTY"  # max exposure per counterparty
    CORRIDOR = "CORRIDOR"  # max exposure per corridor
    LIQUIDITY_FLOOR = "LIQUIDITY_FLOOR"  # min balance that must remain
    CONCENTRATION = "CONCENTRATION"  # max share held by one key

    @classmethod
    def coerce(cls, value: "LimitType | str") -> "LimitType":
        if isinstance(value, LimitType):
            return value
        try:
            return cls(str(value).upper())
        except ValueError as exc:  # noqa: BLE001
            raise TreasuryError(f"unknown limit type: {value!r}") from exc


@dataclass(frozen=True)
class TreasuryPolicy:
    """A single policy-as-code control."""

    limit_type: LimitType
    scope: str  # e.g. counterparty id, corridor "ZA-US", currency, or "*"
    currency: str
    threshold: Decimal

    def as_dict(self) -> Dict[str, Any]:
        return {
            "limit_type": self.limit_type.value,
            "scope": self.scope,
            "currency": self.currency,
            "threshold": str(self.threshold),
        }


@dataclass(frozen=True)
class PolicyEvaluation:
    """Result of evaluating a proposal against the policy set (#5)."""

    allowed: bool
    violations: Tuple[str, ...]
    evaluated: Tuple[str, ...]
    anchor: str

    def require(self) -> "PolicyEvaluation":
        if not self.allowed:
            raise PolicyViolation("; ".join(self.violations) or "policy denied")
        return self

    def as_dict(self) -> Dict[str, Any]:
        return {
            "allowed": self.allowed,
            "violations": list(self.violations),
            "evaluated": list(self.evaluated),
            "anchor": self.anchor,
            "canonicalEvidenceClass": None,
            "truthNote": _TREASURY_TRUTH_NOTE,
        }


class TreasuryPolicyEngine:
    """Policy-as-code controls for funding, counterparty, corridor, floors,
    concentration (#5).

    All policies fail closed: a proposal is allowed only when it violates none of
    the configured policies.  Concentration is delegated to the existing
    ``liquidity_risk.ConcentrationLimitEngine`` so there is one concentration core.
    """

    def __init__(
        self,
        *,
        concentration_engine: Optional[ConcentrationLimitEngine] = None,
    ) -> None:
        self._policies: Dict[Tuple[str, str, str], TreasuryPolicy] = {}
        self._concentration = concentration_engine or ConcentrationLimitEngine()

    def set_policy(
        self,
        limit_type: "LimitType | str",
        scope: str,
        currency: str,
        threshold: Any,
    ) -> TreasuryPolicy:
        lt = LimitType.coerce(limit_type)
        cur = _currency(currency)
        amt = _money(threshold, field_name="threshold")
        policy = TreasuryPolicy(limit_type=lt, scope=scope, currency=cur, threshold=amt)
        self._policies[(lt.value, scope, cur)] = policy
        if lt is LimitType.CONCENTRATION:
            # Mirror into the shared concentration engine (currency dimension).
            self._concentration.set_limit(LimitDimension.CURRENCY, scope, cur, amt)
        return policy

    def policies(self) -> List[TreasuryPolicy]:
        return sorted(
            self._policies.values(),
            key=lambda p: (p.limit_type.value, p.scope, p.currency),
        )

    def _threshold(self, lt: LimitType, scope: str, currency: str) -> Optional[Decimal]:
        exact = self._policies.get((lt.value, scope, currency))
        if exact is not None:
            return exact.threshold
        wildcard = self._policies.get((lt.value, "*", currency))
        return wildcard.threshold if wildcard is not None else None

    def evaluate(self, proposal: Mapping[str, Any]) -> PolicyEvaluation:
        """Evaluate a funding proposal against every applicable policy.

        Proposal keys: ``amount``, ``currency`` (required); optional ``counterparty``,
        ``corridor``, ``resulting_balance`` (for floor checks), ``concentration``
        (mapping key -> exposure for the concentration dimension).
        """
        currency = _currency(proposal.get("currency", ""))
        amount = _money(proposal.get("amount", "0"))
        violations: List[str] = []
        evaluated: List[str] = []

        # FUNDING: max single funding amount (scope "*" or per-purpose scope).
        purpose = str(proposal.get("purpose", "*"))
        for scope in (purpose, "*"):
            cap = self._threshold(LimitType.FUNDING, scope, currency)
            if cap is not None:
                evaluated.append(f"FUNDING:{scope}")
                if amount > cap:
                    violations.append(
                        f"funding amount {amount} exceeds limit {cap} ({currency})"
                    )
                break

        # COUNTERPARTY.
        cp = proposal.get("counterparty")
        if cp:
            cap = self._threshold(LimitType.COUNTERPARTY, str(cp), currency)
            if cap is not None:
                evaluated.append(f"COUNTERPARTY:{cp}")
                exposure = _money(
                    proposal.get("counterparty_exposure", amount),
                    field_name="counterparty_exposure",
                )
                if exposure > cap:
                    violations.append(
                        f"counterparty {cp} exposure {exposure} exceeds {cap}"
                    )

        # CORRIDOR.
        corridor = proposal.get("corridor")
        if corridor:
            cap = self._threshold(LimitType.CORRIDOR, str(corridor), currency)
            if cap is not None:
                evaluated.append(f"CORRIDOR:{corridor}")
                exposure = _money(
                    proposal.get("corridor_exposure", amount),
                    field_name="corridor_exposure",
                )
                if exposure > cap:
                    violations.append(
                        f"corridor {corridor} exposure {exposure} exceeds {cap}"
                    )

        # LIQUIDITY_FLOOR: resulting balance must not drop below the floor.
        if "resulting_balance" in proposal:
            floor_scope = str(proposal.get("floor_scope", "*"))
            floor = self._threshold(LimitType.LIQUIDITY_FLOOR, floor_scope, currency)
            if floor is not None:
                evaluated.append(f"LIQUIDITY_FLOOR:{floor_scope}")
                resulting = _money(
                    proposal["resulting_balance"], field_name="resulting_balance"
                )
                if resulting < floor:
                    violations.append(
                        f"resulting balance {resulting} below liquidity floor {floor}"
                    )

        # CONCENTRATION (delegated to shared engine).
        concentration = proposal.get("concentration")
        if concentration:
            evaluated.append("CONCENTRATION")
            breaches = self._concentration.evaluate(
                LimitDimension.CURRENCY, currency, concentration
            )
            for b in breaches:
                violations.append(
                    f"concentration on {b.key} {b.exposure} exceeds {b.limit}"
                )

        anchor = koreid.mint(
            "TPOL",
            "TREAS",
            {
                "currency": currency,
                "amount": str(amount),
                "violations": violations,
                "evaluated": evaluated,
            },
        )
        result = PolicyEvaluation(
            allowed=not violations,
            violations=tuple(violations),
            evaluated=tuple(evaluated),
            anchor=anchor,
        )
        _record_decision(
            scope=f"treasury-policy:{currency}",
            decision="accept_for_purpose" if result.allowed else "fail_closed",
            rule_id="treasury_policy_engine.evaluate",
            evidence_ref=anchor if result.allowed else "",
            next_action=(
                "proceed with funding proposal within policy limits"
                if result.allowed
                else "block proposal; remediate policy violations"
            ),
        )
        return result


# --------------------------------------------------------- #6 reserve management
@dataclass
class ReservePool:
    """A reserve pool scoped by currency + (corridor / entity / rail)."""

    pool_id: str
    currency: str
    scope_type: str  # CORRIDOR / ENTITY / RAIL / GLOBAL
    scope_key: str
    target: Decimal
    floor: Decimal
    balance: Decimal = Decimal(0)

    @property
    def available_above_floor(self) -> Decimal:
        avail = self.balance - self.floor
        return avail if avail > 0 else Decimal(0)

    @property
    def shortfall_to_target(self) -> Decimal:
        gap = self.target - self.balance
        return gap if gap > 0 else Decimal(0)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "pool_id": self.pool_id,
            "currency": self.currency,
            "scope_type": self.scope_type,
            "scope_key": self.scope_key,
            "target": str(self.target),
            "floor": str(self.floor),
            "balance": str(self.balance),
            "available_above_floor": str(self.available_above_floor),
            "shortfall_to_target": str(self.shortfall_to_target),
            "below_floor": self.balance < self.floor,
            "canonicalEvidenceClass": None,
            "truthNote": _TREASURY_TRUTH_NOTE,
        }


_SCOPE_TYPES = ("CORRIDOR", "ENTITY", "RAIL", "GLOBAL")


class ReserveManager:
    """Reserve pools by currency / corridor / entity / rail (#6).

    Allocations add to a pool; releases fail closed if they would drop the pool
    below its configured floor (INTRADAY_LIQUIDITY_AWARENESS).
    """

    def __init__(self) -> None:
        self._pools: Dict[str, ReservePool] = {}
        self._lock = threading.RLock()

    def define_pool(
        self,
        pool_id: str,
        *,
        currency: str,
        scope_type: str,
        scope_key: str,
        target: Any,
        floor: Any = "0",
        opening_balance: Any = "0",
    ) -> ReservePool:
        st = str(scope_type).upper()
        if st not in _SCOPE_TYPES:
            raise ReserveError(
                f"scope_type must be one of {_SCOPE_TYPES}, got {scope_type!r}"
            )
        tgt = _money(target, field_name="target")
        flr = _money(floor, field_name="floor")
        if flr > tgt:
            raise ReserveError("floor may not exceed target")
        with self._lock:
            if pool_id in self._pools:
                raise ReserveError(f"reserve pool already exists: {pool_id}")
            pool = ReservePool(
                pool_id=pool_id,
                currency=_currency(currency),
                scope_type=st,
                scope_key=str(scope_key),
                target=tgt,
                floor=flr,
                balance=_money(opening_balance, field_name="opening_balance"),
            )
            self._pools[pool_id] = pool
            return pool

    def get(self, pool_id: str) -> ReservePool:
        try:
            return self._pools[pool_id]
        except KeyError as exc:  # noqa: BLE001
            raise ReserveError(f"unknown reserve pool: {pool_id}") from exc

    def allocate(self, pool_id: str, amount: Any) -> ReservePool:
        amt = _money(amount)
        if amt <= 0:
            raise ReserveError("allocation must be positive")
        with self._lock:
            pool = self.get(pool_id)
            pool.balance += amt
            _record_decision(
                scope=f"reserve-pool:{pool_id}",
                decision="accept_for_purpose",
                rule_id="reserve_manager.allocate",
                evidence_ref=pool_id,
                next_action="reserve allocation recorded; funds remain internal",
            )
            return pool

    def release(self, pool_id: str, amount: Any) -> ReservePool:
        amt = _money(amount)
        if amt <= 0:
            raise ReserveError("release must be positive")
        with self._lock:
            pool = self.get(pool_id)
            if pool.balance - amt < pool.floor:
                raise ReserveError(
                    f"release of {amt} would drop pool {pool_id} below floor "
                    f"{pool.floor} (balance {pool.balance})"
                )
            pool.balance -= amt
            _record_decision(
                scope=f"reserve-pool:{pool_id}",
                decision="accept_for_purpose",
                rule_id="reserve_manager.release",
                evidence_ref=pool_id,
                next_action="reserve release recorded; funds remain internal",
            )
            return pool

    def pools(self) -> List[ReservePool]:
        return sorted(self._pools.values(), key=lambda p: p.pool_id)

    def shortfalls(self) -> List[Dict[str, Any]]:
        return [
            p.as_dict()
            for p in self.pools()
            if p.shortfall_to_target > 0 or p.balance < p.floor
        ]


# --------------------------------------------------- #7 funding hierarchy engine
@dataclass(frozen=True)
class FundingSource:
    """One tier of the funding waterfall."""

    domain: AccountDomain
    account_id: str
    available: Decimal
    floor: Decimal  # amount that must remain after drawing

    @property
    def drawable(self) -> Decimal:
        d = self.available - self.floor
        return d if d > 0 else Decimal(0)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "domain": self.domain.value,
            "account_id": self.account_id,
            "available": str(self.available),
            "floor": str(self.floor),
            "drawable": str(self.drawable),
        }


@dataclass(frozen=True)
class FundingLeg:
    domain: AccountDomain
    account_id: str
    amount: Decimal

    def as_dict(self) -> Dict[str, Any]:
        return {
            "domain": self.domain.value,
            "account_id": self.account_id,
            "amount": str(self.amount),
        }


@dataclass(frozen=True)
class FundingPlan:
    id: str
    need: Decimal
    funded: Decimal
    shortfall: Decimal
    fully_funded: bool
    legs: Tuple[FundingLeg, ...]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "need": str(self.need),
            "funded": str(self.funded),
            "shortfall": str(self.shortfall),
            "fully_funded": self.fully_funded,
            "legs": [leg.as_dict() for leg in self.legs],
            "canonicalEvidenceClass": None,
            "truthNote": _TREASURY_TRUTH_NOTE,
        }


class FundingHierarchyEngine:
    """Configurable funding waterfall between treasury domains (#7).

    Draws a funding need from ordered sources honouring each source's floor.  The
    default order is Treasury Core -> Clearing -> Settlement -> Corporate Ops.
    Payroll is ring-fenced: it can never be a funding SOURCE for a non-payroll need.
    Fail-closed: a partial plan is only returned when ``allow_partial`` is set.
    """

    _DEFAULT_ORDER = (
        AccountDomain.TREASURY_CORE,
        AccountDomain.CLEARING,
        AccountDomain.SETTLEMENT_OUT,
        AccountDomain.CORPORATE_OPS,
        AccountDomain.VAULT_LIQUIDITY,
        AccountDomain.NOSTRO,
    )

    def __init__(
        self,
        *,
        order: Optional[Sequence["AccountDomain | str"]] = None,
    ) -> None:
        self._order = (
            tuple(AccountDomain.coerce(d) for d in order)
            if order is not None
            else self._DEFAULT_ORDER
        )
        if _RING_FENCED in self._order:
            raise FundingError(
                "Payroll is ring-fenced and cannot be a funding source in the waterfall"
            )

    @property
    def order(self) -> Tuple[AccountDomain, ...]:
        return self._order

    def plan(
        self,
        need: Any,
        sources: Sequence[FundingSource],
        *,
        allow_partial: bool = False,
    ) -> FundingPlan:
        required = _money(need, field_name="need")
        if required <= 0:
            raise FundingError("funding need must be positive")
        for s in sources:
            if s.domain is _RING_FENCED:
                raise FundingError(
                    f"Payroll source {s.account_id} is ring-fenced; cannot fund from it"
                )
        # Index sources by domain, preserving multiple accounts per domain.
        by_domain: Dict[AccountDomain, List[FundingSource]] = {}
        for s in sources:
            by_domain.setdefault(s.domain, []).append(s)

        remaining = required
        legs: List[FundingLeg] = []
        for domain in self._order:
            for src in sorted(by_domain.get(domain, []), key=lambda x: x.account_id):
                if remaining <= 0:
                    break
                draw = min(src.drawable, remaining)
                if draw > 0:
                    legs.append(
                        FundingLeg(
                            domain=domain, account_id=src.account_id, amount=draw
                        )
                    )
                    remaining -= draw
            if remaining <= 0:
                break

        funded = required - remaining
        fully = remaining <= 0
        if not fully and not allow_partial:
            raise FundingError(
                f"insufficient drawable liquidity to fund {required}: "
                f"only {funded} available (shortfall {remaining})"
            )
        plan_id = koreid.mint(
            "FUND",
            "TREAS",
            {
                "need": str(required),
                "funded": str(funded),
                "legs": [leg.as_dict() for leg in legs],
            },
        )
        return FundingPlan(
            id=plan_id,
            need=required,
            funded=funded,
            shortfall=remaining if remaining > 0 else Decimal(0),
            fully_funded=fully,
            legs=tuple(legs),
        )


# ------------------------------------------------------- #8 multi-entity framework
@dataclass(frozen=True)
class LegalEntity:
    entity_id: str
    name: str
    jurisdiction: str
    governance_tier: str  # STANDARD / ENHANCED / SOVEREIGN

    def as_dict(self) -> Dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "name": self.name,
            "jurisdiction": self.jurisdiction,
            "governance_tier": self.governance_tier,
        }


@dataclass
class EntityAccount:
    kore_id: str
    entity_id: str
    domain: AccountDomain
    currency: str
    balance: Decimal = Decimal(0)
    corridor: Optional[str] = None
    rail: Optional[str] = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "kore_id": self.kore_id,
            "entity_id": self.entity_id,
            "domain": self.domain.value,
            "currency": self.currency,
            "balance": str(self.balance),
            "corridor": self.corridor,
            "rail": self.rail,
        }


_GOVERNANCE_TIERS = ("STANDARD", "ENHANCED", "SOVEREIGN")


class MultiEntityTreasury:
    """Treasury operations across multiple legal entities (#8).

    Preserves per-entity liquidity visibility and governance while enforcing
    Treasury Core purity (one Treasury Core account per entity+currency) and
    payroll ring-fencing (payroll accounts are tagged and never swept/funded into
    operational flows).  Fail-closed on any governance violation.
    """

    def __init__(self) -> None:
        self._entities: Dict[str, LegalEntity] = {}
        self._accounts: Dict[str, EntityAccount] = {}
        self._lock = threading.RLock()

    def register_entity(
        self,
        entity_id: str,
        *,
        name: str,
        jurisdiction: str,
        governance_tier: str = "STANDARD",
    ) -> LegalEntity:
        tier = str(governance_tier).upper()
        if tier not in _GOVERNANCE_TIERS:
            raise EntityError(f"governance_tier must be one of {_GOVERNANCE_TIERS}")
        if not name or not jurisdiction:
            raise EntityError("entity name and jurisdiction are required")
        with self._lock:
            if entity_id in self._entities:
                raise EntityError(f"entity already registered: {entity_id}")
            entity = LegalEntity(
                entity_id=entity_id,
                name=name,
                jurisdiction=jurisdiction,
                governance_tier=tier,
            )
            self._entities[entity_id] = entity
            return entity

    def get_entity(self, entity_id: str) -> LegalEntity:
        try:
            return self._entities[entity_id]
        except KeyError as exc:  # noqa: BLE001
            raise EntityError(f"unknown entity: {entity_id}") from exc

    def register_account(
        self,
        kore_id: str,
        *,
        entity_id: str,
        domain: "AccountDomain | str",
        currency: str,
        opening_balance: Any = "0",
        corridor: Optional[str] = None,
        rail: Optional[str] = None,
    ) -> EntityAccount:
        if not koreid.is_valid(kore_id):
            raise EntityError(
                f"account has invalid KoreID (NO_FIELD_WITHOUT_KOREID_REJECT): {kore_id!r}"
            )
        dom = AccountDomain.coerce(domain)
        cur = _currency(currency)
        with self._lock:
            self.get_entity(entity_id)  # fail-closed if entity unknown
            if kore_id in self._accounts:
                raise EntityError(f"account already registered: {kore_id}")
            # Treasury Core purity: one core account per entity+currency.
            if dom is _PURE_CORE:
                for a in self._accounts.values():
                    if (
                        a.entity_id == entity_id
                        and a.domain is _PURE_CORE
                        and a.currency == cur
                    ):
                        raise EntityError(
                            f"entity {entity_id} already has a Treasury Core account "
                            f"for {cur} ({a.kore_id}); one concentration account per "
                            "entity+currency"
                        )
            acct = EntityAccount(
                kore_id=kore_id,
                entity_id=entity_id,
                domain=dom,
                currency=cur,
                balance=_money(opening_balance, field_name="opening_balance"),
                corridor=corridor,
                rail=rail,
            )
            self._accounts[kore_id] = acct
            return acct

    def set_balance(self, kore_id: str, balance: Any) -> EntityAccount:
        with self._lock:
            acct = self._accounts.get(kore_id)
            if acct is None:
                raise EntityError(f"unknown account: {kore_id}")
            acct.balance = _money(balance, field_name="balance")
            return acct

    def get_account(self, kore_id: str) -> EntityAccount:
        acct = self._accounts.get(kore_id)
        if acct is None:
            raise EntityError(f"unknown account: {kore_id}")
        return acct

    def entities(self) -> List[LegalEntity]:
        return sorted(self._entities.values(), key=lambda e: e.entity_id)

    def accounts(self, *, entity_id: Optional[str] = None) -> List[EntityAccount]:
        vals = [
            a
            for a in self._accounts.values()
            if entity_id is None or a.entity_id == entity_id
        ]
        return sorted(vals, key=lambda a: a.kore_id)

    def funding_sources(
        self, *, currency: str, entity_id: Optional[str] = None
    ) -> List[FundingSource]:
        """Build funding sources from non-ring-fenced accounts (Treasury Core
        keeps a zero floor here; callers may override with explicit floors)."""
        cur = _currency(currency)
        out: List[FundingSource] = []
        for a in self.accounts(entity_id=entity_id):
            if a.currency != cur or a.domain is _RING_FENCED:
                continue
            out.append(
                FundingSource(
                    domain=a.domain,
                    account_id=a.kore_id,
                    available=a.balance,
                    floor=Decimal(0),
                )
            )
        return out


# ------------------------------------------------- #9 cash position consolidation
class CashPositionConsolidator:
    """Consolidated cash-position visibility across accounts + entities (#9)."""

    def consolidate(self, treasury: MultiEntityTreasury) -> Dict[str, Any]:
        accounts = treasury.accounts()
        by_currency: Dict[str, Decimal] = {}
        by_entity: Dict[str, Dict[str, Decimal]] = {}
        by_domain: Dict[str, Dict[str, Decimal]] = {}
        for a in accounts:
            by_currency[a.currency] = (
                by_currency.get(a.currency, Decimal(0)) + a.balance
            )
            ent = by_entity.setdefault(a.entity_id, {})
            ent[a.currency] = ent.get(a.currency, Decimal(0)) + a.balance
            dom = by_domain.setdefault(a.domain.value, {})
            dom[a.currency] = dom.get(a.currency, Decimal(0)) + a.balance

        # Treasury Core share per currency (concentration visibility).
        core = by_domain.get(_PURE_CORE.value, {})
        core_share: Dict[str, str] = {}
        for cur, total in by_currency.items():
            if total > 0:
                share = (core.get(cur, Decimal(0)) / total).quantize(Decimal("0.0001"))
                core_share[cur] = str(share)

        snapshot = {
            "account_count": len(accounts),
            "entity_count": len(treasury.entities()),
            "by_currency": {k: str(v) for k, v in sorted(by_currency.items())},
            "by_entity": {
                e: {c: str(v) for c, v in sorted(cur.items())}
                for e, cur in sorted(by_entity.items())
            },
            "by_domain": {
                d: {c: str(v) for c, v in sorted(cur.items())}
                for d, cur in sorted(by_domain.items())
            },
            "treasury_core_share": core_share,
        }
        snapshot["anchor"] = koreid.mint("CASH", "TREAS", snapshot)
        return snapshot


# ------------------------------------------------------------- #10 command center
class TreasuryCommandCenter:
    """Centralized operational dashboard snapshot for treasury (#10).

    Aggregates the consolidated cash position, reserve status, funding-waterfall
    configuration and active policy set into one deterministic, anchored snapshot.
    """

    def __init__(
        self,
        *,
        treasury: MultiEntityTreasury,
        reserves: ReserveManager,
        policy: TreasuryPolicyEngine,
        funding: FundingHierarchyEngine,
        consolidator: Optional[CashPositionConsolidator] = None,
        clock: Callable[[], datetime] = _utcnow,
    ) -> None:
        self._treasury = treasury
        self._reserves = reserves
        self._policy = policy
        self._funding = funding
        self._consolidator = consolidator or CashPositionConsolidator()
        self._clock = clock

    def snapshot(self) -> Dict[str, Any]:
        cash = self._consolidator.consolidate(self._treasury)
        pools = [p.as_dict() for p in self._reserves.pools()]
        shortfalls = self._reserves.shortfalls()
        generated_at = self._clock()
        snap = {
            "generated_at": generated_at.isoformat(),
            "cash_position": cash,
            "reserves": {
                "pool_count": len(pools),
                "pools": pools,
                "shortfall_count": len(shortfalls),
                "shortfalls": shortfalls,
            },
            "funding_hierarchy": {
                "order": [d.value for d in self._funding.order],
                "payroll_ring_fenced": True,
            },
            "policies": {
                "count": len(self._policy.policies()),
                "policies": [p.as_dict() for p in self._policy.policies()],
            },
            "entities": [e.as_dict() for e in self._treasury.entities()],
        }
        snap["anchor"] = koreid.mint(
            "TCC",
            "TREAS",
            {
                "at": generated_at.isoformat(),
                "cash_anchor": cash["anchor"],
                "pool_count": len(pools),
                "policy_count": len(self._policy.policies()),
            },
        )
        return snap


# ================================================================= facade engine
class TreasuryFoundationEngine:
    """High-level façade wiring the Treasury Foundation components together."""

    def __init__(self, *, clock: Callable[[], datetime] = _utcnow) -> None:
        self.policy = TreasuryPolicyEngine()
        self.reserves = ReserveManager()
        self.funding = FundingHierarchyEngine()
        self.entities = MultiEntityTreasury()
        self.consolidator = CashPositionConsolidator()
        self.command_center = TreasuryCommandCenter(
            treasury=self.entities,
            reserves=self.reserves,
            policy=self.policy,
            funding=self.funding,
            consolidator=self.consolidator,
            clock=clock,
        )

    def plan_entity_funding(
        self,
        need: Any,
        *,
        currency: str,
        entity_id: Optional[str] = None,
        allow_partial: bool = False,
    ) -> FundingPlan:
        """Build a funding plan from an entity's own non-ring-fenced accounts (#7+#8)."""
        sources = self.entities.funding_sources(currency=currency, entity_id=entity_id)
        return self.funding.plan(need, sources, allow_partial=allow_partial)
