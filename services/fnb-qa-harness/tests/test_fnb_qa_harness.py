"""The QA harness must refuse rather than guess.

Two properties matter: it can never reach the production FNB host, and it can
never invent a QA business date for a day FNB did not publish.
"""

from __future__ import annotations

import os
import sys
from datetime import date

import pytest

SERVICE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# services/ siblings each own a top-level config.py. In a combined pytest session
# the first suite to import wins, so purge and re-prepend before importing ours.
for _name in ("app", "config", "eventbus", "fnb_client", "fnb_qa_client", "fnb_transport", "qa_calendar"):
    sys.modules.pop(_name, None)
while SERVICE_DIR in sys.path:
    sys.path.remove(SERVICE_DIR)
sys.path.insert(0, SERVICE_DIR)

from config import FnbQaConfigError, load_config  # noqa: E402
from fnb_qa_client import FnbQaError, build_credit_transfer  # noqa: E402
from qa_calendar import QaCalendarError, coverage, qa_date_for, qa_holiday  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for name in (
        "FNB_QA_CLIENT_ID",
        "FNB_QA_CLIENT_SECRET",
        "FNB_QA_ACCOUNT_ID",
        "FNB_QA_BASE_URL",
        "FNB_QA_SCOPE",
        "FNB_QA_AUTH_CODE",
    ):
        monkeypatch.delenv(name, raising=False)


# -- host pinning ----------------------------------------------------------
def test_defaults_to_the_qa_gateway():
    assert load_config().base_url == "https://api.p.fnb.co.za/apigateway"


def test_token_url_matches_the_published_contract():
    assert load_config().token_url == "https://api.p.fnb.co.za/apigateway/oauth2/token/v2"


@pytest.mark.parametrize(
    "url",
    [
        "https://api.fnb.co.za",
        "https://api.fnb.co.za/apigateway",
        "https://evil.example.com/apigateway",
    ],
)
def test_refuses_any_host_that_is_not_qa(monkeypatch, url):
    monkeypatch.setenv("FNB_QA_BASE_URL", url)
    with pytest.raises(FnbQaConfigError, match="QA-only"):
        load_config()


# -- credential gate -------------------------------------------------------
def test_missing_credentials_are_named_without_leaking_values():
    gaps = load_config().unmet_requirements()
    assert any("FNB_QA_CLIENT_ID" in g for g in gaps)
    assert any("FNB_QA_CLIENT_SECRET" in g for g in gaps)


def test_credentials_present_only_when_both_supplied(monkeypatch):
    monkeypatch.setenv("FNB_QA_CLIENT_ID", "id")
    assert load_config().credentials_present is False
    monkeypatch.setenv("FNB_QA_CLIENT_SECRET", "secret")
    assert load_config().credentials_present is True


# -- QA calendar -----------------------------------------------------------
def test_today_resolves_to_the_date_fnb_confirmed():
    # FNB stated in writing that 2026-09-07 maps to QA 2026-09-29.
    assert qa_date_for(date(2026, 9, 7)) == "2026-09-29"


def test_offset_is_not_constant():
    first, last = coverage()
    offsets = set()
    day = date.fromisoformat(first)
    end = date.fromisoformat(last)
    while day <= end:
        try:
            offsets.add((date.fromisoformat(qa_date_for(day)) - day).days)
        except QaCalendarError:
            pass
        day = date.fromordinal(day.toordinal() + 1)
    assert len(offsets) > 1, "a constant offset would make the calendar redundant"


def test_unmapped_date_refuses_instead_of_extrapolating():
    with pytest.raises(QaCalendarError, match="not in the FNB QA plan"):
        qa_date_for(date(2027, 1, 1))


def test_known_qa_holiday_is_flagged():
    assert qa_holiday("2026-09-24") == "RSA"
    assert qa_holiday("2026-09-29") is None


# -- payment construction --------------------------------------------------
def test_credit_transfer_uses_the_supplied_qa_date_and_balances():
    payload = build_credit_transfer(
        requested_execution_date="2026-09-29",
        debtor_name="Kore Collective (Pty) Ltd",
        debtor_account="63002389385",
        creditor_name="Test Beneficiary",
        creditor_account="63028735596",
        creditor_branch_id="250655",
        amount=136.33,
    )
    info = payload["paymentInformation"][0]
    assert info["requestedExecutionDate"] == "2026-09-29"
    assert payload["groupHeader"]["totalControlSum"] == 136.33
    assert info["controlSum"] == 136.33
    assert info["numberOfTransactions"] == len(info["creditTransferTransactionInformation"]) == 1


def test_non_iso_execution_date_is_rejected():
    with pytest.raises(FnbQaError, match="ISO"):
        build_credit_transfer(
            requested_execution_date="29/09/2026",
            debtor_name="d",
            debtor_account="1",
            creditor_name="c",
            creditor_account="2",
            creditor_branch_id="3",
            amount=1.0,
        )
