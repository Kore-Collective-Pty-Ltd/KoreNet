from pathlib import Path


PAYMENTS_PAGE = (
    Path(__file__).resolve().parents[1]
    / "CardManagementPortal.Module"
    / "wwwroot"
    / "payments.html"
)


def test_passive_payments_loads_never_redirect_on_unauthorized_session() -> None:
    source = PAYMENTS_PAGE.read_text(encoding="utf-8")

    assert "using fallback user" not in source
    assert "email: 'bryan@korenet.cloud'" not in source
    assert "KoreCore.whoAmI({ redirectOnError: false })" in source
    assert "KoreCore.bffFetchSafe('/payment-statistics')" in source
    assert "KoreCore.bffFetchSafe('/payment-history?limit=20')" in source
    assert "KoreCore.bffFetchSafe('/treasury/status')" in source


def test_explicit_payment_commands_remain_authenticated() -> None:
    source = PAYMENTS_PAGE.read_text(encoding="utf-8")

    assert "KoreCore.bffFetch('/initiate-payment'" in source
    assert "KoreCore.bffFetch(`/postpaymentreport" in source
    assert "KoreCore.bffFetch(`/payment-tracking/" in source