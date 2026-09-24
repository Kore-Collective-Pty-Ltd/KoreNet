"""Tests for the KoreBilling domain — aggregates, transitions, propose-only."""

from __future__ import annotations

import pytest
from domain import (
    BillingDomainError,
    CreditNote,
    Invoice,
    Subscription,
)
from money import Money

CID = "test-correlation"


def usd(x: str) -> Money:
    return Money.of(x, "USD")


# --------------------------------------------------------------------- Subscription


def test_subscription_create_active_and_preview():
    sub, _ = Subscription.create(
        customer_id="c1",
        plan_id="pro",
        unit_price=usd("100.00"),
        quantity=2,
        tax_rate="0.20",
        discount_rate="0.10",
        correlation_id=CID,
    )
    assert sub.state.value == "active"
    preview = sub.period_charge()
    # net 200, -10% = 180, +20% tax = 36 -> total 216
    assert preview["net"] == {"amount": "200.00", "currency": "USD"}
    assert preview["discounted"] == {"amount": "180.00", "currency": "USD"}
    assert preview["tax"] == {"amount": "36.00", "currency": "USD"}
    assert preview["total"] == {"amount": "216.00", "currency": "USD"}


def test_subscription_trial_then_activate():
    sub, _ = Subscription.create(
        customer_id="c1",
        plan_id="pro",
        unit_price=usd("10.00"),
        trial=True,
        correlation_id=CID,
    )
    assert sub.state.value == "trial"
    sub.activate(correlation_id=CID)
    assert sub.state.value == "active"


def test_subscription_suspend_reactivate_cancel():
    sub, _ = Subscription.create(
        customer_id="c1", plan_id="pro", unit_price=usd("10.00"), correlation_id=CID
    )
    sub.suspend(reason="past due", correlation_id=CID)
    assert sub.state.value == "past_due"
    sub.reactivate(correlation_id=CID)
    assert sub.state.value == "active"
    sub.cancel(reason="churn", correlation_id=CID)
    assert sub.state.value == "cancelled"


def test_subscription_bad_discount_raises():
    with pytest.raises(BillingDomainError):
        Subscription.create(
            customer_id="c1",
            plan_id="p",
            unit_price=usd("10.00"),
            discount_rate="1.5",
            correlation_id=CID,
        )


def test_subscription_change_quantity():
    sub, _ = Subscription.create(
        customer_id="c1", plan_id="pro", unit_price=usd("10.00"), correlation_id=CID
    )
    sub.change_quantity(quantity=5, correlation_id=CID)
    assert sub.quantity == 5


# --------------------------------------------------------------------- Invoice


def test_invoice_full_lifecycle_gated():
    inv, _ = Invoice.create(
        customer_id="c1",
        currency="USD",
        tax_rate="0.20",
        discount_rate="0.10",
        correlation_id=CID,
    )
    inv.add_line(
        description="Widgets", unit_price=usd("50.00"), quantity="2", correlation_id=CID
    )
    inv.add_line(
        description="Setup", unit_price=usd("100.00"), quantity="1", correlation_id=CID
    )
    inv.issue(correlation_id=CID)
    assert inv.state.value == "issued"
    # subtotal 200, discount 20 -> taxable 180, tax 36 -> total 216
    assert inv.subtotal == usd("200.00")
    assert inv.discount == usd("20.00")
    assert inv.taxable == usd("180.00")
    assert inv.tax == usd("36.00")
    assert inv.total == usd("216.00")

    evt = inv.propose_charge(runbook_id="RB-BILLING-CHARGE-001", correlation_id=CID)
    assert inv.state.value == "charge_proposed"
    assert evt.total == {"amount": "216.00", "currency": "USD"}
    inv.mark_paid(payment_reference="PAY-1", correlation_id=CID)
    assert inv.state.value == "paid"


def test_invoice_cannot_issue_empty():
    inv, _ = Invoice.create(customer_id="c1", currency="USD", correlation_id=CID)
    with pytest.raises(BillingDomainError):
        inv.issue(correlation_id=CID)


def test_invoice_no_line_after_issue():
    inv, _ = Invoice.create(customer_id="c1", currency="USD", correlation_id=CID)
    inv.add_line(
        description="X", unit_price=usd("1.00"), quantity="1", correlation_id=CID
    )
    inv.issue(correlation_id=CID)
    with pytest.raises(BillingDomainError):
        inv.add_line(
            description="Y", unit_price=usd("1.00"), quantity="1", correlation_id=CID
        )


def test_invoice_line_currency_mismatch_raises():
    inv, _ = Invoice.create(customer_id="c1", currency="USD", correlation_id=CID)
    with pytest.raises(BillingDomainError):
        inv.add_line(
            description="X",
            unit_price=Money.of("1.00", "EUR"),
            quantity="1",
            correlation_id=CID,
        )


def test_invoice_charge_requires_issue():
    inv, _ = Invoice.create(customer_id="c1", currency="USD", correlation_id=CID)
    inv.add_line(
        description="X", unit_price=usd("1.00"), quantity="1", correlation_id=CID
    )
    with pytest.raises(BillingDomainError):
        inv.propose_charge(runbook_id="RB-BILLING-CHARGE-001", correlation_id=CID)


def test_invoice_void():
    inv, _ = Invoice.create(customer_id="c1", currency="USD", correlation_id=CID)
    inv.void(reason="mistake", correlation_id=CID)
    assert inv.state.value == "void"


def test_invoice_no_discount_no_tax():
    inv, _ = Invoice.create(customer_id="c1", currency="USD", correlation_id=CID)
    inv.add_line(
        description="X", unit_price=usd("10.00"), quantity="3", correlation_id=CID
    )
    inv.issue(correlation_id=CID)
    assert inv.total == usd("30.00")
    assert inv.discount == usd("0.00")
    assert inv.tax == usd("0.00")


def test_invoice_rehydrate_matches():
    inv, e0 = Invoice.create(
        customer_id="c1", currency="USD", tax_rate="0.20", correlation_id=CID
    )
    e1 = inv.add_line(
        description="X", unit_price=usd("10.00"), quantity="2", correlation_id=CID
    )
    e2 = inv.issue(correlation_id=CID)
    rebuilt = Invoice.rehydrate(inv.aggregate_id, [e0, e1, e2])
    assert rebuilt.snapshot() == inv.snapshot()


# --------------------------------------------------------------------- CreditNote


def test_credit_note_lifecycle_gated():
    cn, _ = CreditNote.create(
        invoice_id="inv-1",
        amount=usd("50.00"),
        reason="overcharge",
        correlation_id=CID,
    )
    assert cn.state.value == "draft"
    cn.issue(correlation_id=CID)
    assert cn.state.value == "issued"
    evt = cn.propose_refund(runbook_id="RB-BILLING-REFUND-001", correlation_id=CID)
    assert cn.state.value == "refund_proposed"
    assert evt.amount == {"amount": "50.00", "currency": "USD"}
    cn.apply_note(correlation_id=CID)
    assert cn.state.value == "applied"


def test_credit_note_refund_requires_issue():
    cn, _ = CreditNote.create(
        invoice_id="inv-1", amount=usd("50.00"), correlation_id=CID
    )
    with pytest.raises(BillingDomainError):
        cn.propose_refund(runbook_id="RB-BILLING-REFUND-001", correlation_id=CID)


def test_credit_note_negative_amount_raises():
    with pytest.raises(BillingDomainError):
        CreditNote.create(invoice_id="inv-1", amount=usd("-1.00"), correlation_id=CID)


# --------------------------------------------------------------------- event envelope


def test_envelope_shape_uses_snake_case_payload():
    inv, evt = Invoice.create(
        customer_id="cust-9", currency="USD", tax_rate="0.20", correlation_id=CID
    )
    env = evt.envelope()
    assert env["eventType"] == "korenet.billing.invoice_created.v1"
    assert env["source"] == "korebilling"
    assert env["correlationId"] == CID
    assert env["payload"]["customer_id"] == "cust-9"
    assert env["payload"]["tax_rate"] == "0.20"
