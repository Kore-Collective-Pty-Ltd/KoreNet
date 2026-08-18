from __future__ import annotations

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


@pytest.mark.parametrize("status", ["EXECUTED", "FILLED", "MINTED", "SETTLED"])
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


def test_production_mode_requires_postgres_configuration():
    with pytest.raises(WorkspaceError, match="WORKSPACE_PERSISTENCE_REQUIRED"):
        WorkspaceStore(dsn="", require_persistence=True)
