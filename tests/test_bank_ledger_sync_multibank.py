"""Multi-bank ledger sync: FNB and Standard Bank use the same reconciliation
path as CSOB, with per-bank vault attribution and idempotency."""

from decimal import Decimal

import pytest

from korenet_infrastructure.banking_rails.bank_ledger_ingestion import (
    BankStatement,
    LedgerEntry,
)
from korenet_infrastructure.banking_rails.bank_profiles import (
    CSOB_SK_PROFILE,
    FNB_PROFILE,
    STANDARD_BANK_PROFILE,
    BankProfile,
    profile_for,
    registered_bics,
    with_account,
)
from korenet_infrastructure.banking_rails.csob_sk_ledger_sync import (
    CsobSkLedgerSync,
    CsobSkLedgerSyncError,
)

SB_ACCOUNT = "12345675279"
FNB_ACCOUNT = "62792146273"


def _statement(account, currency, entries, opening="1000.00"):
    total = Decimal(opening)
    for e in entries:
        total += Decimal(str(e.amount)) if e.is_credit else -Decimal(str(e.amount))
    return BankStatement(
        statement_id=f"STMT-{account}",
        account=account,
        currency=currency,
        opening_balance=Decimal(opening),
        closing_balance=total,
        entries=entries,
    )


def _entry(ref, side, amount, currency):
    return LedgerEntry(
        entry_ref=ref,
        side=side,
        amount=amount,
        currency=currency,
        value_date="2026-09-21",
        counterparty="Counterparty",
        remittance="INV-1",
    )


def test_all_three_banks_are_registered():
    assert registered_bics() == ("BSHROMRU", "CEKOSKBX", "CITIUS33", "FIRNZAJJ", "SBZAZAJJ")
    assert profile_for("sbzazajj").bic == "SBZAZAJJ"


def test_sohar_attributes_to_a_fresh_vault_not_the_config_record():
    # Attributing to `oman_sohar_islamic_banking` would stack bank-confirmed
    # credits on top of an unconfirmed OMR 12bn config figure.
    sohar = profile_for("BSHROMRU")
    assert sohar.vault_id == "VAULT-BSHROMRU"
    assert sohar.currency == "OMR"
    assert sohar.country_iso2 == "OM"


def test_sohar_has_no_account_until_the_bank_confirms_one():
    assert profile_for("BSHROMRU").account_identifier == ""


def test_sohar_attributes_to_a_fresh_vault_not_the_config_record():
    # Attributing to `oman_sohar_islamic_banking` would stack bank-confirmed
    # credits on top of an unconfirmed OMR 12bn config figure.
    sohar = profile_for("BSHROMRU")
    assert sohar.vault_id == "VAULT-BSHROMRU"
    assert sohar.currency == "OMR"
    assert sohar.account_identifier == ""


def test_unknown_bic_fails_closed():
    with pytest.raises(KeyError, match="no ledger-sync profile"):
        profile_for("NOSUCHBIC")


def test_a_profile_requires_a_vault():
    with pytest.raises(ValueError, match="vault_id"):
        BankProfile(
            bic="ZZTESTZZ",
            bank_name="X",
            country_iso2="ZA",
            currency="ZAR",
            vault_id="",
        )


def test_standard_bank_statement_posts_against_its_own_vault():
    sync = CsobSkLedgerSync(profile=STANDARD_BANK_PROFILE)
    assert sync.vault_id == "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203"
    result = sync.sync_statement(
        _statement(SB_ACCOUNT, "ZAR", [_entry("E1", "CREDIT", "250.50", "ZAR")])
    )
    assert result.posted_count == 1
    assert sync.vault_balance() == Decimal("250.50")
    entry = sync.ledger._entries[result.posted_entry_ids[0]]
    assert entry.vault_id == "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203"
    assert entry.currency == "ZAR"
    assert entry.country_iso2 == "ZA"


def test_fnb_statement_posts_against_the_fnb_vault():
    sync = CsobSkLedgerSync(profile=FNB_PROFILE)
    result = sync.sync_statement(
        _statement(FNB_ACCOUNT, "ZAR", [_entry("E1", "CREDIT", "100.00", "ZAR")])
    )
    entry = sync.ledger._entries[result.posted_entry_ids[0]]
    assert entry.vault_id == "FNB-ZAR-VAULT-TREASURY-627921"


def test_wrong_currency_for_the_bank_is_refused():
    sync = CsobSkLedgerSync(profile=STANDARD_BANK_PROFILE)
    with pytest.raises(CsobSkLedgerSyncError, match="ZAR"):
        sync.sync_statement(
            _statement(SB_ACCOUNT, "EUR", [_entry("E1", "CREDIT", "1.00", "EUR")])
        )


def test_idempotency_key_is_scoped_per_bank():
    # The same statement id and entry ref at two banks are different facts.
    sb = CsobSkLedgerSync.entry_key("STMT-1", "E1", "SBZAZAJJ")
    fnb = CsobSkLedgerSync.entry_key("STMT-1", "E1", "FIRNZAJJ")
    assert sb != fnb


def test_two_banks_do_not_share_a_vault_balance():
    ledger_sb = CsobSkLedgerSync(profile=STANDARD_BANK_PROFILE)
    ledger_fnb = CsobSkLedgerSync(profile=FNB_PROFILE)
    ledger_sb.sync_statement(
        _statement(SB_ACCOUNT, "ZAR", [_entry("E1", "CREDIT", "10.00", "ZAR")])
    )
    ledger_fnb.sync_statement(
        _statement(FNB_ACCOUNT, "ZAR", [_entry("E1", "CREDIT", "99.00", "ZAR")])
    )
    assert ledger_sb.vault_balance() == Decimal("10.00")
    assert ledger_fnb.vault_balance() == Decimal("99.00")


def test_unbalanced_statement_is_refused_for_every_bank():
    for profile, account in (
        (STANDARD_BANK_PROFILE, SB_ACCOUNT),
        (FNB_PROFILE, FNB_ACCOUNT),
        (CSOB_SK_PROFILE, "SK8675000000004034671206"),
    ):
        sync = CsobSkLedgerSync(profile=profile)
        stmt = BankStatement(
            statement_id="BAD",
            account=account,
            currency=profile.currency,
            opening_balance=Decimal("0.00"),
            closing_balance=Decimal("9999.00"),
            entries=[_entry("E1", "CREDIT", "1.00", profile.currency)],
        )
        with pytest.raises(CsobSkLedgerSyncError, match="does not balance"):
            sync.sync_statement(stmt)
        assert sync.posted_entry_ids() == ()


def test_account_can_be_bound_to_a_profile():
    bound = with_account(STANDARD_BANK_PROFILE, SB_ACCOUNT)
    assert bound.account_identifier == SB_ACCOUNT
    assert bound.vault_id == STANDARD_BANK_PROFILE.vault_id
    # Original is frozen and untouched.
    assert STANDARD_BANK_PROFILE.account_identifier == ""


def test_vault_drift_is_reported_per_bank():
    sync = CsobSkLedgerSync(profile=STANDARD_BANK_PROFILE)
    result = sync.sync_statement(
        _statement(SB_ACCOUNT, "ZAR", [_entry("E1", "CREDIT", "250.50", "ZAR")])
    )
    reconciled = sync.reconcile_vault(result, Decimal("999.00"))
    assert reconciled.reconciled is False
    assert reconciled.vault_id == "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203"
