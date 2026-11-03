from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest

from workspace_store import WorkspaceConflict, WorkspaceError, WorkspaceNotFound, WorkspaceStore

CID = "00000000-0000-4000-8000-000000000001"
OTHER_TENANT = "00000000-0000-4000-8000-000000000002"


@pytest.fixture
def local_sql(monkeypatch):
    from korenet_infrastructure.testing.azure_sql import disposable_database

    with disposable_database("TierOneWorkspaceTest", monkeypatch) as db:
        db.execute_file(Path(__file__).parent / "migrations/001_workspace_sqlserver.sql", times=2)
        yield db.dsn


def create(store, key="create", title="Original"):
    return store.create("order-drafts", title, "DRAFT", {"amount": "12345678901234567890.000000000000000001"}, "operator", CID, CID, key)


def test_sql_crud_replay_tenants_and_exact_values(local_sql):
    store = WorkspaceStore(local_sql, tenant_id=CID)
    other = WorkspaceStore(local_sql, tenant_id=OTHER_TENANT)
    original = create(store)
    other_record = create(other)
    updated = store.update("order-drafts", original.record_id, 1, {"title": "Updated"}, "operator", CID, CID, "update")
    assert create(store) == original
    assert store.get("order-drafts", original.record_id).data == original.data
    assert [item.record_id for item in other.list("order-drafts")] == [other_record.record_id]
    assert other.audit(original.record_id) == []
    with pytest.raises(WorkspaceNotFound):
        other.get("order-drafts", original.record_id)
    deleted = store.delete("order-drafts", original.record_id, updated.version, "operator", CID, CID, "delete")
    assert store.delete("order-drafts", original.record_id, updated.version, "operator", CID, CID, "delete") == deleted
    assert store.list("order-drafts") == []
    assert [event["version"] for event in store.audit(original.record_id)] == [1, 2, 3]
    with pytest.raises(WorkspaceNotFound):
        store.get("order-drafts", original.record_id)


def test_sql_concurrent_duplicate_creates(local_sql):
    def request(_):
        return create(WorkspaceStore(local_sql, tenant_id=CID))
    with ThreadPoolExecutor(max_workers=4) as executor:
        records = list(executor.map(request, range(8)))
    assert len({record.record_id for record in records}) == 1
    assert len(WorkspaceStore(local_sql, tenant_id=CID).audit(records[0].record_id)) == 1


def test_sql_concurrent_updates_preserve_one_winner(local_sql):
    original = create(WorkspaceStore(local_sql, tenant_id=CID))
    def request(index):
        store = WorkspaceStore(local_sql, tenant_id=CID)
        try:
            return store.update("order-drafts", original.record_id, 1, {"title": str(index)}, "operator", CID, CID, "update-" + str(index))
        except WorkspaceConflict:
            return None
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(request, range(2)))
    assert sum(result is not None for result in results) == 1
    assert len(WorkspaceStore(local_sql, tenant_id=CID).audit(original.record_id)) == 2


def test_sql_event_rejection_rolls_back_record(local_sql, monkeypatch):
    store = WorkspaceStore(local_sql, tenant_id=CID)
    insert_event = store._insert_event
    def invalid_event(connection, event):
        event["correlationId"] = "invalid-uuid"
        insert_event(connection, event)
    monkeypatch.setattr(store, "_insert_event", invalid_event)
    with pytest.raises(WorkspaceError, match="WORKSPACE_PERSISTENCE_FAILED"):
        create(store)
    assert store.list("order-drafts") == []


def test_sql_schema_missing_fails_without_runtime_ddl(local_sql):
    import pyodbc
    with closing(pyodbc.connect(local_sql, autocommit=True)) as connection:
        connection.execute("DROP TABLE tier_one.workspace_events")
    with pytest.raises(WorkspaceError, match="WORKSPACE_PERSISTENCE_INIT_FAILED"):
        WorkspaceStore(local_sql, tenant_id=CID, require_persistence=False)


def test_sql_commit_is_visible_on_a_fresh_connection(local_sql, monkeypatch):
    import pyodbc
    store = WorkspaceStore(local_sql, tenant_id=CID)
    connect = store._connect
    observations = []

    class ObservedConnection:
        def __init__(self, connection):
            self.connection = connection

        def execute(self, *arguments):
            return self.connection.execute(*arguments)

        def commit(self):
            before = self.connection.execute("SELECT @@TRANCOUNT, COUNT(*) FROM tier_one.workspace_records").fetchone()
            self.connection.commit()
            after = self.connection.execute("SELECT @@TRANCOUNT, COUNT(*) FROM tier_one.workspace_records").fetchone()
            observations.append((tuple(before), tuple(after)))

        def rollback(self):
            self.connection.rollback()

        def close(self):
            self.connection.close()

    monkeypatch.setattr(store, "_connect", lambda: ObservedConnection(connect()))
    create(store)
    with closing(pyodbc.connect(local_sql, autocommit=True)) as connection:
        count = connection.execute("SELECT COUNT(*) FROM tier_one.workspace_records").fetchone()[0]
    assert count == 1, observations