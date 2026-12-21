"""Benjii Prime runtime — Approval Queue manager.

Creates and tracks approval requests, consumes approval decisions, deduplicates
approvers, enforces role-awareness and expiry, and reports when a pending action
has collected all required approvals so the loop can re-evaluate and execute.

Every request and decision is published to the approval EventBus topics and
recorded in the audit trail by the caller (the loop) — this manager owns the
pending-state machine only. Fail-closed: an approval for an unknown action or an
approver whose role is not required is rejected explicitly.
"""

from __future__ import annotations

import os
import threading
from datetime import timedelta
from typing import Callable, Dict, List, Optional, Sequence

from benjii_runtime_domain import (
    ApprovalDecision,
    ApprovalRequest,
    ApprovalState,
    ApprovalStatus,
    new_id,
    utcnow,
)

__all__ = ["ApprovalError", "ApprovalManager"]


class ApprovalError(Exception):
    """Raised on an invalid approval operation (NO_SILENT_FAILURES)."""


class ApprovalManager:
    def __init__(self, *, default_ttl_seconds: Optional[int] = None) -> None:
        self._lock = threading.RLock()
        self._pending: Dict[str, ApprovalState] = {}
        self._default_ttl = int(
            default_ttl_seconds
            if default_ttl_seconds is not None
            else int(os.getenv("APPROVAL_DEFAULT_TTL", "3600"))
        )

    # ------------------------------------------------------------------ create
    def create_request(
        self,
        *,
        action_name: str,
        source_event_id: str,
        correlation_id: str,
        required_approvals: Sequence[str],
        requested_by: str = "benjii-prime",
        params: Optional[Dict[str, object]] = None,
        comments: str = "",
        ttl_seconds: Optional[int] = None,
    ) -> ApprovalRequest:
        if not required_approvals:
            raise ApprovalError(
                "cannot create an approval request with no required approvals"
            )
        now = utcnow()
        ttl = int(ttl_seconds if ttl_seconds is not None else self._default_ttl)
        action_id = new_id("apr")
        expires_at = now + timedelta(seconds=ttl)
        with self._lock:
            self._pending[action_id] = ApprovalState(
                action_id=action_id,
                correlation_id=correlation_id,
                action_name=action_name,
                source_event_id=source_event_id,
                requested_by=requested_by,
                requested_at=now,
                expires_at=expires_at,
                required_approvals=list(required_approvals),
                params=dict(params or {}),
                status=ApprovalStatus.PENDING,
            )
        return ApprovalRequest(
            action_id=action_id,
            correlation_id=correlation_id,
            action_name=action_name,
            source_event_id=source_event_id,
            requested_by=requested_by,
            requested_at=now,
            expires_at=expires_at,
            required_approvals=list(required_approvals),
            params=dict(params or {}),
            comments=comments,
        )

    # ------------------------------------------------------------------ decide
    def record_decision(self, decision: ApprovalDecision) -> ApprovalState:
        """Apply a grant/rejection. Returns the updated state.

        Raises if the action is unknown, already terminal, or expired. Duplicate
        approvers for the same role are deduplicated (idempotent).
        """
        with self._lock:
            state = self._pending.get(decision.action_id)
            if state is None:
                raise ApprovalError(f"unknown approval action '{decision.action_id}'")
            self._expire_if_needed(state)
            if state.status in (
                ApprovalStatus.APPROVED,
                ApprovalStatus.REJECTED,
                ApprovalStatus.EXPIRED,
            ):
                raise ApprovalError(
                    f"approval '{decision.action_id}' is already {state.status.value}"
                )
            if not decision.granted:
                state.status = ApprovalStatus.REJECTED
                state.rejection = decision
                return state
            role = decision.approver_role
            if role not in state.required_approvals:
                raise ApprovalError(
                    f"approver role '{role}' is not required for action "
                    f"'{state.action_name}' (needs {state.required_approvals})"
                )
            # Dedup by role: the latest grant for a role replaces the prior.
            state.approvers_received[role] = decision
            if all(r in state.approvers_received for r in state.required_approvals):
                state.status = ApprovalStatus.APPROVED
            return state

    # --------------------------------------------------------------- lifecycle
    def get(self, action_id: str) -> Optional[ApprovalState]:
        with self._lock:
            state = self._pending.get(action_id)
            if state is not None:
                self._expire_if_needed(state)
            return state

    def is_fully_approved(self, action_id: str) -> bool:
        state = self.get(action_id)
        return bool(state and state.status == ApprovalStatus.APPROVED)

    def pending(self) -> List[ApprovalState]:
        with self._lock:
            out = []
            for state in self._pending.values():
                self._expire_if_needed(state)
                if state.status == ApprovalStatus.PENDING:
                    out.append(state)
            return out

    def expire_stale(self) -> List[ApprovalState]:
        """Sweep and return states that just expired (for status emission)."""
        expired: List[ApprovalState] = []
        with self._lock:
            for state in self._pending.values():
                if state.status == ApprovalStatus.PENDING and state.is_expired():
                    state.status = ApprovalStatus.EXPIRED
                    expired.append(state)
        return expired

    def pending_count(self) -> int:
        return len(self.pending())

    def _expire_if_needed(self, state: ApprovalState) -> None:
        if state.status == ApprovalStatus.PENDING and state.is_expired():
            state.status = ApprovalStatus.EXPIRED
