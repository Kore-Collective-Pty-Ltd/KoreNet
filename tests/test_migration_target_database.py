"""Tests for the migration target-database assertion.

Every logical target falls back to the shared ``KORENET_PG_CONNECTION_STRING``.
Without a guard, a missing target-specific variable silently applies that target's
migrations to whatever the shared string points at - for ``entities`` that means
creating the entities schema in ``postgres`` rather than ``korenet_entities``.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _orchestrator():
    path = REPO_ROOT / "Scripts" / "orchestrate_migrations.py"
    spec = importlib.util.spec_from_file_location("orchestrate_migrations_tgt", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["orchestrate_migrations_tgt"] = mod
    spec.loader.exec_module(mod)
    return mod


ADO = "Server=korenetprog.postgres.database.azure.com;Database={db};User Id=u;Password=p;Ssl Mode=Require;"
URI = "postgresql://u:p@korenetprog.postgres.database.azure.com:5432/{db}?sslmode=require"


@pytest.mark.parametrize("template", [ADO, URI])
@pytest.mark.parametrize(
    "target,db",
    [("entities", "korenet_entities"), ("fabric", "korenet_fabric"), ("crm", "korenet_crm")],
)
def test_matching_database_is_accepted(template: str, target: str, db: str) -> None:
    m = _orchestrator()
    m.assert_expected_database(target, template.format(db=db), source_env_var="X")


@pytest.mark.parametrize("template", [ADO, URI])
def test_shared_fallback_to_postgres_is_refused(template: str) -> None:
    """The exact accident this guard exists to prevent."""
    m = _orchestrator()
    with pytest.raises(RuntimeError, match="korenet_entities"):
        m.assert_expected_database(
            "entities",
            template.format(db="postgres"),
            source_env_var="KORENET_PG_CONNECTION_STRING",
        )


def test_error_names_the_variable_that_should_be_set() -> None:
    m = _orchestrator()
    with pytest.raises(RuntimeError, match="KORENET_PG_CONNECTION_STRING_ENTITIES"):
        m.assert_expected_database(
            "entities",
            ADO.format(db="postgres"),
            source_env_var="KORENET_PG_CONNECTION_STRING",
        )


@pytest.mark.parametrize("target", ["persistence", "onboarding", "topology", "swift"])
def test_undocumented_targets_are_unconstrained(target: str) -> None:
    """Targets whose physical database is not documented must not be pinned to a guess."""
    m = _orchestrator()
    m.assert_expected_database(target, ADO.format(db="postgres"), source_env_var="X")


def test_unparseable_connection_string_does_not_block() -> None:
    """An unrecognised format cannot be checked, so it must not fail closed on a guess."""
    m = _orchestrator()
    m.assert_expected_database("entities", "not-a-connection-string", source_env_var="X")


def test_resolve_conn_string_enforces_the_assertion(monkeypatch: pytest.MonkeyPatch) -> None:
    m = _orchestrator()
    for key in m.CONN_STRING_ENV_VARS["entities"]:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", ADO.format(db="postgres"))
    with pytest.raises(RuntimeError, match="Refusing to run 'entities'"):
        m.resolve_conn_string("entities")


def test_resolve_conn_string_accepts_correct_target_variable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    m = _orchestrator()
    for key in m.CONN_STRING_ENV_VARS["entities"]:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv(
        "KORENET_PG_CONNECTION_STRING_ENTITIES", ADO.format(db="korenet_entities")
    )
    assert m.resolve_conn_string("entities")
