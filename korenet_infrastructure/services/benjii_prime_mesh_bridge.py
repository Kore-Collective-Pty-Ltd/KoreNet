"""
Benjii Prime Mesh Bridge — fusion write-through to the sovereign VectorMesh.

The in-app twin VectorMesh (korenet_infrastructure.services.benjii_vectormesh)
and the sovereign control-plane VectorMesh (services/benjii-prime, exposed at
``POST /api/v1/mesh/store``) are fused into **one corpus** by mirroring every
admissible twin memory into the sovereign mesh over HTTP.

Configuration:
  * ``BENJII_PRIME_MESH_URL`` — base URL of the benjii-prime service
    (e.g. ``http://benjii-prime.default.svc.cluster.local:8080``). Unset =>
    bridge disabled (local-only dev mode).

Best-effort + fail-closed: a sync error never breaks the local ingest; it is
reported to ``korenet-infrastructure-errors`` and the caller sees a reduced
``primeSynced`` count. The transport is injectable so it is fully testable
without a live service.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.BenjiiPrimeMeshBridge")

SOURCE = "benjii-prime-mesh-bridge"
INFRA_TOPIC = "korenet-infrastructure-errors"
_URL_ENV = "BENJII_PRIME_MESH_URL"

# transport(url, payload_dict, timeout) -> response dict. Injectable for tests.
Transport = Callable[[str, Dict[str, Any], float], Dict[str, Any]]


def _urllib_transport(
    url: str, payload: Dict[str, Any], timeout: float
) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(
        req, timeout=timeout
    ) as resp:  # nosec B310 - internal svc URL
        body = resp.read().decode("utf-8")
    return json.loads(body) if body else {}


class PrimeMeshBridge:
    """Write-through mirror to the sovereign benjii-prime VectorMesh."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        *,
        transport: Optional[Transport] = None,
        timeout: float = 5.0,
        event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        self._base_url = (
            base_url if base_url is not None else (os.getenv(_URL_ENV) or "").strip()
        ).rstrip("/") or None
        self._transport = transport or _urllib_transport
        self._timeout = timeout
        self._event_sink = event_sink

    @property
    def enabled(self) -> bool:
        return self._base_url is not None

    def _emit_failure(self, error: str, context: Dict[str, Any]) -> None:
        event = {
            "eventType": "vectormesh.prime_sync.failed",
            "correlationId": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": SOURCE,
            "severity": "HIGH",
            "auditTopic": INFRA_TOPIC,
            "data": {"error": error, **context},
        }
        logger.warning(json.dumps(event))
        if self._event_sink is not None:
            try:
                self._event_sink(event)
            except Exception:  # pragma: no cover
                logger.exception("prime-mesh-bridge event sink failed")

    def store(
        self,
        kore_id: str,
        payload: Dict[str, Any],
        vector: Optional[List[float]] = None,
    ) -> Dict[str, Any]:
        """Store one record in the sovereign mesh. Never raises (fail-closed)."""
        if not self.enabled:
            return {"synced": False, "reason": "bridge-disabled"}
        url = f"{self._base_url}/api/v1/mesh/store"
        body = {"kore_id": kore_id, "payload": payload, "vector": vector}
        try:
            resp = self._transport(url, body, self._timeout)
            return {"synced": True, "response": resp}
        except Exception as exc:  # fail-closed
            self._emit_failure(str(exc), {"memoryId": payload.get("memoryId")})
            return {"synced": False, "error": str(exc)}

    def mirror_entries(
        self, entries: List[Dict[str, Any]], *, kore_id: Optional[str] = None
    ) -> int:
        """Mirror a batch of corpus entries; returns the number synced OK."""
        if not self.enabled:
            return 0
        synced = 0
        for m in entries:
            kid = kore_id or m.get("koreId")
            if not kid:
                continue
            payload = {
                "memoryId": m.get("memoryId"),
                "instanceId": m.get("instanceId"),
                "kind": m.get("kind"),
                "text": m.get("text"),
                "metadata": m.get("metadata", {}),
            }
            if self.store(kid, payload, m.get("embedding")).get("synced"):
                synced += 1
        return synced
