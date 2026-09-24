"""Enhancement #5 — Session-key framework.

Scoped, expiring delegation keys. A session key is granted narrow authority
(specific targets, a per-call amount cap, a validity window, and a maximum call
count) so a hot/automation key can act on an account without full owner
authority. Consuming a grant decrements its remaining call budget.

Fail-closed:
* an unknown, revoked, not-yet-valid, or expired key is denied;
* a target outside the grant's scope is denied;
* an amount above the per-call cap is denied;
* a grant with no remaining calls is denied.
A denied authorization never consumes a call from the budget.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Dict, FrozenSet

from .errors import SovereignCoreError


class SessionKeyError(SovereignCoreError):
    code = "SESSION_KEY_ERROR"
    category = "vault"


@dataclass(frozen=True)
class SessionKeyGrant:
    key_id: str
    account_id: str
    allowed_targets: FrozenSet[str]
    max_amount_minor: int
    not_before_epoch: int
    not_after_epoch: int
    max_calls: int

    def __post_init__(self) -> None:
        if not self.key_id or not self.account_id:
            raise SessionKeyError("key_id and account_id are required")
        if not self.allowed_targets:
            raise SessionKeyError("allowed_targets must be non-empty")
        if self.max_amount_minor <= 0:
            raise SessionKeyError("max_amount_minor must be positive")
        if self.not_after_epoch <= self.not_before_epoch:
            raise SessionKeyError("not_after_epoch must be after not_before_epoch")
        if self.max_calls < 1:
            raise SessionKeyError("max_calls must be >= 1")


@dataclass(frozen=True)
class SessionAuthResult:
    key_id: str
    authorized: bool
    remaining_calls: int
    reason: str


class SessionKeyRegistry:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._grants: Dict[str, SessionKeyGrant] = {}
        self._used: Dict[str, int] = {}
        self._revoked: set[str] = set()

    def grant(self, grant: SessionKeyGrant) -> None:
        with self._lock:
            if grant.key_id in self._grants:
                raise SessionKeyError(f"session key already granted: {grant.key_id}")
            self._grants[grant.key_id] = grant
            self._used[grant.key_id] = 0

    def revoke(self, key_id: str) -> None:
        with self._lock:
            self._revoked.add(key_id)

    def is_active(self, key_id: str, *, now_epoch: int) -> bool:
        with self._lock:
            g = self._grants.get(key_id)
            if g is None or key_id in self._revoked:
                return False
            return (
                g.not_before_epoch <= now_epoch < g.not_after_epoch
                and self._used[key_id] < g.max_calls
            )

    def remaining_calls(self, key_id: str) -> int:
        with self._lock:
            g = self._grants.get(key_id)
            if g is None:
                return 0
            return max(0, g.max_calls - self._used[key_id])

    def authorize(
        self, key_id: str, target: str, amount_minor: int, *, now_epoch: int
    ) -> SessionAuthResult:
        with self._lock:
            g = self._grants.get(key_id)
            if g is None:
                return SessionAuthResult(key_id, False, 0, "unknown session key")
            if key_id in self._revoked:
                return SessionAuthResult(key_id, False, 0, "session key revoked")

            remaining = g.max_calls - self._used[key_id]
            if now_epoch < g.not_before_epoch:
                return SessionAuthResult(key_id, False, remaining, "key not yet valid")
            if now_epoch >= g.not_after_epoch:
                return SessionAuthResult(key_id, False, remaining, "key expired")
            if target not in g.allowed_targets:
                return SessionAuthResult(
                    key_id, False, remaining, "target out of session scope"
                )
            if amount_minor <= 0:
                return SessionAuthResult(
                    key_id, False, remaining, "amount must be positive"
                )
            if amount_minor > g.max_amount_minor:
                return SessionAuthResult(
                    key_id, False, remaining, "amount exceeds per-call cap"
                )
            if remaining <= 0:
                return SessionAuthResult(key_id, False, 0, "no remaining calls")

            # Commit: consume one call.
            self._used[key_id] += 1
            return SessionAuthResult(
                key_id, True, g.max_calls - self._used[key_id], "authorized"
            )
