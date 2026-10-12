import asyncio
import importlib.util
from pathlib import Path
from contextlib import closing
import os
from uuid import UUID

import pytest

spec = importlib.util.spec_from_file_location("omega_sql", Path(__file__).with_name("omega_sql.py"))
omega_sql = importlib.util.module_from_spec(spec)
spec.loader.exec_module(omega_sql)


def test_parameter_order_repetition_and_quoted_literals():
    query, values = omega_sql.bind_parameters("SELECT @p2, '@p1', @p1, @p2", (10, 20))
    assert query == "SELECT ?, '@p1', ?, ?"
    assert values == (20, 10, 20)
    _, identifiers = omega_sql.bind_parameters("SELECT @p1", (UUID(int=1),))
    assert identifiers == (str(UUID(int=1)),)


@pytest.mark.parametrize("sql,arguments", [("SELECT @p2", (1,)), ("SELECT 1", (1,)), ("SELECT '@p1", ())])
def test_invalid_bindings_fail_closed(sql, arguments):
    with pytest.raises(ValueError):
        omega_sql.bind_parameters(sql, arguments)


def test_acquisition_closes_connection_and_pool_rejects_reuse(monkeypatch):
    closed = []

    class Connection:
        def close(self):
            closed.append(True)

    monkeypatch.setattr(omega_sql.pyodbc, "connect", lambda *args, **kwargs: Connection())

    async def check():
        pool = omega_sql.SqlPool("test-setting", 1)
        async with pool.acquire():
            pass
        await pool.close()
        with pytest.raises(RuntimeError):
            async with pool.acquire():
                pass

    asyncio.run(check())
    assert closed == [True]


def test_sql_roundtrip_and_metadata_length_rejection():
    if os.getenv("KORENET_RUN_LOCALDB_TESTS") != "true":
        pytest.skip("Enable disposable SQL Server adapter tests explicitly")
    import pyodbc

    master_dsn = "DRIVER={ODBC Driver 17 for SQL Server};SERVER=(localdb)\\MSSQLLocalDB;DATABASE=master;Trusted_Connection=yes;"
    database = "KoreOmegaAdapterTest"
    with closing(pyodbc.connect(master_dsn, autocommit=True)) as master:
        assert master.execute("SELECT DB_ID(?)", (database,)).fetchone()[0] is None
        master.execute("CREATE DATABASE [KoreOmegaAdapterTest]")
        try:
            dsn = f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER=(localdb)\\MSSQLLocalDB;DATABASE={database};Trusted_Connection=yes;"
            with closing(pyodbc.connect(dsn, autocommit=True)) as connection:
                connection.execute("CREATE TABLE dbo.reports (id int IDENTITY PRIMARY KEY, metadata nvarchar(256), payload nvarchar(max))")

            async def check():
                pool = await omega_sql.create_pool(dsn=dsn)
                try:
                    async with pool.acquire() as connection:
                        identity = await connection.fetchval("INSERT dbo.reports (metadata,payload) OUTPUT INSERTED.id VALUES (@p2,@p1)", "{" + "x" * 10000 + "}", "HIGH")
                        rows = await connection.fetch("SELECT metadata,payload FROM dbo.reports WHERE id=@p1", identity)
                        assert rows[0]["metadata"] == "HIGH"
                        assert len(rows[0]["payload"]) == 10002
                        with pytest.raises(pyodbc.Error):
                            await connection.execute("INSERT dbo.reports (metadata,payload) VALUES (@p1,@p2)", "x" * 257, "{}")
                        assert await connection.fetchval("SELECT COUNT(*) FROM dbo.reports") == 1
                finally:
                    await pool.close()

            asyncio.run(check())
        finally:
            master.execute("ALTER DATABASE [KoreOmegaAdapterTest] SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
            master.execute("DROP DATABASE [KoreOmegaAdapterTest]")