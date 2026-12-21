"""Guards for ČSOB SK ledger sync: no unbalanced posting, idempotent replay,
exact money, and vault drift reported rather than corrected."""

from decimal import Decimal

import pytest

from korenet_infrastructure.banking_rails.bank_ledger_ingestion import (
    BankStatement,
    LedgerEntry,
)
from korenet_infrastructure.banking_rails.csob_sk_ledger_sync import (
    CsobSkLedgerSync,
    CsobSkLedgerSyncError,
)

ACCOUNT = "SK8675000000004034671206"


def _entry(ref: str, side: str, amount: str, **kw) -> LedgerEntry:
    return LedgerEntry(
        entry_ref=ref,
        side=side,
        amount=amount,
        currency="EUR",
        value_date="2026-09-19",
        counterparty=kw.get("counterparty", "Counterparty s.r.o."),
        remittance=kw.get("remittance", "INV-1"),
        uetr=kw.get("uetr"),
    )


def _statement(entries=None, opening="1000.00", closing=None, currency="EUR"):
    entries = (
        entries
        if entries is not None
        else [
            _entry("E1", "CREDIT", "250.50"),
            _entry("E2", "DEBIT", "100.25"),
        ]
    )
    if closing is None:
        total = Decimal(opening)
        for e in entries:
            total += Decimal(str(e.amount)) if e.is_credit else -Decimal(str(e.amount))
        closing = str(total)
    return BankStatement(
        statement_id="STMT-2026-09-19-001",
        account=ACCOUNT,
        currency=currency,
        opening_balance=Decimal(opening),
        closing_balance=Decimal(closing),
        entries=entries,
    )


def test_balanced_statement_posts_every_entry():
    sync = CsobSkLedgerSync()
    result = sync.sync_statement(_statement())
    assert result.posted_count == 2
    assert result.credits == Decimal("250.50")
    assert result.debits == Decimal("100.25")
    assert result.closing_balance == Decimal("1150.25")


def test_unbalanced_statement_posts_nothing():
    sync = CsobSkLedgerSync()
    bad = _statement(closing="9999.99")
    with pytest.raises(CsobSkLedgerSyncError, match="does not balance"):
        sync.sync_statement(bad)
    assert sync.posted_entry_ids() == ()
    assert sync.vault_balance() == Decimal("0.00")


def test_replaying_a_statement_does_not_double_post():
    sync = CsobSkLedgerSync()
    first = sync.sync_statement(_statement())
    balance_after_first = sync.vault_balance()

    second = sync.sync_statement(_statement())
    assert second.posted_count == 0
    assert sorted(second.skipped_entry_refs) == ["E1", "E2"]
    assert sync.vault_balance() == balance_after_first
    assert len(sync.posted_entry_ids()) == first.posted_count


def test_vault_balance_is_derived_from_posted_entries():
    sync = CsobSkLedgerSync()
    sync.sync_statement(_statement())
    # 250.50 credit - 100.25 debit
    assert sync.vault_balance() == Decimal("150.25")


def test_non_eur_statement_is_rejected():
    sync = CsobSkLedgerSync()
    with pytest.raises(CsobSkLedgerSyncError, match="EUR"):
        sync.sync_statement(_statement(currency="USD"))


def test_vault_drift_is_reported_not_corrected():
    sync = CsobSkLedgerSync()
    result = sync.sync_statement(_statement())
    reconciled = sync.reconcile_vault(result, Decimal("1100.00"))
    assert reconciled.reconciled is False
    assert reconciled.drift == Decimal("-50.25")
    # The ledger is untouched by reconciliation.
    assert sync.vault_balance() == Decimal("150.25")


def test_vault_agreement_is_reported():
    sync = CsobSkLedgerSync()
    result = sync.sync_statement(_statement())
    reconciled = sync.reconcile_vault(result, Decimal("1150.25"))
    assert reconciled.reconciled is True
    assert reconciled.drift == Decimal("0.00")


def test_idempotency_key_is_bound_to_bic_statement_and_entry():
    a = CsobSkLedgerSync.entry_key("STMT-1", "E1")
    assert a == CsobSkLedgerSync.entry_key("STMT-1", "E1")
    assert a != CsobSkLedgerSync.entry_key("STMT-2", "E1")
    assert a != CsobSkLedgerSync.entry_key("STMT-1", "E2")


def test_uetr_is_carried_into_the_common_ledger():
    uetr = "0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0"
    sync = CsobSkLedgerSync()
    result = sync.sync_statement(
        _statement(entries=[_entry("E1", "CREDIT", "10.00", uetr=uetr)])
    )
    entry = sync.ledger._entries[result.posted_entry_ids[0]]
    assert entry.uetr_dashed == uetr
    assert entry.vault_id == sync.vault_id


def test_sub_cent_amounts_do_not_silently_drift():
    # A statement whose entries carry more precision than EUR must still reconcile
    # exactly against the bank's stated closing balance.
    entries = [_entry("E1", "CREDIT", "0.01"), _entry("E2", "CREDIT", "0.02")]
    sync = CsobSkLedgerSync()
    result = sync.sync_statement(_statement(entries=entries, opening="0.00"))
    assert result.closing_balance == Decimal("0.03")
    assert sync.vault_balance() == Decimal("0.03")
