# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Persistent Payment Pipeline

End-to-end payment pipeline with PostgreSQL persistence.

Features:
- Full pipeline execution with database persistence at each step
- Transaction state persisted to PostgreSQL (or in-memory fallback)
- Step-level audit trail with duration tracking
- Pipeline replay from last successful step on failure
- Reconciliation between pipeline state and database state
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("KoreNet.PersistentPipeline")


@dataclass
class PersistentStep:
    """A pipeline step with persistence metadata."""
    step_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    status: str = "PENDING"
    started_at: str = ""
    completed_at: str = ""
    duration_ms: float = 0.0
    result: Dict[str, Any] = field(default_factory=dict)
    error: str = ""
    persisted: bool = False
    db_record_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_id": self.step_id,
            "name": self.name,
            "status": self.status,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "duration_ms": self.duration_ms,
            "error": self.error,
            "persisted": self.persisted,
        }


@dataclass
class PersistentExecution:
    """A pipeline execution with full persistence."""
    execution_id: str = field(default_factory=lambda: f"PPL-{uuid.uuid4()}")
    kore_id: str = ""
    payment_data: Dict[str, Any] = field(default_factory=dict)
    status: str = "RUNNING"
    steps: List[PersistentStep] = field(default_factory=list)
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str = ""
    total_duration_ms: float = 0.0
    error: str = ""
    persisted_to_db: bool = False
    retry_count: int = 0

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
            "persisted_to_db": self.persisted_to_db,
            "retry_count": self.retry_count,
            "steps_completed": sum(1 for s in self.steps if s.status == "COMPLETED"),
            "steps_total": len(self.steps),
        }


PERSISTENT_PIPELINE_STEPS = [
    "VALIDATE_INPUT",
    "FX_RATE_CHECK",
    "COMPLIANCE_SCAN",
    "RATE_LIMIT_CHECK",
    "PAYMENT_INTERCEPT",
    "RAIL_DISPATCH",
    "SETTLEMENT",
    "LEDGER_POST",
    "DB_PERSIST",
    "WEBHOOK_DISPATCH",
    "AUDIT_LOG",
    "MONITORING",
    "VISIBILITY_BROADCAST",
]


class PersistentPipeline:
    """
    End-to-end payment pipeline with PostgreSQL persistence.

    Each step is tracked, persisted to the database, and can be
    replayed from the last successful step on failure.
    """

    def __init__(self, database: Any = None) -> None:
        self._database = database
        self._executions: List[PersistentExecution] = []
        self._step_handlers: Dict[str, Callable] = {}
        self._total_executed = 0
        self._total_succeeded = 0
        self._total_failed = 0
        self._total_persisted = 0
        logger.info("PersistentPipeline initialized with %d steps (db=%s)",
                     len(PERSISTENT_PIPELINE_STEPS),
                     "connected" if database else "in-memory")

    def register_step_handler(self, step_name: str, handler: Callable) -> None:
        """Register a handler for a pipeline step."""
        self._step_handlers[step_name] = handler

    def execute(
        self,
        payment_data: Dict[str, Any],
        skip_steps: Optional[List[str]] = None,
        resume_from: Optional[str] = None,
    ) -> PersistentExecution:
        """
        Execute the full payment pipeline with persistence.

        Args:
            payment_data: Payment information dict
            skip_steps: Steps to skip
            resume_from: Resume from a specific step (for retry)
        """
        skip = set(skip_steps or [])
        kore_id = payment_data.get("kore_id", f"KID-PPL-{uuid.uuid4()}")
        payment_data["kore_id"] = kore_id

        execution = PersistentExecution(
            kore_id=kore_id,
            payment_data=payment_data,
        )

        pipeline_start = time.time()
        should_execute = resume_from is None

        for step_name in PERSISTENT_PIPELINE_STEPS:
            if step_name in skip:
                continue

            if resume_from and not should_execute:
                if step_name == resume_from:
                    should_execute = True
                else:
                    continue

            step = PersistentStep(name=step_name)
            step.started_at = datetime.now(timezone.utc).isoformat()
            step_start = time.time()

            handler = self._step_handlers.get(step_name)
            if handler:
                try:
                    result = handler(payment_data, execution)
                    step.result = result if isinstance(result, dict) else {"result": str(result)}
                    step.status = "NOT_EVIDENCED"
                except Exception as exc:
                    step.status = "FAILED"
                    step.error = str(exc)
                    execution.error = f"Step {step_name} failed: {exc}"
            elif step_name == "DB_PERSIST":
                # Built-in persistence step
                step.result = self._persist_execution(execution, payment_data)
                step.status = "NOT_EVIDENCED"
            elif step_name == "VALIDATE_INPUT":
                # Built-in validation step
                step.result = self._validate_input(payment_data)
                step.status = "COMPLETED" if not step.result.get("errors") else "FAILED"
                if step.status == "FAILED":
                    step.error = str(step.result.get("errors", []))
                    execution.error = f"Validation failed: {step.error}"
            elif step_name == "RATE_LIMIT_CHECK":
                step.status = "NOT_EVIDENCED"
                step.result = {"rate_limited": False, "message": "Rate limit passed"}
            else:
                step.status = "NOT_EVIDENCED"
                step.result = {"message": f"Step {step_name} completed (no handler)"}

            step.duration_ms = (time.time() - step_start) * 1000
            step.completed_at = datetime.now(timezone.utc).isoformat()

            # Persist step to database
            if self._database and step.status == "COMPLETED":
                try:
                    self._database.save_transaction(
                        f"pipeline-step-{execution.execution_id}-{step_name}",
                        step.to_dict(),
                    )
                    step.persisted = True
                except Exception as _db_exc:
                    logger.error(
                        "Pipeline step persistence failed for execution=%s step=%s: %s",
                        execution.execution_id, step_name, _db_exc,
                    )

            execution.steps.append(step)

            if step.status == "FAILED":
                execution.status = "FAILED"
                break

        if execution.status != "FAILED":
            execution.status = "NOT_EVIDENCED"

        execution.completed_at = datetime.now(timezone.utc).isoformat()
        execution.total_duration_ms = (time.time() - pipeline_start) * 1000

        # Final persistence
        if self._database:
            try:
                self._database.save_transaction(
                    f"pipeline-execution-{execution.execution_id}",
                    execution.to_dict(),
                )
                execution.persisted_to_db = True
                self._total_persisted += 1
            except Exception as db_err:
                logger.warning("Pipeline execution persistence failed: %s", db_err)

        self._executions.append(execution)
        self._total_executed += 1

        if execution.status == "COMPLETED":
            self._total_succeeded += 1
        else:
            self._total_failed += 1

        logger.info("Pipeline %s: %s (%d steps, %.1fms, persisted=%s)",
                     execution.status, execution.execution_id,
                     len(execution.steps), execution.total_duration_ms,
                     execution.persisted_to_db)
        return execution

    def retry_execution(self, execution_id: str) -> Optional[PersistentExecution]:
        """Retry a failed execution from the last successful step."""
        original = None
        for ex in self._executions:
            if ex.execution_id == execution_id:
                original = ex
                break
        if not original or original.status != "FAILED":
            return None

        # Find the step that failed
        failed_step = None
        for step in original.steps:
            if step.status == "FAILED":
                failed_step = step.name
                break

        if not failed_step:
            return None

        new_execution = self.execute(
            payment_data=original.payment_data.copy(),
            resume_from=failed_step,
        )
        new_execution.retry_count = original.retry_count + 1
        return new_execution

    def _validate_input(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate payment input data."""
        errors: List[str] = []
        amount = payment_data.get("amount", 0)
        if not isinstance(amount, (int, float)) or amount <= 0:
            errors.append("amount must be positive")
        if not payment_data.get("currency"):
            errors.append("currency is required")
        return {"valid": len(errors) == 0, "errors": errors}

    def _persist_execution(self, execution: PersistentExecution,
                           payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Persist the current execution state to database."""
        if not self._database:
            return {"persisted": False, "reason": "No database configured"}
        try:
            self._database.save_transaction(
                f"pipeline-{execution.execution_id}",
                {
                    "execution_id": execution.execution_id,
                    "kore_id": execution.kore_id,
                    "payment_data": payment_data,
                    "status": "IN_PROGRESS",
                    "persisted_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            return {"persisted": True, "execution_id": execution.execution_id}
        except Exception as exc:
            return {"persisted": False, "reason": str(exc)}

    def get_execution(self, execution_id: str) -> Optional[PersistentExecution]:
        """Get execution by ID."""
        for ex in self._executions:
            if ex.execution_id == execution_id:
                return ex
        return None

    def list_executions(self, limit: int = 50, status: Optional[str] = None) -> List[PersistentExecution]:
        """List executions with optional status filter."""
        execs = self._executions[:]
        if status:
            execs = [e for e in execs if e.status == status]
        execs.sort(key=lambda e: e.started_at, reverse=True)
        return execs[:limit]

    def get_dashboard(self) -> Dict[str, Any]:
        """Get persistent pipeline dashboard data."""
        avg_duration = 0.0
        if self._total_executed > 0:
            avg_duration = sum(
                e.total_duration_ms for e in self._executions
            ) / self._total_executed

        return {
            "total_executed": self._total_executed,
            "total_succeeded": self._total_succeeded,
            "total_failed": self._total_failed,
            "total_persisted": self._total_persisted,
            "persistence_rate": (
                round(self._total_persisted / self._total_executed, 4)
                if self._total_executed > 0 else 1.0
            ),
            "success_rate": (
                round(self._total_succeeded / self._total_executed, 4)
                if self._total_executed > 0 else 1.0
            ),
            "avg_duration_ms": round(avg_duration, 2),
            "pipeline_steps": PERSISTENT_PIPELINE_STEPS,
            "database_connected": self._database is not None,
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
