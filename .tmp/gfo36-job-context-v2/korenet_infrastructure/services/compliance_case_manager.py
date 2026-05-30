"""
Compliance Case Manager - Round 16 Feature 8.
End-to-end compliance case lifecycle with evidence collection.
"""
from __future__ import annotations
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class CaseStatus(Enum):
    OPEN = "OPEN"
    INVESTIGATING = "INVESTIGATING"
    PENDING_REVIEW = "PENDING_REVIEW"
    ESCALATED = "ESCALATED"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"

class CaseType(Enum):
    AML = "AML"
    KYC = "KYC"
    SANCTIONS = "SANCTIONS"
    FRAUD = "FRAUD"
    PEP = "PEP"
    REGULATORY = "REGULATORY"

class CasePriority(Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

@dataclass
class CaseEvidence:
    evidence_id: str = field(default_factory=lambda: f"CEV-{uuid.uuid4().hex[:10]}")
    description: str = ""
    evidence_type: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    added_by: str = ""
    added_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

@dataclass
class CaseNote:
    note_id: str = field(default_factory=lambda: f"CNT-{uuid.uuid4().hex[:10]}")
    message: str = ""
    author: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

@dataclass
class ComplianceCase:
    case_id: str = field(default_factory=lambda: f"CAS-{uuid.uuid4().hex[:10]}")
    title: str = ""
    case_type: CaseType = CaseType.AML
    priority: CasePriority = CasePriority.MEDIUM
    status: CaseStatus = CaseStatus.OPEN
    subject_name: str = ""
    subject_id: str = ""
    kore_ids: List[str] = field(default_factory=list)
    evidence: List[CaseEvidence] = field(default_factory=list)
    notes: List[CaseNote] = field(default_factory=list)
    assignee: str = ""
    tenant_id: str = ""
    resolution: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    resolved_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"case_id": self.case_id, "title": self.title, "case_type": self.case_type.value, "priority": self.priority.value, "status": self.status.value, "subject_name": self.subject_name, "assignee": self.assignee, "evidence_count": len(self.evidence), "notes_count": len(self.notes), "kore_ids": self.kore_ids, "tenant_id": self.tenant_id, "created_at": self.created_at, "resolved_at": self.resolved_at}

class ComplianceCaseManager:
    """End-to-end compliance case lifecycle."""
    def __init__(self) -> None:
        self._cases: Dict[str, ComplianceCase] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_case(self, title: str, case_type: str = "AML", priority: str = "MEDIUM", subject_name: str = "", subject_id: str = "", kore_ids: Optional[List[str]] = None, assignee: str = "", tenant_id: str = "") -> ComplianceCase:
        case = ComplianceCase(title=title, case_type=CaseType(case_type), priority=CasePriority(priority), subject_name=subject_name, subject_id=subject_id, kore_ids=kore_ids or [], assignee=assignee, tenant_id=tenant_id)
        self._cases[case.case_id] = case
        return case

    def add_evidence(self, case_id: str, description: str, evidence_type: str = "", data: Optional[Dict[str, Any]] = None, added_by: str = "") -> ComplianceCase:
        if case_id not in self._cases: raise ValueError(f"Case {case_id} not found")
        self._cases[case_id].evidence.append(CaseEvidence(description=description, evidence_type=evidence_type, data=data or {}, added_by=added_by))
        return self._cases[case_id]

    def add_note(self, case_id: str, message: str, author: str = "") -> ComplianceCase:
        if case_id not in self._cases: raise ValueError(f"Case {case_id} not found")
        self._cases[case_id].notes.append(CaseNote(message=message, author=author))
        return self._cases[case_id]

    def update_status(self, case_id: str, status: str) -> ComplianceCase:
        if case_id not in self._cases: raise ValueError(f"Case {case_id} not found")
        self._cases[case_id].status = CaseStatus(status)
        return self._cases[case_id]

    def resolve_case(self, case_id: str, resolution: str) -> ComplianceCase:
        if case_id not in self._cases: raise ValueError(f"Case {case_id} not found")
        case = self._cases[case_id]
        case.status = CaseStatus.RESOLVED
        case.resolution = resolution
        case.resolved_at = datetime.now(timezone.utc).isoformat()
        return case

    def close_case(self, case_id: str) -> ComplianceCase:
        if case_id not in self._cases: raise ValueError(f"Case {case_id} not found")
        self._cases[case_id].status = CaseStatus.CLOSED
        return self._cases[case_id]

    def get_case(self, case_id: str) -> Optional[ComplianceCase]:
        return self._cases.get(case_id)

    def list_cases(self, status: Optional[str] = None, case_type: Optional[str] = None, priority: Optional[str] = None, tenant_id: Optional[str] = None) -> List[ComplianceCase]:
        cases = list(self._cases.values())
        if status:
            try:
                s = CaseStatus(status)
                cases = [c for c in cases if c.status == s]
            except ValueError: pass
        if case_type:
            try:
                t = CaseType(case_type)
                cases = [c for c in cases if c.case_type == t]
            except ValueError: pass
        if priority:
            try:
                p = CasePriority(priority)
                cases = [c for c in cases if c.priority == p]
            except ValueError: pass
        if tenant_id: cases = [c for c in cases if c.tenant_id == tenant_id]
        return sorted(cases, key=lambda c: c.created_at, reverse=True)

    def get_dashboard(self) -> Dict[str, Any]:
        all_c = list(self._cases.values())
        return {"total_cases": len(all_c), "open": sum(1 for c in all_c if c.status == CaseStatus.OPEN), "investigating": sum(1 for c in all_c if c.status == CaseStatus.INVESTIGATING), "escalated": sum(1 for c in all_c if c.status == CaseStatus.ESCALATED), "resolved": sum(1 for c in all_c if c.status == CaseStatus.RESOLVED), "critical_cases": sum(1 for c in all_c if c.priority == CasePriority.CRITICAL), "total_evidence": sum(len(c.evidence) for c in all_c), "initialized_at": self._initialized_at}
