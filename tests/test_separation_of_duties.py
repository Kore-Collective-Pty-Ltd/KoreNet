"""Tests for Separation-of-Duties Enforcement (Enhancement #28, Rank 8).

Covers services/shared/separation_of_duties.py: toxic-combination blocking (propose /
approve / execute), non-mutating check, execution-time re-check (TOCTOU), custom rules
+ scopes, fail-closed break-glass (quorum + justification), introspection, and KoreID
hash-chain integrity.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import separation_of_duties as sod  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


# -- default propose/approve/execute rule --------------------------------------


def test_distinct_actors_ok():
    s = sod.SeparationOfDuties()
    s.record_duty("wf-1", "alice", "propose", when=FIXED)
    s.record_duty("wf-1", "bob", "approve", when=FIXED)
    s.record_duty("wf-1", "carol", "execute", when=FIXED)
    assert s.duties_of("wf-1", "alice") == ["propose"]
    assert s.actors_for_duty("wf-1", "approve") == ["bob"]


def test_proposer_cannot_approve():
    s = sod.SeparationOfDuties()
    s.record_duty("wf-2", "alice", "propose", when=FIXED)
    with pytest.raises(sod.SoDViolation):
        s.record_duty("wf-2", "alice", "approve", when=FIXED)


def test_approver_cannot_execute():
    s = sod.SeparationOfDuties()
    s.record_duty("wf-3", "bob", "approve", when=FIXED)
    with pytest.raises(sod.SoDViolation):
        s.record_duty("wf-3", "bob", "execute", when=FIXED)


def test_same_duty_twice_is_not_a_conflict():
    s = sod.SeparationOfDuties()
    s.record_duty("wf-4", "bob", "approve", when=FIXED)
    # recording the SAME duty again is idempotent, not a toxic combination
    s.record_duty("wf-4", "bob", "approve", when=FIXED)
    assert s.duties_of("wf-4", "bob") == ["approve"]


# -- non-mutating check --------------------------------------------------------


def test_check_does_not_mutate():
    s = sod.SeparationOfDuties()
    s.record_duty("wf-5", "alice", "propose", when=FIXED)
    ok, reason = s.check("wf-5", "alice", "approve")
    assert ok is False
    assert "SoD conflict" in reason
    # check must not have recorded anything
    assert s.duties_of("wf-5", "alice") == ["propose"]


def test_check_ok_for_new_actor():
    s = sod.SeparationOfDuties()
    ok, reason = s.check("wf-6", "dave", "execute")
    assert ok is True
    assert reason == "ok"


# -- execution-time re-check (TOCTOU) ------------------------------------------


def test_verify_execution_blocks_proposer():
    s = sod.SeparationOfDuties()
    s.record_duty("wf-7", "alice", "propose", when=FIXED)
    assert s.verify_execution("wf-7", "alice") is False
    assert s.verify_execution("wf-7", "carol") is True


# -- custom rules + scope ------------------------------------------------------


def test_custom_rule_and_scope():
    rule = sod.SoDRule(
        rule_id="maker-checker",
        incompatible_duties=frozenset({"maker", "checker"}),
        scope="payment",
    )
    s = sod.SeparationOfDuties(rules=[rule])
    s.record_duty("wf-8", "alice", "maker", scope="payment", when=FIXED)
    with pytest.raises(sod.SoDViolation):
        s.record_duty("wf-8", "alice", "checker", scope="payment", when=FIXED)


def test_rule_requires_two_duties():
    with pytest.raises(sod.SoDError):
        sod.SoDRule(rule_id="bad", incompatible_duties=frozenset({"only"}))


def test_add_duplicate_rule_rejected():
    s = sod.SeparationOfDuties()
    with pytest.raises(sod.SoDError):
        s.add_rule(sod.DEFAULT_PROPOSE_APPROVE_EXECUTE)


# -- break-glass (fail-closed) -------------------------------------------------


def test_break_glass_requires_quorum():
    s = sod.SeparationOfDuties()
    s.record_duty("wf-9", "alice", "propose", when=FIXED)
    # one approver is not enough
    with pytest.raises(sod.SoDError):
        s.break_glass(
            "wf-9", "alice", "approve", "urgent incident", ["bob"], when=FIXED
        )


def test_break_glass_excludes_acting_subject():
    s = sod.SeparationOfDuties()
    s.record_duty("wf-10", "alice", "propose", when=FIXED)
    # approvers that include the acting subject don't count toward quorum
    with pytest.raises(sod.SoDError):
        s.break_glass(
            "wf-10", "alice", "approve", "urgent", ["alice", "bob"], when=FIXED
        )


def test_break_glass_requires_justification():
    s = sod.SeparationOfDuties()
    with pytest.raises(sod.SoDError):
        s.break_glass("wf-11", "alice", "approve", "   ", ["bob", "carol"], when=FIXED)


def test_break_glass_succeeds_with_quorum_and_records_override():
    s = sod.SeparationOfDuties()
    s.record_duty("wf-12", "alice", "propose", when=FIXED)
    anchor = s.break_glass(
        "wf-12", "alice", "approve", "sev-1 incident", ["bob", "carol"], when=FIXED
    )
    assert anchor
    assert "approve" in s.duties_of("wf-12", "alice")
    ov = s.overrides("wf-12")
    assert len(ov) == 1
    assert ov[0]["approvers"] == ["bob", "carol"]
    assert ov[0]["justification"] == "sev-1 incident"


# -- audit chain ---------------------------------------------------------------


def test_chain_verifies_including_blocked_conflict():
    s = sod.SeparationOfDuties()
    s.record_duty("wf-13", "alice", "propose", when=FIXED)
    with pytest.raises(sod.SoDViolation):
        s.record_duty("wf-13", "alice", "approve", when=FIXED)  # anchors a block
    s.record_duty("wf-13", "bob", "approve", when=FIXED)
    assert s.verify_chain() is True
    # duty_recorded + conflict_blocked + duty_recorded
    assert len(s.audit_log()) == 3


def test_missing_inputs_raise():
    s = sod.SeparationOfDuties()
    with pytest.raises(sod.SoDError):
        s.record_duty("", "alice", "propose")
