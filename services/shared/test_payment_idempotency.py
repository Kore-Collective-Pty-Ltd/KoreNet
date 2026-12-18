"""Tests for services/shared/payment_idempotency.py — the promoted PaymentGuard.

W16-FABRIC-SHARED: the durable claim/finish guard moved here from the
gitignored ``Scripts/`` tree so library code (``korenet_infrastructure``)
can depend on it. These tests pin the fail-closed semantics:

  * identical (payment_id, instruction) after ``acknowledged`` => duplicate;
  * same payment_id + mutated instruction => PaymentConflict;
  * claimed-but-unfinished or ``indeterminate`` => indeterminate (never
    auto-resubmit);
  * ``rejected`` (definitive refusal) => safe retry;
  * the ``Scripts/payment_idempotency.py`` shim re-exports THIS module.
"""

from __future__ import annotations

import importlib.util
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import payment_idempotency as pi  # noqa: E402
import payment_truth as pt  # noqa: E402


INSTR = {"amount": "100.00", "currency": "USD", "rail": "ach"}


@pytest.fixture()
def guard(tmp_path):
    return pi.PaymentGuard(store_path=str(tmp_path / "idem.jsonl"))


def test_first_claim_proceeds_and_acknowledged_dedupes(guard):
    c = guard.claim("pay-1", INSTR, channel="test")
    assert c.status == "proceed"
    guard.finish("pay-1", INSTR, pi.STATUS_ACKNOWLEDGED, detail="HTTP 200")

    c2 = guard.claim("pay-1", INSTR, channel="test")
    assert c2.status == "duplicate"
    assert "do not resubmit" in c2.detail


def test_claimed_but_unfinished_is_indeterminate(guard):
    """Crash between claim and finish must block every later attempt."""
    assert guard.claim("pay-2", INSTR).status == "proceed"
    c = guard.claim("pay-2", INSTR)
    assert c.status == "indeterminate"


def test_mutated_instruction_same_payment_id_conflicts(guard):
    guard.claim("pay-3", INSTR)
    guard.finish("pay-3", INSTR, pi.STATUS_ACKNOWLEDGED)
    with pytest.raises(pi.PaymentConflict):
        guard.claim("pay-3", {**INSTR, "amount": "999.00"})


def test_indeterminate_outcome_blocks_resubmit(guard):
    guard.claim("pay-4", INSTR)
    guard.finish("pay-4", INSTR, pi.STATUS_INDETERMINATE, detail="HTTP 503")
    assert guard.claim("pay-4", INSTR).status == "indeterminate"


def test_rejected_outcome_allows_retry(guard):
    guard.claim("pay-5", INSTR)
    guard.finish("pay-5", INSTR, pi.STATUS_REJECTED, detail="HTTP 400")
    c = guard.claim("pay-5", INSTR)
    assert c.status == "proceed"


def test_claim_requires_payment_id(guard):
    with pytest.raises(pi.PaymentIdempotencyError):
        guard.claim("", INSTR)


def test_finish_rejects_invalid_outcome(guard):
    with pytest.raises(pi.PaymentIdempotencyError):
        guard.finish("pay-6", INSTR, "settled")


def test_durable_across_guard_instances(tmp_path):
    """A second PaymentGuard on the same store sees the first's records —
    the restart/failover case the guard exists for."""
    path = str(tmp_path / "idem.jsonl")
    g1 = pi.PaymentGuard(store_path=path)
    g1.claim("pay-7", INSTR)
    g1.finish("pay-7", INSTR, pi.STATUS_ACKNOWLEDGED)

    g2 = pi.PaymentGuard(store_path=path)
    assert g2.claim("pay-7", INSTR).status == "duplicate"


def test_payment_idempotency_runbook_markers(tmp_path):
    store = str(tmp_path / "idem.jsonl")
    idem = pi.PaymentIdempotency(runbook_id="rb-test", store_path=store)
    key = idem.key("seed-1", INSTR)
    idem.assert_not_executed(key)
    with pytest.raises(pi.PaymentAlreadyExecuted):
        idem.assert_not_executed(key)  # claimed-but-not-executed blocks
    marker = idem.record_executed(key, {"uetr": "x"})
    assert marker.startswith("rb-test:")
    with pytest.raises(pi.PaymentAlreadyExecuted):
        idem.assert_not_executed(key)

    # A definitively rejected dispatch frees the key for retry.
    key2 = idem.key("seed-2", INSTR)
    idem.assert_not_executed(key2)
    idem.record_rejected(key2, {"http": 400})
    idem.assert_not_executed(key2)  # does not raise


def test_scripts_shim_reexports_shared_module(tmp_path):
    """Scripts/payment_idempotency.py must resolve to THIS implementation."""
    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir, os.pardir))
    shim_path = os.path.join(repo, "Scripts", "payment_idempotency.py")
    if not os.path.isfile(shim_path):  # pragma: no cover - Scripts tree absent
        pytest.skip("Scripts/ tree not present")
    spec = importlib.util.spec_from_file_location(
        "_w16_scripts_idem_shim", shim_path
    )
    shim = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shim)
    # The shim must resolve to the canonical services/shared file — the
    # module object may be a distinct instance (loaded under a private
    # module name to avoid colliding with this shim's own import name),
    # so assert provenance and live semantics rather than object identity.
    assert os.path.realpath(shim._mod.__file__) == os.path.realpath(pi.__file__)
    assert shim.STATUS_ACKNOWLEDGED == pi.STATUS_ACKNOWLEDGED
    assert shim.STATUS_INDETERMINATE == pi.STATUS_INDETERMINATE
    assert shim.STATUS_REJECTED == pi.STATUS_REJECTED
    # Behavioural smoke: the re-exported guard enforces the same contract.
    sg = shim.PaymentGuard(store_path=str(tmp_path / "s.jsonl"))
    assert sg.claim("shim-pay", INSTR).status == "proceed"
    sg.finish("shim-pay", INSTR, shim.STATUS_ACKNOWLEDGED)
    assert sg.claim("shim-pay", INSTR).status == "duplicate"


def test_shared_module_self_sufficient_import(tmp_path, monkeypatch):
    """The shared module imports payment_truth from its own directory even
    when services/shared is not already on sys.path."""
    shared_dir = os.path.dirname(os.path.abspath(pi.__file__))
    monkeypatch.setattr(sys, "path", [p for p in sys.path if p != shared_dir])
    # Re-exec the module source in a fresh namespace to prove self-sufficiency.
    spec = importlib.util.spec_from_file_location(
        "_w16_fresh_shared_idem", os.path.join(shared_dir, "payment_idempotency.py")
    )
    fresh = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = fresh
    spec.loader.exec_module(fresh)
    assert fresh._pt is pt or fresh._pt is not None
    g = fresh.PaymentGuard(store_path=str(tmp_path / "fresh.jsonl"))
    assert g.claim("pay-x", INSTR).status == "proceed"
