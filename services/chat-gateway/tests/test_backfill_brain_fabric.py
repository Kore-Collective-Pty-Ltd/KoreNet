"""Offline source mapping checks; no database, Kubernetes, or MCP calls."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "backfill_brain_fabric.py"
SPEC = importlib.util.spec_from_file_location("backfill_brain_fabric", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
backfill = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backfill)


@pytest.fixture(autouse=True)
def block_external_access(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("backfill tests must never access real services")

    monkeypatch.setattr(backfill.subprocess, "run", blocked)
    monkeypatch.setattr(backfill.httpx.Client, "request", blocked)
    monkeypatch.delenv("KORENET_SQL_CONNECTION_STRING", raising=False)


def fake_database(monkeypatch, rows):
    calls = []
    cursor = SimpleNamespace(
        execute=lambda *args: calls.append(("execute", args)),
        fetchall=lambda: rows,
    )
    connection = SimpleNamespace(
        cursor=lambda: cursor,
        rollback=lambda: calls.append(("rollback",)),
        close=lambda: calls.append(("close",)),
    )

    def connect(dsn, **kwargs):
        calls.append(("connect", dsn, kwargs))
        return connection

    monkeypatch.setitem(sys.modules, "pyodbc", SimpleNamespace(connect=connect))
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "nonsecret-test-setting")
    return calls


def test_missing_configuration_fails_before_connection(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyodbc", SimpleNamespace())
    with pytest.raises(ValueError, match="KORENET_SQL_CONNECTION_STRING"):
        backfill.read_vectormesh_rows()


def test_sql_projection_preserves_embedding_and_provenance(monkeypatch):
    metadata = {
        "source": "original-author",
        "id": "original-id",
        "createdAt": "original-time",
        "embedding": [7, 8],
        "sourceMetadata": {"nested": True},
        "koreId": "record-provenance",
    }
    calls = fake_database(
        monkeypatch,
        [("row-1", "full content", "[0, -0.125, 1.25]", json.dumps(metadata), "source-time")],
    )
    rows = backfill.read_vectormesh_rows()
    assert rows == [{
        "id": "row-1", "content": "full content", "embedding": [0, -0.125, 1.25],
        "metadata": metadata, "created_at": "source-time",
    }]
    assert calls == [
        ("connect", "nonsecret-test-setting", {"timeout": 15, "autocommit": False, "readonly": True}),
        ("execute", (backfill.VECTORMESH_SELECT,)),
        ("rollback",), ("close",),
    ]
    assert backfill.VECTORMESH_SELECT == (
        "SELECT [id], [content], [embedding], [metadata], [created_at] "
        "FROM [public].[vectormesh_embeddings] ORDER BY [created_at], [id]"
    )
    item = backfill.plan_rows(rows)[0]
    assert item["embedding"] == rows[0]["embedding"]
    assert item["tag"] == "import:korenet_fabric:vectormesh_embeddings:row-1"
    assert item["metadata"]["sourceMetadata"] == metadata
    assert item["metadata"]["embedding"] == [7, 8]
    assert item["metadata"]["source"] == "korenet_fabric.vectormesh_embeddings"
    assert item["metadata"]["id"] == "row-1"
    assert item["metadata"]["createdAt"] == "source-time"


@pytest.mark.parametrize("embedding", [None, "[]", "[0]"])
def test_null_empty_and_zero_vectors_remain_distinct(monkeypatch, embedding):
    fake_database(monkeypatch, [("row", "content", embedding, None, "time")])
    row = backfill.read_vectormesh_rows()[0]
    expected = None if embedding is None else json.loads(embedding)
    assert row["embedding"] == expected
    assert backfill.plan_rows([row])[0]["embedding"] == expected


@pytest.mark.parametrize("embedding", ["", "null", "{}", '["1"]', "[true]", "[NaN]", "[Infinity]", "[1e999]"])
def test_invalid_vector_fails_and_releases_connection(monkeypatch, embedding):
    calls = fake_database(monkeypatch, [("row", "content", embedding, "{}", "time")])
    with pytest.raises(ValueError):
        backfill.read_vectormesh_rows()
    assert calls[-2:] == [("rollback",), ("close",)]


@pytest.mark.parametrize("metadata", ["", "[]", "null", "false"])
def test_invalid_metadata_is_not_silently_discarded(monkeypatch, metadata):
    calls = fake_database(monkeypatch, [("row", "content", "[1]", metadata, "time")])
    with pytest.raises(ValueError):
        backfill.read_vectormesh_rows()
    assert calls[-2:] == [("rollback",), ("close",)]


def test_oversized_source_content_is_not_truncated():
    with pytest.raises(ValueError, match="refusing truncation"):
        backfill.plan_rows([{"id": "row", "content": "x" * (backfill.MAX_CONTENT + 1)}])


@pytest.mark.parametrize("failure_stage", ["execute", "fetchall", "rollback"])
def test_database_failures_propagate_and_close_connection(monkeypatch, failure_stage):
    calls = []

    def fail():
        raise RuntimeError("offline database failure")

    def execute(statement):
        calls.append(("execute", statement))
        if failure_stage == "execute":
            fail()

    def fetchall():
        if failure_stage == "fetchall":
            fail()
        return []

    def rollback():
        calls.append(("rollback",))
        if failure_stage == "rollback":
            fail()

    cursor = SimpleNamespace(execute=execute, fetchall=fetchall)
    connection = SimpleNamespace(
        cursor=lambda: cursor,
        rollback=rollback,
        close=lambda: calls.append(("close",)),
    )
    monkeypatch.setitem(sys.modules, "pyodbc", SimpleNamespace(connect=lambda *args, **kwargs: connection))
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "nonsecret-test-setting")
    with pytest.raises(RuntimeError, match="offline database failure"):
        backfill.read_vectormesh_rows()
    assert calls[-2:] == [("rollback",), ("close",)]


def test_source_values_never_become_sql(monkeypatch):
    content = "'; DROP TABLE [public].[vectormesh_embeddings]; --"
    calls = fake_database(monkeypatch, [("row", content, "[1]", "{}", "time")])
    rows = backfill.read_vectormesh_rows()
    assert calls[1] == ("execute", (backfill.VECTORMESH_SELECT,))
    assert backfill.plan_rows(rows)[0]["content"] == content