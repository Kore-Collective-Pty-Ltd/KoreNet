"""Guards the per-domain schema list against drift.

KoreNet.Persistence routes each domain to its own schema inside the
consolidated ``KoreNetProd`` Azure SQL database. Five of those schemas were
missing on the server, so those tables could never initialise. The bootstrap
migration must stay in step with sql_database.py: if a new DB_* schema
default is added there and not here, the same silent gap reappears.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SQL_DATABASE = REPO / "korenet_infrastructure" / "persistence" / "sql_database.py"
MIGRATION = (
    REPO
    / "Fabric.Data"
    / "Migrations"
    / "20260801000001_CreateMissingKoreNetDatabases.py"
)

# Schemas that already existed in KoreNetProd and are therefore out of scope
# for the bootstrap migration.
PRE_EXISTING = {
    "fabric",
    "persistence",
    "onboarding",
    "topology",
    "crm",
}


def _declared_schemas() -> set[str]:
    src = SQL_DATABASE.read_text(encoding="utf-8")
    return set(
        re.findall(
            r'DB_[A-Z_]+\s*=\s*os\.environ\.get\("[^"]+",\s*"([a-z0-9_]+)"\)', src
        )
    )


def test_persistence_declares_the_expected_schema_set() -> None:
    declared = _declared_schemas()
    assert declared, "no DB_* defaults found in sql_database.py"
    assert (
        PRE_EXISTING <= declared
    ), "a pre-existing schema vanished from sql_database.py"


def test_migration_covers_every_schema_not_already_present() -> None:
    declared = _declared_schemas()
    migration = MIGRATION.read_text(encoding="utf-8")

    for schema in sorted(declared - PRE_EXISTING):
        assert f'"{schema}"' in migration, (
            f"{schema} is declared in sql_database.py but the bootstrap migration "
            "does not create it, so its tables can never initialise"
        )


def test_migration_creates_no_tables() -> None:
    # The application initialises tables itself on first connect; duplicating
    # that DDL here would let the two definitions drift apart. Only SQL actually
    # handed to the driver is checked - the docstring legitimately names the DDL
    # it deliberately avoids.
    import ast

    tree = ast.parse(MIGRATION.read_text(encoding="utf-8"))
    executed: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        if name not in {"execute", "SQL"}:
            continue
        for arg in node.args:
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                executed.append(arg.value.upper())

    assert executed, "expected the migration to issue at least one SQL statement"
    assert not any("CREATE TABLE" in stmt for stmt in executed)


def test_migration_refuses_to_guess_credentials() -> None:
    migration = MIGRATION.read_text(encoding="utf-8")
    assert (
        "raise SystemExit" in migration
    ), "migration must fail closed without an explicit conn string"


def test_migration_rejects_unsafe_schema_identifiers() -> None:
    spec = importlib.util.spec_from_file_location(
        "schema_bootstrap_migration", MIGRATION
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module._validate_schema("monitoring") == "monitoring"
    with pytest.raises(ValueError, match="Invalid Azure SQL schema identifier"):
        module._validate_schema("monitoring]; DROP TABLE fabric.audit_trail")


@pytest.mark.parametrize(
    "schema",
    ["fabric", "persistence", "onboarding", "topology", "swift", "schema_123"],
)
def test_sql_database_accepts_valid_schema_identifiers(schema: str) -> None:
    from korenet_infrastructure.persistence.sql_database import KoreNetSqlDatabase

    database = KoreNetSqlDatabase(connection_string="", database=schema)
    assert database._schema == schema


@pytest.mark.parametrize(
    "schema",
    ["bad-name", "bad.name", "bad name", "1invalid", "x; DROP TABLE users"],
)
def test_sql_database_rejects_invalid_schema_identifiers(schema: str) -> None:
    from korenet_infrastructure.persistence.sql_database import KoreNetSqlDatabase

    with pytest.raises(ValueError, match="valid SQL identifier"):
        KoreNetSqlDatabase(connection_string="", database=schema)


def test_legacy_pg_schema_skip_flag_still_skips_sql_boot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from korenet_infrastructure.persistence import sql_database

    calls: list[str] = []
    monkeypatch.delenv("KORENET_SKIP_SQL_SCHEMA_ON_BOOT", raising=False)
    monkeypatch.setenv("KORENET_SKIP_PG_SCHEMA_ON_BOOT", "true")
    monkeypatch.setattr(sql_database, "_sql_available", lambda: True)
    monkeypatch.setattr(
        sql_database.KoreNetSqlDatabase,
        "_initialize_sql_schema",
        lambda self: calls.append(self._schema),
    )

    sql_database.KoreNetSqlDatabase(
        connection_string=(
            "Server=tcp:localhost,1433;Database=KoreNetProd;"
            "User Id=test;Password=test;Encrypt=yes"
        ),
        database="persistence",
    )

    assert calls == []
