"""Regression: UETR search/store must not re-wrap sql_connect()'s async wrapper.

Re-wrapping produced "'_AsyncSqlConn' object has no attribute 'cursor'" on every
ledger lookup, so GlobalPipelines ledger_merge saw all UETRs as untracked.
"""

from __future__ import annotations

import asyncio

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
        row = await conn.fetchrow("SELECT kore_id, core_status FROM transactions WHERE uetr = ?", UETR)
        await conn.close()
        return row

    assert asyncio.run(run()) == {"kore_id": "KORE-1", "core_status": "SETTLED"}
    assert raw.cursor_obj.executed[0][1] == (UETR,)
