"""Tests for entity resolution."""

from __future__ import annotations

from ekg.config import get_settings
from ekg.graph import Graph
from ekg.ingest import apply_snapshot
from ekg.resolution import EntityResolver, similarity


def _graph(snapshot):
    g = Graph(get_settings())
    apply_snapshot(g, snapshot)
    return g


def test_identity_key_match(snapshot):
    g = _graph(snapshot)
    a = g.get_node("bank:bony-mellon")
    b = g.get_node("bank:irvtus3n")
    score, reason = similarity(a, b)
    assert score == 1.0
    assert reason == "identity-key-match"


def test_resolution_dry_run_lists_merge(snapshot):
    g = _graph(snapshot)
    res = EntityResolver(get_settings()).resolve(g, dry_run=True)
    assert any(
        {p.canonical_id, p.duplicate_id} == {"bank:bony-mellon", "bank:irvtus3n"}
        for p in res.merged
    )
    # dry-run does not mutate the graph
    assert g.get_node("bank:bony-mellon") is not None
    assert g.get_node("bank:irvtus3n") is not None
    assert g.node_count == 10


def test_resolution_merge_redirects_edges(snapshot):
    g = _graph(snapshot)
    # bony-mellon has the SETTLES_IN edge (degree 1) -> becomes canonical.
    res = EntityResolver(get_settings()).resolve(g, dry_run=False)
    assert res.merged
    # one bank node removed
    assert g.node_count == 9
    banks = [n for n in g.all_nodes() if n.type.value == "BANK"]
    assert len(banks) == 1
    canonical = banks[0].id
    # the SETTLES_IN edge now originates from the surviving canonical bank
    settles = [e for e in g.all_edges() if e.type.value == "SETTLES_IN"]
    assert settles
    assert settles[0].source_id == canonical
