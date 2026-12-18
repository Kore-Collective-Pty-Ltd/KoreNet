"""K-ALEF approval card tests (§15) — signature, replay, expiry, four-eyes."""

import pytest
from datetime import datetime, timedelta, timezone

import approvals as appr
import models
import store as storemod
from events import EventPublisher


def _mk():
    s = storemod.MemoryStore()
    p = EventPublisher(service="kalef-test", version="0.0.0")
    return appr.ApprovalCards(s, p)


def _issue(**kw):
    kw.setdefault("approverPool", ["alice", "bob"])
    return models.ApprovalIssueRequest(
        approvalType=kw.pop("t", "PRODUCTION_DEPLOYMENT"),
        transactionOrChangeId="chg-1", environment="prod",
        requestor="builder", description="deploy", **kw)


def _cb(appr_id, nonce, responder, decision="APPROVE"):
    return models.ApprovalCallbackRequest(
        approvalId=appr_id, actionNonce=nonce, decision=decision,
        responder=responder,
        signature=appr.card_signature(appr_id, nonce, decision, responder),
    )


def test_issue_and_single_approval():
    cards = _mk()
    doc = cards.issue(_issue())
    assert doc["state"] == "PENDING"
    assert doc["requiresFourEyes"] is False
    out = cards.callback(_cb(doc["id"], doc["actionNonce"], "alice"))
    assert out["state"] == "APPROVED"
    assert out["decisions"][0]["responder"] == "alice"


def test_four_eyes_requires_two_distinct():
    cards = _mk()
    doc = cards.issue(_issue(t="PAYMENT_AUTHORISATION"))
    assert doc["requiresFourEyes"] is True
    assert doc["executionPath"] == "runbook-pnr"  # never executed here
    out = cards.callback(_cb(doc["id"], doc["actionNonce"], "alice"))
    assert out["state"] == "PENDING"
    with pytest.raises(appr.ApprovalError):  # same approver twice
        cards.callback(_cb(doc["id"], doc["actionNonce"], "alice"))
    out = cards.callback(_cb(doc["id"], doc["actionNonce"], "bob"))
    assert out["state"] == "APPROVED"


def test_bad_signature_rejected():
    cards = _mk()
    doc = cards.issue(_issue())
    cb = _cb(doc["id"], doc["actionNonce"], "alice")
    cb.signature = "deadbeef" * 8
    with pytest.raises(appr.ApprovalError):
        cards.callback(cb)


def test_replay_rejected():
    cards = _mk()
    doc = cards.issue(_issue())
    cb = _cb(doc["id"], doc["actionNonce"], "alice")
    cards.callback(cb)
    # Second issue reuses the SAME doc? no — replay same callback on a new card
    doc2 = cards.issue(_issue())
    cb2 = _cb(doc2["id"], doc["actionNonce"], "alice")  # stale nonce
    # signature is valid for (doc2.id, old nonce, ...) — replay flagged
    with pytest.raises(appr.ApprovalError):
        cards.callback(cb2)


def test_duplicate_decision_rejected():
    cards = _mk()
    doc = cards.issue(_issue())
    cards.callback(_cb(doc["id"], doc["actionNonce"], "alice"))
    with pytest.raises(appr.ApprovalError):
        cards.callback(_cb(doc["id"], doc["actionNonce"], "bob"))


def test_requestor_cannot_self_approve():
    cards = _mk()
    with pytest.raises(appr.ApprovalError):
        cards.issue(_issue(approverPool=["builder", "alice"]))


def test_expired_card_rejected():
    cards = _mk()
    doc = cards.issue(_issue(approvalDeadlineSeconds=61))
    # Force expiry.
    past = (datetime.now(timezone.utc) - timedelta(seconds=10)).isoformat()
    cards._s.update("approval", doc["id"], {"expiresAtUtc": past}, "test")
    with pytest.raises(appr.ApprovalError):
        cards.callback(_cb(doc["id"], doc["actionNonce"], "alice"))
    assert cards._s.get("approval", doc["id"])["state"] == "EXPIRED"


def test_card_render_has_real_actions():
    cards = _mk()
    doc = cards.issue(_issue())
    card = cards.render_card(doc["id"])
    verbs = {a.get("verb") for a in card["actions"]}
    assert verbs == {"kalef.approval"}
    assert card["actions"][0]["data"]["actionNonce"] == doc["actionNonce"]
