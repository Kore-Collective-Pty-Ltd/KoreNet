"""
Tenant Onboarding Wizard - Round 12 Feature 6.
Step-by-step onboarding with validation and progress tracking.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class OnboardingStatus(Enum):
    NOT_STARTED = "NOT_STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    BLOCKED = "BLOCKED"

class OnboardingStep(Enum):
    COMPANY_DETAILS = "COMPANY_DETAILS"
    KYC_DOCUMENTS = "KYC_DOCUMENTS"
    BANK_ACCOUNTS = "BANK_ACCOUNTS"
    API_KEYS = "API_KEYS"
    COMPLIANCE_REVIEW = "COMPLIANCE_REVIEW"
    SANDBOX_TESTING = "SANDBOX_TESTING"
    GO_LIVE_APPROVAL = "GO_LIVE_APPROVAL"

@dataclass
class StepProgress:
    step: OnboardingStep = OnboardingStep.COMPANY_DETAILS
    status: OnboardingStatus = OnboardingStatus.NOT_STARTED
    data: Dict[str, Any] = field(default_factory=dict)
    completed_at: str = ""
    notes: str = ""

@dataclass
class OnboardingSession:
    session_id: str = field(default_factory=lambda: f"ONB-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    tenant_name: str = ""
    status: OnboardingStatus = OnboardingStatus.NOT_STARTED
    steps: List[StepProgress] = field(default_factory=list)
    current_step_index: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"session_id": self.session_id, "tenant_id": self.tenant_id, "tenant_name": self.tenant_name, "status": self.status.value, "current_step": self.steps[self.current_step_index].step.value if self.steps else "", "progress_pct": round(sum(1 for s in self.steps if s.status == OnboardingStatus.COMPLETED) / max(len(self.steps), 1) * 100, 1), "total_steps": len(self.steps), "completed_steps": sum(1 for s in self.steps if s.status == OnboardingStatus.COMPLETED), "created_at": self.created_at, "completed_at": self.completed_at}

class TenantOnboardingWizard:
    """Step-by-step tenant onboarding."""
    def __init__(self) -> None:
        self._sessions: Dict[str, OnboardingSession] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def start_onboarding(self, tenant_id: str, tenant_name: str = "") -> OnboardingSession:
        session = OnboardingSession(tenant_id=tenant_id, tenant_name=tenant_name, status=OnboardingStatus.IN_PROGRESS)
        for step in OnboardingStep:
            session.steps.append(StepProgress(step=step))
        self._sessions[session.session_id] = session
        return session

    def complete_step(self, session_id: str, step: str, data: Optional[Dict[str, Any]] = None) -> OnboardingSession:
        if session_id not in self._sessions: raise ValueError(f"Session {session_id} not found")
        session = self._sessions[session_id]
        step_enum = OnboardingStep(step)
        for sp in session.steps:
            if sp.step == step_enum:
                sp.status = OnboardingStatus.COMPLETED
                sp.data = data or {}
                sp.completed_at = datetime.now(timezone.utc).isoformat()
                break
        # Advance current step
        for i, sp in enumerate(session.steps):
            if sp.status != OnboardingStatus.COMPLETED:
                session.current_step_index = i
                break
        else:
            session.status = OnboardingStatus.COMPLETED
            session.completed_at = datetime.now(timezone.utc).isoformat()
        return session

    def get_session(self, session_id: str) -> Optional[OnboardingSession]:
        return self._sessions.get(session_id)

    def list_sessions(self, status: Optional[str] = None) -> List[OnboardingSession]:
        sessions = list(self._sessions.values())
        if status:
            try:
                s = OnboardingStatus(status)
                sessions = [sess for sess in sessions if sess.status == s]
            except ValueError: pass
        return sorted(sessions, key=lambda s: s.created_at, reverse=True)

    def get_dashboard(self) -> Dict[str, Any]:
        all_s = list(self._sessions.values())
        return {"total_sessions": len(all_s), "in_progress": sum(1 for s in all_s if s.status == OnboardingStatus.IN_PROGRESS), "completed": sum(1 for s in all_s if s.status == OnboardingStatus.COMPLETED), "blocked": sum(1 for s in all_s if s.status == OnboardingStatus.BLOCKED), "initialized_at": self._initialized_at}
