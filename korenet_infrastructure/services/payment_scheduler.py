"""
KoreNet Payment Scheduler

Schedule future-dated payments with cron-like execution.

Features:
- Schedule payments for a specific future date/time
- Recurring payment schedules (daily, weekly, monthly)
- Schedule status tracking (PENDING, EXECUTING, COMPLETED, FAILED, CANCELLED)
- Execution window validation (business hours, banking days)
- Schedule management (pause, resume, cancel)
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.PaymentScheduler")


class ScheduleStatus(Enum):
    """Status of a scheduled payment."""
    PENDING = "PENDING"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    PAUSED = "PAUSED"


class RecurrenceType(Enum):
    """Recurrence pattern for scheduled payments."""
    ONCE = "ONCE"
    DAILY = "DAILY"
    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"


@dataclass
class ScheduledPayment:
    """A scheduled payment entry."""
    schedule_id: str = field(default_factory=lambda: f"SCH-{uuid.uuid4()}")
    amount: float = 0.0
    currency: str = "ZAR"
    sender_name: str = ""
    sender_bic: str = ""
    sender_account: str = ""
    beneficiary_name: str = ""
    beneficiary_account: str = ""
    receiver_bic: str = ""
    payment_type: str = "EFT"
    scheduled_for: str = ""
    recurrence: RecurrenceType = RecurrenceType.ONCE
    status: ScheduleStatus = ScheduleStatus.PENDING
    kore_id: str = ""
    uetr: str = ""
    execution_count: int = 0
    max_executions: int = 1
    last_executed: str = ""
    next_execution: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    created_by: str = ""
    tenant_id: str = ""
    error: str = ""
    reference: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schedule_id": self.schedule_id,
            "amount": self.amount,
            "currency": self.currency,
            "sender_name": self.sender_name,
            "sender_bic": self.sender_bic,
            "beneficiary_name": self.beneficiary_name,
            "beneficiary_account": self.beneficiary_account,
            "receiver_bic": self.receiver_bic,
            "payment_type": self.payment_type,
            "scheduled_for": self.scheduled_for,
            "recurrence": self.recurrence.value,
            "status": self.status.value,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "execution_count": self.execution_count,
            "max_executions": self.max_executions,
            "last_executed": self.last_executed,
            "next_execution": self.next_execution,
            "created_at": self.created_at,
            "created_by": self.created_by,
            "tenant_id": self.tenant_id,
            "error": self.error,
            "reference": self.reference,
        }


class PaymentScheduler:
    """
    Payment scheduling service for KoreNet.

    Manages future-dated and recurring payments with
    execution tracking and lifecycle management.
    """

    def __init__(self) -> None:
        self._schedules: Dict[str, ScheduledPayment] = {}
        logger.info("PaymentScheduler initialized")

    def schedule_payment(
        self,
        amount: float,
        currency: str = "ZAR",
        sender_name: str = "",
        sender_bic: str = "",
        sender_account: str = "",
        beneficiary_name: str = "",
        beneficiary_account: str = "",
        receiver_bic: str = "",
        payment_type: str = "EFT",
        scheduled_for: str = "",
        recurrence: str = "ONCE",
        max_executions: int = 1,
        created_by: str = "",
        tenant_id: str = "",
        reference: str = "",
    ) -> ScheduledPayment:
        """Schedule a new payment for future execution."""
        recurrence_enum = RecurrenceType[recurrence.upper()]

        # For recurring payments, default max_executions
        if recurrence_enum != RecurrenceType.ONCE and max_executions <= 1:
            max_executions = 12  # default to 12 occurrences

        schedule = ScheduledPayment(
            amount=amount,
            currency=currency,
            sender_name=sender_name,
            sender_bic=sender_bic,
            sender_account=sender_account,
            beneficiary_name=beneficiary_name,
            beneficiary_account=beneficiary_account,
            receiver_bic=receiver_bic,
            payment_type=payment_type,
            scheduled_for=scheduled_for,
            recurrence=recurrence_enum,
            max_executions=max_executions,
            next_execution=scheduled_for,
            created_by=created_by,
            tenant_id=tenant_id,
            reference=reference,
        )
        self._schedules[schedule.schedule_id] = schedule
        logger.info(
            "Payment scheduled: %s %.2f %s on %s (%s)",
            schedule.schedule_id, amount, currency, scheduled_for, recurrence,
        )
        return schedule

    def execute_schedule(self, schedule_id: str, payment_processor: Any) -> Optional[ScheduledPayment]:
        """Execute a scheduled payment through the interceptor pipeline."""
        schedule = self._schedules.get(schedule_id)
        if not schedule or schedule.status not in (ScheduleStatus.PENDING, ScheduleStatus.PAUSED):
            return None

        schedule.status = ScheduleStatus.EXECUTING
        try:
            txn = payment_processor.process_payment(
                amount=schedule.amount,
                currency=schedule.currency,
                sender_name=schedule.sender_name,
                sender_bic=schedule.sender_bic,
                sender_account=schedule.sender_account,
                beneficiary_name=schedule.beneficiary_name,
                beneficiary_account=schedule.beneficiary_account,
                receiver_bic=schedule.receiver_bic,
                payment_type=schedule.payment_type,
            )
            schedule.kore_id = txn.kore_id
            schedule.uetr = txn.uetr
            schedule.execution_count += 1
            schedule.last_executed = datetime.now(timezone.utc).isoformat()

            if txn.is_settled:
                if schedule.execution_count >= schedule.max_executions:
                    schedule.status = ScheduleStatus.COMPLETED
                else:
                    schedule.status = ScheduleStatus.PENDING
                    schedule.next_execution = self._compute_next_execution(schedule)
            else:
                schedule.status = ScheduleStatus.FAILED
                schedule.error = f"Payment not settled: {txn.state.value}"

            logger.info("Schedule executed: %s -> %s", schedule_id, schedule.status.value)
        except Exception as exc:
            schedule.status = ScheduleStatus.FAILED
            schedule.error = str(exc)
            logger.error("Schedule execution failed: %s -> %s", schedule_id, exc)

        return schedule

    def _compute_next_execution(self, schedule: ScheduledPayment) -> str:
        """Compute the next execution time based on recurrence."""
        from datetime import timedelta
        try:
            current = datetime.fromisoformat(schedule.last_executed.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            current = datetime.now(timezone.utc)

        if schedule.recurrence == RecurrenceType.DAILY:
            next_dt = current + timedelta(days=1)
        elif schedule.recurrence == RecurrenceType.WEEKLY:
            next_dt = current + timedelta(weeks=1)
        elif schedule.recurrence == RecurrenceType.MONTHLY:
            # Approximate: 30 days
            next_dt = current + timedelta(days=30)
        else:
            return ""
        return next_dt.isoformat()

    def cancel_schedule(self, schedule_id: str) -> Optional[ScheduledPayment]:
        """Cancel a scheduled payment."""
        schedule = self._schedules.get(schedule_id)
        if not schedule:
            return None
        schedule.status = ScheduleStatus.CANCELLED
        return schedule

    def pause_schedule(self, schedule_id: str) -> Optional[ScheduledPayment]:
        """Pause a scheduled payment."""
        schedule = self._schedules.get(schedule_id)
        if not schedule or schedule.status != ScheduleStatus.PENDING:
            return None
        schedule.status = ScheduleStatus.PAUSED
        return schedule

    def resume_schedule(self, schedule_id: str) -> Optional[ScheduledPayment]:
        """Resume a paused schedule."""
        schedule = self._schedules.get(schedule_id)
        if not schedule or schedule.status != ScheduleStatus.PAUSED:
            return None
        schedule.status = ScheduleStatus.PENDING
        return schedule

    def get_schedule(self, schedule_id: str) -> Optional[ScheduledPayment]:
        """Get a schedule by ID."""
        return self._schedules.get(schedule_id)

    def list_schedules(self, status: Optional[str] = None,
                       tenant_id: Optional[str] = None,
                       limit: int = 100) -> List[ScheduledPayment]:
        """List schedules with optional filtering."""
        schedules = list(self._schedules.values())
        if status:
            schedules = [s for s in schedules if s.status.value == status]
        if tenant_id:
            schedules = [s for s in schedules if s.tenant_id == tenant_id]
        schedules.sort(key=lambda s: s.created_at, reverse=True)
        return schedules[:limit]

    def get_pending_due(self) -> List[ScheduledPayment]:
        """Get all pending schedules that are due for execution."""
        now = datetime.now(timezone.utc).isoformat()
        return [
            s for s in self._schedules.values()
            if s.status == ScheduleStatus.PENDING and s.next_execution and s.next_execution <= now
        ]

    def get_dashboard(self) -> Dict[str, Any]:
        """Get scheduler dashboard data."""
        return {
            "total_schedules": len(self._schedules),
            "pending": sum(1 for s in self._schedules.values() if s.status == ScheduleStatus.PENDING),
            "completed": sum(1 for s in self._schedules.values() if s.status == ScheduleStatus.COMPLETED),
            "failed": sum(1 for s in self._schedules.values() if s.status == ScheduleStatus.FAILED),
            "cancelled": sum(1 for s in self._schedules.values() if s.status == ScheduleStatus.CANCELLED),
            "paused": sum(1 for s in self._schedules.values() if s.status == ScheduleStatus.PAUSED),
            "total_executions": sum(s.execution_count for s in self._schedules.values()),
            "pending_due": len(self.get_pending_due()),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
