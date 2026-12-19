<<<<<<< origin/main
"""Decision-logic guards for the binding account_context backfill.

The write itself is a single UPDATE; what matters is that the script refuses to
invent or overwrite an account number, so classify() is tested directly.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

MODULE_PATH = (
    pathlib.Path(__file__).resolve().parents[2]
    / "Scripts"
    / "backfill_bank_vault_binding_account_context.py"
)

spec = importlib.util.spec_from_file_location("backfill_account_context", MODULE_PATH)
assert spec and spec.loader
backfill = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = backfill
spec.loader.exec_module(backfill)


def row(**overrides):
    base = {
        "bank_id": "FNB",
        "vault_id": "FNB-ZAR-VAULT-TREASURY-627921",
        "account_context": None,
        "pairing_id": "PAIR-FNB-KC-63193789155",
        "account_number": "63193789155",
        "swift_code": "FIRNZAJJ",
        "pairing_active": True,
    }
    base.update(overrides)
    return base


def test_backfills_when_the_column_is_empty_and_the_pairing_is_sound():
    action, _ = backfill.classify(row())
    assert action == "BACKFILL"


def test_is_idempotent_once_the_value_matches():
    action, _ = backfill.classify(row(account_context="63193789155"))
    assert action == "ALREADY"


def test_refuses_to_overwrite_a_different_account():
    action, reason = backfill.classify(row(account_context="99999999999"))
    assert action == "CONFLICT"
    assert "refusing to overwrite" in reason


def test_skips_a_vault_with_no_pairing_rather_than_inventing_one():
    action, _ = backfill.classify(row(account_number=None, pairing_id=None))
    assert action == "SKIP"


def test_skips_an_inactive_pairing():
    action, _ = backfill.classify(row(pairing_active=False))
    assert action == "SKIP"


@pytest.mark.parametrize("swift", ["FIRNZAJJXXX", "SBZAZAJJ", ""])
def test_skips_when_the_pairing_belongs_to_another_bank(swift):
    action, reason = backfill.classify(row(swift_code=swift))
    assert action == "SKIP"
    assert "SWIFT" in reason


def test_an_unmapped_bank_is_not_swift_checked_but_still_backfills():
    action, _ = backfill.classify(row(bank_id="OTHER", swift_code="ANYTHING"))
    assert action == "BACKFILL"


def test_apply_requires_the_exact_confirmation_phrase(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["backfill", "--apply", "--confirm", "wrong"])
    assert backfill.main() == 2
    assert "REFUSED" in capsys.readouterr().out
=======
"""Retirement contract for the archived legacy scripts.

The former executable contract remains in Git history. Do not import or restore
archived financial tooling: it uses a retired persistence backend.
"""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RETIRED_SCRIPTS = ("backfill_bank_vault_binding_account_context.py",)


@pytest.mark.parametrize("filename", RETIRED_SCRIPTS)
def test_retired_script_is_not_available_for_active_execution(filename):
    assert not (ROOT / "Scripts" / filename).exists()
    assert (ROOT / "retired" / "pg-scripts" / filename).is_file()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
