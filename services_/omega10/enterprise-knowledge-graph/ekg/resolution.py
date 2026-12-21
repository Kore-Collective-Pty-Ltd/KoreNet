"""Master entity resolution.

Detects and merges duplicate nodes that refer to the same real-world entity.
Candidates must share a NodeType; similarity combines normalised-id equality,
name-token Jaccard, and shared identifying properties (e.g. BIC for banks,
ISO code for currencies). Pairs at/above the configured threshold are merged:
the duplicate's edges are redirected to the canonical node, then the duplicate
is removed. Below-threshold near-matches are reported as candidates for review.
Deterministic and explainable.
"""

from __future__ import annotations

from typing import Dict, List, Set, Tuple

from .config import Settings
from .graph import Graph, _tokens
from .models import Edge, Node, NodeType, ResolutionPair, ResolutionResult

# Property keys that, when equal (case-insensitive), are strong identity signals.
_IDENTITY_KEYS_BY_TYPE: Dict[NodeType, Tuple[str, ...]] = {
    NodeType.BANK: ("bic", "swift", "lei"),
    NodeType.CURRENCY: ("iso", "code"),
    NodeType.CORRIDOR: ("corridor", "route"),
    NodeType.AGENT: ("agentId", "slug"),
    NodeType.SERVICE: ("service", "deployment"),
}


def _normalize_id(node_id: str) -> str:
    # strip type prefix and non-alnum, lowercase
    tail = node_id.split(":", 1)[-1]
    return "".join(c.lower() for c in tail if c.isalnum())


def _jaccard(a: Set[str], b: Set[str]) -> float:
    if not a and not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def _identity_match(a: Node, b: Node) -> bool:
    keys = _IDENTITY_KEYS_BY_TYPE.get(a.type, ())
    for k in keys:
        av = str(a.properties.get(k, "")).strip().lower()
        bv = str(b.properties.get(k, "")).strip().lower()
        if av and av == bv:
            return True
    return False


def similarity(a: Node, b: Node) -> Tuple[float, str]:
    """Return (score, reason) for two same-type nodes."""
    if a.type != b.type:
        return 0.0, "type-mismatch"
    if _identity_match(a, b):
        return 1.0, "identity-key-match"
    if _normalize_id(a.id) == _normalize_id(b.id) and _normalize_id(a.id):
        return 0.98, "normalized-id-match"
    name_sim = _jaccard(_tokens(a.name), _tokens(b.name))
    id_sim = _jaccard(_tokens(a.id), _tokens(b.id))
    score = 0.7 * name_sim + 0.3 * id_sim
    return (
        round(score, 4),
        f"name/id-jaccard(name={round(name_sim,3)},id={round(id_sim,3)})",
    )


class EntityResolver:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _redirect_edges(self, graph: Graph, dup_id: str, canonical_id: str) -> None:
        for edge in list(graph.all_edges()):
            if edge.source_id != dup_id and edge.target_id != dup_id:
                continue
            new_source = canonical_id if edge.source_id == dup_id else edge.source_id
            new_target = canonical_id if edge.target_id == dup_id else edge.target_id
            if new_source == new_target:
                continue  # drop self-loops created by the merge
            new_edge = Edge(
                id=f"{edge.type.value}:{new_source}->{new_target}",
                type=edge.type,
                sourceId=new_source,
                targetId=new_target,
                weight=edge.weight,
                properties=edge.properties,
            )
            graph.upsert_edge(new_edge)

    def resolve(self, graph: Graph, dry_run: bool = True) -> ResolutionResult:
        nodes = graph.all_nodes()
        by_type: Dict[NodeType, List[Node]] = {}
        for n in nodes:
            by_type.setdefault(n.type, []).append(n)

        merged: List[ResolutionPair] = []
        candidates: List[ResolutionPair] = []
        threshold = self._settings.resolution_threshold
        # Track which ids have been merged away to avoid chains within one pass.
        merged_away: Set[str] = set()

        for node_type, group in by_type.items():
            group_sorted = sorted(group, key=lambda n: n.id)
            for i in range(len(group_sorted)):
                a = group_sorted[i]
                if a.id in merged_away:
                    continue
                for j in range(i + 1, len(group_sorted)):
                    b = group_sorted[j]
                    if b.id in merged_away:
                        continue
                    score, reason = similarity(a, b)
                    if score <= 0:
                        continue
                    # canonical = the one with more edges (richer), tie -> shorter id
                    a_deg = len(graph.neighborhood(a.id).outbound) + len(
                        graph.neighborhood(a.id).inbound
                    )
                    b_deg = len(graph.neighborhood(b.id).outbound) + len(
                        graph.neighborhood(b.id).inbound
                    )
                    if (a_deg, -len(a.id)) >= (b_deg, -len(b.id)):
                        canonical, dup = a, b
                    else:
                        canonical, dup = b, a
                    pair = ResolutionPair(
                        canonicalId=canonical.id,
                        duplicateId=dup.id,
                        similarity=score,
                        reason=reason,
                    )
                    if score >= threshold:
                        merged.append(pair)
                        merged_away.add(dup.id)
                        if not dry_run:
                            self._redirect_edges(graph, dup.id, canonical.id)
                            graph.remove_node(dup.id)
                    elif score >= threshold - 0.15:
                        candidates.append(pair)

        return ResolutionResult(merged=merged, candidates=candidates)
