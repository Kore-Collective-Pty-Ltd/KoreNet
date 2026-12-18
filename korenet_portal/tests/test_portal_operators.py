"""Tests for portal operator auth and bank visibility scopes."""

from app.portal_operators import (
    authenticate_operator,
    matches_deals_scope,
    operator_session_payload,
)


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


def test_bryan_login_maps_three_banks(monkeypatch):
    monkeypatch.setenv("KORENET_PORTAL_KORENET_CLOUD_PASSWORD", "shared-pass")
    op = authenticate_operator("bryan@korenet.cloud", "shared-pass")
    assert op is not None
    assert op.deals_scope == "fnb,standardbank,abn-amro"


def test_shaun_login_maps_fnb(monkeypatch):
    monkeypatch.setenv("KORENET_PORTAL_KORENET_CLOUD_PASSWORD", "shared-pass")
    op = authenticate_operator("shaun@korenet.cloud", "shared-pass")
    assert op is not None
    assert op.deals_scope == "fnb"


def test_multi_bank_scope_matches_assigned_banks_only():
    scope = "fnb,standardbank,abn-amro"
    assert matches_deals_scope({"bank": "First National Bank"}, scope)
    assert matches_deals_scope({"bank": "Standard Bank", "tenant": "standardbank"}, scope)
    assert matches_deals_scope({"bank": "ABN AMRO Bank N.V."}, scope)
    assert not matches_deals_scope({"bank": "Investec Bank Limited"}, scope)


def test_unknown_scope_fails_closed():
    assert not matches_deals_scope({"bank": "First National Bank"}, "unknown-bank")


def test_bryan_session_preserves_multi_bank_scope(monkeypatch):
    monkeypatch.setenv("KORENET_PORTAL_KORENET_CLOUD_PASSWORD", "shared-pass")
    op = authenticate_operator("bryan@korenet.cloud", "shared-pass")
    assert op is not None
    assert operator_session_payload(op)["deals_scope"] == "fnb,standardbank,abn-amro"
