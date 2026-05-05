"""
KoreNet Global Infinity Mesh — Sovereign Infinite Connectivity Layer

The Global Infinity Mesh provides infinite-scale sovereign connectivity
across all KoreNet infrastructure:
- Register infinity nodes across all global regions
- Propagate infinity activation signals
- Maintain mesh state with full LICK evidence sealing
- Integrate with Omega777 and Satellite meshes

Kill-switch: GLOBAL-INFINITY-MESH-KILL-OVERRIDE-OMEGA
VERSION: 7.7.7
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

logger = logging.getLogger("KoreNet.Sovereign.GlobalInfinityMesh")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "GLOBAL-INFINITY-MESH-KILL-OVERRIDE-OMEGA"

GLOBAL_INFINITY_MESH_API_URL = os.environ.get(
    "GLOBAL_INFINITY_MESH_API_URL",
    "https://api.korenet.cloud/api/v1/infinity-mesh",
)

INFINITY_MESH_REGIONS = [
    "AFRICA-SOUTH",
    "AFRICA-EAST",
    "AFRICA-WEST",
    "AFRICA-NORTH",
    "EUROPE-WEST",
    "EUROPE-EAST",
    "AMERICAS-NORTH",
    "AMERICAS-SOUTH",
    "ASIA-EAST",
    "ASIA-SOUTH",
    "MIDDLE-EAST",
    "OCEANIA",
    "GLOBAL-SOVEREIGN-PRIME",
]

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [global_infinity_mesh]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [global_infinity_mesh]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class InfinityMeshNode:
    node_id: str
    region: str
    node_type: str
    signal_strength: float
    status: str
    registered_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class InfinityMeshState:
    state_id: str
    total_nodes: int
    active_regions: List[str]
    signal_propagated: bool
    mesh_status: str
    generated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class InfinitySignalRecord:
    signal_id: str
    propagated_to: int
    signal_type: str
    status: str
    emitted_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class GlobalInfinityMesh:
    """
    KoreNet Global Infinity Mesh — sovereign infinite connectivity manager.
    """

    def __init__(self, hmac_key=None, env=None, evidence_root=None) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._nodes: Dict[str, InfinityMeshNode] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("GLOBAL_INFINITY_MESH_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — global infinity mesh halted")

    def activate_mesh(self) -> InfinityMeshState:
        """Activate the global infinity mesh across all regions."""
        self._kill_check()
        for region in INFINITY_MESH_REGIONS:
            self.register_infinity_node(region=region, node_type="SOVEREIGN_INFINITY")

        state_id = f"GIM-{uuid.uuid4().hex.upper()[:12]}"
        active_regions = list({n.region for n in self._nodes.values()})
        state = InfinityMeshState(
            state_id=state_id,
            total_nodes=len(self._nodes),
            active_regions=active_regions,
            signal_propagated=False,
            mesh_status="ACTIVE",
        )
        sealed = self._seal(
            f"gim_state_{state_id}",
            {"state_id": state_id, "total_nodes": state.total_nodes, "active_regions": active_regions, "version": VERSION},
        )
        state.canonical_sha256 = sealed.get("canonical_sha256", "")
        state.lick_signature_hex = sealed.get("lick_signature_hex", "")
        state.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("global-infinity-mesh-events", {
            "event": "mesh_activated",
            "state_id": state_id,
            "total_nodes": state.total_nodes,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("GlobalInfinityMesh: activated — %d nodes across %d regions", state.total_nodes, len(active_regions))
        return state

    def register_infinity_node(self, region: str, node_type: str = "STANDARD") -> InfinityMeshNode:
        """Register a new infinity mesh node."""
        self._kill_check()
        node_id = f"INF-{uuid.uuid4().hex.upper()[:12]}"
        node = InfinityMeshNode(
            node_id=node_id,
            region=region,
            node_type=node_type,
            signal_strength=1.0,
            status="ACTIVE",
        )
        sealed = self._seal(
            f"gim_node_{node_id}",
            {"node_id": node_id, "region": region, "node_type": node_type, "version": VERSION},
        )
        node.canonical_sha256 = sealed.get("canonical_sha256", "")
        node.lick_signature_hex = sealed.get("lick_signature_hex", "")
        node.evidence_path = sealed.get("evidence_path", "")
        self._nodes[node_id] = node

        _eb_publish("global-infinity-mesh-events", {
            "event": "node_registered",
            "node_id": node_id,
            "region": region,
            "node_type": node_type,
            "version": VERSION,
            "ts": utcnow(),
        })
        return node

    def propagate_infinity_signal(self, signal_type: str = "ACTIVATION") -> InfinitySignalRecord:
        """Propagate an infinity signal to all registered mesh nodes."""
        self._kill_check()
        signal_id = f"SIG-{uuid.uuid4().hex.upper()[:12]}"
        record = InfinitySignalRecord(
            signal_id=signal_id,
            propagated_to=len(self._nodes),
            signal_type=signal_type,
            status="PROPAGATED",
        )
        sealed = self._seal(
            f"gim_signal_{signal_id}",
            {
                "signal_id": signal_id,
                "signal_type": signal_type,
                "propagated_to": record.propagated_to,
                "version": VERSION,
            },
        )
        record.canonical_sha256 = sealed.get("canonical_sha256", "")
        record.lick_signature_hex = sealed.get("lick_signature_hex", "")
        record.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("global-infinity-mesh-events", {
            "event": "signal_propagated",
            "signal_id": signal_id,
            "signal_type": signal_type,
            "propagated_to": record.propagated_to,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("GlobalInfinityMesh: signal %s propagated to %d nodes", signal_id, record.propagated_to)
        return record

    def get_mesh_state(self) -> Dict[str, Any]:
        """Return current mesh state."""
        self._kill_check()
        return {
            "version": VERSION,
            "total_nodes": len(self._nodes),
            "active_regions": list({n.region for n in self._nodes.values()}),
            "nodes": [asdict(n) for n in self._nodes.values()],
            "status": "ACTIVE" if self._nodes else "IDLE",
            "ts": utcnow(),
        }


if __name__ == "__main__":
    mesh = GlobalInfinityMesh()
    state = mesh.activate_mesh()
    print(json.dumps(asdict(state), indent=2))
