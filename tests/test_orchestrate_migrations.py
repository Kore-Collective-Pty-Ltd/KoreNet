"""Tests for the migration orchestrator + migration registry."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_migration_registry_loads():
    pkg_dir = REPO_ROOT / "korenet_infrastructure" / "persistence" / "migrations"
    pkg_spec = importlib.util.spec_from_file_location(
        "korenet_migrations_test",
        pkg_dir / "__init__.py",
        submodule_search_locations=[str(pkg_dir)],
    )
    pkg = importlib.util.module_from_spec(pkg_spec)
    sys.modules["korenet_migrations_test"] = pkg
    pkg_spec.loader.exec_module(pkg)

    migrations = pkg.list_migrations()
    assert len(migrations) >= 4
    revisions = {m["revision"] for m in migrations}
    assert "20260523000000_BootstrapMigrationHistory" in revisions
    assert "20260523000001_AddEntitiesSchema" in revisions
    assert "20260523000002_AddCitibankNySovereignOverrideBackfill" in revisions
    assert "20260524000000_FixCreditLinesPrecision" in revisions
    assert "20260617_transaction_party_references" in revisions


def test_topological_order_respects_dependencies():
    pkg_dir = REPO_ROOT / "korenet_infrastructure" / "persistence" / "migrations"
    pkg_spec = importlib.util.spec_from_file_location(
        "korenet_migrations_test2",
        pkg_dir / "__init__.py",
        submodule_search_locations=[str(pkg_dir)],
    )
    pkg = importlib.util.module_from_spec(pkg_spec)
    sys.modules["korenet_migrations_test2"] = pkg
    pkg_spec.loader.exec_module(pkg)

    ordered = pkg.topological_order()
    seen = []
    for m in ordered:
        seen.append(m["revision"])
        for dep in m.get("depends_on") or []:
            if dep in {x["revision"] for x in pkg.MIGRATIONS}:
                assert (
                    dep in seen
                ), f"dependency {dep} must precede {m['revision']} in topological order"


def test_migrations_have_up_and_down():
    pkg_dir = REPO_ROOT / "korenet_infrastructure" / "persistence" / "migrations"
    pkg_spec = importlib.util.spec_from_file_location(
        "korenet_migrations_test3",
        pkg_dir / "__init__.py",
        submodule_search_locations=[str(pkg_dir)],
    )
    pkg = importlib.util.module_from_spec(pkg_spec)
    sys.modules["korenet_migrations_test3"] = pkg
    pkg_spec.loader.exec_module(pkg)
    for m in pkg.MIGRATIONS:
        mod = m["module"]
        up_statements = mod.up()
        assert isinstance(up_statements, list)
        assert len(up_statements) >= 1, f"{m['revision']} has empty up()"
        down_statements = mod.down()
        assert isinstance(down_statements, list)


def test_entities_migration_targets_entities_db():
    pkg_dir = REPO_ROOT / "korenet_infrastructure" / "persistence" / "migrations"
    pkg_spec = importlib.util.spec_from_file_location(
        "korenet_migrations_test4",
        pkg_dir / "__init__.py",
        submodule_search_locations=[str(pkg_dir)],
    )
    pkg = importlib.util.module_from_spec(pkg_spec)
    sys.modules["korenet_migrations_test4"] = pkg
    pkg_spec.loader.exec_module(pkg)

    by_rev = {m["revision"]: m for m in pkg.MIGRATIONS}
    entities_mig = by_rev["20260523000001_AddEntitiesSchema"]
    assert entities_mig["target_database"] == "entities"
    stmts = "\n".join(entities_mig["module"].up()).lower()
    for table in (
        "entity_profiles",
        "entity_accounts",
        "internet_banking_profiles",
        "internet_banking_account_bindings",
        "vault_pairings",
        "credit_lines",
    ):
        assert table in stmts, f"entities migration missing table {table}"


def test_citibank_backfill_targets_fabric():
    pkg_dir = REPO_ROOT / "korenet_infrastructure" / "persistence" / "migrations"
    pkg_spec = importlib.util.spec_from_file_location(
        "korenet_migrations_test5",
        pkg_dir / "__init__.py",
        submodule_search_locations=[str(pkg_dir)],
    )
    pkg = importlib.util.module_from_spec(pkg_spec)
    sys.modules["korenet_migrations_test5"] = pkg
    pkg_spec.loader.exec_module(pkg)
    by_rev = {m["revision"]: m for m in pkg.MIGRATIONS}
    backfill_mig = by_rev["20260523000002_AddCitibankNySovereignOverrideBackfill"]
    assert backfill_mig["target_database"] == "fabric"
    assert "20260523000001_AddEntitiesSchema" in (backfill_mig["depends_on"] or [])


def test_party_reference_migration_targets_persistence():
    pkg_dir = REPO_ROOT / "korenet_infrastructure" / "persistence" / "migrations"
    pkg_spec = importlib.util.spec_from_file_location(
        "korenet_migrations_test6",
        pkg_dir / "__init__.py",
        submodule_search_locations=[str(pkg_dir)],
    )
    pkg = importlib.util.module_from_spec(pkg_spec)
    sys.modules["korenet_migrations_test6"] = pkg
    pkg_spec.loader.exec_module(pkg)
    by_rev = {m["revision"]: m for m in pkg.MIGRATIONS}
    party_mig = by_rev["20260617_transaction_party_references"]
    assert party_mig["target_database"] == "persistence"
    stmts = "\n".join(party_mig["module"].up()).lower()
    assert "transaction_settlement_parties" in stmts
    assert "transaction_payment_references" in stmts
    assert "sender_bank" in stmts


def test_orchestrator_dry_run_subprocess():
    """Invoke the orchestrator end-to-end in --dry-run mode and verify it
    returns the expected 3 PLANNED revisions across the 3-phase pipeline."""
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "orchestrate_migrations.py"),
            "--dry-run",
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(REPO_ROOT),
    )
    assert proc.returncode == 0, (
        f"orchestrator dry-run failed (rc={proc.returncode}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    summary = json.loads(proc.stdout)
    assert summary["status"] == "DRY_RUN_OK"
    assert len(summary["phases"]) >= 2
    revs = {r["revision"] for r in summary["results"]}
    assert "20260523000000_BootstrapMigrationHistory" in revs
    assert "20260523000001_AddEntitiesSchema" in revs
    assert "20260523000002_AddCitibankNySovereignOverrideBackfill" in revs
    assert "20260617_transaction_party_references" in revs
    for r in summary["results"]:
        assert r["status"] == "PLANNED"


def test_sql_files_exist_and_align_with_python_migrations():
    sql_dir = REPO_ROOT / "Fabric.Data" / "Migrations"
    expected = {
        "20260523000001_AddEntitiesSchema.sql",
        "20260523000002_AddCitibankNySovereignOverrideBackfill.sql",
    }
    actual = {p.name for p in sql_dir.glob("20260523*.sql")}
    missing = expected - actual
    assert not missing, f"missing SQL migration files: {missing}"
