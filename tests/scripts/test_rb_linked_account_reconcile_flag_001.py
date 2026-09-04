import importlib.util
import pathlib
import re

MODULE_PATH = (
    pathlib.Path(__file__).resolve().parents[2]
    / "Scripts"
    / "rb_linked_account_reconcile_flag_001.py"
)

spec = importlib.util.spec_from_file_location("rb_recon", MODULE_PATH)
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)

SQL = " ".join(rb.CANDIDATE_SQL.split())


def test_requires_the_nostro_to_be_reconciled():
    assert "n.is_reconciled = true" in SQL


def test_only_considers_unreconciled_links():
    assert "l.is_reconciled = false" in SQL


def test_requires_the_balances_to_agree_exactly():
    assert "l.available_balance = n.current_balance" in SQL


def test_matches_on_account_swift_and_currency():
    assert "n.account_number" in SQL and "l.account_number" in SQL
    assert "n.swift_code" in SQL and "l.swift_code" in SQL
    assert "n.currency" in SQL and "l.currency" in SQL


def test_does_not_join_on_vault_id():
    # A link and its nostro may legitimately sit under different vaults.
    assert not re.search(r"n\.vault_id\s*=\s*l\.vault_id", SQL)


def test_account_match_ignores_formatting():
    assert "regexp_replace" in SQL


def test_describe_surfaces_both_balances_for_review():
    rows = [("LINK-A", "10277185279", "SBZAZAJJ", "ZAR", 9500000,
             "KORE-ENT-F2810EDB-EDD7", 9500000, "2026-08-30")]
    described = rb.describe(rows)[0]
    assert described["linkId"] == "LINK-A"
    assert described["linkBalance"] == "9500000"
    assert described["nostroBalance"] == "9500000"
    assert described["nostroAccountId"] == "KORE-ENT-F2810EDB-EDD7"


def test_runbook_identity_is_pinned():
    assert rb.RUNBOOK_ID == "RB-LINKED-ACCOUNT-RECONCILE-FLAG-001"
    assert rb.REQUESTED_ACTION == "RECONCILE_LINKED_ACCOUNTS_WITH_NOSTRO_EVIDENCE"
