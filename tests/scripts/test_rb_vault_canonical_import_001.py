import importlib.util
from pathlib import Path

MODULE_PATH = (
    Path(__file__).resolve().parents[2] / "Scripts" / "rb_vault_canonical_import_001.py"
)
SPEC = importlib.util.spec_from_file_location("vault_canonical_import", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def test_vault_type_is_conservative_and_deterministic():
    assert MODULE.vault_type("CITIBANK-NEM-PERPETUAL") == 5
    assert MODULE.vault_type("KORE-SOVEREIGN-VAULT") == 3
    assert MODULE.vault_type("VAULT-KORE-TREASURY-ZAR") == 2
    assert MODULE.vault_type("CABLZAJJ_CORRIDOR") == 0


def test_sql_enforces_locked_zero_balance_quarantine():
    assert "'QUARANTINED'" in MODULE.INSERT_VAULT_SQL
    assert "TRUE" in MODULE.INSERT_VAULT_SQL
    assert 'INSERT INTO public."VaultBalances"' in MODULE.INSERT_BALANCE_SQL
    assert "0, 0, NOW()" in MODULE.INSERT_BALANCE_SQL


def test_inventory_is_bounded_to_reference_sources():
    assert "linked_bank_accounts" in MODULE.INVENTORY_SQL
    assert '"BankAccountPairings"' in MODULE.INVENTORY_SQL
    assert "nostro_accounts" in MODULE.INVENTORY_SQL
    assert "NOT EXISTS" in MODULE.INVENTORY_SQL
