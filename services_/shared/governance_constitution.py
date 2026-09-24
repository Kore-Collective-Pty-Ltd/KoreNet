"""Sovereign governance & constitution primitive for KoreNet (Genesis Block 07).

Implements Tier-0 (Constitutional Layer) enhancements E001-E004 plus the
human-oversight escalation contract (E016) as a single, pure-stdlib,
deterministic, fail-closed module:

  * ``Constitution``      -- immutable, hash-chained articles rooted at GENESIS-07,
                             with a supply/emission monetary charter (E001).
  * ``ConstitutionKernel``-- runtime invariant enforcement, deny-by-default,
                             fail-closed (E002).
  * ``AmendmentRegistry`` -- timelocked propose -> ratify with N-of-M multisig
                             and a human-oversight quorum (E003/E004/E014/E016).

Doctrine alignment:
  NO_KOREID_NO_DATA, NO_SIGNATURE_NO_TRUST, NO_CHAIN_LINK_NO_VALID_STATE,
  NO_SILENT_FAILURES. Every state transition mints a canonical KoreID and can be
  anchored to KoreChain via an injected sink; nothing is hardcoded, no secrets.

Pure standard library only (hashlib/json/dataclasses/datetime). Deterministic and
offline-testable, matching services/shared/koreid.py and korechain.py.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "ConstitutionError",
    "InvariantViolation",
    "MonetaryCharter",
    "Article",
    "Constitution",
    "Invariant",
    "ConstitutionKernel",
    "Amendment",
    "AmendmentRegistry",
]

_CONST_TYPE = "CONST"
_AMEND_TYPE = "AMND"
_DOMAIN = "GOV"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _canon(payload: Any) -> str:
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    )


class ConstitutionError(Exception):
    """Raised on any constitutional-rule violation. Fail-closed by construction."""


class InvariantViolation(ConstitutionError):
    """Raised when a runtime action violates a registered constitutional invariant."""

    def __init__(self, invariant_id: str, message: str) -> None:
        super().__init__(f"[{invariant_id}] {message}")
        self.invariant_id = invariant_id


# ---------------------------------------------------------------------------
# E001 - Genesis Constitution & Day-Zero Anchor
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MonetaryCharter:
    """The monetary charter fixed at genesis (E001 / E024 supply caps).

    ``max_supply`` is the hard emission cap (units, integer minor-units to keep
    exact-decimal discipline). ``seigniorage_bps`` is the fraction of newly-minted
    value (in basis points) routed to the treasury/commons.
    """

    unit: str
    max_supply: int
    seigniorage_bps: int = 0

    def __post_init__(self) -> None:
        if not self.unit or not self.unit.isupper():
            raise ConstitutionError("charter unit must be a non-empty UPPER token")
        if self.max_supply <= 0:
            raise ConstitutionError("charter max_supply must be positive")
        if not (0 <= self.seigniorage_bps <= 10_000):
            raise ConstitutionError("seigniorage_bps must be within [0, 10000]")

    def as_dict(self) -> Dict[str, Any]:
        return {
            "unit": self.unit,
            "max_supply": self.max_supply,
            "seigniorage_bps": self.seigniorage_bps,
        }


@dataclass(frozen=True)
class Article:
    """A single constitutional article (an enforceable clause)."""

    number: int
    title: str
    text: str

    def as_dict(self) -> Dict[str, Any]:
        return {"number": self.number, "title": self.title, "text": self.text}


@dataclass(frozen=True)
class Constitution:
    """An immutable, versioned, KoreID-anchored constitution.

    The ``kore_id`` deterministically commits to (version, articles, charter,
    ratifiers, parent) so any party can independently re-derive and verify it
    (NO_CHAIN_LINK_NO_VALID_STATE).
    """

    version: int
    articles: Sequence[Article]
    charter: MonetaryCharter
    ratified_by: Sequence[str]
    parent: str
    kore_id: str
    anchored_at: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "articles": [a.as_dict() for a in self.articles],
            "charter": self.charter.as_dict(),
            "ratified_by": list(self.ratified_by),
            "parent": self.parent,
            "kore_id": self.kore_id,
            "anchored_at": self.anchored_at,
        }

    @staticmethod
    def _payload(
        version: int,
        articles: Sequence[Article],
        charter: MonetaryCharter,
        ratified_by: Sequence[str],
        parent: str,
    ) -> Dict[str, Any]:
        return {
            "version": version,
            "articles": [a.as_dict() for a in articles],
            "charter": charter.as_dict(),
            "ratified_by": sorted(ratified_by),
            "parent": parent,
        }

    def verify(self) -> bool:
        """Re-derive the KoreID from content and confirm it matches (integrity)."""
        expected = koreid.mint(
            _CONST_TYPE,
            _DOMAIN,
            self._payload(
                self.version, self.articles, self.charter, self.ratified_by, self.parent
            ),
            parent=self.parent,
            when=datetime.fromisoformat(self.anchored_at),
        )
        return expected == self.kore_id


def _mint_constitution(
    version: int,
    articles: Sequence[Article],
    charter: MonetaryCharter,
    ratified_by: Sequence[str],
    parent: str,
    *,
    when: Optional[datetime] = None,
) -> Constitution:
    if version < 1:
        raise ConstitutionError("constitution version must be >= 1")
    if not articles:
        raise ConstitutionError("constitution must have at least one article")
    numbers = [a.number for a in articles]
    if len(set(numbers)) != len(numbers):
        raise ConstitutionError("duplicate article numbers")
    if not ratified_by:
        raise ConstitutionError("constitution requires at least one ratifier")
    for signer in ratified_by:
        koreid.validate(signer)  # NO_KOREID_NO_DATA (fail-closed)
    when = (when or _utcnow()).astimezone(timezone.utc)
    kid = koreid.mint(
        _CONST_TYPE,
        _DOMAIN,
        Constitution._payload(version, articles, charter, ratified_by, parent),
        parent=parent,
        when=when,
    )
    return Constitution(
        version=version,
        articles=tuple(articles),
        charter=charter,
        ratified_by=tuple(ratified_by),
        parent=parent,
        kore_id=kid,
        anchored_at=when.isoformat(),
    )


# ---------------------------------------------------------------------------
# E002 - Constitutional Controls Enforcement Kernel
# ---------------------------------------------------------------------------

# An invariant predicate receives the action mapping and returns True if the
# action is permitted. Anything else (False / raise) denies the action.
InvariantPredicate = Callable[[Mapping[str, Any]], bool]


@dataclass(frozen=True)
class Invariant:
    """A single, named, fail-closed constitutional invariant."""

    id: str
    description: str
    predicate: InvariantPredicate
    severity: str = "CRITICAL"


class ConstitutionKernel:
    """Deny-by-default enforcement kernel evaluated on every write path (E002).

    ``report_only`` mirrors the QUEST_ENFORCE staged rollout: when True, violations
    are recorded but not raised (report-only), so a new invariant can be observed
    before it is enforced. When False (the default), any violation raises
    ``InvariantViolation`` -- fail-closed, honouring NO_SILENT_FAILURES.
    """

    def __init__(
        self,
        constitution: Constitution,
        *,
        report_only: bool = False,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        if not constitution.verify():
            raise ConstitutionError("constitution failed integrity verification")
        self._constitution = constitution
        self._report_only = report_only
        self._sink = event_sink
        self._invariants: Dict[str, Invariant] = {}
        self._violations: List[Dict[str, Any]] = []
        self._register_charter_invariants()

    @property
    def constitution(self) -> Constitution:
        return self._constitution

    @property
    def violations(self) -> List[Dict[str, Any]]:
        return list(self._violations)

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def _register_charter_invariants(self) -> None:
        charter = self._constitution.charter

        def _supply_cap(action: Mapping[str, Any]) -> bool:
            # Any 'mint' action must keep total supply within the genesis cap.
            if action.get("op") != "mint":
                return True
            new_total = action.get("resulting_supply")
            if new_total is None:
                return False  # cannot prove -> deny (fail-closed)
            return int(new_total) <= charter.max_supply

        def _unit_charter(action: Mapping[str, Any]) -> bool:
            if action.get("op") not in ("mint", "burn"):
                return True
            return action.get("unit") == charter.unit

        self.register(
            Invariant(
                "CHARTER_SUPPLY_CAP",
                "Total supply may never exceed the genesis monetary cap.",
                _supply_cap,
            )
        )
        self.register(
            Invariant(
                "CHARTER_UNIT",
                "Mint/burn must reference the chartered monetary unit.",
                _unit_charter,
            )
        )

    def register(self, invariant: Invariant) -> None:
        if invariant.id in self._invariants:
            raise ConstitutionError(f"invariant already registered: {invariant.id}")
        self._invariants[invariant.id] = invariant

    def check(self, action: Mapping[str, Any]) -> bool:
        """Evaluate ``action`` against every invariant.

        Returns True if permitted. Raises ``InvariantViolation`` on the first
        breach unless ``report_only`` is set, in which case it records and returns
        False.
        """
        if not isinstance(action, Mapping):
            raise ConstitutionError("action must be a mapping")
        ok = True
        for inv in self._invariants.values():
            try:
                permitted = bool(inv.predicate(action))
            except Exception as exc:  # a raising predicate denies (fail-closed)
                permitted = False
                detail = f"predicate error: {exc}"
            else:
                detail = "" if permitted else "invariant predicate returned False"
            if not permitted:
                ok = False
                record = {
                    "invariant_id": inv.id,
                    "severity": inv.severity,
                    "detail": detail,
                    "action": dict(action),
                    "at": _utcnow().isoformat(),
                    "enforced": not self._report_only,
                }
                self._violations.append(record)
                self._emit("constitution.violation", record)
                if not self._report_only:
                    raise InvariantViolation(inv.id, detail)
        return ok


# ---------------------------------------------------------------------------
# E003 / E004 / E014 / E016 - Amendments: timelock + multisig + human oversight
# ---------------------------------------------------------------------------


@dataclass
class Amendment:
    """A proposed constitutional amendment moving through the governed lifecycle."""

    id: str
    proposer: str
    new_articles: Sequence[Article]
    new_charter: MonetaryCharter
    timelock_expiry: datetime
    quorum: int  # N in N-of-M multisig
    human_oversight_required: bool
    proposed_at: datetime
    kore_id: str
    approvals: Dict[str, datetime] = field(default_factory=dict)
    human_ack: Optional[str] = None
    status: str = "PROPOSED"  # PROPOSED -> RATIFIED / REJECTED

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "proposer": self.proposer,
            "new_articles": [a.as_dict() for a in self.new_articles],
            "new_charter": self.new_charter.as_dict(),
            "timelock_expiry": self.timelock_expiry.isoformat(),
            "quorum": self.quorum,
            "human_oversight_required": self.human_oversight_required,
            "proposed_at": self.proposed_at.isoformat(),
            "kore_id": self.kore_id,
            "approvals": {k: v.isoformat() for k, v in self.approvals.items()},
            "human_ack": self.human_ack,
            "status": self.status,
        }


class AmendmentRegistry:
    """Timelocked, multisig, human-gated amendment lifecycle (E003/E004/E014/E016).

    A ratified amendment produces a new immutable ``Constitution`` whose ``parent``
    is the prior constitution's KoreID -- extending the GENESIS-07 chain of
    authority. State transitions are anchored via the optional event sink.
    """

    def __init__(
        self,
        constitution: Constitution,
        signatories: Sequence[str],
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        if not constitution.verify():
            raise ConstitutionError("constitution failed integrity verification")
        if len(signatories) < 1:
            raise ConstitutionError("at least one signatory required")
        for s in signatories:
            koreid.validate(s)
        if len(set(signatories)) != len(signatories):
            raise ConstitutionError("duplicate signatories")
        self._constitution = constitution
        self._signatories = tuple(signatories)
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._amendments: Dict[str, Amendment] = {}

    @property
    def constitution(self) -> Constitution:
        return self._constitution

    @property
    def signatories(self) -> Sequence[str]:
        return self._signatories

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def propose(
        self,
        proposer: str,
        new_articles: Sequence[Article],
        new_charter: MonetaryCharter,
        *,
        timelock: timedelta,
        quorum: int,
        human_oversight_required: bool = True,
    ) -> Amendment:
        koreid.validate(proposer)
        if proposer not in self._signatories:
            raise ConstitutionError("proposer is not a registered signatory")
        if timelock.total_seconds() <= 0:
            raise ConstitutionError("timelock must be positive")
        if not (1 <= quorum <= len(self._signatories)):
            raise ConstitutionError("quorum must be within [1, len(signatories)]")
        if not new_articles:
            raise ConstitutionError("amendment must contain at least one article")

        now = self._clock().astimezone(timezone.utc)
        next_version = self._constitution.version + 1
        payload = {
            "version": next_version,
            "proposer": proposer,
            "articles": [a.as_dict() for a in new_articles],
            "charter": new_charter.as_dict(),
            "quorum": quorum,
        }
        kid = koreid.mint(
            _AMEND_TYPE, _DOMAIN, payload, parent=self._constitution.kore_id, when=now
        )
        amendment = Amendment(
            id=kid,
            proposer=proposer,
            new_articles=tuple(new_articles),
            new_charter=new_charter,
            timelock_expiry=now + timelock,
            quorum=quorum,
            human_oversight_required=human_oversight_required,
            proposed_at=now,
            kore_id=kid,
        )
        self._amendments[kid] = amendment
        self._emit("constitution.proposed", amendment.as_dict())
        return amendment

    def approve(self, amendment_id: str, signer: str) -> Amendment:
        amendment = self._require_open(amendment_id)
        koreid.validate(signer)
        if signer not in self._signatories:
            raise ConstitutionError("signer is not a registered signatory")
        if signer in amendment.approvals:
            raise ConstitutionError("signer has already approved this amendment")
        amendment.approvals[signer] = self._clock().astimezone(timezone.utc)
        self._emit(
            "constitution.approved",
            {
                "amendment_id": amendment_id,
                "signer": signer,
                "approvals": len(amendment.approvals),
                "quorum": amendment.quorum,
            },
        )
        return amendment

    def human_acknowledge(self, amendment_id: str, human_kore_id: str) -> Amendment:
        """Record the human-oversight acknowledgement (E016)."""
        amendment = self._require_open(amendment_id)
        koreid.validate(human_kore_id)
        amendment.human_ack = human_kore_id
        self._emit(
            "constitution.human_ack",
            {"amendment_id": amendment_id, "human": human_kore_id},
        )
        return amendment

    def ratify(self, amendment_id: str) -> Constitution:
        """Ratify an amendment iff timelock elapsed, quorum met, and human-acked.

        Fail-closed: any unmet condition raises ``ConstitutionError``.
        """
        amendment = self._require_open(amendment_id)
        now = self._clock().astimezone(timezone.utc)
        if now < amendment.timelock_expiry:
            raise ConstitutionError("timelock has not elapsed")
        if len(amendment.approvals) < amendment.quorum:
            raise ConstitutionError(
                f"quorum not met: {len(amendment.approvals)}/{amendment.quorum}"
            )
        if amendment.human_oversight_required and not amendment.human_ack:
            raise ConstitutionError("human oversight acknowledgement missing")

        ratifiers = sorted(amendment.approvals)
        new_constitution = _mint_constitution(
            self._constitution.version + 1,
            amendment.new_articles,
            amendment.new_charter,
            ratifiers,
            self._constitution.kore_id,
            when=now,
        )
        amendment.status = "RATIFIED"
        self._constitution = new_constitution
        self._emit("constitution.ratified", new_constitution.as_dict())
        return new_constitution

    def reject(self, amendment_id: str, reason: str) -> Amendment:
        amendment = self._require_open(amendment_id)
        amendment.status = "REJECTED"
        self._emit(
            "constitution.rejected", {"amendment_id": amendment_id, "reason": reason}
        )
        return amendment

    def get(self, amendment_id: str) -> Amendment:
        if amendment_id not in self._amendments:
            raise ConstitutionError(f"unknown amendment: {amendment_id}")
        return self._amendments[amendment_id]

    def _require_open(self, amendment_id: str) -> Amendment:
        amendment = self.get(amendment_id)
        if amendment.status != "PROPOSED":
            raise ConstitutionError(
                f"amendment {amendment_id} is {amendment.status}, not open"
            )
        return amendment


def anchor_constitution(
    articles: Sequence[Article],
    charter: MonetaryCharter,
    ratified_by: Sequence[str],
    *,
    when: Optional[datetime] = None,
) -> Constitution:
    """E001 Day-Zero anchor: mint the version-1 constitution rooted at GENESIS-07."""
    return _mint_constitution(
        1, articles, charter, ratified_by, koreid.GENESIS_ROOT, when=when
    )
