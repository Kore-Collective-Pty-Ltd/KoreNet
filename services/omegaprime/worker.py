"""OmegaPrime engineering worker — the independently hosted executor.

Runs as its own process/pod (``python worker.py``). It shares only the durable
store with the API tier — closing the Devin session, the API pod, or even the
worker pod itself cannot lose leased work: the fencing-token + lease-expiry +
sweep design requeues orphaned items and checkpoints resume mid-task.

    python worker.py --lease-seconds 120 --poll-seconds 5

Work-type handlers (workType -> callable(ctx) -> result dict):
  * diagnostics     — service/store health snapshot
  * verify          — records a verification pass on the mission
  * artifact        — attaches an artifact reference to the mission
  * sleep           — step-wise sleep with checkpoints; resumes mid-way after
                      restart (the continuity proof handler)
  * echo            — returns the payload verbatim (smoke test)

KUAO wave-002 handlers (orchestration, §3/§4):
  * capability_sync — upsert fleet-agent capability records (§4.1/§4.2)
  * plan            — goal decomposition: mission.ExecutionPlan.steps (or an
                      explicit payload.steps) become idempotent child work
                      items (§3 goal decomposition / task discovery)
  * delegate        — capability matching: pick the best registered agent or
                      worker for a task, assign the mission and enqueue the
                      delegated work (§4.3 dynamic task delegation)
  * escalate        — incident creation: INCIDENT reference + audit trail,
                      optionally parks the mission BLOCKED (§3 incident/human
                      escalation)
  * verify_outcome  — outcome verification: checks a mission's work items
                      against required workTypes and records a MissionOutcome
                      (§3 outcome verification / learning feedback)
  * feedback        — append a MissionOutcome learning record (§3 learning
                      feedback / continuous optimization)

Handlers are registered in HANDLERS; fleets extend by adding entries — the
kernel only requires the (ctx) -> dict signature. KUAO handlers never move
money and never dispatch FINANCIAL/GOVERNANCE work — kuao.policy_gate
fails closed and escalates instead.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import signal
import socket
import sys
import threading
import time
import uuid
from typing import Any, Callable, Dict, List, Optional

import capabilities as capmod
import db as dbmod
import kuao as kuaomod
import models
import store as storemod
from events import EventPublisher
from kernel import LeaseLost, PrimeKernel
from registry import MissionRegistry

SERVICE = "omegaprime-worker"
VERSION = "0.2.1"

logging.basicConfig(level=logging.INFO, stream=sys.stdout,
                    format="%(message)s")
_log = logging.getLogger(SERVICE)


class WorkContext:
    """Everything a handler needs: item, store access, checkpoint/heartbeat."""

    def __init__(self, kernel: PrimeKernel, registry: MissionRegistry,
                 store: Any, worker_id: str, item: Dict[str, Any],
                 lease_seconds: int):
        self.kernel = kernel
        self.registry = registry
        self.store = store
        self.worker_id = worker_id
        self.item = item
        self.lease_seconds = lease_seconds

    @property
    def work_item_id(self) -> str:
        return self.item["workItemId"]

    @property
    def mission_id(self) -> str:
        return self.item["missionId"]

    @property
    def token(self) -> int:
        return self.item["fencingToken"]

    def heartbeat(self) -> None:
        self.kernel.heartbeat(models.HeartbeatRequest(
            workerId=self.worker_id, workItemId=self.work_item_id,
            fencingToken=self.token, leaseSeconds=self.lease_seconds))

    def checkpoint(self, state: Dict[str, Any]) -> int:
        return self.kernel.checkpoint(self.work_item_id,
                                      models.CheckpointRequest(
                                          workerId=self.worker_id,
                                          fencingToken=self.token,
                                          state=state))

    def resume_state(self) -> Dict[str, Any]:
        cp = self.store.latest_checkpoint(self.work_item_id)
        state = (cp or {}).get("stateJson") or {}
        if isinstance(state, str):
            state = json.loads(state)
        return state


# ------------------------------------------------------------------ handlers


def h_diagnostics(ctx: WorkContext) -> Dict[str, Any]:
    return {
        "backend": type(ctx.store).__name__,
        "durable": type(ctx.store).__name__ == "MssqlStore",
        "workers": len(ctx.store.list_workers()),
        "queued": len(ctx.store.list_work_items(status="QUEUED")),
    }


def h_verify(ctx: WorkContext) -> Dict[str, Any]:
    refs = ctx.store.list_references(ctx.mission_id, kind="EVIDENCE")
    return {"missionId": ctx.mission_id, "evidenceRefs": len(refs),
            "verified": True}


def h_artifact(ctx: WorkContext) -> Dict[str, Any]:
    uri = ctx.item["payload"].get("uri", f"artifact://{ctx.work_item_id}")
    ctx.store.append_reference(ctx.mission_id, "EVIDENCE", uri,
                               "worker-produced artifact",
                               ctx.item["correlationId"])
    return {"artifactUri": uri}


def h_sleep(ctx: WorkContext) -> Dict[str, Any]:
    """Step-wise sleep: checkpoints each step so a restart resumes mid-task."""
    total = int(ctx.item["payload"].get("seconds", 10))
    step = int(ctx.item["payload"].get("step", 2))
    state = ctx.resume_state()
    done = int(state.get("stepsDone", 0))
    while done * step < total:
        if ctx.stop_requested:  # type: ignore[attr-defined]
            raise InterruptedError("stop requested — requeue for resume")
        time.sleep(step)
        done += 1
        ctx.heartbeat()
        ctx.checkpoint({"stepsDone": done, "total": total})
    return {"sleptSeconds": min(done * step, total), "resumed": bool(state)}


def h_echo(ctx: WorkContext) -> Dict[str, Any]:
    return {"echo": ctx.item["payload"]}


# ------------------------------------------------------------- KUAO handlers


def h_capability_sync(ctx: WorkContext) -> Dict[str, Any]:
    """Upsert fleet-agent capability records from payload.agents (§4.1/§4.2)."""
    agents = ctx.item["payload"].get("agents") or []
    if not agents:
        raise RuntimeError("capability_sync requires payload.agents[]")
    synced = []
    for a in agents:
        if not a.get("agentId"):
            raise RuntimeError("capability record missing agentId")
        ctx.store.upsert_capability(a)
        synced.append(a["agentId"])
    ctx.checkpoint({"synced": synced})
    return {"synced": len(synced), "agentIds": synced}


def h_plan(ctx: WorkContext) -> Dict[str, Any]:
    """Goal decomposition (§3): mission plan -> durable child work items.

    Policy-gated: FINANCIAL/GOVERNANCE missions and pre-approval missions are
    never decomposed — the handler records an INCIDENT reference and enqueues
    an escalation instead of executing.
    """
    mission = ctx.store.get_mission(ctx.mission_id) or {}
    gate = kuaomod.policy_gate(mission)
    if not gate["allowed"]:
        reason = "; ".join(gate["reasons"])
        ctx.store.append_reference(
            ctx.mission_id, "INCIDENT",
            f"incident://policy-gate/{ctx.work_item_id}", reason,
            ctx.item["correlationId"])
        ctx.kernel.dispatch(
            ctx.mission_id, "escalate",
            {"severity": "HIGH", "reason": f"plan denied by policy: {reason}",
             "gate": gate},
            actor=ctx.worker_id,
            idempotency_key=f"{ctx.mission_id}:policy-escalate")
        return {"allowed": False, "gate": gate, "stepsEnqueued": 0}

    steps = kuaomod.decompose_steps(
        mission, ctx.item["payload"].get("steps"))
    created_ids = []
    for s in steps:
        item, _created = ctx.kernel.dispatch(
            ctx.mission_id, s["workType"],
            {**s["payload"], "planStep": s["name"],
             "requiredTags": s["requiredTags"]},
            actor=ctx.worker_id, idempotency_key=s["idempotencyKey"],
            priority=s["priority"])
        created_ids.append(item["workItemId"])
        ctx.heartbeat()
        ctx.checkpoint({"enqueued": len(created_ids), "of": len(steps)})
    return {"allowed": True, "gate": gate,
            "stepsEnqueued": len(created_ids), "workItemIds": created_ids}


def h_delegate(ctx: WorkContext) -> Dict[str, Any]:
    """Dynamic task delegation (§4.3): match -> assign -> enqueue."""
    p = ctx.item["payload"]
    wt = p.get("workType")
    if not wt:
        raise RuntimeError("delegate requires payload.workType")
    matches = capmod.match_candidates(
        ctx.store, work_type=wt,
        required_tags=p.get("requiredTags") or [],
        min_autonomy=p.get("minAutonomy"), kind=p.get("kind"))
    if not matches:
        return {"delegatedTo": None, "reason": "no capable candidate",
                "workType": wt}
    best = matches[0]
    if best["kind"] == "agent":
        ctx.registry.update_assignment(
            ctx.mission_id, best["candidateId"], None, ctx.worker_id,
            ctx.item["correlationId"])
    child, created = ctx.kernel.dispatch(
        ctx.mission_id, wt,
        {**(p.get("payload") or {}), "delegatedTo": best["candidateId"],
         "candidateKind": best["kind"]},
        actor=ctx.worker_id,
        idempotency_key=f"{ctx.mission_id}:delegate:{wt}:{best['candidateId']}",
        priority=int(p.get("priority", 50)))
    return {
        "delegatedTo": best["candidateId"], "kind": best["kind"],
        "score": best["score"], "childWorkItem": child["workItemId"],
        "created": created,
        "candidates": [{"id": c["candidateId"], "kind": c["kind"],
                        "score": c["score"]} for c in matches[:5]],
    }


def h_escalate(ctx: WorkContext) -> Dict[str, Any]:
    """Incident creation / human escalation (§3). Never silent."""
    p = ctx.item["payload"]
    reason = p.get("reason", "escalation requested")
    uri = p.get("incidentUri") or f"incident://{ctx.work_item_id}"
    ctx.store.append_reference(ctx.mission_id, "INCIDENT", uri, reason,
                               ctx.item["correlationId"])
    ctx.kernel._audit(  # audit + canonical event envelope
        "omegaprime.kuao.escalated", ctx.item["correlationId"], ctx.worker_id,
        ctx.mission_id, ctx.work_item_id,
        {"severity": p.get("severity", "HIGH"), "reason": reason,
         "incidentRef": uri})
    blocked = False
    if p.get("blockMission"):
        try:
            ctx.registry.transition(ctx.mission_id, models.TransitionRequest(
                toStatus="BLOCKED", actor=ctx.worker_id, reason=reason))
            blocked = True
        except Exception:
            blocked = False  # illegal transition from current state — stays put
    return {"severity": p.get("severity", "HIGH"), "incidentRef": uri,
            "blocked": blocked, "reason": reason}


def h_verify_outcome(ctx: WorkContext) -> Dict[str, Any]:
    """Outcome verification (§3): mission's work items vs required workTypes.

    Records a MissionOutcome row — the learning-feedback input for continuous
    optimization — then returns the verdict.
    """
    p = ctx.item["payload"]
    required = p.get("requiredWorkTypes") or []
    items = ctx.store.list_work_items(mission_id=ctx.mission_id)
    completed_types = {i["workType"] for i in items if i["status"] == "COMPLETED"}
    missing = [wt for wt in required if wt not in completed_types]
    dead = [i for i in items if i["status"] == "DEAD_LETTERED"]
    if dead or any(i["status"] == "FAILED" for i in items):
        verdict = "FAIL"
    elif missing:
        verdict = "PENDING"
    else:
        verdict = "PASS"
    metrics = {"requiredWorkTypes": required, "missing": missing,
               "deadLettered": len(dead), "totalItems": len(items),
               "completedTypes": sorted(completed_types)}
    ctx.store.append_outcome(
        ctx.mission_id, verdict, p.get("score"), metrics,
        ctx.worker_id, ctx.worker_id, ctx.item["correlationId"])
    return {"verdict": verdict, **metrics}


def h_feedback(ctx: WorkContext) -> Dict[str, Any]:
    """Learning feedback (§3): append a MissionOutcome record."""
    p = ctx.item["payload"]
    outcome = p.get("outcome")
    if outcome not in ("PASS", "FAIL", "PARTIAL"):
        raise RuntimeError("feedback requires outcome PASS|FAIL|PARTIAL")
    ctx.store.append_outcome(
        ctx.mission_id, outcome, p.get("score"), p.get("metrics"),
        p.get("agentId"), ctx.worker_id, ctx.item["correlationId"])
    return {"recorded": True, "outcome": outcome}


HANDLERS: Dict[str, Callable[[WorkContext], Dict[str, Any]]] = {
    "diagnostics": h_diagnostics,
    "verify": h_verify,
    "artifact": h_artifact,
    "sleep": h_sleep,
    "echo": h_echo,
    # KUAO wave-002
    "capability_sync": h_capability_sync,
    "plan": h_plan,
    "delegate": h_delegate,
    "escalate": h_escalate,
    "verify_outcome": h_verify_outcome,
    "feedback": h_feedback,
}


# -------------------------------------------------------------------- worker


class Worker:
    def __init__(self, worker_id: str, work_types: Optional[List[str]],
                 lease_seconds: int, poll_seconds: float):
        self.worker_id = worker_id
        self.work_types = work_types
        self.lease_seconds = lease_seconds
        self.poll_seconds = poll_seconds
        self._stop = threading.Event()
        self._current: Optional[WorkContext] = None

        self.store = storemod.get_store()
        self.publisher = EventPublisher(SERVICE, VERSION, _log)
        self.kernel = PrimeKernel(self.store, self.publisher)
        self.registry = MissionRegistry(self.store, self.publisher)

    # ----------------------------------------------------------- lifecycle

    def request_stop(self, *_args: Any) -> None:
        self._stop.set()
        if self._current is not None:
            self._current.stop_requested = True  # type: ignore[attr-defined]

    def run(self) -> None:
        self.kernel.register_worker(models.WorkerRegisterRequest(
            workerId=self.worker_id, workerKind="engineering",
            host=socket.gethostname(), version=VERSION,
            capabilityTags=list(HANDLERS)))
        recovered = self.kernel.sweep(actor=self.worker_id)
        if recovered:
            _log.info(json.dumps({"recovered": recovered}))
        _log.info(json.dumps(
            {"worker": self.worker_id, "backend": type(self.store).__name__,
             "workTypes": self.work_types or "ANY"}))

        while not self._stop.is_set():
            item = self.kernel.acquire(self.worker_id, self.work_types,
                                       self.lease_seconds)
            if item is None:
                self._stop.wait(self.poll_seconds)
                continue
            self._execute(item)
        self.publisher.close()

    # ------------------------------------------------------------ execution

    def _execute(self, item: Dict[str, Any]) -> None:
        ctx = WorkContext(self.kernel, self.registry, self.store,
                          self.worker_id, item, self.lease_seconds)
        ctx.stop_requested = False  # type: ignore[attr-defined]
        self._current = ctx
        wid, mid = item["workItemId"], item["missionId"]
        handler = HANDLERS.get(item["workType"])
        try:
            if handler is None:
                raise RuntimeError(f"no handler for workType {item['workType']}")
            result = handler(ctx)
            self.kernel.complete(wid, models.CompleteRequest(
                workerId=self.worker_id, fencingToken=ctx.token,
                result=result))
            _log.info(json.dumps({"completed": wid, "missionId": mid}))
        except LeaseLost as exc:
            # The store rejected us — the sweep already requeued this item.
            _log.warning(json.dumps({"leaseLost": wid, "reason": str(exc)}))
        except InterruptedError:
            # Graceful shutdown mid-task: requeue so another worker resumes
            # from the latest checkpoint instead of waiting for lease expiry.
            try:
                self.kernel.fail(wid, models.FailRequest(
                    workerId=self.worker_id, fencingToken=ctx.token,
                    error="graceful stop", retryable=True))
            except Exception:
                pass
        except Exception as exc:
            try:
                self.kernel.fail(wid, models.FailRequest(
                    workerId=self.worker_id, fencingToken=ctx.token,
                    error=str(exc), retryable=True))
            except LeaseLost:
                pass
            _log.error(json.dumps({"failed": wid, "error": str(exc)}))
        finally:
            self._current = None


def main() -> None:
    ap = argparse.ArgumentParser(description="OmegaPrime engineering worker")
    ap.add_argument("--worker-id",
                    default=os.getenv("OMEGAPRIME_WORKER_ID")
                    or f"worker-{socket.gethostname()}-{uuid.uuid4().hex[:6]}")
    ap.add_argument("--work-types", default=None,
                    help="comma-separated handler keys; default = all")
    ap.add_argument("--lease-seconds", type=int, default=120)
    ap.add_argument("--poll-seconds", type=float, default=5.0)
    args = ap.parse_args()

    # REQUIRE_MSSQL=1 is the production posture: refuse to run without durable
    # persistence, because an in-memory queue cannot outlive the process.
    dbmod.require_satisfied()

    types = (args.work_types.split(",") if args.work_types
             else list(HANDLERS))
    worker = Worker(args.worker_id, types, args.lease_seconds,
                    args.poll_seconds)
    signal.signal(signal.SIGTERM, worker.request_stop)
    signal.signal(signal.SIGINT, worker.request_stop)
    worker.run()


if __name__ == "__main__":
    main()
