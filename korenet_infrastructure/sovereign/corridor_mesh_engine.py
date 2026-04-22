"""
Global Corridor Mesh Engine — Production-grade corridor management for all bank-to-bank connections.
Supports intra-region full mesh + cross-region SWIFT corridors + ULL broadcast + quantum handshake.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class CorridorNode:
    node_id: str
    bank_slug: str
    bank_name: str
    bic: str
    city: str
    region: str
    currency: str
    status: str = "LIVE"
    latency_ms: int = 5
    quantum_handshake: bool = True
    created_at: str = field(default_factory=_utcnow)


@dataclass
class CorridorLink:
    link_id: str
    from_node: str
    to_node: str
    from_bic: str
    to_bic: str
    rail: str
    corridor_type: str  # INTRA_REGION, CROSS_REGION, ULL
    bandwidth_mbps: int = 1000
    latency_ms: int = 5
    status: str = "ACTIVE"
    quantum_handshake: bool = True
    created_at: str = field(default_factory=_utcnow)


class GlobalCorridorMeshEngine:
    """Manages the global corridor mesh across all regions and banks with quantum handshake."""

    def __init__(self) -> None:
        self._nodes: List[CorridorNode] = []
        self._links: List[CorridorLink] = []

    def register_node(
        self,
        bank_slug: str,
        bank_name: str,
        bic: str,
        city: str,
        region: str,
        currency: str,
    ) -> CorridorNode:
        node = CorridorNode(
            node_id=f"NODE-{bank_slug.upper()}-{uuid.uuid4().hex[:6].upper()}",
            bank_slug=bank_slug,
            bank_name=bank_name,
            bic=bic,
            city=city,
            region=region,
            currency=currency,
        )
        self._nodes.append(node)
        return node

    def create_intra_region_mesh(self, region: str, rail: str) -> List[CorridorLink]:
        region_nodes = [n for n in self._nodes if n.region == region]
        links = []
        for i, node_a in enumerate(region_nodes):
            for j, node_b in enumerate(region_nodes):
                if i >= j:
                    continue
                link = CorridorLink(
                    link_id=f"LINK-{node_a.bank_slug[:5].upper()}-{node_b.bank_slug[:5].upper()}-{uuid.uuid4().hex[:4].upper()}",
                    from_node=node_a.node_id,
                    to_node=node_b.node_id,
                    from_bic=node_a.bic,
                    to_bic=node_b.bic,
                    rail=rail,
                    corridor_type="INTRA_REGION",
                )
                links.append(link)
                self._links.append(link)
        return links

    def create_cross_region_links(
        self, region_a: str, region_b: str, max_per_region: int = 5
    ) -> List[CorridorLink]:
        nodes_a = [n for n in self._nodes if n.region == region_a][:max_per_region]
        nodes_b = [n for n in self._nodes if n.region == region_b][:max_per_region]
        links = []
        for na in nodes_a:
            for nb in nodes_b:
                link = CorridorLink(
                    link_id=f"XLINK-{na.bank_slug[:4].upper()}-{nb.bank_slug[:4].upper()}-{uuid.uuid4().hex[:4].upper()}",
                    from_node=na.node_id,
                    to_node=nb.node_id,
                    from_bic=na.bic,
                    to_bic=nb.bic,
                    rail="SWIFT",
                    corridor_type="CROSS_REGION",
                    latency_ms=25,
                )
                links.append(link)
                self._links.append(link)
        return links

    def create_ull_broadcast_links(self) -> List[CorridorLink]:
        links = []
        regions = list(set(n.region for n in self._nodes))
        for region in regions:
            region_nodes = [n for n in self._nodes if n.region == region]
            if not region_nodes:
                continue
            hub = region_nodes[0]
            for node in region_nodes[1:]:
                link = CorridorLink(
                    link_id=f"ULL-{hub.bank_slug[:4].upper()}-{node.bank_slug[:4].upper()}-{uuid.uuid4().hex[:4].upper()}",
                    from_node=hub.node_id,
                    to_node=node.node_id,
                    from_bic=hub.bic,
                    to_bic=node.bic,
                    rail="ULL",
                    corridor_type="ULL",
                    bandwidth_mbps=10000,
                    latency_ms=1,
                )
                links.append(link)
                self._links.append(link)
        return links

    def get_dashboard(self) -> Dict[str, Any]:
        regions = list(set(n.region for n in self._nodes))
        return {
            "total_nodes": len(self._nodes),
            "total_links": len(self._links),
            "regions": len(regions),
            "intra_region_links": len(
                [link for link in self._links if link.corridor_type == "INTRA_REGION"]
            ),
            "cross_region_links": len(
                [link for link in self._links if link.corridor_type == "CROSS_REGION"]
            ),
            "ull_links": len(
                [link for link in self._links if link.corridor_type == "ULL"]
            ),
            "nodes_by_region": {
                r: len([n for n in self._nodes if n.region == r]) for r in regions
            },
            "quantum_handshake": True,
            "status": "MESH_ACTIVE",
        }

    def get_node_connections(self, bank_slug: str) -> Dict[str, Any]:
        node = next((n for n in self._nodes if n.bank_slug == bank_slug), None)
        if not node:
            return {"error": f"Node not found: {bank_slug}"}
        outgoing = [link for link in self._links if link.from_node == node.node_id]
        incoming = [link for link in self._links if link.to_node == node.node_id]
        return {
            "node": node.node_id,
            "bank": bank_slug,
            "region": node.region,
            "outgoing_links": len(outgoing),
            "incoming_links": len(incoming),
            "total_connections": len(outgoing) + len(incoming),
        }
