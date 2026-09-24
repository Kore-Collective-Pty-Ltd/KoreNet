"""Approval Matrix System for KoreNet (Enhancement #25, Rank 6).

Declarative authority backbone: resolves *who* must approve *what*, at which
amount/risk band, with how many approvers, and enforces quorum + separation of
duties (SoD, #28). It is the control that the Policy-as-Code engine's
``require_dual_approval`` obligation (#21) routes into, and it issues the single-use,
action-scoped approval token the runbook executor consumes before a gated state change.

Doctrine:
  - FAIL-CLOSED: if no rule matches an action, the most-restrictive default applies
    (quorum >= 2, SoD distinct). Quorum-not-met is NEVER approved.
  - SEPARATION OF DUTIES: the requester can never approve; approvers must be distinct
    subjects (``sod_distinct``); each approver's role must be in ``required_roles``.
  - EXACT MONEY: all amounts are ``decimal.Decimal`` — never IEEE-754 float.
  - APPEND-ONLY + ANCHORED: every rule add / request / decision / token mint is
    committed to a KoreID hash-chain; the chain is tamper-evident and verifiable.
  - SINGLE-USE TOKEN: an approval token is minted once when quorum is met and may be
    consumed exactly once (idempotent read, single consume).

Pure standard library, deterministic, offline-testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "ApprovalError",
    "ApprovalRule",
    "ApprovalRequest",
    "ApprovalMatrix",
    "VALID_DECISIONS",
    "VALID_REQUEST_STATES",
]

_TYPE = "APR"
_DOMAIN = "APPROVAL"

VALID_DECISIONS = ("approve", "reject")
VALID_REQUEST_STATES = ("open", "approved", "rejected", "expired")

# Most-restrictive default when no rule matches (fail-closed).
_DEFAULT_ROLES: Tuple[str, ...] = ("commander",)
_DEFAULT_QUORUM = 2
_DEFAULT_TTL_SECONDS = 3600


class ApprovalError(ValueError):
    """Raised on invalid approval input or a fail-closed control violation."""


def _now(when: Optional[datetime]) -> datetime:
    return (when or datetime.now(timezone.utc)).astimezone(timezone.utc)


@dataclass(frozen=True)
class ApprovalRule:
    """A declarative approval requirement.

    ``min_amount`` / ``max_amount`` define an inclusive/exclusive band
    (``min_amount <= amount < max_amount``; ``max_amount is None`` means unbounded).
    ``risk_tier`` of ``""`` or ``"*"`` matches any tier.
    """

    rule_id: str
    action: str
    required_roles: Tuple[str, ...]
    quorum: int
    min_amount: Decimal = Decimal("0")
    max_amount: Optional[Decimal] = None
    risk_tier: str = "*"
    sod_distinct: bool = True
    ordered: bool = False

    def __post_init__(self) -> None:
        if not self.rule_id or not self.action:
            raise ApprovalError("rule_id and action are required")
        if not self.required_roles:
            raise ApprovalError("required_roles must be non-empty")
        if self.quorum < 1:
            raise ApprovalError("quorum must be >= 1")
        if self.quorum > len(self.required_roles) and not self._roles_reusable():
            # quorum may exceed distinct roles only if a role can approve repeatedly,
            # which SoD forbids — guard against an unsatisfiable rule.
            raise ApprovalError(
                "quorum exceeds the number of distinct required roles under SoD"
            )
        if self.max_amount is not None and self.max_amount <= self.min_amount:
            raise ApprovalError("max_amount must be greater than min_amount")

    def _roles_reusable(self) -> bool:
        # Under distinct-subject SoD each required role still admits many subjects,
        # so quorum can legitimately exceed the count of role *names*. Only block the
        # degenerate single-role/quorum>1 case when the rule is also ``ordered``.
        return not (self.ordered and len(set(self.required_roles)) < self.quorum)

    def matches(self, action: str, amount: Decimal, risk_tier: str) -> bool:
        if action != self.action:
            return False
        if amount < self.min_amount:
            return False
        if self.max_amount is not None and amount >= self.max_amount:
            return False
        if self.risk_tier not in ("*", "", risk_tier):
            return False
        return True

    def as_dict(self) -> Dict[str, object]:
        return {
            "ruleId": self.rule_id,
            "action": self.action,
            "requiredRoles": list(self.required_roles),
            "quorum": self.quorum,
            "minAmount": str(self.min_amount),
            "maxAmount": None if self.max_amount is None else str(self.max_amount),
            "riskTier": self.risk_tier,
            "sodDistinct": self.sod_distinct,
            "ordered": self.ordered,
        }


@dataclass
class ApprovalRequest:
    """A live approval request tracking collected decisions."""

    request_id: str
    correlation_id: str
    action: str
    requester_sub: str
    required_roles: Tuple[str, ...]
    quorum: int
    sod_distinct: bool
    ordered: bool
    opened_at: datetime
    expires_at: datetime
    context: Dict[str, object] = field(default_factory=dict)
    state: str = "open"
    # approver_sub -> {"role":..., "decision":..., "at": iso}
    decisions: Dict[str, Dict[str, str]] = field(default_factory=dict)

    def approvals(self) -> List[Dict[str, str]]:
        return [
            {"sub": sub, **d}
            for sub, d in self.decisions.items()
            if d["decision"] == "approve"
        ]


class ApprovalMatrix:
    """In-memory, append-only, KoreID-anchored approval matrix engine."""

    def __init__(self) -> None:
        self._rules: List[ApprovalRule] = []
        self._requests: Dict[str, ApprovalRequest] = {}
        self._tokens: Dict[str, str] = {}  # request_id -> token anchor
        self._consumed: set[str] = set()  # request_ids whose token was consumed
        self._chain_head: str = koreid.GENESIS_ROOT
        self._log: List[Dict[str, object]] = []

    # -- internal ----------------------------------------------------------

    def _anchor(self, event: str, payload: Mapping[str, object], when: datetime) -> str:
        record = {"event": event, "at": when.isoformat(), "payload": dict(payload)}
        anchor_id = koreid.mint(
            _TYPE, _DOMAIN, record, parent=self._chain_head, when=when
        )
        self._chain_head = anchor_id
        self._log.append({"anchorId": anchor_id, **record})
        return anchor_id

    def _require(self, request_id: str) -> ApprovalRequest:
        req = self._requests.get(request_id)
        if req is None:
            raise ApprovalError(f"unknown approval request: {request_id!r}")
        return req

    # -- rules -------------------------------------------------------------

    def add_rule(self, rule: ApprovalRule, *, when: Optional[datetime] = None) -> str:
        if any(r.rule_id == rule.rule_id for r in self._rules):
            raise ApprovalError(f"rule already exists: {rule.rule_id!r}")
        self._rules.append(rule)
        return self._anchor("rule_added", rule.as_dict(), _now(when))

    def resolve(
        self,
        action: str,
        *,
        amount: Decimal = Decimal("0"),
        risk_tier: str = "standard",
    ) -> ApprovalRule:
        """Resolve the applicable rule. FAIL-CLOSED: with no match, return the
        most-restrictive default (quorum >= 2, SoD distinct)."""
        matches = [r for r in self._rules if r.matches(action, amount, risk_tier)]
        if not matches:
            return ApprovalRule(
                rule_id=f"default::{action}",
                action=action,
                required_roles=_DEFAULT_ROLES,
                quorum=_DEFAULT_QUORUM,
                sod_distinct=True,
            )
        # Most restrictive wins: highest quorum, then narrowest amount band.
        return max(
            matches,
            key=lambda r: (
                r.quorum,
                r.max_amount is not None,
                -(r.max_amount - r.min_amount) if r.max_amount is not None else 0,
            ),
        )

    # -- requests ----------------------------------------------------------

    def open_request(
        self,
        action: str,
        *,
        correlation_id: str,
        requester_sub: str,
        amount: Decimal = Decimal("0"),
        risk_tier: str = "standard",
        context: Optional[Mapping[str, object]] = None,
        ttl_seconds: int = _DEFAULT_TTL_SECONDS,
        when: Optional[datetime] = None,
    ) -> ApprovalRequest:
        if not correlation_id:
            raise ApprovalError("correlation_id is required")
        if not requester_sub:
            raise ApprovalError("requester_sub is required")
        rule = self.resolve(action, amount=amount, risk_tier=risk_tier)
        ts = _now(when)
        request_id = koreid.mint(
            _TYPE,
            _DOMAIN,
            {
                "kind": "request",
                "action": action,
                "corr": correlation_id,
                "at": ts.isoformat(),
            },
            parent=self._chain_head,
            when=ts,
        )
        req = ApprovalRequest(
            request_id=request_id,
            correlation_id=correlation_id,
            action=action,
            requester_sub=requester_sub,
            required_roles=rule.required_roles,
            quorum=rule.quorum,
            sod_distinct=rule.sod_distinct,
            ordered=rule.ordered,
            opened_at=ts,
            expires_at=ts + timedelta(seconds=ttl_seconds),
            context={
                "amount": str(amount),
                "riskTier": risk_tier,
                **(dict(context) if context else {}),
            },
        )
        self._requests[request_id] = req
        self._anchor(
            "request_opened",
            {
                "requestId": request_id,
                "action": action,
                "ruleId": rule.rule_id,
                "corr": correlation_id,
            },
            ts,
        )
        return req

    def _expire_if_due(self, req: ApprovalRequest, now: datetime) -> None:
        if req.state == "open" and now >= req.expires_at:
            req.state = "expired"
            self._anchor("request_expired", {"requestId": req.request_id}, now)

    def decide(
        self,
        request_id: str,
        approver_sub: str,
        role: str,
        decision: str,
        *,
        when: Optional[datetime] = None,
    ) -> str:
        """Record an approver's decision, enforcing SoD + quorum. Returns the new state.

        Raises on: unknown/closed request, self-approval, ineligible role, duplicate
        approver (SoD), or out-of-order approval when the rule is ``ordered``.
        """
        if decision not in VALID_DECISIONS:
            raise ApprovalError(f"decision must be one of {VALID_DECISIONS}")
        req = self._require(request_id)
        ts = _now(when)
        self._expire_if_due(req, ts)
        if req.state != "open":
            raise ApprovalError(
                f"request {request_id!r} is not open (state={req.state})"
            )
        if approver_sub == req.requester_sub:
            raise ApprovalError("self-approval is forbidden (SoD #28)")
        if role not in req.required_roles:
            raise ApprovalError(
                f"role {role!r} is not permitted to approve this request"
            )
        if req.sod_distinct and approver_sub in req.decisions:
            raise ApprovalError(
                f"approver {approver_sub!r} already recorded a decision (SoD distinct)"
            )
        if req.ordered and decision == "approve":
            expected_role = req.required_roles[len(req.approvals())]
            if role != expected_role:
                raise ApprovalError(
                    f"ordered approval expected role {expected_role!r}, got {role!r}"
                )

        req.decisions[approver_sub] = {
            "role": role,
            "decision": decision,
            "at": ts.isoformat(),
        }
        self._anchor(
            "decision_recorded",
            {
                "requestId": request_id,
                "approver": approver_sub,
                "role": role,
                "decision": decision,
            },
            ts,
        )

        if decision == "reject":
            req.state = "rejected"
            self._anchor("request_rejected", {"requestId": request_id}, ts)
        elif len(req.approvals()) >= req.quorum:
            req.state = "approved"
            token = self._anchor(
                "request_approved",
                {
                    "requestId": request_id,
                    "quorum": req.quorum,
                    "corr": req.correlation_id,
                },
                ts,
            )
            self._tokens[request_id] = token
        return req.state

    # -- satisfaction + token ---------------------------------------------

    def is_satisfied(self, request_id: str) -> bool:
        return self._require(request_id).state == "approved"

    def approval_token(self, request_id: str) -> str:
        """Return the single-use approval token (idempotent read). Only available once
        the request is approved AND the token has not been consumed."""
        req = self._require(request_id)
        if req.state != "approved":
            raise ApprovalError("no token: request is not approved")
        if request_id in self._consumed:
            raise ApprovalError("approval token already consumed (single-use)")
        return self._tokens[request_id]

    def consume_token(
        self, request_id: str, token: str, *, when: Optional[datetime] = None
    ) -> bool:
        """Consume the approval token exactly once. Returns True on first valid
        consume; False on mismatch or re-use (fail-closed — never raises on re-use)."""
        req = self._requests.get(request_id)
        if req is None or req.state != "approved":
            return False
        if request_id in self._consumed:
            return False
        if self._tokens.get(request_id) != token:
            return False
        self._consumed.add(request_id)
        self._anchor("token_consumed", {"requestId": request_id}, _now(when))
        return True

    def status(self, request_id: str) -> Dict[str, object]:
        req = self._require(request_id)
        return {
            "requestId": req.request_id,
            "correlationId": req.correlation_id,
            "action": req.action,
            "amount": req.context.get("amount", "0"),
            "riskTier": req.context.get("riskTier", "standard"),
            "state": req.state,
            "quorum": req.quorum,
            "approvals": len(req.approvals()),
            "requiredRoles": list(req.required_roles),
            "consumed": req.request_id in self._consumed,
        }

    # -- audit chain -------------------------------------------------------

    @property
    def chain_head(self) -> str:
        return self._chain_head

    def audit_log(self) -> Sequence[Dict[str, object]]:
        return tuple(self._log)

    def verify_chain(self) -> bool:
        """Recompute the KoreID hash-chain end-to-end; True iff untampered."""
        parent = koreid.GENESIS_ROOT
        for entry in self._log:
            anchor_id = entry["anchorId"]
            record = {
                "event": entry["event"],
                "at": entry["at"],
                "payload": entry["payload"],
            }
            when = datetime.fromisoformat(str(entry["at"]))
            expected = koreid.mint(_TYPE, _DOMAIN, record, parent=parent, when=when)
            if expected != anchor_id:
                return False
            parent = str(anchor_id)
        return parent == self._chain_head
