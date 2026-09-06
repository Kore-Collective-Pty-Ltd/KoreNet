"""Invariants of the autonomy latch.

Each test pins one property that, if it stopped holding, would let an autonomous
path act while the owner believed it was stopped.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from korenet_infrastructure.gates.autonomy_latch import (
    AutonomyHaltedError,
    AutonomyLatch,
    LatchState,
    LatchTransitionError,
    read_latch,
    require_autonomy,
)


def _latch(state: LatchState) -> AutonomyLatch:
    return AutonomyLatch(
        state=state,
        changed_at_utc=datetime(2026, 9, 6, tzinfo=timezone.utc),
        changed_by="test",
    )


class _FakeCursor:
    def __init__(self, row):
        self._row = row
        self.executed: list[str] = []

    def execute(self, query, params=None):
        self.executed.append(query)

    def fetchone(self):
        return self._row


# --- autonomy is enabled in exactly one state -------------------------------


@pytest.mark.parametrize(
    "state,expected",
    [
        (LatchState.DISARMED, False),
        (LatchState.ARMED, True),
        (LatchState.ACTIVATED, False),
    ],
)
def test_autonomy_enabled_only_when_armed(state, expected):
    assert _latch(state).autonomy_enabled is expected


def test_armed_is_the_only_state_that_may_act():
    _latch(LatchState.ARMED).assert_may_act("write")  # does not raise
    for state in (LatchState.DISARMED, LatchState.ACTIVATED):
        with pytest.raises(AutonomyHaltedError):
            _latch(state).assert_may_act("write")


# --- the ratchet ------------------------------------------------------------


def test_disarmed_to_armed_is_permitted():
    assert (
        _latch(LatchState.DISARMED)
        .transition_to(LatchState.ARMED, changed_by="owner")
        .state
        is LatchState.ARMED
    )


def test_armed_to_activated_is_permitted_and_disables_autonomy():
    after = _latch(LatchState.ARMED).transition_to(
        LatchState.ACTIVATED, changed_by="owner", reason="incident"
    )
    assert after.state is LatchState.ACTIVATED
    assert after.autonomy_enabled is False


def test_activated_to_disarmed_is_permitted():
    assert (
        _latch(LatchState.ACTIVATED)
        .transition_to(LatchState.DISARMED, changed_by="owner")
        .state
        is LatchState.DISARMED
    )


def test_armed_cannot_be_disarmed():
    """The whole point: no disarming while autonomy is running."""
    with pytest.raises(LatchTransitionError):
        _latch(LatchState.ARMED).transition_to(LatchState.DISARMED, changed_by="owner")


@pytest.mark.parametrize(
    "src,dst",
    [
        (LatchState.DISARMED, LatchState.ACTIVATED),
        (LatchState.ACTIVATED, LatchState.ARMED),
        (LatchState.DISARMED, LatchState.DISARMED),
        (LatchState.ARMED, LatchState.ARMED),
        (LatchState.ACTIVATED, LatchState.ACTIVATED),
    ],
)
def test_every_other_move_is_refused(src, dst):
    with pytest.raises(LatchTransitionError):
        _latch(src).transition_to(dst, changed_by="owner")


def test_only_three_transitions_exist_in_total():
    permitted = [
        (s, d) for s in LatchState for d in LatchState if _try_transition(s, d)
    ]
    assert permitted == [
        (LatchState.DISARMED, LatchState.ARMED),
        (LatchState.ARMED, LatchState.ACTIVATED),
        (LatchState.ACTIVATED, LatchState.DISARMED),
    ]


def _try_transition(src: LatchState, dst: LatchState) -> bool:
    try:
        _latch(src).transition_to(dst, changed_by="t")
        return True
    except LatchTransitionError:
        return False


# --- reading it -------------------------------------------------------------


def test_read_holds_a_share_lock_for_the_callers_transaction():
    cur = _FakeCursor(("ARMED", datetime.now(timezone.utc), "owner", None))
    read_latch(cur)
    assert "FOR SHARE" in cur.executed[0]


def test_absent_row_reads_as_halted_not_as_permission():
    with pytest.raises(AutonomyHaltedError):
        read_latch(_FakeCursor(None))


def test_require_autonomy_returns_the_latch_when_armed():
    cur = _FakeCursor(("ARMED", datetime.now(timezone.utc), "owner", None))
    assert require_autonomy(cur, "insert").state is LatchState.ARMED


@pytest.mark.parametrize("state", ["DISARMED", "ACTIVATED"])
def test_require_autonomy_refuses_when_not_armed(state):
    cur = _FakeCursor((state, datetime.now(timezone.utc), "owner", None))
    with pytest.raises(AutonomyHaltedError):
        require_autonomy(cur, "insert")
