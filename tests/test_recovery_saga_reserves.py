"""Tests for hardening tier: social recovery/revocation (E066/E067),
saga orchestration (E090), and Merkle proof-of-reserves (E075/E076).

Covers services/shared/social_recovery.py, saga_orchestrator.py, proof_of_reserves.py.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
import proof_of_reserves as por  # noqa: E402
import saga_orchestrator as so  # noqa: E402
import social_recovery as sr  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _kid(n: str) -> str:
    return koreid.mint("AGT", "GOV", {"e": n}, when=FIXED)


class _Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, d):
        self.t = self.t + d


# ---- social recovery (E066) -----------------------------------------------


def _recovery(clock=None):
    clock = clock or (lambda: FIXED)
    acct = _kid("owner")
    gs = [_kid("g1"), _kid("g2"), _kid("g3")]
    return sr.GuardianRecovery(acct, gs, 2, clock=clock), acct, gs


def test_recovery_happy_path():
    rec, acct, gs = _recovery()
    req = rec.initiate("new-pubkey")
    rec.approve(req.id, gs[0])
    with pytest.raises(sr.RecoveryError, match="threshold not met"):
        rec.finalize(req.id)
    rec.approve(req.id, gs[1])
    key = rec.finalize(req.id)
    assert key == "new-pubkey"
    assert rec.active_key == "new-pubkey"
    assert rec.get(req.id).status == "RECOVERED"


def test_recovery_non_guardian_rejected():
    rec, acct, gs = _recovery()
    req = rec.initiate("k")
    with pytest.raises(sr.RecoveryError, match="not a registered guardian"):
        rec.approve(req.id, _kid("stranger"))


def test_recovery_window_expiry():
    clock = _Clock(FIXED)
    rec, acct, gs = _recovery(clock)
    req = rec.initiate("k", window=timedelta(hours=1))
    clock.advance(timedelta(hours=2))
    with pytest.raises(sr.RecoveryError, match="expired"):
        rec.approve(req.id, gs[0])


def test_recovery_threshold_validation():
    acct = _kid("owner")
    gs = [_kid("g1"), _kid("g2")]
    with pytest.raises(sr.RecoveryError, match="threshold"):
        sr.GuardianRecovery(acct, gs, 5, clock=lambda: FIXED)


def test_recovery_account_not_own_guardian():
    acct = _kid("owner")
    with pytest.raises(sr.RecoveryError, match="own guardian"):
        sr.GuardianRecovery(acct, [acct, _kid("g2")], 1, clock=lambda: FIXED)


def test_recovery_double_approve_rejected():
    rec, acct, gs = _recovery()
    req = rec.initiate("k")
    rec.approve(req.id, gs[0])
    with pytest.raises(sr.RecoveryError, match="already approved"):
        rec.approve(req.id, gs[0])


# ---- revocation registry (E067) -------------------------------------------


def test_revocation_fail_closed():
    reg = sr.RevocationRegistry(clock=lambda: FIXED)
    subj = _kid("cred")
    assert reg.is_revoked(subj) is False
    reg.require_active(subj)  # no raise
    reg.revoke(subj, "compromised")
    assert reg.is_revoked(subj) is True
    with pytest.raises(sr.RecoveryError, match="revoked"):
        reg.require_active(subj)


def test_revocation_requires_reason():
    reg = sr.RevocationRegistry(clock=lambda: FIXED)
    with pytest.raises(sr.RecoveryError, match="reason"):
        reg.revoke(_kid("x"), "")


# ---- saga orchestration (E090) --------------------------------------------


def test_saga_commits_all_steps():
    log = []
    saga = so.Saga("payment-flow", clock=lambda: FIXED)
    saga.add_step(
        "debit", lambda: log.append("debit"), lambda: log.append("undo-debit")
    )
    saga.add_step(
        "credit", lambda: log.append("credit"), lambda: log.append("undo-credit")
    )
    result = saga.run("corr-1")
    assert result.status == "COMMITTED"
    assert log == ["debit", "credit"]


def test_saga_compensates_on_failure():
    log = []

    def _boom():
        raise RuntimeError("credit failed")

    saga = so.Saga("payment-flow", clock=lambda: FIXED)
    saga.add_step(
        "debit", lambda: log.append("debit"), lambda: log.append("undo-debit")
    )
    saga.add_step("credit", _boom, lambda: log.append("undo-credit"))
    with pytest.raises(so.SagaError) as ei:
        saga.run("corr-1")
    assert ei.value.compensated is True
    # debit ran, credit failed, debit compensated in reverse
    assert log == ["debit", "undo-debit"]


def test_saga_compensates_reverse_order():
    log = []
    saga = so.Saga("multi", clock=lambda: FIXED)
    saga.add_step("a", lambda: log.append("a"), lambda: log.append("undo-a"))
    saga.add_step("b", lambda: log.append("b"), lambda: log.append("undo-b"))
    saga.add_step(
        "c", lambda: (_ for _ in ()).throw(RuntimeError("c fail")), lambda: None
    )
    with pytest.raises(so.SagaError):
        saga.run("c1")
    # a, b completed; compensated b then a
    assert log == ["a", "b", "undo-b", "undo-a"]


def test_saga_duplicate_step_rejected():
    saga = so.Saga("s", clock=lambda: FIXED)
    saga.add_step("x", lambda: None)
    with pytest.raises(so.SagaError, match="duplicate"):
        saga.add_step("x", lambda: None)


def test_saga_no_steps_rejected():
    saga = so.Saga("s", clock=lambda: FIXED)
    with pytest.raises(so.SagaError, match="no steps"):
        saga.run("c1")


# ---- Merkle proof-of-reserves (E075 / E076) -------------------------------


def test_merkle_root_deterministic():
    t1 = por.MerkleTree(["a", "b", "c", "d"])
    t2 = por.MerkleTree(["a", "b", "c", "d"])
    assert t1.root == t2.root


def test_merkle_inclusion_proof():
    leaves = ["a", "b", "c", "d", "e"]
    tree = por.MerkleTree(leaves)
    for i, leaf in enumerate(leaves):
        proof = tree.proof(i)
        assert por.MerkleTree.verify(leaf, i, proof, tree.root) is True


def test_merkle_wrong_leaf_fails():
    tree = por.MerkleTree(["a", "b", "c"])
    proof = tree.proof(0)
    assert por.MerkleTree.verify("z", 0, proof, tree.root) is False


def test_proof_of_reserves_solvent():
    a, b, c = _kid("a"), _kid("b"), _kid("c")
    por_obj = por.ProofOfReserves({a: "100.00", b: "50.00", c: "25.00"})
    att = por_obj.attest("200.00")
    assert att["solvent"] is True
    assert Decimal(att["liabilities"]) == Decimal("175.00")


def test_proof_of_reserves_insolvent_raises():
    a = _kid("a")
    por_obj = por.ProofOfReserves({a: "100.00"})
    with pytest.raises(por.MerkleError, match="INSOLVENT"):
        por_obj.attest("50.00")


def test_holder_proof_verifies():
    a, b, c = _kid("a"), _kid("b"), _kid("c")
    por_obj = por.ProofOfReserves({a: "100.00", b: "50.00", c: "25.00"})
    hp = por_obj.holder_proof(b)
    assert por.ProofOfReserves.verify_holder(hp) is True
    # tamper the balance -> verification fails
    hp["leaf"]["balance"] = "999.00"
    assert por.ProofOfReserves.verify_holder(hp) is False


def test_proof_of_reserves_requires_koreid():
    with pytest.raises(koreid.KoreIdError):
        por.ProofOfReserves({"not-a-koreid": "10.00"})


def test_proof_of_reserves_negative_balance_rejected():
    a = _kid("a")
    with pytest.raises(por.MerkleError, match="non-negative"):
        por.ProofOfReserves({a: "-5.00"})
