"""Tests for the Genesis Block 07 constitution/governance module.

Covers services/shared/governance_constitution.py (E001-E004, E014, E016).
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
import governance_constitution as gc  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _signer(n: str) -> str:
    return koreid.mint("AGT", "GOV", {"signer": n}, when=FIXED)


def _charter() -> gc.MonetaryCharter:
    return gc.MonetaryCharter(unit="LIFE", max_supply=1_000_000, seigniorage_bps=250)


def _articles():
    return [
        gc.Article(1, "Sovereignty", "All authority roots at GENESIS-07."),
        gc.Article(2, "Fail-Closed", "No signature, no trust."),
    ]


def _constitution(signers=None):
    signers = signers or [_signer("a"), _signer("b")]
    return gc.anchor_constitution(_articles(), _charter(), signers, when=FIXED)


# ---- E001 constitution ----------------------------------------------------


def test_anchor_constitution_roots_at_genesis():
    c = _constitution()
    assert c.version == 1
    assert c.parent == koreid.GENESIS_ROOT
    assert c.kore_id.startswith("KID-CONST-GOV-")
    assert c.verify() is True


def test_constitution_deterministic():
    signers = [_signer("a"), _signer("b")]
    c1 = gc.anchor_constitution(_articles(), _charter(), signers, when=FIXED)
    c2 = gc.anchor_constitution(_articles(), _charter(), signers, when=FIXED)
    assert c1.kore_id == c2.kore_id


def test_constitution_tamper_detected():
    c = _constitution()
    tampered = gc.Constitution(
        version=c.version,
        articles=(gc.Article(1, "Hacked", "x"),),
        charter=c.charter,
        ratified_by=c.ratified_by,
        parent=c.parent,
        kore_id=c.kore_id,
        anchored_at=c.anchored_at,
    )
    assert tampered.verify() is False


def test_charter_validation():
    with pytest.raises(gc.ConstitutionError):
        gc.MonetaryCharter(unit="life", max_supply=1)  # not upper
    with pytest.raises(gc.ConstitutionError):
        gc.MonetaryCharter(unit="LIFE", max_supply=0)
    with pytest.raises(gc.ConstitutionError):
        gc.MonetaryCharter(unit="LIFE", max_supply=1, seigniorage_bps=20000)


def test_constitution_requires_koreid_ratifiers():
    with pytest.raises(koreid.KoreIdError):
        gc.anchor_constitution(_articles(), _charter(), ["not-a-koreid"], when=FIXED)


def test_duplicate_article_numbers_rejected():
    dup = [gc.Article(1, "a", "x"), gc.Article(1, "b", "y")]
    with pytest.raises(gc.ConstitutionError):
        gc.anchor_constitution(dup, _charter(), [_signer("a")], when=FIXED)


# ---- E002 enforcement kernel ---------------------------------------------


def test_kernel_allows_valid_mint():
    k = gc.ConstitutionKernel(_constitution())
    assert k.check({"op": "mint", "unit": "LIFE", "resulting_supply": 500_000}) is True


def test_kernel_blocks_supply_cap_breach():
    k = gc.ConstitutionKernel(_constitution())
    with pytest.raises(gc.InvariantViolation) as ei:
        k.check({"op": "mint", "unit": "LIFE", "resulting_supply": 2_000_000})
    assert ei.value.invariant_id == "CHARTER_SUPPLY_CAP"
    assert len(k.violations) == 1


def test_kernel_blocks_wrong_unit():
    k = gc.ConstitutionKernel(_constitution())
    with pytest.raises(gc.InvariantViolation):
        k.check({"op": "mint", "unit": "USD", "resulting_supply": 1})


def test_kernel_mint_without_supply_is_denied_fail_closed():
    k = gc.ConstitutionKernel(_constitution())
    with pytest.raises(gc.InvariantViolation):
        k.check({"op": "mint", "unit": "LIFE"})  # cannot prove -> deny


def test_kernel_report_only_records_without_raising():
    events = []
    k = gc.ConstitutionKernel(
        _constitution(), report_only=True, event_sink=lambda s, b: events.append((s, b))
    )
    assert (
        k.check({"op": "mint", "unit": "LIFE", "resulting_supply": 9_999_999}) is False
    )
    assert len(k.violations) == 1
    assert events and events[0][0] == "constitution.violation"


def test_kernel_custom_invariant_and_raising_predicate_denies():
    k = gc.ConstitutionKernel(_constitution())

    def _boom(action):
        raise RuntimeError("predicate exploded")

    k.register(gc.Invariant("BOOM", "raises", _boom))
    with pytest.raises(gc.InvariantViolation):
        k.check({"op": "noop"})


def test_kernel_rejects_unverified_constitution():
    c = _constitution()
    bad = gc.Constitution(
        version=c.version,
        articles=(gc.Article(9, "x", "y"),),
        charter=c.charter,
        ratified_by=c.ratified_by,
        parent=c.parent,
        kore_id=c.kore_id,
        anchored_at=c.anchored_at,
    )
    with pytest.raises(gc.ConstitutionError):
        gc.ConstitutionKernel(bad)


# ---- E003/E004/E014/E016 amendments --------------------------------------


class _Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, delta):
        self.t = self.t + delta


def _registry(signers=None):
    signers = signers or [_signer("a"), _signer("b"), _signer("c")]
    c = gc.anchor_constitution(_articles(), _charter(), signers, when=FIXED)
    clock = _Clock(FIXED)
    reg = gc.AmendmentRegistry(c, signers, clock=clock)
    return reg, signers, clock


def _propose(reg, signers, quorum=2, human=True):
    return reg.propose(
        signers[0],
        [gc.Article(1, "Amended", "new text")],
        _charter(),
        timelock=timedelta(days=1),
        quorum=quorum,
        human_oversight_required=human,
    )


def test_amendment_full_happy_path():
    reg, signers, clock = _registry()
    prior_id = reg.constitution.kore_id
    a = _propose(reg, signers)
    reg.approve(a.id, signers[0])
    reg.approve(a.id, signers[1])
    reg.human_acknowledge(a.id, signers[2])
    clock.advance(timedelta(days=1, seconds=1))
    new_c = reg.ratify(a.id)
    assert new_c.version == 2
    assert new_c.parent == prior_id
    assert new_c.verify()
    assert reg.get(a.id).status == "RATIFIED"
    # the registry's active constitution advances to the new one
    assert reg.constitution.kore_id == new_c.kore_id


def test_amendment_parent_links_prior_constitution():
    reg, signers, clock = _registry()
    prior_id = reg.constitution.kore_id
    a = _propose(reg, signers)
    reg.approve(a.id, signers[0])
    reg.approve(a.id, signers[1])
    reg.human_acknowledge(a.id, signers[2])
    clock.advance(timedelta(days=2))
    new_c = reg.ratify(a.id)
    assert new_c.parent == prior_id


def test_ratify_blocked_before_timelock():
    reg, signers, clock = _registry()
    a = _propose(reg, signers)
    reg.approve(a.id, signers[0])
    reg.approve(a.id, signers[1])
    reg.human_acknowledge(a.id, signers[2])
    with pytest.raises(gc.ConstitutionError, match="timelock"):
        reg.ratify(a.id)


def test_ratify_blocked_without_quorum():
    reg, signers, clock = _registry()
    a = _propose(reg, signers, quorum=3)
    reg.approve(a.id, signers[0])
    reg.human_acknowledge(a.id, signers[2])
    clock.advance(timedelta(days=2))
    with pytest.raises(gc.ConstitutionError, match="quorum"):
        reg.ratify(a.id)


def test_ratify_blocked_without_human_ack():
    reg, signers, clock = _registry()
    a = _propose(reg, signers, human=True)
    reg.approve(a.id, signers[0])
    reg.approve(a.id, signers[1])
    clock.advance(timedelta(days=2))
    with pytest.raises(gc.ConstitutionError, match="human"):
        reg.ratify(a.id)


def test_double_approve_rejected():
    reg, signers, clock = _registry()
    a = _propose(reg, signers)
    reg.approve(a.id, signers[0])
    with pytest.raises(gc.ConstitutionError):
        reg.approve(a.id, signers[0])


def test_non_signatory_cannot_propose_or_approve():
    reg, signers, clock = _registry()
    outsider = _signer("outsider")
    with pytest.raises(gc.ConstitutionError):
        reg.propose(
            outsider,
            [gc.Article(1, "x", "y")],
            _charter(),
            timelock=timedelta(days=1),
            quorum=1,
        )


def test_reject_amendment():
    reg, signers, clock = _registry()
    a = _propose(reg, signers)
    reg.reject(a.id, "no consensus")
    assert reg.get(a.id).status == "REJECTED"
    with pytest.raises(gc.ConstitutionError):
        reg.approve(a.id, signers[0])
