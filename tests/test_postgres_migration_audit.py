from pathlib import Path

import pytest

from Scripts.audit_postgres_migration import category_for, scan_file


@pytest.mark.parametrize(
    "source,rule",
    [
        ("options.UseSqlServer(connection);", "sqlserver_client"),
        ("using Microsoft.Data.SqlClient;", "sqlserver_client"),
        ("import pyodbc", "sqlserver_client"),
        ('url = "mssql+pyodbc://example"', "sqlserver_url"),
        ("image: mcr.microsoft.com/mssql/server:2022-latest", "sqlserver_image"),
        ("server: example.database.windows.net", "sqlserver_endpoint"),
        ("provider: SqlServer", "sqlserver_configuration"),
        ("sqlcmd -S example", "sqlserver_tool"),
        ('import sql from "mssql";', "sqlserver_node_client"),
        ("Name NVARCHAR(100)", "tsql_dialect"),
        ("Created DATETIME2", "tsql_dialect"),
        ("Id UNIQUEIDENTIFIER DEFAULT NEWID()", "tsql_dialect"),
        ("port: 1433", "sqlserver_port"),
    ],
)
def test_detects_sqlserver_without_disclosing_source(tmp_path, source, rule):
    path = tmp_path / "sample.ts"
    path.write_text(source + " password=DO_NOT_DISCLOSE", encoding="utf-8")
    findings = scan_file(tmp_path, Path("sample.ts"))
    assert any(item["rule"] == rule for item in findings)
    assert all(item["line"] == 1 for item in findings)
    assert "DO_NOT_DISCLOSE" not in str(findings)


@pytest.mark.parametrize(
    "source",
    [
        "options.UseNpgsql(connection);",
        "scope = 'https://ossrdbms-aad.database.windows.net/.default'",
        "host = 'example.postgres.database.azure.com'",
        "amount numeric(18,4), id uuid, created timestamptz",
    ],
)
def test_postgres_is_not_reported_as_sqlserver(tmp_path, source):
    (tmp_path / "sample.cs").write_text(source, encoding="utf-8")
    assert scan_file(tmp_path, Path("sample.cs")) == []


@pytest.mark.parametrize(
    "path,line,category",
    [
        (
            "KoreNet.Data.Migrator/Services/DataMigrationService.cs",
            "using Microsoft.Data.SqlClient;",
            "migration_source_review",
        ),
        (
            "Fabric.Data/Migrations/old.sql",
            "Id UNIQUEIDENTIFIER",
            "migration_history_review",
        ),
        ("tests/test_old.py", "import pyodbc", "test_reference"),
        ("worker.py", "# SQLServer is not supported", "comment_reference"),
        ("worker.py", "import pyodbc", "code_or_configuration_review"),
    ],
)
def test_classification_preserves_source_and_history(path, line, category):
    assert category_for(Path(path), line) == category


def test_build_output_is_excluded(tmp_path):
    assert scan_file(tmp_path, Path("service/obj/generated.cs")) == []
