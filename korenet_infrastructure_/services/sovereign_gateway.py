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
import os
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

from .shared_state_store import (
    interprocess_file_lock,
    read_json_state,
    write_json_state_atomic,
)

logger = logging.getLogger("KoreNet.SovereignGateway")

SOURCE = "sovereign-gateway"
COMPLIANCE_TOPIC = "korenet-compliance-errors"
_PERSIST_ENV = "SOVEREIGN_GATEWAY_STATE_PATH"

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
        self,
        event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
        *,
        persist_path: Optional[str] = None,
    ) -> None:
        self._lock = threading.RLock()
        self._mirrors: List[Dict[str, Any]] = []
        self._rejected = 0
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
                logger.exception("sovereign-gateway event sink failed")
        return event

    def events(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._events)

    # -- shared durable state --------------------------------------------- #
    def _snapshot_unlocked(self) -> Dict[str, Any]:
        return {
            "version": 1,
            "mirrors": [dict(m) for m in self._mirrors],
            "rejected": self._rejected,
            "snapshotAt": _now_iso(),
        }

    def snapshot(self) -> Dict[str, Any]:
        with self._read_tx():
            return self._snapshot_unlocked()

    def restore(self, snap: Dict[str, Any]) -> None:
        with self._lock:
            self._mirrors = [dict(m) for m in snap.get("mirrors", [])]
            self._rejected = int(snap.get("rejected", 0))

    def _refresh_unlocked(self) -> None:
        if not self._persist_path:
            return
        self.restore(
            read_json_state(
                self._persist_path,
                {"version": 1, "mirrors": [], "rejected": 0},
            )
        )

    def _write_unlocked(self) -> None:
        if self._persist_path:
            write_json_state_atomic(self._persist_path, self._snapshot_unlocked())

    @contextmanager
    def _read_tx(self) -> Iterator[None]:
        with self._lock:
            if not self._persist_path:
                yield
                return
            with interprocess_file_lock(self._persist_path):
                self._refresh_unlocked()
                yield

    @contextmanager
    def _write_tx(self) -> Iterator[None]:
        with self._lock:
            if not self._persist_path:
                yield
                return
            with interprocess_file_lock(self._persist_path):
                self._refresh_unlocked()
                before = self._snapshot_unlocked()
                try:
                    yield
                    self._write_unlocked()
                except Exception:
                    self.restore(before)
                    raise

    def _rehydrate(self) -> None:
        try:
            with self._read_tx():
                pass
            self._emit(
                "gateway.restored.v1",
                correlation_id=str(uuid.uuid4()),
                severity="LOW",
                data={"path": self._persist_path, "accepted": len(self._mirrors)},
            )
        except Exception as exc:
            self._emit(
                "gateway.restore.failed",
                correlation_id=str(uuid.uuid4()),
                severity="HIGH",
                audit_topic=COMPLIANCE_TOPIC,
                data={"path": self._persist_path, "error": str(exc)},
            )

    # -- mirror ----------------------------------------------------------- #
    def mirror(
        self, envelope: Dict[str, Any], *, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Validate + record a mirrored envelope. Fail-closed on invalid."""
        correlation_id = correlation_id or str(uuid.uuid4())
        ok, reason = validate_envelope(envelope)
        if not ok:
            with self._write_tx():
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
        with self._write_tx():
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
        with self._read_tx():
            for r in self._mirrors:
                if r["mirrorId"] == mirror_id:
                    return dict(r)
        return None

    def list(self, *, limit: int = 50) -> List[Dict[str, Any]]:
        with self._read_tx():
            return [dict(r) for r in self._mirrors[-limit:]][::-1]

    def stats(self) -> Dict[str, Any]:
        with self._read_tx():
            return {
                "accepted": len(self._mirrors),
                "rejected": self._rejected,
                "contributingKoreIds": sorted({m["koreId"] for m in self._mirrors}),
                "durable": bool(self._persist_path),
                "snapshotAt": _now_iso(),
            }
