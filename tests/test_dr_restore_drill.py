"""Offline tests for the DR restore drill (retired/pg-scripts-dr/restore_drill.py).

These tests never connect to a database and never invoke pg_dump/pg_restore. They
exercise the safety guards, the dry-run default, and the rule that no RPO/RTO value
may be populated without an owner decision.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "retired" / "pg-scripts-dr" / "restore_drill.py"
DECLARATION = REPO_ROOT / "retired" / "pg-scripts-dr" / "rpo_rto_declaration.json"

PROD_SOURCE = (
    "postgresql://reader@korenetprog.postgres.database.azure.com:5432/korenet_fabric"
)
ISOLATED_TARGET = (
    "postgresql://drill@drill-pg.example.internal:5432/drill_korenet_fabric"
)


def load_drill():
    spec = importlib.util.spec_from_file_location("dr_restore_drill", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    # Dataclass string annotations resolve via sys.modules, so register before exec.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def drill():
    return load_drill()


@pytest.fixture(scope="module")
def declaration() -> dict:
    return json.loads(DECLARATION.read_text(encoding="utf-8"))


def invoke(drill, argv: list[str], env: dict[str, str], capsys) -> tuple[int, dict]:
    code = drill.main(argv, env=env)
    payload = json.loads(capsys.readouterr().out)
    return code, payload


def base_env(**overrides: str) -> dict[str, str]:
    env = {"DR_SOURCE_DSN": PROD_SOURCE, "DR_TARGET_DSN": ISOLATED_TARGET}
    env.update(overrides)
    return env


def guard_result(payload: dict, name: str) -> str:
    for guard in payload["guards"]:
        if guard["guard"] == name:
            return guard["result"]
    raise AssertionError(f"guard '{name}' was not evaluated")


# --------------------------------------------------------------------------
# Dry-run is the default and can never report success.
# --------------------------------------------------------------------------


def test_defaults_to_dry_run_and_never_reports_pass(drill, capsys):
    code, payload = invoke(drill, ["--store", "korenet_fabric"], base_env(), capsys)
    assert code == 0
    assert payload["mode"] == "DRY_RUN"
    assert payload["restoreExercised"] is False
    assert payload["verdict"] == "NOT_EXERCISED"
    assert payload["verdict"] != "PASS"
    assert payload["sourceAccess"] == "READ_ONLY"
    assert payload["movesMoney"] is False


def test_execute_is_opt_in_only(drill):
    parser = drill.build_parser()
    assert parser.parse_args(["--store", "korenet_fabric"]).execute is False
    assert parser.parse_args(["--store", "korenet_fabric", "--execute"]).execute is True


def test_dry_run_emits_correlation_id_and_event_envelope(drill, capsys):
    _, payload = invoke(
        drill,
        ["--store", "korenet_fabric", "--correlation-id", "corr-dr-0001"],
        base_env(),
        capsys,
    )
    assert payload["correlationId"] == "corr-dr-0001"
    assert payload["eventType"] == "dr.restore.drill"
    assert payload["source"] == "retired/pg-scripts-dr/restore_drill.py"
    assert payload["timestampUtc"].endswith("Z")


def test_dry_run_never_asserts_an_undeclared_objective_was_met(drill, capsys):
    _, payload = invoke(drill, ["--store", "korenet_fabric"], base_env(), capsys)
    assert payload["objectiveVerdict"]["verdict"] == "UNDECLARED_CANNOT_ASSERT"


@pytest.mark.parametrize("ratified_by", [None, "", "  ", False, {"name": "owner"}])
def test_objective_requires_named_owner_ratification(drill, ratified_by):
    context = {"status": "DECLARED", "rtoMinutes": 1, "ratifiedBy": ratified_by}
    result = drill._objective_verdict(context, 30)
    assert result["verdict"] == "UNDECLARED_CANNOT_ASSERT"


@pytest.mark.parametrize("budget", [-1, True, "1", 1.5, float("nan"), float("inf")])
def test_objective_rejects_invalid_rto_budget(drill, budget):
    context = {"status": "DECLARED", "rtoMinutes": budget, "ratifiedBy": "test-owner"}
    result = drill._objective_verdict(context, 30)
    assert result["verdict"] == "INVALID_OBJECTIVE_CANNOT_ASSERT"


@pytest.mark.parametrize(
    "seconds", [-1, True, "30", float("nan"), float("inf"), -float("inf")]
)
def test_objective_rejects_invalid_recovery_measurement(drill, seconds):
    context = {"status": "DECLARED", "rtoMinutes": 1, "ratifiedBy": "test-owner"}
    result = drill._objective_verdict(context, seconds)
    assert result["verdict"] == "INVALID_MEASUREMENT_CANNOT_ASSERT"


@pytest.mark.parametrize(
    "seconds,expected",
    [(None, "NOT_MEASURED"), (0, "MET"), (60, "MET"), (60.01, "BREACHED")],
)
def test_objective_preserves_missing_measurement_and_exact_boundary(
    drill, seconds, expected
):
    context = {"status": "DECLARED", "rtoMinutes": 1, "ratifiedBy": "test-owner"}
    assert drill._objective_verdict(context, seconds)["verdict"] == expected


# --------------------------------------------------------------------------
# Production targets are refused, in dry-run as well as execute mode.
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "target,expected_guard",
    [
        pytest.param(
            "postgresql://u@korenetprog.postgres.database.azure.com:5432/drill_korenet_fabric",
            "target-host-is-not-production",
            id="production-managed-server",
        ),
        pytest.param(
            "postgresql://u@korenet-postgresql.korenet-prod.svc.cluster.local:5432/drill_x",
            "target-host-is-not-production",
            id="in-cluster-production-service",
        ),
        pytest.param(
            "postgresql://u@some-server.postgres.database.azure.com:5432/drill_korenet_fabric",
            "target-host-is-not-production",
            id="managed-server-without-drill-in-name",
        ),
        pytest.param(
            "postgresql://u@drill-pg.example.internal:5432/korenet_fabric",
            "target-database-is-not-a-production-database",
            id="production-database-name",
        ),
        pytest.param(
            "postgresql://u@drill-pg.example.internal:5432/scratch_copy",
            "target-database-carries-drill-prefix",
            id="missing-drill-prefix",
        ),
    ],
)
def test_refuses_production_target(drill, capsys, target, expected_guard):
    code, payload = invoke(
        drill,
        ["--store", "korenet_fabric"],
        base_env(DR_TARGET_DSN=target),
        capsys,
    )
    assert code == 3
    assert payload["verdict"] == "REFUSED"
    assert payload["severity"] == "CRITICAL"
    assert payload["restoreExercised"] is False
    assert guard_result(payload, expected_guard) == "REFUSE"
    assert "plan" not in payload


def test_refuses_production_target_even_with_execute(drill, capsys):
    """--execute must not weaken a guard."""
    code, payload = invoke(
        drill,
        ["--store", "korenet_fabric", "--execute"],
        base_env(DR_TARGET_DSN=PROD_SOURCE),
        capsys,
    )
    assert code == 3
    assert payload["verdict"] == "REFUSED"
    assert payload["restoreExercised"] is False


def test_refuses_when_target_equals_source(drill, capsys):
    code, payload = invoke(
        drill,
        ["--store", "korenet_fabric"],
        base_env(
            DR_SOURCE_DSN="postgresql://u@drill-pg.example.internal:5432/drill_korenet_fabric",
            DR_TARGET_DSN="postgresql://u@drill-pg.example.internal:5432/drill_korenet_fabric",
        ),
        capsys,
    )
    assert code == 3
    assert guard_result(payload, "target-is-not-the-source") == "REFUSE"


def test_refuses_an_undeclared_store(drill, capsys):
    code, payload = invoke(
        drill,
        ["--store", "some_unlisted_db"],
        base_env(
            DR_SOURCE_DSN="postgresql://u@stage.example.internal:5432/some_unlisted_db",
            DR_TARGET_DSN="postgresql://u@drill-pg.example.internal:5432/drill_some_unlisted_db",
        ),
        capsys,
    )
    assert code == 3
    assert guard_result(payload, "source-is-a-declared-critical-store") == "REFUSE"


def test_refuses_unparseable_connection_string(drill, capsys):
    code, payload = invoke(
        drill, ["--store", "korenet_fabric"], base_env(DR_TARGET_DSN=""), capsys
    )
    assert code == 2
    assert payload["verdict"] == "REFUSED"


# --------------------------------------------------------------------------
# Credentials never reach the evidence document.
# --------------------------------------------------------------------------


def test_password_is_never_emitted(drill, capsys):
    secret = "sup3rs3cr3tpassw0rd"
    _, payload = invoke(
        drill,
        ["--store", "korenet_fabric"],
        base_env(
            DR_SOURCE_DSN=f"postgresql://reader:{secret}@korenetprog.postgres.database.azure.com:5432/korenet_fabric",
            DR_TARGET_DSN=f"postgresql://drill:{secret}@drill-pg.example.internal:5432/drill_korenet_fabric",
        ),
        capsys,
    )
    assert secret not in json.dumps(payload)
    assert payload["sourceEndpoint"] == (
        "reader@korenetprog.postgres.database.azure.com:5432/korenet_fabric"
    )


def test_parses_libpq_and_ado_style_connection_strings(drill):
    endpoint = drill.parse_dsn(
        "Host=drill-pg.example.internal;Database=drill_korenet_fabric;Port=6432;"
        "Username=drill;Password=has;semicolons and spaces"
    )
    assert endpoint.host == "drill-pg.example.internal"
    assert endpoint.database == "drill_korenet_fabric"
    assert endpoint.port == 6432
    assert endpoint.user == "drill"


# --------------------------------------------------------------------------
# Reconciliation is exact.
# --------------------------------------------------------------------------


def test_reconcile_flags_any_row_difference(drill):
    source = [("public", "settlement_transactions", 1084), ("public", "vaults", 12)]
    target = [("public", "settlement_transactions", 1083), ("public", "vaults", 12)]
    _, summary = drill.reconcile(source, target)
    assert summary["verdict"] == "NOT_RECONCILED"
    assert summary["mismatchedTables"] == ["public.settlement_transactions"]


def test_reconcile_flags_a_table_missing_from_the_target(drill):
    source = [("public", "vaults", 12), ("public", "nostro", 3)]
    target = [("public", "vaults", 12)]
    _, summary = drill.reconcile(source, target)
    assert summary["verdict"] == "NOT_RECONCILED"
    assert summary["mismatchedTables"] == ["public.nostro"]


def test_reconcile_passes_only_on_exact_match(drill):
    rows = [("public", "vaults", 12), ("public", "nostro", 3)]
    _, summary = drill.reconcile(rows, list(rows))
    assert summary["verdict"] == "RECONCILED"
    assert summary["tablesMismatched"] == 0


def test_empty_comparison_is_not_a_pass(drill):
    _, summary = drill.reconcile([], [])
    assert summary["verdict"] == "NOT_RECONCILED"


# --------------------------------------------------------------------------
# The declaration must not carry an invented objective.
# --------------------------------------------------------------------------


def test_no_rpo_rto_value_without_an_owner_decision(declaration):
    ratified_by = declaration.get("ratifiedBy")
    for store in declaration["stores"]:
        assert store["status"] in declaration["statusVocabulary"], store["store"]
        if store["status"] == "OWNER_DECISION_REQUIRED":
            assert store["rpoMinutes"] is None, store["store"]
            assert store["rtoMinutes"] is None, store["store"]
        else:
            assert isinstance(store["rpoMinutes"], int), store["store"]
            assert isinstance(store["rtoMinutes"], int), store["store"]
            assert (
                ratified_by
            ), f"{store['store']} is DECLARED but the document records no ratifiedBy"


def test_every_critical_financial_store_is_listed(declaration):
    listed = {store["store"] for store in declaration["stores"]}
    assert {
        "korenet_fabric",
        "korenet_payments",
        "korenet_ledger",
        "korenet_ledger_finality",
    } <= listed


def test_declaration_is_not_yet_ratified(declaration):
    """Fails the day someone ratifies it — at which point update this test deliberately."""
    assert declaration["status"] == "DRAFT_AWAITING_OWNER_DECISION"
    assert declaration["ratifiedUtc"] is None
