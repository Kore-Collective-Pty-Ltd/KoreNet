"""Enhancement #29 — declarative escrow condition DSL.

A tiny, fail-closed escrow rule engine. An ``EscrowContract`` holds an ordered
set of conditions that ALL must pass (logical AND) for release. The default
state is *locked* — an escrow with no satisfiable path stays locked and, once
past its deadline, becomes refundable.

Supported conditions (each is a small immutable value object with a ``check``):

  * ``DeadlineBefore(deadline_epoch)`` — release only strictly before the
    deadline; after it, the escrow is refundable instead.
  * ``ApprovalQuorum(required, authorized)`` — at least ``required`` *distinct*
    approvals drawn from the ``authorized`` set (unknown/duplicate approvers do
    not count).
  * ``HashLock(digest_hex)`` — a preimage whose SHA-256 equals ``digest_hex``
    must be presented.

Fail-closed:
  * any unmet condition → not released (reasons enumerated, never partial);
  * refund only after the deadline (or immediately if no deadline and no path).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import FrozenSet, List, Optional, Tuple

from .errors import SovereignCoreError


class EscrowError(SovereignCoreError):
    code = "ESCROW_ERROR"
    category = "settlement"


@dataclass(frozen=True)
class ReleaseContext:
    now_epoch: int
    approvals: FrozenSet[str] = frozenset()
    preimage: Optional[bytes] = None


@dataclass(frozen=True)
class DeadlineBefore:
    deadline_epoch: int

    def check(self, ctx: ReleaseContext) -> Tuple[bool, str]:
        if ctx.now_epoch < self.deadline_epoch:
            return True, ""
        return False, f"past deadline {self.deadline_epoch}"


@dataclass(frozen=True)
class ApprovalQuorum:
    required: int
    authorized: FrozenSet[str]

    def __post_init__(self) -> None:
        if self.required <= 0:
            raise EscrowError("required approvals must be positive")
        if not self.authorized:
            raise EscrowError("authorized approver set must be non-empty")
        if self.required > len(self.authorized):
            raise EscrowError("required exceeds number of authorized approvers")

    def check(self, ctx: ReleaseContext) -> Tuple[bool, str]:
        valid = {a for a in ctx.approvals if a in self.authorized}
        if len(valid) >= self.required:
            return True, ""
        return False, f"quorum not met ({len(valid)}/{self.required})"


@dataclass(frozen=True)
class HashLock:
    digest_hex: str

    def __post_init__(self) -> None:
        if len(self.digest_hex) != 64:
            raise EscrowError("digest_hex must be a 64-char SHA-256 hex digest")
        int(self.digest_hex, 16)  # raises ValueError if not hex

    def check(self, ctx: ReleaseContext) -> Tuple[bool, str]:
        if ctx.preimage is None:
            return False, "hash-lock preimage not presented"
        got = hashlib.sha256(ctx.preimage).hexdigest()
        if got == self.digest_hex.lower():
            return True, ""
        return False, "hash-lock preimage mismatch"


@dataclass(frozen=True)
class ReleaseVerdict:
    escrow_id: str
    released: bool
    unmet: Tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "escrow_id": self.escrow_id,
            "released": self.released,
            "unmet": list(self.unmet),
        }


class EscrowContract:
    def __init__(self, escrow_id: str, conditions: List[object]) -> None:
        if not escrow_id:
            raise EscrowError("escrow_id is required")
        if not conditions:
            raise EscrowError("an escrow needs at least one condition (fail-closed)")
        for c in conditions:
            if not hasattr(c, "check"):
                raise EscrowError(f"condition {c!r} has no check()")
        self.escrow_id = escrow_id
        self._conditions: Tuple[object, ...] = tuple(conditions)

    def evaluate(self, ctx: ReleaseContext) -> ReleaseVerdict:
        unmet: List[str] = []
        for c in self._conditions:
            ok, reason = c.check(ctx)  # type: ignore[attr-defined]
            if not ok:
                unmet.append(reason)
        return ReleaseVerdict(
            escrow_id=self.escrow_id,
            released=not unmet,
            unmet=tuple(unmet),
        )

    def is_refundable(self, now_epoch: int) -> bool:
        """Refundable once every deadline has passed.

        If the contract has no deadline condition it is never auto-refundable
        (fail-closed — funds stay escrowed until conditions are met).
        """
        deadlines = [
            c.deadline_epoch for c in self._conditions if isinstance(c, DeadlineBefore)
        ]
        if not deadlines:
            return False
        return now_epoch >= max(deadlines)
