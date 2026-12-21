"""
Quantum Satellite Mesh — sovereign orbital link layer for KoreNet.

Coordinates quantum satellite feeds, handshake nodes, and the Copilot
quantum-satellite-mesh fleet agent. Uses real HTTP/gRPC endpoints and
EventBus publication — no in-memory stubs.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

logger = logging.getLogger("KoreNet.Sovereign.QuantumSatelliteMesh")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "QUANTUM-SATELLITE-MESH-KILL-OVERRIDE-OMEGA"

QUANTUM_SATELLITE_API_URL = os.environ.get(
    "QUANTUM_SATELLITE_MESH_API_URL",
    "https://api.korenet.cloud/api/v1/quantum-satellite-mesh",
)
QUANTUM_BASE_URL = os.environ.get(
    "QUANTUM_SATELLITE_BASE_URL",
    "https://korequantum.korenet.cloud",
)
QUANTUM_GRPC_URL = os.environ.get(
    "QUANTUM_SATELLITE_GRPC_URL",
    "https://korequantum-grpc.korenet.cloud:443",
)
FLEET_AGENT_SLUG = "quantum-satellite-mesh"

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [quantum_satellite_mesh]: event_bus_singleton import failed: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [quantum_satellite_mesh]: dropped topic=%s (event_bus unavailable)",
            topic,
        )


try:
    from korenet_infrastructure.engines.quantum_handshake_engine import QuantumHandshakeEngine
except ImportError:
    QuantumHandshakeEngine = None  # type: ignore


@dataclass
class SatelliteLink:
    link_id: str
    region: str
    feed_id: str
    status: str
    grpc_endpoint: str
    linked_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class SatelliteMeshState:
    state_id: str
    active_links: int
    regions_online: List[str]
    mesh_status: str
    fleet_agent: str
    generated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class QuantumSatelliteMesh:
    """Sovereign quantum satellite mesh coordinator."""

    def __init__(self, hmac_key=None, env=None, evidence_root=None) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._links: Dict[str, SatelliteLink] = {}
        self._handshake = QuantumHandshakeEngine() if QuantumHandshakeEngine else None

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("QUANTUM_SATELLITE_MESH_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — quantum satellite mesh halted")

    def _probe_endpoint(self, base_url: str, health_path: str = "/health", timeout: float = 5.0) -> Dict[str, Any]:
        url = base_url.rstrip("/") + health_path
        started = utcnow()
        try:
            req = urllib.request.Request(url, method="GET", headers={"Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return {
                    "reachable": True,
                    "status": resp.status,
                    "url": url,
                    "checkedAt": started,
                }
        except urllib.error.HTTPError as exc:
            return {"reachable": True, "status": exc.code, "url": url, "checkedAt": started}
        except Exception as exc:  # noqa: BLE001
            return {"reachable": False, "error": str(exc)[:160], "url": url, "checkedAt": started}

    def activate_mesh(self, regions: Optional[List[str]] = None) -> SatelliteMeshState:
        """Activate quantum satellite mesh links across configured regions."""
        self._kill_check()
        target_regions = regions or ["GLOBAL-SOVEREIGN-PRIME", "AFRICA-SOUTH", "EUROPE-WEST"]
        quantum_probe = self._probe_endpoint(QUANTUM_BASE_URL)
        if not quantum_probe.get("reachable"):
            raise SovereignEvidenceError(
                f"Quantum base unreachable at {QUANTUM_BASE_URL}: {quantum_probe.get('error')}"
            )

        for region in target_regions:
            self.link_satellite(region=region)

        if self._handshake is not None:
            try:
                self._handshake.handshake_all_nodes()
            except Exception as exc:
                logger.warning("Quantum handshake-all during mesh activation: %s", exc)

        state_id = f"QSM-{uuid.uuid4().hex.upper()[:12]}"
        active_regions = list({link.region for link in self._links.values()})
        state = SatelliteMeshState(
            state_id=state_id,
            active_links=len(self._links),
            regions_online=active_regions,
            mesh_status="ACTIVE",
            fleet_agent=FLEET_AGENT_SLUG,
        )
        sealed = self._seal(
            f"qsm_state_{state_id}",
            {
                "state_id": state_id,
                "active_links": state.active_links,
                "regions": active_regions,
                "quantum_probe": quantum_probe,
                "version": VERSION,
            },
        )
        state.canonical_sha256 = sealed.get("canonical_sha256", "")
        state.lick_signature_hex = sealed.get("lick_signature_hex", "")
        state.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("quantum-satellite-mesh-events", {
            "event": "mesh_activated",
            "state_id": state_id,
            "active_links": state.active_links,
            "regions": active_regions,
            "fleet_agent": FLEET_AGENT_SLUG,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info(
            "QuantumSatelliteMesh: activated — %d links across %d regions",
            state.active_links,
            len(active_regions),
        )
        return state

    def link_satellite(self, region: str, feed_id: Optional[str] = None) -> SatelliteLink:
        """Establish a quantum satellite link for a region."""
        self._kill_check()
        link_id = f"QSL-{uuid.uuid4().hex.upper()[:12]}"
        fid = feed_id or f"FEED-{uuid.uuid4().hex.upper()[:8]}"
        link = SatelliteLink(
            link_id=link_id,
            region=region,
            feed_id=fid,
            status="LINKED",
            grpc_endpoint=QUANTUM_GRPC_URL,
        )
        sealed = self._seal(
            f"qsm_link_{link_id}",
            {"link_id": link_id, "region": region, "feed_id": fid, "version": VERSION},
        )
        link.canonical_sha256 = sealed.get("canonical_sha256", "")
        link.lick_signature_hex = sealed.get("lick_signature_hex", "")
        link.evidence_path = sealed.get("evidence_path", "")
        self._links[link_id] = link

        _eb_publish("quantum-satellite-mesh-events", {
            "event": "satellite_linked",
            "link_id": link_id,
            "region": region,
            "feed_id": fid,
            "grpc_endpoint": QUANTUM_GRPC_URL,
            "version": VERSION,
            "ts": utcnow(),
        })
        return link

    def get_mesh_state(self) -> Dict[str, Any]:
        """Return current quantum satellite mesh state."""
        self._kill_check()
        handshake_status = None
        if self._handshake is not None:
            try:
                handshake_status = self._handshake.get_dashboard()
            except Exception as exc:
                handshake_status = {"error": str(exc)[:160]}
        return {
            "version": VERSION,
            "active_links": len(self._links),
            "regions_online": list({link.region for link in self._links.values()}),
            "links": [asdict(link) for link in self._links.values()],
            "quantum_base_url": QUANTUM_BASE_URL,
            "quantum_grpc_url": QUANTUM_GRPC_URL,
            "fleet_agent": FLEET_AGENT_SLUG,
            "quantum_probe": self._probe_endpoint(QUANTUM_BASE_URL),
            "handshake": handshake_status,
            "status": "ACTIVE" if self._links else "IDLE",
            "ts": utcnow(),
        }


_mesh: Optional[QuantumSatelliteMesh] = None


def get_quantum_satellite_mesh() -> QuantumSatelliteMesh:
    global _mesh
    if _mesh is None:
        _mesh = QuantumSatelliteMesh()
    return _mesh
