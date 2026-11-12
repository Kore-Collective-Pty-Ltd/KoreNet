"""
KoreNet Satellite Network — Sovereign Orbital Mesh

Manages the KoreNet global satellite communications infrastructure:
- Satellite node registration and orbital tracking
- Cross-link establishment between nodes
- Activation broadcasting across the orbital mesh
- Sovereign topology reporting

Kill-switch: SATELLITE-KILL-OVERRIDE-OMEGA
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

logger = logging.getLogger("KoreNet.Sovereign.SatelliteNetwork")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "SATELLITE-KILL-OVERRIDE-OMEGA"

SATELLITE_API_URL = os.environ.get(
    "SATELLITE_NETWORK_API_URL",
    "https://api.korenet.cloud/api/v1/satellite",
)

ORBITAL_REGIONS = [
    "LEO-AFRICA",
    "LEO-EUROPE",
    "LEO-AMERICAS",
    "LEO-ASIA-PACIFIC",
    "MEO-GLOBAL-1",
    "MEO-GLOBAL-2",
    "GEO-ATLANTIC",
    "GEO-INDIAN-OCEAN",
]

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [satellite_network]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [satellite_network]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class SatelliteNode:
    node_id: str
    region: str
    orbit: str
    frequency_mhz: float
    status: str
    registered_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class SatelliteLink:
    link_id: str
    node_a: str
    node_b: str
    latency_ms: float
    bandwidth_mbps: float
    established_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class SatelliteRegionSummary:
    summary_id: str
    region: str
    node_count: int
    active_links: int
    status: str
    generated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class SatelliteActivationReport:
    report_id: str
    nodes_registered: int
    links_established: int
    regions_covered: List[str]
    activation_status: str
    activated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class SatelliteNetwork:
    """
    KoreNet sovereign satellite orbital mesh network manager.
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
        self._nodes: Dict[str, SatelliteNode] = {}
        self._links: Dict[str, SatelliteLink] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("SATELLITE_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — satellite network halted")

    def register_node(
        self,
        region: str,
        orbit: str,
        frequency_mhz: float = 26500.0,
    ) -> SatelliteNode:
        """Register a new satellite node in the mesh."""
        self._kill_check()
        node_id = f"SAT-{uuid.uuid4().hex.upper()[:12]}"
        node = SatelliteNode(
            node_id=node_id,
            region=region,
            orbit=orbit,
            frequency_mhz=frequency_mhz,
            status="ACTIVE",
        )
        sealed = self._seal(
            f"satellite_node_{node_id}",
            {
                "node_id": node_id,
                "region": region,
                "orbit": orbit,
                "frequency_mhz": frequency_mhz,
                "version": VERSION,
            },
        )
        node.canonical_sha256 = sealed.get("canonical_sha256", "")
        node.lick_signature_hex = sealed.get("lick_signature_hex", "")
        node.evidence_path = sealed.get("evidence_path", "")
        self._nodes[node_id] = node
        _eb_publish("satellite-network-events", {
            "event": "node_registered",
            "node_id": node_id,
            "region": region,
            "orbit": orbit,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("SatelliteNetwork: node %s registered in %s", node_id, region)
        return node

    def establish_link(
        self,
        node_a_id: str,
        node_b_id: str,
        latency_ms: float = 20.0,
        bandwidth_mbps: float = 1000.0,
    ) -> SatelliteLink:
        """Establish a communications link between two satellite nodes."""
        self._kill_check()
        link_id = f"LINK-{uuid.uuid4().hex.upper()[:12]}"
        link = SatelliteLink(
            link_id=link_id,
            node_a=node_a_id,
            node_b=node_b_id,
            latency_ms=latency_ms,
            bandwidth_mbps=bandwidth_mbps,
        )
        sealed = self._seal(
            f"satellite_link_{link_id}",
            {
                "link_id": link_id,
                "node_a": node_a_id,
                "node_b": node_b_id,
                "latency_ms": latency_ms,
                "bandwidth_mbps": bandwidth_mbps,
                "version": VERSION,
            },
        )
        link.canonical_sha256 = sealed.get("canonical_sha256", "")
        link.lick_signature_hex = sealed.get("lick_signature_hex", "")
        link.evidence_path = sealed.get("evidence_path", "")
        self._links[link_id] = link
        _eb_publish("satellite-network-events", {
            "event": "link_established",
            "link_id": link_id,
            "node_a": node_a_id,
            "node_b": node_b_id,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("SatelliteNetwork: link %s established (%s↔%s)", link_id, node_a_id, node_b_id)
        return link

    def broadcast_activation(self) -> SatelliteActivationReport:
        """Broadcast activation signal across the entire satellite mesh."""
        self._kill_check()
        report_id = f"SAT-ACT-{uuid.uuid4().hex.upper()[:12]}"
        regions_covered = list({n.region for n in self._nodes.values()})

        report = SatelliteActivationReport(
            report_id=report_id,
            nodes_registered=len(self._nodes),
            links_established=len(self._links),
            regions_covered=regions_covered,
            activation_status="ACTIVATED",
        )
        sealed = self._seal(
            f"satellite_activation_{report_id}",
            {
                "report_id": report_id,
                "nodes_registered": report.nodes_registered,
                "links_established": report.links_established,
                "regions_covered": regions_covered,
                "version": VERSION,
            },
        )
        report.canonical_sha256 = sealed.get("canonical_sha256", "")
        report.lick_signature_hex = sealed.get("lick_signature_hex", "")
        report.evidence_path = sealed.get("evidence_path", "")
        _eb_publish("satellite-network-events", {
            "event": "network_activated",
            "report_id": report_id,
            "nodes": report.nodes_registered,
            "links": report.links_established,
            "regions": regions_covered,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info(
            "SatelliteNetwork: activation broadcast — %d nodes, %d links, %d regions",
            report.nodes_registered,
            report.links_established,
            len(regions_covered),
        )
        return report

    def get_network_topology(self) -> Dict[str, Any]:
        """Return full network topology as a serializable dict."""
        self._kill_check()
        return {
            "version": VERSION,
            "generated_at": utcnow(),
            "nodes": [asdict(n) for n in self._nodes.values()],
            "links": [asdict(lnk) for lnk in self._links.values()],
            "orbital_regions": ORBITAL_REGIONS,
            "node_count": len(self._nodes),
            "link_count": len(self._links),
        }

    def bootstrap_orbital_mesh(self) -> SatelliteActivationReport:
        """
        Bootstrap the full orbital mesh — register nodes for all regions,
        establish cross-links, then broadcast activation.
        """
        self._kill_check()
        # Register one node per orbital region
        node_ids: List[str] = []
        for region in ORBITAL_REGIONS:
            orbit = "LEO" if region.startswith("LEO") else ("MEO" if region.startswith("MEO") else "GEO")
            node = self.register_node(region=region, orbit=orbit)
            node_ids.append(node.node_id)

        # Establish sequential ring links
        for i in range(len(node_ids)):
            self.establish_link(node_ids[i], node_ids[(i + 1) % len(node_ids)])

        return self.broadcast_activation()


if __name__ == "__main__":
    net = SatelliteNetwork()
    report = net.bootstrap_orbital_mesh()
    print(json.dumps(asdict(report), indent=2))
