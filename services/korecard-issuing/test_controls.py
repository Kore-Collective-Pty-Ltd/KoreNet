"""KoreCard PAN + controls engine — unit tests (no stubs).

Run:
    cd services/korecard-issuing
    PYTHONPATH="$PWD" pytest test_controls.py -v
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from controls import (AuthorizationContext, AuthorizationRequest, ControlsError,  # noqa: E402
                      SpendingControls, evaluate_authorization)
from money import Money  # noqa: E402
from pan import (PanError, generate_pan, is_luhn_valid, last4_of,  # noqa: E402
                 luhn_check_digit, tokenize_pan)


# --------------------------------------------------------------------------- PAN

def test_generated_pan_is_luhn_valid_and_scheme_shaped():
    pan = generate_pan("453212", 16)
    assert len(pan) == 16
    assert pan.startswith("453212")
    assert is_luhn_valid(pan)
    assert last4_of(pan) == pan[-4:]


def test_luhn_check_digit_known_vector():
    # 7992739871 -> Luhn check digit 3 (classic Wikipedia example)
    assert luhn_check_digit("7992739871") == 3
    assert is_luhn_valid("79927398713")
    assert not is_luhn_valid("79927398710")


def test_tokenize_is_deterministic_and_irreversible():
    pan = generate_pan("453212", 16)
    t1 = tokenize_pan(pan)
    t2 = tokenize_pan(pan)
    assert t1 == t2 and t1.startswith("tok_")
    assert pan not in t1            # token does not leak the PAN
    with pytest.raises(PanError):
        tokenize_pan("1234567890123456")   # invalid Luhn cannot be tokenized


def test_pan_generation_rejects_bad_inputs():
    with pytest.raises(PanError):
        generate_pan("12", 16)        # BIN too short
    with pytest.raises(PanError):
        generate_pan("453212", 12)    # length out of range


# --------------------------------------------------------------------------- controls

def _controls(**kw) -> SpendingControls:
    base = dict(currency="USD", per_transaction_limit=Money.of("1000.00", "USD"),
                daily_limit=Money.of("2000.00", "USD"),
                blocked_mccs=("7995",), blocked_countries=("KP",),
                channels_enabled={"pos": True, "ecom": True, "atm": False, "contactless": True})
    base.update(kw)
    return SpendingControls(**base)


def _req(**kw) -> AuthorizationRequest:
    base = dict(amount=Money.of("100.00", "USD"), mcc="5411", country="US", channel="pos",
                merchant="Acme")
    base.update(kw)
    return AuthorizationRequest(**base)


def _ctx(**kw) -> AuthorizationContext:
    base = dict(card_status="active", available_balance=Money.of("5000.00", "USD"),
                daily_spent=Money.of("0.00", "USD"))
    base.update(kw)
    return AuthorizationContext(**base)


def test_clean_authorization_approves():
    d = evaluate_authorization(_controls(), _req(), _ctx())
    assert d.approved is True and d.declines == ()


def test_over_transaction_limit_declines():
    d = evaluate_authorization(_controls(), _req(amount=Money.of("1500.00", "USD")),
                               _ctx(available_balance=Money.of("5000.00", "USD")))
    assert d.approved is False
    assert "OVER_TXN_LIMIT" in {x.code for x in d.declines}


def test_daily_velocity_limit_declines():
    d = evaluate_authorization(_controls(), _req(amount=Money.of("500.00", "USD")),
                               _ctx(daily_spent=Money.of("1800.00", "USD")))
    assert "OVER_DAILY_LIMIT" in {x.code for x in d.declines}


def test_monthly_velocity_limit_declines():
    c = _controls(monthly_limit=Money.of("10000.00", "USD"))
    # under the monthly cap -> approved
    ok = evaluate_authorization(c, _req(amount=Money.of("500.00", "USD")),
                                _ctx(monthly_spent=Money.of("9000.00", "USD")))
    assert ok.approved is True
    # crossing the monthly cap -> declined
    d = evaluate_authorization(c, _req(amount=Money.of("1500.00", "USD")),
                               _ctx(monthly_spent=Money.of("9000.00", "USD")))
    assert "OVER_MONTHLY_LIMIT" in {x.code for x in d.declines}


def test_monthly_limit_absent_never_declines_on_month():
    # no monthly_limit configured -> monthly spend is never evaluated
    d = evaluate_authorization(_controls(), _req(amount=Money.of("100.00", "USD")),
                               _ctx(monthly_spent=Money.of("999999.00", "USD")))
    assert "OVER_MONTHLY_LIMIT" not in {x.code for x in d.declines}


def test_daily_count_velocity_declines_at_limit():
    c = _controls(max_daily_count=3)
    # below the count cap -> approved
    assert evaluate_authorization(c, _req(), _ctx(daily_count=2)).approved is True
    # at the count cap -> declined (the Nth+1 attempt)
    d = evaluate_authorization(c, _req(), _ctx(daily_count=3))
    assert d.approved is False
    assert "OVER_DAILY_COUNT" in {x.code for x in d.declines}


def test_daily_count_absent_never_declines_on_count():
    d = evaluate_authorization(_controls(), _req(), _ctx(daily_count=9999))
    assert "OVER_DAILY_COUNT" not in {x.code for x in d.declines}


def test_blocked_mcc_country_and_channel():
    d = evaluate_authorization(_controls(), _req(mcc="7995", country="KP", channel="atm"), _ctx())
    codes = {x.code for x in d.declines}
    assert {"MCC_BLOCKED", "COUNTRY_BLOCKED", "CHANNEL_DISABLED"} <= codes


def test_allow_list_semantics():
    c = _controls(allowed_mccs=("5411",), allowed_countries=("US",))
    assert evaluate_authorization(c, _req(mcc="5411", country="US"), _ctx()).approved is True
    d = evaluate_authorization(c, _req(mcc="5812", country="GB"), _ctx())
    assert {"MCC_NOT_ALLOWED", "COUNTRY_NOT_ALLOWED"} <= {x.code for x in d.declines}


def test_insufficient_funds_and_inactive_card():
    d = evaluate_authorization(_controls(), _req(amount=Money.of("100.00", "USD")),
                               _ctx(available_balance=Money.of("50.00", "USD"), card_status="frozen"))
    codes = {x.code for x in d.declines}
    assert "INSUFFICIENT_FUNDS" in codes and "CARD_NOT_ACTIVE" in codes


def test_currency_mismatch_declines_early():
    d = evaluate_authorization(_controls(), _req(amount=Money.of("100.00", "EUR")), _ctx())
    assert d.approved is False
    assert "CURRENCY_MISMATCH" in {x.code for x in d.declines}


def test_unknown_channel_raises():
    with pytest.raises(ControlsError):
        evaluate_authorization(_controls(), _req(channel="telepathy"), _ctx())


# --------------------------------------------------------------------------- regressions

def test_controls_round_trip_preserves_all_fields():
    """SpendingControls.to_dict() (camelCase) must round-trip back through
    from_dict() — a prior bug silently dropped controls on rehydration."""
    sc = SpendingControls.from_dict({
        "per_transaction_limit": {"amount": "1000.00", "currency": "USD"},
        "daily_limit": {"amount": "5000.00", "currency": "USD"},
        "monthly_limit": {"amount": "50000.00", "currency": "USD"},
        "max_daily_count": 25,
        "blocked_mccs": ["7995"], "allowed_countries": ["US", "ZA"],
        "channels_enabled": {"atm": False}}, "USD")
    reloaded = SpendingControls.from_dict(sc.to_dict(), "USD")
    assert reloaded == sc
    assert reloaded.blocked_mccs == ("7995",)
    assert reloaded.allowed_countries == ("US", "ZA")
    assert reloaded.channels_enabled["atm"] is False
    assert reloaded.per_transaction_limit == Money.of("1000.00", "USD")
    assert reloaded.monthly_limit == Money.of("50000.00", "USD")
    assert reloaded.max_daily_count == 25


def test_tokenization_fails_closed_in_production(monkeypatch):
    """Production must refuse to tokenize a PAN under the dev fallback key."""
    pan = generate_pan("453212", 16)
    monkeypatch.delenv("KORECARD_TOKENIZATION_KEY", raising=False)
    for var in ("KORECARD_ENV", "KORENET_ENV", "ENVIRONMENT"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("KORECARD_REQUIRE_TOKENIZATION_KEY", "true")
    with pytest.raises(PanError):
        tokenize_pan(pan)
    # with a real key injected, tokenization succeeds and is deterministic
    monkeypatch.setenv("KORECARD_TOKENIZATION_KEY", "unit-test-kv-key")
    assert tokenize_pan(pan) == tokenize_pan(pan)
    assert tokenize_pan(pan).startswith("tok_")


def test_tokenization_dev_fallback_when_not_production(monkeypatch):
    pan = generate_pan("453212", 16)
    monkeypatch.delenv("KORECARD_TOKENIZATION_KEY", raising=False)
    monkeypatch.delenv("KORECARD_REQUIRE_TOKENIZATION_KEY", raising=False)
    for var in ("KORECARD_ENV", "KORENET_ENV", "ENVIRONMENT"):
        monkeypatch.delenv(var, raising=False)
    # offline/dev: still tokenizes (deterministic, irreversible) so tests run
    assert tokenize_pan(pan).startswith("tok_")
