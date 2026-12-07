"""Tests for the migration orchestrator + migration registry."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_fabric_plan_never_connects_or_loads_credentials(monkeypatch, capsys):
    from types import SimpleNamespace

    module = _load_module(
        "fabric_plan_test", REPO_ROOT / "Scripts/run_migration_orchestration.py"
    )
    registry = SimpleNamespace(
        MIGRATION_IDS=["new-migration"], DEFERRED_MIGRATIONS={"held": "review"}
    )
    monkeypatch.setattr(module, "migration_registry", lambda: registry)
    monkeypatch.setattr(
        module, "_connect", lambda: pytest.fail("Plan attempted database access")
    )
    monkeypatch.setattr(
        module, "_load_dotenv", lambda: pytest.fail("Plan loaded credentials")
    )
    monkeypatch.setattr(sys, "argv", ["orchestrator", "--plan"])
    assert module.main() == 0
    report = json.loads(capsys.readouterr().out)
    assert report["migrations"] == registry.MIGRATION_IDS
    assert report["deferredMigrations"] == registry.DEFERRED_MIGRATIONS
    assert report["executionAuthorized"] is False
    assert (
        report["verificationRunbook"]["requiredMigrationIds"] == registry.MIGRATION_IDS
    )
    assert report["verificationRunbook"]["tenantIdRequired"] is True
    assert report["verificationRunbook"]["approvalRequired"] is True
    freeze = report["separateGovernedMigrations"][0]
    assert freeze["includedInApply"] is False
    assert freeze["readiness"] == "NOT_EVALUATED"


def test_fabric_verify_uses_apply_registry(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    module = _load_module(
        "fabric_verify_test", REPO_ROOT / "Scripts/run_migration_orchestration.py"
    )
    registry = SimpleNamespace(MIGRATION_IDS=["old", "new"], DEFERRED_MIGRATIONS={})
    monkeypatch.setattr(module, "migration_registry", lambda: registry)
    monkeypatch.setattr(module, "VERIFY_CHECKS", [])
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = [("old",)]
    monkeypatch.setattr(module, "_connect", lambda: connection)
    report = module.phase_verify()
    assert report["migrations"] == {"old": True, "new": False}
    assert report["ok"] is False
    # SQL Server: ids are passed as a comma-joined string for STRING_SPLIT.
    assert cursor.execute.call_args.args[1] == ("old,new",)
    connection.set_session.assert_called_once_with(readonly=True, autocommit=False)
    connection.close.assert_called_once()
    assert report["ledgerFreezeReadiness"] == "NOT_EVALUATED"


def test_fabric_registry_accounts_for_sql_without_enabling_reviewed_deferrals():
    module = _load_module(
        "fabric_registry_test", REPO_ROOT / "Scripts/run_migration_orchestration.py"
    )
    plan = module.migration_plan()
    assert "20260918000002_ShadowLedgerAmountNumeric" in plan["deferredMigrations"]
    assert "20260918000001_AddBankRailSequenceOrdering" in plan["deferredMigrations"]
    assert "20260910000100_KoreIdDurableEntanglements.mssql" in plan["deferredMigrations"]
    assert "20260910000200_KoreIdEntanglementOutbox.mssql" in plan["deferredMigrations"]
    assert set(plan["migrations"]).isdisjoint(plan["deferredMigrations"])


def test_fabric_verify_closes_failed_connection(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    module = _load_module(
        "fabric_close_test", REPO_ROOT / "Scripts/run_migration_orchestration.py"
    )
    monkeypatch.setattr(
        module,
        "migration_registry",
        lambda: SimpleNamespace(MIGRATION_IDS=["new"], DEFERRED_MIGRATIONS={}),
    )
    connection = MagicMock()
    connection.cursor.return_value.__enter__.return_value.execute.side_effect = (
        RuntimeError("offline failure")
    )
    monkeypatch.setattr(module, "_connect", lambda: connection)
    with pytest.raises(RuntimeError, match="offline failure"):
        module.phase_verify()
    connection.close.assert_called_once()


def test_bank_rail_sequence_migration_is_present_and_deferred():
    module = _load_module(
        "fabric_sequence_test", REPO_ROOT / "Scripts/run_migration_orchestration.py"
    )
    migration_id = "20260918000001_AddBankRailSequenceOrdering"
    plan = module.migration_plan()
    assert (REPO_ROOT / "Fabric.Data/Migrations" / f"{migration_id}.sql").is_file()
    assert migration_id in plan["deferredMigrations"]
    assert migration_id not in plan["migrations"]


def test_fabric_coverage_rejects_missing_deferred_sql(monkeypatch, tmp_path):
    module = _load_module(
        "fabric_missing_deferred_test", REPO_ROOT / "_apply_pending_migrations.py"
    )
    monkeypatch.setattr(module, "MIGRATIONS_DIR", tmp_path)
    monkeypatch.setattr(module, "MIGRATION_IDS", [])
    monkeypatch.setattr(module, "STRUCTURAL_BACKFILL", [])
    monkeypatch.setattr(
        module, "DEFERRED_MIGRATIONS", {"missing-reviewed-script": "review required"}
    )
    with pytest.raises(
        RuntimeError, match="DEFERRED_MIGRATIONS.*missing-reviewed-script"
    ):
        module.assert_migration_coverage()


@pytest.mark.parametrize(
    "flag", ["--verify-only", "--skip-verify", "--probe-orchestrate"]
)
def test_fabric_plan_rejects_combined_modes(monkeypatch, flag):
    module = _load_module(
        "fabric_modes_test", REPO_ROOT / "Scripts/run_migration_orchestration.py"
    )
    monkeypatch.setattr(
        module, "_load_dotenv", lambda: pytest.fail("Loaded credentials")
    )
    monkeypatch.setattr(sys, "argv", ["orchestrator", "--plan", flag])
    with pytest.raises(SystemExit) as result:
        module.main()
    assert result.value.code == 2


def test_fabric_coverage_failure_precedes_connection(monkeypatch):
    module = _load_module(
        "fabric_coverage_test", REPO_ROOT / "Scripts/run_migration_orchestration.py"
    )

    def uncovered():
        raise RuntimeError("Migration coverage gap")

    monkeypatch.setattr(module, "migration_registry", uncovered)
    monkeypatch.setattr(
        module, "_connect", lambda: pytest.fail("Connected before coverage check")
    )
    with pytest.raises(RuntimeError, match="coverage gap"):
        module.phase_verify()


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
            str(REPO_ROOT / "Scripts" / "orchestrate_migrations.py"),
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
    sql_dir = REPO_ROOT / "db" / "postgres" / "migrations"
    expected = {
        "20260523000001_AddEntitiesSchema.sql",
        "20260523000002_AddCitibankNySovereignOverrideBackfill.sql",
        "20260524000000_FixCreditLinesPrecision.sql",
    }
    actual = {p.name for p in sql_dir.glob("2026052*.sql")}
    missing = expected - actual
    assert not missing, f"missing PostgreSQL migration files: {missing}"


def test_every_structural_backfill_has_a_sql_file():
    apply_script = _load_module(
        "apply_pending_structural_files", REPO_ROOT / "_apply_pending_migrations.py"
    )

    missing = [
        migration_id
        for migration_id in apply_script.STRUCTURAL_BACKFILL
        if apply_script.migration_sql_path(migration_id) is None
    ]
    assert not missing, f"structural migrations missing SQL files: {missing}"


def _registry():
    pkg_dir = REPO_ROOT / "korenet_infrastructure" / "persistence" / "migrations"
    pkg_spec = importlib.util.spec_from_file_location(
        "korenet_migrations_test_registry",
        pkg_dir / "__init__.py",
        submodule_search_locations=[str(pkg_dir)],
    )
    pkg = importlib.util.module_from_spec(pkg_spec)
    sys.modules["korenet_migrations_test_registry"] = pkg
    pkg_spec.loader.exec_module(pkg)
    return pkg


def test_every_migration_module_is_registered():
    """v006-v009 each shipped as a file the registry never imported, so they could
    never run. Catch the next orphan at test time rather than in production."""
    pkg_dir = REPO_ROOT / "korenet_infrastructure" / "persistence" / "migrations"
    on_disk = {p.stem for p in pkg_dir.glob("v[0-9][0-9][0-9]_*.py")}
    registered = {
        m["module"].__name__.rsplit(".", 1)[-1] for m in _registry().list_migrations()
    }
    orphans = sorted(on_disk - registered)
    assert not orphans, f"migration modules present but not registered: {orphans}"


def test_every_target_database_has_a_connection_string_mapping():
    """A TARGET_DATABASE with no CONN_STRING_ENV_VARS entry aborts at run time with
    ABORTED_NO_CONN_STRING - it is a wiring bug, not a deployment condition."""
    orchestrator = _load_module(
        "orchestrate_migrations_targets",
        REPO_ROOT / "Scripts" / "orchestrate_migrations.py",
    )
    targets = {m["target_database"] for m in _registry().list_migrations()}
    unmapped = sorted(targets - set(orchestrator.CONN_STRING_ENV_VARS))
    assert (
        not unmapped
    ), f"migration targets with no connection-string mapping: {unmapped}"


@pytest.mark.parametrize(
    "raw",
    [
        "could not translate host name \"'h' port=5432 user='u' password='S3cr3t!' sslmode=require\"",
        "Host=h;Database=d;Username=u;Password=S3cr3t!;Ssl Mode=Require",
        "pwd=S3cr3t!;sslmode=require",
        "connection to postgresql://migration-user:S3cr3t!@db.example/korenet failed",
    ],
)
def test_error_text_never_carries_the_password(raw):
    """psycopg2 embeds the whole connection string in some errors, and the recorded
    error is written to the --summary-out evidence file."""
    orchestrator = _load_module(
        "orchestrate_migrations_redact",
        REPO_ROOT / "Scripts" / "orchestrate_migrations.py",
    )
    redacted = orchestrator.redact_secrets(raw)
    assert "S3cr3t!" not in redacted
    assert "REDACTED" in redacted


def test_redaction_leaves_non_secret_text_intact():
    orchestrator = _load_module(
        "orchestrate_migrations_redact2",
        REPO_ROOT / "Scripts" / "orchestrate_migrations.py",
    )
    msg = "connection failed: FATAL: password authentication failed for user"
    assert orchestrator.redact_secrets(msg) == msg
