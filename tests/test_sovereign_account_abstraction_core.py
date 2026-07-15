"""Tests for the Phase-3 account-abstraction sovereign-core modules.

Covers #1 smart-account / AA layer, #5 session-key framework, and
#4 gas abstraction / sponsorship.
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    AccountPolicy,
    GasSponsor,
    GasSponsorError,
    SessionKeyError,
    SessionKeyGrant,
    SessionKeyRegistry,
    SmartAccount,
    SmartAccountError,
    SpendingLimit,
    SponsorPolicy,
    UserOperation,
)

# --------------------------------------------------------------------------- #
# #1 Smart-account / AA layer
# --------------------------------------------------------------------------- #


# Accept any signer whose id starts with "good" as a valid signature.
def _checker(signer_id, message, op_id):
    return signer_id.startswith("good")


def _policy(**kw) -> AccountPolicy:
    base = dict(
        account_id="acct1",
        owners=frozenset({"good_alice", "good_bob", "good_carol"}),
        required_signatures=2,
    )
    base.update(kw)
    return AccountPolicy(**base)


def _op(
    op_id="op1", target="dst", amount=0, signers=("good_alice", "good_bob"), epoch=100
):
    return UserOperation(
        op_id=op_id,
        account_id="acct1",
        target=target,
        amount_minor=amount,
        signers=frozenset(signers),
        requested_at_epoch=epoch,
    )


def test_two_of_three_authorized():
    acc = SmartAccount(_policy(), _checker)
    r = acc.authorize(_op(), now_epoch=100)
    assert r.authorized
    assert r.valid_signers == ("good_alice", "good_bob")


def test_insufficient_signatures_denied():
    acc = SmartAccount(_policy(), _checker)
    r = acc.authorize(_op(signers=("good_alice",)), now_epoch=100)
    assert not r.authorized
    assert any("insufficient" in x for x in r.reasons)


def test_non_owner_signer_ignored():
    acc = SmartAccount(_policy(), _checker)
    # good_alice is an owner; good_stranger is valid-signature but not an owner
    r = acc.authorize(_op(signers=("good_alice", "good_stranger")), now_epoch=100)
    assert not r.authorized  # only 1 owner signature counts


def test_invalid_signature_ignored():
    acc = SmartAccount(_policy(), _checker)
    # bad_bob fails the checker
    r = acc.authorize(_op(signers=("good_alice", "bad_bob")), now_epoch=100)
    assert not r.authorized


def test_target_allowlist_enforced():
    acc = SmartAccount(_policy(allowlisted_targets=frozenset({"ok"})), _checker)
    assert not acc.authorize(_op(op_id="o1", target="evil"), now_epoch=100).authorized
    assert acc.authorize(_op(op_id="o2", target="ok"), now_epoch=100).authorized


def test_rolling_spending_limit():
    acc = SmartAccount(
        _policy(
            spending_limit=SpendingLimit(window_seconds=3600, max_amount_minor=1000)
        ),
        _checker,
    )
    assert acc.authorize(_op(op_id="a", amount=600), now_epoch=100).authorized
    assert acc.authorize(_op(op_id="b", amount=400), now_epoch=200).authorized
    # third would exceed 1000 within window -> denied
    r = acc.authorize(_op(op_id="c", amount=100), now_epoch=300)
    assert not r.authorized
    assert any("spending limit" in x for x in r.reasons)


def test_spending_limit_window_rolls_off():
    acc = SmartAccount(
        _policy(
            spending_limit=SpendingLimit(window_seconds=100, max_amount_minor=1000)
        ),
        _checker,
    )
    assert acc.authorize(_op(op_id="a", amount=900), now_epoch=100).authorized
    # far in the future the earlier spend has rolled off
    assert acc.authorize(_op(op_id="b", amount=900), now_epoch=1000).authorized


def test_denied_op_not_charged_against_limit():
    acc = SmartAccount(
        _policy(
            allowlisted_targets=frozenset({"ok"}),
            spending_limit=SpendingLimit(window_seconds=3600, max_amount_minor=1000),
        ),
        _checker,
    )
    # denied by allowlist; must not consume limit
    acc.authorize(_op(op_id="a", target="evil", amount=800), now_epoch=100)
    assert acc.authorize(
        _op(op_id="b", target="ok", amount=1000), now_epoch=110
    ).authorized


def test_replay_same_op_denied():
    acc = SmartAccount(_policy(), _checker)
    assert acc.authorize(_op(op_id="dup"), now_epoch=100).authorized
    assert not acc.authorize(_op(op_id="dup"), now_epoch=100).authorized


def test_missing_checker_rejected():
    with pytest.raises(SmartAccountError):
        SmartAccount(_policy(), None)  # type: ignore[arg-type]


def test_required_signatures_out_of_range_rejected():
    with pytest.raises(SmartAccountError):
        AccountPolicy(account_id="a", owners=frozenset({"x"}), required_signatures=2)


# --------------------------------------------------------------------------- #
# #5 Session-key framework
# --------------------------------------------------------------------------- #


def _grant(**kw) -> SessionKeyGrant:
    base = dict(
        key_id="sk1",
        account_id="acct1",
        allowed_targets=frozenset({"dexA", "dexB"}),
        max_amount_minor=1000,
        not_before_epoch=100,
        not_after_epoch=200,
        max_calls=3,
    )
    base.update(kw)
    return SessionKeyGrant(**base)


def test_session_key_authorizes_and_consumes():
    reg = SessionKeyRegistry()
    reg.grant(_grant())
    r = reg.authorize("sk1", "dexA", 500, now_epoch=150)
    assert r.authorized
    assert r.remaining_calls == 2


def test_session_key_call_budget_exhausts():
    reg = SessionKeyRegistry()
    reg.grant(_grant(max_calls=2))
    reg.authorize("sk1", "dexA", 100, now_epoch=150)
    reg.authorize("sk1", "dexA", 100, now_epoch=150)
    r = reg.authorize("sk1", "dexA", 100, now_epoch=150)
    assert not r.authorized
    assert r.reason == "no remaining calls"


def test_session_key_expiry():
    reg = SessionKeyRegistry()
    reg.grant(_grant())
    assert not reg.authorize("sk1", "dexA", 100, now_epoch=250).authorized
    assert not reg.authorize("sk1", "dexA", 100, now_epoch=50).authorized


def test_session_key_scope_and_cap():
    reg = SessionKeyRegistry()
    reg.grant(_grant())
    assert not reg.authorize("sk1", "evil", 100, now_epoch=150).authorized
    assert not reg.authorize("sk1", "dexA", 5000, now_epoch=150).authorized


def test_session_key_revoke():
    reg = SessionKeyRegistry()
    reg.grant(_grant())
    reg.revoke("sk1")
    r = reg.authorize("sk1", "dexA", 100, now_epoch=150)
    assert not r.authorized
    assert r.reason == "session key revoked"


def test_session_key_unknown():
    reg = SessionKeyRegistry()
    assert not reg.authorize("ghost", "dexA", 100, now_epoch=150).authorized


def test_denied_authorize_does_not_consume_call():
    reg = SessionKeyRegistry()
    reg.grant(_grant(max_calls=1))
    reg.authorize("sk1", "evil", 100, now_epoch=150)  # denied (scope)
    assert reg.remaining_calls("sk1") == 1
    assert reg.authorize("sk1", "dexA", 100, now_epoch=150).authorized


def test_invalid_grant_window_rejected():
    with pytest.raises(SessionKeyError):
        _grant(not_before_epoch=200, not_after_epoch=100)


# --------------------------------------------------------------------------- #
# #4 Gas abstraction / sponsorship
# --------------------------------------------------------------------------- #


def _sponsor(**kw) -> GasSponsor:
    base = dict(
        sponsor_id="sp1",
        global_budget_minor=10_000,
        per_account_budget_minor=3_000,
        max_single_op_minor=1_000,
    )
    base.update(kw)
    return GasSponsor(SponsorPolicy(**base))


def test_sponsor_charges_both_budgets():
    sp = _sponsor()
    r = sp.sponsor("acct1", 500)
    assert r.sponsored
    assert r.charged_minor == 500
    assert sp.remaining_global() == 9_500
    assert sp.remaining_for_account("acct1") == 2_500


def test_per_op_cap_enforced():
    sp = _sponsor()
    r = sp.sponsor("acct1", 2_000)
    assert not r.sponsored
    assert "per-operation cap" in r.reason


def test_per_account_budget_exhausts():
    sp = _sponsor()
    sp.sponsor("acct1", 1_000)
    sp.sponsor("acct1", 1_000)
    sp.sponsor("acct1", 1_000)  # account budget now 0
    r = sp.sponsor("acct1", 1_000)
    assert not r.sponsored
    assert "per-account" in r.reason


def test_global_budget_exhausts():
    sp = _sponsor(per_account_budget_minor=10_000, global_budget_minor=1_500)
    sp.sponsor("acct1", 1_000)
    r = sp.sponsor("acct2", 1_000)  # only 500 global left
    assert not r.sponsored
    assert "global budget" in r.reason


def test_account_allowlist_enforced():
    sp = _sponsor(allowlisted_accounts=frozenset({"acct1"}))
    assert sp.sponsor("acct1", 100).sponsored
    r = sp.sponsor("acct2", 100)
    assert not r.sponsored
    assert "allowlist" in r.reason


def test_denied_sponsorship_not_charged():
    sp = _sponsor()
    sp.sponsor("acct1", 2_000)  # denied by per-op cap
    assert sp.remaining_global() == 10_000
    assert sp.remaining_for_account("acct1") == 3_000


def test_non_positive_cost_rejected():
    sp = _sponsor()
    assert not sp.sponsor("acct1", 0).sponsored


def test_invalid_policy_rejected():
    with pytest.raises(GasSponsorError):
        SponsorPolicy(
            sponsor_id="sp",
            global_budget_minor=0,
            per_account_budget_minor=100,
            max_single_op_minor=10,
        )
