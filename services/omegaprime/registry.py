"""OmegaPrime Mission Registry — lifecycle enforcement over the store.

Enforces the directive §4.3 state machine: only transitions declared in
missions.AllowedTransitions (or the in-code mirror) are permitted, and
transitions marked RequiresApproval demand an approvalReference recorded in
the append-only approvals log. The registry records who approved — it does
not itself confer authority.

Additional integrity rules (fail-closed):
  * mission ids are immutable; duplicate registration is rejected
  * dependency graphs may not contain cycles
  * a mission cannot leave QUEUED -> ASSIGNED while dependencies are incomplete
  * every mutation appends a history row and an audit event with correlationId
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import models
from events import EventPublisher, new_correlation_id


class RegistryError(Exception):
    pass


class TransitionDenied(RegistryError):
    pass


class ApprovalRequired(RegistryError):
    pass


class DependencyViolation(RegistryError):
    pass


class CycleError(RegistryError):
    pass


class MissionRegistry:
    def __init__(self, store: Any, publisher: Optional[EventPublisher] = None):
        self._s = store
        self._pub = publisher

    # --------------------------------------------------------------- helpers

    def _cid(self, cid: Optional[str]) -> str:
        return cid or new_correlation_id()

    def _audit(
        self,
        event_type: str,
        cid: str,
        actor: str,
        mission_id: Optional[str],
        payload: Dict[str, Any],
        work_item_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> None:
        self._s.append_audit(
            event_type, cid, actor, mission_id, work_item_id, payload, causation_id
        )
        if self._pub is not None:
            self._pub.emit(
                event_type,
                cid,
                {"missionId": mission_id, "workItemId": work_item_id, **payload},
                severity="LOW",
                causation_id=causation_id,
            )

    # --------------------------------------------------------------- programs

    def upsert_program(
        self,
        program_id: str,
        name: str,
        description: Optional[str],
        owner: str,
        actor: str,
    ) -> Dict[str, Any]:
        cid = new_correlation_id()
        p = self._s.upsert_program(program_id, name, description, owner)
        self._audit(
            "omegaprime.program.upserted", cid, actor, None, {"programId": program_id}
        )
        return p

    def create_program_only(
        self,
        program_id: str,
        name: str,
        description: Optional[str],
        owner: str,
        actor: str,
        correlation_id: str,
    ) -> Dict[str, Any]:
        """Internal create-only primitive; caller must enforce authorization.

        This is deliberately not an HTTP/MCP route. The store commits the
        program and audit together. Broker emission is not a delivery receipt.
        """
        for value, limit in (
            (program_id, 64),
            (name, 256),
            (owner, 256),
            (actor, 256),
            (correlation_id, 128),
        ):
            if not isinstance(value, str) or not value.strip() or len(value) > limit:
                raise RegistryError("invalid create-only program identity")
        if description is not None and not isinstance(description, str):
            raise RegistryError("invalid create-only program description")
        self._s.create_program_only(
            program_id, name, description, owner, actor, correlation_id
        )
        if self._pub is not None:
            self._pub.emit(
                "omegaprime.program.created",
                correlation_id,
                {"programId": program_id},
                severity="LOW",
            )
        return {"programId": program_id, "correlationId": correlation_id}

    def list_programs(self) -> List[Dict[str, Any]]:
        return self._s.list_programs()

    # --------------------------------------------------------------- missions

    def register(self, req: "models.MissionRegisterRequest") -> Dict[str, Any]:
        cid = self._cid(req.correlationId)
        if req.missionType not in models.MISSION_TYPES:
            raise RegistryError(f"missionType must be one of {models.MISSION_TYPES}")
        risk = req.riskClassification.upper()
        if risk not in models.RISK_CLASSES:
            raise RegistryError(
                f"riskClassification must be one of {models.RISK_CLASSES}"
            )
        if req.parentMissionId and self._s.get_mission(req.parentMissionId) is None:
            raise RegistryError(f"parent mission {req.parentMissionId} does not exist")
        rec = req.model_dump()
        rec["riskClassification"] = risk
        m = self._s.insert_mission(rec)
        self._s.append_history(
            m["missionId"], None, "PROPOSED", req.requestedBy, "mission registered", cid
        )
        self._audit(
            "omegaprime.mission.registered",
            cid,
            req.requestedBy,
            m["missionId"],
            {"missionType": req.missionType, "riskClassification": risk},
        )
        return m

    def get(self, mission_id: str) -> Dict[str, Any]:
        m = self._s.get_mission(mission_id)
        if m is None:
            raise RegistryError(f"mission {mission_id} not found")
        return m

    def detail(self, mission_id: str) -> Dict[str, Any]:
        m = self.get(mission_id)
        return {
            **m,
            "dependencies": self._s.list_dependencies(mission_id),
            "dependents": self._s.list_dependents(mission_id),
            "history": self._s.list_history(mission_id),
            "approvals": self._s.list_approvals(mission_id),
            "references": self._s.list_references(mission_id),
            "workItems": self._s.list_work_items(mission_id=mission_id),
        }

    def list(
        self,
        status: Optional[str] = None,
        program_id: Optional[str] = None,
        owner: Optional[str] = None,
        assigned_agent: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        return self._s.list_missions(status, program_id, owner, assigned_agent)

    # -------------------------------------------------------------- lifecycle

    def transition(
        self, mission_id: str, req: "models.TransitionRequest"
    ) -> Dict[str, Any]:
        cid = self._cid(req.correlationId)
        to = req.toStatus.upper()
        if to not in models.MISSION_STATUSES:
            raise TransitionDenied(f"unknown status {req.toStatus}")
        m = self.get(mission_id)
        frm = m["executionStatus"]
        if frm == to:
            raise TransitionDenied(f"mission already {to}")
        if frm in models.TERMINAL_STATUSES:
            raise TransitionDenied(
                f"mission is terminal ({frm}); no further transitions"
            )

        requires_approval = self._s.transition_rule(frm, to)
        if requires_approval is None:
            raise TransitionDenied(f"{frm} -> {to} is not an allowed transition")

        if to == "ASSIGNED":
            done, pending = self._s.dependency_status(mission_id)
            if not done:
                raise DependencyViolation(
                    f"cannot assign {mission_id}: incomplete dependencies " f"{pending}"
                )
            if not (m.get("assignedAgent") or m.get("assignedFleet")):
                raise TransitionDenied(
                    "cannot assign: no assignedAgent or assignedFleet set"
                )

        if requires_approval:
            if not req.approvalReference or not req.approvedBy:
                raise ApprovalRequired(
                    f"{frm} -> {to} requires approvedBy + approvalReference "
                    "(runbook id, PNR ref, ticket or signed envelope hash)"
                )
            self._s.append_approval(
                mission_id, req.approvedBy, req.approvalReference, f"{frm}->{to}", cid
            )
            self._audit(
                "omegaprime.mission.approval.recorded",
                cid,
                req.approvedBy,
                mission_id,
                {"transition": f"{frm}->{to}", "reference": req.approvalReference},
            )

        m = self._s.set_mission_status(mission_id, to)
        self._s.append_history(mission_id, frm, to, req.actor, req.reason, cid)
        self._audit(
            "omegaprime.mission.transition",
            cid,
            req.actor,
            mission_id,
            {"from": frm, "to": to, "reason": req.reason},
        )
        return m

    def update_assignment(
        self,
        mission_id: str,
        agent: Optional[str],
        fleet: Optional[str],
        actor: str,
        correlation_id: Optional[str],
    ) -> Dict[str, Any]:
        """Set assignee while the mission is not yet executing."""
        m = self.get(mission_id)
        if (
            m["executionStatus"]
            in ("EXECUTING", "TESTING", "VERIFIED") + models.TERMINAL_STATUSES
        ):
            raise TransitionDenied(
                f"cannot reassign a mission in {m['executionStatus']}"
            )
        # Field update via a dedicated path keeps ExecutionStatus untouched.
        m = self._s.set_mission_assignee(mission_id, agent, fleet)
        cid = self._cid(correlation_id)
        self._audit(
            "omegaprime.mission.assigned",
            cid,
            actor,
            mission_id,
            {"assignedAgent": agent, "assignedFleet": fleet},
        )
        return m

    # ------------------------------------------------------------ dependencies

    def add_dependency(
        self,
        mission_id: str,
        depends_on: str,
        actor: str,
        correlation_id: Optional[str] = None,
    ) -> List[str]:
        cid = self._cid(correlation_id)
        if mission_id == depends_on:
            raise DependencyViolation("a mission cannot depend on itself")
        self.get(mission_id)
        self.get(depends_on)
        if self._s.dependency_would_cycle(mission_id, depends_on):
            raise CycleError(
                f"{mission_id} -> {depends_on} would create a dependency cycle"
            )
        self._s.add_dependency(mission_id, depends_on)
        self._audit(
            "omegaprime.mission.dependency.added",
            cid,
            actor,
            mission_id,
            {"dependsOn": depends_on},
        )
        return self._s.list_dependencies(mission_id)

    def add_reference(
        self, mission_id: str, req: "models.ReferenceRequest", actor: str
    ) -> List[Dict[str, Any]]:
        cid = self._cid(req.correlationId)
        kind = req.referenceKind.upper()
        if kind not in ("EVIDENCE", "INCIDENT", "CASE"):
            raise RegistryError("referenceKind must be EVIDENCE | INCIDENT | CASE")
        self.get(mission_id)
        self._s.append_reference(
            mission_id, kind, req.referenceUri, req.description, cid
        )
        self._audit(
            "omegaprime.mission.reference.added",
            cid,
            actor,
            mission_id,
            {"kind": kind, "uri": req.referenceUri},
        )
        return self._s.list_references(mission_id)

    # ---------------------------------------------------------------- queries

    def global_status(self) -> List[Dict[str, Any]]:
        return self._s.global_status()

    def status_views(self) -> Dict[str, Any]:
        """The shape General Benjii / dashboards query."""
        return {
            "programs": self._s.global_status(),
            "active": {
                s: self._s.list_missions(status=s)
                for s in ("QUEUED", "ASSIGNED", "EXECUTING", "TESTING")
            },
            "blocked": self._s.list_missions(status="BLOCKED"),
            "failed": self._s.list_missions(status="FAILED"),
            "awaitingApproval": self._s.list_missions(status="AWAITING_APPROVAL"),
            "completed": self._s.list_missions(status="COMPLETED"),
        }

    def audit_trail(
        self, mission_id: Optional[str] = None, correlation_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        return self._s.list_audit(mission_id, correlation_id)

    # ---------------------------------------------------------------- agents

    def register_agent(self, req: "models.AgentRegisterRequest") -> Dict[str, Any]:
        cid = self._cid(req.correlationId)
        rec = req.model_dump(exclude={"actor", "correlationId"})
        rec["maxRisk"] = rec["maxRisk"].upper()
        if rec["maxRisk"] not in models.RISK_CLASSES:
            raise RegistryError(f"maxRisk must be one of {models.RISK_CLASSES}")
        if rec["agentKind"] not in ("fleet", "worker", "external"):
            raise RegistryError("agentKind must be fleet | worker | external")
        a = self._s.upsert_agent(rec)
        self._audit(
            "omegaprime.agent.registered",
            cid,
            req.actor,
            None,
            {
                "agentId": req.agentId,
                "agentKind": rec["agentKind"],
                "maxRisk": rec["maxRisk"],
            },
        )
        return a

    def get_agent(self, agent_id: str) -> Dict[str, Any]:
        a = self._s.get_agent(agent_id)
        if a is None:
            raise RegistryError(f"agent {agent_id} not found")
        return a

    def list_agents(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        return self._s.list_agents(status)

    # --------------------------------------------------------- approval inbox

    def approval_inbox(self) -> List[Dict[str, Any]]:
        """Missions parked on a human decision, newest-waiting last. Each entry
        carries the last history row so reviewers see what triggered it."""
        out = []
        for m in self._s.list_missions(status="AWAITING_APPROVAL"):
            history = self._s.list_history(m["missionId"])
            out.append(
                {
                    "missionId": m["missionId"],
                    "missionName": m["missionName"],
                    "missionType": m["missionType"],
                    "riskClassification": m["riskClassification"],
                    "requestedBy": m["requestedBy"],
                    "accountableOwner": m["accountableOwner"],
                    "waitingSince": m["updatedAt"],
                    "lastTransition": history[-1] if history else None,
                    "approvals": len(self._s.list_approvals(m["missionId"])),
                }
            )
        return out

    def grant_approval(
        self, mission_id: str, req: "models.ApprovalGrantRequest"
    ) -> Dict[str, Any]:
        """Grant the pending gate: records the approval and performs
        AWAITING_APPROVAL -> APPROVED in one audited call."""
        m = self.get(mission_id)
        if m["executionStatus"] != "AWAITING_APPROVAL":
            raise TransitionDenied(
                f"mission {mission_id} is {m['executionStatus']}, "
                "not awaiting approval"
            )
        return self.transition(
            mission_id,
            models.TransitionRequest(
                toStatus="APPROVED",
                actor=req.actor,
                reason=req.reason,
                approvalReference=req.approvalReference,
                approvedBy=req.approvedBy,
                correlationId=req.correlationId,
            ),
        )

    # ---------------------------------------------------------- fleet control

    @staticmethod
    def _counts(rows: List[Dict[str, Any]], key: str) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for r in rows:
            k = str(r.get(key) or "UNKNOWN")
            out[k] = out.get(k, 0) + 1
        return out

    def fleet_overview(self, stale_seconds: int = 90) -> Dict[str, Any]:
        """Wave 003 read-model: one aggregate snapshot of the universal agent
        fleet — registry agents, kernel workers (with heartbeat staleness),
        durable work items, dead letters, missions and the approval backlog.
        Read-only; mutating control stays on the gated paths."""
        agents = self._s.list_agents()
        workers = self._s.list_workers()
        items = self._s.list_work_items()
        missions = self._s.list_missions()
        dead = self._s.list_dead_letters()
        now = datetime.now(timezone.utc)

        def _age_seconds(ts: Any) -> Optional[float]:
            if not ts:
                return None
            try:
                t = ts if isinstance(ts, datetime) else datetime.fromisoformat(
                    str(ts).replace("Z", "+00:00")
                )
                if t.tzinfo is None:
                    t = t.replace(tzinfo=timezone.utc)
                return (now - t).total_seconds()
            except (TypeError, ValueError):
                return None

        worker_rows = []
        for w in workers:
            age = _age_seconds(w.get("lastHeartbeatAt"))
            worker_rows.append(
                {
                    "workerId": w.get("workerId"),
                    "lastHeartbeatAt": w.get("lastHeartbeatAt"),
                    "heartbeatAgeSeconds": (
                        round(age, 1) if age is not None else None
                    ),
                    "state": (
                        "STALE"
                        if age is None or age > stale_seconds
                        else "ACTIVE"
                    ),
                }
            )

        return {
            "generatedAt": now.isoformat(),
            "agents": {
                "total": len(agents),
                "byStatus": self._counts(agents, "status"),
                "byKind": self._counts(agents, "agentKind"),
                "byAuthorityTier": self._counts(agents, "authorityTier"),
            },
            "workers": {
                "total": len(worker_rows),
                "active": sum(1 for w in worker_rows if w["state"] == "ACTIVE"),
                "stale": sum(1 for w in worker_rows if w["state"] == "STALE"),
                "staleAfterSeconds": stale_seconds,
                "detail": worker_rows,
            },
            "workItems": {
                "total": len(items),
                "byStatus": self._counts(items, "status"),
            },
            "deadLetters": {"total": len(dead)},
            "missions": {
                "total": len(missions),
                "byStatus": self._counts(missions, "executionStatus"),
            },
            "approvals": {
                "awaiting": len(self._s.list_missions(status="AWAITING_APPROVAL"))
            },
            "programs": self._s.global_status(),
        }

    def fleet_agent_detail(self, agent_id: str) -> Dict[str, Any]:
        """Per-agent drill-down: registry record, missions assigned to the
        agent or its fleet identity, and outcomes across those missions."""
        agent = self.get_agent(agent_id)
        missions = self._s.list_missions(assigned_agent=agent_id)
        fleet_missions = [
            m for m in self._s.list_missions()
            if (m.get("assignedFleet") or "").lower() == agent_id.lower()
        ]
        seen = {m["missionId"] for m in missions}
        merged = missions + [m for m in fleet_missions if m["missionId"] not in seen]

        outcomes: List[Dict[str, Any]] = []
        for m in merged:
            outcomes.extend(self._s.list_outcomes(m["missionId"]))

        return {
            "agent": agent,
            "missions": {
                "assigned": len(missions),
                "fleetScoped": len(fleet_missions),
                "total": len(merged),
                "byStatus": self._counts(merged, "executionStatus"),
                "items": [
                    {
                        "missionId": m["missionId"],
                        "missionName": m["missionName"],
                        "executionStatus": m["executionStatus"],
                        "assignedAgent": m.get("assignedAgent"),
                        "assignedFleet": m.get("assignedFleet"),
                        "priority": m.get("priority"),
                        "updatedAt": m.get("updatedAt"),
                    }
                    for m in merged
                ],
            },
            "outcomes": outcomes,
        }
