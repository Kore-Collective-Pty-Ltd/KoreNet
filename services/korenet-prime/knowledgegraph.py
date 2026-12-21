"""Enterprise Knowledge Graph (foundation capability #6).

An entity/relation graph with recursive traversal (neighbors, shortest path),
type/property querying, and semantic search over node content (reusing the
Azure OpenAI embeddings module, with lexical fallback). It complements the
Memory Fabric (#2): memory is key/value + recall, the graph is relationships.

Doctrine: soft-delete only (``archive_node`` — never destroys history);
fail-closed on relating non-existent nodes; thread-safe; no financial state.
"""

from __future__ import annotations

import json
import threading
from collections import deque
from typing import Any, Dict, List, Optional, Tuple

import embeddings


class KnowledgeGraphError(ValueError):
    """Raised on invalid graph operations (fail-closed)."""


class KnowledgeGraph:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        # node_id -> {"type","props","embedding","archived"}
        self._nodes: Dict[str, Dict[str, Any]] = {}
        # adjacency: src -> list of {"dst","relType","props"}
        self._edges: Dict[str, List[Dict[str, Any]]] = {}

    # -- mutation ------------------------------------------------------------
    def upsert_node(self, node_id: str, node_type: str,
                    props: Optional[Dict[str, Any]] = None) -> bool:
        if not node_id:
            raise KnowledgeGraphError("nodeId is required")
        if not node_type:
            raise KnowledgeGraphError("type is required")
        props = props or {}
        embedding = None
        if embeddings.is_configured():
            text = f"{node_id} {node_type} {json.dumps(props)}"
            embedding = embeddings.embed(text)
        with self._lock:
            self._nodes[node_id] = {
                "type": node_type,
                "props": props,
                "embedding": embedding,
                "archived": False,
            }
            self._edges.setdefault(node_id, [])
        return embedding is not None

    def relate(self, src: str, dst: str, rel_type: str,
               props: Optional[Dict[str, Any]] = None) -> None:
        if not rel_type:
            raise KnowledgeGraphError("relType is required")
        with self._lock:
            if src not in self._nodes or self._nodes[src]["archived"]:
                raise KnowledgeGraphError(f"source node not found: {src}")
            if dst not in self._nodes or self._nodes[dst]["archived"]:
                raise KnowledgeGraphError(f"destination node not found: {dst}")
            edges = self._edges.setdefault(src, [])
            for e in edges:  # idempotent on (dst, relType)
                if e["dst"] == dst and e["relType"] == rel_type:
                    e["props"] = props or {}
                    return
            edges.append({"dst": dst, "relType": rel_type, "props": props or {}})

    def archive_node(self, node_id: str) -> bool:
        """Soft-delete: hides the node + its edges from traversal/query."""
        with self._lock:
            node = self._nodes.get(node_id)
            if node is None:
                return False
            node["archived"] = True
            return True

    # -- read ----------------------------------------------------------------
    def get_node(self, node_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            node = self._nodes.get(node_id)
            if node is None or node["archived"]:
                return None
            return {"id": node_id, "type": node["type"], "props": node["props"]}

    def _active(self, node_id: str) -> bool:
        node = self._nodes.get(node_id)
        return node is not None and not node["archived"]

    def neighbors(self, node_id: str, depth: int = 1,
                  rel_type: Optional[str] = None) -> List[Dict[str, Any]]:
        if depth < 1:
            raise KnowledgeGraphError("depth must be >= 1")
        with self._lock:
            if not self._active(node_id):
                raise KnowledgeGraphError(f"node not found: {node_id}")
            seen = {node_id}
            frontier = deque([(node_id, 0)])
            out: List[Dict[str, Any]] = []
            while frontier:
                current, dist = frontier.popleft()
                if dist >= depth:
                    continue
                for e in self._edges.get(current, []):
                    dst = e["dst"]
                    if not self._active(dst):
                        continue
                    if rel_type and e["relType"] != rel_type:
                        continue
                    if dst not in seen:
                        seen.add(dst)
                        out.append(
                            {
                                "id": dst,
                                "type": self._nodes[dst]["type"],
                                "relType": e["relType"],
                                "distance": dist + 1,
                            }
                        )
                        frontier.append((dst, dist + 1))
            return out

    def find_path(self, src: str, dst: str,
                  max_depth: int = 6) -> Optional[List[str]]:
        with self._lock:
            if not self._active(src) or not self._active(dst):
                return None
            if src == dst:
                return [src]
            prev: Dict[str, str] = {src: ""}
            frontier = deque([(src, 0)])
            while frontier:
                current, dist = frontier.popleft()
                if dist >= max_depth:
                    continue
                for e in self._edges.get(current, []):
                    nxt = e["dst"]
                    if not self._active(nxt) or nxt in prev:
                        continue
                    prev[nxt] = current
                    if nxt == dst:
                        path = [dst]
                        while prev[path[-1]]:
                            path.append(prev[path[-1]])
                        return list(reversed(path))
                    frontier.append((nxt, dist + 1))
            return None

    def query(self, node_type: Optional[str] = None,
              props_match: Optional[Dict[str, Any]] = None,
              limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            out: List[Dict[str, Any]] = []
            for node_id, node in self._nodes.items():
                if node["archived"]:
                    continue
                if node_type and node["type"] != node_type:
                    continue
                if props_match and not all(
                    node["props"].get(k) == v for k, v in props_match.items()
                ):
                    continue
                out.append({"id": node_id, "type": node["type"],
                            "props": node["props"]})
                if len(out) >= limit:
                    break
            return out

    def search(self, query: str, limit: int = 10) -> Tuple[List[Dict[str, Any]], str]:
        """Return (results, mode). Semantic when embeddings configured, else lexical."""
        with self._lock:
            active = [
                (nid, n) for nid, n in self._nodes.items() if not n["archived"]
            ]
        query_vec = embeddings.embed(query) if embeddings.is_configured() else None
        if query_vec is not None:
            scored: List[Tuple[float, str, Dict[str, Any]]] = []
            for nid, n in active:
                emb = n.get("embedding")
                score = embeddings.cosine(query_vec, emb) if emb else 0.0
                scored.append((score, nid, n))
            scored.sort(key=lambda t: t[0], reverse=True)
            results = [
                {"id": nid, "type": n["type"], "props": n["props"],
                 "score": round(score, 6)}
                for score, nid, n in scored[:limit]
                if score > 0.0
            ]
            return results, "semantic"

        q = query.lower()
        results = []
        for nid, n in active:
            haystack = f"{nid} {n['type']} {json.dumps(n['props'])}".lower()
            if q in haystack:
                results.append({"id": nid, "type": n["type"], "props": n["props"],
                                "score": None})
            if len(results) >= limit:
                break
        return results, "lexical"

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            active_nodes = [n for n in self._nodes.values() if not n["archived"]]
            edge_count = sum(
                1
                for src, edges in self._edges.items()
                if self._active(src)
                for e in edges
                if self._active(e["dst"])
            )
            by_type: Dict[str, int] = {}
            for n in active_nodes:
                by_type[n["type"]] = by_type.get(n["type"], 0) + 1
            return {
                "nodes": len(active_nodes),
                "edges": edge_count,
                "archived": sum(1 for n in self._nodes.values() if n["archived"]),
                "nodesByType": by_type,
            }
