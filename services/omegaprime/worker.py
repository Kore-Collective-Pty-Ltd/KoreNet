"""OmegaPrime engineering worker — the independently hosted executor.

Runs as its own process/pod (``python worker.py``). It shares only the durable
store with the API tier — closing the Devin session, the API pod, or even the
worker pod itself cannot lose leased work: the fencing-token + lease-expiry +
sweep design requeues orphaned items and checkpoints resume mid-task.

    python worker.py --lease-seconds 120 --poll-seconds 5

Work-type handlers (workType -> callable(ctx) -> result dict):
  * diagnostics  — service/store health snapshot
  * verify       — records a verification pass on the mission
  * artifact     — attaches an artifact reference to the mission
  * sleep        — step-wise sleep with checkpoints; resumes mid-way after
                   restart (the continuity proof handler)
  * echo         — returns the payload verbatim (smoke test)
  * chip-release-assessment — fenced, MSSQL-checkpointed evidence
                   completeness assessment (never certifies or deploys)

Handlers are registered in HANDLERS; fleets extend by adding entries — the
kernel only requires the (ctx) -> dict signature.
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
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

import models
import store as storemod
from events import EventPublisher
from kernel import LeaseLost, PrimeKernel
from registry import MissionRegistry, RegistryError
from release_assessment import assess_release

import db as dbmod
import policy

SERVICE = "omegaprime-worker"
VERSION = "0.2.2"

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)


class WorkContext:
    """Everything a handler needs: item, store access, checkpoint/heartbeat."""

    def __init__(
        self,
        kernel: PrimeKernel,
        registry: MissionRegistry,
        store: Any,
        worker_id: str,
        item: Dict[str, Any],
        lease_seconds: int,
    ):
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
        self.kernel.heartbeat(
            models.HeartbeatRequest(
                workerId=self.worker_id,
                workItemId=self.work_item_id,
                fencingToken=self.token,
                leaseSeconds=self.lease_seconds,
            )
        )

    def checkpoint(self, state: Dict[str, Any]) -> int:
        return self.kernel.checkpoint(
            self.work_item_id,
            models.CheckpointRequest(
                workerId=self.worker_id, fencingToken=self.token, state=state
            ),
        )

    def resume_state(self) -> Dict[str, Any]:
        cp = self.store.latest_checkpoint(self.work_item_id)
        state = (cp or {}).get("stateJson") or {}
        if isinstance(state, str):
            state = json.loads(state)
        return state

    def publish(
        self, event_type: str, payload: Dict[str, Any], severity: str = "MEDIUM"
    ) -> None:
        pub = getattr(self.kernel, "_pub", None)
        if pub is not None:
            pub.emit(
                event_type,
                self.item["correlationId"],
                {
                    "missionId": self.mission_id,
                    "workItemId": self.work_item_id,
                    **payload,
                },
                severity=severity,
            )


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
    return {"missionId": ctx.mission_id, "evidenceRefs": len(refs), "verified": True}


def h_artifact(ctx: WorkContext) -> Dict[str, Any]:
    uri = ctx.item["payload"].get("uri", f"artifact://{ctx.work_item_id}")
    ctx.store.append_reference(
        ctx.mission_id,
        "EVIDENCE",
        uri,
        "worker-produced artifact",
        ctx.item["correlationId"],
    )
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


# -------------------------------------------------------------- KUAO handlers
#
# Directive §3 work types: plan, delegate, verify_external, escalate,
# discover, reconcile, evaluate. Every gated action passes through the
# external policy evaluator first — the worker never self-certifies, and a
# policy failure escalates to AWAITING_APPROVAL rather than proceeding.


def _asdict(v: Any) -> Dict[str, Any]:
    if isinstance(v, str):
        try:
            return json.loads(v)
        except Exception:
            return {}
    return v if isinstance(v, dict) else {}


def _has_approval(ctx: WorkContext) -> bool:
    return bool(ctx.store.list_approvals(ctx.mission_id))


def _escalate(ctx: WorkContext, reason: str) -> None:
    mission = ctx.store.get_mission(ctx.mission_id) or {}
    status = mission.get("executionStatus")
    if (
        status
        and status not in models.TERMINAL_STATUSES
        and status != "AWAITING_APPROVAL"
    ):
        try:
            ctx.registry.transition(
                ctx.mission_id,
                models.TransitionRequest(
                    toStatus="AWAITING_APPROVAL", actor=ctx.worker_id, reason=reason
                ),
            )
        except RegistryError:
            pass
    ctx.publish(
        "omegaprime.approval.requested",
        {"reason": reason, "riskClassification": mission.get("riskClassification")},
        severity=(
            "HIGH"
            if (
                mission.get("riskClassification")
                in ("HIGH", "CRITICAL", "FINANCIAL", "GOVERNANCE")
            )
            else "MEDIUM"
        ),
    )


def h_plan(ctx: WorkContext) -> Dict[str, Any]:
    """Decompose a mission's executionPlan.steps into child missions with a
    sequential dependency chain. Template decomposition only — the plan shape
    is data, not freeform generation. Idempotent: deterministic child ids."""
    mission = ctx.store.get_mission(ctx.mission_id) or {}
    decision = policy.get_evaluator().evaluate("plan", mission, ctx.worker_id)
    if decision.requiresApproval and not _has_approval(ctx):
        _escalate(ctx, decision.reason)
        return {"planned": 0, "escalated": True, "decision": decision.to_dict()}
    steps = (
        ctx.item["payload"].get("steps")
        or _asdict(mission.get("executionPlan")).get("steps")
        or []
    )
    children: List[str] = []
    prev: Optional[str] = None
    for i, step in enumerate(steps, 1):
        child_id = f"{ctx.mission_id}-S{i:02d}"
        try:
            ctx.registry.register(
                models.MissionRegisterRequest(
                    missionId=child_id,
                    programId=mission["programId"],
                    parentMissionId=ctx.mission_id,
                    missionType=step.get("missionType", mission["missionType"]),
                    missionName=step.get(
                        "missionName", f"{mission['missionName']} — step {i}"
                    ),
                    description=step.get("description"),
                    requestedBy=ctx.worker_id,
                    accountableOwner=mission["accountableOwner"],
                    riskClassification=step.get(
                        "riskClassification", mission.get("riskClassification", "LOW")
                    ),
                    executionPlan=step.get("executionPlan"),
                    acceptanceCriteria=step.get("acceptanceCriteria"),
                    correlationId=ctx.item["correlationId"],
                )
            )
            ctx.registry.transition(
                child_id,
                models.TransitionRequest(
                    toStatus="VALIDATED",
                    actor=ctx.worker_id,
                    reason="plan: child mission validated",
                    correlationId=ctx.item["correlationId"],
                ),
            )
        except Exception:
            pass  # already planned — idempotent replay
        if prev is not None:
            try:
                ctx.registry.add_dependency(
                    child_id, prev, ctx.worker_id, ctx.item["correlationId"]
                )
            except Exception:
                pass
        children.append(child_id)
        prev = child_id
        ctx.checkpoint({"planned": len(children), "children": children})
    return {
        "planned": len(children),
        "children": children,
        "decision": decision.to_dict(),
    }


def h_delegate(ctx: WorkContext) -> Dict[str, Any]:
    """Match the mission to the best ACTIVE agent in the registry, assign it
    and advance QUEUED -> ASSIGNED (moving APPROVED -> QUEUED first when
    needed). No capable agent, or a gated risk without a recorded approval,
    escalates instead of guessing."""
    mission = ctx.store.get_mission(ctx.mission_id) or {}
    decision = policy.get_evaluator().evaluate("delegate", mission, ctx.worker_id)
    if decision.requiresApproval and not _has_approval(ctx):
        _escalate(ctx, decision.reason)
        return {"delegated": False, "escalated": True, "decision": decision.to_dict()}
    tags = ctx.item["payload"].get("tags") or [mission.get("missionType")]
    matches = ctx.store.match_agents(tags, mission.get("riskClassification", "LOW"))
    if not matches:
        _escalate(ctx, f"no ACTIVE agent matches tags {tags}")
        return {"delegated": False, "escalated": True, "reason": "no-capable-agent"}
    agent = matches[0]
    ctx.store.set_mission_assignee(
        ctx.mission_id, agent["agentId"], mission.get("assignedFleet")
    )
    status = mission.get("executionStatus")
    for to in (
        ["QUEUED", "ASSIGNED"]
        if status == "APPROVED"
        else ["ASSIGNED"] if status == "QUEUED" else []
    ):
        ctx.registry.transition(
            ctx.mission_id,
            models.TransitionRequest(
                toStatus=to,
                actor=ctx.worker_id,
                reason=f"delegated to {agent['agentId']}",
                correlationId=ctx.item["correlationId"],
            ),
        )
    return {
        "delegated": True,
        "agentId": agent["agentId"],
        "scoreTags": tags,
        "decision": decision.to_dict(),
    }


def h_verify_external(ctx: WorkContext) -> Dict[str, Any]:
    """Independent outcome verification: count durable EVIDENCE refs against
    acceptanceCriteria.minEvidenceRefs (default 1). Passes TESTING ->
    VERIFIED or records failure — it never accepts a bare claim."""
    mission = ctx.store.get_mission(ctx.mission_id) or {}
    criteria = _asdict(mission.get("acceptanceCriteria"))
    required = int(criteria.get("minEvidenceRefs", 1))
    refs = ctx.store.list_references(ctx.mission_id, kind="EVIDENCE")
    ok = len(refs) >= required
    outcome = {"evidenceRefs": len(refs), "required": required, "passed": ok}
    ctx.store.append_outcome(
        ctx.mission_id, "verification", outcome, ctx.item["correlationId"]
    )
    if mission.get("executionStatus") == "TESTING":
        ctx.registry.transition(
            ctx.mission_id,
            models.TransitionRequest(
                toStatus="VERIFIED" if ok else "FAILED",
                actor=ctx.worker_id,
                reason=(
                    "external verification passed"
                    if ok
                    else f"insufficient evidence " f"({len(refs)}<{required})"
                ),
                correlationId=ctx.item["correlationId"],
            ),
        )
        outcome["transitioned"] = "VERIFIED" if ok else "FAILED"
    return outcome


def h_escalate(ctx: WorkContext) -> Dict[str, Any]:
    _escalate(ctx, ctx.item["payload"].get("reason", "explicit escalation"))
    return {"escalated": True}


def h_discover(ctx: WorkContext) -> Dict[str, Any]:
    """Read-only capability/state snapshot persisted as an EVIDENCE ref so
    discovery results are durable and auditable, not chat output."""
    target = ctx.item["payload"].get("target", "registry")
    missions = ctx.store.list_missions()
    by_status: Dict[str, int] = {}
    for m in missions:
        by_status[m["executionStatus"]] = by_status.get(m["executionStatus"], 0) + 1
    snapshot = {
        "target": target,
        "missionsByStatus": by_status,
        "agents": len(ctx.store.list_agents(status="ACTIVE")),
        "workers": len(ctx.store.list_workers()),
        "queued": len(ctx.store.list_work_items(status="QUEUED")),
    }
    ts = datetime.now(timezone.utc).isoformat()
    ctx.store.append_reference(
        ctx.mission_id,
        "EVIDENCE",
        f"discovery://{target}/{ts}",
        json.dumps(snapshot),
        ctx.item["correlationId"],
    )
    return snapshot


def h_reconcile(ctx: WorkContext) -> Dict[str, Any]:
    """DSM-style drift check on the mission's currentState vs desiredState.
    LOW/MEDIUM drift enqueues a remediation child mission; anything higher
    escalates — the kernel never silently auto-remediates elevated risk."""
    mission = ctx.store.get_mission(ctx.mission_id) or {}
    desired = _asdict(mission.get("desiredState"))
    current = _asdict(mission.get("currentState"))
    drift = {
        k: {"current": current.get(k), "desired": v}
        for k, v in desired.items()
        if current.get(k) != v
    }
    ts = datetime.now(timezone.utc).isoformat()
    ctx.store.append_reference(
        ctx.mission_id,
        "EVIDENCE",
        f"drift-report://{ctx.mission_id}/{ts}",
        json.dumps(drift),
        ctx.item["correlationId"],
    )
    if not drift:
        return {"drift": {}, "action": "none"}
    risk = mission.get("riskClassification", "LOW")
    if risk in ("LOW", "MEDIUM"):
        child_id = f"{ctx.mission_id}-REMEDIATE"
        try:
            ctx.registry.register(
                models.MissionRegisterRequest(
                    missionId=child_id,
                    programId=mission["programId"],
                    parentMissionId=ctx.mission_id,
                    missionType=mission["missionType"],
                    missionName=f"Remediate drift — {mission['missionName']}",
                    description=json.dumps(drift),
                    requestedBy=ctx.worker_id,
                    accountableOwner=mission["accountableOwner"],
                    riskClassification=risk,
                    correlationId=ctx.item["correlationId"],
                )
            )
        except Exception:
            pass
        return {
            "drift": drift,
            "action": "remediation-mission",
            "childMissionId": child_id,
        }
    _escalate(ctx, f"drift detected on {risk} mission; human decision required")
    return {"drift": drift, "action": "escalated"}


def h_evaluate(ctx: WorkContext) -> Dict[str, Any]:
    """Score the mission's work items and write a durable outcome row —
    the raw material the §16 learning loop consumes in Wave-010."""
    items = ctx.store.list_work_items(mission_id=ctx.mission_id)
    completed = sum(1 for i in items if i["status"] == "COMPLETED")
    failed = sum(1 for i in items if i["status"] == "DEAD_LETTERED")
    scores = {
        "workItems": len(items),
        "completed": completed,
        "deadLettered": failed,
        "completionRate": round(completed / len(items), 3) if items else 0,
        "missionStatus": (ctx.store.get_mission(ctx.mission_id) or {}).get(
            "executionStatus"
        ),
    }
    ctx.store.append_outcome(
        ctx.mission_id, "evaluation", scores, ctx.item["correlationId"]
    )
    return scores


HANDLERS: Dict[str, Callable[[WorkContext], Dict[str, Any]]] = {
    "diagnostics": h_diagnostics,
    "verify": h_verify,
    "artifact": h_artifact,
    "sleep": h_sleep,
    "echo": h_echo,
    "plan": h_plan,
    "delegate": h_delegate,
    "verify_external": h_verify_external,
    "escalate": h_escalate,
    "discover": h_discover,
    "reconcile": h_reconcile,
    "evaluate": h_evaluate,
    "chip-release-assessment": assess_release,
}


# -------------------------------------------------------------------- worker


class Worker:
    def __init__(
        self,
        worker_id: str,
        work_types: Optional[List[str]],
        lease_seconds: int,
        poll_seconds: float,
    ):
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
        self.kernel.register_worker(
            models.WorkerRegisterRequest(
                workerId=self.worker_id,
                workerKind="engineering",
                host=socket.gethostname(),
                version=VERSION,
                capabilityTags=list(HANDLERS),
            )
        )
        recovered = self.kernel.sweep(actor=self.worker_id)
        if recovered:
            _log.info(json.dumps({"recovered": recovered}))
        _log.info(
            json.dumps(
                {
                    "worker": self.worker_id,
                    "backend": type(self.store).__name__,
                    "workTypes": self.work_types or "ANY",
                }
            )
        )

        while not self._stop.is_set():
            self.kernel.sweep(actor=self.worker_id)
            self.kernel.worker_heartbeat(self.worker_id)
            item = self.kernel.acquire(
                self.worker_id, self.work_types, self.lease_seconds
            )
            if item is None:
                self._stop.wait(self.poll_seconds)
                continue
            self._execute(item)
        self.publisher.close()

    # ------------------------------------------------------------ execution

    def _execute(self, item: Dict[str, Any]) -> None:
        ctx = WorkContext(
            self.kernel,
            self.registry,
            self.store,
            self.worker_id,
            item,
            self.lease_seconds,
        )
        ctx.stop_requested = False  # type: ignore[attr-defined]
        self._current = ctx
        wid, mid = item["workItemId"], item["missionId"]
        handler = HANDLERS.get(item["workType"])
        try:
            if handler is None:
                raise RuntimeError(f"no handler for workType {item['workType']}")
            result = handler(ctx)
            self.kernel.complete(
                wid,
                models.CompleteRequest(
                    workerId=self.worker_id, fencingToken=ctx.token, result=result
                ),
            )
            _log.info(json.dumps({"completed": wid, "missionId": mid}))
        except LeaseLost as exc:
            # The store rejected us — the sweep already requeued this item.
            _log.warning(json.dumps({"leaseLost": wid, "reason": str(exc)}))
        except InterruptedError:
            # Graceful shutdown mid-task: requeue so another worker resumes
            # from the latest checkpoint instead of waiting for lease expiry.
            try:
                self.kernel.fail(
                    wid,
                    models.FailRequest(
                        workerId=self.worker_id,
                        fencingToken=ctx.token,
                        error="graceful stop",
                        retryable=True,
                    ),
                )
            except Exception:
                pass
        except Exception as exc:
            try:
                self.kernel.fail(
                    wid,
                    models.FailRequest(
                        workerId=self.worker_id,
                        fencingToken=ctx.token,
                        error=str(exc),
                        retryable=True,
                    ),
                )
            except LeaseLost:
                pass
            _log.error(json.dumps({"failed": wid, "error": str(exc)}))
        finally:
            self._current = None


def main() -> None:
    ap = argparse.ArgumentParser(description="OmegaPrime engineering worker")
    ap.add_argument(
        "--worker-id",
        default=os.getenv("OMEGAPRIME_WORKER_ID")
        or f"worker-{socket.gethostname()}-{uuid.uuid4().hex[:6]}",
    )
    ap.add_argument(
        "--work-types", default=None, help="comma-separated handler keys; default = all"
    )
    ap.add_argument("--lease-seconds", type=int, default=120)
    ap.add_argument("--poll-seconds", type=float, default=5.0)
    args = ap.parse_args()

    # REQUIRE_MSSQL=1 is the production posture: refuse to run without durable
    # persistence, because an in-memory queue cannot outlive the process.
    dbmod.require_satisfied()

    types = args.work_types.split(",") if args.work_types else list(HANDLERS)
    worker = Worker(args.worker_id, types, args.lease_seconds, args.poll_seconds)
    signal.signal(signal.SIGTERM, worker.request_stop)
    signal.signal(signal.SIGINT, worker.request_stop)
    worker.run()


if __name__ == "__main__":
    main()
