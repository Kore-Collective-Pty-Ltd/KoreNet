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
control planes), with a LICK-HMAC signature + correlationId on every call. When
``FABRIC_PROXY_URL`` is configured, the consolidated fan-out is also mirrored
through the fabric-proxy MCP write gate as a ``mesh.mirror`` audit record. The
proxy is an MCP tool server, not a generic HTTP relay, so plane traffic is never
wrapped in a fabricated ``targetUrl`` envelope. Best-effort + fail-closed: a
plane or fabric-mirror failure is reported to ``korenet-infrastructure-errors``
and never breaks the local ingest.

Honesty contract: a plane is only contacted when its endpoint env var is set.
Unset planes report ``not-configured`` — never a fabricated success. The planes
themselves are the real KoreNet services; this module is only the fan-out client
+ honest fabric audit binding.
"""

from __future__ import annotations

import base64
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
# Plane-map corrected 2026-12-19 (owner decision): koremesh/globalmesh were
# removed — live reconnaissance proved they are certificate/genesis operations
# authorities, not memory planes, so mirroring memory into them would have been
# fabrication. control-plane was removed — no REST memory surface exists in any
# control-plane service. They are replaced by the dedicated memory-mesh plane:
# the purpose-built replication service the estate never had.
# kind: "store" = generic memory mirror; "graph" = knowledge-graph node upsert;
#       "anchor" = ledger/decision anchor; "gateway" = validated sovereign mirror;
#       "nexus" = cross-integration audit aggregator (called LAST with the
#                 consolidated fan-out result -> NEXUS Quantum Global Audit).
PLANES: List[Dict[str, str]] = [
    {
        "name": "memory-mesh",
        "env": "MEMORY_MESH_URL",
        "path": "/api/v1/mesh/store",
        "healthPath": "/health",
        "kind": "store",
    },
    {
        "name": "knowledge-graph",
        "env": "KNOWLEDGE_GRAPH_URL",
        "path": "/api/v1/ekg/ingest",
        "healthPath": "/health",
        "kind": "graph",
        # The EKG's first ingest after a cold start loads the graph engine and
        # can exceed the default plane timeout (observed live: the write landed
        # server-side while the client read timed out). 15s covers the cold
        # path; warm calls answer in milliseconds.
        "timeout": "15",
    },
    {
        "name": "sovereign-gateway",
        "env": "SOVEREIGN_GATEWAY_URL",
        "path": "/api/v1/gateway/mirror",
        "healthPath": "/api/v1/gateway/health",
        "kind": "gateway",
    },
    {
        "name": "korechain",
        "env": "KORECHAIN_ANCHOR_URL",
        "path": "/api/v1/anchor",
        "healthPath": "/health",
        "kind": "anchor",
    },
    # NEXUS is intentionally LAST: it aggregates the results of all preceding
    # planes into one signed audit envelope (cross-integration).
    {
        "name": "nexus-fabric",
        "env": "NEXUS_FABRIC_URL",
        "path": "/api/v1/nexus/audit",
        "healthPath": "/api/v1/nexus/health",
        "kind": "nexus",
    },
]

# Optional fabric-proxy MCP endpoint used for the consolidated mesh.mirror audit.
_FABRIC_PROXY_ENV = "FABRIC_PROXY_URL"
# LICK signing key (Key Vault ref in prod). Absent => calls marked unsigned.
# Resolution order intentionally matches the serving app auth middleware and the
# helm secret projections (KORE_LICK_HMAC_KEY is the canonical fleet name).
_LICK_KEY_ENVS = (
    "KORE_LICK_HMAC_KEY",
    "KORE-LICK-HMAC-KEY",
    "KORENET_LICK_HMAC_KEY",
    "UNIVERSAL_LICK_HMAC_KEY",
    "LICK_HMAC_KEY",
    "LICK_HMAC_SECRET",
    "LICK__HmacKey",
)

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
        fabric_binding: Optional[Any] = None,
    ) -> None:
        self._transport = transport or _urllib_transport
        self._health_transport = health_transport or self._signed_health
        _timeout_env = ((env or {}) if env is not None else os.environ).get(
            "MESH_FANOUT_TIMEOUT_SECONDS"
        )
        self._timeout = float((_timeout_env or "").strip() or timeout)
        self._event_sink = event_sink
        self._env = env if env is not None else dict(os.environ)
        self._fabric_proxy = (self._env.get(_FABRIC_PROXY_ENV) or "").strip().rstrip(
            "/"
        ) or None
        self._fabric_binding = fabric_binding
        self._lick_key = next(
            (
                (self._env.get(name) or "").strip()
                for name in _LICK_KEY_ENVS
                if (self._env.get(name) or "").strip()
            ),
            None,
        )
        self._lick_key_bytes = self._decode_lick_key(self._lick_key)

    @staticmethod
    def _decode_lick_key(secret: Optional[str]) -> Optional[bytes]:
        if not secret:
            return None
        try:
            return base64.b64decode(secret, validate=True)
        except Exception:
            return secret.encode("utf-8")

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
                    "healthEndpoint": (base + p["healthPath"]) if base else None,
                }
            )
        return out

    @property
    def enabled(self) -> bool:
        return any(pl["configured"] for pl in self.configured_planes())

    def planes_report(self) -> Dict[str, Any]:
        planes = self.configured_planes()
        return {
            "fabricMirrorConfigured": bool(self._fabric_proxy),
            "lickSigned": bool(self._lick_key),
            "planes": planes,
            "configuredCount": sum(1 for p in planes if p["configured"]),
            "totalPlanes": len(planes),
        }

    # -- signing ---------------------------------------------------------- #
    def _sign(self, body: bytes) -> Dict[str, str]:
        if not self._lick_key or not self._lick_key_bytes:
            return {}
        ts = str(int(time.time()))
        nonce = uuid.uuid4().hex
        mac = hmac.new(
            self._lick_key_bytes,
            body + ts.encode() + nonce.encode(),
            hashlib.sha256,
        ).hexdigest()

        # Service-auth signature consumed by AuthMiddleware (x-lick-sig):
        # HMAC-SHA256 canonical-json-plus-newline plus epoch_seconds. Keep the
        # fleet identity headers above as well so mesh receivers can correlate
        # nonce-bound fan-out provenance.
        try:
            parsed = json.loads(body)
            canonical = json.dumps(
                parsed, separators=(",", ":"), ensure_ascii=False, default=str
            )
        except Exception:
            canonical = body.decode("utf-8", errors="replace").strip()
        service_sig = hmac.new(
            self._lick_key_bytes,
            f"{canonical}\n{ts}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return {
            "X-Kore-LICK-Signature": mac,
            "X-Kore-LICK-Timestamp": ts,
            "X-Kore-LICK-Nonce": nonce,
            "x-lick-sig": service_sig,
            "x-lick-ts": ts,
            "x-lick-variant": "sovereign",
        }

    def _service_token(self) -> Optional[str]:
        """Mint a short-lived fleet service token (HS256, KORENET_JWT_SECRET).

        Fleet service-to-service contract: iss/aud/exp/iat verified by receivers
        such as the omega10 enterprise knowledge graph. Absent secret or PyJWT
        means no token — never a fabricated one.
        """
        secret = (self._env.get("KORENET_JWT_SECRET") or "").strip()
        if not secret:
            return None
        try:
            import jwt  # PyJWT
        except Exception:  # pragma: no cover - depends on image packaging
            return None
        now = int(time.time())
        return jwt.encode(
            {
                "iss": (self._env.get("KORENET_JWT_ISSUER") or "korenet.cloud").strip(),
                "aud": (
                    self._env.get("KORENET_JWT_AUDIENCE") or "api.korenet.cloud"
                ).strip(),
                "sub": "korenet-infrastructure-mesh-fanout",
                "iat": now,
                "exp": now + 300,
            },
            secret,
            algorithm="HS256",
        )

    def _signed_health(self, url: str, timeout: float) -> Dict[str, Any]:
        """GET a plane health endpoint with fleet LICK service authentication."""
        headers = self._sign(b"")
        req = urllib.request.Request(url, method="GET", headers=headers)
        with urllib.request.urlopen(
            req, timeout=timeout
        ) as resp:  # nosec B310 - internal svc URLs
            return {"status": getattr(resp, "status", 200)}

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
            # Enterprise knowledge graph (omega10 EKG): project the memory as a
            # TOPIC node in a caller-supplied GraphSnapshot. extra="ignore" on the
            # EKG models means correlationId rides along harmlessly for tracing.
            memory_id = str(entry.get("memoryId") or "")
            text = str(entry.get("text") or "")
            now_iso = datetime.now(timezone.utc).isoformat()
            return {
                "nodes": [
                    {
                        "id": f"memory:{memory_id}",
                        "type": "TOPIC",
                        "name": text[:120],
                        "labels": ["benjii-memory", str(entry.get("kind") or "")],
                        "properties": {
                            "memoryId": memory_id,
                            "koreId": entry.get("koreId"),
                            "kind": entry.get("kind"),
                            "text": text,
                            "textSha256": hashlib.sha256(
                                text.encode("utf-8")
                            ).hexdigest(),
                            "metadata": entry.get("metadata", {}),
                        },
                        "source": "benjii-mesh-fanout",
                        "updatedAt": now_iso,
                    }
                ],
                "edges": [],
                "capturedAt": now_iso,
                "correlationId": correlation_id,
            }
        if plane_kind == "anchor":
            memory_id = str(entry.get("memoryId") or "")
            text = str(entry.get("text") or "")
            return {
                "uetr": memory_id,
                "trn": f"memory-{memory_id}",
                "koreId": entry.get("koreId"),
                "metadata": {
                    "plane": "benjii-vectormesh",
                    "memoryId": memory_id,
                    "kind": entry.get("kind"),
                    "textSha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                    "correlationId": correlation_id,
                },
                "artifacts": [
                    {
                        "type": "vectormesh-memory",
                        "memoryId": memory_id,
                        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                    }
                ],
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

    def _plane_timeout(self, plane: str) -> float:
        """Per-plane timeout: a plane may declare a tolerant timeout (e.g. the
        knowledge graph's cold-start path); everything else uses the default."""
        for p in PLANES:
            if p["name"] == plane and p.get("timeout"):
                return float(p["timeout"])
        return self._timeout

    def _post(
        self, url: str, payload: Dict[str, Any], correlation_id: str, plane: str
    ) -> Dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        headers = {"X-Correlation-Id": correlation_id, **self._sign(body)}
        token = self._service_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            resp = self._transport(url, payload, headers, self._plane_timeout(plane))
            if plane == "korechain" and isinstance(resp, dict):
                synced = bool(resp.get("success"))
                out = {
                    "plane": plane,
                    "synced": synced,
                    "response": resp,
                    "anchorType": resp.get("anchorType"),
                    "externallyAnchored": bool(resp.get("externallyAnchored")),
                    "localAnchorOnly": not bool(resp.get("externallyAnchored")),
                }
                if not synced:
                    self._emit_failure(
                        plane, "korechain-anchor-rejected", correlation_id
                    )
                    out["error"] = "korechain-anchor-rejected"
                return out
            return {"plane": plane, "synced": True, "response": resp}
        except Exception as exc:  # fail-closed
            self._emit_failure(plane, str(exc), correlation_id)
            return {"plane": plane, "synced": False, "error": str(exc)}

    def _get_fabric_binding(self) -> Any:
        """Lazily bind the canonical MCP fabric client when configured."""
        if self._fabric_binding is not None:
            return self._fabric_binding
        if not self._fabric_proxy:
            return None
        try:
            from services.shared.fabric_bind import FabricBinding
        except Exception as exc:  # pragma: no cover - depends on image packaging
            raise RuntimeError(f"fabric binding unavailable: {exc}") from exc
        self._fabric_binding = FabricBinding(
            url=self._fabric_proxy,
            timeout=max(self._timeout, 10.0),
            source=SOURCE,
        )
        return self._fabric_binding

    def _fabric_mirror(
        self,
        entry: Dict[str, Any],
        plane_results: List[Dict[str, Any]],
        correlation_id: str,
    ) -> Dict[str, Any]:
        """Mirror the consolidated fan-out through fabric-proxy MCP.

        This deliberately does not proxy arbitrary plane HTTP traffic. The real
        fabric-proxy is an MCP facade over /internal/fabric/execute, whose bounded
        execution plane only accepts ``sql.execute``. The mirror is therefore a
        parameterized insert into ``fabric.audit_events`` with logical event type
        ``mesh.mirror``. Raw memory text is not copied into the audit record —
        only metadata and a content hash.
        """
        if not self._fabric_proxy:
            return {"configured": False, "ok": False, "reason": "not-configured"}
        text = str(entry.get("text") or "")
        lane, sensitivity = self._fabric_lane(entry, text)
        payload = {
            "memoryId": entry.get("memoryId"),
            "koreId": entry.get("koreId"),
            "kind": entry.get("kind"),
            "fabricLane": lane,
            "sensitivity": sensitivity,
            "textSha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "planesSynced": sum(1 for r in plane_results if r.get("synced")),
            "planeStatuses": [
                {"plane": r.get("plane"), "synced": bool(r.get("synced"))}
                for r in plane_results
            ],
        }
        memory_id = str(entry.get("memoryId") or "unknown")
        full_details_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        details_json = json.dumps(
            {
                "correlationId": correlation_id[:64],
                "planesSynced": payload["planesSynced"],
                "planesTotal": len(plane_results),
                "fanoutSha256": hashlib.sha256(
                    full_details_json.encode("utf-8")
                ).hexdigest(),
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        sql_payload = {
            "sql": (
                "INSERT INTO [fabric].[audit_events] "
                "([id], [event_type], [entity_id], [entity_type], [action], "
                "[user_id], [details_json], [timestamp], [created_at]) "
                "VALUES (CONVERT(uniqueidentifier, $1), $2, $3, $4, $5, $6, $7, "
                "SYSUTCDATETIME(), SYSUTCDATETIME())"
            ),
            "parameters": [
                str(uuid.uuid4()),
                "mesh.mirror",
                memory_id[:100],
                "vectormesh-memory",
                "fanout-mirror",
                SOURCE[:100],
                details_json,
            ],
        }
        try:
            result = self._get_fabric_binding().execute(
                entity=f"memory/{memory_id}",
                operation="sql.execute",
                payload=sql_payload,
                correlation_id=correlation_id,
                required=False,
            )
        except Exception as exc:
            self._emit_failure("fabric-proxy", str(exc), correlation_id)
            return {"configured": True, "ok": False, "error": str(exc)}
        if not result.get("ok"):
            error = str(result.get("error") or "fabric mirror rejected")
            self._emit_failure("fabric-proxy", error, correlation_id)
            return {
                "configured": True,
                "ok": False,
                "error": error,
                "correlationId": result.get("correlationId", correlation_id),
            }
        mirror_evidence = self._typed_mirror_row(
            entry=entry,
            memory_id=memory_id,
            lane=lane,
            sensitivity=sensitivity,
            text=text,
            plane_results=plane_results,
            correlation_id=correlation_id,
        )
        return {
            "configured": True,
            "ok": True,
            "lane": lane,
            "mirrorTable": mirror_evidence,
            "correlationId": result.get("correlationId", correlation_id),
            "result": result.get("result"),
        }

    def _fabric_lane(self, entry: Dict[str, Any], text: str) -> tuple:
        """Decide hash-only vs full-text for the fabric analytics mirror.

        The full-text lane opens ONLY when the memory carries an explicit
        sensitivity classification present in ``FABRIC_FULLTEXT_CLASSIFICATIONS``
        (comma-separated env, default ``operational-public,analytics-export``)
        and text is actually present. Everything else stays hash-only — the
        analytics estate never receives raw memory text by default.
        """
        metadata = entry.get("metadata")
        sensitivity = ""
        if isinstance(metadata, dict):
            sensitivity = (
                str(metadata.get("sensitivity") or metadata.get("classification") or "")
                .strip()
                .lower()
            )
        allowlist = {
            part.strip().lower()
            for part in (
                self._env.get("FABRIC_FULLTEXT_CLASSIFICATIONS")
                or "operational-public,analytics-export"
            ).split(",")
            if part.strip()
        }
        if sensitivity and sensitivity in allowlist and text:
            return "full-text", sensitivity
        return "hash-only", sensitivity or None

    def _typed_mirror_row(
        self,
        *,
        entry: Dict[str, Any],
        memory_id: str,
        lane: str,
        sensitivity: Optional[str],
        text: str,
        plane_results: List[Dict[str, Any]],
        correlation_id: str,
    ) -> Dict[str, Any]:
        """Insert the typed analytics mirror row into fabric.mesh_memory_mirror.

        Best-effort: the audit_events hash pointer (already written) is the
        evidence of record; this row is the analytics copy. If the table is
        not yet migrated the evidence says so honestly instead of failing the
        fan-out. Raw text is inserted only on the full-text lane — and is
        never copied into the evidence returned to callers either way.
        """
        plane_statuses = json.dumps(
            [
                {"plane": r.get("plane"), "synced": bool(r.get("synced"))}
                for r in plane_results
            ],
            sort_keys=True,
            separators=(",", ":"),
        )
        mirror_sql = {
            "sql": (
                "INSERT INTO [fabric].[mesh_memory_mirror] "
                "([memory_id], [kore_id], [kind], [instance_id], [text_sha256], "
                "[text_full], [sensitivity], [fabric_lane], [planes_synced], "
                "[planes_total], [plane_statuses_json], [correlation_id]) "
                "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)"
            ),
            "parameters": [
                memory_id[:100],
                str(entry.get("koreId") or "")[:128],
                str(entry.get("kind") or "")[:32],
                str(entry.get("instanceId") or "")[:128] or None,
                hashlib.sha256(text.encode("utf-8")).hexdigest(),
                text if lane == "full-text" else None,
                sensitivity,
                lane,
                sum(1 for r in plane_results if r.get("synced")),
                len(plane_results),
                plane_statuses,
                correlation_id[:64],
            ],
        }
        try:
            mirror_result = self._get_fabric_binding().execute(
                entity=f"memory/{memory_id}",
                operation="sql.execute",
                payload=mirror_sql,
                correlation_id=correlation_id,
                required=False,
            )
        except Exception as exc:
            return {"written": False, "reason": str(exc)[:160]}
        if not mirror_result.get("ok"):
            reason = str(mirror_result.get("error") or "mirror insert rejected")
            if "Invalid object name" in reason or "mesh_memory_mirror" in reason:
                reason = "mirror-table-not-migrated: " + reason
            return {"written": False, "reason": reason[:160]}
        return {"written": True, "lane": lane}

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
        fabric_mirror = self._fabric_mirror(entry, results, correlation_id)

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
                        "fabricMirror": {
                            "configured": bool(fabric_mirror.get("configured")),
                            "ok": bool(fabric_mirror.get("ok")),
                        },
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

        return {
            "correlationId": correlation_id,
            "synced": synced,
            "fabricMirror": fabric_mirror,
            "planes": results,
        }

    # -- monitoring ------------------------------------------------------- #
    def monitor(self) -> Dict[str, Any]:
        """Read-only health probe of every configured plane at its declared health path."""
        statuses: List[Dict[str, Any]] = []
        for p in PLANES:
            base = (self._env.get(p["env"]) or "").strip().rstrip("/")
            if not base:
                statuses.append({"plane": p["name"], "state": "not-configured"})
                continue
            try:
                res = self._health_transport(base + p["healthPath"], self._timeout)
                statuses.append({"plane": p["name"], "state": "up", "detail": res})
            except Exception as exc:
                statuses.append(
                    {"plane": p["name"], "state": "down", "error": str(exc)}
                )
        return {
            "fabricMirrorConfigured": bool(self._fabric_proxy),
            "lickSigned": bool(self._lick_key),
            "up": sum(1 for s in statuses if s["state"] == "up"),
            "down": sum(1 for s in statuses if s["state"] == "down"),
            "notConfigured": sum(1 for s in statuses if s["state"] == "not-configured"),
            "planes": statuses,
        }

    @staticmethod
    def _plane_evidence(result: Dict[str, Any]) -> Dict[str, Any]:
        """Project a plane result into safe operational evidence.

        Plane responses are deliberately not echoed: downstream services may
        include request material in their response bodies. The ingest API needs
        enough evidence to prove/disprove synchronization without becoming a
        memory-data side channel.
        """
        out = {
            "plane": result.get("plane"),
            "synced": bool(result.get("synced")),
        }
        for key in (
            "reason",
            "error",
            "anchorType",
            "externallyAnchored",
            "localAnchorOnly",
        ):
            value = result.get(key)
            if value is not None:
                out[key] = value if isinstance(value, bool) else str(value)[:240]
        return out

    @staticmethod
    def _fabric_evidence(result: Dict[str, Any]) -> Dict[str, Any]:
        fabric = result.get("fabricMirror") or {}
        out = {
            "configured": bool(fabric.get("configured")),
            "ok": bool(fabric.get("ok")),
        }
        for key in ("reason", "error", "correlationId", "lane"):
            value = fabric.get(key)
            if value is not None:
                out[key] = str(value)[:240]
        mirror_table = fabric.get("mirrorTable")
        if isinstance(mirror_table, dict):
            # already privacy-safe by construction: written flag + bounded
            # reason only — raw memory text is never present in either field.
            out["mirrorTable"] = {
                "written": bool(mirror_table.get("written")),
                **(
                    {"reason": str(mirror_table.get("reason"))[:240]}
                    if mirror_table.get("reason")
                    else {}
                ),
                **(
                    {"lane": str(mirror_table.get("lane"))[:32]}
                    if mirror_table.get("lane")
                    else {}
                ),
            }
        return out

    def fan_out_batch(
        self, entries: List[Dict[str, Any]], *, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Fan out a batch; returns sync totals plus privacy-safe plane evidence."""
        if not self.enabled:
            return {"enabled": False, "entries": 0, "totalSynced": 0}
        correlation_id = correlation_id or str(uuid.uuid4())
        total = 0
        results: List[Dict[str, Any]] = []
        for e in entries:
            result = self.fan_out(e, correlation_id=correlation_id)
            synced = int(result.get("synced") or 0)
            total += synced
            results.append(
                {
                    "memoryId": e.get("memoryId"),
                    "correlationId": result.get("correlationId", correlation_id),
                    "synced": synced,
                    "fabricMirror": self._fabric_evidence(result),
                    "planes": [
                        self._plane_evidence(r) for r in result.get("planes", [])
                    ],
                }
            )
        return {
            "enabled": True,
            "entries": len(entries),
            "totalSynced": total,
            "results": results,
        }
