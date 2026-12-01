import importlib.util
import sys
import types
from pathlib import Path

import pytest

MODULE_PATH = (
    Path(__file__).parents[2] / "Scripts" / "rb_sa_bank_edge_mssql_bootstrap_001.py"
)
SPEC = importlib.util.spec_from_file_location("sa_bank_mssql_bootstrap", MODULE_PATH)
RUNBOOK = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(RUNBOOK)


def valid_parameters():
    identities = {}
    for index, (bank, (database, role_name)) in enumerate(
        RUNBOOK.BANKS.items(), start=1
    ):
        identities[bank] = {
            "database": database,
            "roleName": role_name,
            "clientId": f"00000000-0000-4000-8000-{index:012d}",
        }
    return {
        "sqlServer": "korenet-sql-san-prod.database.windows.net",
        "identities": identities,
        "execute": False,
    }


def test_accepts_exact_seven_bank_passwordless_plan():
    host, identities, execute = RUNBOOK.validate_parameters(valid_parameters())

    assert host.endswith(".database.windows.net")
    assert set(identities) == set(RUNBOOK.BANKS)
    assert execute is False


def test_connect_uses_entra_token_attrs_with_encryption():
    captured = {}

    def connect(conn_str, **kwargs):
        captured["conn_str"] = conn_str
        captured.update(kwargs)
        return object()

    credential = types.SimpleNamespace(
        get_token=lambda scope: types.SimpleNamespace(token="tok", scope=scope)
    )
    monkey_mod = types.SimpleNamespace(connect=connect)
    sys.modules["pyodbc"] = monkey_mod
    try:
        RUNBOOK._connect("server.database.windows.net", "master", credential)
    finally:
        sys.modules.pop("pyodbc", None)

    conn_str = captured["conn_str"]
    assert "Driver={ODBC Driver 18 for SQL Server}" in conn_str
    assert "Server=tcp:server.database.windows.net,1433" in conn_str
    assert "Database=master" in conn_str
    assert "Encrypt=yes" in conn_str
    assert "TrustServerCertificate=no" in conn_str
    assert RUNBOOK._SQL_COPT_SS_ACCESS_TOKEN in captured["attrs_before"]
    assert captured["autocommit"] is False


def test_principal_lookup_uses_sql_server_principal_columns():
    source = MODULE_PATH.read_text(encoding="utf-8")

    assert "sys.database_principals" in source or "sys.server_principals" in source
    assert "rolname" not in source
    assert "psycopg2" not in source


def test_rejects_missing_bank_identity():
    parameters = valid_parameters()
    parameters["identities"].pop("absa")

    with pytest.raises(RUNBOOK.ValidationError, match="exactly the seven"):
        RUNBOOK.validate_parameters(parameters)


@pytest.mark.parametrize(
    "mutate,match",
    [
        (
            lambda p: p.update(sqlServer="legacy.postgres.database.azure.com"),
            "Azure SQL",
        ),
        (
            lambda p: p["identities"]["fnb"].update(database="wrong_database"),
            "approved mapping",
        ),
        (
            lambda p: p["identities"]["fnb"].update(roleName="wrong-role"),
            "approved mapping",
        ),
        (
            lambda p: p["identities"]["fnb"].update(clientId="not-a-guid"),
            "GUID",
        ),
    ],
)
def test_rejects_invalid_bindings(mutate, match):
    parameters = valid_parameters()
    mutate(parameters)

    with pytest.raises(RUNBOOK.ValidationError, match=match):
        RUNBOOK.validate_parameters(parameters)


def test_execute_defaults_to_false():
    parameters = valid_parameters()
    parameters.pop("execute")

    _, _, execute = RUNBOOK.validate_parameters(parameters)
    assert execute is False
