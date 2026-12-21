"""GraphQL schema (Strawberry) exposing the knowledge graph read-only.

Queries: node, neighborhood, shortestPath, search, stats. No mutations —
ingest/resolution are control-plane operations on the REST surface.
"""

from __future__ import annotations

from typing import List, Optional

import strawberry

from .security import new_correlation_id


@strawberry.type
class NodeType_:
    id: str
    type: str
    name: str
    labels: List[str]


@strawberry.type
class EdgeType_:
    id: str
    type: str
    source_id: str
    target_id: str
    weight: float


@strawberry.type
class NeighborhoodType:
    node: Optional[NodeType_]
    neighbors: List[NodeType_]
    inbound: List[EdgeType_]
    outbound: List[EdgeType_]
    found: bool


@strawberry.type
class PathType:
    found: bool
    length: int
    nodes: List[str]


@strawberry.type
class SearchHitType:
    id: str
    name: str
    type: str
    score: float
    matched_on: List[str]


@strawberry.type
class StatsType:
    node_count: int
    edge_count: int


def _node(d) -> NodeType_:
    return NodeType_(
        id=d["id"], type=d["type"], name=d.get("name", ""), labels=d.get("labels", [])
    )


def _edge(d) -> EdgeType_:
    return EdgeType_(
        id=d["id"],
        type=d["type"],
        source_id=d["sourceId"],
        target_id=d["targetId"],
        weight=d.get("weight", 1.0),
    )


@strawberry.type
class Query:
    @strawberry.field(description="Retrieve a node's neighbourhood.")
    def neighborhood(self, info: strawberry.Info, node_id: str) -> NeighborhoodType:
        engine = info.context["engine"]
        res = engine.neighborhood(node_id, new_correlation_id()).result
        nb = res.get("neighborhood")
        if not nb:
            return NeighborhoodType(
                node=None, neighbors=[], inbound=[], outbound=[], found=False
            )
        return NeighborhoodType(
            node=_node(nb["node"]),
            neighbors=[_node(n) for n in nb.get("neighbors", [])],
            inbound=[_edge(e) for e in nb.get("inbound", [])],
            outbound=[_edge(e) for e in nb.get("outbound", [])],
            found=True,
        )

    @strawberry.field(description="Unweighted shortest path between two nodes.")
    def shortest_path(
        self,
        info: strawberry.Info,
        source_id: str,
        target_id: str,
        directed: bool = True,
    ) -> PathType:
        engine = info.context["engine"]
        res = engine.shortest_path(
            source_id, target_id, new_correlation_id(), directed
        ).result
        return PathType(
            found=res["found"], length=res["length"], nodes=res.get("nodes", [])
        )

    @strawberry.field(description="Keyword semantic search over nodes.")
    def search(
        self, info: strawberry.Info, query: str, limit: int = 20
    ) -> List[SearchHitType]:
        engine = info.context["engine"]
        res = engine.search(query, new_correlation_id(), None, limit).result
        hits = []
        for h in res.get("hits", []):
            node = h["node"]
            hits.append(
                SearchHitType(
                    id=node["id"],
                    name=node.get("name", ""),
                    type=node["type"],
                    score=h["score"],
                    matched_on=h.get("matchedOn", []),
                )
            )
        return hits

    @strawberry.field(description="Graph statistics.")
    def stats(self, info: strawberry.Info) -> StatsType:
        engine = info.context["engine"]
        res = engine.stats(new_correlation_id()).result
        return StatsType(node_count=res["nodeCount"], edge_count=res["edgeCount"])


schema = strawberry.Schema(query=Query)
