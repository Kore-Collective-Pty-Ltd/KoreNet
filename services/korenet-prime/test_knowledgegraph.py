"""Enterprise Knowledge Graph tests (#6) — entities, relations, traversal, search."""

from __future__ import annotations

import pytest

from knowledgegraph import KnowledgeGraph, KnowledgeGraphError


def _graph() -> KnowledgeGraph:
    g = KnowledgeGraph()
    g.upsert_node("corridor:za-uk", "Corridor", {"sla": "T+1"})
    g.upsert_node("bank:absa", "Bank", {"country": "ZA"})
    g.upsert_node("bank:hsbc", "Bank", {"country": "UK"})
    g.relate("corridor:za-uk", "bank:absa", "ORIGINATES")
    g.relate("corridor:za-uk", "bank:hsbc", "TERMINATES")
    g.relate("bank:absa", "bank:hsbc", "SETTLES_WITH")
    return g


def test_upsert_and_get():
    g = _graph()
    node = g.get_node("bank:absa")
    assert node["type"] == "Bank"
    assert node["props"]["country"] == "ZA"


def test_relate_missing_node_fail_closed():
    g = _graph()
    with pytest.raises(KnowledgeGraphError):
        g.relate("corridor:za-uk", "bank:ghost", "X")


def test_neighbors_depth1():
    g = _graph()
    n = g.neighbors("corridor:za-uk", depth=1)
    ids = {x["id"] for x in n}
    assert ids == {"bank:absa", "bank:hsbc"}


def test_neighbors_reltype_filter():
    g = _graph()
    n = g.neighbors("corridor:za-uk", depth=1, rel_type="ORIGINATES")
    assert [x["id"] for x in n] == ["bank:absa"]


def test_neighbors_depth2_reaches_transitive():
    g = _graph()
    g.upsert_node("clearing:swift", "Clearing", {})
    g.relate("bank:hsbc", "clearing:swift", "CLEARS_VIA")
    n = g.neighbors("corridor:za-uk", depth=2)
    ids = {x["id"] for x in n}
    assert "clearing:swift" in ids


def test_find_path():
    g = _graph()
    path = g.find_path("corridor:za-uk", "bank:hsbc")
    assert path[0] == "corridor:za-uk"
    assert path[-1] == "bank:hsbc"


def test_find_path_none_when_unreachable():
    g = _graph()
    g.upsert_node("island", "Node", {})
    assert g.find_path("island", "bank:hsbc") is None


def test_query_by_type_and_props():
    g = _graph()
    banks = g.query(node_type="Bank")
    assert len(banks) == 2
    za = g.query(node_type="Bank", props_match={"country": "ZA"})
    assert len(za) == 1 and za[0]["id"] == "bank:absa"


def test_lexical_search():
    g = _graph()
    results, mode = g.search("hsbc", limit=5)
    assert mode == "lexical"
    assert any(r["id"] == "bank:hsbc" for r in results)


def test_archive_hides_node_and_edges():
    g = _graph()
    assert g.archive_node("bank:absa") is True
    assert g.get_node("bank:absa") is None
    # Neighbors of corridor no longer include the archived bank.
    ids = {x["id"] for x in g.neighbors("corridor:za-uk", depth=1)}
    assert "bank:absa" not in ids
    # Relating to an archived node fails closed.
    with pytest.raises(KnowledgeGraphError):
        g.relate("corridor:za-uk", "bank:absa", "X")


def test_stats():
    g = _graph()
    s = g.stats()
    assert s["nodes"] == 3
    assert s["edges"] == 3
    assert s["nodesByType"]["Bank"] == 2


def test_upsert_validation_fail_closed():
    g = KnowledgeGraph()
    with pytest.raises(KnowledgeGraphError):
        g.upsert_node("", "Bank")
    with pytest.raises(KnowledgeGraphError):
        g.upsert_node("x", "")
