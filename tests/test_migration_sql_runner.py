"""Tests for the ledger-backed SQL migration runner.

The important property is that listing pending work performs no DDL: a shadow
rehearsal must be able to report what is outstanding without touching the schema.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from korenet_infrastructure.migrations import sql_runner


class _FakeTx:
    def __init__(self, conn: "FakeConn") -> None:
        self._conn = conn

    async def __aenter__(self) -> "_FakeTx":
        self._conn.transactions += 1
        return self

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        return False


class FakeConn:
    """Minimal asyncpg-shaped stub recording what the runner did."""

    def __init__(self, *, ledger_exists: bool = True, applied=(), fail_on: str | None = None):
        self.ledger_exists = ledger_exists
        self._applied = list(applied)
        self.fail_on = fail_on
        self.bodies: list[str] = []
        self.recorded: list[str] = []
        self.ddl_executed = False
        self.transactions = 0

    async def fetchval(self, sql: str, *args):
        if "information_schema.tables" in sql:
            return self.ledger_exists
        return None

    async def fetch(self, sql: str, *args):
        if "SELECT migration_id" in sql:
            return [{"migration_id": m} for m in self._applied]
        return []

    async def execute(self, sql: str, *args):
        if "CREATE TABLE IF NOT EXISTS" in sql:
            self.ddl_executed = True
            self.ledger_exists = True
            return
        if "INSERT INTO" in sql:
            self.recorded.append(args[0])
            self._applied.append(args[0])
            return
        if self.fail_on and self.fail_on in sql:
            raise RuntimeError("syntax error at or near boom")
        self.bodies.append(sql)

    def transaction(self):
        return _FakeTx(self)


@pytest.fixture()
def migrations(tmp_path: Path) -> Path:
    d = tmp_path / "migrations"
    d.mkdir()
    (d / "002_second.sql").write_text("SELECT 2;", encoding="utf-8")
    (d / "001_first.sql").write_text("SELECT 1;", encoding="utf-8")
    (d / "notes.txt").write_text("ignored", encoding="utf-8")
    return d


def test_discover_is_lexically_ordered_and_sql_only(migrations: Path) -> None:
    assert sql_runner.describe(sql_runner.discover(migrations)) == ["001_first", "002_second"]


@pytest.mark.asyncio
async def test_pending_does_no_ddl_when_ledger_absent(migrations: Path) -> None:
    """A rehearsal must be able to list pending work without creating the ledger."""
    conn = FakeConn(ledger_exists=False)
    names = sql_runner.describe(await sql_runner.pending(conn, migrations))
    assert names == ["001_first", "002_second"]
    assert conn.ddl_executed is False


@pytest.mark.asyncio
async def test_pending_excludes_already_applied(migrations: Path) -> None:
    conn = FakeConn(applied=["001_first"])
    assert sql_runner.describe(await sql_runner.pending(conn, migrations)) == ["002_second"]


@pytest.mark.asyncio
async def test_apply_pending_applies_in_order_and_records(migrations: Path) -> None:
    conn = FakeConn(ledger_exists=False)
    outcome = await sql_runner.apply_pending(conn, migrations)
    assert outcome["status"] == "OK"
    assert outcome["applied"] == ["001_first", "002_second"]
    assert conn.recorded == ["001_first", "002_second"]
    assert conn.bodies == ["SELECT 1;", "SELECT 2;"]
    assert conn.ddl_executed is True
    assert conn.transactions == 2


@pytest.mark.asyncio
async def test_apply_pending_is_idempotent(migrations: Path) -> None:
    conn = FakeConn(applied=["001_first", "002_second"])
    outcome = await sql_runner.apply_pending(conn, migrations)
    assert outcome["applied"] == []
    assert conn.bodies == []


@pytest.mark.asyncio
async def test_apply_pending_stops_at_first_failure(migrations: Path) -> None:
    """A broken migration must not let later ones run against an unexpected schema."""
    conn = FakeConn(ledger_exists=False, fail_on="SELECT 1;")
    outcome = await sql_runner.apply_pending(conn, migrations)
    assert outcome["status"] == "ERROR"
    assert outcome["failed"] == "001_first"
    assert outcome["applied"] == []
    assert "002_second" not in conn.recorded
    assert conn.bodies == []


def test_missing_directory_yields_no_migrations(tmp_path: Path) -> None:
    assert sql_runner.discover(tmp_path / "absent") == []
