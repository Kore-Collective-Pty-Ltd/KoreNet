"""Tests for the GlobalPipelines SQL Server database override.

The Key Vault connection secret is shared with other services, so its
Database= cannot be repointed for this service alone.
GLOBALPIPELINES_SQL_DATABASE overrides only the database component; host,
credentials and TLS stay as issued. PostgreSQL configuration is rejected.
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.orchestration.globalpipelines_state_store import (
    AzureManagedPipelineStateStore as Store,
)
from korenet_infrastructure.persistence.sync_ledger_schema import (
    parse_sql_connect_kwargs,
)

ADO = (
    "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
    "Database=KoreNetProd;"
    "User Id=svc-globalpipelines;"
    "Password=p@ssw0rd;"
    "Encrypt=yes;"
)


def _parsed(monkeypatch: pytest.MonkeyPatch, override: str | None):
    monkeypatch.delenv("GLOBALPIPELINES_SQL_DATABASE", raising=False)
    if override is None:
        monkeypatch.delenv("GLOBALPIPELINES_PG_DATABASE", raising=False)
    else:
        monkeypatch.setenv("GLOBALPIPELINES_SQL_DATABASE", override)
    return parse_sql_connect_kwargs(Store._validate_sql(ADO))


def test_database_preserved_when_override_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without the override the secret's own Database= is honoured."""
    assert _parsed(monkeypatch, None)["database"] == "KoreNetProd"


def test_override_replaces_database(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _parsed(monkeypatch, "korenet_pipelines")["database"] == "korenet_pipelines"


@pytest.mark.parametrize("sql_override", [None, "KoreNetProd"])
def test_legacy_pg_env_alias_is_rejected(
    monkeypatch: pytest.MonkeyPatch, sql_override: str | None
) -> None:
    monkeypatch.delenv("GLOBALPIPELINES_SQL_DATABASE", raising=False)
    if sql_override is not None:
        monkeypatch.setenv("GLOBALPIPELINES_SQL_DATABASE", sql_override)
    monkeypatch.setenv("GLOBALPIPELINES_PG_DATABASE", "korenet_pipelines")
    with pytest.raises(ValueError, match="PostgreSQL"):
        Store._validate_sql(ADO)


@pytest.mark.parametrize(
    "dsn",
    [
        "postgres://test:synthetic@legacy.invalid/pipelines",  # FAKE: synthetic DSN, .invalid host
        "postgresql://test:synthetic@legacy.invalid/pipelines",  # FAKE: synthetic DSN, .invalid host
        # SQLAlchemy-style "+driver" dialect suffix must also be refused.
        "postgresql+pg8000://test:synthetic@legacy.invalid/pipelines",
    ],
)
def test_postgresql_dsn_is_not_rewritten_as_sql_server(
    monkeypatch: pytest.MonkeyPatch, dsn: str
) -> None:
    monkeypatch.delenv("GLOBALPIPELINES_PG_DATABASE", raising=False)
    with pytest.raises(ValueError, match="PostgreSQL"):
        Store._validate_sql(dsn)


def test_override_leaves_host_credentials_and_tls_intact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only the database component may change."""
    base = _parsed(monkeypatch, None)
    overridden = _parsed(monkeypatch, "korenet_pipelines")
    assert overridden["host"] == base["host"]
    assert overridden["uid"] == base["uid"] == "svc-globalpipelines"
    assert overridden["password"] == base["password"] == "p@ssw0rd"


@pytest.mark.parametrize("value", ["", "   "])
def test_blank_override_is_treated_as_unset(
    value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _parsed(monkeypatch, value)["database"] == "KoreNetProd"


@pytest.mark.parametrize(
    "value",
    [
        "korenet fabric",
        "korenet/fabric",
        "korenet?fabric",
        "korenet;fabric",
        "korenet@fabric",
        "-korenet",
        "x" * 129,
    ],
)
def test_invalid_database_name_is_rejected(
    value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A name that could alter the rest of the connstr must fail closed."""
    monkeypatch.setenv("GLOBALPIPELINES_SQL_DATABASE", value)
    with pytest.raises(ValueError, match="GLOBALPIPELINES_SQL_DATABASE"):
        Store._validate_sql(ADO)


def test_azure_host_gate_still_applies_after_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The override must not become a way past the Azure SQL gate.

    localhost/private/PG hosts are deliberately rewritten to the canonical
    Azure SQL host by normalize_sql_host, so an arbitrary external host is
    the case that must fail.
    """
    monkeypatch.setenv("GLOBALPIPELINES_SQL_DATABASE", "korenet_pipelines")
    with pytest.raises(ValueError, match="Azure SQL Database"):
        Store._validate_sql(
            "Server=tcp:db.example.com,1433;Database=KoreNetProd;"
            "User Id=u;Password=p;Encrypt=yes;"
        )
