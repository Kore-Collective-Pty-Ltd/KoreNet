"""
Payment Approval Workflow - Round 16 Feature 1.
Multi-level approval chains with delegation, escalation, SLA tracking.
"""
from __future__ import annotations
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

class ApprovalStatus(Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ESCALATED = "ESCALATED"
    EXPIRED = "EXPIRED"
    DELEGATED = "DELEGATED"

class ApprovalLevel(Enum):
    L1_OPERATOR = "L1_OPERATOR"
    L2_MANAGER = "L2_MANAGER"
    L3_DIRECTOR = "L3_DIRECTOR"
    L4_EXECUTIVE = "L4_EXECUTIVE"

@dataclass
class ApprovalStep:
    step_id: str = field(default_factory=lambda: f"APS-{uuid.uuid4().hex[:10]}")
    level: ApprovalLevel = ApprovalLevel.L1_OPERATOR
    approver: str = ""
    delegate: str = ""
    status: ApprovalStatus = ApprovalStatus.PENDING
    decision_notes: str = ""
    sla_minutes: int = 60
    decided_at: str = ""
    escalated_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"step_id": self.step_id, "level": self.level.value, "approver": self.approver, "delegate": self.delegate, "status": self.status.value, "sla_minutes": self.sla_minutes, "decided_at": self.decided_at, "created_at": self.created_at}

@dataclass
class ApprovalRequest:
    request_id: str = field(default_factory=lambda: f"APR-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    amount_zar: float = 0.0
    reason: str = ""
    requestor: str = ""
    steps: List[ApprovalStep] = field(default_factory=list)
    current_level: int = 0
    status: ApprovalStatus = ApprovalStatus.PENDING
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"request_id": self.request_id, "kore_id": self.kore_id, "amount_zar": round(self.amount_zar, 2), "reason": self.reason, "requestor": self.requestor, "status": self.status.value, "current_level": self.current_level, "total_levels": len(self.steps), "tenant_id": self.tenant_id, "created_at": self.created_at, "completed_at": self.completed_at}

class PaymentApprovalWorkflow:
    """Multi-level approval chains with delegation and escalation."""
    def __init__(self) -> None:
        self._requests: Dict[str, ApprovalRequest] = {}
        self._amount_thresholds: Dict[str, List[ApprovalLevel]] = {"default": [ApprovalLevel.L1_OPERATOR]}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def set_threshold(self, min_amount_zar: float, levels: List[str]) -> None:
        key = f"threshold_{min_amount_zar}"
        self._amount_thresholds[key] = [ApprovalLevel(l) for l in levels]

    def create_request(self, kore_id: str, amount_zar: float, reason: str = "", requestor: str = "", approvers: Optional[List[Dict[str, str]]] = None, tenant_id: str = "") -> ApprovalRequest:
        req = ApprovalRequest(kore_id=kore_id, amount_zar=amount_zar, reason=reason, requestor=requestor, tenant_id=tenant_id)
        if approvers:
            for i, a in enumerate(approvers):
                level = ApprovalLevel(a.get("level", "L1_OPERATOR"))
                req.steps.append(ApprovalStep(level=level, approver=a.get("approver", ""), sla_minutes=int(a.get("sla_minutes", 60))))
        else:
            req.steps.append(ApprovalStep(approver="auto"))
        self._requests[req.request_id] = req
        return req

    def approve_step(self, request_id: str, approver: str, notes: str = "") -> ApprovalRequest:
        if request_id not in self._requests: raise ValueError(f"Request {request_id} not found")
        req = self._requests[request_id]
        if req.current_level >= len(req.steps): raise ValueError("All steps already processed")
        step = req.steps[req.current_level]
        step.status = ApprovalStatus.APPROVED
        step.decision_notes = notes
        step.decided_at = datetime.now(timezone.utc).isoformat()
        req.current_level += 1
        if req.current_level >= len(req.steps):
            req.status = ApprovalStatus.APPROVED
            req.completed_at = datetime.now(timezone.utc).isoformat()
        return req

    def reject_step(self, request_id: str, approver: str, notes: str = "") -> ApprovalRequest:
        if request_id not in self._requests: raise ValueError(f"Request {request_id} not found")
        req = self._requests[request_id]
        if req.current_level >= len(req.steps): raise ValueError("All steps already processed")
        step = req.steps[req.current_level]
        step.status = ApprovalStatus.REJECTED
        step.decision_notes = notes
        step.decided_at = datetime.now(timezone.utc).isoformat()
        req.status = ApprovalStatus.REJECTED
        req.completed_at = datetime.now(timezone.utc).isoformat()
        return req

    def delegate_step(self, request_id: str, delegate: str) -> ApprovalRequest:
        if request_id not in self._requests: raise ValueError(f"Request {request_id} not found")
        req = self._requests[request_id]
        step = req.steps[req.current_level]
        step.delegate = delegate
        step.status = ApprovalStatus.DELEGATED
        return req

    def escalate_step(self, request_id: str) -> ApprovalRequest:
        if request_id not in self._requests: raise ValueError(f"Request {request_id} not found")
        req = self._requests[request_id]
        step = req.steps[req.current_level]
        step.status = ApprovalStatus.ESCALATED
        step.escalated_at = datetime.now(timezone.utc).isoformat()
        return req

    def get_request(self, request_id: str) -> Optional[ApprovalRequest]:
        return self._requests.get(request_id)

    def list_requests(self, status: Optional[str] = None, tenant_id: Optional[str] = None) -> List[ApprovalRequest]:
        reqs = list(self._requests.values())
        if status:
            try:
                s = ApprovalStatus(status)
                reqs = [r for r in reqs if r.status == s]
            except ValueError: pass
        if tenant_id: reqs = [r for r in reqs if r.tenant_id == tenant_id]
        return sorted(reqs, key=lambda r: r.created_at, reverse=True)

    def get_dashboard(self) -> Dict[str, Any]:
        all_r = list(self._requests.values())
        return {"total_requests": len(all_r), "pending": sum(1 for r in all_r if r.status == ApprovalStatus.PENDING), "approved": sum(1 for r in all_r if r.status == ApprovalStatus.APPROVED), "rejected": sum(1 for r in all_r if r.status == ApprovalStatus.REJECTED), "escalated": sum(1 for r in all_r if r.status == ApprovalStatus.ESCALATED), "total_amount_pending_zar": round(sum(r.amount_zar for r in all_r if r.status == ApprovalStatus.PENDING), 2), "initialized_at": self._initialized_at}
