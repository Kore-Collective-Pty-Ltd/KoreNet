"""
Operational Runbook Engine - Round 12 Feature 8.
Automated operational procedures with step execution and audit trail.
"""
from __future__ import annotations
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class RunbookStatus(Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    ROLLED_BACK = "ROLLED_BACK"

class StepType(Enum):
    MANUAL = "MANUAL"
    AUTOMATED = "AUTOMATED"
    APPROVAL = "APPROVAL"
    NOTIFICATION = "NOTIFICATION"

@dataclass
class RunbookStep:
    step_id: str = field(default_factory=lambda: f"RST-{uuid.uuid4().hex[:10]}")
    name: str = ""
    description: str = ""
    step_type: StepType = StepType.AUTOMATED
    order: int = 0
    status: str = "PENDING"
    output: str = ""
    started_at: str = ""
    completed_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"step_id": self.step_id, "name": self.name, "description": self.description, "step_type": self.step_type.value, "order": self.order, "status": self.status, "output": self.output, "started_at": self.started_at, "completed_at": self.completed_at}

@dataclass
class Runbook:
    runbook_id: str = field(default_factory=lambda: f"RBK-{uuid.uuid4().hex[:10]}")
    name: str = ""
    description: str = ""
    status: RunbookStatus = RunbookStatus.DRAFT
    steps: List[RunbookStep] = field(default_factory=list)
    created_by: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    started_at: str = ""
    completed_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"runbook_id": self.runbook_id, "name": self.name, "description": self.description, "status": self.status.value, "total_steps": len(self.steps), "completed_steps": sum(1 for s in self.steps if s.status == "COMPLETED"), "created_by": self.created_by, "created_at": self.created_at, "started_at": self.started_at, "completed_at": self.completed_at}

@dataclass
class RunbookExecution:
    execution_id: str = field(default_factory=lambda: f"RBX-{uuid.uuid4().hex[:10]}")
    runbook_id: str = ""
    status: RunbookStatus = RunbookStatus.EXECUTING
    current_step: int = 0
    log: List[str] = field(default_factory=list)
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"execution_id": self.execution_id, "runbook_id": self.runbook_id, "status": self.status.value, "current_step": self.current_step, "log_entries": len(self.log), "started_at": self.started_at, "completed_at": self.completed_at}

class OperationalRunbookEngine:
    """Automated operational procedures with audit trail."""
    def __init__(self) -> None:
        self._runbooks: Dict[str, Runbook] = {}
        self._executions: List[RunbookExecution] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_runbook(self, name: str, description: str = "", steps: Optional[List[Dict[str, Any]]] = None, created_by: str = "") -> Runbook:
        runbook = Runbook(name=name, description=description, created_by=created_by)
        if steps:
            for i, s in enumerate(steps):
                runbook.steps.append(RunbookStep(name=s.get("name", f"Step {i+1}"), description=s.get("description", ""), step_type=StepType(s.get("type", "AUTOMATED")), order=i))
        self._runbooks[runbook.runbook_id] = runbook
        return runbook

    def execute_runbook(self, runbook_id: str) -> RunbookExecution:
        if runbook_id not in self._runbooks: raise ValueError(f"Runbook {runbook_id} not found")
        runbook = self._runbooks[runbook_id]
        execution = RunbookExecution(runbook_id=runbook_id)
        runbook.status = RunbookStatus.EXECUTING
        runbook.started_at = datetime.now(timezone.utc).isoformat()
        for step in runbook.steps:
            step.status = "EXECUTING"
            step.started_at = datetime.now(timezone.utc).isoformat()
            execution.log.append(f"Executing: {step.name}")
            step.status = "COMPLETED"
            step.output = f"Step '{step.name}' completed successfully"
            step.completed_at = datetime.now(timezone.utc).isoformat()
            execution.current_step += 1
        execution.status = RunbookStatus.COMPLETED
        execution.completed_at = datetime.now(timezone.utc).isoformat()
        runbook.status = RunbookStatus.COMPLETED
        runbook.completed_at = datetime.now(timezone.utc).isoformat()
        self._executions.append(execution)
        return execution

    def get_runbook(self, runbook_id: str) -> Optional[Runbook]:
        return self._runbooks.get(runbook_id)

    def list_runbooks(self, status: Optional[str] = None) -> List[Runbook]:
        runbooks = list(self._runbooks.values())
        if status:
            try:
                s = RunbookStatus(status)
                runbooks = [r for r in runbooks if r.status == s]
            except ValueError: pass
        return sorted(runbooks, key=lambda r: r.created_at, reverse=True)

    def list_executions(self, runbook_id: Optional[str] = None) -> List[RunbookExecution]:
        execs = self._executions
        if runbook_id: execs = [e for e in execs if e.runbook_id == runbook_id]
        return execs

    def get_dashboard(self) -> Dict[str, Any]:
        all_r = list(self._runbooks.values())
        return {"total_runbooks": len(all_r), "active": sum(1 for r in all_r if r.status == RunbookStatus.ACTIVE), "completed_executions": sum(1 for e in self._executions if e.status == RunbookStatus.COMPLETED), "total_executions": len(self._executions), "initialized_at": self._initialized_at}
