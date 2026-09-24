"""In-memory property-graph engine.

Holds nodes + directed typed edges with adjacency indexes and implements the
read query primitives: neighbourhood retrieval, depth-limited BFS traversal,
unweighted shortest path (BFS), type-filtered subgraph extraction, keyword
semantic search, and stats. Deterministic and dependency-free (stdlib only)
so it is always correct without external services.

The engine is the single source of truth for graph state in-process; the
Repository persists/loads it. All operations are read-only w.r.t. KoreNet
domain state — the graph is a projection.
"""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Dict, List, Optional, Set, Tuple

from .config import Settings
from .models import (
    Edge,
    EdgeType,
    GraphStats,
    Neighborhood,
    Node,
    NodeType,
    PathResult,
    SearchHit,
    SearchResult,
    Subgraph,
)


def _tokens(text: str) -> Set[str]:
    return {
        t for t in "".join(c.lower() if c.isalnum() else " " for c in text).split() if t
    }


class Graph:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._nodes: Dict[str, Node] = {}
        self._edges: Dict[str, Edge] = {}
        # adjacency: node_id -> list of edge ids
        self._out: Dict[str, List[str]] = defaultdict(list)
        self._in: Dict[str, List[str]] = defaultdict(list)

    # ---- mutation (projection ingest only) --------------------------------
    def upsert_node(self, node: Node) -> None:
        self._nodes[node.id] = node

    def upsert_edge(self, edge: Edge) -> None:
        if edge.id in self._edges:
            old = self._edges[edge.id]
            # remove old adjacency if endpoints changed
            if old.source_id != edge.source_id or old.target_id != edge.target_id:
                self._out[old.source_id] = [
                    e for e in self._out[old.source_id] if e != edge.id
                ]
                self._in[old.target_id] = [
                    e for e in self._in[old.target_id] if e != edge.id
                ]
        self._edges[edge.id] = edge
        if edge.id not in self._out[edge.source_id]:
            self._out[edge.source_id].append(edge.id)
        if edge.id not in self._in[edge.target_id]:
            self._in[edge.target_id].append(edge.id)

    def remove_node(self, node_id: str) -> None:
        self._nodes.pop(node_id, None)
        for eid in list(self._out.get(node_id, [])) + list(self._in.get(node_id, [])):
            self._edges.pop(eid, None)
        self._out.pop(node_id, None)
        self._in.pop(node_id, None)
        # scrub dangling references
        for adj in (self._out, self._in):
            for nid, eids in adj.items():
                adj[nid] = [e for e in eids if e in self._edges]

    def clear(self) -> None:
        self._nodes.clear()
        self._edges.clear()
        self._out.clear()
        self._in.clear()

    # ---- read primitives --------------------------------------------------
    @property
    def node_count(self) -> int:
        return len(self._nodes)

    @property
    def edge_count(self) -> int:
        return len(self._edges)

    def get_node(self, node_id: str) -> Optional[Node]:
        return self._nodes.get(node_id)

    def all_nodes(self) -> List[Node]:
        return list(self._nodes.values())

    def all_edges(self) -> List[Edge]:
        return list(self._edges.values())

    def neighborhood(self, node_id: str) -> Optional[Neighborhood]:
        node = self._nodes.get(node_id)
        if node is None:
            return None
        outbound = [self._edges[e] for e in self._out.get(node_id, [])]
        inbound = [self._edges[e] for e in self._in.get(node_id, [])]
        neighbor_ids: List[str] = []
        seen: Set[str] = set()
        for e in outbound:
            if e.target_id not in seen and e.target_id in self._nodes:
                seen.add(e.target_id)
                neighbor_ids.append(e.target_id)
        for e in inbound:
            if e.source_id not in seen and e.source_id in self._nodes:
                seen.add(e.source_id)
                neighbor_ids.append(e.source_id)
        return Neighborhood(
            node=node,
            inbound=inbound,
            outbound=outbound,
            neighbors=[self._nodes[n] for n in neighbor_ids],
        )

    def traverse(
        self,
        start_id: str,
        depth: int,
        edge_types: Optional[Set[EdgeType]] = None,
        directed: bool = True,
    ) -> Subgraph:
        """Depth-limited BFS from `start_id`. Returns the reachable subgraph."""
        max_depth = min(depth, self._settings.max_traversal_depth)
        if start_id not in self._nodes:
            return Subgraph(nodes=[], edges=[], truncated=False)

        visited_nodes: Set[str] = {start_id}
        visited_edges: Set[str] = set()
        frontier: deque[Tuple[str, int]] = deque([(start_id, 0)])
        truncated = False

        while frontier:
            current, d = frontier.popleft()
            if d >= max_depth:
                continue
            edge_ids = list(self._out.get(current, []))
            if not directed:
                edge_ids += list(self._in.get(current, []))
            for eid in edge_ids:
                edge = self._edges[eid]
                if edge_types and edge.type not in edge_types:
                    continue
                nxt = edge.target_id if edge.source_id == current else edge.source_id
                if nxt not in self._nodes:
                    continue
                visited_edges.add(eid)
                if nxt not in visited_nodes:
                    if len(visited_nodes) >= self._settings.max_result_nodes:
                        truncated = True
                        continue
                    visited_nodes.add(nxt)
                    frontier.append((nxt, d + 1))

        return Subgraph(
            nodes=[self._nodes[n] for n in visited_nodes],
            edges=[self._edges[e] for e in visited_edges],
            truncated=truncated,
        )

    def shortest_path(
        self, source_id: str, target_id: str, directed: bool = True
    ) -> PathResult:
        """Unweighted BFS shortest path from source to target."""
        if source_id not in self._nodes or target_id not in self._nodes:
            return PathResult(found=False, length=0, nodes=[], edges=[])
        if source_id == target_id:
            return PathResult(found=True, length=0, nodes=[source_id], edges=[])

        prev: Dict[str, Tuple[str, str]] = {}  # node -> (prev_node, edge_id)
        visited: Set[str] = {source_id}
        q: deque[str] = deque([source_id])

        while q:
            current = q.popleft()
            edge_ids = list(self._out.get(current, []))
            if not directed:
                edge_ids += list(self._in.get(current, []))
            for eid in edge_ids:
                edge = self._edges[eid]
                nxt = edge.target_id if edge.source_id == current else edge.source_id
                if nxt not in self._nodes or nxt in visited:
                    continue
                visited.add(nxt)
                prev[nxt] = (current, eid)
                if nxt == target_id:
                    # reconstruct
                    path_nodes = [target_id]
                    path_edges: List[Edge] = []
                    cur = target_id
                    while cur in prev:
                        p, e = prev[cur]
                        path_edges.append(self._edges[e])
                        path_nodes.append(p)
                        cur = p
                    path_nodes.reverse()
                    path_edges.reverse()
                    return PathResult(
                        found=True,
                        length=len(path_edges),
                        nodes=path_nodes,
                        edges=path_edges,
                    )
                q.append(nxt)

        return PathResult(found=False, length=0, nodes=[], edges=[])

    def subgraph_by_type(
        self, node_types: Set[NodeType], include_edges: bool = True
    ) -> Subgraph:
        node_ids = {n.id for n in self._nodes.values() if n.type in node_types}
        truncated = False
        if len(node_ids) > self._settings.max_result_nodes:
            node_ids = set(list(node_ids)[: self._settings.max_result_nodes])
            truncated = True
        edges = []
        if include_edges:
            edges = [
                e
                for e in self._edges.values()
                if e.source_id in node_ids and e.target_id in node_ids
            ]
        return Subgraph(
            nodes=[self._nodes[n] for n in node_ids],
            edges=edges,
            truncated=truncated,
        )

    def search(
        self, query: str, node_types: Optional[Set[NodeType]] = None, limit: int = 20
    ) -> SearchResult:
        """Deterministic keyword search over id/name/labels/properties.

        Scores by weighted token overlap: name matches weigh highest, then
        labels, then property values, then id. Exact substring on name/id gets
        a bonus so precise lookups rank first.
        """
        q_tokens = _tokens(query)
        q_lower = query.strip().lower()
        hits: List[SearchHit] = []

        for node in self._nodes.values():
            if node_types and node.type not in node_types:
                continue
            matched: List[str] = []
            score = 0.0

            name_tokens = _tokens(node.name)
            if q_tokens & name_tokens:
                score += 3.0 * len(q_tokens & name_tokens)
                matched.append("name")
            if q_lower and q_lower in node.name.lower():
                score += 4.0
                if "name" not in matched:
                    matched.append("name")

            label_tokens = _tokens(" ".join(node.labels))
            if q_tokens & label_tokens:
                score += 1.5 * len(q_tokens & label_tokens)
                matched.append("labels")

            prop_text = " ".join(str(v) for v in node.properties.values())
            prop_tokens = _tokens(prop_text)
            if q_tokens & prop_tokens:
                score += 1.0 * len(q_tokens & prop_tokens)
                matched.append("properties")

            id_tokens = _tokens(node.id)
            if q_tokens & id_tokens:
                score += 0.75 * len(q_tokens & id_tokens)
                matched.append("id")
            if q_lower and q_lower in node.id.lower():
                score += 2.0
                if "id" not in matched:
                    matched.append("id")

            if score > 0:
                hits.append(
                    SearchHit(node=node, score=round(score, 4), matchedOn=matched)
                )

        hits.sort(key=lambda h: (h.score, h.node.id), reverse=True)
        return SearchResult(query=query, hits=hits[:limit])

    def stats(self) -> GraphStats:
        by_node: Dict[str, int] = defaultdict(int)
        for n in self._nodes.values():
            by_node[n.type.value] += 1
        by_edge: Dict[str, int] = defaultdict(int)
        for e in self._edges.values():
            by_edge[e.type.value] += 1
        return GraphStats(
            nodeCount=len(self._nodes),
            edgeCount=len(self._edges),
            nodesByType=dict(by_node),
            edgesByType=dict(by_edge),
        )
