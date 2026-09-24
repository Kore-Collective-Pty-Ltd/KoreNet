"""Tests for Phase-3 Wave 12 — authorization / disclosure cluster.

Covers:
  * #2  passkey / WebAuthn-style assertion verification (passkey_auth)
  * #29 declarative escrow condition DSL (escrow_dsl)
  * #31 selective disclosure of attributes (selective_disclosure)
"""

from __future__ import annotations

import hashlib

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    ApprovalQuorum,
    Claim,
    DeadlineBefore,
    EscrowContract,
    EscrowError,
    HashLock,
    PasskeyCredential,
    PasskeyError,
    PasskeyRegistry,
    ReleaseContext,
    SelectiveDisclosureCommitment,
    SelectiveDisclosureError,
)

# --------------------------------------------------------------------------- #
# #2 passkey / WebAuthn assertion
# --------------------------------------------------------------------------- #


def _accept(_cred, _challenge, _sig) -> bool:
    return True


def _reject(_cred, _challenge, _sig) -> bool:
    return False


def _registry() -> PasskeyRegistry:
    r = PasskeyRegistry()
    r.register_credential("cred1", "user-a", "kv://key/abc")
    return r


def test_register_and_verify_success():
    r = _registry()
    ch = r.issue_challenge("user-a", now_epoch=1000)
    res = r.verify_assertion("cred1", ch, b"sig", 1, 1001, _accept)
    assert res.verified is True
    assert res.new_sign_count == 1
    assert r.sign_count("cred1") == 1


def test_challenge_single_use():
    r = _registry()
    ch = r.issue_challenge("user-a", now_epoch=1000)
    assert r.verify_assertion("cred1", ch, b"s", 1, 1001, _accept).verified
    # reusing the same challenge must fail (consumed).
    res = r.verify_assertion("cred1", ch, b"s", 2, 1002, _accept)
    assert res.verified is False
    assert "challenge" in res.reason


def test_counter_must_increase_clone_detection():
    r = _registry()
    ch1 = r.issue_challenge("user-a", now_epoch=1000)
    assert r.verify_assertion("cred1", ch1, b"s", 5, 1001, _accept).verified
    ch2 = r.issue_challenge("user-a", now_epoch=1002)
    res = r.verify_assertion("cred1", ch2, b"s", 5, 1003, _accept)  # not > 5
    assert res.verified is False
    assert "counter" in res.reason
    # stored counter unchanged
    assert r.sign_count("cred1") == 5


def test_expired_challenge_fails_closed():
    r = _registry()
    ch = r.issue_challenge("user-a", now_epoch=1000, ttl_seconds=10)
    res = r.verify_assertion("cred1", ch, b"s", 1, 1020, _accept)
    assert res.verified is False
    assert "expired" in res.reason


def test_challenge_for_wrong_user_fails():
    r = _registry()
    r.register_credential("cred2", "user-b", "kv://key/def")
    ch = r.issue_challenge("user-b", now_epoch=1000)
    res = r.verify_assertion("cred1", ch, b"s", 1, 1001, _accept)  # cred1 is user-a
    assert res.verified is False
    assert "different user" in res.reason


def test_verifier_rejects():
    r = _registry()
    ch = r.issue_challenge("user-a", now_epoch=1000)
    res = r.verify_assertion("cred1", ch, b"s", 1, 1001, _reject)
    assert res.verified is False
    assert "verification failed" in res.reason


def test_verifier_none_fails_closed():
    r = _registry()
    ch = r.issue_challenge("user-a", now_epoch=1000)
    with pytest.raises(PasskeyError):
        r.verify_assertion("cred1", ch, b"s", 1, 1001, None)


def test_verifier_exception_fails_closed():
    r = _registry()
    ch = r.issue_challenge("user-a", now_epoch=1000)

    def boom(_c, _ch, _s):
        raise RuntimeError("hsm down")

    with pytest.raises(PasskeyError):
        r.verify_assertion("cred1", ch, b"s", 1, 1001, boom)


def test_unknown_credential_fails_closed():
    r = _registry()
    ch = r.issue_challenge("user-a", now_epoch=1000)
    with pytest.raises(PasskeyError):
        r.verify_assertion("ghost", ch, b"s", 1, 1001, _accept)


def test_duplicate_registration_rejected():
    r = _registry()
    with pytest.raises(PasskeyError):
        r.register_credential("cred1", "user-a", "kv://key/abc")


def test_credential_validation():
    with pytest.raises(PasskeyError):
        PasskeyCredential("", "u", "k")


# --------------------------------------------------------------------------- #
# #29 escrow DSL
# --------------------------------------------------------------------------- #


def test_escrow_release_all_conditions_met():
    preimage = b"secret"
    digest = hashlib.sha256(preimage).hexdigest()
    esc = EscrowContract(
        "e1",
        [
            DeadlineBefore(2000),
            ApprovalQuorum(2, frozenset({"alice", "bob", "carol"})),
            HashLock(digest),
        ],
    )
    ctx = ReleaseContext(
        now_epoch=1500,
        approvals=frozenset({"alice", "bob"}),
        preimage=preimage,
    )
    v = esc.evaluate(ctx)
    assert v.released is True
    assert v.unmet == ()


def test_escrow_quorum_not_met():
    esc = EscrowContract("e1", [ApprovalQuorum(2, frozenset({"a", "b"}))])
    v = esc.evaluate(ReleaseContext(now_epoch=1, approvals=frozenset({"a"})))
    assert v.released is False
    assert any("quorum" in r for r in v.unmet)


def test_escrow_unauthorized_approver_does_not_count():
    esc = EscrowContract("e1", [ApprovalQuorum(1, frozenset({"a"}))])
    v = esc.evaluate(ReleaseContext(now_epoch=1, approvals=frozenset({"stranger"})))
    assert v.released is False


def test_escrow_past_deadline_not_released_but_refundable():
    esc = EscrowContract("e1", [DeadlineBefore(1000)])
    v = esc.evaluate(ReleaseContext(now_epoch=1001))
    assert v.released is False
    assert esc.is_refundable(1001) is True
    assert esc.is_refundable(999) is False


def test_escrow_hashlock_mismatch():
    digest = hashlib.sha256(b"right").hexdigest()
    esc = EscrowContract("e1", [HashLock(digest)])
    v = esc.evaluate(ReleaseContext(now_epoch=1, preimage=b"wrong"))
    assert v.released is False
    assert any("hash-lock" in r for r in v.unmet)


def test_escrow_hashlock_missing_preimage():
    digest = hashlib.sha256(b"x").hexdigest()
    esc = EscrowContract("e1", [HashLock(digest)])
    v = esc.evaluate(ReleaseContext(now_epoch=1))
    assert v.released is False


def test_escrow_no_deadline_not_refundable():
    esc = EscrowContract("e1", [ApprovalQuorum(1, frozenset({"a"}))])
    assert esc.is_refundable(10_000_000) is False


def test_escrow_requires_conditions():
    with pytest.raises(EscrowError):
        EscrowContract("e1", [])


def test_quorum_validation():
    with pytest.raises(EscrowError):
        ApprovalQuorum(0, frozenset({"a"}))
    with pytest.raises(EscrowError):
        ApprovalQuorum(3, frozenset({"a", "b"}))


def test_hashlock_validation():
    with pytest.raises(EscrowError):
        HashLock("tooshort")


def test_escrow_multiple_unmet_all_reported():
    esc = EscrowContract(
        "e1",
        [DeadlineBefore(100), ApprovalQuorum(2, frozenset({"a", "b"}))],
    )
    v = esc.evaluate(ReleaseContext(now_epoch=200, approvals=frozenset()))
    assert v.released is False
    assert len(v.unmet) == 2


# --------------------------------------------------------------------------- #
# #31 selective disclosure
# --------------------------------------------------------------------------- #


def _commitment() -> SelectiveDisclosureCommitment:
    return SelectiveDisclosureCommitment(
        [
            Claim("name", "Acme Corp"),
            Claim("country", "ZA"),
            Claim("kyc_tier", "3"),
            Claim("lei", "5493001KJTIIGC8Y1R12"),
        ]
    )


def test_disclose_and_verify_subset():
    c = _commitment()
    bundle = c.disclose(["country", "kyc_tier"])
    assert set(bundle.disclosed.keys()) == {"country", "kyc_tier"}
    for name, (value, proof) in bundle.disclosed.items():
        assert SelectiveDisclosureCommitment.verify_claim(
            Claim(name, value), proof, bundle.root
        )


def test_verify_rejects_tampered_value():
    c = _commitment()
    bundle = c.disclose(["country"])
    value, proof = bundle.disclosed["country"]
    assert not SelectiveDisclosureCommitment.verify_claim(
        Claim("country", "US"), proof, bundle.root
    )


def test_verify_rejects_wrong_root():
    c = _commitment()
    proof = c.inclusion_proof("lei")
    assert not SelectiveDisclosureCommitment.verify_claim(
        Claim("lei", "5493001KJTIIGC8Y1R12"), proof, "deadbeef"
    )


def test_root_is_deterministic():
    a = _commitment().root
    b = _commitment().root
    assert a == b


def test_root_order_independent():
    r1 = SelectiveDisclosureCommitment([Claim("a", "1"), Claim("b", "2")]).root
    r2 = SelectiveDisclosureCommitment([Claim("b", "2"), Claim("a", "1")]).root
    assert r1 == r2


def test_single_claim_verifies():
    c = SelectiveDisclosureCommitment([Claim("only", "value")])
    proof = c.inclusion_proof("only")
    assert SelectiveDisclosureCommitment.verify_claim(
        Claim("only", "value"), proof, c.root
    )


def test_unknown_claim_proof_fails_closed():
    c = _commitment()
    with pytest.raises(SelectiveDisclosureError):
        c.inclusion_proof("ssn")


def test_disclose_unknown_fails_closed():
    c = _commitment()
    with pytest.raises(SelectiveDisclosureError):
        c.disclose(["country", "ssn"])


def test_empty_claims_rejected():
    with pytest.raises(SelectiveDisclosureError):
        SelectiveDisclosureCommitment([])


def test_duplicate_claim_name_rejected():
    with pytest.raises(SelectiveDisclosureError):
        SelectiveDisclosureCommitment([Claim("x", "1"), Claim("x", "2")])


def test_disclose_empty_names_fails_closed():
    c = _commitment()
    with pytest.raises(SelectiveDisclosureError):
        c.disclose([])


def test_bundle_to_dict_shape():
    c = _commitment()
    d = c.disclose(["name"]).to_dict()
    assert d["root"] == c.root
    assert "name" in d["disclosed"]
    assert d["disclosed"]["name"]["value"] == "Acme Corp"
    assert isinstance(d["disclosed"]["name"]["proof"], list)
