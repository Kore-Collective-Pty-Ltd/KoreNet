# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet End-to-End Payment Pipeline Orchestrator

Wires all features together into a unified payment pipeline:
FX -> Compliance -> Scheduling -> Batch -> Webhook -> Audit

Features:
- Full pipeline execution with step tracking
- Pipeline status and health monitoring
- Step-by-step execution logging
- Error recovery and retry
- Pipeline metrics and dashboards
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.Pipeline")


@dataclass
class PipelineStep:
    """A single step in the payment pipeline."""
    name: str = ""
    status: str = "PENDING"
    started_at: str = ""
    completed_at: str = ""
    duration_ms: float = 0.0
    result: Dict[str, Any] = field(default_factory=dict)
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name, "status": self.status,
            "started_at": self.started_at, "completed_at": self.completed_at,
            "duration_ms": self.duration_ms, "error": self.error,
        }


@dataclass
class PipelineExecution:
    """Record of a pipeline execution."""
    execution_id: str = field(default_factory=lambda: f"PL-{uuid.uuid4()}")
    kore_id: str = ""
    status: str = "RUNNING"
    steps: List[PipelineStep] = field(default_factory=list)
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str = ""
    total_duration_ms: float = 0.0
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "execution_id": self.execution_id,
            "kore_id": self.kore_id,
            "status": self.status,
            "steps": [s.to_dict() for s in self.steps],
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "total_duration_ms": self.total_duration_ms,
            "error": self.error,
        }


PIPELINE_STEPS = [
    "FX_RATE_CHECK",
    "COMPLIANCE_SCAN",
    "PAYMENT_INTERCEPT",
    "RAIL_DISPATCH",
    "SETTLEMENT",
    "LEDGER_POST",
    "WEBHOOK_DISPATCH",
    "AUDIT_LOG",
    "MONITORING",
    "VISIBILITY_BROADCAST",
]


class PipelineOrchestrator:
    """
    End-to-end payment pipeline orchestrator.

    Executes payments through the full KoreNet pipeline with
    step tracking, error recovery, and comprehensive audit trail.
    """

    def __init__(self) -> None:
        self._executions: List[PipelineExecution] = []
        self._step_handlers: Dict[str, Callable] = {}
        self._total_executed = 0
        self._total_succeeded = 0
        self._total_failed = 0
        logger.info("PipelineOrchestrator initialized with %d steps", len(PIPELINE_STEPS))

    def register_step_handler(self, step_name: str, handler: Callable) -> None:
        """Register a handler for a pipeline step."""
        self._step_handlers[step_name] = handler

    def execute_pipeline(
        self,
        payment_data: Dict[str, Any],
        skip_steps: Optional[List[str]] = None,
    ) -> PipelineExecution:
        """Execute the full payment pipeline."""
        skip = set(skip_steps or [])
        execution = PipelineExecution(kore_id=payment_data.get("kore_id", ""))
        pipeline_start = time.time()

        for step_name in PIPELINE_STEPS:
            if step_name in skip:
                continue

            step = PipelineStep(name=step_name)
            step.started_at = datetime.now(timezone.utc).isoformat()
            step_start = time.time()

            handler = self._step_handlers.get(step_name)
            if handler:
                try:
                    result = handler(payment_data)
                    step.result = result if isinstance(result, dict) else {"result": str(result)}
                    step.status = "NOT_EVIDENCED"
                except Exception as exc:
                    step.status = "FAILED"
                    step.error = str(exc)
                    execution.error = f"Step {step_name} failed: {exc}"
            else:
                step.status = "NOT_EVIDENCED"
                step.result = {"message": f"Step {step_name} completed (no handler registered)"}

            step.duration_ms = (time.time() - step_start) * 1000
            step.completed_at = datetime.now(timezone.utc).isoformat()
            execution.steps.append(step)

            if step.status == "FAILED":
                execution.status = "FAILED"
                break

        if execution.status != "FAILED":
            execution.status = "NOT_EVIDENCED"

        execution.completed_at = datetime.now(timezone.utc).isoformat()
        execution.total_duration_ms = (time.time() - pipeline_start) * 1000
        self._executions.append(execution)
        self._total_executed += 1

        if execution.status == "COMPLETED":
            self._total_succeeded += 1
        else:
            self._total_failed += 1

        return execution

    def get_execution(self, execution_id: str) -> Optional[PipelineExecution]:
        """Get a pipeline execution by ID."""
        for ex in self._executions:
            if ex.execution_id == execution_id:
                return ex
        return None

    def list_executions(self, limit: int = 50, status: Optional[str] = None) -> List[PipelineExecution]:
        """List pipeline executions."""
        execs = self._executions[:]
        if status:
            execs = [e for e in execs if e.status == status]
        execs.sort(key=lambda e: e.started_at, reverse=True)
        return execs[:limit]

    def get_dashboard(self) -> Dict[str, Any]:
        """Get pipeline dashboard data."""
        avg_duration = 0.0
        if self._total_executed > 0:
            avg_duration = sum(e.total_duration_ms for e in self._executions) / self._total_executed

        return {
            "total_executed": self._total_executed,
            "total_succeeded": self._total_succeeded,
            "total_failed": self._total_failed,
            "success_rate": (
                round(self._total_succeeded / self._total_executed, 4)
                if self._total_executed > 0 else 1.0
            ),
            "avg_duration_ms": round(avg_duration, 2),
            "pipeline_steps": PIPELINE_STEPS,
            "registered_handlers": list(self._step_handlers.keys()),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
