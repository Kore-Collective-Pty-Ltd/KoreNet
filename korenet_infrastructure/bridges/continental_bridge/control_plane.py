"""ContinentalBridgeControlPlane — umbrella interconnect authority.

Responsibilities (per OMEGAFINAL bridge mandate):
- topology (region -> country -> institution -> node -> agent -> route)
- node registration state (registered nodes only ever become routable
  through KORS — unknown nodes never autojoin production)
- route resolution: SOURCE -> IDENTITY -> POLICY -> CAPABILITY -> REGION
  -> COUNTRY -> INSTITUTION -> NODE -> AGENT -> CONNECTOR -> DESTINATION
- capability compatibility checking
- health aggregation from discovered workload state
- NO business-transaction execution logic — this plane coordinates, it
  does not move value.

All mutation paths raise KorsGateRequired — the control plane is
read-only for callers without a governed execution envelope.
"""

from __future__ import annotations

import fnmatch
from typing import Any, Dict, List, Optional

from .models import CapabilityState, HealthState, RouteSpec
from .registry import BridgeRegistry


class KorsGateRequired(RuntimeError):
    """Raised for any bridge state change attempted without a KORS envelope."""

    def __init__(self, action: str):
        super().__init__(
            f"KORS approval envelope required for '{action}'. "
            "Bridge mutations are gated: ROUTE_ACTIVATION / BANK_CONFIG / "
            "NODE_REGISTRATION / LEDGER-AFFECTING actions require a governed "
            "runbook envelope (confirmation phrase + RS256 + PNR preflight)."
        )
        self.action = action


class ContinentalBridgeControlPlane:
    """Read-only topology + routing + health surface over the registry."""

    def __init__(self, registry: Optional[BridgeRegistry] = None):
        self.registry = registry or BridgeRegistry()

    # ------------------------------------------------------------------
    # Topology
    # ------------------------------------------------------------------
    def topology(self) -> Dict[str, Any]:
        topo = self.registry.topology()
        return {
            "umbrella": "CONTINENTAL_BRIDGE",
            "controlPlane": topo.get("controlPlane", "OMEGAFINAL"),
            "regions": topo.get("regions", []),
            "deployedBridgeWorkloads": topo.get("deployedBridgeWorkloads", []),
            "generatedAt": topo.get("generatedAt"),
            "configured": self.registry.configured,
        }

    def region_health(self, region: Optional[str] = None) -> List[Dict[str, Any]]:
        nodes = self.registry.nodes()
        out: Dict[str, Dict[str, Any]] = {}
        for r in self.registry.regions():
            out[r["region"]] = {
                "region": r["region"],
                "countries": r.get("countries", []),
                "institutions": r.get("institutions", []),
                "nodes": {
                    "HEALTHY": 0,
                    "DEGRADED": 0,
                    "OFFLINE": 0,
                    "UNKNOWN": 0,
                    "NOT_CONFIGURED": 0,
                },
                "health": HealthState.UNKNOWN.value,
            }
        for n in nodes:
            ns_region = None
            # region resolution: institution catalog -> node namespace hints
            for r in out.values():
                if any(
                    i in n["nodeId"].lower()
                    for i in (x.lower() for x in r["institutions"])
                ):
                    ns_region = r["region"]
                    break
            key = ns_region or "GLOBAL"
            out.setdefault(
                key,
                {
                    "region": key,
                    "countries": [],
                    "institutions": [],
                    "nodes": {
                        s.value: 0
                        for s in (
                            HealthState.HEALTHY,
                            HealthState.DEGRADED,
                            HealthState.OFFLINE,
                            HealthState.UNKNOWN,
                            HealthState.NOT_CONFIGURED,
                        )
                    },
                    "health": HealthState.UNKNOWN.value,
                },
            )
            h = n.get("health", "UNKNOWN")
            if h in out[key]["nodes"]:
                out[key]["nodes"][h] += 1
        for r in out.values():
            nd = r["nodes"]
            total = sum(nd.values())
            if total == 0:
                r["health"] = HealthState.NOT_CONFIGURED.value
            elif nd["OFFLINE"] + nd["DEGRADED"] > nd["HEALTHY"]:
                r["health"] = HealthState.DEGRADED.value
            elif nd["HEALTHY"] > 0:
                r["health"] = HealthState.HEALTHY.value
        rows = list(out.values())
        if region:
            rows = [r for r in rows if r["region"].upper() == region.upper()]
        return rows

    # ------------------------------------------------------------------
    # Route resolution — structured chain, no free-text routing
    # ------------------------------------------------------------------
    def resolve_route(
        self, source: str, destination: str, required_capability: Optional[str] = None
    ) -> Dict[str, Any]:
        """Resolve a candidate route. Returns resolution chain + verdict.
        Never fabricates a route: no evidence -> ROUTE_UNAVAILABLE."""
        routes = self.registry.routes()
        candidates = [
            r
            for r in routes
            if (r.get("destination", "") or "").upper() == destination.upper()
            and (
                not required_capability
                or required_capability in (r.get("capabilities") or [])
                or required_capability in (r.get("supportedRails") or [])
            )
        ]
        if not candidates:
            return {
                "verdict": "ROUTE_UNAVAILABLE",
                "source": source,
                "destination": destination,
                "requiredCapability": required_capability,
                "candidates": 0,
                "detail": "No registered route to destination with required capability.",
            }
        chain = []
        for r in candidates:
            bank = self.registry.bank(str(r.get("destination", "")))
            chain.append(
                {
                    "routeId": r.get("routeId"),
                    "chain": {
                        "source": source,
                        "identity": "ENTRA+KOREID",
                        "policy": "KORS",
                        "capability": required_capability or "ANY",
                        "region": r.get("region"),
                        "country": r.get("country"),
                        "institution": r.get("destination"),
                        "node": r.get("nodeId") or "UNSPECIFIED",
                        "agent": r.get("agentId") or "UNSPECIFIED",
                        "connector": r.get("connectorId") or "UNRESOLVED",
                        "destination": destination,
                    },
                    "rail": r.get("rail"),
                    "swift": r.get("swift"),
                    "currency": r.get("currency"),
                    "status": r.get("status"),
                    "bankRecord": bank,
                }
            )
        return {
            "verdict": "ROUTE_CANDIDATES_FOUND",
            "source": source,
            "destination": destination,
            "requiredCapability": required_capability,
            "candidates": len(chain),
            "routes": chain,
        }

    # ------------------------------------------------------------------
    # Node registry state
    # ------------------------------------------------------------------
    def node_registry_state(self) -> Dict[str, Any]:
        nodes = self.registry.nodes()
        by_health: Dict[str, int] = {}
        for n in nodes:
            h = n.get("health", "UNKNOWN")
            by_health[h] = by_health.get(h, 0) + 1
        return {
            "totalNodes": len(nodes),
            "byHealth": by_health,
            "rule": "Unknown nodes never autojoin production. Registration "
            "requires identity + certificate + capability declaration "
            "+ KORS policy grant.",
        }

    def register_node(
        self, node: Dict[str, Any], kors_envelope: Optional[Dict[str, Any]] = None
    ) -> None:
        """Gated: production node registration requires a KORS envelope."""
        if not kors_envelope:
            raise KorsGateRequired("NODE_REGISTRATION")
        raise KorsGateRequired("NODE_REGISTRATION")  # executor-side path only

    def activate_route(
        self, route_id: str, kors_envelope: Optional[Dict[str, Any]] = None
    ) -> None:
        if not kors_envelope:
            raise KorsGateRequired("ROUTE_ACTIVATION")
        raise KorsGateRequired("ROUTE_ACTIVATION")

    # ------------------------------------------------------------------
    # Health aggregation
    # ------------------------------------------------------------------
    def health(self) -> Dict[str, Any]:
        gaps = self.registry.gap_analysis()
        bridges = self.registry.bridges()
        unhealthy = [
            {
                "bridgeId": b["bridgeId"],
                "name": b["name"],
                "status": b["status"],
                "health": b["health"],
            }
            for b in bridges
            if b["status"] in ("MISSING", "BROKEN", "BLOCKED")
        ]
        duplicates = [b["bridgeId"] for b in bridges if b["status"] == "DUPLICATE"]
        return {
            "configured": self.registry.configured,
            "overall": (
                HealthState.DEGRADED.value
                if unhealthy or duplicates
                else (
                    HealthState.HEALTHY.value
                    if self.registry.configured
                    else HealthState.NOT_CONFIGURED.value
                )
            ),
            "unhealthy": unhealthy,
            "duplicates": duplicates,
            "missingRequired": gaps.get("MISSING_REQUIRED_BRIDGES", []),
            "partial": gaps.get("PARTIAL_BRIDGES", []),
            "blocked": gaps.get("BRIDGES_BLOCKED", []),
            "summary": self.registry.summary(),
        }
