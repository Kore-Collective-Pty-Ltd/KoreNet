"""Tests for the KoreGL domain — aggregates, transitions, propose-only."""

from __future__ import annotations

import pytest
from domain import (
    Account,
    AccountingPeriod,
    GlError,
    JournalEntry,
)
from money import Money

CID = "test-correlation"


def usd(x: str) -> Money:
    return Money.of(x, "USD")


# --------------------------------------------------------------------- Account


def test_account_open_and_post():
    acct, _ = Account.open(
        code="1000",
        name="Cash",
        account_type="asset",
        currency="USD",
        correlation_id=CID,
    )
    assert acct.state.value == "open"
    assert acct.balance() == usd("0.00")
    acct.post_debit(amount=usd("100.00"), journal_id="j1", correlation_id=CID)
    acct.post_credit(amount=usd("30.00"), journal_id="j2", correlation_id=CID)
    assert acct.balance() == usd("70.00")  # asset: debit-normal


def test_liability_balance_credit_normal():
    acct, _ = Account.open(
        code="2000",
        name="Payables",
        account_type="liability",
        currency="USD",
        correlation_id=CID,
    )
    acct.post_credit(amount=usd("100.00"), journal_id="j1", correlation_id=CID)
    assert acct.balance() == usd("100.00")


def test_account_unknown_type_raises():
    with pytest.raises(GlError):
        Account.open(
            code="9",
            name="X",
            account_type="magic",
            currency="USD",
            correlation_id=CID,
        )


def test_account_archive_requires_zero_balance():
    acct, _ = Account.open(
        code="1000",
        name="Cash",
        account_type="asset",
        currency="USD",
        correlation_id=CID,
    )
    acct.post_debit(amount=usd("100.00"), journal_id="j1", correlation_id=CID)
    with pytest.raises(GlError):
        acct.archive(correlation_id=CID)
    acct.post_credit(amount=usd("100.00"), journal_id="j2", correlation_id=CID)
    acct.archive(correlation_id=CID)
    assert acct.state.value == "archived"


def test_account_post_currency_mismatch_raises():
    acct, _ = Account.open(
        code="1000",
        name="Cash",
        account_type="asset",
        currency="USD",
        correlation_id=CID,
    )
    with pytest.raises(GlError):
        acct.post_debit(
            amount=Money.of("1.00", "EUR"), journal_id="j1", correlation_id=CID
        )


def test_account_rehydrate_matches():
    acct, e0 = Account.open(
        code="1000",
        name="Cash",
        account_type="asset",
        currency="USD",
        correlation_id=CID,
    )
    e1 = acct.post_debit(amount=usd("100.00"), journal_id="j1", correlation_id=CID)
    rebuilt = Account.rehydrate(acct.aggregate_id, [e0, e1])
    assert rebuilt.snapshot() == acct.snapshot()


# --------------------------------------------------------------------- JournalEntry


def _lines():
    return [
        {"account_id": "a1", "side": "debit", "amount": usd("100.00").to_dict()},
        {"account_id": "a2", "side": "credit", "amount": usd("100.00").to_dict()},
    ]


def test_journal_create_balanced_and_post():
    je, _ = JournalEntry.create(
        period_id="p1",
        currency="USD",
        description="rent",
        lines=_lines(),
        correlation_id=CID,
    )
    assert je.state.value == "draft"
    assert je.debit_total == usd("100.00")
    je.post(correlation_id=CID)
    assert je.state.value == "posted"


def test_journal_unbalanced_rejected():
    lines = [
        {"account_id": "a1", "side": "debit", "amount": usd("100.00").to_dict()},
        {"account_id": "a2", "side": "credit", "amount": usd("90.00").to_dict()},
    ]
    with pytest.raises(GlError):
        JournalEntry.create(
            period_id="p1",
            currency="USD",
            description="x",
            lines=lines,
            correlation_id=CID,
        )


def test_journal_reverse_only_after_post():
    je, _ = JournalEntry.create(
        period_id="p1",
        currency="USD",
        description="x",
        lines=_lines(),
        correlation_id=CID,
    )
    with pytest.raises(GlError):
        je.reverse(reason="oops", correlation_id=CID)
    je.post(correlation_id=CID)
    je.reverse(reason="oops", correlation_id=CID)
    assert je.state.value == "reversed"


def test_journal_requires_lines():
    with pytest.raises(GlError):
        JournalEntry.create(
            period_id="p1",
            currency="USD",
            description="x",
            lines=[],
            correlation_id=CID,
        )


# --------------------------------------------------------------------- AccountingPeriod


def test_period_close_gated():
    p, _ = AccountingPeriod.open(name="2026-07", currency="USD", correlation_id=CID)
    assert p.state.value == "open"
    evt = p.propose_close(runbook_id="RB-GL-PERIOD-CLOSE-001", correlation_id=CID)
    assert p.state.value == "close_proposed"
    assert evt.runbook_id == "RB-GL-PERIOD-CLOSE-001"
    p.mark_closed(close_reference="CLOSE-1", correlation_id=CID)
    assert p.state.value == "closed"


def test_period_close_requires_open():
    p, _ = AccountingPeriod.open(name="2026-07", currency="USD", correlation_id=CID)
    p.propose_close(runbook_id="RB-GL-PERIOD-CLOSE-001", correlation_id=CID)
    with pytest.raises(GlError):
        p.propose_close(runbook_id="RB-GL-PERIOD-CLOSE-001", correlation_id=CID)


# --------------------------------------------------------------------- event envelope


def test_envelope_shape_uses_snake_case_payload():
    je, evt = JournalEntry.create(
        period_id="p-9",
        currency="USD",
        description="rent",
        lines=_lines(),
        correlation_id=CID,
    )
    env = evt.envelope()
    assert env["eventType"] == "korenet.gl.journal_created.v1"
    assert env["source"] == "koregl"
    assert env["correlationId"] == CID
    assert env["payload"]["period_id"] == "p-9"
    assert env["payload"]["debit_total"] == {"amount": "100.00", "currency": "USD"}
    assert env["payload"]["lines"][0]["account_id"] == "a1"
