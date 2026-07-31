"""Guards the per-domain database list against drift.

KoreNet.Persistence routes each schema group to its own database. Five of those
databases were missing on the server, so those schemas could never initialise.
The bootstrap migration must stay in step with pg_database.py: if a new DB_* is
added there and not here, the same silent gap reappears.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PG_DATABASE = REPO / "korenet_infrastructure" / "persistence" / "pg_database.py"
MIGRATION = (
    REPO / "Fabric.Data" / "Migrations" / "20260801000001_CreateMissingKoreNetDatabases.py"
)

# Databases that already existed on the server and are therefore out of scope
# for the bootstrap migration.
PRE_EXISTING = {
    "korenet_fabric",
    "korenet_persistence",
    "korenet_onboarding",
    "korenet_topology",
    "korenet_crm",
}


def _declared_databases() -> set[str]:
    src = PG_DATABASE.read_text(encoding="utf-8")
    return set(
        re.findall(r'DB_[A-Z_]+\s*=\s*os\.environ\.get\("[^"]+",\s*"([a-z0-9_]+)"\)', src)
    )


def test_persistence_declares_the_expected_database_set() -> None:
    declared = _declared_databases()
    assert declared, "no DB_* defaults found in pg_database.py"
    assert PRE_EXISTING <= declared, "a pre-existing database vanished from pg_database.py"


def test_migration_covers_every_database_not_already_present() -> None:
    declared = _declared_databases()
    migration = MIGRATION.read_text(encoding="utf-8")

    for dbname in sorted(declared - PRE_EXISTING):
        assert f'"{dbname}"' in migration, (
            f"{dbname} is declared in pg_database.py but the bootstrap migration "
            "does not create it, so its schema can never initialise"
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
    assert "raise SystemExit" in migration, "migration must fail closed without an explicit DSN"
