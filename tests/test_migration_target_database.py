"""Tests for the migration target-database assertion.

Every logical target is a schema inside the single consolidated ``KoreNetProd``
database and resolves through the shared ``KORENET_SQL_CONNECTION_STRING``
family of variables. Without a guard, a mis-pointed connection string silently
applies a target's migrations to the wrong physical database.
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


ADO = "Server=korenet-sql-san-prod.database.windows.net,1433;Initial Catalog={db};User ID=u;Password=p;Encrypt=True;"
URI = "mssql+pyodbc://u:p@korenet-sql-san-prod.database.windows.net:1433/{db}?driver=ODBC+Driver+18"
MSSQL_URI = "sqlserver://u:p@korenet-sql-san-prod.database.windows.net:1433/{db}"


@pytest.mark.parametrize("template", [ADO, URI, MSSQL_URI])
@pytest.mark.parametrize("target", ["entities", "fabric", "crm", "korenet"])
def test_consolidated_database_is_accepted(template: str, target: str) -> None:
    m = _orchestrator()
    m.assert_expected_database(target, template.format(db="KoreNetProd"), source_env_var="X")


@pytest.mark.parametrize("template", [ADO])
@pytest.mark.parametrize("db", ["postgres", "korenet_entities", "korenet_fabric"])
def test_non_consolidated_database_is_refused(template: str, db: str) -> None:
    """The exact accident this guard exists to prevent."""
    m = _orchestrator()
    with pytest.raises(RuntimeError, match="Refusing to run 'entities'"):
        m.assert_expected_database(
            "entities",
            template.format(db=db),
            source_env_var="KORENET_SQL_CONNECTION_STRING",
        )


def test_error_names_the_source_variable() -> None:
    m = _orchestrator()
    with pytest.raises(RuntimeError, match="KORENET_SQL_CONNECTION_STRING"):
        m.assert_expected_database(
            "entities",
            ADO.format(db="postgres"),
            source_env_var="KORENET_SQL_CONNECTION_STRING",
        )


def test_korenet_sql_database_override_is_honored(monkeypatch: pytest.MonkeyPatch) -> None:
    """Non-prod consolidated databases override the default via KORENET_SQL_DATABASE."""
    m = _orchestrator()
    monkeypatch.setenv("KORENET_SQL_DATABASE", "KoreNetTest")
    m.assert_expected_database(
        "entities", ADO.format(db="KoreNetTest"), source_env_var="X"
    )


def test_unparseable_connection_string_does_not_block() -> None:
    """An unrecognised format cannot be checked, so it must not fail closed on a guess."""
    m = _orchestrator()
    m.assert_expected_database("entities", "not-a-connection-string", source_env_var="X")


def test_resolve_conn_string_enforces_the_assertion(monkeypatch: pytest.MonkeyPatch) -> None:
    m = _orchestrator()
    for key in m.CONN_STRING_ENV_VARS["entities"]:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", ADO.format(db="postgres"))
    with pytest.raises(RuntimeError, match="Refusing to run 'entities'"):
        m.resolve_conn_string("entities")


def test_resolve_conn_string_accepts_consolidated_target(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    m = _orchestrator()
    for key in m.CONN_STRING_ENV_VARS["entities"]:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING", ADO.format(db="KoreNetProd")
    )
    assert m.resolve_conn_string("entities")
