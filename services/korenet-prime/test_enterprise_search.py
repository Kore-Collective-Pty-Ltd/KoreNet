"""Tests for Enterprise Semantic Search (capability #12) — federated, read-only."""

from __future__ import annotations

import pytest
from enterprise_search import (
    CallableSource,
    EnterpriseSearch,
    EnterpriseSearchError,
    GraphSearchSource,
    MemorySearchSource,
)


class _FakeMemory:
    """Minimal MemoryFabric stand-in: scope -> (results, mode)."""

    def __init__(self, table):
        self._table = table

    def search(self, scope, query, limit):
        return self._table.get(scope, ([], "lexical"))


class _FakeGraph:
    def __init__(self, results, mode="semantic"):
        self._results = results
        self._mode = mode

    def search(self, query, limit=10):
        return self._results[:limit], self._mode


def _mem_src(table, scope):
    return MemorySearchSource(_FakeMemory(table), scope)


def test_requires_at_least_one_source():
    with pytest.raises(EnterpriseSearchError):
        EnterpriseSearch([])


def test_empty_query_fail_closed():
    es = EnterpriseSearch([_mem_src({"org": ([], "lexical")}, "org")])
    with pytest.raises(EnterpriseSearchError):
        es.query("   ")


def test_limit_out_of_range_fail_closed():
    es = EnterpriseSearch([_mem_src({"org": ([], "lexical")}, "org")])
    with pytest.raises(EnterpriseSearchError):
        es.query("x", limit=0)
    with pytest.raises(EnterpriseSearchError):
        es.query("x", limit=1000)


def test_unknown_source_filter_fail_closed():
    es = EnterpriseSearch([_mem_src({"org": ([], "lexical")}, "org")])
    with pytest.raises(EnterpriseSearchError):
        es.query("x", sources=["memory:nope"])


def test_semantic_ranked_by_cosine_descending():
    table = {
        "org": (
            [
                {"key": "a", "value": {"t": "low"}, "meta": {}, "score": 0.2},
                {"key": "b", "value": {"t": "high"}, "meta": {}, "score": 0.9},
            ],
            "semantic",
        )
    }
    es = EnterpriseSearch([_mem_src(table, "org")])
    r = es.query("q", limit=10)
    assert r["mode"] == "semantic"
    assert [h["id"] for h in r["results"]] == ["b", "a"]
    assert r["results"][0]["matchQuality"] == 0.9


def test_semantic_outranks_lexical_at_equal_visibility():
    mem = {"org": ([{"key": "lex", "value": {}, "meta": {}, "score": None}], "lexical")}
    graph = _FakeGraph([{"id": "sem", "type": "Doc", "props": {}, "score": 0.55}], "semantic")
    es = EnterpriseSearch([_mem_src(mem, "org"), GraphSearchSource(graph)])
    r = es.query("q")
    # semantic 0.55 > lexical sentinel 0.5 -> graph node first
    assert r["results"][0]["id"] == "sem"
    assert r["results"][1]["id"] == "lex"
    assert r["mode"] == "mixed"


def test_source_priority_tiebreak_is_declaration_order():
    # two lexical hits, equal sentinel quality -> earlier-declared source wins
    a = {"org": ([{"key": "x", "value": {}, "meta": {}, "score": None}], "lexical")}
    graph = _FakeGraph([{"id": "x", "type": "T", "props": {}, "score": None}], "lexical")
    es = EnterpriseSearch([_mem_src(a, "org"), GraphSearchSource(graph)])
    r = es.query("q")
    assert r["results"][0]["source"] == "memory:org"


def test_federates_multiple_memory_scopes_and_graph():
    table = {
        "session": ([{"key": "s1", "value": {}, "meta": {}, "score": 0.4}], "semantic"),
        "org": ([{"key": "o1", "value": {}, "meta": {}, "score": 0.8}], "semantic"),
    }
    mem = _FakeMemory(table)
    graph = _FakeGraph([{"id": "g1", "type": "Node", "props": {}, "score": 0.6}], "semantic")
    es = EnterpriseSearch([
        MemorySearchSource(mem, "session"),
        MemorySearchSource(mem, "org"),
        GraphSearchSource(graph),
    ])
    r = es.query("q", limit=10)
    assert [h["id"] for h in r["results"]] == ["o1", "g1", "s1"]
    assert r["totalHits"] == 3
    assert {s["source"] for s in r["sources"]} == {"memory:session", "memory:org", "graph"}


def test_source_filter_restricts_federation():
    table = {
        "session": ([{"key": "s1", "value": {}, "meta": {}, "score": 0.4}], "semantic"),
        "org": ([{"key": "o1", "value": {}, "meta": {}, "score": 0.8}], "semantic"),
    }
    mem = _FakeMemory(table)
    es = EnterpriseSearch([MemorySearchSource(mem, "session"), MemorySearchSource(mem, "org")])
    r = es.query("q", sources=["memory:org"])
    assert [h["id"] for h in r["results"]] == ["o1"]


def test_limit_truncates_global_result_set():
    table = {"org": ([
        {"key": f"k{i}", "value": {}, "meta": {}, "score": 0.9 - i * 0.01} for i in range(20)
    ], "semantic")}
    es = EnterpriseSearch([_mem_src(table, "org")])
    r = es.query("q", limit=5)
    assert r["count"] == 5
    assert r["totalHits"] == 20


def test_source_error_surfaced_not_silent():
    def boom(query, limit):
        raise RuntimeError("backend down")

    good = {"org": ([{"key": "ok", "value": {}, "meta": {}, "score": 0.5}], "semantic")}
    es = EnterpriseSearch([
        CallableSource("flaky", "doc", boom),
        _mem_src(good, "org"),
    ])
    r = es.query("q")
    assert r["results"][0]["id"] == "ok"  # good source still returns
    assert "errors" in r and r["errors"][0]["source"] == "flaky"


def test_snippet_truncated():
    big = {"org": ([{"key": "k", "value": {"blob": "z" * 5000}, "meta": {}, "score": 0.7}], "semantic")}
    es = EnterpriseSearch([_mem_src(big, "org")])
    r = es.query("q")
    assert len(r["results"][0]["snippet"]) <= 240


def test_deterministic_repeat():
    table = {"org": ([
        {"key": "a", "value": {}, "meta": {}, "score": 0.5},
        {"key": "b", "value": {}, "meta": {}, "score": 0.5},
    ], "semantic")}
    es = EnterpriseSearch([_mem_src(table, "org")])
    r1 = es.query("q")
    r2 = es.query("q")
    assert [h["id"] for h in r1["results"]] == [h["id"] for h in r2["results"]]


def test_no_results_mode_none():
    es = EnterpriseSearch([_mem_src({"org": ([], "lexical")}, "org")])
    r = es.query("q")
    assert r["mode"] in ("none", "lexical")
    assert r["count"] == 0


def test_source_names_reflects_declaration():
    es = EnterpriseSearch([
        _mem_src({}, "session"),
        _mem_src({}, "org"),
        GraphSearchSource(_FakeGraph([])),
    ])
    assert es.source_names() == ["memory:session", "memory:org", "graph"]
