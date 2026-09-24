"""
Benjii Mesh Fan-out — multi-plane write-gate fan-out for unified memory.

Implements the Benjii Prime doctrine's **fan-out** contract for VectorMesh
writes:

    "Unified memory writes fan out through the fabric-proxy-mcp write-gate and
     are anchored to KoreChain, mirrored across KoreMesh / GlobalMesh /
     VectorMesh / NEXUS Quantum Sovereign Mesh Fabric, and emit LICK-signed
     EventBus events. Persistence is fail-closed."

For every admissible memory this mirrors the write to each **configured** plane
(KoreMesh, GlobalMesh, NEXUS fabric, knowledge-graph, sovereign gateway, and any
control planes), optionally routed through the fabric-proxy write-gate, with a
LICK-HMAC signature + correlationId on every call. Best-effort + fail-closed: a
plane failure is reported to ``korenet-infrastructure-errors`` and never breaks
the local ingest.

Honesty contract: a plane is only contacted when its endpoint env var is set.
Unset planes report ``not-configured`` — never a fabricated success. The planes
themselves are the real KoreNet services; this module is only the fan-out client
+ write-gate wrapper.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.BenjiiMeshFanout")

SOURCE = "benjii-mesh-fanout"
INFRA_TOPIC = "korenet-infrastructure-errors"

# Declared ecosystem planes -> (env var, relative store path, kind).
# kind: "store" = generic memory mirror; "graph" = knowledge-graph node upsert;
#       "anchor" = ledger/decision anchor; "gateway" = validated sovereign mirror;
#       "nexus" = cross-integration audit aggregator (called LAST with the
#                 consolidated fan-out result -> NEXUS Quantum Global Audit).
PLANES: List[Dict[str, str]] = [
    {
        "name": "koremesh",
        "env": "KOREMESH_URL",
        "path": "/api/v1/mesh/store",
        "kind": "store",
    },
    {
        "name": "globalmesh",
        "env": "GLOBALMESH_URL",
        "path": "/api/v1/mesh/store",
        "kind": "store",
    },
    {
        "name": "knowledge-graph",
        "env": "KNOWLEDGE_GRAPH_URL",
        "path": "/api/v1/kg/upsert",
        "kind": "graph",
    },
    {
        "name": "sovereign-gateway",
        "env": "SOVEREIGN_GATEWAY_URL",
        "path": "/api/v1/gateway/mirror",
        "kind": "gateway",
    },
    {
        "name": "korechain",
        "env": "KORECHAIN_ANCHOR_URL",
        "path": "/api/v1/chain/anchor",
        "kind": "anchor",
    },
    {
        "name": "control-plane",
        "env": "CONTROL_PLANE_URL",
        "path": "/api/v1/mirror",
        "kind": "store",
    },
    # NEXUS is intentionally LAST: it aggregates the results of all preceding
    # planes into one signed audit envelope (cross-integration).
    {
        "name": "nexus-fabric",
        "env": "NEXUS_FABRIC_URL",
        "path": "/api/v1/nexus/audit",
        "kind": "nexus",
    },
]

# The fabric-proxy write-gate every fan-out call is routed through when set.
_FABRIC_PROXY_ENV = "FABRIC_PROXY_URL"
# LICK signing key (Key Vault ref in prod). Absent => calls marked unsigned.
_LICK_KEY_ENV = "KORE_LICK_HMAC_KEY"

Transport = Callable[[str, Dict[str, Any], Dict[str, str], float], Dict[str, Any]]
# health(url, timeout) -> status dict. Injectable read-only GET for monitoring.
HealthTransport = Callable[[str, float], Dict[str, Any]]

# Brain-memory taxonomy (kept in sync with benjii_vectormesh) for validation.
_MEMORY_KINDS = ("episodic", "semantic", "procedural", "economic", "collective")


def _urllib_transport(
    url: str, payload: Dict[str, Any], headers: Dict[str, str], timeout: float
) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    hdrs = {"Content-Type": "application/json", **headers}
    req = urllib.request.Request(url, data=data, headers=hdrs, method="POST")
    with urllib.request.urlopen(
        req, timeout=timeout
    ) as resp:  # nosec B310 - internal svc URLs
        body = resp.read().decode("utf-8")
    return json.loads(body) if body else {}


def _urllib_health(url: str, timeout: float) -> Dict[str, Any]:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(
        req, timeout=timeout
    ) as resp:  # nosec B310 - internal svc URLs
        return {"status": getattr(resp, "status", 200)}


class MeshFanout:
    """Fan-out client mirroring memory writes across configured ecosystem planes."""

    def __init__(
        self,
        *,
        transport: Optional[Transport] = None,
        health_transport: Optional[HealthTransport] = None,
        timeout: float = 5.0,
        event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
        env: Optional[Dict[str, str]] = None,
    ) -> None:
        self._transport = transport or _urllib_transport
        self._health_transport = health_transport or _urllib_health
        self._timeout = timeout
        self._event_sink = event_sink
        self._env = env if env is not None else dict(os.environ)
        self._fabric_proxy = (self._env.get(_FABRIC_PROXY_ENV) or "").strip().rstrip(
            "/"
        ) or None
        self._lick_key = (self._env.get(_LICK_KEY_ENV) or "").strip() or None

    # -- plane registry --------------------------------------------------- #
    def configured_planes(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for p in PLANES:
            base = (self._env.get(p["env"]) or "").strip().rstrip("/")
            out.append(
                {
                    "name": p["name"],
                    "kind": p["kind"],
                    "configured": bool(base),
                    "endpoint": (base + p["path"]) if base else None,
                }
            )
        return out

    @property
    def enabled(self) -> bool:
        return any(pl["configured"] for pl in self.configured_planes())

    def planes_report(self) -> Dict[str, Any]:
        planes = self.configured_planes()
        return {
            "fabricProxyGate": bool(self._fabric_proxy),
            "lickSigned": bool(self._lick_key),
            "planes": planes,
            "configuredCount": sum(1 for p in planes if p["configured"]),
            "totalPlanes": len(planes),
        }

    # -- signing ---------------------------------------------------------- #
    def _sign(self, body: bytes) -> Dict[str, str]:
        if not self._lick_key:
            return {}
        ts = str(int(time.time()))
        nonce = uuid.uuid4().hex
        mac = hmac.new(
            self._lick_key.encode("utf-8"),
            body + ts.encode() + nonce.encode(),
            hashlib.sha256,
        ).hexdigest()
        return {
            "X-Kore-LICK-Signature": mac,
            "X-Kore-LICK-Timestamp": ts,
            "X-Kore-LICK-Nonce": nonce,
        }

    def _emit_failure(self, plane: str, error: str, correlation_id: str) -> None:
        event = {
            "eventType": "mesh.fanout.failed",
            "correlationId": correlation_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": SOURCE,
            "severity": "HIGH",
            "auditTopic": INFRA_TOPIC,
            "data": {"plane": plane, "error": error},
        }
        logger.warning(json.dumps(event))
        if self._event_sink is not None:
            try:
                self._event_sink(event)
            except Exception:  # pragma: no cover
                logger.exception("mesh-fanout event sink failed")

    # -- fan-out ---------------------------------------------------------- #
    def _payload_for(
        self, plane_kind: str, entry: Dict[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        base = {
            "memoryId": entry.get("memoryId"),
            "koreId": entry.get("koreId"),
            "kind": entry.get("kind"),
            "text": entry.get("text"),
            "metadata": entry.get("metadata", {}),
            "correlationId": correlation_id,
        }
        if plane_kind == "graph":
            return {
                "node": {
                    "id": entry.get("memoryId"),
                    "type": entry.get("kind"),
                    "label": entry.get("text"),
                },
                "correlationId": correlation_id,
            }
        if plane_kind == "anchor":
            return {
                "anchor": {
                    "memoryId": entry.get("memoryId"),
                    "koreId": entry.get("koreId"),
                },
                "correlationId": correlation_id,
            }
        if plane_kind == "gateway":
            # Sovereign gateway: validated mirror. Carries a validation stamp so
            # the gateway can reject on its side too (defence in depth).
            ok, reason = self._validate_envelope(entry)
            return {
                "envelope": base,
                "validation": {"valid": ok, "reason": reason},
                "correlationId": correlation_id,
            }
        return base

    # -- validation ------------------------------------------------------- #
    def _validate_envelope(self, entry: Dict[str, Any]) -> tuple:
        """Validate a memory envelope before it crosses a plane. (ok, reason)."""
        if not entry.get("memoryId"):
            return False, "missing-memoryId"
        if not entry.get("koreId"):
            return False, "missing-koreId"
        if entry.get("kind") not in _MEMORY_KINDS:
            return False, "invalid-kind"
        if not str(entry.get("text", "")).strip():
            return False, "empty-text"
        return True, "ok"

    def _post(
        self, url: str, payload: Dict[str, Any], correlation_id: str, plane: str
    ) -> Dict[str, Any]:
        # Route through the fabric-proxy write-gate when configured (mirror).
        if self._fabric_proxy:
            target_url = f"{self._fabric_proxy}/api/v1/fabric/mirror"
            payload = {"targetUrl": url, "payload": payload, "gate": "fabric-proxy"}
        else:
            target_url = url
        body = json.dumps(payload).encode("utf-8")
        headers = {"X-Correlation-Id": correlation_id, **self._sign(body)}
        try:
            resp = self._transport(target_url, payload, headers, self._timeout)
            return {
                "plane": plane,
                "synced": True,
                "viaFabricProxy": bool(self._fabric_proxy),
                "response": resp,
            }
        except Exception as exc:  # fail-closed
            self._emit_failure(plane, str(exc), correlation_id)
            return {"plane": plane, "synced": False, "error": str(exc)}

    def fan_out(
        self, entry: Dict[str, Any], *, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Mirror one memory entry across all configured planes (fail-closed).

        Orchestration: all non-NEXUS planes fan out first; the sovereign gateway
        is validated before mirroring (invalid envelope -> refused, not synced);
        then NEXUS-fabric receives the consolidated, LICK-signed audit envelope
        of the whole fan-out (cross-integration -> NEXUS Quantum Global Audit).
        """
        correlation_id = correlation_id or str(uuid.uuid4())
        results: List[Dict[str, Any]] = []
        nexus_plane = None
        for p in PLANES:
            if p["kind"] == "nexus":
                nexus_plane = p  # deferred to the end
                continue
            base = (self._env.get(p["env"]) or "").strip().rstrip("/")
            if not base:
                results.append(
                    {"plane": p["name"], "synced": False, "reason": "not-configured"}
                )
                continue
            # Sovereign gateway: fail-closed validation BEFORE mirroring.
            if p["kind"] == "gateway":
                ok, reason = self._validate_envelope(entry)
                if not ok:
                    self._emit_failure(
                        p["name"], f"validation:{reason}", correlation_id
                    )
                    results.append(
                        {
                            "plane": p["name"],
                            "synced": False,
                            "reason": f"validation-failed:{reason}",
                        }
                    )
                    continue
            url = base + p["path"]
            payload = self._payload_for(p["kind"], entry, correlation_id)
            results.append(self._post(url, payload, correlation_id, p["name"]))

        synced = sum(1 for r in results if r.get("synced"))

        # NEXUS cross-integration: consolidated audit of the whole fan-out.
        nexus_result: Optional[Dict[str, Any]] = None
        if nexus_plane is not None:
            base = (self._env.get(nexus_plane["env"]) or "").strip().rstrip("/")
            if not base:
                nexus_result = {
                    "plane": "nexus-fabric",
                    "synced": False,
                    "reason": "not-configured",
                }
            else:
                audit = {
                    "nexusAudit": {
                        "memoryId": entry.get("memoryId"),
                        "koreId": entry.get("koreId"),
                        "planesSynced": synced,
                        "planesTotal": len(results),
                        "planeStatuses": [
                            {"plane": r["plane"], "synced": bool(r.get("synced"))}
                            for r in results
                        ],
                    },
                    "correlationId": correlation_id,
                }
                nexus_result = self._post(
                    base + nexus_plane["path"], audit, correlation_id, "nexus-fabric"
                )
            results.append(nexus_result)
            if nexus_result.get("synced"):
                synced += 1

        return {"correlationId": correlation_id, "synced": synced, "planes": results}

    # -- monitoring ------------------------------------------------------- #
    def monitor(self) -> Dict[str, Any]:
        """Read-only health probe of every configured plane (GET <base>/health)."""
        statuses: List[Dict[str, Any]] = []
        for p in PLANES:
            base = (self._env.get(p["env"]) or "").strip().rstrip("/")
            if not base:
                statuses.append({"plane": p["name"], "state": "not-configured"})
                continue
            try:
                res = self._health_transport(base + "/health", self._timeout)
                statuses.append({"plane": p["name"], "state": "up", "detail": res})
            except Exception as exc:
                statuses.append(
                    {"plane": p["name"], "state": "down", "error": str(exc)}
                )
        return {
            "fabricProxyGate": bool(self._fabric_proxy),
            "lickSigned": bool(self._lick_key),
            "up": sum(1 for s in statuses if s["state"] == "up"),
            "down": sum(1 for s in statuses if s["state"] == "down"),
            "notConfigured": sum(1 for s in statuses if s["state"] == "not-configured"),
            "planes": statuses,
        }

    def fan_out_batch(
        self, entries: List[Dict[str, Any]], *, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Fan out a batch; returns total plane-syncs across entries."""
        if not self.enabled:
            return {"enabled": False, "entries": 0, "totalSynced": 0}
        correlation_id = correlation_id or str(uuid.uuid4())
        total = 0
        for e in entries:
            total += self.fan_out(e, correlation_id=correlation_id)["synced"]
        return {"enabled": True, "entries": len(entries), "totalSynced": total}
