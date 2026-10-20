"""Enhancement #1 — Smart-account / account-abstraction (AA) layer.

A machine-readable wallet policy that authorizes user operations against an
account: m-of-n owner signatures, an optional target allowlist, and an optional
rolling-window spending limit. Signature *validity* is delegated to an injected
checker (the real key material lives in the signing layer, never here).

Fail-closed:
* a signer that is not an owner does not count toward the threshold;
* fewer than the required distinct valid owner signatures → denied;
* a target outside the allowlist (when set) → denied;
* an operation that breaches the rolling spending limit → denied and NOT
  recorded against the limit.
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Deque, FrozenSet, List, Optional, Tuple

from .errors import SovereignCoreError


class SmartAccountError(SovereignCoreError):
    code = "SMART_ACCOUNT_ERROR"
    category = "compliance"


@dataclass(frozen=True)
class SpendingLimit:
    window_seconds: int
    max_amount_minor: int

    def __post_init__(self) -> None:
        if self.window_seconds <= 0:
            raise SmartAccountError("window_seconds must be positive")
        if self.max_amount_minor <= 0:
            raise SmartAccountError("max_amount_minor must be positive")


@dataclass(frozen=True)
class AccountPolicy:
    account_id: str
    owners: FrozenSet[str]
    required_signatures: int
    allowlisted_targets: Optional[FrozenSet[str]] = None
    spending_limit: Optional[SpendingLimit] = None

    def __post_init__(self) -> None:
        if not self.account_id:
            raise SmartAccountError("account_id is required")
        if not self.owners:
            raise SmartAccountError("at least one owner is required")
        if not 1 <= self.required_signatures <= len(self.owners):
            raise SmartAccountError("required_signatures must be in [1, len(owners)]")
        if self.allowlisted_targets is not None and not self.allowlisted_targets:
            raise SmartAccountError("allowlisted_targets must be non-empty when set")


@dataclass(frozen=True)
class UserOperation:
    op_id: str
    account_id: str
    target: str
    amount_minor: int
    signers: FrozenSet[str]
    requested_at_epoch: int

    def signing_bytes(self) -> bytes:
        return (
            f"{self.op_id}|{self.account_id}|{self.target}|{self.amount_minor}"
        ).encode("utf-8")

    def __post_init__(self) -> None:
        if not self.op_id or not self.account_id or not self.target:
            raise SmartAccountError("op_id, account_id and target are required")
        if self.amount_minor < 0:
            raise SmartAccountError("amount_minor must be non-negative")
        if self.requested_at_epoch < 0:
            raise SmartAccountError("requested_at_epoch must be non-negative")


@dataclass(frozen=True)
class AuthResult:
    op_id: str
    authorized: bool
    valid_signers: Tuple[str, ...]
    reasons: List[str] = field(default_factory=list)


# SignatureChecker: (signer_id, message, op_id) -> bool.
SignatureChecker = Callable[[str, bytes, str], bool]


class SmartAccount:
    def __init__(
        self, policy: AccountPolicy, signature_checker: SignatureChecker
    ) -> None:
        if signature_checker is None:
            raise SmartAccountError(
                "a signature_checker must be injected (fail-closed)"
            )
        self._policy = policy
        self._check = signature_checker
        self._lock = threading.RLock()
        # (epoch, amount) records for the rolling spend window.
        self._spend: Deque[Tuple[int, int]] = deque()
        self._executed: set[str] = set()

    def authorize(self, op: UserOperation, *, now_epoch: int) -> AuthResult:
        if op.account_id != self._policy.account_id:
            return AuthResult(op.op_id, False, (), ["operation account mismatch"])

        with self._lock:
            reasons: List[str] = []
            if op.op_id in self._executed:
                return AuthResult(op.op_id, False, (), ["operation already executed"])

            valid = self._valid_owner_signers(op)
            if len(valid) < self._policy.required_signatures:
                reasons.append(
                    f"insufficient valid owner signatures: {len(valid)} < "
                    f"{self._policy.required_signatures}"
                )

            if self._policy.allowlisted_targets is not None:
                if op.target not in self._policy.allowlisted_targets:
                    reasons.append("target not in account allowlist")

            if self._policy.spending_limit is not None and op.amount_minor > 0:
                if not self._within_limit(op.amount_minor, now_epoch):
                    reasons.append("operation breaches rolling spending limit")

            if reasons:
                return AuthResult(op.op_id, False, valid, reasons)

            # Commit: record spend + mark executed.
            if op.amount_minor > 0 and self._policy.spending_limit is not None:
                self._spend.append((now_epoch, op.amount_minor))
            self._executed.add(op.op_id)
            return AuthResult(op.op_id, True, valid, ["authorized"])

    def _valid_owner_signers(self, op: UserOperation) -> Tuple[str, ...]:
        msg = op.signing_bytes()
        seen: List[str] = []
        for signer in op.signers:
            if signer not in self._policy.owners:
                continue
            if signer in seen:
                continue
            if self._check(signer, msg, op.op_id):
                seen.append(signer)
        return tuple(sorted(seen))

    def _within_limit(self, amount_minor: int, now_epoch: int) -> bool:
        limit = self._policy.spending_limit
        assert limit is not None
        cutoff = now_epoch - limit.window_seconds
        while self._spend and self._spend[0][0] <= cutoff:
            self._spend.popleft()
        window_total = sum(a for _, a in self._spend)
        return window_total + amount_minor <= limit.max_amount_minor
