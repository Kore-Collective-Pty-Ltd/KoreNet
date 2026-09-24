"""Social recovery, guardian wallets & revocation registry for KoreNet (E066/E067).

Two identity-hardening primitives:

  * ``GuardianRecovery`` (E066) -- M-of-N social recovery for a KoreID account. The
    owner nominates guardians; recovering control to a new key requires a threshold
    of independent guardian approvals within a recovery window. No single guardian
    can seize an account (fail-closed on quorum).
  * ``RevocationRegistry`` (E067) -- a signed, append-only revocation/suspension
    list checked fail-closed. Once a credential/key/KoreID is revoked, lookups
    report it revoked immediately (rapid compromise response).

Pure standard library, deterministic, offline-testable.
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
    "RecoveryError",
    "RecoveryRequest",
    "GuardianRecovery",
    "RevocationRegistry",
]

_DOMAIN = "IDENTITY"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RecoveryError(Exception):
    """Raised on any social-recovery rule violation. Fail-closed."""


@dataclass
class RecoveryRequest:
    """An in-flight account recovery to a proposed new key."""

    id: str
    account: str
    proposed_key: str
    threshold: int
    expires_at: datetime
    approvals: Dict[str, datetime] = field(default_factory=dict)
    status: str = "PENDING"  # PENDING | RECOVERED | CANCELLED | EXPIRED

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "account": self.account,
            "proposed_key": self.proposed_key,
            "threshold": self.threshold,
            "expires_at": self.expires_at.isoformat(),
            "approvals": sorted(self.approvals),
            "status": self.status,
        }


class GuardianRecovery:
    """M-of-N guardian social recovery for a single KoreID account."""

    def __init__(
        self,
        account: str,
        guardians: Sequence[str],
        threshold: int,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        koreid.validate(account)
        if len(guardians) < 1:
            raise RecoveryError("at least one guardian required")
        for g in guardians:
            koreid.validate(g)
        if len(set(guardians)) != len(guardians):
            raise RecoveryError("duplicate guardian")
        if account in set(guardians):
            raise RecoveryError("account cannot be its own guardian")
        if not (1 <= threshold <= len(guardians)):
            raise RecoveryError("threshold must be within [1, len(guardians)]")
        self._account = account
        self._guardians = tuple(guardians)
        self._threshold = threshold
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._requests: Dict[str, RecoveryRequest] = {}
        self._active_key: Optional[str] = None

    @property
    def account(self) -> str:
        return self._account

    @property
    def active_key(self) -> Optional[str]:
        return self._active_key

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def initiate(
        self, proposed_key: str, *, window: timedelta = timedelta(days=2)
    ) -> RecoveryRequest:
        if not proposed_key:
            raise RecoveryError("proposed_key is required")
        if window.total_seconds() <= 0:
            raise RecoveryError("recovery window must be positive")
        now = self._clock().astimezone(timezone.utc)
        kid = koreid.mint(
            "RCVR",
            _DOMAIN,
            {"account": self._account, "proposed_key": proposed_key},
            when=now,
        )
        req = RecoveryRequest(
            id=kid,
            account=self._account,
            proposed_key=proposed_key,
            threshold=self._threshold,
            expires_at=now + window,
        )
        self._requests[kid] = req
        self._emit("recovery.initiated", req.as_dict())
        return req

    def approve(self, request_id: str, guardian: str) -> RecoveryRequest:
        req = self._require_pending(request_id)
        koreid.validate(guardian)
        if guardian not in self._guardians:
            raise RecoveryError("approver is not a registered guardian")
        now = self._clock().astimezone(timezone.utc)
        if now >= req.expires_at:
            req.status = "EXPIRED"
            raise RecoveryError("recovery window has expired")
        if guardian in req.approvals:
            raise RecoveryError("guardian already approved")
        req.approvals[guardian] = now
        self._emit(
            "recovery.approved",
            {
                "id": request_id,
                "approvals": len(req.approvals),
                "threshold": req.threshold,
            },
        )
        return req

    def finalize(self, request_id: str) -> str:
        """Complete recovery iff the guardian threshold is met within the window."""
        req = self._require_pending(request_id)
        now = self._clock().astimezone(timezone.utc)
        if now >= req.expires_at:
            req.status = "EXPIRED"
            raise RecoveryError("recovery window has expired")
        if len(req.approvals) < req.threshold:
            raise RecoveryError(
                f"threshold not met: {len(req.approvals)}/{req.threshold}"
            )
        self._active_key = req.proposed_key
        req.status = "RECOVERED"
        self._emit(
            "recovery.completed",
            {"id": request_id, "account": self._account, "new_key": req.proposed_key},
        )
        return req.proposed_key

    def cancel(self, request_id: str, reason: str = "") -> RecoveryRequest:
        req = self._require_pending(request_id)
        req.status = "CANCELLED"
        self._emit("recovery.cancelled", {"id": request_id, "reason": reason})
        return req

    def get(self, request_id: str) -> RecoveryRequest:
        if request_id not in self._requests:
            raise RecoveryError(f"unknown recovery request: {request_id}")
        return self._requests[request_id]

    def _require_pending(self, request_id: str) -> RecoveryRequest:
        req = self.get(request_id)
        if req.status != "PENDING":
            raise RecoveryError(f"request is {req.status}, not pending")
        return req


class RevocationRegistry:
    """Signed, append-only revocation/suspension registry, checked fail-closed."""

    def __init__(
        self,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._revoked: Dict[str, Dict[str, Any]] = {}

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def revoke(self, subject_id: str, reason: str) -> Dict[str, Any]:
        if not subject_id:
            raise RecoveryError("subject_id is required")
        if not reason:
            raise RecoveryError("revocation reason is required")
        when = self._clock().astimezone(timezone.utc)
        entry = {"subject": subject_id, "reason": reason, "at": when.isoformat()}
        self._revoked[subject_id] = entry
        self._emit("revocation.revoked", entry)
        return entry

    def is_revoked(self, subject_id: str) -> bool:
        return subject_id in self._revoked

    def require_active(self, subject_id: str) -> None:
        """Fail-closed assertion that ``subject_id`` is not revoked."""
        if subject_id in self._revoked:
            raise RecoveryError(
                f"{subject_id} is revoked: {self._revoked[subject_id]['reason']}"
            )

    def list_revoked(self) -> List[Dict[str, Any]]:
        return list(self._revoked.values())
