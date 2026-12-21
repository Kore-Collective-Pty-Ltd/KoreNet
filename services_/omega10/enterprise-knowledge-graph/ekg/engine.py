"""Engine orchestration for the Enterprise Knowledge Graph.

Owns the in-memory Graph + EntityResolver, wraps every query result in a
LICK-signed SignedResult envelope, emits authoritative events, and coordinates
ingest/projection + persistence. All operations are read-only w.r.t. KoreNet
domain state.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Set

from .config import Settings
from .events import EventPublisher
from .graph import Graph
from .ingest import UpstreamProjector, apply_snapshot
from .models import (
    EdgeType,
    GraphSnapshot,
    NodeType,
    SignedResult,
)
from .persistence import Repository
from .resolution import EntityResolver
from .security import LickSigner, SecurityError


class GraphEngine:
    def __init__(
        self,
        settings: Settings,
        events: EventPublisher,
        repository: Repository,
        projector: UpstreamProjector,
        signer: LickSigner,
    ) -> None:
        self._settings = settings
        self._events = events
        self._repo = repository
        self._projector = projector
        self._signer = signer
        self._graph = Graph(settings)
        self._resolver = EntityResolver(settings)

    @property
    def graph(self) -> Graph:
        return self._graph

    async def load(self) -> int:
        return await self._repo.load_into(self._graph)

    # ---- signing envelope -------------------------------------------------
    def _sign(
        self, kind: str, correlation_id: str, result: Dict[str, Any]
    ) -> SignedResult:
        envelope = SignedResult(correlationId=correlation_id, kind=kind, result=result)
        signable = envelope.model_dump(
            by_alias=True, exclude={"lick_signature", "generated_at"}
        )
        try:
            envelope.lick_signature = self._signer.sign(signable).to_dict()
        except SecurityError:
            if self._settings.lick_key or self._settings.lick_allow_dev_key:
                raise
            envelope.lick_signature = {
                "algorithm": "HMAC-SHA256",
                "signature": "",
                "keyId": "unprovisioned",
                "warning": "LICK key not provisioned; output is UNSIGNED",
            }
        return envelope

    # ---- ingest -----------------------------------------------------------
    async def ingest_snapshot(
        self, snapshot: GraphSnapshot, correlation_id: str, persist: bool = True
    ) -> SignedResult:
        summary = apply_snapshot(self._graph, snapshot)
        if persist:
            await self._repo.save_graph(self._graph, correlation_id)
        self._events.emit(
            "ekg.graph.ingested",
            correlation_id,
            {
                **summary,
                "nodeCount": self._graph.node_count,
                "edgeCount": self._graph.edge_count,
            },
            severity="LOW",
        )
        return self._sign(
            "ingest",
            correlation_id,
            {**summary, **self._graph.stats().model_dump(by_alias=True)},
        )

    async def project_upstream(
        self, correlation_id: str, persist: bool = True
    ) -> SignedResult:
        snapshot = await self._projector.build_snapshot(correlation_id)
        return await self.ingest_snapshot(snapshot, correlation_id, persist=persist)

    # ---- queries ----------------------------------------------------------
    def get_node(self, node_id: str, correlation_id: str) -> SignedResult:
        node = self._graph.get_node(node_id)
        return self._sign(
            "node",
            correlation_id,
            {
                "node": node.model_dump(by_alias=True) if node else None,
                "found": node is not None,
            },
        )

    def neighborhood(self, node_id: str, correlation_id: str) -> SignedResult:
        nb = self._graph.neighborhood(node_id)
        return self._sign(
            "neighborhood",
            correlation_id,
            {
                "neighborhood": nb.model_dump(by_alias=True) if nb else None,
                "found": nb is not None,
            },
        )

    def traverse(
        self,
        start_id: str,
        depth: int,
        correlation_id: str,
        edge_types: Optional[Set[EdgeType]] = None,
        directed: bool = True,
    ) -> SignedResult:
        sub = self._graph.traverse(start_id, depth, edge_types, directed)
        return self._sign("traverse", correlation_id, sub.model_dump(by_alias=True))

    def shortest_path(
        self, source_id: str, target_id: str, correlation_id: str, directed: bool = True
    ) -> SignedResult:
        path = self._graph.shortest_path(source_id, target_id, directed)
        return self._sign(
            "shortestPath", correlation_id, path.model_dump(by_alias=True)
        )

    def subgraph(self, node_types: Set[NodeType], correlation_id: str) -> SignedResult:
        sub = self._graph.subgraph_by_type(node_types)
        return self._sign("subgraph", correlation_id, sub.model_dump(by_alias=True))

    def search(
        self,
        query: str,
        correlation_id: str,
        node_types: Optional[Set[NodeType]] = None,
        limit: int = 20,
    ) -> SignedResult:
        res = self._graph.search(query, node_types, limit)
        return self._sign("search", correlation_id, res.model_dump(by_alias=True))

    def stats(self, correlation_id: str) -> SignedResult:
        return self._sign(
            "stats", correlation_id, self._graph.stats().model_dump(by_alias=True)
        )

    async def resolve(
        self, correlation_id: str, dry_run: bool = True, persist: bool = False
    ) -> SignedResult:
        res = self._resolver.resolve(self._graph, dry_run=dry_run)
        if not dry_run and persist:
            await self._repo.save_graph(self._graph, correlation_id)
        self._events.emit(
            "ekg.entity.resolution",
            correlation_id,
            {
                "merged": len(res.merged),
                "candidates": len(res.candidates),
                "dryRun": dry_run,
            },
            severity="MEDIUM" if res.merged and not dry_run else "LOW",
        )
        return self._sign("resolution", correlation_id, res.model_dump(by_alias=True))
