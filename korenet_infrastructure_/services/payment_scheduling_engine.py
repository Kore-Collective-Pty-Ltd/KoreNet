"""
KoreNet Payment Scheduling Engine

Future-dated and recurring payment execution with cron-like scheduling.

Features:
- Future-dated one-off payments (execute at specific datetime)
- Recurring payments (daily, weekly, monthly, custom cron)
- Payment execution queue with priority ordering
- Automatic retry on execution failure
- Schedule pause/resume/cancel
- Execution history and audit trail
- Next execution preview
- Timezone-aware scheduling
"""

import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger("KoreNet.PaymentSchedulingEngine")

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")

_IDEM = None
_IDEM_LOADED = False


def _idem():
    """Lazily load shared payment-idempotency helpers (W10-INFRA-ORCH)."""
    global _IDEM, _IDEM_LOADED
    if _IDEM_LOADED:
        return _IDEM
    _IDEM_LOADED = True
    try:
        from korenet_infrastructure.payment import idempotency as _m

        _IDEM = _m
    except Exception as exc:  # noqa: BLE001
        logger.warning("payment idempotency helpers unavailable: %s", exc)
        _IDEM = None
    return _IDEM


class ScheduleType(Enum):
    """Type of payment schedule."""

    ONE_OFF = "ONE_OFF"
    DAILY = "DAILY"
    WEEKLY = "WEEKLY"
    BI_WEEKLY = "BI_WEEKLY"
    MONTHLY = "MONTHLY"
    QUARTERLY = "QUARTERLY"
    ANNUAL = "ANNUAL"
    CUSTOM_CRON = "CUSTOM_CRON"


class ScheduleState(Enum):
    """State of a payment schedule."""

    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"


class ExecutionStatus(Enum):
    """Status of a scheduled payment execution."""

    PENDING = "PENDING"
    EXECUTING = "EXECUTING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    RETRYING = "RETRYING"
    SKIPPED = "SKIPPED"


@dataclass
class PaymentExecution:
    """Record of a scheduled payment execution."""

    execution_id: str = field(default_factory=lambda: f"EXE-{uuid.uuid4().hex[:10]}")
    schedule_id: str = ""
    status: ExecutionStatus = ExecutionStatus.PENDING
    amount_zar: float = 0.0
    beneficiary_name: str = ""
    beneficiary_account: str = ""
    beneficiary_bic: str = ""
    kore_id: str = ""
    scheduled_for: str = ""
    executed_at: str = ""
    retry_count: int = 0
    error_message: str = ""
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "execution_id": self.execution_id,
            "schedule_id": self.schedule_id,
            "status": self.status.value,
            "amount_zar": self.amount_zar,
            "beneficiary_name": self.beneficiary_name,
            "beneficiary_account": self.beneficiary_account,
            "beneficiary_bic": self.beneficiary_bic,
            "kore_id": self.kore_id,
            "scheduled_for": self.scheduled_for,
            "executed_at": self.executed_at,
            "retry_count": self.retry_count,
            "error_message": self.error_message,
            "created_at": self.created_at,
        }


@dataclass
class PaymentSchedule:
    """A payment schedule definition."""

    schedule_id: str = field(default_factory=lambda: f"PSC-{uuid.uuid4().hex[:10]}")
    name: str = ""
    schedule_type: ScheduleType = ScheduleType.ONE_OFF
    state: ScheduleState = ScheduleState.ACTIVE
    amount_zar: float = 0.0
    sender_name: str = "KoreNet Treasury"
    sender_bic: str = "SBZAZAJJ"
    sender_account: str = ""
    beneficiary_name: str = ""
    beneficiary_account: str = ""
    beneficiary_bic: str = ""
    reference: str = ""
    start_date: str = ""
    end_date: str = ""
    next_execution: str = ""
    cron_expression: str = ""
    max_executions: int = 0
    executions: List[PaymentExecution] = field(default_factory=list)
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schedule_id": self.schedule_id,
            "name": self.name,
            "schedule_type": self.schedule_type.value,
            "state": self.state.value,
            "amount_zar": self.amount_zar,
            "sender_name": self.sender_name,
            "sender_bic": self.sender_bic,
            "beneficiary_name": self.beneficiary_name,
            "beneficiary_account": self.beneficiary_account,
            "beneficiary_bic": self.beneficiary_bic,
            "reference": self.reference,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "next_execution": self.next_execution,
            "cron_expression": self.cron_expression,
            "max_executions": self.max_executions,
            "total_executions": len(self.executions),
            "successful_executions": sum(
                1 for e in self.executions if e.status == ExecutionStatus.SUCCEEDED
            ),
            "created_at": self.created_at,
        }


class PaymentSchedulingEngine:
    """Manages future-dated and recurring payment scheduling."""

    def __init__(self) -> None:
        self._schedules: Dict[str, PaymentSchedule] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
        logger.info("PaymentSchedulingEngine initialized")

    def create_schedule(
        self,
        name: str,
        schedule_type: str = "ONE_OFF",
        amount_zar: float = 0.0,
        beneficiary_name: str = "",
        beneficiary_account: str = "",
        beneficiary_bic: str = "",
        reference: str = "",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        cron_expression: str = "",
        max_executions: int = 0,
    ) -> PaymentSchedule:
        """Create a new payment schedule."""
        try:
            st = ScheduleType(schedule_type)
        except ValueError:
            st = ScheduleType.ONE_OFF

        now = datetime.now(timezone.utc)
        if not start_date:
            start_date = (now + timedelta(days=1)).isoformat()
        if not end_date and st != ScheduleType.ONE_OFF:
            end_date = (now + timedelta(days=365)).isoformat()

        schedule = PaymentSchedule(
            name=name,
            schedule_type=st,
            amount_zar=amount_zar,
            beneficiary_name=beneficiary_name,
            beneficiary_account=beneficiary_account,
            beneficiary_bic=beneficiary_bic,
            reference=reference or f"SCHED-{name[:10]}",
            start_date=start_date,
            end_date=end_date or "",
            next_execution=start_date,
            cron_expression=cron_expression,
            max_executions=(
                max_executions
                if max_executions
                else (1 if st == ScheduleType.ONE_OFF else 0)
            ),
        )
        self._schedules[schedule.schedule_id] = schedule
        logger.info(
            "Created schedule %s: %s (%s)", schedule.schedule_id, name, st.value
        )
        return schedule

    def _post(
        self,
        path: str,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute a production POST request with idempotency."""
        url = f"{API_BASE_URL}/scheduling/{path}"
        headers = {
            "Content-Type": "application/json",
            # Deterministic key when supplied so server-side dedupe works.
            "X-Idempotency-Key": idempotency_key or str(uuid.uuid4()),
            "X-KoreNet-Service": "PaymentSchedulingEngine",
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=15)
        if resp.status_code not in [200, 201, 202]:
            raise RuntimeError(
                f"PaymentSchedulingEngine {path} failed: "
                f"HTTP {resp.status_code} — {resp.text[:300]}"
            )
        return resp.json()

    def execute_schedule(self, schedule_id: str) -> PaymentExecution:
        """Execute the next payment for a schedule via production API."""
        schedule = self._schedules.get(schedule_id)
        if not schedule:
            raise ValueError(f"Schedule {schedule_id} not found")
        if schedule.state != ScheduleState.ACTIVE:
            raise ValueError(
                f"Schedule {schedule_id} is not ACTIVE (current: {schedule.state.value})"
            )

        now = datetime.now(timezone.utc)
        execution = PaymentExecution(
            schedule_id=schedule_id,
            amount_zar=schedule.amount_zar,
            beneficiary_name=schedule.beneficiary_name,
            beneficiary_account=schedule.beneficiary_account,
            beneficiary_bic=schedule.beneficiary_bic,
            scheduled_for=schedule.next_execution,
        )

        # Production execution — real payment submission
        try:
            payload = {
                "schedule_id": schedule_id,
                "amount_zar": schedule.amount_zar,
                "sender_name": schedule.sender_name,
                "sender_bic": schedule.sender_bic,
                "beneficiary_name": schedule.beneficiary_name,
                "beneficiary_account": schedule.beneficiary_account,
                "beneficiary_bic": schedule.beneficiary_bic,
                "reference": schedule.reference,
            }

            # Durable PaymentGuard claim BEFORE transport (W10-INFRA-ORCH).
            # Identity = schedule + occurrence index (len(executions)); the
            # payload is the full economic instruction.
            idem = _idem()
            if idem is None:
                execution.executed_at = now.isoformat()
                execution.status = ExecutionStatus.FAILED
                execution.error_message = (
                    "payment idempotency guard unavailable — refusing dispatch"
                )
                schedule.executions.append(execution)
                return execution
            # Occurrence index = number of SUCCEEDED executions only. Failed
            # or idempotency-blocked attempts must NOT advance the index —
            # otherwise a retry would mint a fresh payment_id and bypass the
            # durable dedupe (double-pay).
            _occurrence = sum(
                1 for e in schedule.executions
                if e.status == ExecutionStatus.SUCCEEDED
            )
            leg_payment_id = f"PSE-EXEC:{schedule_id}:{_occurrence}"
            guard = idem.new_payment_guard()
            claim, claim_err = idem.claim_or_none(
                guard, leg_payment_id, dict(payload),
                channel="payment_scheduling_engine")
            if claim is None or getattr(claim, "status", None) != "proceed":
                cstatus = (
                    getattr(claim, "status", "error")
                    if claim is not None
                    else "error"
                )
                execution.executed_at = now.isoformat()
                execution.status = ExecutionStatus.FAILED
                execution.error_message = (
                    f"idempotency claim {cstatus}: "
                    f"{getattr(claim, 'detail', '') or claim_err}"
                )
                schedule.executions.append(execution)
                return execution

            try:
                result = self._post(
                    "execute", payload, idempotency_key=leg_payment_id
                )
            except Exception as exc:
                idem.finish_leg(
                    guard, leg_payment_id, dict(payload),
                    idem.leg_failure_outcome(str(exc)),
                    detail=f"scheduling execute failed: {exc}",
                )
                raise

            # Honest outcome: explicit accept/settled statuses -> acknowledged;
            # explicit reject -> rejected; anything else -> indeterminate.
            _rs = str(result.get("status") or "").upper()
            if _rs in {"SETTLED", "COMPLETED", "SUCCESS", "SUCCEEDED",
                       "ACKNOWLEDGED", "ACCEPTED", "ACSC", "ACSP"}:
                leg_outcome = idem.STATUS_ACKNOWLEDGED
            elif _rs in {"FAILED", "REJECTED", "RJCT", "CANCELLED"}:
                leg_outcome = idem.STATUS_REJECTED
            else:
                leg_outcome = idem.STATUS_INDETERMINATE
            idem.finish_leg(
                guard, leg_payment_id, dict(payload), leg_outcome,
                detail=f"scheduling result status={_rs or 'none'}",
            )

            execution.executed_at = now.isoformat()
            execution.status = ExecutionStatus.SUCCEEDED
            execution.kore_id = result["kore_id"]
        except Exception as exc:
            execution.executed_at = now.isoformat()
            execution.status = ExecutionStatus.FAILED
            execution.error_message = str(exc)
            schedule.state = ScheduleState.FAILED
            schedule.executions.append(execution)
            logger.error(
                "Schedule execution failed %s: %s", schedule_id, exc
            )
            return execution

        schedule.executions.append(execution)

        # Update next execution
        if schedule.schedule_type == ScheduleType.ONE_OFF:
            schedule.state = ScheduleState.COMPLETED
            schedule.next_execution = ""
        else:
            schedule.next_execution = self._calculate_next_execution(
                schedule
            ).isoformat()

        # Check max executions
        if (
            schedule.max_executions > 0
            and len(schedule.executions) >= schedule.max_executions
        ):
            schedule.state = ScheduleState.COMPLETED

        logger.info(
            "Executed schedule %s: %s (amount=R%.2f)",
            schedule_id,
            execution.status.value,
            schedule.amount_zar,
        )
        return execution

    def _calculate_next_execution(self, schedule: PaymentSchedule) -> datetime:
        """Calculate the next execution datetime based on schedule type."""
        now = datetime.now(timezone.utc)
        intervals = {
            ScheduleType.DAILY: timedelta(days=1),
            ScheduleType.WEEKLY: timedelta(weeks=1),
            ScheduleType.BI_WEEKLY: timedelta(weeks=2),
            ScheduleType.MONTHLY: timedelta(days=30),
            ScheduleType.QUARTERLY: timedelta(days=90),
            ScheduleType.ANNUAL: timedelta(days=365),
        }
        delta = intervals.get(schedule.schedule_type, timedelta(days=1))
        return now + delta

    def pause_schedule(self, schedule_id: str) -> PaymentSchedule:
        schedule = self._schedules.get(schedule_id)
        if not schedule:
            raise ValueError(f"Schedule {schedule_id} not found")
        schedule.state = ScheduleState.PAUSED
        return schedule

    def resume_schedule(self, schedule_id: str) -> PaymentSchedule:
        schedule = self._schedules.get(schedule_id)
        if not schedule:
            raise ValueError(f"Schedule {schedule_id} not found")
        if schedule.state != ScheduleState.PAUSED:
            raise ValueError(f"Schedule {schedule_id} is not PAUSED")
        schedule.state = ScheduleState.ACTIVE
        schedule.next_execution = (
            datetime.now(timezone.utc) + timedelta(hours=1)
        ).isoformat()
        return schedule

    def cancel_schedule(self, schedule_id: str) -> PaymentSchedule:
        schedule = self._schedules.get(schedule_id)
        if not schedule:
            raise ValueError(f"Schedule {schedule_id} not found")
        schedule.state = ScheduleState.CANCELLED
        schedule.next_execution = ""
        return schedule

    def get_schedule(self, schedule_id: str) -> Optional[PaymentSchedule]:
        return self._schedules.get(schedule_id)

    def list_schedules(self, state: Optional[str] = None) -> List[PaymentSchedule]:
        schedules = list(self._schedules.values())
        if state:
            try:
                s = ScheduleState(state)
                schedules = [sc for sc in schedules if sc.state == s]
            except ValueError:
                pass
        return sorted(schedules, key=lambda s: s.created_at, reverse=True)

    def list_executions(
        self, schedule_id: Optional[str] = None, status: Optional[str] = None
    ) -> List[PaymentExecution]:
        if schedule_id:
            schedule = self._schedules.get(schedule_id)
            if not schedule:
                return []
            execs = list(schedule.executions)
        else:
            execs = []
            for sc in self._schedules.values():
                execs.extend(sc.executions)
        if status:
            try:
                s = ExecutionStatus(status)
                execs = [e for e in execs if e.status == s]
            except ValueError:
                pass
        return sorted(execs, key=lambda e: e.created_at, reverse=True)

    def get_upcoming(self, limit: int = 10) -> List[PaymentSchedule]:
        """Get upcoming scheduled payments."""
        active = [
            s
            for s in self._schedules.values()
            if s.state == ScheduleState.ACTIVE and s.next_execution
        ]
        return sorted(active, key=lambda s: s.next_execution)[:limit]

    def get_dashboard(self) -> Dict[str, Any]:
        all_schedules = list(self._schedules.values())
        all_executions = []
        for sc in all_schedules:
            all_executions.extend(sc.executions)
        return {
            "total_schedules": len(all_schedules),
            "active": sum(1 for s in all_schedules if s.state == ScheduleState.ACTIVE),
            "paused": sum(1 for s in all_schedules if s.state == ScheduleState.PAUSED),
            "completed": sum(
                1 for s in all_schedules if s.state == ScheduleState.COMPLETED
            ),
            "cancelled": sum(
                1 for s in all_schedules if s.state == ScheduleState.CANCELLED
            ),
            "total_executions": len(all_executions),
            "successful_executions": sum(
                1 for e in all_executions if e.status == ExecutionStatus.SUCCEEDED
            ),
            "failed_executions": sum(
                1 for e in all_executions if e.status == ExecutionStatus.FAILED
            ),
            "total_amount_scheduled": sum(
                s.amount_zar for s in all_schedules if s.state == ScheduleState.ACTIVE
            ),
            "initialized_at": self._initialized_at,
        }
