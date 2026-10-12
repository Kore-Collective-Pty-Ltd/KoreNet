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

    def _audit(self, event_type: str, cid: str, actor: str,
               mission_id: Optional[str], payload: Dict[str, Any],
               work_item_id: Optional[str] = None,
               causation_id: Optional[str] = None) -> None:
        self._s.append_audit(event_type, cid, actor, mission_id,
                             work_item_id, payload, causation_id)
        if self._pub is not None:
            self._pub.emit(event_type, cid,
                           {"missionId": mission_id, "workItemId": work_item_id,
                            **payload},
                           severity="LOW",
                           causation_id=causation_id)

    # --------------------------------------------------------------- programs

    def upsert_program(self, program_id: str, name: str,
                       description: Optional[str], owner: str,
                       actor: str) -> Dict[str, Any]:
        cid = new_correlation_id()
        p = self._s.upsert_program(program_id, name, description, owner)
        self._audit("omegaprime.program.upserted", cid, actor, None,
                    {"programId": program_id})
        return p

    def list_programs(self) -> List[Dict[str, Any]]:
        return self._s.list_programs()

    # --------------------------------------------------------------- missions

    def register(self, req: "models.MissionRegisterRequest") -> Dict[str, Any]:
        cid = self._cid(req.correlationId)
        if req.missionType not in models.MISSION_TYPES:
            raise RegistryError(
                f"missionType must be one of {models.MISSION_TYPES}")
        risk = req.riskClassification.upper()
        if risk not in models.RISK_CLASSES:
            raise RegistryError(
                f"riskClassification must be one of {models.RISK_CLASSES}")
        if req.parentMissionId and \
                self._s.get_mission(req.parentMissionId) is None:
            raise RegistryError(
                f"parent mission {req.parentMissionId} does not exist")
        rec = req.model_dump()
        rec["riskClassification"] = risk
        m = self._s.insert_mission(rec)
        self._s.append_history(m["missionId"], None, "PROPOSED",
                               req.requestedBy, "mission registered", cid)
        self._audit("omegaprime.mission.registered", cid, req.requestedBy,
                    m["missionId"], {"missionType": req.missionType,
                                     "riskClassification": risk})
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

    def list(self, status: Optional[str] = None,
             program_id: Optional[str] = None, owner: Optional[str] = None,
             assigned_agent: Optional[str] = None) -> List[Dict[str, Any]]:
        return self._s.list_missions(status, program_id, owner, assigned_agent)

    # -------------------------------------------------------------- lifecycle

    def transition(self, mission_id: str,
                   req: "models.TransitionRequest") -> Dict[str, Any]:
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
                f"mission is terminal ({frm}); no further transitions")

        requires_approval = self._s.transition_rule(frm, to)
        if requires_approval is None:
            raise TransitionDenied(f"{frm} -> {to} is not an allowed transition")

        if to == "ASSIGNED":
            done, pending = self._s.dependency_status(mission_id)
            if not done:
                raise DependencyViolation(
                    f"cannot assign {mission_id}: incomplete dependencies "
                    f"{pending}")
            if not (m.get("assignedAgent") or m.get("assignedFleet")):
                raise TransitionDenied(
                    "cannot assign: no assignedAgent or assignedFleet set")

        if requires_approval:
            if not req.approvalReference or not req.approvedBy:
                raise ApprovalRequired(
                    f"{frm} -> {to} requires approvedBy + approvalReference "
                    "(runbook id, PNR ref, ticket or signed envelope hash)")
            self._s.append_approval(mission_id, req.approvedBy,
                                    req.approvalReference,
                                    f"{frm}->{to}", cid)
            self._audit("omegaprime.mission.approval.recorded", cid,
                        req.approvedBy, mission_id,
                        {"transition": f"{frm}->{to}",
                         "reference": req.approvalReference})

        m = self._s.set_mission_status(mission_id, to)
        self._s.append_history(mission_id, frm, to, req.actor, req.reason, cid)
        self._audit("omegaprime.mission.transition", cid, req.actor,
                    mission_id, {"from": frm, "to": to,
                                 "reason": req.reason})
        return m

    def update_assignment(self, mission_id: str, agent: Optional[str],
                          fleet: Optional[str], actor: str,
                          correlation_id: Optional[str]) -> Dict[str, Any]:
        """Set assignee while the mission is not yet executing."""
        m = self.get(mission_id)
        if m["executionStatus"] in ("EXECUTING", "TESTING", "VERIFIED") + \
                models.TERMINAL_STATUSES:
            raise TransitionDenied(
                f"cannot reassign a mission in {m['executionStatus']}")
        # Field update via a dedicated path keeps ExecutionStatus untouched.
        m = self._s.set_mission_assignee(mission_id, agent, fleet)
        cid = self._cid(correlation_id)
        self._audit("omegaprime.mission.assigned", cid, actor, mission_id,
                    {"assignedAgent": agent, "assignedFleet": fleet})
        return m

    # ------------------------------------------------------------ dependencies

    def add_dependency(self, mission_id: str, depends_on: str,
                       actor: str,
                       correlation_id: Optional[str] = None) -> List[str]:
        cid = self._cid(correlation_id)
        if mission_id == depends_on:
            raise DependencyViolation("a mission cannot depend on itself")
        self.get(mission_id)
        self.get(depends_on)
        if self._s.dependency_would_cycle(mission_id, depends_on):
            raise CycleError(
                f"{mission_id} -> {depends_on} would create a dependency cycle")
        self._s.add_dependency(mission_id, depends_on)
        self._audit("omegaprime.mission.dependency.added", cid, actor,
                    mission_id, {"dependsOn": depends_on})
        return self._s.list_dependencies(mission_id)

    def add_reference(self, mission_id: str,
                      req: "models.ReferenceRequest",
                      actor: str) -> List[Dict[str, Any]]:
        cid = self._cid(req.correlationId)
        kind = req.referenceKind.upper()
        if kind not in ("EVIDENCE", "INCIDENT", "CASE"):
            raise RegistryError(
                "referenceKind must be EVIDENCE | INCIDENT | CASE")
        self.get(mission_id)
        self._s.append_reference(mission_id, kind, req.referenceUri,
                                 req.description, cid)
        self._audit("omegaprime.mission.reference.added", cid, actor,
                    mission_id, {"kind": kind, "uri": req.referenceUri})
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
                for s in ("QUEUED", "ASSIGNED", "EXECUTING", "TESTING")},
            "blocked": self._s.list_missions(status="BLOCKED"),
            "failed": self._s.list_missions(status="FAILED"),
            "awaitingApproval":
                self._s.list_missions(status="AWAITING_APPROVAL"),
            "completed": self._s.list_missions(status="COMPLETED"),
        }

    def audit_trail(self, mission_id: Optional[str] = None,
                    correlation_id: Optional[str] = None) -> List[Dict[str, Any]]:
        return self._s.list_audit(mission_id, correlation_id)

    # --------------------------------------------- KUAO capabilities/outcomes

    def upsert_capability(self, req: "models.CapabilityUpsertRequest"
                          ) -> Dict[str, Any]:
        """Agent capability registry write (§4.2). Audited — a capability row
        describes what an agent MAY be offered; it confers no authority."""
        if req.maxAutonomy not in models.AUTONOMY_LEVELS:
            raise RegistryError(
                f"maxAutonomy must be one of {models.AUTONOMY_LEVELS}")
        if req.status not in ("ACTIVE", "SUSPENDED", "RETIRED"):
            raise RegistryError("status must be ACTIVE|SUSPENDED|RETIRED")
        cid = self._cid(req.correlationId)
        rec = req.model_dump()
        rec.pop("actor", None)
        rec.pop("correlationId", None)
        c = self._s.upsert_capability(rec)
        self._audit("omegaprime.kuao.capability.upserted", cid, req.actor,
                    None, {"agentId": req.agentId,
                           "maxAutonomy": req.maxAutonomy,
                           "skills": req.skills, "workTypes": req.workTypes})
        return c

    def record_outcome(self, mission_id: str,
                       req: "models.OutcomeRecordRequest") -> List[Dict[str, Any]]:
        """Learning-feedback write (§3). Append-only."""
        if req.outcome not in ("PASS", "FAIL", "PARTIAL"):
            raise RegistryError("outcome must be PASS|FAIL|PARTIAL")
        self.get(mission_id)
        cid = self._cid(req.correlationId)
        self._s.append_outcome(mission_id, req.outcome, req.score,
                               req.metrics, req.agentId, req.recordedBy, cid)
        self._audit("omegaprime.kuao.outcome.recorded", cid, req.recordedBy,
                    mission_id, {"outcome": req.outcome, "score": req.score,
                                 "agentId": req.agentId})
        return self._s.list_outcomes(mission_id=mission_id)
