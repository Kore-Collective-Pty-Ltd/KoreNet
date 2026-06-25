"""Tests for the bank-ledger account registry."""

from __future__ import annotations

import json

import pytest

from korenet_infrastructure.banking_rails.account_registry import (
    BUILTIN_ACCOUNTS,
    LedgerAccount,
    load_registry,
    pull_entries,
    slugify,
)


def test_builtins_present_and_unique_labels():
    labels = [a.label for a in BUILTIN_ACCOUNTS]
    assert len(labels) == len(set(labels)), "labels must be unique"
    # The entities registered on request.
    for expected in (
        "maiden-fnb-bw",
        "kore-collective-capitec-business",
        "capiteous-capitec",
        "kore-chain-ptyltd",
        "dixon-attorneys",
        "ambient-morrison-connect",
    ):
        assert expected in labels


def test_multiple_accounts_same_bic():
    capitec = [a for a in BUILTIN_ACCOUNTS if a.bic == "CABLZAJJ"]
    assert len(capitec) >= 2, "registry must support >1 account per bank (Capitec)"


def test_builtins_have_no_hardcoded_account_numbers():
    # Doctrine: no real account numbers committed in the repo.
    for a in BUILTIN_ACCOUNTS:
        assert a.account == "", f"{a.label} must not hardcode an account number"
        assert not a.is_pullable, f"{a.label} must be non-pullable until filled"


def test_currency_validation():
    with pytest.raises(ValueError):
        LedgerAccount(
            label="bad", holder="x", bank="y", bic="Z", country="ZA", currency="ZARR"
        )


def test_pull_entries_skips_unfilled():
    entries, skipped = pull_entries(BUILTIN_ACCOUNTS)
    assert entries == []  # nothing filled
    skipped_labels = {s["label"] for s in skipped}
    assert "maiden-fnb-bw" in skipped_labels
    # FNB BW has a BIC but no account -> missing only the account.
    fnb = next(s for s in skipped if s["label"] == "maiden-fnb-bw")
    assert fnb["missing"] == ["account"]
    # Kore Chain has neither bic nor account.
    kc = next(s for s in skipped if s["label"] == "kore-chain-ptyltd")
    assert set(kc["missing"]) == {"bic", "account"}


def test_registry_override_fills_account():
    env = {
        "BANK_LEDGER_REGISTRY": json.dumps(
            {
                "maiden-fnb-bw": {"account": "62001234567"},
                "kore-chain-ptyltd": {"bic": "FIRNZAJJ", "account": "62559988776"},
            }
        )
    }
    reg = load_registry(env)
    by_label = {a.label: a for a in reg}
    assert by_label["maiden-fnb-bw"].account == "62001234567"
    assert by_label["maiden-fnb-bw"].is_pullable
    assert by_label["kore-chain-ptyltd"].bic == "FIRNZAJJ"
    assert by_label["kore-chain-ptyltd"].is_pullable

    entries, _ = pull_entries(reg)
    labels = {label for (_bic, _acct, label) in entries}
    assert "maiden-fnb-bw" in labels
    assert "kore-chain-ptyltd" in labels


def test_registry_override_adds_new_account():
    env = {
        "BANK_LEDGER_REGISTRY": json.dumps(
            {
                "new-entity-rbc": {
                    "holder": "New Entity Inc",
                    "bank": "Royal Bank of Canada",
                    "bic": "ROYCCAT2",
                    "country": "CA",
                    "currency": "CAD",
                    "account": "00123-0987654",
                }
            }
        )
    }
    reg = load_registry(env)
    by_label = {a.label: a for a in reg}
    assert "new-entity-rbc" in by_label
    assert by_label["new-entity-rbc"].is_pullable
    assert by_label["new-entity-rbc"].currency == "CAD"


def test_invalid_registry_json_fails_closed():
    with pytest.raises(SystemExit):
        load_registry({"BANK_LEDGER_REGISTRY": "{not-json"})


def test_unset_bracket_account_not_pullable():
    a = LedgerAccount(
        label="x", holder="h", bank="b", bic="ABCDZAJJ", country="ZA",
        currency="ZAR", account="<SET-account>",
    )
    assert not a.has_account
    assert not a.is_pullable


def test_slugify():
    assert slugify("Kore Collective (Pty) Ltd") == "kore-collective-pty-ltd"
    assert slugify("  BW  Maiden  ") == "bw-maiden"
    assert slugify("") == "account"


def test_crm_accounts_merged():
    crm = [
        {
            "holder": "Acme (Pty) Ltd",
            "bank": "First National Bank",
            "bic": "FIRNZAJJ",
            "country": "ZA",
            "currency": "ZAR",
            "account": "62123456789",
        },
        {
            "beneficiary": "Beta Trust",
            "bank_name": "Capitec",
            "swift_bic": "CABLZAJJ",
            "currency": "ZAR",
            "account_number": "4700099887766",
        },
    ]
    env = {"CRM_ACCOUNTS_JSON": json.dumps(crm)}
    reg = load_registry(env)
    by_label = {a.label: a for a in reg}
    # Built-ins still present.
    assert "maiden-fnb-bw" in by_label
    # CRM accounts added and pullable.
    crm_entries = [a for a in reg if a.label.startswith("crm-")]
    assert len(crm_entries) == 2
    assert all(a.is_pullable for a in crm_entries)
    entries, _ = pull_entries(reg)
    labels = {label for (_b, _a, label) in entries}
    assert any(l.startswith("crm-acme") for l in labels)
    assert any(l.startswith("crm-beta-trust") for l in labels)


def test_crm_accounts_invalid_json_fails_closed():
    with pytest.raises(SystemExit):
        load_registry({"CRM_ACCOUNTS_JSON": "{not-an-array"})


def test_crm_accounts_must_be_array():
    with pytest.raises(SystemExit):
        load_registry({"CRM_ACCOUNTS_JSON": json.dumps({"a": 1})})


def test_crm_iban_fallback_when_no_account_number():
    crm = [{"beneficiary": "Euro Co", "bic": "DEUTDEFF", "currency": "EUR",
            "iban": "DE89370400440532013000"}]
    reg = load_registry({"CRM_ACCOUNTS_JSON": json.dumps(crm)})
    euro = next(a for a in reg if a.label.startswith("crm-euro-co"))
    assert euro.account == "DE89370400440532013000"
    assert euro.is_pullable


def test_fnb_builtins_are_south_africa():
    by_label = {a.label: a for a in BUILTIN_ACCOUNTS}
    assert by_label["maiden-fnb-bw"].bic == "FIRNZAJJ"
    assert by_label["maiden-fnb-bw"].country == "ZA"
    assert by_label["ambient-morrison-connect"].bic == "FIRNZAJJ"
