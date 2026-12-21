"""Tests for the Segregated Payment Domain Model (services/shared/payment_domains.py)."""

from __future__ import annotations

import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
import payment_domains as pd  # noqa: E402
from payment_domains import (  # noqa: E402
    AccountDomain,
    AccountDomainRegistry,
    DomainAccount,
    MoveType,
    PaymentDomainError,
    PaymentDomainPolicy,
)

_COUNTER = [0]


def _kid(_hint: str = "ACCT") -> str:
    _COUNTER[0] += 1
    return koreid.mint("ACC", "TREASURY", {"n": _COUNTER[0]})


def _account(domain: AccountDomain, currency: str = "ZAR", **kw) -> DomainAccount:
    return DomainAccount(
        kore_id=_kid(domain.value[:8]),
        domain=domain,
        bank=kw.pop("bank", "FNB"),
        currency=currency,
        label=kw.pop("label", domain.value),
        **kw,
    )


def _registry(currency: str = "ZAR"):
    reg = AccountDomainRegistry()
    accts = {
        d: reg.register(_account(d, currency))
        for d in (
            AccountDomain.TREASURY_CORE,
            AccountDomain.CLEARING,
            AccountDomain.SWITCH_INFLOW,
            AccountDomain.SETTLEMENT_OUT,
            AccountDomain.PAYROLL,
            AccountDomain.CORPORATE_OPS,
            AccountDomain.VAULT_LIQUIDITY,
            AccountDomain.NOSTRO,
        )
    }
    return reg, accts


# ---------------------------------------------------------------- enum coercion
def test_domain_coerce_valid_and_invalid():
    assert AccountDomain.coerce("treasury_core") is AccountDomain.TREASURY_CORE
    assert AccountDomain.coerce(AccountDomain.CLEARING) is AccountDomain.CLEARING
    with pytest.raises(PaymentDomainError):
        AccountDomain.coerce("NOT_A_DOMAIN")


def test_move_type_coerce_invalid():
    with pytest.raises(PaymentDomainError):
        MoveType.coerce("TELEPORT")


# ------------------------------------------------------------- account KoreID
def test_account_rejects_invalid_koreid():
    with pytest.raises(PaymentDomainError):
        DomainAccount(
            kore_id="not-a-koreid",
            domain=AccountDomain.CLEARING,
            bank="FNB",
            currency="ZAR",
        )


def test_account_rejects_bad_currency():
    with pytest.raises(PaymentDomainError):
        DomainAccount(
            kore_id=_kid("CLEARING"),
            domain=AccountDomain.CLEARING,
            bank="FNB",
            currency="RANDS",
        )


def test_account_from_dict_roundtrip():
    kid = _kid("SWITCH")
    acct = DomainAccount.from_dict(
        {"kore_id": kid, "domain": "switch_inflow", "bank": "ABSA", "currency": "zar"}
    )
    assert acct.domain is AccountDomain.SWITCH_INFLOW
    assert acct.currency == "ZAR"


# --------------------------------------------------------------- registry rules
def test_registry_rejects_silent_reclassification():
    reg = AccountDomainRegistry()
    kid = _kid("SWITCH")
    reg.register(
        DomainAccount(
            kore_id=kid, domain=AccountDomain.SWITCH_INFLOW, bank="FNB", currency="ZAR"
        )
    )
    with pytest.raises(PaymentDomainError):
        reg.register(
            DomainAccount(
                kore_id=kid,
                domain=AccountDomain.SETTLEMENT_OUT,
                bank="FNB",
                currency="ZAR",
            )
        )


def test_registry_one_treasury_core_per_currency():
    reg = AccountDomainRegistry()
    reg.register(_account(AccountDomain.TREASURY_CORE, "ZAR"))
    with pytest.raises(PaymentDomainError):
        reg.register(_account(AccountDomain.TREASURY_CORE, "ZAR"))
    # different currency is fine
    reg.register(_account(AccountDomain.TREASURY_CORE, "USD"))


def test_registry_lookup_helpers():
    reg, accts = _registry()
    assert reg.treasury_core_for("ZAR").domain is AccountDomain.TREASURY_CORE
    assert reg.clearing_for("ZAR").domain is AccountDomain.CLEARING
    with pytest.raises(PaymentDomainError):
        reg.treasury_core_for("USD")
    with pytest.raises(PaymentDomainError):
        reg.get("KID-ACC-X-20260101-0000000000000000")


# --------------------------------------------------------------- legal moves
def test_collection_switch_to_clearing_allowed():
    reg, a = _registry()
    pol = PaymentDomainPolicy(reg)
    d = pol.evaluate(
        source_account=a[AccountDomain.SWITCH_INFLOW].kore_id,
        destination_account=a[AccountDomain.CLEARING].kore_id,
        move_type="COLLECTION",
        amount="1000.00",
    )
    assert d.allowed
    assert d.legs[0].amount == Decimal("1000.00")
    d.require()  # does not raise


def test_payout_clearing_to_settlement_allowed():
    reg, a = _registry()
    pol = PaymentDomainPolicy(reg)
    d = pol.evaluate(
        source_account=a[AccountDomain.CLEARING].kore_id,
        destination_account=a[AccountDomain.SETTLEMENT_OUT].kore_id,
        move_type=MoveType.PAYOUT,
        amount=500,
    )
    assert d.allowed


def test_prefund_treasury_to_clearing_allowed():
    reg, a = _registry()
    pol = PaymentDomainPolicy(reg)
    d = pol.evaluate(
        source_account=a[AccountDomain.TREASURY_CORE].kore_id,
        destination_account=a[AccountDomain.CLEARING].kore_id,
        move_type="PREFUND",
        amount="1000000",
    )
    assert d.allowed


# --------------------------------------------------------------- no-bypass
def test_no_bypass_switch_directly_to_settlement_blocked():
    reg, a = _registry()
    pol = PaymentDomainPolicy(reg)
    d = pol.evaluate(
        source_account=a[AccountDomain.SWITCH_INFLOW].kore_id,
        destination_account=a[AccountDomain.SETTLEMENT_OUT].kore_id,
        move_type="PAYOUT",
        amount="100",
    )
    assert not d.allowed
    assert "Clearing" in d.reason or "illegal endpoints" in d.reason
    with pytest.raises(PaymentDomainError):
        d.require()


# --------------------------------------------------------------- treasury purity
def test_treasury_purity_blocks_operational_payout():
    reg, a = _registry()
    pol = PaymentDomainPolicy(reg)
    d = pol.evaluate(
        source_account=a[AccountDomain.TREASURY_CORE].kore_id,
        destination_account=a[AccountDomain.SETTLEMENT_OUT].kore_id,
        move_type="PAYOUT",
        amount="100",
    )
    assert not d.allowed
    assert "pure" in d.reason.lower()


def test_treasury_prefund_must_go_through_clearing():
    reg, a = _registry()
    pol = PaymentDomainPolicy(reg)
    d = pol.evaluate(
        source_account=a[AccountDomain.TREASURY_CORE].kore_id,
        destination_account=a[AccountDomain.SWITCH_INFLOW].kore_id,
        move_type="PREFUND",
        amount="100",
    )
    assert not d.allowed
    assert "CLEARING" in d.reason


# --------------------------------------------------------------- payroll ring-fence
def test_payroll_fund_via_clearing_allowed():
    reg, a = _registry()
    pol = PaymentDomainPolicy(reg)
    d = pol.evaluate(
        source_account=a[AccountDomain.CLEARING].kore_id,
        destination_account=a[AccountDomain.PAYROLL].kore_id,
        move_type="PAYROLL_FUND",
        amount="250000",
    )
    assert d.allowed


def test_payroll_to_settlement_blocked_ringfence():
    reg, a = _registry()
    pol = PaymentDomainPolicy(reg)
    d = pol.evaluate(
        source_account=a[AccountDomain.PAYROLL].kore_id,
        destination_account=a[AccountDomain.SETTLEMENT_OUT].kore_id,
        move_type="PAYROLL_DISBURSE",
        amount="100",
    )
    assert not d.allowed
    assert "ring-fenced" in d.reason


# --------------------------------------------------------------- validation
def test_negative_amount_blocked():
    reg, a = _registry()
    pol = PaymentDomainPolicy(reg)
    d = pol.evaluate(
        source_account=a[AccountDomain.SWITCH_INFLOW].kore_id,
        destination_account=a[AccountDomain.CLEARING].kore_id,
        move_type="COLLECTION",
        amount="-5",
    )
    assert not d.allowed
    assert "positive" in d.reason


def test_currency_mismatch_blocked():
    reg = AccountDomainRegistry()
    switch = reg.register(_account(AccountDomain.SWITCH_INFLOW, "ZAR"))
    clearing_usd = reg.register(_account(AccountDomain.CLEARING, "USD"))
    pol = PaymentDomainPolicy(reg)
    d = pol.evaluate(
        source_account=switch.kore_id,
        destination_account=clearing_usd.kore_id,
        move_type="COLLECTION",
        amount="100",
    )
    assert not d.allowed
    assert "currency mismatch" in d.reason


def test_bad_amount_raises():
    reg, a = _registry()
    pol = PaymentDomainPolicy(reg)
    with pytest.raises(PaymentDomainError):
        pol.evaluate(
            source_account=a[AccountDomain.SWITCH_INFLOW].kore_id,
            destination_account=a[AccountDomain.CLEARING].kore_id,
            move_type="COLLECTION",
            amount="not-a-number",
        )


# --------------------------------------------------------------- event sink
def test_event_sink_emits_allowed_and_blocked():
    reg, a = _registry()
    events = []
    pol = PaymentDomainPolicy(reg, event_sink=lambda t, p: events.append((t, p)))
    pol.evaluate(
        source_account=a[AccountDomain.SWITCH_INFLOW].kore_id,
        destination_account=a[AccountDomain.CLEARING].kore_id,
        move_type="COLLECTION",
        amount="100",
    )
    pol.evaluate(
        source_account=a[AccountDomain.SWITCH_INFLOW].kore_id,
        destination_account=a[AccountDomain.SETTLEMENT_OUT].kore_id,
        move_type="PAYOUT",
        amount="100",
    )
    topics = [t for t, _ in events]
    assert "payment.domain.move.allowed" in topics
    assert "payment.domain.move.blocked" in topics


# --------------------------------------------------------------- sweep planner
def test_end_of_day_sweep_plan_routes_via_clearing_excludes_payroll():
    reg, a = _registry()
    pol = PaymentDomainPolicy(reg)
    legs = pol.plan_end_of_day_sweep("ZAR")
    core = a[AccountDomain.TREASURY_CORE].kore_id
    clearing = a[AccountDomain.CLEARING].kore_id
    payroll = a[AccountDomain.PAYROLL].kore_id
    # payroll is ring-fenced -> excluded from concentration sweep
    assert all(leg.from_account != payroll for leg in legs)
    # final leg concentrates into Treasury Core via Clearing
    assert legs[-1].from_account == clearing
    assert legs[-1].to_account == core
    # every operating leg targets clearing (never Treasury Core directly)
    for leg in legs[:-1]:
        assert leg.to_account == clearing


def test_sweep_skips_non_sweepable_account():
    reg = AccountDomainRegistry()
    reg.register(_account(AccountDomain.TREASURY_CORE, "ZAR"))
    reg.register(_account(AccountDomain.CLEARING, "ZAR"))
    locked = reg.register(
        _account(AccountDomain.SETTLEMENT_OUT, "ZAR", sweepable=False)
    )
    pol = PaymentDomainPolicy(reg)
    legs = pol.plan_end_of_day_sweep("ZAR")
    assert all(leg.from_account != locked.kore_id for leg in legs)
