import asyncio

import pytest
from pom import omega_sql
from pom.config import Settings
from pom.models import PlanetaryReport
from pom.persistence import ReportStore


def test_report_store_uses_sql_configuration(monkeypatch):
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "nonsecret-test-setting")
    settings = Settings()
    assert settings.persistence_enabled
    assert settings.sql_connection_string == "nonsecret-test-setting"


def test_report_save_is_parameterized_and_startup_probes_schema(monkeypatch):
    calls = []

    class Connection:
        async def execute(self, sql, *arguments):
            calls.append((sql, arguments))

        async def __aenter__(self):
            return self

        async def __aexit__(self, *arguments):
            pass

    class Pool:
        def acquire(self):
            return Connection()

        async def close(self):
            pass

    async def connect(**arguments):
        assert arguments["dsn"] == "nonsecret-test-setting"
        return Pool()

    monkeypatch.setattr(omega_sql, "create_pool", connect)

    async def check():
        store = ReportStore(Settings(sql_connection_string="nonsecret-test-setting"))
        await store.start()
        await store.save(
            PlanetaryReport(
                correlationId="report-test",
                generatedAt="2026-10-11T00:00:00Z",
                overallHealth=0.95,
                regionCount=2,
                serviceCount=3,
            )
        )
        await store.stop()

    asyncio.run(check())
    assert "SELECT TOP (0)" in calls[0][0]
    assert "CREATE TABLE" not in calls[0][0]
    assert "dbo.pom_planetary_report" in calls[1][0]
    assert "@p6" in calls[1][0]
    assert calls[1][1][0] == "report-test"
    assert '"overallHealth": 0.95' in calls[1][1][-1]


def test_configured_startup_failure_is_not_swallowed(monkeypatch):
    async def unavailable(**arguments):
        raise RuntimeError("SQL unavailable")

    monkeypatch.setattr(omega_sql, "create_pool", unavailable)
    store = ReportStore(Settings(sql_connection_string="nonsecret-test-setting"))
    with pytest.raises(RuntimeError, match="SQL unavailable"):
        asyncio.run(store.start())
    assert store._pool is None
