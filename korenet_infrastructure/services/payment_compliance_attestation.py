"""
Payment Compliance Attestation - Round 15 Feature 7.
Compliance attestation management with evidence and sign-off.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class AttestationStatus(Enum):
    PENDING = "PENDING"
    IN_REVIEW = "IN_REVIEW"
    ATTESTED = "ATTESTED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"

class AttestationType(Enum):
    AML = "AML"
    KYC = "KYC"
    SANCTIONS = "SANCTIONS"
    PEP = "PEP"
    REGULATORY = "REGULATORY"
    OPERATIONAL = "OPERATIONAL"

@dataclass
class Attestation:
    attestation_id: str = field(default_factory=lambda: f"ATT-{uuid.uuid4().hex[:10]}")
    attestation_type: AttestationType = AttestationType.AML
    subject: str = ""
    status: AttestationStatus = AttestationStatus.PENDING
    evidence: List[str] = field(default_factory=list)
    attested_by: str = ""
    reviewer: str = ""
    notes: str = ""
    kore_id: str = ""
    tenant_id: str = ""
    attested_at: str = ""
    expires_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"attestation_id": self.attestation_id, "type": self.attestation_type.value, "subject": self.subject, "status": self.status.value, "evidence_count": len(self.evidence), "attested_by": self.attested_by, "kore_id": self.kore_id, "tenant_id": self.tenant_id, "attested_at": self.attested_at, "created_at": self.created_at}

class PaymentComplianceAttestation:
    """Compliance attestation management."""
    def __init__(self) -> None:
        self._attestations: Dict[str, Attestation] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_attestation(self, attestation_type: str, subject: str, kore_id: str = "", tenant_id: str = "", evidence: Optional[List[str]] = None) -> Attestation:
        att = Attestation(attestation_type=AttestationType(attestation_type), subject=subject, kore_id=kore_id, tenant_id=tenant_id, evidence=evidence or [])
        self._attestations[att.attestation_id] = att
        return att

    def submit_for_review(self, attestation_id: str, reviewer: str) -> Attestation:
        if attestation_id not in self._attestations: raise ValueError(f"Attestation {attestation_id} not found")
        att = self._attestations[attestation_id]
        att.status = AttestationStatus.IN_REVIEW
        att.reviewer = reviewer
        return att

    def attest(self, attestation_id: str, attested_by: str, notes: str = "") -> Attestation:
        if attestation_id not in self._attestations: raise ValueError(f"Attestation {attestation_id} not found")
        att = self._attestations[attestation_id]
        att.status = AttestationStatus.ATTESTED
        att.attested_by = attested_by
        att.attested_at = datetime.now(timezone.utc).isoformat()
        att.notes = notes
        return att

    def reject(self, attestation_id: str, reason: str = "") -> Attestation:
        if attestation_id not in self._attestations: raise ValueError(f"Attestation {attestation_id} not found")
        att = self._attestations[attestation_id]
        att.status = AttestationStatus.REJECTED
        att.notes = reason
        return att

    def add_evidence(self, attestation_id: str, evidence: str) -> Attestation:
        if attestation_id not in self._attestations: raise ValueError(f"Attestation {attestation_id} not found")
        self._attestations[attestation_id].evidence.append(evidence)
        return self._attestations[attestation_id]

    def get_attestation(self, attestation_id: str) -> Optional[Attestation]:
        return self._attestations.get(attestation_id)

    def list_attestations(self, status: Optional[str] = None, attestation_type: Optional[str] = None, tenant_id: Optional[str] = None) -> List[Attestation]:
        atts = list(self._attestations.values())
        if status:
            try:
                s = AttestationStatus(status)
                atts = [a for a in atts if a.status == s]
            except ValueError: pass
        if attestation_type:
            try:
                t = AttestationType(attestation_type)
                atts = [a for a in atts if a.attestation_type == t]
            except ValueError: pass
        if tenant_id: atts = [a for a in atts if a.tenant_id == tenant_id]
        return sorted(atts, key=lambda a: a.created_at, reverse=True)

    def get_dashboard(self) -> Dict[str, Any]:
        all_a = list(self._attestations.values())
        return {"total_attestations": len(all_a), "pending": sum(1 for a in all_a if a.status == AttestationStatus.PENDING), "in_review": sum(1 for a in all_a if a.status == AttestationStatus.IN_REVIEW), "attested": sum(1 for a in all_a if a.status == AttestationStatus.ATTESTED), "rejected": sum(1 for a in all_a if a.status == AttestationStatus.REJECTED), "initialized_at": self._initialized_at}
