"""Tests for the trust registry & authority delegation module (E010).

Covers services/shared/trust_registry.py.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
import trust_registry as tr  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _kid(n: str) -> str:
    return koreid.mint("AGT", "TRUST", {"e": n}, when=FIXED)


class _Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, delta):
        self.t = self.t + delta


def test_scope_covers():
    assert tr.scope_covers("*", "anything.here")
    assert tr.scope_covers("treasury.*", "treasury.disburse")
    assert tr.scope_covers("treasury.*", "treasury")
    assert tr.scope_covers("pay", "pay")
    assert not tr.scope_covers("treasury.*", "settlement.post")
    assert not tr.scope_covers("pay", "payments")


def test_root_registration_and_authority():
    reg = tr.TrustRegistry(clock=_Clock(FIXED))
    root = _kid("root")
    reg.register_root(root, ["treasury.*", "settlement.post"])
    assert reg.has_authority(root, "treasury.disburse")
    assert reg.has_authority(root, "settlement.post")
    assert not reg.has_authority(root, "governance.vote")


def test_delegate_narrows_scope():
    clock = _Clock(FIXED)
    reg = tr.TrustRegistry(clock=clock)
    root, agent = _kid("root"), _kid("agent")
    reg.register_root(root, ["treasury.*"])
    d = reg.delegate(root, agent, ["treasury.disburse"], ttl=timedelta(hours=1))
    assert d.id.startswith("KID-DLG-TRUST-")
    assert reg.has_authority(agent, "treasury.disburse")
    assert not reg.has_authority(agent, "treasury.mint")  # not delegated


def test_cannot_delegate_unheld_scope():
    reg = tr.TrustRegistry(clock=_Clock(FIXED))
    root, agent = _kid("root"), _kid("agent")
    reg.register_root(root, ["treasury.disburse"])
    with pytest.raises(tr.TrustError, match="not held"):
        reg.delegate(root, agent, ["settlement.post"], ttl=timedelta(hours=1))


def test_delegation_chain():
    reg = tr.TrustRegistry(clock=_Clock(FIXED))
    root, mid, leaf = _kid("root"), _kid("mid"), _kid("leaf")
    reg.register_root(root, ["treasury.*"])
    d1 = reg.delegate(root, mid, ["treasury.*"], ttl=timedelta(hours=2))
    reg.delegate(mid, leaf, ["treasury.disburse"], ttl=timedelta(hours=1), parent=d1.id)
    assert reg.has_authority(leaf, "treasury.disburse")


def test_expiry_not_honoured():
    clock = _Clock(FIXED)
    reg = tr.TrustRegistry(clock=clock)
    root, agent = _kid("root"), _kid("agent")
    reg.register_root(root, ["pay"])
    reg.delegate(root, agent, ["pay"], ttl=timedelta(minutes=30))
    assert reg.has_authority(agent, "pay")
    clock.advance(timedelta(hours=1))
    assert not reg.has_authority(agent, "pay")


def test_revoke_cascades():
    reg = tr.TrustRegistry(clock=_Clock(FIXED))
    root, mid, leaf = _kid("root"), _kid("mid"), _kid("leaf")
    reg.register_root(root, ["treasury.*"])
    d1 = reg.delegate(root, mid, ["treasury.*"], ttl=timedelta(hours=5))
    d2 = reg.delegate(
        mid, leaf, ["treasury.disburse"], ttl=timedelta(hours=5), parent=d1.id
    )
    reg.revoke(d1.id, "compromise")
    assert not reg.has_authority(mid, "treasury.disburse")
    assert not reg.has_authority(leaf, "treasury.disburse")


def test_require_authority_fail_closed():
    reg = tr.TrustRegistry(clock=_Clock(FIXED))
    agent = _kid("agent")
    with pytest.raises(tr.TrustError):
        reg.require_authority(agent, "treasury.disburse")


def test_reconcile_expires():
    clock = _Clock(FIXED)
    reg = tr.TrustRegistry(clock=clock)
    root, agent = _kid("root"), _kid("agent")
    reg.register_root(root, ["pay"])
    d = reg.delegate(root, agent, ["pay"], ttl=timedelta(minutes=10))
    clock.advance(timedelta(hours=1))
    expired = reg.reconcile()
    assert d.id in expired


def test_resolve_view():
    reg = tr.TrustRegistry(clock=_Clock(FIXED))
    root, agent = _kid("root"), _kid("agent")
    reg.register_root(root, ["treasury.*"])
    reg.delegate(root, agent, ["treasury.disburse"], ttl=timedelta(hours=1))
    view = reg.resolve(agent)
    assert view["entity"] == agent
    assert "treasury.disburse" in view["effective_scopes"]
    assert len(view["inbound"]) == 1


def test_no_self_delegation():
    reg = tr.TrustRegistry(clock=_Clock(FIXED))
    root = _kid("root")
    reg.register_root(root, ["pay"])
    with pytest.raises(tr.TrustError, match="self"):
        reg.delegate(root, root, ["pay"], ttl=timedelta(hours=1))


def test_delegate_requires_koreid():
    reg = tr.TrustRegistry(clock=_Clock(FIXED))
    root = _kid("root")
    reg.register_root(root, ["pay"])
    with pytest.raises(koreid.KoreIdError):
        reg.delegate(root, "not-a-koreid", ["pay"], ttl=timedelta(hours=1))
