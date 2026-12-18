"""The posting adapter's value is what it refuses, so most of these assert refusal."""

from decimal import Decimal

import pytest

from korenet_infrastructure.banking_rails.bank_posting_adapter import (
    BankPostingAdapter,
    BankPostingError,
    EvidenceKind,
    PostingEntry,
    PostingEvidence,
    entry_key,
)
from korenet_infrastructure.banking_rails.bank_profiles import (
    CSOB_SK_PROFILE,
    STANDARD_BANK_PROFILE,
)

SHA = "a" * 64


def _evidence(kind=EvidenceKind.STATEMENT, **kw):
    base = dict(
        kind=kind,
        source_sha256=SHA,
        bank_reference="BANKREF-1",
        received_at="2026-09-22T00:00:00Z",
    )
    base.update(kw)
    return PostingEvidence(**base)


def _entry(ref="E1", amount="100.00", credit=True):
    return PostingEntry(
        entry_ref=ref,
        amount=Decimal(amount),
        is_credit=credit,
        value_date="2026-09-22",
    )


def _adapter(profile=CSOB_SK_PROFILE, seen=None):
    rows = []
    return BankPostingAdapter(profile, rows.append, seen), rows


# --- evidence ---------------------------------------------------------------


def test_posting_without_a_traceable_hash_is_refused():
    with pytest.raises(BankPostingError, match="EVIDENCE_SHA256_INVALID"):
        _evidence(source_sha256="not-a-hash")


def test_uppercase_hash_is_refused_so_keys_cannot_differ_by_case():
    with pytest.raises(BankPostingError, match="EVIDENCE_SHA256_INVALID"):
        _evidence(source_sha256=SHA.upper())


def test_posting_without_the_banks_own_reference_is_refused():
    with pytest.raises(BankPostingError, match="EVIDENCE_BANK_REFERENCE_MISSING"):
        _evidence(bank_reference="   ")


def test_unverified_callback_is_refused():
    with pytest.raises(BankPostingError, match="CALLBACK_SIGNATURE_UNVERIFIED"):
        _evidence(kind=EvidenceKind.CALLBACK, signature_verified=False)


def test_verified_callback_is_accepted():
    ev = _evidence(kind=EvidenceKind.CALLBACK, signature_verified=True)
    assert ev.signature_verified


# --- funds credited ---------------------------------------------------------


def test_status_report_never_claims_funds_credited():
    adapter, _ = _adapter()
    result = adapter.post(
        "ST-1", [_entry()], _evidence(EvidenceKind.STATUS_REPORT), "EUR"
    )
    assert result.funds_credited is False


def test_statement_supports_funds_credited():
    adapter, _ = _adapter()
    result = adapter.post("ST-1", [_entry()], _evidence(), "EUR")
    assert result.funds_credited is True


# --- refusals that protect the ledger ---------------------------------------


def test_currency_mismatch_is_refused_rather_than_converted():
    adapter, rows = _adapter()
    with pytest.raises(BankPostingError, match="CURRENCY_MISMATCH"):
        adapter.post("ST-1", [_entry()], _evidence(), "USD")
    assert rows == []


def test_unbalanced_statement_posts_nothing_at_all():
    adapter, rows = _adapter()
    entries = [_entry("E1", "100.00"), _entry("E2", "50.00")]
    with pytest.raises(BankPostingError, match="BANK_STATEMENT_UNBALANCED"):
        adapter.post(
            "ST-1",
            entries,
            _evidence(),
            "EUR",
            opening_balance=Decimal("0.00"),
            closing_balance=Decimal("999.00"),
        )
    assert rows == [], "a partial post leaves a ledger that looks reconciled and is not"


def test_balanced_statement_posts_every_entry():
    adapter, rows = _adapter()
    entries = [_entry("E1", "100.00"), _entry("E2", "40.00", credit=False)]
    result = adapter.post(
        "ST-1",
        entries,
        _evidence(),
        "EUR",
        opening_balance=Decimal("10.00"),
        closing_balance=Decimal("70.00"),
    )
    assert result.posted_count == 2
    assert len(rows) == 2


def test_float_amount_is_refused():
    with pytest.raises(BankPostingError, match="ENTRY_AMOUNT_TYPE"):
        PostingEntry(
            entry_ref="E1", amount=100.0, is_credit=True, value_date="2026-09-22"
        )


def test_negative_amount_is_refused_direction_is_a_flag():
    with pytest.raises(BankPostingError, match="ENTRY_AMOUNT_NOT_POSITIVE"):
        PostingEntry(
            entry_ref="E1",
            amount=Decimal("-5.00"),
            is_credit=True,
            value_date="2026-09-22",
        )


def test_repeated_entry_ref_within_one_statement_is_refused():
    adapter, rows = _adapter()
    with pytest.raises(BankPostingError, match="ENTRY_REF_DUPLICATED_IN_STATEMENT"):
        adapter.post("ST-1", [_entry("E1"), _entry("E1")], _evidence(), "EUR")
    assert rows == []


# --- idempotency and isolation ----------------------------------------------


def test_replaying_a_statement_does_not_double_post():
    seen = set()
    adapter, rows = _adapter(seen=seen)
    adapter.post("ST-1", [_entry()], _evidence(), "EUR")
    again = adapter.post("ST-1", [_entry()], _evidence(), "EUR")
    assert again.posted_count == 0
    assert len(again.duplicates) == 1
    assert len(rows) == 1


def test_two_banks_sharing_a_statement_id_do_not_collide():
    assert entry_key("CEKOSKBX", "ST-1", "E1") != entry_key("SBZAZAJJ", "ST-1", "E1")


def test_unregistered_bic_fails_closed():
    with pytest.raises(KeyError, match="no ledger-sync profile"):
        BankPostingAdapter.for_bic("NOSUCHBIC", lambda row: None)


def test_row_carries_the_vault_without_asserting_bank_funds():
    adapter, rows = _adapter(STANDARD_BANK_PROFILE)
    adapter.post("ST-9", [_entry()], _evidence(), "ZAR")
    row = rows[0]
    assert row["vaultId"] == STANDARD_BANK_PROFILE.vault_id
    assert row["evidenceSha256"] == SHA
    assert row["bankReference"] == "BANKREF-1"
    assert row["direction"] == "CREDIT"
