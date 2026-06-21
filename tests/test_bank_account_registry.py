"""Tests for the bank-ledger account registry."""

from __future__ import annotations

import json

import pytest

from korenet_infrastructure.banking_rails.account_registry import (
    BUILTIN_ACCOUNTS,
    LedgerAccount,
    load_registry,
    pull_entries,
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
