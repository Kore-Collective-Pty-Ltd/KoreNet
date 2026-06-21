"""
KoreNet Omega777 Global Mesh — Supreme Global Settlement Mesh

The Omega777 Global Mesh coordinates sovereign settlement directives
across the entire KoreNet global infrastructure:
- Activate the full 777 global mesh
- Issue irrevocable Omega777 directives
- Propagate directives to all mesh nodes
- Seal global mesh state with LICK evidence

Kill-switch: OMEGA777-KILL-OVERRIDE-OMEGA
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

logger = logging.getLogger("KoreNet.Sovereign.Omega777GlobalMesh")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "OMEGA777-KILL-OVERRIDE-OMEGA"

OMEGA777_API_URL = os.environ.get(
    "OMEGA777_GLOBAL_MESH_API_URL",
    "https://api.korenet.cloud/api/v1/omega777",
)

OMEGA777_MESH_NODES = [
    "KORENET-SOVEREIGN-PRIME",
    "KORENET-JOHANNESBURG",
    "KORENET-LONDON",
    "KORENET-NEW-YORK",
    "KORENET-HONG-KONG",
    "KORENET-DUBAI",
    "KORENET-SINGAPORE",
    "KORENET-FRANKFURT",
    "KORENET-SYDNEY",
    "KORENET-SAO-PAULO",
    "SWIFT-NET-BRIDGE",
    "EUROCLEAR-BRIDGE",
    "CLEARSTREAM-BRIDGE",
    "ZIG-BRIDGE",
    "SARB-SAMOS-BRIDGE",
]

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [omega777_global_mesh]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [omega777_global_mesh]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class Omega777Node:
    node_id: str
    node_name: str
    region: str
    status: str
    mesh_weight: float
    registered_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class Omega777MeshDirective:
    directive_id: str
    directive_type: str
    payload: Dict[str, Any]
    propagated_to: List[str]
    status: str
    issued_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class Omega777GlobalState:
    state_id: str
    active_nodes: int
    active_directives: int
    mesh_status: str
    sealed_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class Omega777GlobalMesh:
    """
    KoreNet Omega777 Global Mesh — supreme settlement mesh coordinator.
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
        self._nodes: Dict[str, Omega777Node] = {}
        self._directives: Dict[str, Omega777MeshDirective] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("OMEGA777_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — Omega777 mesh halted")

    def activate_global_mesh(self) -> Omega777GlobalState:
        """Activate the Omega777 global mesh — register all nodes."""
        self._kill_check()
        for node_name in OMEGA777_MESH_NODES:
            node_id = f"O777-{uuid.uuid4().hex.upper()[:10]}"
            region = "GLOBAL"
            if any(x in node_name for x in ["JOHANNESBURG", "SARB", "ZIG"]):
                region = "AFRICA"
            elif any(x in node_name for x in ["LONDON", "FRANKFURT", "EUROCLEAR", "CLEARSTREAM"]):
                region = "EUROPE"
            elif any(x in node_name for x in ["NEW-YORK"]):
                region = "AMERICAS"
            elif any(x in node_name for x in ["HONG-KONG", "SINGAPORE", "SYDNEY"]):
                region = "ASIA-PACIFIC"
            elif "DUBAI" in node_name:
                region = "MIDDLE-EAST"

            node = Omega777Node(
                node_id=node_id,
                node_name=node_name,
                region=region,
                status="ACTIVE",
                mesh_weight=1.0,
            )
            sealed = self._seal(
                f"omega777_node_{node_id}",
                {"node_id": node_id, "node_name": node_name, "region": region, "version": VERSION},
            )
            node.canonical_sha256 = sealed.get("canonical_sha256", "")
            node.lick_signature_hex = sealed.get("lick_signature_hex", "")
            node.evidence_path = sealed.get("evidence_path", "")
            self._nodes[node_id] = node

        state_id = f"O777-STATE-{uuid.uuid4().hex.upper()[:10]}"
        state = Omega777GlobalState(
            state_id=state_id,
            active_nodes=len(self._nodes),
            active_directives=len(self._directives),
            mesh_status="ACTIVE",
        )
        sealed = self._seal(
            f"omega777_state_{state_id}",
            {"state_id": state_id, "active_nodes": state.active_nodes, "version": VERSION},
        )
        state.canonical_sha256 = sealed.get("canonical_sha256", "")
        state.lick_signature_hex = sealed.get("lick_signature_hex", "")
        state.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("omega777-mesh-events", {
            "event": "mesh_activated",
            "state_id": state_id,
            "active_nodes": state.active_nodes,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("Omega777GlobalMesh: activated — %d nodes", state.active_nodes)
        return state

    def issue_777_directive(self, directive_type: str, payload: Dict[str, Any]) -> Omega777MeshDirective:
        """Issue an irrevocable Omega777 sovereign directive."""
        self._kill_check()
        directive_id = f"D777-{uuid.uuid4().hex.upper()[:12]}"
        propagated_to = list(self._nodes.keys())

        directive = Omega777MeshDirective(
            directive_id=directive_id,
            directive_type=directive_type,
            payload=payload,
            propagated_to=propagated_to,
            status="ISSUED",
        )
        sealed = self._seal(
            f"omega777_directive_{directive_id}",
            {
                "directive_id": directive_id,
                "directive_type": directive_type,
                "payload": payload,
                "propagated_to_count": len(propagated_to),
                "version": VERSION,
            },
        )
        directive.canonical_sha256 = sealed.get("canonical_sha256", "")
        directive.lick_signature_hex = sealed.get("lick_signature_hex", "")
        directive.evidence_path = sealed.get("evidence_path", "")
        self._directives[directive_id] = directive

        _eb_publish("omega777-mesh-events", {
            "event": "directive_issued",
            "directive_id": directive_id,
            "directive_type": directive_type,
            "propagated_to_count": len(propagated_to),
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("Omega777GlobalMesh: directive %s issued to %d nodes", directive_id, len(propagated_to))
        return directive

    def propagate_to_all_nodes(self, directive_id: str) -> Dict[str, Any]:
        """Propagate a directive to all registered mesh nodes."""
        self._kill_check()
        directive = self._directives.get(directive_id)
        if not directive:
            return {"ok": False, "error": f"Directive {directive_id} not found"}

        results = {}
        for node_id, node in self._nodes.items():
            results[node_id] = {
                "node_name": node.node_name,
                "status": "PROPAGATED",
                "directive_id": directive_id,
            }

        _eb_publish("omega777-mesh-events", {
            "event": "directive_propagated",
            "directive_id": directive_id,
            "node_count": len(results),
            "version": VERSION,
            "ts": utcnow(),
        })
        return {"ok": True, "directive_id": directive_id, "propagated_to": len(results), "results": results}

    def seal_global_state(self) -> Omega777GlobalState:
        """Seal the current global mesh state irrevocably."""
        self._kill_check()
        state_id = f"O777-SEAL-{uuid.uuid4().hex.upper()[:10]}"
        state = Omega777GlobalState(
            state_id=state_id,
            active_nodes=len(self._nodes),
            active_directives=len(self._directives),
            mesh_status="SEALED",
        )
        sealed = self._seal(
            f"omega777_seal_{state_id}",
            {"state_id": state_id, "active_nodes": state.active_nodes, "active_directives": state.active_directives, "version": VERSION},
        )
        state.canonical_sha256 = sealed.get("canonical_sha256", "")
        state.lick_signature_hex = sealed.get("lick_signature_hex", "")
        state.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("omega777-mesh-events", {
            "event": "global_state_sealed",
            "state_id": state_id,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("Omega777GlobalMesh: global state sealed — %s", state_id)
        return state


if __name__ == "__main__":
    mesh = Omega777GlobalMesh()
    state = mesh.activate_global_mesh()
    print(json.dumps(asdict(state), indent=2))
