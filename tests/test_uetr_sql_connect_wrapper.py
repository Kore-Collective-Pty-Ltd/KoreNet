"""Regression: UETR search/store must not re-wrap sql_connect()'s async wrapper.

Re-wrapping produced "'_AsyncSqlConn' object has no attribute 'cursor'" on every
ledger lookup, so GlobalPipelines ledger_merge saw all UETRs as untracked.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from korenet_infrastructure import uetr_search
from korenet_infrastructure.persistence import sync_ledger_schema, uetr_uv_koreid_store

UETR = "00486563-355a-466c-b72b-c4d13424b5ab"


class _FakeCursor:
    description = [("kore_id",), ("core_status",)]

    def __init__(self) -> None:
        self.executed: list[tuple[str, tuple]] = []

    def execute(self, sql, params):
        self.executed.append((sql, params))

    def fetchall(self):
        return [("KORE-1", "SETTLED")]

    def close(self):
        pass


class _FakePyodbc:
    def __init__(self) -> None:
        self.cursor_obj = _FakeCursor()

    def cursor(self):
        return self.cursor_obj

    def rollback(self):
        pass

    def close(self):
        pass


@pytest.mark.parametrize("module", [uetr_search, uetr_uv_koreid_store])
def test_sql_connect_returns_working_shared_wrapper(module, monkeypatch) -> None:
    raw = _FakePyodbc()

    async def fake_sql_connect(_raw, *, database=None, timeout=60.0):
        return sync_ledger_schema._AsyncSqlConn(raw)

    monkeypatch.setattr(sync_ledger_schema, "sql_connect", fake_sql_connect)
    monkeypatch.setattr(module, "_sql_connection_string", lambda: "Server=x;Database=y")
    monkeypatch.setattr(module, "_sql_database_name", lambda: "KoreNetProd")

    async def run():
        conn = await module._sql_connect()
        assert isinstance(conn, sync_ledger_schema._AsyncSqlConn)
        row = await conn.fetchrow(
            "SELECT kore_id, core_status FROM transactions WHERE uetr = ?", UETR
        )
        await conn.close()
        return row

    assert asyncio.run(run()) == {"kore_id": "KORE-1", "core_status": "SETTLED"}
    assert raw.cursor_obj.executed[0][1] == (UETR,)


@pytest.mark.parametrize("scheme", ["mssql", "sqlserver", "ado", "odbc"])
def test_async_adapter_prefers_projected_identity_for_url_credentials(
    scheme, monkeypatch
) -> None:
    import pyodbc

    raw = _FakePyodbc()
    calls = []
    token = b"synthetic-test-token"
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", "/projected/test-token")
    monkeypatch.setattr(
        sync_ledger_schema,
        "_token_provider",
        lambda: SimpleNamespace(token_struct=lambda: token),
    )

    def connect(connstr, **kwargs):
        calls.append((connstr, kwargs))
        return raw

    monkeypatch.setattr(pyodbc, "connect", connect)

    async def run():
        if scheme in ("ado", "odbc"):
            dsn = (
                "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
                "Database=KoreNetProd;User Id=test-user;Password=test-password;"
                "Authentication=ActiveDirectoryServicePrincipal;Encrypt=yes"
            )
            if scheme == "odbc":
                dsn = "DRIVER={ODBC Driver 18 for SQL Server};" + dsn
        else:
            dsn = (
                f"{scheme}://test-user:test-password@"
                "korenet-sql-san-prod.database.windows.net:1433/KoreNetProd"
            )
        conn = await sync_ledger_schema.sql_connect(dsn)
        await conn.close()

    asyncio.run(run())

    assert len(calls) == 1
    connstr, options = calls[0]
    assert "UID=" not in connstr
    assert "PWD=" not in connstr
    assert "Authentication=" not in connstr
    assert "SERVER=tcp:korenet-sql-san-prod.database.windows.net,1433" in connstr
    assert "DATABASE=KoreNetProd" in connstr
    assert options["attrs_before"] == {1256: token}


@pytest.mark.parametrize("scheme", ["mssql", "sqlserver"])
def test_async_adapter_keeps_credentials_without_projected_identity(
    scheme, monkeypatch
) -> None:
    import pyodbc

    calls = []
    monkeypatch.delenv("AZURE_FEDERATED_TOKEN_FILE", raising=False)
    monkeypatch.setattr(
        sync_ledger_schema,
        "_token_provider",
        lambda: pytest.fail("Explicit credentials must not request an ambient token"),
    )

    def connect(connstr, **kwargs):
        calls.append((connstr, kwargs))
        return _FakePyodbc()

    monkeypatch.setattr(pyodbc, "connect", connect)

    async def run():
        conn = await sync_ledger_schema.sql_connect(
            f"{scheme}://test-user:test-password@"
            "korenet-sql-san-prod.database.windows.net:1433/KoreNetProd"
        )
        await conn.close()

    asyncio.run(run())

    assert len(calls) == 1
    connstr, options = calls[0]
    assert "UID=test-user" in connstr
    assert "PWD=test-password" in connstr
    assert options["attrs_before"] is None


def test_projected_identity_token_failure_never_falls_back_to_credentials(
    monkeypatch,
) -> None:
    import pyodbc

    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", "/projected/test-token")

    def unavailable_token():
        raise RuntimeError("Synthetic token acquisition failure")

    monkeypatch.setattr(
        sync_ledger_schema,
        "_token_provider",
        lambda: SimpleNamespace(token_struct=unavailable_token),
    )
    monkeypatch.setattr(
        pyodbc,
        "connect",
        lambda *args, **kwargs: pytest.fail("Credential fallback is not permitted"),
    )

    with pytest.raises(RuntimeError, match="Synthetic token acquisition failure"):
        asyncio.run(
            sync_ledger_schema.sql_connect(
                "mssql://test-user:test-password@"
                "korenet-sql-san-prod.database.windows.net:1433/KoreNetProd"
            )
        )
