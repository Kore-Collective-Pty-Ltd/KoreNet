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

import jwt
from services.shared import koreid

logger = logging.getLogger("KoreNet.BenjiiPrimeMeshBridge")

SOURCE = "benjii-prime-mesh-bridge"
INFRA_TOPIC = "korenet-infrastructure-errors"
_URL_ENV = "BENJII_PRIME_MESH_URL"

# transport(url, payload_dict, headers, timeout) -> response dict. Injectable for tests.
Transport = Callable[[str, Dict[str, Any], Dict[str, str], float], Dict[str, Any]]


def _urllib_transport(
    url: str, payload: Dict[str, Any], headers: Dict[str, str], timeout: float
) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", **headers},
        method="POST",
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
        env: Optional[Dict[str, str]] = None,
    ) -> None:
        self._env = env if env is not None else dict(os.environ)
        self._base_url = (
            base_url
            if base_url is not None
            else (self._env.get(_URL_ENV) or "").strip()
        ).rstrip("/") or None
        self._transport = transport or _urllib_transport
        self._timeout = timeout
        self._event_sink = event_sink
        self._agent_id = (
            self._env.get("BENJII_PRIME_AGENT_ID") or "korenet-infrastructure-fastapi"
        ).strip()
        self._jwt_secret = (self._env.get("BENJII_PRIME_JWT_SECRET") or "").strip()
        self._lick_key = (self._env.get("BENJII_PRIME_LICK_HMAC_KEY") or "").strip()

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

    def _quest_headers(self, body_bytes: bytes, mesh_kore_id: str) -> Dict[str, str]:
        """Build Q.U.E.S.T. client headers for benjii-prime when keys are provisioned.

        benjii-prime enforces a different contract from the fleet's service-auth
        middleware: RS256/HS256 JWT + per-agent LICK over
        ``timestamp.nonce.sha256(body)`` + a canonical KoreID header. Missing
        client material is not hidden: the call is still attempted unsigned so the
        remote side can reject it and the failure is reported verbatim.
        """
        headers = {
            "X-Kore-Agent-Id": self._agent_id,
            "X-Kore-Id": mesh_kore_id,
        }
        if self._jwt_secret:
            now = int(time.time())
            token = jwt.encode(
                {
                    "sub": self._agent_id,
                    "iss": self._env.get(
                        "BENJII_PRIME_JWT_ISSUER", "https://auth.korenet.cloud"
                    ),
                    "aud": self._env.get("BENJII_PRIME_JWT_AUDIENCE", "korenet-fleet"),
                    "iat": now,
                    "exp": now + 300,
                    "jti": uuid.uuid4().hex,
                },
                self._jwt_secret,
                algorithm=self._env.get("BENJII_PRIME_JWT_ALGORITHM", "HS256"),
            )
            headers["Authorization"] = f"Bearer {token}"
        if self._lick_key:
            ts = str(int(time.time()))
            nonce = uuid.uuid4().hex
            body_hash = hashlib.sha256(body_bytes).hexdigest()
            sig = hmac.new(
                self._lick_key.encode("utf-8"),
                f"{ts}.{nonce}.{body_hash}".encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            headers.update(
                {
                    "X-Kore-LICK-Signature": sig,
                    "X-Kore-LICK-Timestamp": ts,
                    "X-Kore-LICK-Nonce": nonce,
                }
            )
        return headers

    def store(
        self,
        kore_id: str,
        payload: Dict[str, Any],
        vector: Optional[List[float]] = None,
    ) -> Dict[str, Any]:
        """Store one record in the sovereign mesh. Never raises (fail-closed).

        The stored record always carries a canonical, payload-bound KoreID. The
        caller/source KoreID is preserved as lineage inside the payload because
        twin-registration accepts legacy identifiers while benjii-prime Q.U.E.S.T.
        enforcement only accepts the canonical ``KID-TYPE-DOMAIN-DATE-HASH`` form.
        """
        if not self.enabled:
            return {"synced": False, "reason": "bridge-disabled"}
        url = f"{self._base_url}/api/v1/mesh/store"
        stored_payload = dict(payload)
        stored_payload["lineageKoreId"] = kore_id
        mesh_kore_id = koreid.mint("MEM", "MESH", stored_payload)
        body = {"kore_id": mesh_kore_id, "payload": stored_payload, "vector": vector}
        body_bytes = json.dumps(body).encode("utf-8")
        headers = self._quest_headers(body_bytes, mesh_kore_id)
        try:
            resp = self._transport(url, body, headers, self._timeout)
            return {
                "synced": True,
                "meshKoreId": mesh_kore_id,
                "questSigned": bool(self._jwt_secret and self._lick_key),
                "response": resp,
            }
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
