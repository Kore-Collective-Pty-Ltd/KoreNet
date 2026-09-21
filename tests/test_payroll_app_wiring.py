"""Structural guards for the payroll wiring inside the CRM portal app.

These assert that ``services/crm-portal/app.py`` actually consumes the payroll
policy module, funds treasury-first with a card-backed fallback, and carries the employee
KoreID through to the payment record. They are deliberately structural: the CRM
app is a single ~900KB module with no import-time-safe entry point, so a full
import is not viable in unit tests.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest


APP_PY = Path(__file__).resolve().parents[1] / "services" / "crm-portal" / "app.py"


@pytest.fixture(scope="module")
def source() -> str:
    return APP_PY.read_text(encoding="utf-8")


def test_source_account_delegates_to_policy_module(source: str) -> None:
    assert "from payroll_card_vault_policy import resolve_payroll_source_account" in source
    assert "return resolve_payroll_source_account(" in source


def test_card_vault_sql_requires_active_card_instrument(source: str) -> None:
    match = re.search(r"PAYROLL_CARD_VAULT_SQL = \((.*?)\n\)", source, re.DOTALL)
    assert match, "PAYROLL_CARD_VAULT_SQL constant is missing"
    sql = match.group(1)

    assert "JOIN crm_instruments i ON i.id = v.instrument_id" in sql
    assert "v.vault_type='VAULT_PAYROLL'" in sql
    assert "v.status='ACTIVE'" in sql
    assert "i.status='ACTIVE'" in sql
    assert "i.instrument_type LIKE 'CARD_%'" in sql


def test_every_payroll_vault_selector_uses_the_card_backed_sql(source: str) -> None:
    selectors = re.findall(r"fetchrow\(\s*([A-Za-z_\"']+)", source)
    payroll_selectors = [s for s in selectors if s == "PAYROLL_CARD_VAULT_SQL"]

    # All five payroll funding sites must share the single card-backed selector.
    assert len(payroll_selectors) == 5

    # With the guarded constant excised, no remaining payroll-vault reference may
    # read from crm_vaults; the survivors are the docstring and the two UPDATEs
    # that designate/undesignate the payroll vault.
    without_constant = re.sub(
        r"PAYROLL_CARD_VAULT_SQL = \(.*?\n\)", "", source, flags=re.DOTALL
    )
    for match in re.finditer(r"VAULT_PAYROLL", without_constant):
        window = without_constant[max(0, match.start() - 400):match.start()]
        assert "FROM crm_vaults" not in window, (
            "payroll vault is read outside PAYROLL_CARD_VAULT_SQL near: "
            f"{without_constant[match.start() - 120:match.start() + 60]!r}"
        )


def test_kore_id_is_validated_before_dispatch(source: str) -> None:
    assert "from payroll_card_vault_policy import normalize_employee_kore_id" in source
    assert "destination_kore_id = normalize_employee_kore_id(emp.get(\"kore_id\"))" in source
    assert "Canonical KoreID required for payroll dispatch" in source


def test_payroll_payment_insert_is_arity_aligned(source: str) -> None:
    start = source.index('"""INSERT INTO crm_payments')
    while "destination_kore_id" not in source[start:start + 900]:
        start = source.index('"""INSERT INTO crm_payments', start + 1)
    block = source[start:start + 3600]

    columns = block[block.index("(") + 1:block.index(")")]
    n_columns = len([c for c in columns.replace("\n", " ").split(",") if c.strip()])

    values = re.search(r"VALUES \(([^)]*)\)", block).group(1)
    n_placeholders = len(values.split(","))
    max_placeholder = max(int(m) for m in re.findall(r"\$(\d+)", values))

    tail = block[block.index("updated_at = NOW()"):]
    arg_block = tail[tail.index('"""') + 3:tail.index("\n                    )")]
    n_args = len([a for a in arg_block.split("\n") if a.strip().rstrip(",")])

    assert n_columns == n_placeholders == max_placeholder == n_args == 19


def test_destination_kore_id_is_persisted(source: str) -> None:
    assert "ADD COLUMN IF NOT EXISTS destination_kore_id TEXT" in source
    assert "destination_kore_id = EXCLUDED.destination_kore_id" in source
