"""Trust registry & authority delegation for KoreNet (Genesis Block 07, E010).

A machine-readable "who may do what" for the sovereign: signed delegations that
map a grantor KoreID to a grantee KoreID with an explicit scope set and expiry.
Delegation chains are resolvable and every effective authority is provable back to
a root grantor (NO_SIGNATURE_NO_TRUST, NO_CHAIN_LINK_NO_VALID_STATE).

Pure standard library, deterministic, fail-closed. Matches the conventions of
services/shared/koreid.py.

Design:
  * A delegation grants a *subset* of the grantor's own scopes -- you can never
    delegate authority you do not hold (monotonic scope narrowing).
  * Scopes support a single-level wildcard suffix ``"*"`` (e.g. ``"treasury.*"``)
    so a root grantor may hold broad authority and hand out narrow slices.
  * Expiry is enforced against an injectable clock; expired/revoked grants are
    never honoured (auto-expiry reconciliation).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "TrustError",
    "Delegation",
    "TrustRegistry",
    "scope_covers",
]

_TYPE = "DLG"
_DOMAIN = "TRUST"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TrustError(Exception):
    """Raised on any delegation/authority violation. Fail-closed."""


def scope_covers(held: str, requested: str) -> bool:
    """Return True if a held scope grants a requested scope.

    Exact match, or a trailing ``.*`` wildcard on the held scope covering any
    same-or-deeper requested scope. ``"*"`` alone is a root wildcard.
    """
    if held == "*":
        return True
    if held == requested:
        return True
    if held.endswith(".*"):
        prefix = held[:-1]  # keep trailing '.'
        return requested == held[:-2] or requested.startswith(prefix)
    return False


def _scopes_subset(child: Sequence[str], parent: Set[str]) -> bool:
    return all(any(scope_covers(p, c) for p in parent) for c in child)


@dataclass
class Delegation:
    """A single, KoreID-anchored authority grant."""

    id: str
    grantor: str
    grantee: str
    scopes: Sequence[str]
    issued_at: datetime
    expires_at: datetime
    parent: str  # parent delegation id, or koreid.GENESIS_ROOT for a root grant
    status: str = "ACTIVE"  # ACTIVE | REVOKED

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "grantor": self.grantor,
            "grantee": self.grantee,
            "scopes": list(self.scopes),
            "issued_at": self.issued_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "parent": self.parent,
            "status": self.status,
        }

    def is_live(self, now: datetime) -> bool:
        return self.status == "ACTIVE" and now < self.expires_at


class TrustRegistry:
    """Signed registry of delegations with chain-verifiable authority resolution."""

    def __init__(
        self,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._delegations: Dict[str, Delegation] = {}
        # A root grantor's inherent scopes (the constitutional roots of authority).
        self._roots: Dict[str, Set[str]] = {}

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    # ---- roots -----------------------------------------------------------

    def register_root(self, grantor: str, scopes: Sequence[str]) -> None:
        """Declare a root authority (e.g. a constitutional signatory).

        Root scopes are the ceiling for anything the grantor can delegate.
        """
        koreid.validate(grantor)
        if not scopes:
            raise TrustError("root authority requires at least one scope")
        self._roots[grantor] = set(scopes)
        self._emit(
            "trust.root_registered", {"grantor": grantor, "scopes": list(scopes)}
        )

    def _held_scopes(self, entity: str, now: datetime) -> Set[str]:
        """All scopes an entity currently holds (root + inbound live delegations)."""
        held: Set[str] = set(self._roots.get(entity, set()))
        for d in self._delegations.values():
            if d.grantee == entity and d.is_live(now):
                held.update(d.scopes)
        return held

    # ---- delegation ------------------------------------------------------

    def delegate(
        self,
        grantor: str,
        grantee: str,
        scopes: Sequence[str],
        *,
        ttl: timedelta,
        parent: Optional[str] = None,
    ) -> Delegation:
        koreid.validate(grantor)
        koreid.validate(grantee)
        if grantor == grantee:
            raise TrustError("cannot delegate to self")
        if not scopes:
            raise TrustError("delegation requires at least one scope")
        if ttl.total_seconds() <= 0:
            raise TrustError("ttl must be positive")

        now = self._clock().astimezone(timezone.utc)
        held = self._held_scopes(grantor, now)
        if not held:
            raise TrustError(f"grantor {grantor} holds no authority to delegate")
        if not _scopes_subset(scopes, held):
            raise TrustError("cannot delegate scopes not held by grantor")

        parent_id = parent or koreid.GENESIS_ROOT
        if parent is not None:
            pd = self._delegations.get(parent)
            if pd is None or not pd.is_live(now):
                raise TrustError("parent delegation is unknown or not live")
            if pd.grantee != grantor:
                raise TrustError("parent delegation grantee must be the grantor")

        payload = {
            "grantor": grantor,
            "grantee": grantee,
            "scopes": sorted(scopes),
            "parent": parent_id,
        }
        kid = koreid.mint(
            _TYPE,
            _DOMAIN,
            payload,
            parent=parent_id if koreid.is_valid(parent_id) else koreid.GENESIS_ROOT,
            when=now,
        )
        delegation = Delegation(
            id=kid,
            grantor=grantor,
            grantee=grantee,
            scopes=tuple(scopes),
            issued_at=now,
            expires_at=now + ttl,
            parent=parent_id,
        )
        self._delegations[kid] = delegation
        self._emit("trust.delegated", delegation.as_dict())
        return delegation

    def revoke(self, delegation_id: str, reason: str = "") -> Delegation:
        d = self._delegations.get(delegation_id)
        if d is None:
            raise TrustError(f"unknown delegation: {delegation_id}")
        if d.status == "REVOKED":
            return d
        d.status = "REVOKED"
        # Cascade: revoke everything delegated *under* this grant.
        for child in self._delegations.values():
            if child.parent == delegation_id and child.status == "ACTIVE":
                self.revoke(child.id, reason="cascade: parent revoked")
        self._emit("trust.revoked", {"id": delegation_id, "reason": reason})
        return d

    # ---- resolution ------------------------------------------------------

    def has_authority(self, entity: str, scope: str) -> bool:
        """True if ``entity`` currently holds ``scope`` (root or via live chain)."""
        koreid.validate(entity)
        now = self._clock().astimezone(timezone.utc)
        held = self._held_scopes(entity, now)
        return any(scope_covers(h, scope) for h in held)

    def require_authority(self, entity: str, scope: str) -> None:
        """Fail-closed authority assertion (NO_SILENT_FAILURES)."""
        if not self.has_authority(entity, scope):
            raise TrustError(f"{entity} lacks authority for scope {scope!r}")

    def resolve(self, entity: str) -> Dict[str, Any]:
        """Return the full live authority picture for ``entity``."""
        koreid.validate(entity)
        now = self._clock().astimezone(timezone.utc)
        return {
            "entity": entity,
            "root_scopes": sorted(self._roots.get(entity, set())),
            "effective_scopes": sorted(self._held_scopes(entity, now)),
            "inbound": [
                d.as_dict()
                for d in self._delegations.values()
                if d.grantee == entity and d.is_live(now)
            ],
        }

    def reconcile(self) -> List[str]:
        """Sweep and mark expired delegations; returns the ids reconciled."""
        now = self._clock().astimezone(timezone.utc)
        expired: List[str] = []
        for d in self._delegations.values():
            if d.status == "ACTIVE" and now >= d.expires_at:
                d.status = "REVOKED"
                expired.append(d.id)
                self._emit("trust.expired", {"id": d.id})
        return expired
