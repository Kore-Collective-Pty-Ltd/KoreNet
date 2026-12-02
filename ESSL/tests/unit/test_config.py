"""Unit tests for configuration."""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse

import pytest
from essl_common.config import Settings, to_odbc_connection_string

ADO_CONNSTR = (
    "Server=tcp:essl-test.database.windows.net,1433;Database=essl;"
    "User Id=essl_app;Password=unit-test-placeholder;Encrypt=True;TrustServerCertificate=False"
)

_SQL_ENV_VARS = ("KORENET_SQL_CONNECTION_STRING", "SQL_CONNECTION_STRING")


@pytest.fixture(autouse=True)
def _isolated_sql_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in _SQL_ENV_VARS + ("ESSL_ENV",):
        monkeypatch.delenv(var, raising=False)


def _odbc_connect(dsn: str) -> str:
    return parse_qs(urlparse(dsn).query)["odbc_connect"][0]


class TestSettings:
    def test_default_values(self) -> None:
        settings = Settings()
        assert settings.essl_env == "development"
        assert settings.sql_connection_string == ""
        assert settings.sql_odbc_driver == "ODBC Driver 18 for SQL Server"
        assert settings.neo4j_uri == "bolt://localhost:7687"
        assert not hasattr(settings, "postgres_host")

    def test_sql_dsn_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", ADO_CONNSTR)
        settings = Settings()
        dsn = settings.sql_dsn
        assert dsn.startswith("mssql+aioodbc:///?odbc_connect=")
        odbc = _odbc_connect(dsn)
        assert odbc.startswith("Driver={ODBC Driver 18 for SQL Server};")
        assert "Server=tcp:essl-test.database.windows.net,1433" in odbc
        assert "Database=essl" in odbc
        assert "UID=essl_app" in odbc
        assert "Encrypt=True" in odbc

    def test_sql_dsn_sync(self) -> None:
        settings = Settings(sql_connection_string=ADO_CONNSTR)
        dsn = settings.sql_dsn_sync
        assert dsn.startswith("mssql+pyodbc:///?odbc_connect=")
        assert "Database=essl" in _odbc_connect(dsn)

    def test_sql_connection_string_fallback_env(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("SQL_CONNECTION_STRING", ADO_CONNSTR)
        assert Settings().sql_connection_string == ADO_CONNSTR

    def test_sql_dsn_fails_closed_when_unset(self) -> None:
        settings = Settings()
        with pytest.raises(RuntimeError, match="no default credentials"):
            _ = settings.sql_dsn
        with pytest.raises(RuntimeError, match="no default credentials"):
            _ = settings.sql_dsn_sync

    @pytest.mark.parametrize(
        "retired",
        [
            "postgresql://essl:x@db/essl",
            "postgresql+pg8000://essl:x@db/essl",
            "postgres://essl@db/essl",
            "host=db dbname=essl user=essl",
        ],
    )
    def test_retired_postgres_connection_strings_rejected(self, retired: str) -> None:
        settings = Settings(sql_connection_string=retired)
        with pytest.raises(RuntimeError, match="PostgreSQL is retired"):
            _ = settings.sql_dsn

    def test_odbc_connection_string_passthrough(self) -> None:
        odbc = "Driver={ODBC Driver 18 for SQL Server};Server=tcp:x,1433;Database=essl;Encrypt=yes"
        assert to_odbc_connection_string(odbc) == odbc

    def test_ado_aad_authentication_mapped(self) -> None:
        odbc = to_odbc_connection_string(
            "Server=tcp:x.database.windows.net;Database=essl;Authentication=Active Directory Managed Identity"
        )
        assert "Authentication=ActiveDirectoryMsi" in odbc
        assert odbc.endswith("Encrypt=yes")

    def test_missing_server_rejected(self) -> None:
        with pytest.raises(RuntimeError, match="no Server"):
            to_odbc_connection_string("Database=essl;User Id=a")

    def test_is_production(self) -> None:
        settings = Settings()
        assert settings.is_production is False

        settings_prod = Settings(essl_env="production")
        assert settings_prod.is_production is True

    def test_service_urls(self) -> None:
        settings = Settings()
        assert settings.service_port == 8000
        assert settings.graph_service_url == "http://localhost:8001"
        assert settings.ingestion_service_url == "http://localhost:8002"
        assert settings.simulation_service_url == "http://localhost:8003"
        assert settings.scoring_service_url == "http://localhost:8004"
