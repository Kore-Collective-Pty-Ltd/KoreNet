"""
NEXUS Quantum Sovereign Mesh Fabric — global audit receiver service.

This is the *receiver* side of the NEXUS fabric plane: it accepts the
consolidated fan-out audit envelopes emitted by ``benjii_mesh_fanout.MeshFanout``
(``POST /api/v1/nexus/audit``) and records them into a **tamper-evident,
hash-chained global audit** (the NEXUS Quantum Global Audit).

Each audit record links the SHA-256 of the previous record, forming an
append-only chain that can be integrity-verified end to end. Durable when
``BENJII_NEXUS_AUDIT_PATH`` points at a persistent volume (atomic snapshot +
restore-on-boot, fail-closed).

No money, no customer data — this stores fan-out audit metadata only.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.NexusFabric")

SOURCE = "nexus-fabric"
INFRA_TOPIC = "korenet-infrastructure-errors"
_PERSIST_ENV = "BENJII_NEXUS_AUDIT_PATH"
GENESIS_HASH = "0" * 64


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_record(prev_hash: str, body: Dict[str, Any]) -> str:
    payload = prev_hash + json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class NexusFabric:
    """Thread-safe hash-chained global audit for cross-plane fan-out records."""

    def __init__(
        self,
        event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
        *,
        persist_path: Optional[str] = None,
    ) -> None:
        self._lock = threading.RLock()
        self._chain: List[Dict[str, Any]] = []
        self._events: List[Dict[str, Any]] = []
        self._event_sink = event_sink
        self._persist_path = (
            persist_path
            if persist_path is not None
            else (os.getenv(_PERSIST_ENV) or "").strip()
        ) or None
        if self._persist_path:
            self._rehydrate()

    # -- events ----------------------------------------------------------- #
    def _emit(
        self,
        event_type: str,
        *,
        correlation_id: str,
        severity: str = "LOW",
        data: Optional[Dict[str, Any]] = None,
        audit_topic: Optional[str] = None,
    ) -> Dict[str, Any]:
        event = {
            "eventType": event_type,
            "correlationId": correlation_id,
            "timestamp": _now_iso(),
            "source": SOURCE,
            "severity": severity,
            "auditTopic": audit_topic,
            "data": data or {},
        }
        with self._lock:
            self._events.append(event)
        logger.info(json.dumps(event))
        if self._event_sink is not None:
            try:
                self._event_sink(event)
            except Exception:  # pragma: no cover
                logger.exception("nexus-fabric event sink failed")
        return event

    def events(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._events)

    # -- anchor ----------------------------------------------------------- #
    def anchor(
        self, audit: Dict[str, Any], *, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Append a consolidated fan-out audit to the hash chain."""
        correlation_id = correlation_id or str(uuid.uuid4())
        audit_id = str(uuid.uuid4())
        now = _now_iso()
        with self._lock:
            prev_hash = self._chain[-1]["hash"] if self._chain else GENESIS_HASH
            body = {
                "auditId": audit_id,
                "correlationId": correlation_id,
                "receivedAt": now,
                "audit": audit,
                "prevHash": prev_hash,
            }
            record = {**body, "hash": _hash_record(prev_hash, body)}
            self._chain.append(record)
        self._persist()
        self._emit(
            "nexus.audit.anchored.v1",
            correlation_id=correlation_id,
            severity="LOW",
            data={"auditId": audit_id, "height": len(self._chain)},
        )
        return {
            "auditId": audit_id,
            "height": len(self._chain),
            "hash": record["hash"],
            "prevHash": record["prevHash"],
            "receivedAt": now,
        }

    # -- reads ------------------------------------------------------------ #
    def get(self, audit_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            for r in self._chain:
                if r["auditId"] == audit_id:
                    return dict(r)
        return None

    def list(self, *, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._chain[-limit:]][::-1]

    def verify_chain(self) -> Dict[str, Any]:
        """Verify the hash chain end to end (tamper-evidence)."""
        with self._lock:
            prev = GENESIS_HASH
            for i, r in enumerate(self._chain):
                if r["prevHash"] != prev:
                    return {
                        "valid": False,
                        "brokenAt": i,
                        "reason": "prevHash-mismatch",
                    }
                body = {
                    k: r[k]
                    for k in (
                        "auditId",
                        "correlationId",
                        "receivedAt",
                        "audit",
                        "prevHash",
                    )
                }
                if _hash_record(prev, body) != r["hash"]:
                    return {"valid": False, "brokenAt": i, "reason": "hash-mismatch"}
                prev = r["hash"]
            return {"valid": True, "height": len(self._chain), "headHash": prev}

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            total_planes_synced = sum(
                r["audit"].get("nexusAudit", {}).get("planesSynced", 0)
                for r in self._chain
            )
            head = self._chain[-1]["hash"] if self._chain else GENESIS_HASH
            return {
                "height": len(self._chain),
                "headHash": head,
                "totalPlanesSynced": total_planes_synced,
                "durable": bool(self._persist_path),
                "snapshotAt": _now_iso(),
            }

    # -- persistence ------------------------------------------------------ #
    def _persist(self) -> None:
        if not self._persist_path:
            return
        try:
            tmp = f"{self._persist_path}.tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(
                    {"version": 1, "chain": self._chain}, fh, separators=(",", ":")
                )
            os.replace(tmp, self._persist_path)
        except Exception as exc:  # fail-closed
            self._emit(
                "nexus.persist.failed",
                correlation_id=str(uuid.uuid4()),
                severity="HIGH",
                audit_topic=INFRA_TOPIC,
                data={"path": self._persist_path, "error": str(exc)},
            )

    def _rehydrate(self) -> None:
        if not self._persist_path or not os.path.exists(self._persist_path):
            return
        try:
            with open(self._persist_path, "r", encoding="utf-8") as fh:
                self._chain = list(json.load(fh).get("chain", []))
        except Exception as exc:  # fail-closed
            self._emit(
                "nexus.restore.failed",
                correlation_id=str(uuid.uuid4()),
                severity="HIGH",
                audit_topic=INFRA_TOPIC,
                data={"path": self._persist_path, "error": str(exc)},
            )
