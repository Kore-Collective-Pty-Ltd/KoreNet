"""Structural guards for the payroll wiring inside the CRM portal app.

These assert that ``services/crm-portal/app.py`` actually consumes the payroll
policy module, funds treasury-first with a card-backed fallback, and carries the employee
KoreID through to the payment record. They are deliberately structural: the CRM
app is a single ~900KB module with no import-time-safe entry point, so a full
import is not viable in unit tests.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest

APP_PY = Path(__file__).resolve().parents[1] / "services" / "crm-portal" / "app.py"
# The CRM portal binds its SQL Server statements from an offline-authored plan
# catalog (main_pool_queries.main_query) since the SQL-only port in #7910.
CATALOG_JSON = APP_PY.with_name("main_pool_catalog.json")
SCHEMA_SQL = APP_PY.parent / "migrations" / "001_main_sqlserver.sql"


@pytest.fixture(scope="module")
def source() -> str:
    return APP_PY.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def catalog() -> dict:
    return json.loads(CATALOG_JSON.read_text(encoding="utf-8"))


def _main_query_args(source: str, plan_id: str) -> list[ast.Tuple]:
    """Value tuples passed to every ``main_query(plan_id, holes, values)`` call."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "main_query"
            and len(node.args) == 3
            and isinstance(node.args[0], ast.Constant)
            and node.args[0].value == plan_id
        ):
            assert isinstance(node.args[2], ast.Tuple), plan_id
            found.append(node.args[2])
    return found


def _payroll_payment_plan(catalog: dict) -> str:
    plans = [
        plan_id
        for plan_id, plan in catalog.items()
        if plan["sql"].startswith("MERGE crm.crm_payments")
        and "destination_kore_id" in plan["sql"]
    ]
    assert len(plans) == 1, plans
    return plans[0]


def test_source_account_delegates_to_policy_module(source: str) -> None:
    assert (
        "from payroll_card_vault_policy import resolve_payroll_source_account" in source
    )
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


def test_every_payroll_vault_selector_uses_the_card_backed_sql(
    source: str, catalog: dict
) -> None:
    selectors = re.findall(r'fetchrow\(\s*\*main_query\(\s*"(CRM_\d+)"', source)
    payroll_selectors = [
        s
        for s in selectors
        if catalog[s]["sql"].startswith("SELECT")
        and "VAULT_PAYROLL" in catalog[s]["sql"]
    ]

    # All five payroll funding sites must share the single card-backed selector.
    assert len(payroll_selectors) == 5
    card_backed = {catalog[s]["sql"] for s in payroll_selectors}
    assert len(card_backed) == 1, payroll_selectors
    sql = card_backed.pop()
    assert "JOIN crm.crm_instruments AS i ON i.id = v.instrument_id" in sql
    assert "v.vault_type = 'VAULT_PAYROLL'" in sql
    assert "v.status = 'ACTIVE'" in sql
    assert "i.status = 'ACTIVE'" in sql
    assert "i.instrument_type LIKE 'CARD_%'" in sql

    # No other authored plan may read the payroll vault from crm_vaults; the
    # survivors are the two UPDATEs that designate/undesignate it.
    for plan_id, plan in catalog.items():
        if "VAULT_PAYROLL" in plan["sql"] and plan["sql"] != sql:
            assert plan["sql"].startswith("UPDATE crm.crm_vaults"), plan_id

    # With the guarded constant excised, no remaining payroll-vault reference in
    # the app may read from crm_vaults inline either.
    without_constant = re.sub(
        r"PAYROLL_CARD_VAULT_SQL = \(.*?\n\)", "", source, flags=re.DOTALL
    )
    for match in re.finditer(r"VAULT_PAYROLL", without_constant):
        window = without_constant[max(0, match.start() - 400) : match.start()]
        assert "FROM crm_vaults" not in window, (
            "payroll vault is read outside PAYROLL_CARD_VAULT_SQL near: "
            f"{without_constant[match.start() - 120:match.start() + 60]!r}"
        )


def test_kore_id_is_validated_before_dispatch(source: str) -> None:
    assert "from payroll_card_vault_policy import normalize_employee_kore_id" in source
    assert (
        'destination_kore_id = normalize_employee_kore_id(emp.get("kore_id"))' in source
    )
    assert "Canonical KoreID required for payroll dispatch" in source


def test_payroll_payment_insert_is_arity_aligned(source: str, catalog: dict) -> None:
    plan_id = _payroll_payment_plan(catalog)
    sql = catalog[plan_id]["sql"]

    columns = re.search(r"AS crm_source \(([^)]*)\)", sql).group(1)
    n_columns = len([c for c in columns.split(",") if c.strip()])
    inserted = re.search(r"WHEN NOT MATCHED THEN INSERT \(([^)]*)\)", sql).group(1)
    assert [c.strip() for c in inserted.split(",")] == [
        c.strip() for c in columns.split(",")
    ]

    values = re.search(r"USING \(VALUES \(([^)]*)\)\)", sql).group(1)
    n_placeholders = len(values.split(","))
    max_placeholder = max(
        int(m) for m in re.findall(r"__crm_parameter_(\d+)__", values)
    )

    calls = _main_query_args(source, plan_id)
    assert len(calls) == 1, f"{plan_id} must be bound by exactly one call site"
    args = calls[0].elts
    n_args = len(args)
    assert isinstance(args[-1], ast.Name) and args[-1].id == "destination_kore_id"

    assert n_columns == n_placeholders == max_placeholder == n_args == 19


def test_destination_kore_id_is_persisted(catalog: dict) -> None:
    schema = SCHEMA_SQL.read_text(encoding="utf-8")
    table = re.search(
        r"CREATE TABLE crm\.\[crm_payments\] \((.*?)\n\);", schema, re.DOTALL
    ).group(1)
    assert "destination_kore_id NVARCHAR(MAX)" in table

    sql = catalog[_payroll_payment_plan(catalog)]["sql"]
    assert "destination_kore_id = crm_source.destination_kore_id" in sql
