# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
from __future__ import annotations

import json
from decimal import Decimal

import pytest
from workspace_store import (
    WorkspaceConflict,
    WorkspaceError,
    WorkspaceNotFound,
    WorkspaceStore,
)

CID = "00000000-0000-4000-8000-000000000001"


def create_record(store: WorkspaceStore, key: str = "create-1"):
    return store.create(
        "order-drafts",
        "Buy KUSD",
        "DRAFT",
        {"side": "BUY", "quantity": "10"},
        "operator@korenet.cloud",
        CID,
        CID,
        key,
    )


def test_create_update_delete_and_audit_are_versioned():
    store = WorkspaceStore(dsn="", require_persistence=False)
    created = create_record(store)
    updated = store.update(
        "order-drafts",
        created.record_id,
        1,
        {"status": "VALIDATED"},
        "checker@korenet.cloud",
        CID,
        CID,
        "update-1",
    )
    deleted = store.delete(
        "order-drafts",
        created.record_id,
        2,
        "operator@korenet.cloud",
        CID,
        CID,
        "delete-1",
    )

    assert (created.version, updated.version, deleted.version) == (1, 2, 3)
    assert deleted.status == "ARCHIVED"
    assert [event["eventType"] for event in store.audit(created.record_id)] == [
        "tier_one.workspace.created",
        "tier_one.workspace.updated",
        "tier_one.workspace.deleted",
    ]
    with pytest.raises(WorkspaceNotFound):
        store.get("order-drafts", created.record_id)


def test_create_retry_is_idempotent():
    store = WorkspaceStore(dsn="", require_persistence=False)
    first = create_record(store, "same-key")
    replay = create_record(store, "same-key")

    assert replay == first
    assert len(store.audit(first.record_id)) == 1


def test_stale_update_fails_closed():
    store = WorkspaceStore(dsn="", require_persistence=False)
    record = create_record(store)

    with pytest.raises(WorkspaceConflict, match="WORKSPACE_VERSION_CONFLICT"):
        store.update(
            "order-drafts",
            record.record_id,
            0,
            {"title": "stale"},
            "operator",
            CID,
            CID,
            "update-stale",
        )


def test_orchestration_commands_transition_and_audit_any_workspace_record():
    store = WorkspaceStore(dsn="", require_persistence=False)
    record = create_record(store)

    active = store.orchestrate(
        "order-drafts",
        record.record_id,
        1,
        "activate",
        "tier-one-operator",
        CID,
        CID,
        "orchestrate-activate",
    )
    review = store.orchestrate(
        "order-drafts",
        record.record_id,
        2,
        "request-review",
        "tier-one-operator",
        CID,
        CID,
        "orchestrate-review",
    )

    assert active.status == "ACTIVE"
    assert review.status == "REVIEW_REQUIRED"
    audit = store.audit(record.record_id)
    assert [event["eventType"] for event in audit] == [
        "tier_one.workspace.created",
        "tier_one.workspace.orchestrated",
        "tier_one.workspace.orchestrated",
    ]
    assert audit[-1]["context"] == {
        "command": "request-review",
        "targetStatus": "REVIEW_REQUIRED",
    }


def test_orchestration_retry_is_idempotent_and_invalid_command_is_rejected():
    store = WorkspaceStore(dsn="", require_persistence=False)
    record = create_record(store)
    first = store.orchestrate(
        "order-drafts",
        record.record_id,
        1,
        "validate",
        "tier-one-operator",
        CID,
        CID,
        "orchestrate-same",
    )
    replay = store.orchestrate(
        "order-drafts",
        record.record_id,
        1,
        "validate",
        "tier-one-operator",
        CID,
        CID,
        "orchestrate-same",
    )

    assert replay == first
    assert len(store.audit(record.record_id)) == 2
    with pytest.raises(WorkspaceError, match="ORCHESTRATION_COMMAND_INVALID"):
        store.orchestrate(
            "order-drafts",
            record.record_id,
            2,
            "execute",
            "tier-one-operator",
            CID,
            CID,
            "orchestrate-execute",
        )


@pytest.mark.parametrize("status", ["UNVERIFIED", "FILLED", "MINTED", "UNCONFIRMED"])
def test_financial_terminal_states_are_forbidden(status: str):
    store = WorkspaceStore(dsn="", require_persistence=False)

    with pytest.raises(WorkspaceError, match="FINANCIAL_TERMINAL_STATE_FORBIDDEN"):
        store.create(
            "settlement-work-items",
            "Terminal state",
            status,
            {},
            "operator",
            CID,
            CID,
            f"create-{status}",
        )


def test_production_mode_requires_sql_configuration():
    with pytest.raises(WorkspaceError, match="WORKSPACE_PERSISTENCE_REQUIRED"):
        WorkspaceStore(dsn="", require_persistence=True)


def test_configured_sql_failure_cannot_fallback(monkeypatch):
    def fail_connect(self):
        raise RuntimeError("unavailable")

    monkeypatch.setattr(WorkspaceStore, "_connect", fail_connect)
    with pytest.raises(WorkspaceError, match="WORKSPACE_PERSISTENCE_INIT_FAILED"):
        WorkspaceStore(dsn="test-double", tenant_id=CID, require_persistence=False)


def test_configured_sql_requires_tenant():
    with pytest.raises(WorkspaceError, match="WORKSPACE_TENANT_REQUIRED"):
        WorkspaceStore(dsn="test-double", tenant_id="invalid")


def test_memory_replays_original_version_after_later_changes():
    store = WorkspaceStore(dsn="")
    original = create_record(store)
    store.update(
        "order-drafts",
        original.record_id,
        1,
        {"title": "Changed"},
        "operator",
        CID,
        CID,
        "update",
    )
    assert create_record(store) == original


def test_memory_rejects_replay_for_another_resource():
    store = WorkspaceStore(dsn="")
    create_record(store)
    with pytest.raises(WorkspaceConflict, match="IDEMPOTENCY_KEY_REUSED"):
        store.create(
            "audit-notes", "Other", "DRAFT", {}, "operator", CID, CID, "create-1"
        )


class SqlCursor:
    def __init__(self, rows=(), rowcount=1):
        self.rows = rows
        self.rowcount = rowcount

    def fetchall(self):
        return list(self.rows)

    def fetchone(self):
        return self.rows[0] if self.rows else None


class SqlConnection:
    def __init__(self):
        self.calls = []
        self.commits = 0
        self.rollbacks = 0
        self.closed = False
        self.replay = None
        self.record = None
        self.fail_event = False
        self.changed = 1
        self.lock_result = 0

    def execute(self, sql, parameters=()):
        self.calls.append((sql, parameters))
        assert "%s" not in sql and "jsonb" not in sql and "pg_advisory" not in sql
        assert sql.count("?") == len(parameters)
        if "sp_getapplock" in sql:
            return SqlCursor([(self.lock_result,)])
        if "SELECT event_type" in sql:
            return SqlCursor([self.replay] if self.replay else [])
        if "SELECT record_id" in sql:
            return SqlCursor([self.record] if self.record else [])
        if "INSERT INTO tier_one.workspace_events" in sql and self.fail_event:
            raise RuntimeError("test-double event failure")
        return SqlCursor(rowcount=self.changed)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True


@pytest.fixture
def sql_store(monkeypatch):
    connections = []

    def connect(self):
        connection = SqlConnection()
        connections.append(connection)
        return connection

    monkeypatch.setattr(WorkspaceStore, "_connect", connect)
    store = WorkspaceStore(dsn="test-double", tenant_id=CID)
    return store, connections


def test_sql_startup_only_validates_schema(sql_store):
    store, connections = sql_store
    assert store.backend == "sqlserver" and store.durable
    assert connections[0].closed
    assert all("SELECT TOP (0)" in query for query, _ in connections[0].calls)


def test_sql_create_binds_exact_json_and_commits_record_and_event(sql_store):
    store, connections = sql_store
    amount = "12345678901234567890.000000000000000001"
    record = store.create(
        "order-drafts",
        "Exact",
        "DRAFT",
        {"amount": Decimal(amount)},
        "operator",
        CID,
        CID,
        "key",
    )
    connection = connections[-1]
    writes = [(sql, values) for sql, values in connection.calls if "INSERT" in sql]
    assert len(writes) == 2
    assert all(values[0] == CID for _, values in writes)
    assert json.loads(writes[0][1][5])["amount"] == amount
    assert json.loads(writes[1][1][-1])["record"]["record_id"] == record.record_id
    assert connection.commits == 1 and connection.rollbacks == 0 and connection.closed
    assert "sp_getapplock" in connection.calls[1][0]


def test_sql_event_failure_rolls_back_and_closes(sql_store, monkeypatch):
    store, _ = sql_store
    connection = SqlConnection()
    connection.fail_event = True
    monkeypatch.setattr(store, "_connect", lambda: connection)
    with pytest.raises(WorkspaceError, match="WORKSPACE_PERSISTENCE_FAILED"):
        create_record(store)
    assert connection.rollbacks == 1 and connection.commits == 0 and connection.closed
    assert not store._records


def test_sql_reads_are_tenant_scoped(sql_store):
    store, connections = sql_store
    assert store.list("order-drafts") == []
    assert store.audit(CID) == []
    with pytest.raises(WorkspaceNotFound):
        store.get("order-drafts", CID)
    for connection in connections[1:]:
        query, values = connection.calls[-1]
        assert "tenant_id" in query and values[0] == CID
        assert connection.closed


def row_for(record):
    return (
        record.record_id,
        record.resource_type,
        record.title,
        record.status,
        json.dumps(record.data),
        record.version,
        record.created_by,
        record.updated_by,
        record.created_at,
        record.updated_at,
    )


@pytest.mark.parametrize("operation", ["update", "delete"])
def test_sql_version_conflict_rolls_back(sql_store, monkeypatch, operation):
    store, _ = sql_store
    original = create_record(WorkspaceStore(dsn=""))
    connection = SqlConnection()
    connection.record = row_for(original)
    monkeypatch.setattr(store, "_connect", lambda: connection)
    arguments = ["order-drafts", original.record_id, 0]
    if operation == "update":
        arguments.append({"title": "stale"})
    arguments.extend(["operator", CID, CID, "stale-key"])
    with pytest.raises(WorkspaceConflict, match="WORKSPACE_VERSION_CONFLICT"):
        getattr(store, operation)(*arguments)
    assert connection.rollbacks == 1 and connection.commits == 0 and connection.closed


@pytest.mark.parametrize("operation", ["update", "delete"])
def test_sql_mutations_check_affected_row_and_tenant(sql_store, monkeypatch, operation):
    store, _ = sql_store
    original = create_record(WorkspaceStore(dsn=""))
    connection = SqlConnection()
    connection.record = row_for(original)
    connection.changed = 0
    monkeypatch.setattr(store, "_connect", lambda: connection)
    arguments = ["order-drafts", original.record_id, 1]
    if operation == "update":
        arguments.append({"title": "new"})
    arguments.extend(["operator", CID, CID, "new-key"])
    with pytest.raises(WorkspaceConflict, match="WORKSPACE_VERSION_CONFLICT"):
        getattr(store, operation)(*arguments)
    query, values = connection.calls[-1]
    assert "WHERE tenant_id=?" in query and CID in values
    assert "version=?" in query and "deleted_at IS NULL" in query
    assert connection.rollbacks == 1


def test_sql_replay_uses_immutable_snapshot(sql_store, monkeypatch):
    store, _ = sql_store
    original = create_record(WorkspaceStore(dsn=""))
    connection = SqlConnection()
    event = store._event(original, "created", "operator", CID, CID, "create-1")
    connection.replay = (event["eventType"], json.dumps(event))
    monkeypatch.setattr(store, "_connect", lambda: connection)
    assert create_record(store) == original
    assert not any("INSERT" in query for query, _ in connection.calls)
    event["tenantId"] = "00000000-0000-4000-8000-000000000002"
    connection.replay = (event["eventType"], json.dumps(event))
    with pytest.raises(WorkspaceConflict, match="IDEMPOTENCY_KEY_REUSED"):
        create_record(store)


def test_sql_lock_failure_is_not_retried_or_written(sql_store, monkeypatch):
    store, _ = sql_store
    connection = SqlConnection()
    connection.lock_result = -1
    monkeypatch.setattr(store, "_connect", lambda: connection)
    with pytest.raises(WorkspaceConflict, match="WORKSPACE_LOCK_UNAVAILABLE"):
        create_record(store)
    assert connection.rollbacks == 1
    assert not any("INSERT" in query for query, _ in connection.calls)


def test_odbc_dsn_with_driver_still_exposes_sp_credentials():
    from workspace_store import _odbc_dsn

    normalized = _odbc_dsn(
        "DRIVER={ODBC Driver 18 for SQL Server};Server=tcp:db.database.windows.net,1433;"
        "Database=fixture;Authentication=Active Directory Service Principal;"
        "User Id=app;Password=secret;Encrypt=True"
    )
    pairs = dict(part.split("=", 1) for part in normalized.split(";"))
    assert pairs["driver"] == "{ODBC Driver 18 for SQL Server}"
    assert pairs["uid"] == "app" and pairs["pwd"] == "secret"
    assert "user id" not in pairs and "password" not in pairs
    assert pairs["authentication"] == "ActiveDirectoryServicePrincipal"
    assert pairs["encrypt"] == "yes"
