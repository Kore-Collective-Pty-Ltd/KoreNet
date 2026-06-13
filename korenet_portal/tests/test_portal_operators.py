"""Tests for portal operator auth and Uganda deals scope."""

from app.portal_operators import authenticate_operator, matches_deals_scope


def test_uganda_deals_scope_ugx():
    assert matches_deals_scope({"currency": "UGX", "bank": "Any"}, "uganda")


def test_uganda_deals_scope_bank_name():
    assert matches_deals_scope(
        {"currency": "USD", "bank": "Stanbic Bank Uganda Limited"},
        "uganda",
    )


def test_non_uganda_deal_excluded():
    assert not matches_deals_scope(
        {"currency": "ZAR", "bank": "FNB / PASA RTGS"},
        "uganda",
    )


def test_philip_login_requires_password_env(monkeypatch):
    monkeypatch.delenv("KORENET_PORTAL_OPERATOR_PHILIP_PASSWORD", raising=False)
    assert authenticate_operator("philip@korenet.cloud", "any") is None


def test_philip_login_ok(monkeypatch):
    monkeypatch.setenv("KORENET_PORTAL_OPERATOR_PHILIP_PASSWORD", "test-pass-uganda")
    op = authenticate_operator("philip@korenet.cloud", "test-pass-uganda")
    assert op is not None
    assert op.deals_scope == "uganda"
