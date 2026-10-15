"""Tests for the GlobalPipelines Azure SQL connection gate."""

from __future__ import annotations

import pytest

from korenet_infrastructure.orchestration.globalpipelines_state_store import (
    AzureManagedPipelineStateStore as Store,
)
from korenet_infrastructure.persistence.sync_ledger_schema import (
    KORENET_SQL_HOST,
    parse_sql_connect_kwargs,
)

ADO = (
    f"Server=tcp:{KORENET_SQL_HOST},1433;"
    "Database=KoreNetProd;"
    "Authentication=Active Directory Default;"
    "Encrypt=yes;"
)


def _parsed() -> dict[str, str]:
    return parse_sql_connect_kwargs(Store._validate_sql(ADO))


def test_database_is_preserved() -> None:
    assert _parsed()["database"] == "KoreNetProd"


def test_host_and_authentication_are_preserved() -> None:
    parsed = _parsed()
    assert parsed["host"] == KORENET_SQL_HOST
    assert parsed["port"] == "1433"
    assert parsed["authentication"] == "Active Directory Default"
    assert parsed["encrypt"] == "yes"


def test_non_azure_sql_host_is_rejected() -> None:
    with pytest.raises(ValueError, match="must use Azure SQL"):
        Store._validate_sql(
            "Server=tcp:db.example.com,1433;Database=KoreNetProd;"
            "Authentication=Active Directory Default;Encrypt=yes"
        )


def test_postgresql_connection_string_is_rejected() -> None:
    with pytest.raises(ValueError, match="PostgreSQL connection strings are retired"):
        Store._validate_sql("postgresql://user@server.postgres.database.azure.com/db")


def test_encryption_gate_is_enforced() -> None:
    with pytest.raises(ValueError, match="encryption cannot be disabled"):
        Store._validate_sql(ADO.replace("Encrypt=yes", "Encrypt=no"))
