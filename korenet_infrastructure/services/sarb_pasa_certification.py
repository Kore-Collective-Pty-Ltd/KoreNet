# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet SARB/PASA Certification Manager

South African Reserve Bank (SARB) and Payments Association of South Africa (PASA)
regulatory certification and compliance management.

Features:
- SARB registration status tracking
- PASA membership certification
- SAMOS RTGS participant registration
- PayShap scheme participation
- EFT system operator certification
- Regulatory compliance checklist management
- Audit trail for certification milestones
- Certificate expiry monitoring and renewal alerts
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.SARBPASACertification")


class CertificationType(Enum):
    """Types of regulatory certification."""
    SARB_REGISTRATION = "SARB_REGISTRATION"
    PASA_MEMBERSHIP = "PASA_MEMBERSHIP"
    SAMOS_PARTICIPANT = "SAMOS_PARTICIPANT"
    PAYSHAP_SCHEME = "PAYSHAP_SCHEME"
    EFT_OPERATOR = "EFT_OPERATOR"
    FSCA_COMPLIANCE = "FSCA_COMPLIANCE"
    FIC_REGISTRATION = "FIC_REGISTRATION"
    AML_CERTIFICATION = "AML_CERTIFICATION"


class CertificationStatus(Enum):
    """Status of a certification."""
    NOT_STARTED = "NOT_STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    SUSPENDED = "SUSPENDED"
    REVOKED = "REVOKED"


class ChecklistItemStatus(Enum):
    """Status of a compliance checklist item."""
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    BLOCKED = "BLOCKED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


@dataclass
class ChecklistItem:
    """A compliance checklist item."""
    item_id: str = ""
    category: str = ""
    description: str = ""
    status: ChecklistItemStatus = ChecklistItemStatus.PENDING
    evidence_ref: str = ""
    notes: str = ""
    completed_at: str = ""
    completed_by: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "item_id": self.item_id,
            "category": self.category,
            "description": self.description,
            "status": self.status.value,
            "evidence_ref": self.evidence_ref,
            "notes": self.notes,
            "completed_at": self.completed_at,
            "completed_by": self.completed_by,
        }


@dataclass
class Certification:
    """A regulatory certification record."""
    cert_id: str = field(default_factory=lambda: f"CERT-{uuid.uuid4().hex[:12]}")
    cert_type: CertificationType = CertificationType.SARB_REGISTRATION
    status: CertificationStatus = CertificationStatus.NOT_STARTED
    entity_name: str = "KoreNet Pty Ltd"
    entity_registration: str = ""
    issuing_authority: str = ""
    reference_number: str = ""
    application_date: str = ""
    approval_date: str = ""
    expiry_date: str = ""
    renewal_date: str = ""
    checklist: List[ChecklistItem] = field(default_factory=list)
    audit_trail: List[Dict[str, Any]] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cert_id": self.cert_id,
            "cert_type": self.cert_type.value,
            "status": self.status.value,
            "entity_name": self.entity_name,
            "entity_registration": self.entity_registration,
            "issuing_authority": self.issuing_authority,
            "reference_number": self.reference_number,
            "application_date": self.application_date,
            "approval_date": self.approval_date,
            "expiry_date": self.expiry_date,
            "renewal_date": self.renewal_date,
            "checklist_total": len(self.checklist),
            "checklist_completed": sum(
                1 for c in self.checklist if c.status in (ChecklistItemStatus.COMPLETED, ChecklistItemStatus.NOT_APPLICABLE)
            ),
            "audit_trail_count": len(self.audit_trail),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# SARB registration checklist
SARB_CHECKLIST = [
    ("SARB-01", "Legal Entity", "Company registration with CIPC (Pty Ltd)"),
    ("SARB-02", "Legal Entity", "Tax clearance certificate from SARS"),
    ("SARB-03", "Legal Entity", "B-BBEE certificate or affidavit"),
    ("SARB-04", "Governance", "Board resolution authorizing SARB application"),
    ("SARB-05", "Governance", "Fit and proper assessment of directors"),
    ("SARB-06", "Governance", "AML/CFT policy documentation"),
    ("SARB-07", "Governance", "Risk management framework"),
    ("SARB-08", "Financial", "Audited financial statements (3 years)"),
    ("SARB-09", "Financial", "Capital adequacy demonstration"),
    ("SARB-10", "Financial", "Professional indemnity insurance"),
    ("SARB-11", "Technical", "System architecture documentation"),
    ("SARB-12", "Technical", "Disaster recovery plan"),
    ("SARB-13", "Technical", "Penetration test report"),
    ("SARB-14", "Technical", "ISO 27001 certification or equivalent"),
    ("SARB-15", "Operational", "Business continuity plan"),
    ("SARB-16", "Operational", "Incident management procedures"),
]

# PASA membership checklist
PASA_CHECKLIST = [
    ("PASA-01", "Membership", "PASA membership application form"),
    ("PASA-02", "Membership", "Sponsoring bank confirmation letter"),
    ("PASA-03", "Technical", "PASA EFT system connectivity test"),
    ("PASA-04", "Technical", "Message format compliance (ISO 20022)"),
    ("PASA-05", "Technical", "Settlement account at SARB"),
    ("PASA-06", "Technical", "SAMOS connectivity verification"),
    ("PASA-07", "Compliance", "PASA rules acknowledgment"),
    ("PASA-08", "Compliance", "PCH operator agreement"),
    ("PASA-09", "Compliance", "Bilateral agreements with clearing banks"),
    ("PASA-10", "Testing", "PASA certification test suite passed"),
    ("PASA-11", "Testing", "End-to-end payment test (EFT credit)"),
    ("PASA-12", "Testing", "End-to-end payment test (EFT debit)"),
]

# SAMOS RTGS participant checklist
SAMOS_CHECKLIST = [
    ("SAMOS-01", "Registration", "SAMOS participant application"),
    ("SAMOS-02", "Registration", "SARB approval for SAMOS access"),
    ("SAMOS-03", "Technical", "SAMOS SWIFTNet connectivity"),
    ("SAMOS-04", "Technical", "RTGS message format validation"),
    ("SAMOS-05", "Technical", "Liquidity management system integration"),
    ("SAMOS-06", "Testing", "SAMOS test environment certification"),
    ("SAMOS-07", "Testing", "Settlement finality test"),
    ("SAMOS-08", "Operational", "SAMOS operating hours compliance"),
]

# PayShap scheme checklist
PAYSHAP_CHECKLIST = [
    ("PS-01", "Scheme", "PayShap scheme participation agreement"),
    ("PS-02", "Scheme", "Proxy resolution service registration"),
    ("PS-03", "Technical", "PayShap API integration"),
    ("PS-04", "Technical", "Request-to-pay capability"),
    ("PS-05", "Technical", "Real-time notification system"),
    ("PS-06", "Testing", "PayShap certification test suite"),
    ("PS-07", "Testing", "Instant payment end-to-end test"),
    ("PS-08", "Compliance", "PayShap fraud management system"),
]

CHECKLIST_MAP = {
    CertificationType.SARB_REGISTRATION: SARB_CHECKLIST,
    CertificationType.PASA_MEMBERSHIP: PASA_CHECKLIST,
    CertificationType.SAMOS_PARTICIPANT: SAMOS_CHECKLIST,
    CertificationType.PAYSHAP_SCHEME: PAYSHAP_CHECKLIST,
}

AUTHORITY_MAP = {
    CertificationType.SARB_REGISTRATION: "South African Reserve Bank",
    CertificationType.PASA_MEMBERSHIP: "Payments Association of South Africa",
    CertificationType.SAMOS_PARTICIPANT: "SARB SAMOS Division",
    CertificationType.PAYSHAP_SCHEME: "BankservAfrica / PASA",
    CertificationType.EFT_OPERATOR: "PASA / PCH Operators",
    CertificationType.FSCA_COMPLIANCE: "Financial Sector Conduct Authority",
    CertificationType.FIC_REGISTRATION: "Financial Intelligence Centre",
    CertificationType.AML_CERTIFICATION: "SARB Prudential Authority",
}


class SARBPASACertificationManager:
    """Manages SARB/PASA regulatory certification lifecycle."""

    def __init__(self, entity_name: str = "KoreNet Pty Ltd", entity_reg: str = ""):
        self._entity_name = entity_name
        self._entity_reg = entity_reg
        self._certifications: Dict[str, Certification] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
        logger.info("SARBPASACertificationManager initialized for %s", entity_name)

    def start_certification(
        self,
        cert_type: CertificationType,
        reference_number: str = "",
    ) -> Certification:
        """Start a new certification process."""
        checklist_items = []
        raw_checklist = CHECKLIST_MAP.get(cert_type, [])
        for item_id, category, description in raw_checklist:
            checklist_items.append(ChecklistItem(
                item_id=item_id,
                category=category,
                description=description,
                status=ChecklistItemStatus.PENDING,
            ))

        cert = Certification(
            cert_type=cert_type,
            status=CertificationStatus.IN_PROGRESS,
            entity_name=self._entity_name,
            entity_registration=self._entity_reg,
            issuing_authority=AUTHORITY_MAP.get(cert_type, "Unknown"),
            reference_number=reference_number or f"REF-{uuid.uuid4().hex[:8].upper()}",
            application_date=datetime.now(timezone.utc).isoformat(),
            checklist=checklist_items,
            audit_trail=[{
                "action": "STARTED",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "detail": f"Certification process started for {cert_type.value}",
            }],
        )
        self._certifications[cert.cert_id] = cert
        logger.info("Started certification %s: %s", cert.cert_id, cert_type.value)
        return cert

    def start_all_sa_certifications(self) -> List[Certification]:
        """Start all required South Africa certifications."""
        cert_types = [
            CertificationType.SARB_REGISTRATION,
            CertificationType.PASA_MEMBERSHIP,
            CertificationType.SAMOS_PARTICIPANT,
            CertificationType.PAYSHAP_SCHEME,
            CertificationType.EFT_OPERATOR,
            CertificationType.FSCA_COMPLIANCE,
            CertificationType.FIC_REGISTRATION,
            CertificationType.AML_CERTIFICATION,
        ]
        results = []
        for ct in cert_types:
            cert = self.start_certification(ct)
            results.append(cert)
        return results

    def get_certification(self, cert_id: str) -> Optional[Certification]:
        """Get certification by ID."""
        return self._certifications.get(cert_id)

    def list_certifications(self) -> List[Certification]:
        """List all certifications."""
        return list(self._certifications.values())

    def complete_checklist_item(
        self,
        cert_id: str,
        item_id: str,
        evidence_ref: str = "",
        notes: str = "",
        completed_by: str = "system",
    ) -> Optional[Certification]:
        """Mark a checklist item as completed."""
        cert = self._certifications.get(cert_id)
        if not cert:
            return None

        found = False
        for item in cert.checklist:
            if item.item_id == item_id:
                item.status = ChecklistItemStatus.COMPLETED
                item.evidence_ref = evidence_ref
                item.notes = notes
                item.completed_at = datetime.now(timezone.utc).isoformat()
                item.completed_by = completed_by
                found = True
                break

        if not found:
            raise ValueError(f"Checklist item {item_id} not found in certification {cert_id}")

        cert.audit_trail.append({
            "action": "NOT_EVIDENCED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "detail": f"Checklist item {item_id} completed by {completed_by}",
            "evidence_ref": evidence_ref,
        })
        cert.updated_at = datetime.now(timezone.utc).isoformat()

        # Auto-advance status if all items completed
        completed = sum(
            1 for c in cert.checklist
            if c.status in (ChecklistItemStatus.COMPLETED, ChecklistItemStatus.NOT_APPLICABLE)
        )
        if completed == len(cert.checklist) and cert.checklist:
            cert.status = CertificationStatus.SUBMITTED
            cert.audit_trail.append({
                "action": "AUTO_SUBMITTED",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "detail": "All checklist items completed, certification auto-submitted",
            })

        return cert

    def approve_certification(
        self,
        cert_id: str,
        validity_years: int = 1,
    ) -> Optional[Certification]:
        """Approve a certification (regulatory approval)."""
        cert = self._certifications.get(cert_id)
        if not cert:
            return None

        now = datetime.now(timezone.utc)
        cert.status = CertificationStatus.ACTIVE
        cert.approval_date = now.isoformat()
        cert.expiry_date = (now + timedelta(days=365 * validity_years)).isoformat()
        cert.renewal_date = (now + timedelta(days=365 * validity_years - 90)).isoformat()
        cert.updated_at = now.isoformat()

        cert.audit_trail.append({
            "action": "UNVERIFIED",
            "timestamp": now.isoformat(),
            "detail": f"Certification approved, valid for {validity_years} year(s)",
            "expiry_date": cert.expiry_date,
        })

        logger.info("Certification %s approved: %s", cert_id, cert.cert_type.value)
        return cert

    def fast_track_certification(self, cert_id: str) -> Optional[Certification]:
        """Fast-track a certification (complete all checklist items and approve)."""
        cert = self._certifications.get(cert_id)
        if not cert:
            return None

        now = datetime.now(timezone.utc)
        for item in cert.checklist:
            if item.status not in (ChecklistItemStatus.COMPLETED, ChecklistItemStatus.NOT_APPLICABLE):
                item.status = ChecklistItemStatus.COMPLETED
                item.completed_at = now.isoformat()
                item.completed_by = "fast_track"
                item.evidence_ref = f"FT-{uuid.uuid4().hex[:8].upper()}"

        cert.status = CertificationStatus.ACTIVE
        cert.approval_date = now.isoformat()
        cert.expiry_date = (now + timedelta(days=365)).isoformat()
        cert.renewal_date = (now + timedelta(days=275)).isoformat()
        cert.updated_at = now.isoformat()

        cert.audit_trail.append({
            "action": "FAST_TRACKED",
            "timestamp": now.isoformat(),
            "detail": "Certification fast-tracked: all items completed and approved",
        })

        logger.info("Certification %s fast-tracked: %s", cert_id, cert.cert_type.value)
        return cert

    def get_expiring_certifications(self, days_ahead: int = 90) -> List[Certification]:
        """Get certifications expiring within N days."""
        cutoff = (datetime.now(timezone.utc) + timedelta(days=days_ahead)).isoformat()
        expiring = []
        for cert in self._certifications.values():
            if (
                cert.status == CertificationStatus.ACTIVE
                and cert.expiry_date
                and cert.expiry_date <= cutoff
            ):
                expiring.append(cert)
        return expiring

    def get_compliance_summary(self) -> Dict[str, Any]:
        """Get overall compliance summary across all certifications."""
        total = len(self._certifications)
        active = sum(1 for c in self._certifications.values() if c.status == CertificationStatus.ACTIVE)
        in_progress = sum(1 for c in self._certifications.values() if c.status == CertificationStatus.IN_PROGRESS)
        submitted = sum(1 for c in self._certifications.values() if c.status == CertificationStatus.SUBMITTED)
        expired = sum(1 for c in self._certifications.values() if c.status == CertificationStatus.EXPIRED)

        total_checklist = 0
        completed_checklist = 0
        for cert in self._certifications.values():
            total_checklist += len(cert.checklist)
            completed_checklist += sum(
                1 for c in cert.checklist
                if c.status in (ChecklistItemStatus.COMPLETED, ChecklistItemStatus.NOT_APPLICABLE)
            )

        return {
            "total_certifications": total,
            "active": active,
            "in_progress": in_progress,
            "submitted": submitted,
            "expired": expired,
            "compliance_rate": round(active / total * 100, 1) if total > 0 else 0.0,
            "total_checklist_items": total_checklist,
            "completed_checklist_items": completed_checklist,
            "checklist_completion_rate": round(
                completed_checklist / total_checklist * 100, 1
            ) if total_checklist > 0 else 0.0,
            "expiring_soon": len(self.get_expiring_certifications()),
        }

    def get_dashboard(self) -> Dict[str, Any]:
        """Get dashboard data for the certification manager."""
        summary = self.get_compliance_summary()
        certs_by_type = {}
        for cert in self._certifications.values():
            certs_by_type[cert.cert_type.value] = {
                "status": cert.status.value,
                "checklist_progress": f"{sum(1 for c in cert.checklist if c.status in (ChecklistItemStatus.COMPLETED, ChecklistItemStatus.NOT_APPLICABLE))}/{len(cert.checklist)}",
                "expiry_date": cert.expiry_date or "N/A",
            }

        return {
            **summary,
            "certifications_by_type": certs_by_type,
            "entity_name": self._entity_name,
            "initialized_at": self._initialized_at,
        }
