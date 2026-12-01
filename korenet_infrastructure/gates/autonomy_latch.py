"""Autonomy latch — the single value every autonomous function reads before it acts.

The latch is read directly from PostgreSQL inside the caller's own transaction.
Not an HTTP call, not a config binding, not an environment variable, not a cached
snapshot handed in by the caller. A path that reads it this way cannot act on a
value that has drifted from the one the owner set.

State machine, deliberately a one-way ratchet::

    DISARMED --(enable autonomy)--> ARMED --(activate)--> ACTIVATED
                                      |
                                      X   ARMED -> DISARMED is forbidden

``ARMED`` *is* "autonomy is on". They are not two flags that can disagree, which
is the failure this module exists to remove: a stored ``armed`` boolean can drift
away from whether anything autonomous is actually running, and then the stop is
not primed at the moment it is needed.

Activation is what disables autonomy, so the only route back to ``DISARMED`` runs
through ``ACTIVATED`` — stop first, stand down deliberately afterwards.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Protocol


class LatchState(str, Enum):
    """Autonomy is enabled in exactly one state: ARMED."""

    DISARMED = "DISARMED"
    ARMED = "ARMED"
    ACTIVATED = "ACTIVATED"


# The complete set of permitted moves. ARMED -> DISARMED is absent on purpose:
# disarming while autonomous work is running is not a privileged operation, it is
# an unrepresentable one.
_PERMITTED: frozenset[tuple[LatchState, LatchState]] = frozenset(
    {
        (LatchState.DISARMED, LatchState.ARMED),
        (LatchState.ARMED, LatchState.ACTIVATED),
        (LatchState.ACTIVATED, LatchState.DISARMED),
    }
)


class LatchTransitionError(RuntimeError):
    """Raised for any move outside the permitted set."""


class AutonomyHaltedError(RuntimeError):
    """Raised when an autonomous function attempts to act while not ARMED."""

    def __init__(self, latch: "AutonomyLatch", action: str) -> None:
        self.latch = latch
        self.action = action
        super().__init__(
            f"Refused '{action}': autonomy latch is {latch.state.value}, "
            f"autonomous execution requires ARMED"
        )


@dataclass(frozen=True, slots=True)
class AutonomyLatch:
    state: LatchState
    changed_at_utc: datetime
    changed_by: str
    reason: str | None = None

    @property
    def autonomy_enabled(self) -> bool:
        return self.state is LatchState.ARMED

    def assert_may_act(self, action: str) -> None:
        """Fail closed unless autonomy is enabled."""
        if not self.autonomy_enabled:
            raise AutonomyHaltedError(self, action)

    def transition_to(
        self, target: LatchState, *, changed_by: str, reason: str | None = None
    ) -> "AutonomyLatch":
        if (self.state, target) not in _PERMITTED:
            raise LatchTransitionError(
                f"{self.state.value} -> {target.value} is not a permitted transition"
            )
        return AutonomyLatch(
            state=target,
            changed_at_utc=datetime.now(timezone.utc),
            changed_by=changed_by,
            reason=reason,
        )


class _Cursor(Protocol):
    def execute(self, query: str, params: Any = ...) -> Any: ...
    def fetchone(self) -> Any: ...


# FOR SHARE, not a plain read: it holds against a concurrent activation for the
# life of the caller's transaction, so a write cannot commit alongside a stop
# that was thrown while it was in flight.
_READ_SQL = """
SELECT state, changed_at_utc, changed_by, reason
FROM kore_control.autonomy_latch
WHERE id = 1
FOR SHARE
"""

# MSSQL equivalent — UPDLOCK+HOLDLOCK is the serializable-duration row lock.
_READ_SQL_MSSQL = """
SELECT state, changed_at_utc, changed_by, reason
FROM kore_control.autonomy_latch WITH (UPDLOCK, HOLDLOCK)
WHERE id = 1
"""


def read_latch(cursor: _Cursor, dialect: str = "postgres") -> AutonomyLatch:
    """Read the latch inside the caller's transaction.

    Pass the cursor already used for the work being gated. Reading on a separate
    connection reintroduces the race this is built to close. ``dialect`` selects
    the locking read: ``postgres`` (FOR SHARE) or ``mssql`` (UPDLOCK, HOLDLOCK).
    """
    cursor.execute(_READ_SQL_MSSQL if dialect == "mssql" else _READ_SQL)
    row = cursor.fetchone()
    if row is None:
        # No row means the control plane is not provisioned. Treat as halted:
        # an absent latch must never read as permission.
        raise AutonomyHaltedError(
            AutonomyLatch(
                state=LatchState.ACTIVATED,
                changed_at_utc=datetime.now(timezone.utc),
                changed_by="system",
                reason="autonomy_latch row absent",
            ),
            "read_latch",
        )
    return AutonomyLatch(
        state=LatchState(row[0]),
        changed_at_utc=row[1],
        changed_by=row[2],
        reason=row[3],
    )


def require_autonomy(
    cursor: _Cursor, action: str, dialect: str = "postgres"
) -> AutonomyLatch:
    """Read the latch and refuse unless ARMED. The call every gated path makes."""
    latch = read_latch(cursor, dialect)
    latch.assert_may_act(action)
    return latch
