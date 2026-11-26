"""Prime Continuity Kernel — durable execution over the registry.

The kernel turns approved missions into leased work items that survive process
death. Guarantees:

  * idempotent enqueue   — IdempotencyKey deduplicates; replays return the
                           original row, never a duplicate execution
  * fencing              — every lease bumps a token; stale writers are rejected
  * crash recovery       — sweep() requeues items whose lease expired
  * checkpoints          — append-only per item; a restarted worker resumes
                           from the latest seq, not from zero
  * bounded retries      — fail(retryable) requeues until maxAttempts, then
                           dead-letters with the full snapshot for triage
  * auditability         — every kernel mutation appends prime.AuditEvents and
                           emits the canonical KoreNet event envelope
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional, Tuple

import models
from events import EventPublisher, new_correlation_id


class KernelError(Exception):
    pass


class LeaseLost(KernelError):
    pass


class PrimeKernel:
    def __init__(self, store: Any, publisher: Optional[EventPublisher] = None):
        self._s = store
        self._pub = publisher

    def _audit(
        self,
        event_type: str,
        cid: str,
        actor: str,
        mission_id: Optional[str],
        work_item_id: Optional[str],
        payload: Dict[str, Any],
    ) -> None:
        self._s.append_audit(
            event_type, cid, actor, mission_id, work_item_id, payload, None
        )
        if self._pub is not None:
            self._pub.emit(
                event_type,
                cid,
                {"missionId": mission_id, "workItemId": work_item_id, **payload},
            )

    # ---------------------------------------------------------------- enqueue

    def enqueue(
        self, req: "models.EnqueueRequest", actor: str
    ) -> Tuple[Dict[str, Any], bool]:
        cid = req.correlationId or new_correlation_id()
        item, created = self._s.enqueue(
            req.missionId,
            req.workType,
            req.payload,
            req.idempotencyKey,
            req.priority,
            req.maxAttempts,
            cid,
        )
        if created:
            self._audit(
                "omegaprime.kernel.enqueued",
                cid,
                actor,
                req.missionId,
                item["workItemId"],
                {"workType": req.workType, "idempotencyKey": req.idempotencyKey},
            )
        return item, created

    def dispatch(
        self,
        mission_id: str,
        work_type: str,
        payload: Dict[str, Any],
        actor: str,
        idempotency_key: Optional[str] = None,
        priority: int = 50,
        max_attempts: int = 5,
    ) -> Tuple[Dict[str, Any], bool]:
        """Enqueue with a deterministic idempotency key derived from the
        mission — re-dispatching the same mission+workType is a no-op."""
        key = idempotency_key or f"{mission_id}:{work_type}"
        return self.enqueue(
            models.EnqueueRequest(
                missionId=mission_id,
                workType=work_type,
                payload=payload,
                idempotencyKey=key,
                priority=priority,
                maxAttempts=max_attempts,
                correlationId=new_correlation_id(),
            ),
            actor,
        )

    # ---------------------------------------------------------------- leasing

    def acquire(
        self, worker_id: str, work_types: Optional[List[str]], lease_seconds: int
    ) -> Optional[Dict[str, Any]]:
        item = self._s.acquire(worker_id, work_types, lease_seconds)
        if item is not None:
            self._audit(
                "omegaprime.kernel.leased",
                item["correlationId"],
                worker_id,
                item["missionId"],
                item["workItemId"],
                {"fencingToken": item["fencingToken"], "attempt": item["attempts"]},
            )
        return item

    def heartbeat(self, req: "models.HeartbeatRequest") -> bool:
        try:
            ok = self._s.heartbeat_lease(
                req.workerId, req.workItemId, req.fencingToken, req.leaseSeconds
            )
        except Exception as exc:
            raise LeaseLost(str(exc))
        if not ok:
            raise LeaseLost(f"heartbeat rejected for {req.workItemId}")
        return True

    # ------------------------------------------------------------- checkpoints

    def checkpoint(self, work_item_id: str, req: "models.CheckpointRequest") -> int:
        try:
            seq = self._s.write_checkpoint(
                work_item_id, req.workerId, req.fencingToken, req.state
            )
        except Exception as exc:
            raise LeaseLost(str(exc))
        item = self._s.get_work_item(work_item_id)
        self._audit(
            "omegaprime.kernel.checkpoint",
            (item or {}).get("correlationId") or new_correlation_id(),
            req.workerId,
            (item or {}).get("missionId"),
            work_item_id,
            {"seq": seq},
        )
        return seq

    def latest_checkpoint(self, work_item_id: str) -> Optional[Dict[str, Any]]:
        return self._s.latest_checkpoint(work_item_id)

    # --------------------------------------------------------------- outcomes

    def complete(
        self, work_item_id: str, req: "models.CompleteRequest"
    ) -> Dict[str, Any]:
        try:
            self._s.complete_work(
                req.workerId, work_item_id, req.fencingToken, req.result
            )
        except Exception as exc:
            raise LeaseLost(str(exc))
        item = self._s.get_work_item(work_item_id)
        self._audit(
            "omegaprime.kernel.completed",
            (item or {}).get("correlationId") or new_correlation_id(),
            req.workerId,
            (item or {}).get("missionId"),
            work_item_id,
            {"result": req.result or {}},
        )
        return item or {}

    def fail(self, work_item_id: str, req: "models.FailRequest") -> str:
        prior = self._s.get_work_item(work_item_id) or {}
        cid = prior.get("correlationId") or new_correlation_id()
        try:
            outcome = self._s.fail_work(
                req.workerId,
                work_item_id,
                req.fencingToken,
                req.error,
                req.retryable,
                cid,
            )
        except Exception as exc:
            raise LeaseLost(str(exc))
        item = self._s.get_work_item(work_item_id)
        self._audit(
            (
                "omegaprime.kernel.dead_lettered"
                if outcome == "DEAD_LETTERED"
                else "omegaprime.kernel.requeued"
            ),
            (item or {}).get("correlationId") or new_correlation_id(),
            req.workerId,
            (item or {}).get("missionId"),
            work_item_id,
            {"error": req.error, "outcome": outcome},
        )
        return outcome

    # --------------------------------------------------------------- recovery

    def sweep(self, actor: str = "kernel-sweeper") -> List[str]:
        """Requeue expired leases (dead workers) and dead-letter exhausted ones.
        Called on worker startup and periodically by the service."""
        requeued = self._s.sweep_expired()
        if requeued:
            self._audit(
                "omegaprime.kernel.sweep",
                new_correlation_id(),
                actor,
                None,
                None,
                {"recovered": requeued},
            )
        return requeued

    # ----------------------------------------------------------------- workers

    def register_worker(self, req: "models.WorkerRegisterRequest") -> Dict[str, Any]:
        w = self._s.register_worker(req.model_dump())
        self._audit(
            "omegaprime.kernel.worker.registered",
            new_correlation_id(),
            req.workerId,
            None,
            None,
            {"workerKind": req.workerKind},
        )
        return w

    def worker_heartbeat(self, worker_id: str) -> bool:
        return self._s.worker_heartbeat(worker_id)

    # ------------------------------------------------------------------ reads

    def list_work_items(
        self, status: Optional[str] = None, mission_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        return self._s.list_work_items(status, mission_id)

    def list_dead_letters(self) -> List[Dict[str, Any]]:
        return self._s.list_dead_letters()

    def list_workers(self) -> List[Dict[str, Any]]:
        return self._s.list_workers()
