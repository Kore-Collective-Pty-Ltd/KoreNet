import importlib.util
import ast
import os
from contextlib import closing
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("convert_omega_sql", Path(__file__).resolve().parents[1] / "Scripts" / "convert_omega_sql.py")
converter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(converter)


def test_report_schema_and_probe_use_sql_server_types():
    probe, ddl = converter.convert_sql("CREATE SCHEMA IF NOT EXISTS reports; CREATE TABLE IF NOT EXISTS reports.daily (id UUID PRIMARY KEY, report JSONB NOT NULL, created TIMESTAMPTZ NOT NULL);")
    assert probe == "SELECT TOP (0) * FROM dbo.[reports_daily];"
    assert "UNIQUEIDENTIFIER" in ddl
    assert "NVARCHAR(MAX)" in ddl
    assert "DATETIMEOFFSET" in ddl
    assert "JSONB" not in ddl


def test_report_conflict_insert_is_locked_and_parameterized():
    sql, _ = converter.convert_sql("INSERT INTO reports.daily (id, report) VALUES ($1,$2) ON CONFLICT (id) DO NOTHING")
    assert "UPDLOCK, HOLDLOCK" in sql
    assert "SERIALIZABLE" in sql
    assert "@p1" in sql and "@p2" in sql
    assert "ON CONFLICT" not in sql


def test_limit_and_returning_are_native_tsql():
    sql, _ = converter.convert_sql("SELECT report FROM reports.daily ORDER BY created DESC LIMIT $1")
    assert "TOP (@p1)" in sql
    sql, _ = converter.convert_sql("INSERT INTO reports.daily (report) VALUES ($1) RETURNING id")
    assert "OUTPUT INSERTED.id" in sql


def test_conflict_updates_are_not_guessed():
    with pytest.raises(ValueError, match="explicit service-specific port"):
        converter.convert_sql("INSERT INTO reports.daily (id) VALUES ($1) ON CONFLICT (id) DO UPDATE SET id = excluded.id")


def test_indexed_metadata_is_bounded_but_report_payload_is_lossless():
    _, ddl = converter.convert_sql("CREATE TABLE IF NOT EXISTS reports.daily (id TEXT PRIMARY KEY, risk TEXT, report JSONB); CREATE INDEX IF NOT EXISTS ix_risk ON reports.daily (risk);")
    assert "id NVARCHAR(256) PRIMARY KEY" in ddl
    assert "risk NVARCHAR(256)" in ddl
    assert "report NVARCHAR(MAX)" in ddl


def test_switched_family_has_consistent_sql_configuration_and_packaging():
    root = Path(__file__).resolve().parents[1]
    shared = (root / "services" / "shared" / "omega_sql.py").read_text()
    switched = 0
    for path in (root / "services").glob("omega*/**/persistence.py"):
        source = path.read_text()
        if "sql_driver.create_pool" not in source:
            continue
        ast.parse(source)
        service = path.parent.parent
        config = path.with_name("config.py").read_text()
        ast.parse(config)
        assert "KORENET_SQL_CONNECTION_STRING" in config
        assert "pg_connection_string" not in config
        assert "KORENET_PG_CONNECTION_STRING" not in config
        assert "pyodbc==5.2.0" in (service / "requirements.txt").read_text()
        assert "asyncpg==" not in (service / "requirements.txt").read_text()
        assert "msodbcsql18" in (service / "Dockerfile").read_text()
        assert "slim-bookworm" in (service / "Dockerfile").read_text()
        assert path.with_name("omega_sql.py").read_text() == shared
        assert (service / "sql" / "001_report_store.sql").is_file()
        switched += 1
    assert switched == 41


def test_all_supported_report_schemas_execute_twice_on_sql_server():
    if os.getenv("KORENET_RUN_LOCALDB_TESTS") != "true":
        pytest.skip("Enable disposable SQL Server validation explicitly")
    import pyodbc

    root = Path(__file__).resolve().parents[1]
    database = "KoreOmegaSchemaConversionTest"
    master_dsn = "DRIVER={ODBC Driver 17 for SQL Server};SERVER=(localdb)\\MSSQLLocalDB;DATABASE=master;Trusted_Connection=yes;"
    with closing(pyodbc.connect(master_dsn, autocommit=True)) as master:
        assert master.execute("SELECT DB_ID(?)", (database,)).fetchone()[0] is None
        master.execute("CREATE DATABASE [KoreOmegaSchemaConversionTest]")
        try:
            dsn = f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER=(localdb)\\MSSQLLocalDB;DATABASE={database};Trusted_Connection=yes;"
            converted = 0
            with closing(pyodbc.connect(dsn, autocommit=True)) as connection:
                for path in sorted((root / "services").glob("omega*/**/persistence.py")):
                    if "asyncpg" not in path.read_text() and "sql_driver" not in path.read_text():
                        continue
                    if path.parent.name == "ekg":
                        continue
                    if "sql_driver" in path.read_text():
                        source = path.read_text()
                        migration = (path.parent.parent / "sql" / "001_report_store.sql").read_text()
                    else:
                        source, migration = converter.analyze(path)
                    try:
                        connection.execute(migration)
                        connection.execute(migration)
                    except pyodbc.Error as error:
                        pytest.fail(f"Generated SQL schema failed for {path.relative_to(root)}: {error}")
                    assert "from . import omega_sql" in source
                    converted += 1
            assert converted == 41
        finally:
            master.execute("ALTER DATABASE [KoreOmegaSchemaConversionTest] SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
            master.execute("DROP DATABASE [KoreOmegaSchemaConversionTest]")