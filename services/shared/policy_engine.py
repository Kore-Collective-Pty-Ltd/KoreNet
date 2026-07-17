"""Policy engine (policy-as-code) for KoreNet (Genesis Block 07, E012).

Deny-by-default runtime policy evaluation. Governance enacts signed policy
*bundles*; the engine evaluates an action against the active bundle and returns a
decision. An action is permitted only if at least one ALLOW policy matches and no
DENY policy matches (explicit deny always wins). Every evaluation yields a
KoreID-anchored, explainable ``PolicyDecision``.

Doctrine: deny-by-default, fail-closed, NO_SILENT_FAILURES. Bundles are versioned
and content-committed so an evaluation can be tied to the exact policy set in
force.

Pure standard library, deterministic, offline-testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "PolicyError",
    "Policy",
    "PolicyBundle",
    "PolicyDecision",
    "PolicyEngine",
]

_TYPE = "POL"
_BUNDLE_TYPE = "PBND"
_DEC_TYPE = "PDEC"
_DOMAIN = "POLICY"

# A condition is a mapping of action-field -> expected value (exact match), or a
# predicate callable over the action. Effect is "allow" or "deny".
Condition = Callable[[Mapping[str, Any]], bool]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PolicyError(Exception):
    """Raised on any policy rule violation. Fail-closed."""


def _match(condition: Any, action: Mapping[str, Any]) -> bool:
    if callable(condition):
        try:
            return bool(condition(action))
        except Exception:  # a raising condition does not match (fail-closed)
            return False
    if isinstance(condition, Mapping):
        return all(action.get(k) == v for k, v in condition.items())
    raise PolicyError("condition must be a mapping or callable")


@dataclass(frozen=True)
class Policy:
    """A single allow/deny rule."""

    id: str
    effect: str  # "allow" | "deny"
    condition: Any
    description: str = ""

    def __post_init__(self) -> None:
        if self.effect not in ("allow", "deny"):
            raise PolicyError("effect must be 'allow' or 'deny'")


@dataclass(frozen=True)
class PolicyBundle:
    """A versioned, content-committed set of policies enacted by governance."""

    version: int
    policies: Sequence[Policy]
    kore_id: str
    enacted_at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "policy_ids": [p.id for p in self.policies],
            "kore_id": self.kore_id,
            "enacted_at": self.enacted_at.isoformat(),
        }


@dataclass(frozen=True)
class PolicyDecision:
    """The explainable outcome of evaluating an action against a bundle."""

    id: str
    permitted: bool
    matched_allow: Sequence[str]
    matched_deny: Sequence[str]
    bundle_version: int
    correlation_id: str
    at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "permitted": self.permitted,
            "matched_allow": list(self.matched_allow),
            "matched_deny": list(self.matched_deny),
            "bundle_version": self.bundle_version,
            "correlation_id": self.correlation_id,
            "at": self.at.isoformat(),
        }


class PolicyEngine:
    """Evaluates actions against the active, governance-enacted policy bundle."""

    def __init__(
        self,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._bundle: Optional[PolicyBundle] = None

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    @property
    def bundle(self) -> Optional[PolicyBundle]:
        return self._bundle

    def enact(self, policies: Sequence[Policy]) -> PolicyBundle:
        """Enact a new policy bundle (only governance should call this)."""
        if not policies:
            raise PolicyError("a bundle must contain at least one policy")
        ids = [p.id for p in policies]
        if len(set(ids)) != len(ids):
            raise PolicyError("duplicate policy ids in bundle")
        version = (self._bundle.version + 1) if self._bundle else 1
        when = self._clock().astimezone(timezone.utc)
        parent = self._bundle.kore_id if self._bundle else koreid.GENESIS_ROOT
        kid = koreid.mint(
            _BUNDLE_TYPE,
            _DOMAIN,
            {"version": version, "policies": sorted(ids)},
            parent=parent,
            when=when,
        )
        bundle = PolicyBundle(
            version=version, policies=tuple(policies), kore_id=kid, enacted_at=when
        )
        self._bundle = bundle
        self._emit("policy.enacted", bundle.as_dict())
        return bundle

    def evaluate(
        self, action: Mapping[str, Any], correlation_id: str
    ) -> PolicyDecision:
        """Evaluate ``action``. Deny-by-default; explicit deny overrides allow."""
        if self._bundle is None:
            raise PolicyError("no active policy bundle (deny-by-default, fail-closed)")
        if not isinstance(action, Mapping):
            raise PolicyError("action must be a mapping")
        if not correlation_id:
            raise PolicyError("correlation_id is required")

        matched_allow: List[str] = []
        matched_deny: List[str] = []
        for p in self._bundle.policies:
            if _match(p.condition, action):
                (matched_allow if p.effect == "allow" else matched_deny).append(p.id)

        permitted = bool(matched_allow) and not matched_deny
        when = self._clock().astimezone(timezone.utc)
        kid = koreid.mint(
            _DEC_TYPE,
            _DOMAIN,
            {
                "permitted": permitted,
                "allow": sorted(matched_allow),
                "deny": sorted(matched_deny),
                "version": self._bundle.version,
                "correlation_id": correlation_id,
            },
            when=when,
        )
        decision = PolicyDecision(
            id=kid,
            permitted=permitted,
            matched_allow=tuple(matched_allow),
            matched_deny=tuple(matched_deny),
            bundle_version=self._bundle.version,
            correlation_id=correlation_id,
            at=when,
        )
        self._emit("policy.decision", decision.as_dict())
        return decision

    def enforce(self, action: Mapping[str, Any], correlation_id: str) -> PolicyDecision:
        """Evaluate and RAISE if not permitted (fail-closed enforcement point)."""
        decision = self.evaluate(action, correlation_id)
        if not decision.permitted:
            raise PolicyError(
                f"action denied by policy (deny={list(decision.matched_deny)}, "
                f"allow={list(decision.matched_allow)})"
            )
        return decision
