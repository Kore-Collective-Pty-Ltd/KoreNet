"""
Sovereign Gateway — validated mirror receiver service.

This is the *receiver* side of the sovereign-gateway plane: it accepts memory
envelopes mirrored by ``benjii_mesh_fanout.MeshFanout``
(``POST /api/v1/gateway/mirror``), **re-validates** them at the boundary
(defence in depth — never trust the caller's stamp), and records accepted
mirrors. Invalid envelopes are refused (fail-closed) and never stored.

Validation contract (a memory envelope must carry):
  * a non-empty ``memoryId`` and ``koreId``,
  * a ``kind`` within the brain-memory taxonomy,
  * non-empty ``text``.

No money, no customer data — operational memory metadata only.
"""

from __future__ import annotations

import json
import logging
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger("KoreNet.SovereignGateway")

SOURCE = "sovereign-gateway"
COMPLIANCE_TOPIC = "korenet-compliance-errors"

MEMORY_KINDS = ("episodic", "semantic", "procedural", "economic", "collective")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def validate_envelope(env: Dict[str, Any]) -> Tuple[bool, str]:
    """Boundary validation of a memory envelope. Returns (ok, reason)."""
    if not isinstance(env, dict):
        return False, "not-an-object"
    if not env.get("memoryId"):
        return False, "missing-memoryId"
    if not env.get("koreId"):
        return False, "missing-koreId"
    if env.get("kind") not in MEMORY_KINDS:
        return False, "invalid-kind"
    if not str(env.get("text", "")).strip():
        return False, "empty-text"
    return True, "ok"


class SovereignGateway:
    """Thread-safe validated mirror store for the sovereign gateway plane."""

    def __init__(
        self, event_sink: Optional[Callable[[Dict[str, Any]], None]] = None
    ) -> None:
        self._lock = threading.RLock()
        self._mirrors: List[Dict[str, Any]] = []
        self._rejected = 0
        self._events: List[Dict[str, Any]] = []
        self._event_sink = event_sink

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
                logger.exception("sovereign-gateway event sink failed")
        return event

    def events(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._events)

    # -- mirror ----------------------------------------------------------- #
    def mirror(
        self, envelope: Dict[str, Any], *, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Validate + record a mirrored envelope. Fail-closed on invalid."""
        correlation_id = correlation_id or str(uuid.uuid4())
        ok, reason = validate_envelope(envelope)
        if not ok:
            with self._lock:
                self._rejected += 1
            self._emit(
                "gateway.mirror.rejected.v1",
                correlation_id=correlation_id,
                severity="MEDIUM",
                audit_topic=COMPLIANCE_TOPIC,
                data={"reason": reason, "memoryId": envelope.get("memoryId")},
            )
            return {"accepted": False, "reason": reason}

        mirror_id = str(uuid.uuid4())
        record = {
            "mirrorId": mirror_id,
            "memoryId": envelope.get("memoryId"),
            "koreId": envelope.get("koreId"),
            "kind": envelope.get("kind"),
            "text": envelope.get("text"),
            "metadata": envelope.get("metadata", {}),
            "mirroredAt": _now_iso(),
        }
        with self._lock:
            self._mirrors.append(record)
        self._emit(
            "gateway.mirror.accepted.v1",
            correlation_id=correlation_id,
            severity="LOW",
            data={"mirrorId": mirror_id, "memoryId": record["memoryId"]},
        )
        return {
            "accepted": True,
            "mirrorId": mirror_id,
            "mirroredAt": record["mirroredAt"],
        }

    # -- reads ------------------------------------------------------------ #
    def get(self, mirror_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            for r in self._mirrors:
                if r["mirrorId"] == mirror_id:
                    return dict(r)
        return None

    def list(self, *, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._mirrors[-limit:]][::-1]

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "accepted": len(self._mirrors),
                "rejected": self._rejected,
                "contributingKoreIds": sorted({m["koreId"] for m in self._mirrors}),
                "snapshotAt": _now_iso(),
            }
