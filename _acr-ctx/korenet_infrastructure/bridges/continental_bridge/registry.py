"""BridgeRegistry — loads the OMEGAFINAL bridge catalogs and exposes
lookup APIs for topology, banks, nodes, agents, routes and connectors.

Catalogs are produced by Scripts/build_bridge_registry.py from discovered
estate state; the registry treats missing files as NOT_CONFIGURED, never
as empty-but-healthy.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_CATALOG_DIR = (
    Path(__file__).resolve().parents[3] / "OMEGAFINAL-LIBRARY" / "27_BRIDGES"
)


class BridgeRegistry:
    def __init__(self, catalog_dir: Optional[str] = None):
        env = os.environ.get("CONTINENTAL_BRIDGE_CATALOG_DIR")
        self.catalog_dir = Path(catalog_dir or env or DEFAULT_CATALOG_DIR)
        self._cache: Dict[str, Any] = {}

    # ------------------------------------------------------------------
    def _load(self, name: str, default: Any) -> Any:
        if name in self._cache:
            return self._cache[name]
        p = self.catalog_dir / name
        if not p.exists():
            self._cache[name] = default
            return default
        data = json.loads(p.read_text(encoding="utf-8"))
        self._cache[name] = data
        return data

    def reload(self) -> None:
        self._cache.clear()

    @property
    def configured(self) -> bool:
        return (self.catalog_dir / "OMEGAFINAL_BRIDGE_REGISTRY.json").exists()

    # ------------------------------------------------------------------
    def bridges(self) -> List[Dict[str, Any]]:
        return self._load("OMEGAFINAL_BRIDGE_REGISTRY.json", {}).get("bridges", [])

    def bridge(self, bridge_id: str) -> Optional[Dict[str, Any]]:
        for b in self.bridges():
            if (
                b.get("bridgeId") == bridge_id
                or b.get("name", "").lower() == bridge_id.lower()
            ):
                return b
        return None

    def gap_analysis(self) -> Dict[str, Any]:
        return self._load("BRIDGE_GAP_ANALYSIS.json", {})

    def readiness_matrix(self) -> List[Dict[str, Any]]:
        return self._load("BRIDGE_READINESS_MATRIX.json", [])

    def topology(self) -> Dict[str, Any]:
        return self._load("CONTINENTAL_BRIDGE_MASTER_TOPOLOGY.json", {})

    def banks(self) -> List[Dict[str, Any]]:
        return self._load("CONTINENTAL_BRIDGE_BANK_CATALOG.json", [])

    def bank(self, bank_id: str) -> Optional[Dict[str, Any]]:
        for b in self.banks():
            if str(b.get("bankId", "")).upper() == bank_id.upper():
                return b
        return None

    def nodes(self) -> List[Dict[str, Any]]:
        return self._load("CONTINENTAL_BRIDGE_NODE_CATALOG.json", [])

    def node(self, node_id: str) -> Optional[Dict[str, Any]]:
        for n in self.nodes():
            if n.get("nodeId") == node_id:
                return n
        return None

    def agents(self) -> List[Dict[str, Any]]:
        return self._load("CONTINENTAL_BRIDGE_AGENT_CATALOG.json", [])

    def routes(self) -> List[Dict[str, Any]]:
        return self._load("CONTINENTAL_BRIDGE_ROUTE_CATALOG.json", [])

    def route(self, route_id: str) -> Optional[Dict[str, Any]]:
        for r in self.routes():
            if r.get("routeId") == route_id:
                return r
        return None

    def connectors(self) -> List[Dict[str, Any]]:
        return self._load("CONTINENTAL_BRIDGE_CONNECTOR_CATALOG.json", [])

    def regions(self) -> List[Dict[str, Any]]:
        return self.topology().get("regions", [])

    def region(self, region_id: str) -> Optional[Dict[str, Any]]:
        for r in self.regions():
            if str(r.get("region", "")).upper() == region_id.upper():
                return r
        return None

    def summary(self) -> Dict[str, Any]:
        counts: Dict[str, int] = {}
        for b in self.bridges():
            counts[b["status"]] = counts.get(b["status"], 0) + 1
        return {
            "configured": self.configured,
            "catalogDir": str(self.catalog_dir),
            "bridgeCount": len(self.bridges()),
            "statusCounts": counts,
            "banks": len(self.banks()),
            "nodes": len(self.nodes()),
            "agents": len(self.agents()),
            "routes": len(self.routes()),
            "connectors": len(self.connectors()),
            "regions": len(self.regions()),
        }
