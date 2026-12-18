"""
Benjii Twin Federation — peer-instance registration + alignment plane.

Implements the Benjii Prime doctrine's "single-authority control plane
(``services/benjii-prime``, ``SINGLE_AUTHORITY``) that other Benjii instances
register with and align to". Other running Benjii instances (a "twin" of the
prime) **connect in** here to:

  * register their operational identity (instanceId / endpoint / version / posture),
  * present a **compulsory KoreID** (no KoreID -> quarantined, never aligned),
  * send heartbeats so the prime tracks liveness + drift,
  * receive an alignment record binding them to the single authority.

This carries only *operational instance metadata* — never customer PII, money,
or settlement data — so it is doctrine-compliant "real data" (the instances'
own state), not the isolated synthetic data-twin. It moves no money and takes
no irreversible action; live LICK/JWT identity minting remains a gated
operation performed elsewhere.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterator, List, Optional

from .shared_state_store import (
    interprocess_file_lock,
    read_json_state,
    write_json_state_atomic,
)

logger = logging.getLogger("KoreNet.BenjiiTwinFederation")

SOURCE = "benjii-twin-federation"
COMPLIANCE_TOPIC = "korenet-compliance-errors"
_PERSIST_ENV = "BENJII_TWIN_FEDERATION_STATE_PATH"

# Single-authority prime this plane aligns instances to.
PRIME_AUTHORITY = "benjii-prime"
SINGLE_AUTHORITY_MODE = "SINGLE_AUTHORITY"

# Compulsory KoreID: accept a UUID or a KID-/KOREID- prefixed token. Anything
# else is quarantined (recorded for audit, never aligned).
_KOREID_RE = re.compile(
    r"^(KID-|KOREID-)[A-Za-z0-9_-]{6,}$"
    r"|^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


class InstanceState:
    ALIGNED = "ALIGNED"
    QUARANTINED = "QUARANTINED"  # registered but KoreID invalid -> not aligned
    DEREGISTERED = "DEREGISTERED"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def is_valid_koreid(kore_id: Optional[str]) -> bool:
    return bool(kore_id) and bool(_KOREID_RE.match(kore_id.strip()))


class BenjiiTwinFederation:
    """Thread-safe registry of Benjii twin instances aligned to the prime.

    Fail-closed on KoreID: an instance with no/invalid KoreID is recorded as
    QUARANTINED and a ``koreid.policy.violation`` event is emitted; it is never
    marked ALIGNED. Every mutation emits a structured event.
    """

    def __init__(
        self,
        event_sink: Optional[Callable[[Dict[str, Any]], None]] = None,
        *,
        persist_path: Optional[str] = None,
    ) -> None:
        self._lock = threading.RLock()
        self._instances: Dict[str, Dict[str, Any]] = {}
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
            except Exception:  # pragma: no cover - sink must never break the flow
                logger.exception("benjii-twin federation event sink failed")
        return event

    def events(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._events)

    # -- shared durable state --------------------------------------------- #
    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "version": 1,
                "instances": {
                    key: dict(value) for key, value in self._instances.items()
                },
                "snapshotAt": _now_iso(),
            }

    def restore(self, snap: Dict[str, Any]) -> None:
        with self._lock:
            instances = snap.get("instances", {})
            self._instances = {
                str(key): dict(value)
                for key, value in instances.items()
                if isinstance(value, dict)
            }

    def _refresh_unlocked(self) -> None:
        if not self._persist_path:
            return
        self.restore(
            read_json_state(self._persist_path, {"version": 1, "instances": {}})
        )

    def _write_unlocked(self) -> None:
        if self._persist_path:
            write_json_state_atomic(self._persist_path, self.snapshot())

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
                before = self.snapshot()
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
                "benjii.twin.federation.restored.v1",
                correlation_id=str(uuid.uuid4()),
                severity="LOW",
                data={
                    "path": self._persist_path,
                    "instances": len(self._instances),
                },
            )
        except Exception as exc:
            self._emit(
                "benjii.twin.federation.restore.failed",
                correlation_id=str(uuid.uuid4()),
                severity="HIGH",
                audit_topic=COMPLIANCE_TOPIC,
                data={"path": self._persist_path, "error": str(exc)},
            )

    # -- registration ----------------------------------------------------- #
    def register(
        self,
        *,
        instance_id: str,
        endpoint: str,
        kore_id: Optional[str],
        version: str = "unknown",
        posture: str = "quantum-sovereign",
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Register (or re-register) a Benjii twin instance and align it.

        KoreID is compulsory: an invalid/missing KoreID quarantines the instance
        (recorded, alerted) instead of aligning it. Returns the instance record.
        """
        correlation_id = correlation_id or str(uuid.uuid4())
        if not instance_id or not instance_id.strip():
            raise ValueError("instance_id is required")
        if not endpoint or not endpoint.strip():
            raise ValueError("endpoint is required")

        valid = is_valid_koreid(kore_id)
        state = InstanceState.ALIGNED if valid else InstanceState.QUARANTINED
        now = _now_iso()
        record = {
            "instanceId": instance_id,
            "endpoint": endpoint,
            "koreId": kore_id if valid else None,
            "koreIdValid": valid,
            "version": version,
            "posture": posture,
            "state": state,
            "alignedTo": PRIME_AUTHORITY if valid else None,
            "authorityMode": SINGLE_AUTHORITY_MODE,
            "registeredAt": now,
            "lastHeartbeat": now,
        }
        with self._write_tx():
            self._instances[instance_id] = record

        if valid:
            self._emit(
                "korenet.benjii.twin.registered.v1",
                correlation_id=correlation_id,
                severity="LOW",
                data={"instanceId": instance_id, "alignedTo": PRIME_AUTHORITY},
            )
        else:
            # Fail-closed: quarantined, not aligned; compliance alert per doctrine.
            self._emit(
                "koreid.policy.violation",
                correlation_id=correlation_id,
                severity="MEDIUM",
                audit_topic=COMPLIANCE_TOPIC,
                data={"instanceId": instance_id, "reason": "missing-or-invalid-koreid"},
            )
        return dict(record)

    # -- heartbeat -------------------------------------------------------- #
    def heartbeat(
        self,
        instance_id: str,
        *,
        state_summary: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record a liveness/state heartbeat for an aligned instance."""
        correlation_id = correlation_id or str(uuid.uuid4())
        with self._write_tx():
            rec = self._instances.get(instance_id)
            if rec is None:
                raise KeyError(f"instance '{instance_id}' not registered")
            rec["lastHeartbeat"] = _now_iso()
            if state_summary is not None:
                rec["stateSummary"] = state_summary
            record = dict(rec)

        self._emit(
            "korenet.benjii.twin.heartbeat.v1",
            correlation_id=correlation_id,
            severity="LOW",
            data={"instanceId": instance_id, "state": record["state"]},
        )
        return record

    # -- reads ------------------------------------------------------------ #
    def get(self, instance_id: str) -> Optional[Dict[str, Any]]:
        with self._read_tx():
            rec = self._instances.get(instance_id)
            return dict(rec) if rec else None

    def list(self) -> List[Dict[str, Any]]:
        with self._read_tx():
            return [dict(r) for r in self._instances.values()]

    def alignment_snapshot(self) -> Dict[str, Any]:
        """Summary of the federation: how many instances are aligned vs quarantined."""
        with self._read_tx():
            recs = list(self._instances.values())
        aligned = [r["instanceId"] for r in recs if r["state"] == InstanceState.ALIGNED]
        quarantined = [
            r["instanceId"] for r in recs if r["state"] == InstanceState.QUARANTINED
        ]
        return {
            "authority": PRIME_AUTHORITY,
            "authorityMode": SINGLE_AUTHORITY_MODE,
            "total": len(recs),
            "aligned": aligned,
            "quarantined": quarantined,
            "snapshotAt": _now_iso(),
        }

    # -- deregister ------------------------------------------------------- #
    def deregister(
        self, instance_id: str, *, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        correlation_id = correlation_id or str(uuid.uuid4())
        with self._write_tx():
            rec = self._instances.get(instance_id)
            if rec is None:
                raise KeyError(f"instance '{instance_id}' not registered")
            rec["state"] = InstanceState.DEREGISTERED
            rec["alignedTo"] = None
            rec["deregisteredAt"] = _now_iso()
            record = dict(rec)

        self._emit(
            "korenet.benjii.twin.deregistered.v1",
            correlation_id=correlation_id,
            severity="LOW",
            data={"instanceId": instance_id},
        )
        return record
