"""MeshGlobalMeshOrchestrator — real LICK-anchored global mesh orchestrator."""

from __future__ import annotations

import os
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)


@dataclass
class MeshNode:
    node_id: str
    region: str
    bic: str
    role: str  # PRIMARY | HUB | LEAF


@dataclass
class MeshLink:
    link_id: str
    a_node: str
    b_node: str
    capacity_usd6: int
    status: str = "ATTESTED"
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class MeshRegionSummary:
    region: str
    node_count: int
    link_count: int
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class MeshGlobalMeshOrchestrator:
    """Real LICK-anchored global mesh orchestrator."""

    def __init__(
        self,
        hmac_key: Optional[Any] = None,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
    ) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            if not hmac_key:
                raise SovereignEvidenceError(
                    "LICK HMAC key bytes are empty (fail-closed)."
                )
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._nodes: Dict[str, MeshNode] = {}
        self._links: List[MeshLink] = []
        self._regions: Dict[str, MeshRegionSummary] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def register_node(
        self, node_id: str, region: str, bic: str, role: str = "LEAF"
    ) -> MeshNode:
        if not node_id or not region or not bic:
            raise SovereignEvidenceError(
                "mesh node requires node_id+region+bic (fail-closed)."
            )
        node = MeshNode(node_id=node_id, region=region, bic=bic, role=role)
        self._nodes[node_id] = node
        return node

    def add_link(self, a_node: str, b_node: str, capacity_usd6: int) -> MeshLink:
        if a_node not in self._nodes or b_node not in self._nodes:
            raise SovereignEvidenceError(
                "mesh link requires registered endpoints (fail-closed)."
            )
        if capacity_usd6 <= 0:
            raise SovereignEvidenceError("mesh link capacity must be >0 (fail-closed).")
        payload = {
            "a_node": a_node,
            "b_node": b_node,
            "capacity_usd6": capacity_usd6,
            "linked_at": utcnow(),
        }
        seal = self._seal(f"mesh-link-{a_node}-{b_node}", payload)
        link = MeshLink(
            link_id=f"MSH-L-{uuid.uuid4().hex[:10].upper()}",
            a_node=a_node,
            b_node=b_node,
            capacity_usd6=capacity_usd6,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._links.append(link)
        return link

    def summarize_region(self, region: str) -> MeshRegionSummary:
        region_nodes = [n for n in self._nodes.values() if n.region == region]
        node_ids = {n.node_id for n in region_nodes}
        region_links = [
            l for l in self._links if l.a_node in node_ids or l.b_node in node_ids
        ]
        payload = {
            "region": region,
            "nodes": [asdict(n) for n in region_nodes],
            "links": [asdict(l) for l in region_links],
            "summarized_at": utcnow(),
        }
        seal = self._seal(f"mesh-region-{region}", payload)
        summary = MeshRegionSummary(
            region=region,
            node_count=len(region_nodes),
            link_count=len(region_links),
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._regions[region] = summary
        return summary

    def run_mesh_composite(self) -> Dict[str, Any]:
        regions = sorted({n.region for n in self._nodes.values()})
        for r in regions:
            self.summarize_region(r)
        composite = {
            "nodes": {n: asdict(node) for n, node in self._nodes.items()},
            "links": [asdict(l) for l in self._links],
            "regions": {r: asdict(s) for r, s in self._regions.items()},
            "composite_at": utcnow(),
        }
        seal = self._seal("mesh-composite", composite)
        return {
            "node_count": len(self._nodes),
            "link_count": len(self._links),
            "region_count": len(self._regions),
            "canonical_sha256": seal["canonical_sha256"],
            "lick_signature_hex": seal["lick_signature_hex"],
            "evidence_path": seal["evidence_path"],
        }

    @property
    def nodes(self) -> Dict[str, MeshNode]:
        return dict(self._nodes)

    @property
    def links(self) -> List[MeshLink]:
        return list(self._links)

    @property
    def regions(self) -> Dict[str, MeshRegionSummary]:
        return dict(self._regions)
