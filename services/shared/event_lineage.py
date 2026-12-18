"""Event lineage / provenance tracking for KoreNet (Genesis Block 07, E020).

An append-only provenance graph: every node is a KoreID-anchored record and every
edge is a signed transform (source -> target with a transform label). The graph
lets any consumer trace a record's full ancestry back to the GENESIS-07 root
("where did this value/data come from"), grouped by ``correlationId``.

Doctrine: NO_CHAIN_LINK_NO_VALID_STATE -- a node with an unknown parent is rejected;
NO_SILENT_FAILURES -- lineage gaps raise rather than being ignored.

Pure standard library, deterministic, offline-testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "LineageError",
    "LineageNode",
    "LineageEdge",
    "LineageGraph",
]

_NODE_TYPE = "PROV"
_DOMAIN = "LINEAGE"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LineageError(Exception):
    """Raised on any provenance-graph rule violation. Fail-closed."""


@dataclass(frozen=True)
class LineageNode:
    """A provenance node: a KoreID-anchored record produced at a point in time."""

    id: str
    kind: str
    correlation_id: str
    at: datetime
    attributes: Mapping[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "correlation_id": self.correlation_id,
            "at": self.at.isoformat(),
            "attributes": dict(self.attributes),
        }


@dataclass(frozen=True)
class LineageEdge:
    """A directed provenance edge: ``source`` was transformed into ``target``."""

    source: str
    target: str
    transform: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "target": self.target,
            "transform": self.transform,
        }


class LineageGraph:
    """A KoreID-anchored provenance DAG with trace-to-genesis resolution."""

    def __init__(
        self,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._nodes: Dict[str, LineageNode] = {}
        self._edges: List[LineageEdge] = []
        # target -> list of source ids (reverse adjacency for ancestry walks)
        self._parents: Dict[str, List[str]] = {}

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def record(
        self,
        kind: str,
        correlation_id: str,
        *,
        sources: Sequence[str] = (),
        transform: str = "origin",
        attributes: Optional[Mapping[str, Any]] = None,
    ) -> LineageNode:
        """Record a new provenance node derived from zero or more ``sources``.

        A node with no sources is an origin (its lineage roots at GENESIS-07). A
        node with sources adds an edge from each known source; an unknown source
        id is rejected (NO_CHAIN_LINK_NO_VALID_STATE).
        """
        if not kind:
            raise LineageError("kind is required")
        if not correlation_id:
            raise LineageError("correlation_id is required")
        for s in sources:
            if s not in self._nodes:
                raise LineageError(f"unknown lineage source: {s}")

        when = self._clock().astimezone(timezone.utc)
        parent = sources[0] if sources else koreid.GENESIS_ROOT
        payload = {
            "kind": kind,
            "correlation_id": correlation_id,
            "sources": list(sources),
            "transform": transform,
            "attributes": dict(attributes or {}),
        }
        kid = koreid.mint(_NODE_TYPE, _DOMAIN, payload, parent=parent, when=when)
        node = LineageNode(
            id=kid,
            kind=kind,
            correlation_id=correlation_id,
            at=when,
            attributes=dict(attributes or {}),
        )
        self._nodes[kid] = node
        self._parents[kid] = list(sources)
        for s in sources:
            self._edges.append(LineageEdge(source=s, target=kid, transform=transform))
        self._emit("lineage.recorded", node.as_dict())
        return node

    def node(self, node_id: str) -> LineageNode:
        if node_id not in self._nodes:
            raise LineageError(f"unknown node: {node_id}")
        return self._nodes[node_id]

    def ancestry(self, node_id: str) -> List[str]:
        """All ancestor node ids of ``node_id`` (transitive), deterministic order."""
        self.node(node_id)
        seen: Set[str] = set()
        order: List[str] = []
        stack = list(self._parents.get(node_id, []))
        while stack:
            cur = stack.pop(0)
            if cur in seen:
                continue
            seen.add(cur)
            order.append(cur)
            stack.extend(self._parents.get(cur, []))
        return order

    def traces_to_genesis(self, node_id: str) -> bool:
        """True iff every root ancestor is an origin node (roots at GENESIS-07)."""
        self.node(node_id)
        frontier = [node_id]
        seen: Set[str] = set()
        while frontier:
            cur = frontier.pop()
            if cur in seen:
                continue
            seen.add(cur)
            parents = self._parents.get(cur, [])
            frontier.extend(parents)
        # If we walked the whole reachable set without hitting an unknown id,
        # the lineage is complete back to origin/GENESIS-07.
        return all(p in self._nodes for c in seen for p in self._parents.get(c, []))

    def by_correlation(self, correlation_id: str) -> List[Dict[str, Any]]:
        return [
            n.as_dict()
            for n in self._nodes.values()
            if n.correlation_id == correlation_id
        ]

    def edges(self) -> List[Dict[str, Any]]:
        return [e.as_dict() for e in self._edges]
