# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Payment Orchestration Workflow - Round 15 Feature 1.
Visual workflow builder for complex multi-step payment flows.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class WorkflowStatus(Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    PAUSED = "PAUSED"

class StepAction(Enum):
    VALIDATE = "VALIDATE"
    SCREEN = "SCREEN"
    ROUTE = "ROUTE"
    SUBMIT = "SUBMIT"
    NOTIFY = "NOTIFY"
    APPROVE = "APPROVE"
    TRANSFORM = "TRANSFORM"
    ENRICH = "ENRICH"

@dataclass
class WorkflowStep:
    step_id: str = field(default_factory=lambda: f"WST-{uuid.uuid4().hex[:10]}")
    name: str = ""
    action: StepAction = StepAction.VALIDATE
    order: int = 0
    config: Dict[str, Any] = field(default_factory=dict)
    status: str = "PENDING"
    output: Dict[str, Any] = field(default_factory=dict)
    started_at: str = ""
    completed_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"step_id": self.step_id, "name": self.name, "action": self.action.value, "order": self.order, "status": self.status, "started_at": self.started_at, "completed_at": self.completed_at}

@dataclass
class Workflow:
    workflow_id: str = field(default_factory=lambda: f"WFL-{uuid.uuid4().hex[:10]}")
    name: str = ""
    description: str = ""
    status: WorkflowStatus = WorkflowStatus.DRAFT
    steps: List[WorkflowStep] = field(default_factory=list)
    executions: int = 0
    created_by: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"workflow_id": self.workflow_id, "name": self.name, "description": self.description, "status": self.status.value, "step_count": len(self.steps), "executions": self.executions, "created_by": self.created_by, "created_at": self.created_at}

@dataclass
class WorkflowExecution:
    execution_id: str = field(default_factory=lambda: f"WFX-{uuid.uuid4().hex[:10]}")
    workflow_id: str = ""
    kore_id: str = ""
    status: WorkflowStatus = WorkflowStatus.EXECUTING
    current_step: int = 0
    results: List[Dict[str, Any]] = field(default_factory=list)
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"execution_id": self.execution_id, "workflow_id": self.workflow_id, "kore_id": self.kore_id, "status": self.status.value, "current_step": self.current_step, "results_count": len(self.results), "started_at": self.started_at, "completed_at": self.completed_at}

class PaymentOrchestrationWorkflow:
    """Visual workflow builder for multi-step payment flows."""
    def __init__(self) -> None:
        self._workflows: Dict[str, Workflow] = {}
        self._executions: List[WorkflowExecution] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_workflow(self, name: str, description: str = "", steps: Optional[List[Dict[str, Any]]] = None, created_by: str = "") -> Workflow:
        wf = Workflow(name=name, description=description, created_by=created_by)
        for i, s in enumerate(steps or []):
            wf.steps.append(WorkflowStep(name=s.get("name", f"Step {i+1}"), action=StepAction(s.get("action", "VALIDATE")), order=i, config=s.get("config", {})))
        self._workflows[wf.workflow_id] = wf
        return wf

    def activate_workflow(self, workflow_id: str) -> Workflow:
        if workflow_id not in self._workflows: raise ValueError(f"Workflow {workflow_id} not found")
        self._workflows[workflow_id].status = WorkflowStatus.ACTIVE
        return self._workflows[workflow_id]

    def execute_workflow(self, workflow_id: str, kore_id: str = "", payment_data: Optional[Dict[str, Any]] = None) -> WorkflowExecution:
        if workflow_id not in self._workflows: raise ValueError(f"Workflow {workflow_id} not found")
        wf = self._workflows[workflow_id]
        execution = WorkflowExecution(workflow_id=workflow_id, kore_id=kore_id or f"KID-WFL-{uuid.uuid4().hex[:8]}")
        now = datetime.now(timezone.utc).isoformat()
        for step in wf.steps:
            step.status = "EXECUTING"
            step.started_at = now
            step.output = {"action": step.action.value, "result": "NOT_EVIDENCED"}
            step.status = "NOT_EVIDENCED"
            step.completed_at = now
            execution.results.append(step.to_dict())
            execution.current_step += 1
        execution.status = WorkflowStatus.COMPLETED
        execution.completed_at = now
        wf.executions += 1
        self._executions.append(execution)
        return execution

    def get_workflow(self, workflow_id: str) -> Optional[Workflow]:
        return self._workflows.get(workflow_id)

    def list_workflows(self, status: Optional[str] = None) -> List[Workflow]:
        wfs = list(self._workflows.values())
        if status:
            try:
                s = WorkflowStatus(status)
                wfs = [w for w in wfs if w.status == s]
            except ValueError: pass
        return sorted(wfs, key=lambda w: w.created_at, reverse=True)

    def list_executions(self, workflow_id: Optional[str] = None, limit: int = 100) -> List[WorkflowExecution]:
        execs = self._executions
        if workflow_id: execs = [e for e in execs if e.workflow_id == workflow_id]
        return execs[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        all_w = list(self._workflows.values())
        return {"total_workflows": len(all_w), "active": sum(1 for w in all_w if w.status == WorkflowStatus.ACTIVE), "total_executions": len(self._executions), "completed_executions": sum(1 for e in self._executions if e.status == WorkflowStatus.COMPLETED), "initialized_at": self._initialized_at}
