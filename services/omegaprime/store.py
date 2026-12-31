"""OmegaPrime store — one method surface, two backends.

``MemoryStore`` powers dev/tests (no external dependencies). ``MssqlStore``
persists to the missions.*/prime.* schema from db/azure-sql/110_*.sql.

All write paths append audit/history — nothing here deletes or mutates audit,
history, checkpoint or approval rows. Leases use fencing tokens: every
lease-holder mutation carries the token it was granted, so a worker that lost
its lease to the recovery sweep can no longer write.
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import models

import db as dbmod


class StoreError(Exception):
    """Backend-neutral store failure."""


class DuplicateProgramError(StoreError):
    """Create-only operation found an existing program."""


class ProgramCreateOutcomeUnknown(StoreError):
    """Read back program and correlation audit before any further action."""


class DuplicateMissionError(StoreError):
    pass


class MissionNotFoundError(StoreError):
    pass


class StaleLeaseError(StoreError):
    """Raised when a fencing token no longer matches — lease lost or expired."""


class InvalidTransitionError(StoreError):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


def _j(v: Any) -> Optional[str]:
    return json.dumps(v) if v is not None else None


def score_agents(
    agents: List[Dict[str, Any]], tags: List[str], risk_classification: str
) -> List[Dict[str, Any]]:
    """Rank ACTIVE agents whose MaxRisk ceiling covers the mission risk.
    Score = capability-tag overlap. When tags are supplied an agent needs at
    least one overlapping tag to qualify — delegation must never route work
    to an agent on a zero-capability guess."""
    mission_rank = models.RISK_RANK.get(risk_classification, 0)
    wanted = set(tags or [])
    scored = []
    for a in agents:
        if a.get("status") != "ACTIVE":
            continue
        ceiling = models.RISK_RANK.get(a.get("maxRisk", "LOW"), 0)
        if ceiling < mission_rank:
            continue
        agent_tags = set(a.get("capabilityTags") or [])
        score = len(wanted & agent_tags)
        if wanted and score == 0:
            continue
        scored.append((score, a))
    scored.sort(key=lambda t: (-t[0], t[1].get("lastSeenAt") or ""))
    return [dict(a) for _, a in scored]


# ============================================================================
# In-memory backend
# ============================================================================


class MemoryStore:
    """Full-featured in-memory implementation (dev + unit tests)."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.programs: Dict[str, Dict[str, Any]] = {}
        self.missions: Dict[str, Dict[str, Any]] = {}
        self.deps: List[Tuple[str, str]] = []  # (mission, dependsOn)
        self.history: List[Dict[str, Any]] = []
        self.approvals: List[Dict[str, Any]] = []
        self.refs: List[Dict[str, Any]] = []
        self.work_items: Dict[str, Dict[str, Any]] = {}
        self.idem: Dict[str, str] = {}  # idempotencyKey -> workItemId
        self.workers: Dict[str, Dict[str, Any]] = {}
        self.checkpoints: Dict[str, List[Dict[str, Any]]] = {}
        self.dead_letters: List[Dict[str, Any]] = []
        self.audit: List[Dict[str, Any]] = []
        self.agents: Dict[str, Dict[str, Any]] = {}
        self.outcomes: List[Dict[str, Any]] = []
        self._seq = 0

    def _next(self) -> int:
        self._seq += 1
        return self._seq

    # -------------------------------------------------------------- programs

    def upsert_program(
        self, program_id: str, name: str, description: Optional[str], owner: str
    ) -> Dict[str, Any]:
        with self._lock:
            p = self.programs.get(program_id)
            if p is None:
                p = {
                    "programId": program_id,
                    "programName": name,
                    "description": description,
                    "accountableOwner": owner,
                    "status": "ACTIVE",
                    "createdAt": _iso(_now()),
                    "updatedAt": _iso(_now()),
                }
                self.programs[program_id] = p
            else:
                p.update(
                    programName=name,
                    description=description,
                    accountableOwner=owner,
                    updatedAt=_iso(_now()),
                )
            return dict(p)

    def create_program_only(
        self,
        program_id: str,
        name: str,
        description: Optional[str],
        owner: str,
        actor: str,
        correlation_id: str,
    ) -> None:
        """Insert and audit once under the existing store lock; never upsert."""
        with self._lock:
            if program_id in self.programs:
                raise DuplicateProgramError(program_id)
            now = _iso(_now())
            row = {
                "programId": program_id,
                "programName": name,
                "description": description,
                "accountableOwner": owner,
                "status": "ACTIVE",
                "createdAt": now,
                "updatedAt": now,
            }
            self.append_audit(
                "omegaprime.program.created",
                correlation_id,
                actor,
                None,
                None,
                {"programId": program_id},
                None,
            )
            self.programs[program_id] = row

    def list_programs(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(p) for p in self.programs.values()]

    # -------------------------------------------------------------- missions

    def insert_mission(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            mid = rec["missionId"]
            if mid in self.missions:
                raise DuplicateMissionError(mid)
            if rec["programId"] not in self.programs:
                raise StoreError(f"program {rec['programId']} does not exist")
            now = _iso(_now())
            row = {
                "missionId": mid,
                "programId": rec["programId"],
                "parentMissionId": rec.get("parentMissionId"),
                "missionType": rec["missionType"],
                "missionName": rec["missionName"],
                "description": rec.get("description"),
                "requestedBy": rec["requestedBy"],
                "accountableOwner": rec["accountableOwner"],
                "assignedAgent": rec.get("assignedAgent"),
                "assignedFleet": rec.get("assignedFleet"),
                "priority": rec.get("priority", 50),
                "riskClassification": rec.get("riskClassification", "LOW"),
                "jurisdiction": rec.get("jurisdiction"),
                "currentState": rec.get("currentState"),
                "desiredState": rec.get("desiredState"),
                "executionPlan": rec.get("executionPlan"),
                "acceptanceCriteria": rec.get("acceptanceCriteria"),
                "approvalRequirements": rec.get("approvalRequirements"),
                "budget": rec.get("budget"),
                "resourceLimits": rec.get("resourceLimits"),
                "checkpoint": None,
                "certificationRequirements": rec.get("certificationRequirements"),
                "executionStatus": "PROPOSED",
                "createdAt": now,
                "startedAt": None,
                "updatedAt": now,
                "completedAt": None,
                "verifiedAt": None,
            }
            self.missions[mid] = row
            return dict(row)

    def get_mission(self, mission_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            m = self.missions.get(mission_id)
            return dict(m) if m else None

    def list_missions(
        self,
        status: Optional[str] = None,
        program_id: Optional[str] = None,
        owner: Optional[str] = None,
        assigned_agent: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        with self._lock:
            out = []
            for m in self.missions.values():
                if status and m["executionStatus"] != status:
                    continue
                if program_id and m["programId"] != program_id:
                    continue
                if owner and m["accountableOwner"] != owner:
                    continue
                if assigned_agent and m["assignedAgent"] != assigned_agent:
                    continue
                out.append(dict(m))
            return out

    def set_mission_status(self, mission_id: str, to_status: str) -> Dict[str, Any]:
        with self._lock:
            m = self.missions.get(mission_id)
            if m is None:
                raise MissionNotFoundError(mission_id)
            now = _iso(_now())
            m["executionStatus"] = to_status
            m["updatedAt"] = now
            if to_status == "EXECUTING" and m["startedAt"] is None:
                m["startedAt"] = now
            if to_status == "VERIFIED":
                m["verifiedAt"] = now
            if to_status in models.TERMINAL_STATUSES:
                m["completedAt"] = now
            return dict(m)

    def set_mission_checkpoint(
        self, mission_id: str, checkpoint: Dict[str, Any]
    ) -> None:
        with self._lock:
            m = self.missions.get(mission_id)
            if m is None:
                raise MissionNotFoundError(mission_id)
            m["checkpoint"] = checkpoint
            m["updatedAt"] = _iso(_now())

    def set_mission_assignee(
        self, mission_id: str, agent: Optional[str], fleet: Optional[str]
    ) -> Dict[str, Any]:
        with self._lock:
            m = self.missions.get(mission_id)
            if m is None:
                raise MissionNotFoundError(mission_id)
            m["assignedAgent"] = agent
            m["assignedFleet"] = fleet
            m["updatedAt"] = _iso(_now())
            return dict(m)

    # ---------------------------------------------------- transitions/history

    def transition_rule(self, from_status: str, to_status: str) -> Optional[bool]:
        """Return requires_approval when allowed, None when the transition is
        illegal. Mirrors missions.AllowedTransitions."""
        if (from_status, to_status) in models.ALLOWED_TRANSITIONS:
            return models.ALLOWED_TRANSITIONS[(from_status, to_status)]
        if from_status not in ("ANY",) and to_status == "AWAITING_APPROVAL":
            return False  # ANY -> AWAITING_APPROVAL is always allowed
        return None

    def append_history(
        self,
        mission_id: str,
        from_status: Optional[str],
        to_status: str,
        actor: str,
        reason: Optional[str],
        correlation_id: str,
    ) -> None:
        with self._lock:
            self.history.append(
                {
                    "stateHistoryId": self._next(),
                    "missionId": mission_id,
                    "fromStatus": from_status,
                    "toStatus": to_status,
                    "actor": actor,
                    "reason": reason,
                    "correlationId": correlation_id,
                    "recordedAt": _iso(_now()),
                }
            )

    def list_history(self, mission_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            return [h for h in self.history if h["missionId"] == mission_id]

    # ------------------------------------------------------------- approvals

    def append_approval(
        self,
        mission_id: str,
        approved_by: str,
        reference: str,
        scope: Optional[str],
        correlation_id: str,
    ) -> None:
        with self._lock:
            self.approvals.append(
                {
                    "approvalId": self._next(),
                    "missionId": mission_id,
                    "approvedBy": approved_by,
                    "approvalReference": reference,
                    "scope": scope,
                    "correlationId": correlation_id,
                    "recordedAt": _iso(_now()),
                }
            )

    def list_approvals(self, mission_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            return [a for a in self.approvals if a["missionId"] == mission_id]

    # ------------------------------------------------------------ references

    def append_reference(
        self,
        mission_id: str,
        kind: str,
        uri: str,
        description: Optional[str],
        correlation_id: str,
    ) -> None:
        with self._lock:
            self.refs.append(
                {
                    "referenceId": self._next(),
                    "missionId": mission_id,
                    "referenceKind": kind,
                    "referenceUri": uri,
                    "description": description,
                    "correlationId": correlation_id,
                    "recordedAt": _iso(_now()),
                }
            )

    def list_references(
        self, mission_id: str, kind: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        with self._lock:
            return [
                r
                for r in self.refs
                if r["missionId"] == mission_id
                and (kind is None or r["referenceKind"] == kind)
            ]

    # ----------------------------------------------------------- dependencies

    def add_dependency(self, mission_id: str, depends_on: str) -> None:
        with self._lock:
            if mission_id not in self.missions:
                raise MissionNotFoundError(mission_id)
            if depends_on not in self.missions:
                raise MissionNotFoundError(depends_on)
            if (mission_id, depends_on) not in self.deps:
                self.deps.append((mission_id, depends_on))
                m = self.missions[mission_id]
                m["updatedAt"] = _iso(_now())

    def _would_cycle(self, mission_id: str, depends_on: str) -> bool:
        """DFS: does depends_on (transitively) depend on mission_id?"""
        seen, stack = set(), [depends_on]
        while stack:
            cur = stack.pop()
            if cur == mission_id:
                return True
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(d for (mid, d) in self.deps if mid == cur)
        return False

    def dependency_would_cycle(self, mission_id: str, depends_on: str) -> bool:
        with self._lock:
            return self._would_cycle(mission_id, depends_on)

    def list_dependencies(self, mission_id: str) -> List[str]:
        with self._lock:
            return [d for (mid, d) in self.deps if mid == mission_id]

    def list_dependents(self, mission_id: str) -> List[str]:
        with self._lock:
            return [mid for (mid, d) in self.deps if d == mission_id]

    def dependency_status(self, mission_id: str) -> Tuple[bool, List[str]]:
        with self._lock:
            pending = [
                d
                for (mid, d) in self.deps
                if mid == mission_id
                and self.missions.get(d, {}).get("executionStatus") != "COMPLETED"
            ]
            return (len(pending) == 0, pending)

    # ---------------------------------------------------------- global status

    def global_status(self) -> List[Dict[str, Any]]:
        with self._lock:
            out = []
            for p in self.programs.values():
                ms = [
                    m
                    for m in self.missions.values()
                    if m["programId"] == p["programId"]
                ]
                active = sum(
                    1
                    for m in ms
                    if m["executionStatus"]
                    in ("EXECUTING", "TESTING", "ASSIGNED", "QUEUED")
                )
                out.append(
                    {
                        "programId": p["programId"],
                        "programName": p["programName"],
                        "totalMissions": len(ms),
                        "activeMissions": active,
                        "completedMissions": sum(
                            1 for m in ms if m["executionStatus"] == "COMPLETED"
                        ),
                        "blockedMissions": sum(
                            1 for m in ms if m["executionStatus"] == "BLOCKED"
                        ),
                        "failedMissions": sum(
                            1 for m in ms if m["executionStatus"] == "FAILED"
                        ),
                        "pendingMissions": sum(
                            1
                            for m in ms
                            if m["executionStatus"]
                            in (
                                "PROPOSED",
                                "VALIDATED",
                                "APPROVED",
                                "AWAITING_APPROVAL",
                            )
                        ),
                        "lastUpdatedAt": max(
                            (m["updatedAt"] for m in ms), default=None
                        ),
                    }
                )
            return out

    # ------------------------------------------------------------- work items

    def enqueue(
        self,
        mission_id: str,
        work_type: str,
        payload: Dict[str, Any],
        idempotency_key: str,
        priority: int,
        max_attempts: int,
        correlation_id: str,
    ) -> Tuple[Dict[str, Any], bool]:
        """Returns (item, created). created=False means idempotent replay."""
        with self._lock:
            if mission_id not in self.missions:
                raise MissionNotFoundError(mission_id)
            existing = self.idem.get(idempotency_key)
            if existing:
                return dict(self.work_items[existing]), False
            now = _iso(_now())
            wid = f"WI-{uuid.uuid4().hex[:16].upper()}"
            item = {
                "workItemId": wid,
                "missionId": mission_id,
                "workType": work_type,
                "payload": payload,
                "idempotencyKey": idempotency_key,
                "status": "QUEUED",
                "priority": priority,
                "attempts": 0,
                "maxAttempts": max_attempts,
                "leaseOwner": None,
                "leaseExpiresAt": None,
                "fencingToken": 0,
                "result": None,
                "lastError": None,
                "correlationId": correlation_id,
                "createdAt": now,
                "updatedAt": now,
                "completedAt": None,
            }
            self.work_items[wid] = item
            self.idem[idempotency_key] = wid
            return dict(item), True

    def get_work_item(self, work_item_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            w = self.work_items.get(work_item_id)
            return dict(w) if w else None

    def list_work_items(
        self, status: Optional[str] = None, mission_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        with self._lock:
            return [
                dict(w)
                for w in self.work_items.values()
                if (status is None or w["status"] == status)
                and (mission_id is None or w["missionId"] == mission_id)
            ]

    def acquire(
        self, worker_id: str, work_types: Optional[List[str]], lease_seconds: int
    ) -> Optional[Dict[str, Any]]:
        with self._lock:
            now = _now()
            candidates = [
                w
                for w in self.work_items.values()
                if (
                    w["status"] == "QUEUED"
                    or (
                        w["status"] == "LEASED"
                        and w["leaseExpiresAt"] is not None
                        and datetime.fromisoformat(w["leaseExpiresAt"]) < now
                    )
                )
                and w["attempts"] < w["maxAttempts"]
                and (work_types is None or w["workType"] in work_types)
            ]
            if not candidates:
                return None
            w = min(candidates, key=lambda x: (x["priority"], x["createdAt"]))
            w["status"] = "LEASED"
            w["leaseOwner"] = worker_id
            w["leaseExpiresAt"] = _iso(now + timedelta(seconds=lease_seconds))
            w["fencingToken"] += 1
            w["attempts"] += 1
            w["updatedAt"] = _iso(now)
            return dict(w)

    def _check_fence(
        self, work_item_id: str, fencing_token: int, worker_id: Optional[str] = None
    ) -> Dict[str, Any]:
        w = self.work_items.get(work_item_id)
        if w is None:
            raise StoreError(f"work item {work_item_id} not found")
        if w["status"] != "LEASED" or w["fencingToken"] != fencing_token:
            raise StaleLeaseError(
                f"stale fencing token for {work_item_id}: lease lost or expired"
            )
        if worker_id is not None and w["leaseOwner"] != worker_id:
            raise StaleLeaseError(
                f"{work_item_id} is leased by {w['leaseOwner']}, not {worker_id}"
            )
        return w

    def heartbeat_lease(
        self, worker_id: str, work_item_id: str, fencing_token: int, lease_seconds: int
    ) -> bool:
        with self._lock:
            w = self._check_fence(work_item_id, fencing_token, worker_id)
            w["leaseExpiresAt"] = _iso(_now() + timedelta(seconds=lease_seconds))
            w["updatedAt"] = _iso(_now())
            if worker_id in self.workers:
                self.workers[worker_id]["lastHeartbeatAt"] = _iso(_now())
            return True

    def write_checkpoint(
        self,
        work_item_id: str,
        worker_id: str,
        fencing_token: int,
        state: Dict[str, Any],
    ) -> int:
        with self._lock:
            self._check_fence(work_item_id, fencing_token, worker_id)
            seqs = self.checkpoints.setdefault(work_item_id, [])
            seq = (seqs[-1]["seq"] + 1) if seqs else 1
            seqs.append(
                {
                    "checkpointId": self._next(),
                    "workItemId": work_item_id,
                    "seq": seq,
                    "stateJson": state,
                    "writtenBy": worker_id,
                    "fencingToken": fencing_token,
                    "writtenAt": _iso(_now()),
                }
            )
            m = self.work_items[work_item_id]
            self.set_mission_checkpoint(
                m["missionId"],
                {
                    "workItemId": work_item_id,
                    "seq": seq,
                    "state": state,
                    "writtenAt": _iso(_now()),
                },
            )
            return seq

    def latest_checkpoint(self, work_item_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            seqs = self.checkpoints.get(work_item_id) or []
            return dict(seqs[-1]) if seqs else None

    def complete_work(
        self,
        worker_id: str,
        work_item_id: str,
        fencing_token: int,
        result: Optional[Dict[str, Any]],
    ) -> None:
        with self._lock:
            w = self._check_fence(work_item_id, fencing_token, worker_id)
            now = _iso(_now())
            w.update(
                status="COMPLETED",
                result=result,
                completedAt=now,
                updatedAt=now,
                leaseExpiresAt=None,
            )

    def fail_work(
        self,
        worker_id: str,
        work_item_id: str,
        fencing_token: int,
        error: str,
        retryable: bool,
        correlation_id: str,
    ) -> str:
        """Returns 'REQUEUED' or 'DEAD_LETTERED'."""
        with self._lock:
            w = self._check_fence(work_item_id, fencing_token, worker_id)
            now = _iso(_now())
            w.update(
                lastError=error, updatedAt=now, leaseOwner=None, leaseExpiresAt=None
            )
            if retryable and w["attempts"] < w["maxAttempts"]:
                w["status"] = "QUEUED"
                return "REQUEUED"
            w["status"] = "DEAD_LETTERED"
            self.dead_letters.append(
                {
                    "deadLetterId": self._next(),
                    "workItemId": work_item_id,
                    "missionId": w["missionId"],
                    "workType": w["workType"],
                    "payload": w["payload"],
                    "attempts": w["attempts"],
                    "lastError": error,
                    "reason": "MAX_ATTEMPTS" if retryable else "NON_RETRYABLE",
                    "correlationId": correlation_id,
                    "deadLetteredAt": now,
                    "requeuedAt": None,
                }
            )
            return "DEAD_LETTERED"

    def sweep_expired(self) -> List[str]:
        """Recovery: requeue leased items whose lease expired (worker died)."""
        with self._lock:
            now = _now()
            requeued = []
            for w in self.work_items.values():
                if (
                    w["status"] == "LEASED"
                    and w["leaseExpiresAt"] is not None
                    and datetime.fromisoformat(w["leaseExpiresAt"]) < now
                ):
                    if w["attempts"] < w["maxAttempts"]:
                        w["status"] = "QUEUED"
                        w["leaseOwner"] = None
                        w["leaseExpiresAt"] = None
                        w["updatedAt"] = _iso(now)
                        requeued.append(w["workItemId"])
                    else:
                        w["status"] = "DEAD_LETTERED"
                        self.dead_letters.append(
                            {
                                "deadLetterId": self._next(),
                                "workItemId": w["workItemId"],
                                "missionId": w["missionId"],
                                "workType": w["workType"],
                                "payload": w["payload"],
                                "attempts": w["attempts"],
                                "lastError": "lease expired, attempts exhausted",
                                "reason": "LEASE_EXPIRED_MAX_ATTEMPTS",
                                "correlationId": w["correlationId"],
                                "deadLetteredAt": _iso(now),
                                "requeuedAt": None,
                            }
                        )
                        requeued.append(w["workItemId"])
            return requeued

    def list_dead_letters(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(d) for d in self.dead_letters]

    # ---------------------------------------------------------------- workers

    def register_worker(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            now = _iso(_now())
            w = self.workers.get(rec["workerId"], {})
            w.update(
                {
                    "workerId": rec["workerId"],
                    "workerKind": rec.get("workerKind", "engineering"),
                    "host": rec.get("host"),
                    "version": rec.get("version"),
                    "capabilityTags": rec.get("capabilityTags") or [],
                    "status": "ACTIVE",
                    "lastHeartbeatAt": now,
                }
            )
            w.setdefault("registeredAt", now)
            self.workers[rec["workerId"]] = w
            return dict(w)

    def worker_heartbeat(self, worker_id: str) -> bool:
        with self._lock:
            w = self.workers.get(worker_id)
            if w is None:
                return False
            w["lastHeartbeatAt"] = _iso(_now())
            return True

    def list_workers(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [dict(w) for w in self.workers.values()]

    # ------------------------------------------------------------------ audit

    def append_audit(
        self,
        event_type: str,
        correlation_id: str,
        actor: str,
        mission_id: Optional[str],
        work_item_id: Optional[str],
        payload: Optional[Dict[str, Any]],
        causation_id: Optional[str],
    ) -> None:
        with self._lock:
            self.audit.append(
                {
                    "auditEventId": self._next(),
                    "eventType": event_type,
                    "correlationId": correlation_id,
                    "causationId": causation_id,
                    "actor": actor,
                    "missionId": mission_id,
                    "workItemId": work_item_id,
                    "payload": payload,
                    "recordedAt": _iso(_now()),
                }
            )

    def list_audit(
        self, mission_id: Optional[str] = None, correlation_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        with self._lock:
            return [
                a
                for a in self.audit
                if (mission_id is None or a["missionId"] == mission_id)
                and (correlation_id is None or a["correlationId"] == correlation_id)
            ]

    # ---------------------------------------------------------------- agents

    def upsert_agent(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            aid = rec["agentId"]
            now = _iso(_now())
            a = self.agents.get(aid)
            if a is None:
                a = {
                    "agentId": aid,
                    "displayName": rec["displayName"],
                    "agentKind": rec.get("agentKind", "fleet"),
                    "capabilityTags": list(rec.get("capabilityTags") or []),
                    "authorityTier": rec.get("authorityTier", "operator"),
                    "maxRisk": rec.get("maxRisk", "LOW"),
                    "endpoint": rec.get("endpoint"),
                    "policyVersion": rec.get("policyVersion"),
                    "status": rec.get("status", "ACTIVE"),
                    "version": 1,
                    "registeredAt": now,
                    "lastSeenAt": now,
                    "updatedAt": now,
                }
                self.agents[aid] = a
            else:
                a.update(
                    {
                        "displayName": rec["displayName"],
                        "agentKind": rec.get("agentKind", a["agentKind"]),
                        "capabilityTags": list(
                            rec.get("capabilityTags") or a["capabilityTags"]
                        ),
                        "authorityTier": rec.get("authorityTier", a["authorityTier"]),
                        "maxRisk": rec.get("maxRisk", a["maxRisk"]),
                        "endpoint": rec.get("endpoint", a["endpoint"]),
                        "policyVersion": rec.get("policyVersion", a["policyVersion"]),
                        "status": rec.get("status", a["status"]),
                        "version": a["version"] + 1,
                        "updatedAt": now,
                    }
                )
            return dict(a)

    def get_agent(self, agent_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            a = self.agents.get(agent_id)
            return dict(a) if a else None

    def list_agents(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._lock:
            return [
                dict(a)
                for a in self.agents.values()
                if status is None or a["status"] == status
            ]

    def match_agents(
        self, tags: List[str], risk_classification: str
    ) -> List[Dict[str, Any]]:
        with self._lock:
            return score_agents(list(self.agents.values()), tags, risk_classification)

    # -------------------------------------------------------------- outcomes

    def append_outcome(
        self, mission_id: str, kind: str, scores: Dict[str, Any], correlation_id: str
    ) -> None:
        with self._lock:
            self.outcomes.append(
                {
                    "outcomeId": self._next(),
                    "missionId": mission_id,
                    "outcomeKind": kind,
                    "scores": scores,
                    "correlationId": correlation_id,
                    "recordedAt": _iso(_now()),
                }
            )

    def list_outcomes(self, mission_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            return [o for o in self.outcomes if o["missionId"] == mission_id]


# ============================================================================
# MSSQL backend
# ============================================================================


class MssqlStore:
    """Azure SQL / SQL Server backend for the missions.*/prime.* schema.

    Row output is normalised to the same camelCase shape MemoryStore returns,
    and known JSON columns are parsed back to dicts — callers never see which
    backend answered.
    """

    _JSON_COLS = {
        "Payload",
        "Result",
        "ExecutionPlan",
        "AcceptanceCriteria",
        "ApprovalRequirements",
        "ResourceLimits",
        "CertificationRequirements",
        "CapabilityTags",
        "StateJson",
        "Checkpoint",
        "Scores",
    }

    def __init__(self, conn: Any) -> None:
        self._conn = conn
        self._lock = threading.RLock()

    # -- helpers --------------------------------------------------------------

    @classmethod
    def _norm(cls, row: Dict[str, Any]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for k, v in row.items():
            if k in cls._JSON_COLS and isinstance(v, str):
                try:
                    v = json.loads(v)
                except Exception:
                    pass
            out[k[0].lower() + k[1:]] = v
        return out

    def _q(self, sql: str, *params: Any) -> List[Dict[str, Any]]:
        with self._lock:
            try:
                cur = self._conn.cursor()
                cur.execute(sql, params)
                cols = [c[0] for c in cur.description] if cur.description else []
                rows = cur.fetchall()
            except Exception:
                # One reconnect attempt covers expired tokens / dropped TCP.
                dbmod.reset_connection()
                conn = dbmod.get_connection()
                if conn is None:
                    raise
                self._conn = conn
                cur = self._conn.cursor()
                cur.execute(sql, params)
                cols = [c[0] for c in cur.description] if cur.description else []
                rows = cur.fetchall()
            return [self._norm(dict(zip(cols, row))) for row in rows]

    def _x(self, sql: str, *params: Any) -> int:
        with self._lock:
            try:
                cur = self._conn.cursor()
                cur.execute(sql, params)
            except Exception:
                dbmod.reset_connection()
                conn = dbmod.get_connection()
                if conn is None:
                    raise
                self._conn = conn
                cur = self._conn.cursor()
                cur.execute(sql, params)
            return cur.rowcount or 0

    # -------------------------------------------------------------- programs

    def upsert_program(
        self, program_id: str, name: str, description: Optional[str], owner: str
    ) -> Dict[str, Any]:
        self._x(
            """
            MERGE missions.Programs AS t
            USING (SELECT ? AS ProgramId) AS s ON t.ProgramId = s.ProgramId
            WHEN MATCHED THEN UPDATE SET ProgramName=?, Description=?,
                AccountableOwner=?, UpdatedAt=SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT
                (ProgramId, ProgramName, Description, AccountableOwner)
                VALUES (?,?,?,?);""",
            program_id,
            name,
            description,
            owner,
            program_id,
            name,
            description,
            owner,
        )
        rows = self._q("SELECT * FROM missions.Programs WHERE ProgramId=?", program_id)
        return rows[0]

    def create_program_only(
        self,
        program_id: str,
        name: str,
        description: Optional[str],
        owner: str,
        actor: str,
        correlation_id: str,
    ) -> None:
        """One SQL transaction: create absent program and its durable audit.

        No generic _q/_x reconnect-and-retry: a lost acknowledgement may be
        a committed transaction. The caller must independently reconcile.
        """
        if not self._conn.autocommit:
            raise StoreError("create-only program requires an autocommit connection")
        statement = """
            DECLARE @created bit = 0;
            BEGIN TRY
                BEGIN TRANSACTION;
                INSERT INTO missions.Programs
                    (ProgramId, ProgramName, Description, AccountableOwner)
                SELECT ?, ?, ?, ?
                WHERE NOT EXISTS (
                    SELECT 1 FROM missions.Programs WITH (UPDLOCK, HOLDLOCK)
                    WHERE ProgramId = ?
                );
                IF @@ROWCOUNT = 1
                BEGIN
                    INSERT INTO prime.AuditEvents
                        (EventType, CorrelationId, Actor, Payload)
                    VALUES (N'omegaprime.program.created', ?, ?, ?);
                    SET @created = 1;
                END;
                COMMIT TRANSACTION;
                SELECT @created AS Created;
            END TRY
            BEGIN CATCH
                IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
                THROW;
            END CATCH;
        """
        with self._lock:
            try:
                cur = self._conn.cursor()
                try:
                    cur.execute(
                        statement,
                        (
                            program_id,
                            name,
                            description,
                            owner,
                            program_id,
                            correlation_id,
                            actor,
                            _j({"programId": program_id}),
                        ),
                    )
                    while cur.description is None:
                        if not cur.nextset():
                            raise StoreError("missing create-only result")
                    if [col[0] for col in cur.description] != ["Created"]:
                        raise StoreError("unexpected create-only result")
                    rows = cur.fetchall()
                    if len(rows) != 1 or rows[0][0] not in (0, 1):
                        raise StoreError("invalid create-only result")
                    created = bool(rows[0][0])
                    if cur.nextset():
                        raise StoreError("unexpected additional result")
                finally:
                    cur.close()
            except Exception as exc:
                # Never replay a potentially committed transaction.
                dbmod.reset_connection()
                raise ProgramCreateOutcomeUnknown(
                    "create-only outcome unknown; reconcile program and audit"
                ) from exc
            if not created:
                raise DuplicateProgramError(program_id)

    def list_programs(self) -> List[Dict[str, Any]]:
        return self._q("SELECT * FROM missions.Programs")

    # -------------------------------------------------------------- missions

    def insert_mission(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        if self.get_mission(rec["missionId"]) is not None:
            raise DuplicateMissionError(rec["missionId"])
        if (
            self._q(
                "SELECT 1 AS x FROM missions.Programs WHERE ProgramId=?",
                rec["programId"],
            )
            == []
        ):
            raise StoreError(f"program {rec['programId']} does not exist")
        self._x(
            """
            INSERT INTO missions.Missions (
                MissionId, ProgramId, ParentMissionId, MissionType, MissionName,
                Description, RequestedBy, AccountableOwner, AssignedAgent,
                AssignedFleet, Priority, RiskClassification, Jurisdiction,
                CurrentState, DesiredState, ExecutionPlan, AcceptanceCriteria,
                ApprovalRequirements, Budget, ResourceLimits,
                CertificationRequirements, ExecutionStatus)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, N'PROPOSED')""",
            rec["missionId"],
            rec["programId"],
            rec.get("parentMissionId"),
            rec["missionType"],
            rec["missionName"],
            rec.get("description"),
            rec["requestedBy"],
            rec["accountableOwner"],
            rec.get("assignedAgent"),
            rec.get("assignedFleet"),
            rec.get("priority", 50),
            rec.get("riskClassification", "LOW"),
            rec.get("jurisdiction"),
            rec.get("currentState"),
            rec.get("desiredState"),
            _j(rec.get("executionPlan")),
            _j(rec.get("acceptanceCriteria")),
            _j(rec.get("approvalRequirements")),
            rec.get("budget"),
            _j(rec.get("resourceLimits")),
            _j(rec.get("certificationRequirements")),
        )
        m = self.get_mission(rec["missionId"])
        assert m is not None
        return m

    def get_mission(self, mission_id: str) -> Optional[Dict[str, Any]]:
        rows = self._q("SELECT * FROM missions.Missions WHERE MissionId=?", mission_id)
        return rows[0] if rows else None

    def list_missions(
        self,
        status: Optional[str] = None,
        program_id: Optional[str] = None,
        owner: Optional[str] = None,
        assigned_agent: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM missions.Missions WHERE 1=1"
        params: List[Any] = []
        if status:
            sql += " AND ExecutionStatus=?"
            params.append(status)
        if program_id:
            sql += " AND ProgramId=?"
            params.append(program_id)
        if owner:
            sql += " AND AccountableOwner=?"
            params.append(owner)
        if assigned_agent:
            sql += " AND AssignedAgent=?"
            params.append(assigned_agent)
        sql += " ORDER BY Priority ASC, CreatedAt ASC"
        return self._q(sql, *params)

    def set_mission_status(self, mission_id: str, to_status: str) -> Dict[str, Any]:
        n = self._x(
            """
            UPDATE missions.Missions
            SET ExecutionStatus=?,
                UpdatedAt=SYSUTCDATETIME(),
                StartedAt = CASE WHEN ?='EXECUTING' AND StartedAt IS NULL
                                 THEN SYSUTCDATETIME() ELSE StartedAt END,
                VerifiedAt = CASE WHEN ?='VERIFIED'
                                  THEN SYSUTCDATETIME() ELSE VerifiedAt END,
                CompletedAt = CASE WHEN ? IN ('COMPLETED','CANCELLED','ROLLED_BACK')
                                   THEN SYSUTCDATETIME() ELSE CompletedAt END
            WHERE MissionId=?""",
            to_status,
            to_status,
            to_status,
            to_status,
            mission_id,
        )
        if n == 0:
            raise MissionNotFoundError(mission_id)
        m = self.get_mission(mission_id)
        assert m is not None
        return m

    def set_mission_checkpoint(
        self, mission_id: str, checkpoint: Dict[str, Any]
    ) -> None:
        n = self._x(
            """
            UPDATE missions.Missions SET [Checkpoint]=?, UpdatedAt=SYSUTCDATETIME()
            WHERE MissionId=?""",
            _j(checkpoint),
            mission_id,
        )
        if n == 0:
            raise MissionNotFoundError(mission_id)

    def set_mission_assignee(
        self, mission_id: str, agent: Optional[str], fleet: Optional[str]
    ) -> Dict[str, Any]:
        n = self._x(
            """
            UPDATE missions.Missions
            SET AssignedAgent=?, AssignedFleet=?, UpdatedAt=SYSUTCDATETIME()
            WHERE MissionId=?""",
            agent,
            fleet,
            mission_id,
        )
        if n == 0:
            raise MissionNotFoundError(mission_id)
        m = self.get_mission(mission_id)
        assert m is not None
        return m

    # ---------------------------------------------------- transitions/history

    def transition_rule(self, from_status: str, to_status: str) -> Optional[bool]:
        rows = self._q(
            """
            SELECT RequiresApproval FROM missions.AllowedTransitions
            WHERE FromStatus=? AND ToStatus=?""",
            from_status,
            to_status,
        )
        if rows:
            return bool(rows[0]["requiresApproval"])
        rows = self._q(
            """
            SELECT RequiresApproval FROM missions.AllowedTransitions
            WHERE FromStatus='ANY' AND ToStatus=?""",
            to_status,
        )
        return bool(rows[0]["requiresApproval"]) if rows else None

    def append_history(
        self,
        mission_id: str,
        from_status: Optional[str],
        to_status: str,
        actor: str,
        reason: Optional[str],
        correlation_id: str,
    ) -> None:
        self._x(
            """
            INSERT INTO missions.MissionStateHistory
                (MissionId, FromStatus, ToStatus, Actor, Reason, CorrelationId)
            VALUES (?,?,?,?,?,?)""",
            mission_id,
            from_status,
            to_status,
            actor,
            reason,
            correlation_id,
        )

    def list_history(self, mission_id: str) -> List[Dict[str, Any]]:
        return self._q(
            """
            SELECT * FROM missions.MissionStateHistory
            WHERE MissionId=? ORDER BY StateHistoryId""",
            mission_id,
        )

    # ------------------------------------------------------------- approvals

    def append_approval(
        self,
        mission_id: str,
        approved_by: str,
        reference: str,
        scope: Optional[str],
        correlation_id: str,
    ) -> None:
        self._x(
            """
            INSERT INTO missions.MissionApprovals
                (MissionId, ApprovedBy, ApprovalReference, Scope, CorrelationId)
            VALUES (?,?,?,?,?)""",
            mission_id,
            approved_by,
            reference,
            scope,
            correlation_id,
        )

    def list_approvals(self, mission_id: str) -> List[Dict[str, Any]]:
        return self._q(
            """
            SELECT * FROM missions.MissionApprovals
            WHERE MissionId=? ORDER BY ApprovalId""",
            mission_id,
        )

    # ------------------------------------------------------------ references

    def append_reference(
        self,
        mission_id: str,
        kind: str,
        uri: str,
        description: Optional[str],
        correlation_id: str,
    ) -> None:
        self._x(
            """
            INSERT INTO missions.MissionReferences
                (MissionId, ReferenceKind, ReferenceUri, Description, CorrelationId)
            VALUES (?,?,?,?,?)""",
            mission_id,
            kind,
            uri,
            description,
            correlation_id,
        )

    def list_references(
        self, mission_id: str, kind: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if kind:
            return self._q(
                """
                SELECT * FROM missions.MissionReferences
                WHERE MissionId=? AND ReferenceKind=?
                ORDER BY ReferenceId""",
                mission_id,
                kind,
            )
        return self._q(
            """
            SELECT * FROM missions.MissionReferences
            WHERE MissionId=? ORDER BY ReferenceId""",
            mission_id,
        )

    # ----------------------------------------------------------- dependencies

    def add_dependency(self, mission_id: str, depends_on: str) -> None:
        if self.get_mission(mission_id) is None:
            raise MissionNotFoundError(mission_id)
        if self.get_mission(depends_on) is None:
            raise MissionNotFoundError(depends_on)
        self._x(
            """
            IF NOT EXISTS (SELECT 1 FROM missions.MissionDependencies
                           WHERE MissionId=? AND DependsOnMissionId=?)
            INSERT INTO missions.MissionDependencies (MissionId, DependsOnMissionId)
            VALUES (?,?)""",
            mission_id,
            depends_on,
            mission_id,
            depends_on,
        )

    def dependency_would_cycle(self, mission_id: str, depends_on: str) -> bool:
        # Recursive CTE: reachable set from depends_on; cycle iff mission_id in it.
        rows = self._q(
            """
            WITH deps AS (
                SELECT DependsOnMissionId AS d
                FROM missions.MissionDependencies WHERE MissionId=?
                UNION ALL
                SELECT md.DependsOnMissionId
                FROM missions.MissionDependencies md
                JOIN deps ON md.MissionId = deps.d
            )
            SELECT TOP 1 d FROM deps WHERE d=?""",
            depends_on,
            mission_id,
        )
        return bool(rows)

    def list_dependencies(self, mission_id: str) -> List[str]:
        rows = self._q(
            """
            SELECT DependsOnMissionId FROM missions.MissionDependencies
            WHERE MissionId=?""",
            mission_id,
        )
        return [r["dependsOnMissionId"] for r in rows]

    def list_dependents(self, mission_id: str) -> List[str]:
        rows = self._q(
            """
            SELECT MissionId FROM missions.MissionDependencies
            WHERE DependsOnMissionId=?""",
            mission_id,
        )
        return [r["missionId"] for r in rows]

    def dependency_status(self, mission_id: str) -> Tuple[bool, List[str]]:
        rows = self._q(
            """
            SELECT md.DependsOnMissionId
            FROM missions.MissionDependencies md
            JOIN missions.Missions m ON m.MissionId = md.DependsOnMissionId
            WHERE md.MissionId=? AND m.ExecutionStatus<>'COMPLETED'""",
            mission_id,
        )
        pending = [r["dependsOnMissionId"] for r in rows]
        return (len(pending) == 0, pending)

    # ---------------------------------------------------------- global status

    def global_status(self) -> List[Dict[str, Any]]:
        return self._q("SELECT * FROM missions.v_GlobalProgramStatus")

    # ------------------------------------------------------------- work items

    def enqueue(
        self,
        mission_id: str,
        work_type: str,
        payload: Dict[str, Any],
        idempotency_key: str,
        priority: int,
        max_attempts: int,
        correlation_id: str,
    ) -> Tuple[Dict[str, Any], bool]:
        if self.get_mission(mission_id) is None:
            raise MissionNotFoundError(mission_id)
        rows = self._q(
            """
            SELECT * FROM prime.WorkItems WHERE IdempotencyKey=?""",
            idempotency_key,
        )
        if rows:
            return rows[0], False
        wid = f"WI-{uuid.uuid4().hex[:16].upper()}"
        try:
            self._x(
                """
                INSERT INTO prime.WorkItems (
                    WorkItemId, MissionId, WorkType, Payload, IdempotencyKey,
                    Status, Priority, MaxAttempts, CorrelationId)
                VALUES (?,?,?,?,?, N'QUEUED', ?,?,?)""",
                wid,
                mission_id,
                work_type,
                _j(payload),
                idempotency_key,
                priority,
                max_attempts,
                correlation_id,
            )
        except Exception as exc:
            # Concurrent enqueue of the same key — return the winner's row.
            rows = self._q(
                "SELECT * FROM prime.WorkItems WHERE IdempotencyKey=?", idempotency_key
            )
            if rows:
                return rows[0], False
            raise StoreError(str(exc))
        item = self.get_work_item(wid)
        assert item is not None
        return item, True

    def get_work_item(self, work_item_id: str) -> Optional[Dict[str, Any]]:
        rows = self._q("SELECT * FROM prime.WorkItems WHERE WorkItemId=?", work_item_id)
        return rows[0] if rows else None

    def list_work_items(
        self, status: Optional[str] = None, mission_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM prime.WorkItems WHERE 1=1"
        params: List[Any] = []
        if status:
            sql += " AND Status=?"
            params.append(status)
        if mission_id:
            sql += " AND MissionId=?"
            params.append(mission_id)
        sql += " ORDER BY Priority ASC, CreatedAt ASC"
        return self._q(sql, *params)

    def acquire(
        self, worker_id: str, work_types: Optional[List[str]], lease_seconds: int
    ) -> Optional[Dict[str, Any]]:
        type_filter = ""
        params: List[Any] = []
        if work_types:
            type_filter = " AND WorkType IN (%s)" % ",".join("?" for _ in work_types)
            params.extend(work_types)
        sql = f"""
            UPDATE prime.WorkItems WITH (UPDLOCK, READPAST)
            SET Status='LEASED', LeaseOwner=?,
                LeaseExpiresAt=DATEADD(second, ?, SYSUTCDATETIME()),
                FencingToken=FencingToken+1, Attempts=Attempts+1,
                UpdatedAt=SYSUTCDATETIME()
            OUTPUT inserted.*
            WHERE WorkItemId = (
                SELECT TOP 1 WorkItemId FROM prime.WorkItems
                WHERE (Status='QUEUED'
                       OR (Status='LEASED' AND LeaseExpiresAt < SYSUTCDATETIME()))
                                    AND Attempts < MaxAttempts
                  {type_filter}
                ORDER BY Priority ASC, CreatedAt ASC)"""
        rows = self._q(sql, worker_id, lease_seconds, *params)
        return rows[0] if rows else None

    def _check_fence(
        self, work_item_id: str, fencing_token: int, worker_id: Optional[str] = None
    ) -> Dict[str, Any]:
        w = self.get_work_item(work_item_id)
        if w is None:
            raise StoreError(f"work item {work_item_id} not found")
        if w["status"] != "LEASED" or w["fencingToken"] != fencing_token:
            raise StaleLeaseError(
                f"stale fencing token for {work_item_id}: lease lost or expired"
            )
        if worker_id is not None and w["leaseOwner"] != worker_id:
            raise StaleLeaseError(
                f"{work_item_id} is leased by {w['leaseOwner']}, not {worker_id}"
            )
        return w

    def heartbeat_lease(
        self, worker_id: str, work_item_id: str, fencing_token: int, lease_seconds: int
    ) -> bool:
        self._check_fence(work_item_id, fencing_token, worker_id)
        self._x(
            """
            UPDATE prime.WorkItems
            SET LeaseExpiresAt=DATEADD(second, ?, SYSUTCDATETIME()),
                UpdatedAt=SYSUTCDATETIME()
            WHERE WorkItemId=? AND FencingToken=?""",
            lease_seconds,
            work_item_id,
            fencing_token,
        )
        self._x(
            """
            UPDATE prime.Workers SET LastHeartbeatAt=SYSUTCDATETIME()
            WHERE WorkerId=?""",
            worker_id,
        )
        return True

    def write_checkpoint(
        self,
        work_item_id: str,
        worker_id: str,
        fencing_token: int,
        state: Dict[str, Any],
    ) -> int:
        self._check_fence(work_item_id, fencing_token, worker_id)
        rows = self._q(
            """
            INSERT INTO prime.Checkpoints
                (WorkItemId, Seq, StateJson, WrittenBy, FencingToken)
            OUTPUT inserted.Seq
            SELECT ?,
                   COALESCE((SELECT MAX(Seq) FROM prime.Checkpoints
                             WHERE WorkItemId=?), 0) + 1,
                   ?, ?, ?""",
            work_item_id,
            work_item_id,
            _j(state),
            worker_id,
            fencing_token,
        )
        seq = int(rows[0]["seq"])
        item = self.get_work_item(work_item_id)
        if item:
            self.set_mission_checkpoint(
                item["missionId"],
                {
                    "workItemId": work_item_id,
                    "seq": seq,
                    "state": state,
                    "writtenAt": _iso(_now()),
                },
            )
        return seq

    def latest_checkpoint(self, work_item_id: str) -> Optional[Dict[str, Any]]:
        rows = self._q(
            """
            SELECT TOP 1 * FROM prime.Checkpoints
            WHERE WorkItemId=? ORDER BY Seq DESC""",
            work_item_id,
        )
        return rows[0] if rows else None

    def complete_work(
        self,
        worker_id: str,
        work_item_id: str,
        fencing_token: int,
        result: Optional[Dict[str, Any]],
    ) -> None:
        self._check_fence(work_item_id, fencing_token, worker_id)
        self._x(
            """
            UPDATE prime.WorkItems
            SET Status='COMPLETED', Result=?, CompletedAt=SYSUTCDATETIME(),
                UpdatedAt=SYSUTCDATETIME(), LeaseExpiresAt=NULL
            WHERE WorkItemId=? AND FencingToken=?""",
            _j(result),
            work_item_id,
            fencing_token,
        )

    def fail_work(
        self,
        worker_id: str,
        work_item_id: str,
        fencing_token: int,
        error: str,
        retryable: bool,
        correlation_id: str,
    ) -> str:
        w = self._check_fence(work_item_id, fencing_token, worker_id)
        retry = retryable and int(w["attempts"]) < int(w["maxAttempts"])
        if retry:
            self._x(
                """
                UPDATE prime.WorkItems
                SET Status='QUEUED', LastError=?, LeaseOwner=NULL,
                    LeaseExpiresAt=NULL, UpdatedAt=SYSUTCDATETIME()
                WHERE WorkItemId=?""",
                error,
                work_item_id,
            )
            return "REQUEUED"
        self._x(
            """
            UPDATE prime.WorkItems
            SET Status='DEAD_LETTERED', LastError=?, LeaseOwner=NULL,
                LeaseExpiresAt=NULL, UpdatedAt=SYSUTCDATETIME()
            WHERE WorkItemId=?""",
            error,
            work_item_id,
        )
        self._x(
            """
            INSERT INTO prime.DeadLetters
                (WorkItemId, MissionId, WorkType, Payload, Attempts, LastError,
                 Reason, CorrelationId)
            VALUES (?,?,?,?,?,?,?,?)""",
            work_item_id,
            w["missionId"],
            w["workType"],
            _j(w["payload"]),
            w["attempts"],
            error,
            "MAX_ATTEMPTS" if retryable else "NON_RETRYABLE",
            correlation_id,
        )
        return "DEAD_LETTERED"

    def sweep_expired(self) -> List[str]:
        rows = self._q(
            """
            UPDATE prime.WorkItems
            SET Status = CASE WHEN Attempts < MaxAttempts THEN 'QUEUED'
                              ELSE 'DEAD_LETTERED' END,
                LeaseOwner=NULL, LeaseExpiresAt=NULL, UpdatedAt=SYSUTCDATETIME()
            OUTPUT inserted.WorkItemId, inserted.Status,
                   inserted.MissionId, inserted.WorkType, inserted.Payload,
                   inserted.Attempts, inserted.CorrelationId
            WHERE Status='LEASED' AND LeaseExpiresAt < SYSUTCDATETIME()"""
        )
        out = []
        for r in rows:
            out.append(r["workItemId"])
            if r["status"] == "DEAD_LETTERED":
                self._x(
                    """
                    INSERT INTO prime.DeadLetters
                        (WorkItemId, MissionId, WorkType, Payload, Attempts,
                         LastError, Reason, CorrelationId)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    r["workItemId"],
                    r["missionId"],
                    r["workType"],
                    r["payload"] if isinstance(r["payload"], str) else _j(r["payload"]),
                    r["attempts"],
                    "lease expired, attempts exhausted",
                    "LEASE_EXPIRED_MAX_ATTEMPTS",
                    r["correlationId"],
                )
        return out

    def list_dead_letters(self) -> List[Dict[str, Any]]:
        return self._q("SELECT * FROM prime.DeadLetters ORDER BY DeadLetterId")

    # ---------------------------------------------------------------- workers

    def register_worker(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        self._x(
            """
            MERGE prime.Workers AS t
            USING (SELECT ? AS WorkerId) AS s ON t.WorkerId = s.WorkerId
            WHEN MATCHED THEN UPDATE SET WorkerKind=?, Host=?, Version=?,
                CapabilityTags=?, Status='ACTIVE',
                LastHeartbeatAt=SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT
                (WorkerId, WorkerKind, Host, Version, CapabilityTags)
                VALUES (?,?,?,?,?);""",
            rec["workerId"],
            rec.get("workerKind", "engineering"),
            rec.get("host"),
            rec.get("version"),
            _j(rec.get("capabilityTags") or []),
            rec["workerId"],
            rec.get("workerKind", "engineering"),
            rec.get("host"),
            rec.get("version"),
            _j(rec.get("capabilityTags") or []),
        )
        rows = self._q("SELECT * FROM prime.Workers WHERE WorkerId=?", rec["workerId"])
        return rows[0]

    def worker_heartbeat(self, worker_id: str) -> bool:
        n = self._x(
            """
            UPDATE prime.Workers SET LastHeartbeatAt=SYSUTCDATETIME()
            WHERE WorkerId=?""",
            worker_id,
        )
        return n > 0

    def list_workers(self) -> List[Dict[str, Any]]:
        return self._q("SELECT * FROM prime.Workers ORDER BY WorkerId")

    # ------------------------------------------------------------------ audit

    def append_audit(
        self,
        event_type: str,
        correlation_id: str,
        actor: str,
        mission_id: Optional[str],
        work_item_id: Optional[str],
        payload: Optional[Dict[str, Any]],
        causation_id: Optional[str],
    ) -> None:
        self._x(
            """
            INSERT INTO prime.AuditEvents
                (EventType, CorrelationId, CausationId, Actor, MissionId,
                 WorkItemId, Payload)
            VALUES (?,?,?,?,?,?,?)""",
            event_type,
            correlation_id,
            causation_id,
            actor,
            mission_id,
            work_item_id,
            _j(payload),
        )

    def list_audit(
        self, mission_id: Optional[str] = None, correlation_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM prime.AuditEvents WHERE 1=1"
        params: List[Any] = []
        if mission_id:
            sql += " AND MissionId=?"
            params.append(mission_id)
        if correlation_id:
            sql += " AND CorrelationId=?"
            params.append(correlation_id)
        sql += " ORDER BY AuditEventId"
        return self._q(sql, *params)

    # ---------------------------------------------------------------- agents

    def upsert_agent(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        self._x(
            """
            MERGE agents.Registry AS t
            USING (SELECT ? AS AgentId) AS s ON t.AgentId = s.AgentId
            WHEN MATCHED THEN UPDATE SET DisplayName=?, AgentKind=?,
                CapabilityTags=?, AuthorityTier=?, MaxRisk=?, Endpoint=?,
                PolicyVersion=?, Version = t.Version + 1,
                UpdatedAt=SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT
                (AgentId, DisplayName, AgentKind, CapabilityTags,
                 AuthorityTier, MaxRisk, Endpoint, PolicyVersion, Status)
                VALUES (?,?,?,?,?,?,?,?,?, N'ACTIVE');""",
            rec["agentId"],
            rec["displayName"],
            rec.get("agentKind", "fleet"),
            _j(rec.get("capabilityTags") or []),
            rec.get("authorityTier", "operator"),
            rec.get("maxRisk", "LOW"),
            rec.get("endpoint"),
            rec.get("policyVersion"),
            rec["agentId"],
            rec["displayName"],
            rec.get("agentKind", "fleet"),
            _j(rec.get("capabilityTags") or []),
            rec.get("authorityTier", "operator"),
            rec.get("maxRisk", "LOW"),
            rec.get("endpoint"),
            rec.get("policyVersion"),
        )
        rows = self._q("SELECT * FROM agents.Registry WHERE AgentId=?", rec["agentId"])
        return rows[0]

    def get_agent(self, agent_id: str) -> Optional[Dict[str, Any]]:
        rows = self._q("SELECT * FROM agents.Registry WHERE AgentId=?", agent_id)
        return rows[0] if rows else None

    def list_agents(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        if status:
            return self._q("SELECT * FROM agents.Registry WHERE Status=?", status)
        return self._q("SELECT * FROM agents.Registry")

    def match_agents(
        self, tags: List[str], risk_classification: str
    ) -> List[Dict[str, Any]]:
        return score_agents(
            self.list_agents(status="ACTIVE"), tags, risk_classification
        )

    # -------------------------------------------------------------- outcomes

    def append_outcome(
        self, mission_id: str, kind: str, scores: Dict[str, Any], correlation_id: str
    ) -> None:
        self._x(
            """
            INSERT INTO agents.Outcomes
                (MissionId, OutcomeKind, Scores, CorrelationId)
            VALUES (?,?,?,?)""",
            mission_id,
            kind,
            _j(scores),
            correlation_id,
        )

    def list_outcomes(self, mission_id: str) -> List[Dict[str, Any]]:
        return self._q(
            """
            SELECT * FROM agents.Outcomes
            WHERE MissionId=? ORDER BY OutcomeId""",
            mission_id,
        )


# ============================================================================
# Factory
# ============================================================================

_store_lock = threading.Lock()
_store: Optional[Any] = None


def get_store() -> Any:
    """MSSQL when configured+reachable, else in-memory (dev/test). With
    OMEGAPRIME_REQUIRE_MSSQL=1 the absence of MSSQL is fatal at startup."""
    global _store
    if _store is not None:
        return _store
    with _store_lock:
        if _store is not None:
            return _store
        conn = dbmod.get_connection()
        _store = MssqlStore(conn) if conn is not None else MemoryStore()
        return _store


def reset_store() -> None:
    """Test hook: drop the cached store."""
    global _store
    with _store_lock:
        _store = None


def backend_name() -> str:
    return type(get_store()).__name__
