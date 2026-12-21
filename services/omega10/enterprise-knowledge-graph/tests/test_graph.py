"""Tests for the in-memory graph engine primitives."""

from __future__ import annotations

from ekg.config import get_settings
from ekg.graph import Graph
from ekg.ingest import apply_snapshot
from ekg.models import EdgeType, NodeType


def _graph(snapshot):
    g = Graph(get_settings())
    apply_snapshot(g, snapshot)
    return g


def test_apply_snapshot_counts(snapshot):
    g = _graph(snapshot)
    assert g.node_count == 10
    assert g.edge_count == 7


def test_apply_drops_dangling_edges(snapshot):
    from ekg.models import Edge

    snapshot.edges.append(
        Edge(
            id="RELATED_TO:x->y",
            type=EdgeType.RELATED_TO,
            sourceId="service:x",
            targetId="service:y",
        )
    )
    g = Graph(get_settings())
    summary = apply_snapshot(g, snapshot)
    assert summary["edgesDropped"] == 1
    assert summary["edgesApplied"] == 7


def test_neighborhood(snapshot):
    g = _graph(snapshot)
    nb = g.neighborhood("service:payment-api")
    assert nb is not None
    out_targets = {e.target_id for e in nb.outbound}
    assert "service:ledger-db" in out_targets
    assert "corridor:ZA-US" in out_targets
    assert "agent:sovereign-cloud" in out_targets


def test_traverse_depth(snapshot):
    g = _graph(snapshot)
    # depth 1 from payment-api reaches direct neighbours only
    sub1 = g.traverse("service:payment-api", 1)
    ids1 = {n.id for n in sub1.nodes}
    assert "corridor:ZA-US" in ids1
    assert "currency:USD" not in ids1  # 2 hops away
    # depth 2 reaches currency + incident (via corridor)
    sub2 = g.traverse("service:payment-api", 2)
    ids2 = {n.id for n in sub2.nodes}
    assert "currency:USD" in ids2
    assert "incident:INC-1" in ids2


def test_shortest_path(snapshot):
    g = _graph(snapshot)
    # directed path payment-api -> corridor -> incident
    p = g.shortest_path("service:payment-api", "incident:INC-1")
    assert p.found
    assert p.length == 2
    assert p.nodes == ["service:payment-api", "corridor:ZA-US", "incident:INC-1"]


def test_shortest_path_directed_vs_undirected(snapshot):
    g = _graph(snapshot)
    # ledger-db has no outbound edges; directed path to payment-api fails
    assert not g.shortest_path("service:ledger-db", "service:payment-api").found
    # undirected succeeds
    assert g.shortest_path(
        "service:ledger-db", "service:payment-api", directed=False
    ).found


def test_subgraph_by_type(snapshot):
    g = _graph(snapshot)
    sub = g.subgraph_by_type({NodeType.SERVICE})
    assert {n.id for n in sub.nodes} == {"service:payment-api", "service:ledger-db"}
    # only the service->service edge is included
    assert all(
        e.source_id.startswith("service:") and e.target_id.startswith("service:")
        for e in sub.edges
    )


def test_search(snapshot):
    g = _graph(snapshot)
    res = g.search("payment")
    assert res.hits
    assert res.hits[0].node.id == "service:payment-api"
    res2 = g.search("mellon", {NodeType.BANK})
    assert all(h.node.type == NodeType.BANK for h in res2.hits)


def test_stats(snapshot):
    g = _graph(snapshot)
    s = g.stats()
    assert s.node_count == 10
    assert s.nodes_by_type["SERVICE"] == 2
    assert s.nodes_by_type["BANK"] == 2
