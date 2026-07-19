"""Tests for the VectorMesh embeddings backfill script (offline, no DB/model)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "db"
    / "backfill"
    / "backfill_vectormesh_embeddings.py"
)
_spec = importlib.util.spec_from_file_location("vm_backfill", _MODULE_PATH)
assert _spec and _spec.loader
bf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bf)


def test_deterministic_embedding_shape_and_unit_norm():
    vec = bf.deterministic_embedding("hello world", 1536)
    assert len(vec) == 1536
    norm = sum(x * x for x in vec) ** 0.5
    assert abs(norm - 1.0) < 1e-9


def test_deterministic_embedding_is_reproducible():
    assert bf.deterministic_embedding("abc", 64) == bf.deterministic_embedding(
        "abc", 64
    )
    assert bf.deterministic_embedding("abc", 64) != bf.deterministic_embedding(
        "xyz", 64
    )


def test_parse_dotnet_connection_string():
    cs = bf.parse_connection_string(
        "Host=h.example.com;Database=korenet_fabric;Port=5432;"
        "Username=bob;Password=secret;SSL Mode=Require;"
    )
    assert "host=h.example.com" in cs
    assert "dbname=korenet_fabric" in cs
    assert "user=bob" in cs
    assert "sslmode=require" in cs  # normalised to lowercase


def test_parse_uri_connection_string_passthrough():
    uri = "postgresql://u:p@h:5432/db?sslmode=require"
    assert bf.parse_connection_string(uri) == uri


def test_parse_connection_string_missing_host_fails():
    import pytest

    with pytest.raises(ValueError):
        bf.parse_connection_string("Database=x;Username=y;")


def test_chunk_text_respects_max_chars():
    text = "\n\n".join(["para " * 50 for _ in range(10)])
    chunks = bf.chunk_text(text, 500)
    assert chunks
    assert all(len(c) <= 500 for c in chunks)


def test_assert_identifier_rejects_injection():
    import pytest

    bf._assert_identifier("table", "vectormesh_embeddings")  # ok
    with pytest.raises(ValueError):
        bf._assert_identifier("table", "x; DROP TABLE y")


def test_vector_literal_format():
    assert bf.vector_literal([0.1, -0.2, 0.0]) == "[0.1,-0.2,0.0]"


def test_provider_fails_closed_without_model_or_optin(monkeypatch):
    import pytest

    monkeypatch.delenv("AZURE_OPENAI_ENDPOINT", raising=False)
    monkeypatch.delenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", raising=False)
    with pytest.raises(ValueError):
        bf.EmbeddingProvider(1536, allow_deterministic=False)


def test_provider_deterministic_optin(monkeypatch):
    monkeypatch.delenv("AZURE_OPENAI_ENDPOINT", raising=False)
    monkeypatch.delenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", raising=False)
    p = bf.EmbeddingProvider(1536, allow_deterministic=True)
    assert p.name == "deterministic-dev"
    assert len(p.embed("some text")) == 1536
