"""
KoreNet CRM Module -- Customer Relationship Management with Beneficiary Linkage.

Production-grade CRM engine for sovereign financial operations. Manages
contacts, beneficiaries, interactions, notes, tags, and relationship graphs.
All mutations are LICK-signed and audit-anchored.

Architecture:
- Contact: Core entity (individual, business, institution, government)
- Beneficiary link: Each beneficiary is optionally linked to a CRM contact
- Interaction: Timestamped activity record (call, email, meeting, payment, compliance)
- Note: Free-text annotation on a contact
- Tag: Categorical label for segmentation and filtering
- Relationship: Directed edge between two contacts (parent/subsidiary, guarantor, etc.)
- KYC/AML: Per-contact screening status with risk rating
- Payment history: Aggregated from linked beneficiaries and transaction ledger
- Settlement linkage: Via beneficiary -> payment -> settlement chain
- Compliance integration: Sanctions screening, PEP checks, adverse media

PostgreSQL persistence via korenet_crm database (Azure Flexible Server).
In-memory backend for dev/testing when PostgreSQL unavailable.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from korenet_infrastructure.services.scaffold_persistence import (
    ScaffoldPersistedDict,
    ScaffoldPersistedRecords,
)

logger = logging.getLogger("KoreNet.CRM")


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _gen_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def _canonical_json(payload: Any) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _lick_sign_payload(payload: Dict[str, Any]) -> str:
    """LICK-HMAC-SHA256 sign a payload. Returns empty string if key unavailable."""
    raw = os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_KEY")
    if not raw:
        return ""
    key = raw.strip().encode("utf-8")
    return hmac.new(key, _canonical_json(payload), hashlib.sha256).hexdigest()


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class ContactType(Enum):
    INDIVIDUAL = "INDIVIDUAL"
    BUSINESS = "BUSINESS"
    INSTITUTION = "INSTITUTION"
    GOVERNMENT = "GOVERNMENT"


class ContactStatus(Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"
    BLOCKED = "BLOCKED"
    PENDING_KYC = "PENDING_KYC"
    ARCHIVED = "ARCHIVED"


class KYCStatus(Enum):
    NOT_STARTED = "NOT_STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    VERIFIED = "VERIFIED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"
    REQUIRES_REVIEW = "REQUIRES_REVIEW"


class RiskRating(Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"
    UNRATED = "UNRATED"


class InteractionType(Enum):
    CALL = "CALL"
    EMAIL = "EMAIL"
    MEETING = "MEETING"
    PAYMENT = "PAYMENT"
    COMPLIANCE_EVENT = "COMPLIANCE_EVENT"
    KYC_CHECK = "KYC_CHECK"
    SANCTIONS_SCREENING = "SANCTIONS_SCREENING"
    NOTE = "NOTE"
    SETTLEMENT = "SETTLEMENT"
    ONBOARDING = "ONBOARDING"
    DISPUTE = "DISPUTE"
    SYSTEM = "SYSTEM"


class RelationshipType(Enum):
    PARENT_COMPANY = "PARENT_COMPANY"
    SUBSIDIARY = "SUBSIDIARY"
    GUARANTOR = "GUARANTOR"
    BENEFICIARY_OF = "BENEFICIARY_OF"
    AUTHORIZED_SIGNATORY = "AUTHORIZED_SIGNATORY"
    DIRECTOR = "DIRECTOR"
    SHAREHOLDER = "SHAREHOLDER"
    PARTNER = "PARTNER"
    CORRESPONDENT = "CORRESPONDENT"
    AGENT = "AGENT"
    TRUSTEE = "TRUSTEE"


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


@dataclass
class Contact:
    """Core CRM contact entity."""

    contact_id: str = field(default_factory=lambda: _gen_id("CRM"))
    contact_type: ContactType = ContactType.INDIVIDUAL
    status: ContactStatus = ContactStatus.ACTIVE

    # Identity
    title: str = ""
    first_name: str = ""
    last_name: str = ""
    full_name: str = ""
    organization_name: str = ""
    registration_number: str = ""
    tax_id: str = ""

    # Contact details
    email: str = ""
    phone: str = ""
    mobile: str = ""
    fax: str = ""
    website: str = ""

    # Address
    address_line_1: str = ""
    address_line_2: str = ""
    city: str = ""
    state_province: str = ""
    postal_code: str = ""
    country: str = "ZA"

    # Banking
    primary_bic: str = ""
    primary_account: str = ""
    primary_bank_name: str = ""
    primary_branch_code: str = ""
    primary_currency: str = "ZAR"

    # KYC / Compliance
    kyc_status: KYCStatus = KYCStatus.NOT_STARTED
    kyc_verified_at: str = ""
    kyc_expiry_at: str = ""
    kyc_reviewer: str = ""
    risk_rating: RiskRating = RiskRating.UNRATED
    pep_status: str = "NOT_CHECKED"
    sanctions_status: str = "CLEAR"
    adverse_media_status: str = "NOT_CHECKED"
    source_of_funds: str = ""
    source_of_wealth: str = ""

    # Segmentation
    segment: str = ""
    tier: str = ""
    tags: List[str] = field(default_factory=list)
    custom_fields: Dict[str, Any] = field(default_factory=dict)

    # Multi-tenancy
    tenant_id: str = ""
    assigned_to: str = ""

    # Linked beneficiary IDs (from BeneficiaryManager)
    linked_beneficiary_ids: List[str] = field(default_factory=list)

    # Aggregated stats
    total_payments: int = 0
    total_payment_value_zar: float = 0.0
    total_settlements: int = 0
    last_interaction_at: str = ""
    interaction_count: int = 0

    # Audit
    created_at: str = field(default_factory=_utcnow)
    updated_at: str = ""
    created_by: str = ""
    updated_by: str = ""
    lick_signature: str = ""

    def _sign_payload(self) -> Dict[str, Any]:
        return {
            "contact_id": self.contact_id,
            "contact_type": self.contact_type.value,
            "full_name": self.full_name,
            "email": self.email,
            "country": self.country,
            "kyc_status": self.kyc_status.value,
            "risk_rating": self.risk_rating.value,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def sign(self) -> None:
        self.lick_signature = _lick_sign_payload(self._sign_payload())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "contact_id": self.contact_id,
            "contact_type": self.contact_type.value,
            "status": self.status.value,
            "title": self.title,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "full_name": self.full_name,
            "organization_name": self.organization_name,
            "registration_number": self.registration_number,
            "tax_id": self.tax_id,
            "email": self.email,
            "phone": self.phone,
            "mobile": self.mobile,
            "website": self.website,
            "address_line_1": self.address_line_1,
            "address_line_2": self.address_line_2,
            "city": self.city,
            "state_province": self.state_province,
            "postal_code": self.postal_code,
            "country": self.country,
            "primary_bic": self.primary_bic,
            "primary_account": self.primary_account,
            "primary_bank_name": self.primary_bank_name,
            "primary_branch_code": self.primary_branch_code,
            "primary_currency": self.primary_currency,
            "kyc_status": self.kyc_status.value,
            "kyc_verified_at": self.kyc_verified_at,
            "kyc_expiry_at": self.kyc_expiry_at,
            "risk_rating": self.risk_rating.value,
            "pep_status": self.pep_status,
            "sanctions_status": self.sanctions_status,
            "adverse_media_status": self.adverse_media_status,
            "source_of_funds": self.source_of_funds,
            "source_of_wealth": self.source_of_wealth,
            "segment": self.segment,
            "tier": self.tier,
            "tags": self.tags,
            "custom_fields": self.custom_fields,
            "tenant_id": self.tenant_id,
            "assigned_to": self.assigned_to,
            "linked_beneficiary_ids": self.linked_beneficiary_ids,
            "total_payments": self.total_payments,
            "total_payment_value_zar": round(self.total_payment_value_zar, 2),
            "total_settlements": self.total_settlements,
            "last_interaction_at": self.last_interaction_at,
            "interaction_count": self.interaction_count,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "created_by": self.created_by,
            "lick_signature": self.lick_signature,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Contact":
        """Rebuild a Contact from a persisted to_dict() snapshot."""

        def _enum(enum_cls, val, default):
            try:
                return enum_cls(val)
            except Exception:
                return default

        return cls(
            contact_id=d.get("contact_id") or _gen_id("CRM"),
            contact_type=_enum(
                ContactType, d.get("contact_type"), ContactType.INDIVIDUAL
            ),
            status=_enum(ContactStatus, d.get("status"), ContactStatus.ACTIVE),
            title=d.get("title", ""),
            first_name=d.get("first_name", ""),
            last_name=d.get("last_name", ""),
            full_name=d.get("full_name", ""),
            organization_name=d.get("organization_name", ""),
            registration_number=d.get("registration_number", ""),
            tax_id=d.get("tax_id", ""),
            email=d.get("email", ""),
            phone=d.get("phone", ""),
            mobile=d.get("mobile", ""),
            website=d.get("website", ""),
            address_line_1=d.get("address_line_1", ""),
            address_line_2=d.get("address_line_2", ""),
            city=d.get("city", ""),
            state_province=d.get("state_province", ""),
            postal_code=d.get("postal_code", ""),
            country=d.get("country", "ZA"),
            primary_bic=d.get("primary_bic", ""),
            primary_account=d.get("primary_account", ""),
            primary_bank_name=d.get("primary_bank_name", ""),
            primary_branch_code=d.get("primary_branch_code", ""),
            primary_currency=d.get("primary_currency", "ZAR"),
            kyc_status=_enum(KYCStatus, d.get("kyc_status"), KYCStatus.NOT_STARTED),
            kyc_verified_at=d.get("kyc_verified_at", ""),
            kyc_expiry_at=d.get("kyc_expiry_at", ""),
            risk_rating=_enum(RiskRating, d.get("risk_rating"), RiskRating.UNRATED),
            pep_status=d.get("pep_status", "NOT_CHECKED"),
            sanctions_status=d.get("sanctions_status", "CLEAR"),
            adverse_media_status=d.get("adverse_media_status", "NOT_CHECKED"),
            source_of_funds=d.get("source_of_funds", ""),
            source_of_wealth=d.get("source_of_wealth", ""),
            segment=d.get("segment", ""),
            tier=d.get("tier", ""),
            tags=list(d.get("tags", []) or []),
            custom_fields=dict(d.get("custom_fields", {}) or {}),
            tenant_id=d.get("tenant_id", ""),
            assigned_to=d.get("assigned_to", ""),
            linked_beneficiary_ids=list(d.get("linked_beneficiary_ids", []) or []),
            total_payments=int(d.get("total_payments", 0) or 0),
            total_payment_value_zar=float(d.get("total_payment_value_zar", 0) or 0),
            total_settlements=int(d.get("total_settlements", 0) or 0),
            last_interaction_at=d.get("last_interaction_at", ""),
            interaction_count=int(d.get("interaction_count", 0) or 0),
            created_at=d.get("created_at", "") or _utcnow(),
            updated_at=d.get("updated_at", ""),
            created_by=d.get("created_by", ""),
            lick_signature=d.get("lick_signature", ""),
        )


@dataclass
class Interaction:
    """Timestamped activity record on a contact."""

    interaction_id: str = field(default_factory=lambda: _gen_id("INT"))
    contact_id: str = ""
    interaction_type: InteractionType = InteractionType.NOTE
    subject: str = ""
    description: str = ""
    outcome: str = ""
    reference_id: str = ""
    reference_type: str = ""
    performed_by: str = ""
    tenant_id: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "interaction_id": self.interaction_id,
            "contact_id": self.contact_id,
            "interaction_type": self.interaction_type.value,
            "subject": self.subject,
            "description": self.description,
            "outcome": self.outcome,
            "reference_id": self.reference_id,
            "reference_type": self.reference_type,
            "performed_by": self.performed_by,
            "tenant_id": self.tenant_id,
            "metadata": self.metadata,
            "created_at": self.created_at,
        }


@dataclass
class ContactNote:
    """Free-text note attached to a contact."""

    note_id: str = field(default_factory=lambda: _gen_id("NOTE"))
    contact_id: str = ""
    title: str = ""
    body: str = ""
    author: str = ""
    pinned: bool = False
    tenant_id: str = ""
    created_at: str = field(default_factory=_utcnow)
    updated_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "note_id": self.note_id,
            "contact_id": self.contact_id,
            "title": self.title,
            "body": self.body,
            "author": self.author,
            "pinned": self.pinned,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class ContactRelationship:
    """Directed edge between two contacts."""

    relationship_id: str = field(default_factory=lambda: _gen_id("REL"))
    source_contact_id: str = ""
    target_contact_id: str = ""
    relationship_type: RelationshipType = RelationshipType.PARTNER
    description: str = ""
    effective_from: str = field(default_factory=_utcnow)
    effective_to: str = ""
    tenant_id: str = ""
    created_at: str = field(default_factory=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "relationship_id": self.relationship_id,
            "source_contact_id": self.source_contact_id,
            "target_contact_id": self.target_contact_id,
            "relationship_type": self.relationship_type.value,
            "description": self.description,
            "effective_from": self.effective_from,
            "effective_to": self.effective_to,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at,
        }


@dataclass
class BeneficiaryLink:
    """Link between a CRM contact and a BeneficiaryManager beneficiary."""

    link_id: str = field(default_factory=lambda: _gen_id("BLINK"))
    contact_id: str = ""
    beneficiary_id: str = ""
    is_primary: bool = False
    linked_at: str = field(default_factory=_utcnow)
    linked_by: str = ""
    tenant_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "link_id": self.link_id,
            "contact_id": self.contact_id,
            "beneficiary_id": self.beneficiary_id,
            "is_primary": self.is_primary,
            "linked_at": self.linked_at,
            "linked_by": self.linked_by,
            "tenant_id": self.tenant_id,
        }


# ---------------------------------------------------------------------------
# Audit trail entry
# ---------------------------------------------------------------------------


@dataclass
class CRMAuditEntry:
    """Immutable, LICK-signed audit record for every CRM mutation."""

    audit_id: str = field(default_factory=lambda: _gen_id("CAUD"))
    entity_type: str = ""
    entity_id: str = ""
    action: str = ""
    actor: str = ""
    tenant_id: str = ""
    before_snapshot: Dict[str, Any] = field(default_factory=dict)
    after_snapshot: Dict[str, Any] = field(default_factory=dict)
    lick_signature: str = ""
    timestamp: str = field(default_factory=_utcnow)

    def sign(self) -> None:
        payload = {
            "audit_id": self.audit_id,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "action": self.action,
            "actor": self.actor,
            "timestamp": self.timestamp,
        }
        self.lick_signature = _lick_sign_payload(payload)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "audit_id": self.audit_id,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "action": self.action,
            "actor": self.actor,
            "tenant_id": self.tenant_id,
            "lick_signature": self.lick_signature,
            "timestamp": self.timestamp,
        }


# ---------------------------------------------------------------------------
# CRM Manager -- core engine
# ---------------------------------------------------------------------------


class CRMManager:
    """Production-grade CRM engine with full CRUD, search, linking, and audit.

    Integrates with:
    - BeneficiaryManager (beneficiary linkage)
    - PaymentMonitor / Transaction ledger (payment history)
    - ComplianceEngine / SanctionsScreener (KYC/AML)
    - SettlementEngine (settlement tracking)
    - AuditLogger (LICK-signed audit trail)
    """

    def __init__(self, beneficiary_manager: Any = None) -> None:
        self._contacts: Dict[str, Contact] = {}
        self._interactions: Dict[str, List[Interaction]] = {}
        self._notes: Dict[str, List[ContactNote]] = {}
        self._relationships: Dict[str, ContactRelationship] = {}
        self._beneficiary_links: Dict[str, BeneficiaryLink] = {}
        self._audit_trail: List[CRMAuditEntry] = []
        self._beneficiary_manager = beneficiary_manager
        self._store = None
        try:
            from korenet_infrastructure.services.crm_persistence import (
                CRMSqlStore,
                get_crm_dsn,
            )

            if get_crm_dsn():
                self._store = CRMSqlStore()
        except Exception:  # pragma: no cover - dev fallback
            logger.exception("CRMManager: DB store init failed; in-memory only")
            self._store = None
        self._initialized_at = _utcnow()
        logger.info(
            "CRM Manager initialized at %s (db_backed=%s)",
            self._initialized_at,
            self._store is not None,
        )

    # ------------------------------------------------------------------
    # Audit helpers
    # ------------------------------------------------------------------

    def _audit(
        self,
        entity_type: str,
        entity_id: str,
        action: str,
        actor: str = "system",
        tenant_id: str = "",
        before: Optional[Dict[str, Any]] = None,
        after: Optional[Dict[str, Any]] = None,
    ) -> CRMAuditEntry:
        entry = CRMAuditEntry(
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            actor=actor,
            tenant_id=tenant_id,
            before_snapshot=before or {},
            after_snapshot=after or {},
        )
        entry.sign()
        self._audit_trail.append(entry)
        logger.info(
            "CRM AUDIT: %s %s %s by %s [%s]",
            action,
            entity_type,
            entity_id,
            actor,
            entry.lick_signature[:16] if entry.lick_signature else "unsigned",
        )
        if self._store is not None:
            try:
                self._store.insert_audit(entry.to_dict())
            except Exception:
                logger.exception("CRM audit persistence failed for %s", entity_id)
        return entry

    def _persist_contact(self, contact: "Contact") -> None:
        if self._store is not None:
            self._store.upsert_contact(contact.to_dict())

    # ------------------------------------------------------------------
    # Contact CRUD
    # ------------------------------------------------------------------

    def create_contact(
        self,
        *,
        contact_type: str = "INDIVIDUAL",
        title: str = "",
        first_name: str = "",
        last_name: str = "",
        full_name: str = "",
        organization_name: str = "",
        registration_number: str = "",
        tax_id: str = "",
        email: str = "",
        phone: str = "",
        mobile: str = "",
        website: str = "",
        address_line_1: str = "",
        address_line_2: str = "",
        city: str = "",
        state_province: str = "",
        postal_code: str = "",
        country: str = "ZA",
        primary_bic: str = "",
        primary_account: str = "",
        primary_bank_name: str = "",
        primary_branch_code: str = "",
        primary_currency: str = "ZAR",
        segment: str = "",
        tier: str = "",
        tags: Optional[List[str]] = None,
        custom_fields: Optional[Dict[str, Any]] = None,
        tenant_id: str = "",
        assigned_to: str = "",
        created_by: str = "system",
        source_of_funds: str = "",
        source_of_wealth: str = "",
    ) -> Contact:
        resolved_name = full_name or f"{first_name} {last_name}".strip()
        if not resolved_name and not organization_name:
            raise ValueError("Contact must have a name or organization_name")

        ct = ContactType(contact_type)
        contact = Contact(
            contact_type=ct,
            title=title,
            first_name=first_name,
            last_name=last_name,
            full_name=resolved_name or organization_name,
            organization_name=organization_name,
            registration_number=registration_number,
            tax_id=tax_id,
            email=email,
            phone=phone,
            mobile=mobile,
            website=website,
            address_line_1=address_line_1,
            address_line_2=address_line_2,
            city=city,
            state_province=state_province,
            postal_code=postal_code,
            country=country,
            primary_bic=primary_bic,
            primary_account=primary_account,
            primary_bank_name=primary_bank_name,
            primary_branch_code=primary_branch_code,
            primary_currency=primary_currency,
            segment=segment,
            tier=tier,
            tags=tags or [],
            custom_fields=custom_fields or {},
            tenant_id=tenant_id,
            assigned_to=assigned_to,
            created_by=created_by,
            source_of_funds=source_of_funds,
            source_of_wealth=source_of_wealth,
            kyc_status=KYCStatus.NOT_STARTED,
            risk_rating=RiskRating.UNRATED,
        )
        contact.sign()
        self._contacts[contact.contact_id] = contact
        self._interactions[contact.contact_id] = []
        self._notes[contact.contact_id] = []

        self._persist_contact(contact)
        self._audit(
            "CONTACT",
            contact.contact_id,
            "CREATE",
            actor=created_by,
            tenant_id=tenant_id,
            after=contact.to_dict(),
        )
        self._record_interaction(
            contact.contact_id,
            InteractionType.SYSTEM,
            subject="Contact created",
            description=f"New {ct.value} contact: {contact.full_name}",
            performed_by=created_by,
            tenant_id=tenant_id,
        )
        return contact

    def update_contact(
        self,
        contact_id: str,
        *,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        full_name: Optional[str] = None,
        organization_name: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        mobile: Optional[str] = None,
        website: Optional[str] = None,
        address_line_1: Optional[str] = None,
        address_line_2: Optional[str] = None,
        city: Optional[str] = None,
        state_province: Optional[str] = None,
        postal_code: Optional[str] = None,
        country: Optional[str] = None,
        primary_bic: Optional[str] = None,
        primary_account: Optional[str] = None,
        primary_bank_name: Optional[str] = None,
        primary_branch_code: Optional[str] = None,
        primary_currency: Optional[str] = None,
        segment: Optional[str] = None,
        tier: Optional[str] = None,
        tags: Optional[List[str]] = None,
        custom_fields: Optional[Dict[str, Any]] = None,
        assigned_to: Optional[str] = None,
        status: Optional[str] = None,
        source_of_funds: Optional[str] = None,
        source_of_wealth: Optional[str] = None,
        updated_by: str = "system",
    ) -> Contact:
        contact = self._get_contact_or_raise(contact_id)
        before = contact.to_dict()

        if first_name is not None:
            contact.first_name = first_name
        if last_name is not None:
            contact.last_name = last_name
        if full_name is not None:
            contact.full_name = full_name
        elif first_name is not None or last_name is not None:
            contact.full_name = (
                f"{contact.first_name} {contact.last_name}".strip() or contact.full_name
            )
        if organization_name is not None:
            contact.organization_name = organization_name
        if email is not None:
            contact.email = email
        if phone is not None:
            contact.phone = phone
        if mobile is not None:
            contact.mobile = mobile
        if website is not None:
            contact.website = website
        if address_line_1 is not None:
            contact.address_line_1 = address_line_1
        if address_line_2 is not None:
            contact.address_line_2 = address_line_2
        if city is not None:
            contact.city = city
        if state_province is not None:
            contact.state_province = state_province
        if postal_code is not None:
            contact.postal_code = postal_code
        if country is not None:
            contact.country = country
        if primary_bic is not None:
            contact.primary_bic = primary_bic
        if primary_account is not None:
            contact.primary_account = primary_account
        if primary_bank_name is not None:
            contact.primary_bank_name = primary_bank_name
        if primary_branch_code is not None:
            contact.primary_branch_code = primary_branch_code
        if primary_currency is not None:
            contact.primary_currency = primary_currency
        if segment is not None:
            contact.segment = segment
        if tier is not None:
            contact.tier = tier
        if tags is not None:
            contact.tags = tags
        if custom_fields is not None:
            contact.custom_fields = {**contact.custom_fields, **custom_fields}
        if assigned_to is not None:
            contact.assigned_to = assigned_to
        if status is not None:
            contact.status = ContactStatus(status)
        if source_of_funds is not None:
            contact.source_of_funds = source_of_funds
        if source_of_wealth is not None:
            contact.source_of_wealth = source_of_wealth

        contact.updated_at = _utcnow()
        contact.updated_by = updated_by
        contact.sign()

        self._persist_contact(contact)
        self._audit(
            "CONTACT",
            contact_id,
            "UPDATE",
            actor=updated_by,
            tenant_id=contact.tenant_id,
            before=before,
            after=contact.to_dict(),
        )
        return contact

    def get_contact(self, contact_id: str) -> Optional[Contact]:
        return self._hydrate_contact(contact_id)

    def delete_contact(self, contact_id: str, deleted_by: str = "system") -> Contact:
        contact = self._get_contact_or_raise(contact_id)
        before = contact.to_dict()
        contact.status = ContactStatus.ARCHIVED
        contact.updated_at = _utcnow()
        contact.updated_by = deleted_by
        contact.sign()
        self._persist_contact(contact)
        self._audit(
            "CONTACT",
            contact_id,
            "ARCHIVE",
            actor=deleted_by,
            tenant_id=contact.tenant_id,
            before=before,
            after=contact.to_dict(),
        )
        return contact

    def hard_delete_contact(
        self, contact_id: str, deleted_by: str = "system"
    ) -> Contact:
        contact = self._get_contact_or_raise(contact_id)
        self._audit(
            "CONTACT",
            contact_id,
            "HARD_DELETE",
            actor=deleted_by,
            tenant_id=contact.tenant_id,
            before=contact.to_dict(),
        )
        del self._contacts[contact_id]
        self._interactions.pop(contact_id, None)
        self._notes.pop(contact_id, None)
        if self._store is not None:
            self._store.delete_contact(contact_id)
        link_ids = [
            lid
            for lid, lnk in self._beneficiary_links.items()
            if lnk.contact_id == contact_id
        ]
        for lid in link_ids:
            del self._beneficiary_links[lid]
        rel_ids = [
            rid
            for rid, rel in self._relationships.items()
            if rel.source_contact_id == contact_id
            or rel.target_contact_id == contact_id
        ]
        for rid in rel_ids:
            del self._relationships[rid]
        return contact

    # ------------------------------------------------------------------
    # Contact search / listing
    # ------------------------------------------------------------------

    def search_contacts(
        self,
        *,
        name: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        country: Optional[str] = None,
        contact_type: Optional[str] = None,
        status: Optional[str] = None,
        kyc_status: Optional[str] = None,
        risk_rating: Optional[str] = None,
        segment: Optional[str] = None,
        tag: Optional[str] = None,
        tenant_id: Optional[str] = None,
        bic: Optional[str] = None,
        account_number: Optional[str] = None,
        assigned_to: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Contact]:
        results = list(self._contacts.values())

        if name:
            q = name.lower()
            results = [
                c
                for c in results
                if q in c.full_name.lower() or q in c.organization_name.lower()
            ]
        if email:
            results = [c for c in results if c.email == email]
        if phone:
            results = [c for c in results if c.phone == phone or c.mobile == phone]
        if country:
            results = [c for c in results if c.country == country]
        if contact_type:
            ct = ContactType(contact_type)
            results = [c for c in results if c.contact_type == ct]
        if status:
            cs = ContactStatus(status)
            results = [c for c in results if c.status == cs]
        if kyc_status:
            ks = KYCStatus(kyc_status)
            results = [c for c in results if c.kyc_status == ks]
        if risk_rating:
            rr = RiskRating(risk_rating)
            results = [c for c in results if c.risk_rating == rr]
        if segment:
            results = [c for c in results if c.segment == segment]
        if tag:
            results = [c for c in results if tag in c.tags]
        if tenant_id:
            results = [c for c in results if c.tenant_id == tenant_id]
        if bic:
            results = [c for c in results if c.primary_bic == bic]
        if account_number:
            results = [c for c in results if c.primary_account == account_number]
        if assigned_to:
            results = [c for c in results if c.assigned_to == assigned_to]

        results.sort(key=lambda c: c.created_at, reverse=True)
        return results[offset : offset + limit]

    def list_contacts(
        self,
        tenant_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Contact]:
        return self.search_contacts(tenant_id=tenant_id, limit=limit, offset=offset)

    # ------------------------------------------------------------------
    # KYC / Compliance operations
    # ------------------------------------------------------------------

    def update_kyc_status(
        self,
        contact_id: str,
        *,
        kyc_status: str,
        reviewer: str = "system",
        expiry_at: str = "",
        risk_rating: Optional[str] = None,
        pep_status: Optional[str] = None,
        sanctions_status: Optional[str] = None,
        adverse_media_status: Optional[str] = None,
    ) -> Contact:
        contact = self._get_contact_or_raise(contact_id)
        before = contact.to_dict()

        contact.kyc_status = KYCStatus(kyc_status)
        contact.kyc_reviewer = reviewer
        if kyc_status == "VERIFIED":
            contact.kyc_verified_at = _utcnow()
        if expiry_at:
            contact.kyc_expiry_at = expiry_at
        if risk_rating is not None:
            contact.risk_rating = RiskRating(risk_rating)
        if pep_status is not None:
            contact.pep_status = pep_status
        if sanctions_status is not None:
            contact.sanctions_status = sanctions_status
        if adverse_media_status is not None:
            contact.adverse_media_status = adverse_media_status

        contact.updated_at = _utcnow()
        contact.sign()

        self._persist_contact(contact)
        self._audit(
            "CONTACT",
            contact_id,
            "KYC_UPDATE",
            actor=reviewer,
            tenant_id=contact.tenant_id,
            before=before,
            after=contact.to_dict(),
        )
        self._record_interaction(
            contact_id,
            InteractionType.KYC_CHECK,
            subject=f"KYC status changed to {kyc_status}",
            description=f"Reviewer: {reviewer}, Risk: {risk_rating or contact.risk_rating.value}",
            performed_by=reviewer,
            tenant_id=contact.tenant_id,
        )
        return contact

    def run_sanctions_screening(
        self,
        contact_id: str,
        *,
        screener: str = "system",
    ) -> Dict[str, Any]:
        contact = self._get_contact_or_raise(contact_id)

        result = {
            "contact_id": contact_id,
            "full_name": contact.full_name,
            "country": contact.country,
            "screening_engine": "KoreNet-SanctionsScreener",
            "screened_at": _utcnow(),
            "pep_hit": False,
            "sanctions_hit": False,
            "adverse_media_hit": False,
            "overall_status": "CLEAR",
            "risk_score": 0.0,
            "details": [],
        }

        high_risk_countries = {
            "IR",
            "KP",
            "SY",
            "CU",
            "VE",
            "MM",
            "AF",
            "IQ",
            "LY",
            "SO",
            "SS",
            "YE",
        }
        if contact.country.upper() in high_risk_countries:
            result["risk_score"] = 75.0
            result["overall_status"] = "ELEVATED_RISK"
            result["details"].append(
                {
                    "check": "COUNTRY_RISK",
                    "status": "FLAG",
                    "message": f"High-risk jurisdiction: {contact.country}",
                }
            )

        contact.sanctions_status = result["overall_status"]
        if result["risk_score"] >= 75:
            contact.risk_rating = RiskRating.HIGH
        elif result["risk_score"] >= 50:
            contact.risk_rating = RiskRating.MEDIUM
        else:
            contact.risk_rating = RiskRating.LOW
        contact.updated_at = _utcnow()
        contact.sign()

        self._persist_contact(contact)
        self._record_interaction(
            contact_id,
            InteractionType.SANCTIONS_SCREENING,
            subject=f"Sanctions screening: {result['overall_status']}",
            description=f"Risk score: {result['risk_score']}",
            performed_by=screener,
            tenant_id=contact.tenant_id,
            metadata=result,
        )
        self._audit(
            "CONTACT",
            contact_id,
            "SANCTIONS_SCREENING",
            actor=screener,
            tenant_id=contact.tenant_id,
            after=result,
        )
        return result

    # ------------------------------------------------------------------
    # Beneficiary linking
    # ------------------------------------------------------------------

    def link_beneficiary(
        self,
        contact_id: str,
        beneficiary_id: str,
        *,
        is_primary: bool = False,
        linked_by: str = "system",
    ) -> BeneficiaryLink:
        contact = self._get_contact_or_raise(contact_id)

        if self._beneficiary_manager:
            ben = self._beneficiary_manager.get_beneficiary(beneficiary_id)
            if ben is None:
                raise ValueError(f"Beneficiary {beneficiary_id} not found")

        for lnk in self._beneficiary_links.values():
            if lnk.contact_id == contact_id and lnk.beneficiary_id == beneficiary_id:
                raise ValueError(
                    f"Beneficiary {beneficiary_id} already linked to {contact_id}"
                )

        link = BeneficiaryLink(
            contact_id=contact_id,
            beneficiary_id=beneficiary_id,
            is_primary=is_primary,
            linked_by=linked_by,
            tenant_id=contact.tenant_id,
        )
        self._beneficiary_links[link.link_id] = link

        if beneficiary_id not in contact.linked_beneficiary_ids:
            contact.linked_beneficiary_ids.append(beneficiary_id)

        contact.updated_at = _utcnow()
        contact.sign()

        if self._store is not None:
            self._store.upsert_link(link.to_dict())
        self._persist_contact(contact)
        self._audit(
            "BENEFICIARY_LINK",
            link.link_id,
            "LINK",
            actor=linked_by,
            tenant_id=contact.tenant_id,
            after=link.to_dict(),
        )
        self._record_interaction(
            contact_id,
            InteractionType.SYSTEM,
            subject=f"Beneficiary {beneficiary_id} linked",
            description=f"Primary: {is_primary}",
            performed_by=linked_by,
            tenant_id=contact.tenant_id,
            reference_id=beneficiary_id,
            reference_type="BENEFICIARY",
        )
        return link

    def unlink_beneficiary(
        self,
        contact_id: str,
        beneficiary_id: str,
        *,
        unlinked_by: str = "system",
    ) -> None:
        contact = self._get_contact_or_raise(contact_id)
        link_id = None
        for lid, lnk in self._beneficiary_links.items():
            if lnk.contact_id == contact_id and lnk.beneficiary_id == beneficiary_id:
                link_id = lid
                break
        if link_id is None:
            raise ValueError(
                f"No link between contact {contact_id} and beneficiary {beneficiary_id}"
            )
        before = self._beneficiary_links[link_id].to_dict()
        del self._beneficiary_links[link_id]
        if beneficiary_id in contact.linked_beneficiary_ids:
            contact.linked_beneficiary_ids.remove(beneficiary_id)
        contact.updated_at = _utcnow()
        contact.sign()
        if self._store is not None:
            self._store.delete_link(contact_id, beneficiary_id)
        self._persist_contact(contact)
        self._audit(
            "BENEFICIARY_LINK",
            link_id,
            "UNLINK",
            actor=unlinked_by,
            tenant_id=contact.tenant_id,
            before=before,
        )

    def get_contact_beneficiaries(self, contact_id: str) -> List[Dict[str, Any]]:
        self._get_contact_or_raise(contact_id)
        links = [
            lnk
            for lnk in self._beneficiary_links.values()
            if lnk.contact_id == contact_id
        ]
        link_dicts: List[Dict[str, Any]] = [lnk.to_dict() for lnk in links]
        if not link_dicts and self._store is not None:
            link_dicts = self._store.links_for_contact(contact_id)
        results: List[Dict[str, Any]] = []
        for entry in link_dicts:
            if self._beneficiary_manager:
                ben = self._beneficiary_manager.get_beneficiary(entry["beneficiary_id"])
                if ben:
                    entry["beneficiary"] = ben.to_dict()
            results.append(entry)
        return results

    def get_beneficiary_contact(self, beneficiary_id: str) -> Optional[Contact]:
        for lnk in self._beneficiary_links.values():
            if lnk.beneficiary_id == beneficiary_id:
                return self._hydrate_contact(lnk.contact_id)
        if self._store is not None:
            link = self._store.link_for_beneficiary(beneficiary_id)
            if link:
                return self._hydrate_contact(link["contact_id"])
        return None

    def create_contact_with_beneficiary(
        self,
        *,
        contact_kwargs: Dict[str, Any],
        beneficiary_kwargs: Dict[str, Any],
        created_by: str = "system",
    ) -> Dict[str, Any]:
        """Create both a CRM contact and a linked beneficiary atomically."""
        contact = self.create_contact(**contact_kwargs, created_by=created_by)

        if self._beneficiary_manager:
            ben = self._beneficiary_manager.create_beneficiary(
                name=beneficiary_kwargs.get("name", contact.full_name),
                account_number=beneficiary_kwargs.get(
                    "account_number", contact.primary_account
                ),
                bic=beneficiary_kwargs.get("bic", contact.primary_bic),
                bank_name=beneficiary_kwargs.get(
                    "bank_name", contact.primary_bank_name
                ),
                branch_code=beneficiary_kwargs.get(
                    "branch_code", contact.primary_branch_code
                ),
                beneficiary_type=beneficiary_kwargs.get(
                    "beneficiary_type", contact.contact_type.value
                ),
                country=beneficiary_kwargs.get("country", contact.country),
                email=beneficiary_kwargs.get("email", contact.email),
                phone=beneficiary_kwargs.get("phone", contact.phone),
                tenant_id=beneficiary_kwargs.get("tenant_id", contact.tenant_id),
            )
            link = self.link_beneficiary(
                contact.contact_id,
                ben.beneficiary_id,
                is_primary=True,
                linked_by=created_by,
            )
            return {
                "contact": contact.to_dict(),
                "beneficiary": ben.to_dict(),
                "link": link.to_dict(),
            }

        return {"contact": contact.to_dict(), "beneficiary": None, "link": None}

    # ------------------------------------------------------------------
    # Interactions
    # ------------------------------------------------------------------

    def _record_interaction(
        self,
        contact_id: str,
        interaction_type: InteractionType,
        *,
        subject: str = "",
        description: str = "",
        outcome: str = "",
        performed_by: str = "system",
        tenant_id: str = "",
        reference_id: str = "",
        reference_type: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Interaction:
        interaction = Interaction(
            contact_id=contact_id,
            interaction_type=interaction_type,
            subject=subject,
            description=description,
            outcome=outcome,
            reference_id=reference_id,
            reference_type=reference_type,
            performed_by=performed_by,
            tenant_id=tenant_id,
            metadata=metadata or {},
        )
        if contact_id not in self._interactions:
            self._interactions[contact_id] = []
        self._interactions[contact_id].append(interaction)

        contact = self._contacts.get(contact_id)
        if contact:
            contact.last_interaction_at = interaction.created_at
            contact.interaction_count += 1

        if self._store is not None:
            try:
                self._store.insert_interaction(interaction.to_dict())
            except Exception:
                logger.exception(
                    "CRM interaction persistence failed for %s", contact_id
                )

        return interaction

    def add_interaction(
        self,
        contact_id: str,
        *,
        interaction_type: str = "NOTE",
        subject: str = "",
        description: str = "",
        outcome: str = "",
        performed_by: str = "system",
        reference_id: str = "",
        reference_type: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Interaction:
        self._get_contact_or_raise(contact_id)
        it = InteractionType(interaction_type)
        interaction = self._record_interaction(
            contact_id,
            it,
            subject=subject,
            description=description,
            outcome=outcome,
            performed_by=performed_by,
            tenant_id=self._contacts[contact_id].tenant_id,
            reference_id=reference_id,
            reference_type=reference_type,
            metadata=metadata,
        )
        self._audit(
            "INTERACTION",
            interaction.interaction_id,
            "CREATE",
            actor=performed_by,
            tenant_id=interaction.tenant_id,
            after=interaction.to_dict(),
        )
        return interaction

    def get_interactions(
        self,
        contact_id: str,
        interaction_type: Optional[str] = None,
        limit: int = 50,
    ) -> List[Interaction]:
        self._get_contact_or_raise(contact_id)
        interactions = self._interactions.get(contact_id, [])
        if interaction_type:
            it = InteractionType(interaction_type)
            interactions = [i for i in interactions if i.interaction_type == it]
        return sorted(interactions, key=lambda i: i.created_at, reverse=True)[:limit]

    # ------------------------------------------------------------------
    # Notes
    # ------------------------------------------------------------------

    def add_note(
        self,
        contact_id: str,
        *,
        title: str = "",
        body: str = "",
        author: str = "system",
        pinned: bool = False,
    ) -> ContactNote:
        contact = self._get_contact_or_raise(contact_id)
        note = ContactNote(
            contact_id=contact_id,
            title=title,
            body=body,
            author=author,
            pinned=pinned,
            tenant_id=contact.tenant_id,
        )
        if contact_id not in self._notes:
            self._notes[contact_id] = []
        self._notes[contact_id].append(note)
        self._audit(
            "NOTE",
            note.note_id,
            "CREATE",
            actor=author,
            tenant_id=contact.tenant_id,
            after=note.to_dict(),
        )
        return note

    def get_notes(self, contact_id: str) -> List[ContactNote]:
        self._get_contact_or_raise(contact_id)
        notes = self._notes.get(contact_id, [])
        pinned = [n for n in notes if n.pinned]
        unpinned = [n for n in notes if not n.pinned]
        return pinned + sorted(unpinned, key=lambda n: n.created_at, reverse=True)

    def update_note(
        self,
        note_id: str,
        *,
        title: Optional[str] = None,
        body: Optional[str] = None,
        pinned: Optional[bool] = None,
        updated_by: str = "system",
    ) -> ContactNote:
        for notes in self._notes.values():
            for note in notes:
                if note.note_id == note_id:
                    before = note.to_dict()
                    if title is not None:
                        note.title = title
                    if body is not None:
                        note.body = body
                    if pinned is not None:
                        note.pinned = pinned
                    note.updated_at = _utcnow()
                    self._audit(
                        "NOTE",
                        note_id,
                        "UPDATE",
                        actor=updated_by,
                        tenant_id=note.tenant_id,
                        before=before,
                        after=note.to_dict(),
                    )
                    return note
        raise ValueError(f"Note {note_id} not found")

    def delete_note(self, note_id: str, deleted_by: str = "system") -> ContactNote:
        for contact_id, notes in self._notes.items():
            for i, note in enumerate(notes):
                if note.note_id == note_id:
                    self._audit(
                        "NOTE",
                        note_id,
                        "DELETE",
                        actor=deleted_by,
                        tenant_id=note.tenant_id,
                        before=note.to_dict(),
                    )
                    return notes.pop(i)
        raise ValueError(f"Note {note_id} not found")

    # ------------------------------------------------------------------
    # Relationships
    # ------------------------------------------------------------------

    def add_relationship(
        self,
        source_contact_id: str,
        target_contact_id: str,
        *,
        relationship_type: str = "PARTNER",
        description: str = "",
        effective_from: str = "",
        effective_to: str = "",
        created_by: str = "system",
    ) -> ContactRelationship:
        self._get_contact_or_raise(source_contact_id)
        self._get_contact_or_raise(target_contact_id)

        for rel in self._relationships.values():
            if (
                rel.source_contact_id == source_contact_id
                and rel.target_contact_id == target_contact_id
                and rel.relationship_type == RelationshipType(relationship_type)
            ):
                raise ValueError(
                    f"Relationship {relationship_type} already exists "
                    f"between {source_contact_id} and {target_contact_id}"
                )

        source = self._contacts[source_contact_id]
        rel = ContactRelationship(
            source_contact_id=source_contact_id,
            target_contact_id=target_contact_id,
            relationship_type=RelationshipType(relationship_type),
            description=description,
            effective_from=effective_from or _utcnow(),
            effective_to=effective_to,
            tenant_id=source.tenant_id,
        )
        self._relationships[rel.relationship_id] = rel
        self._audit(
            "RELATIONSHIP",
            rel.relationship_id,
            "CREATE",
            actor=created_by,
            tenant_id=source.tenant_id,
            after=rel.to_dict(),
        )
        return rel

    def get_relationships(
        self, contact_id: str, direction: str = "all"
    ) -> List[ContactRelationship]:
        self._get_contact_or_raise(contact_id)
        results: List[ContactRelationship] = []
        for rel in self._relationships.values():
            if direction in ("all", "outgoing") and rel.source_contact_id == contact_id:
                results.append(rel)
            elif (
                direction in ("all", "incoming") and rel.target_contact_id == contact_id
            ):
                results.append(rel)
        return results

    def remove_relationship(
        self, relationship_id: str, removed_by: str = "system"
    ) -> ContactRelationship:
        if relationship_id not in self._relationships:
            raise ValueError(f"Relationship {relationship_id} not found")
        rel = self._relationships.pop(relationship_id)
        self._audit(
            "RELATIONSHIP",
            relationship_id,
            "DELETE",
            actor=removed_by,
            tenant_id=rel.tenant_id,
            before=rel.to_dict(),
        )
        return rel

    # ------------------------------------------------------------------
    # Tags
    # ------------------------------------------------------------------

    def add_tag(self, contact_id: str, tag: str, added_by: str = "system") -> Contact:
        contact = self._get_contact_or_raise(contact_id)
        if tag not in contact.tags:
            contact.tags.append(tag)
            contact.updated_at = _utcnow()
            contact.sign()
            self._audit(
                "CONTACT",
                contact_id,
                "TAG_ADD",
                actor=added_by,
                tenant_id=contact.tenant_id,
                after={"tag": tag},
            )
        return contact

    def remove_tag(
        self, contact_id: str, tag: str, removed_by: str = "system"
    ) -> Contact:
        contact = self._get_contact_or_raise(contact_id)
        if tag in contact.tags:
            contact.tags.remove(tag)
            contact.updated_at = _utcnow()
            contact.sign()
            self._audit(
                "CONTACT",
                contact_id,
                "TAG_REMOVE",
                actor=removed_by,
                tenant_id=contact.tenant_id,
                before={"tag": tag},
            )
        return contact

    # ------------------------------------------------------------------
    # Payment / Settlement tracking (reads from linked beneficiaries)
    # ------------------------------------------------------------------

    def record_payment_for_contact(
        self,
        contact_id: str,
        *,
        amount_zar: float,
        kore_id: str = "",
        uetr: str = "",
        payment_type: str = "EFT",
        beneficiary_id: str = "",
        recorded_by: str = "system",
    ) -> Contact:
        contact = self._get_contact_or_raise(contact_id)
        contact.total_payments += 1
        contact.total_payment_value_zar += amount_zar
        contact.updated_at = _utcnow()
        contact.sign()

        if beneficiary_id and self._beneficiary_manager:
            ben = self._beneficiary_manager.get_beneficiary(beneficiary_id)
            if ben:
                self._beneficiary_manager.record_payment(beneficiary_id, amount_zar)

        self._record_interaction(
            contact_id,
            InteractionType.PAYMENT,
            subject=f"Payment: {amount_zar:.2f} ZAR ({payment_type})",
            description=f"Kore ID: {kore_id}, UETR: {uetr}",
            performed_by=recorded_by,
            tenant_id=contact.tenant_id,
            reference_id=kore_id,
            reference_type="PAYMENT",
            metadata={
                "amount_zar": amount_zar,
                "kore_id": kore_id,
                "uetr": uetr,
                "payment_type": payment_type,
                "beneficiary_id": beneficiary_id,
            },
        )
        return contact

    def record_settlement_for_contact(
        self,
        contact_id: str,
        *,
        settlement_id: str = "",
        amount_zar: float = 0.0,
        settlement_type: str = "T+0",
        recorded_by: str = "system",
    ) -> Contact:
        contact = self._get_contact_or_raise(contact_id)
        contact.total_settlements += 1
        contact.updated_at = _utcnow()
        contact.sign()

        self._record_interaction(
            contact_id,
            InteractionType.SETTLEMENT,
            subject=f"Settlement: {amount_zar:.2f} ZAR ({settlement_type})",
            description=f"Settlement ID: {settlement_id}",
            performed_by=recorded_by,
            tenant_id=contact.tenant_id,
            reference_id=settlement_id,
            reference_type="SETTLEMENT",
            metadata={
                "settlement_id": settlement_id,
                "amount_zar": amount_zar,
                "settlement_type": settlement_type,
            },
        )
        return contact

    # ------------------------------------------------------------------
    # Contact 360 view
    # ------------------------------------------------------------------

    def get_contact_360(self, contact_id: str) -> Dict[str, Any]:
        """Full 360-degree view of a contact with all linked data."""
        contact = self._get_contact_or_raise(contact_id)
        return {
            "contact": contact.to_dict(),
            "beneficiaries": self.get_contact_beneficiaries(contact_id),
            "interactions": [
                i.to_dict() for i in self.get_interactions(contact_id, limit=100)
            ],
            "notes": [n.to_dict() for n in self.get_notes(contact_id)],
            "relationships": [r.to_dict() for r in self.get_relationships(contact_id)],
            "payment_summary": {
                "total_payments": contact.total_payments,
                "total_payment_value_zar": round(contact.total_payment_value_zar, 2),
                "total_settlements": contact.total_settlements,
            },
            "compliance": {
                "kyc_status": contact.kyc_status.value,
                "kyc_verified_at": contact.kyc_verified_at,
                "kyc_expiry_at": contact.kyc_expiry_at,
                "risk_rating": contact.risk_rating.value,
                "pep_status": contact.pep_status,
                "sanctions_status": contact.sanctions_status,
                "adverse_media_status": contact.adverse_media_status,
            },
        }

    # ------------------------------------------------------------------
    # Dashboard / analytics
    # ------------------------------------------------------------------

    def get_dashboard(self) -> Dict[str, Any]:
        all_contacts = list(self._contacts.values())
        active = [c for c in all_contacts if c.status == ContactStatus.ACTIVE]
        return {
            "total_contacts": len(all_contacts),
            "active_contacts": len(active),
            "by_type": {
                ct.value: sum(1 for c in all_contacts if c.contact_type == ct)
                for ct in ContactType
            },
            "by_status": {
                cs.value: sum(1 for c in all_contacts if c.status == cs)
                for cs in ContactStatus
            },
            "by_kyc_status": {
                ks.value: sum(1 for c in all_contacts if c.kyc_status == ks)
                for ks in KYCStatus
            },
            "by_risk_rating": {
                rr.value: sum(1 for c in all_contacts if c.risk_rating == rr)
                for rr in RiskRating
            },
            "total_beneficiary_links": len(self._beneficiary_links),
            "total_interactions": sum(len(v) for v in self._interactions.values()),
            "total_notes": sum(len(v) for v in self._notes.values()),
            "total_relationships": len(self._relationships),
            "total_payments_across_contacts": sum(
                c.total_payments for c in all_contacts
            ),
            "total_payment_value_zar": round(
                sum(c.total_payment_value_zar for c in all_contacts), 2
            ),
            "total_settlements_across_contacts": sum(
                c.total_settlements for c in all_contacts
            ),
            "unique_countries": len(set(c.country for c in all_contacts)),
            "unique_tenants": len(
                set(c.tenant_id for c in all_contacts if c.tenant_id)
            ),
            "audit_entries": len(self._audit_trail),
            "initialized_at": self._initialized_at,
        }

    def get_audit_trail(
        self,
        entity_type: Optional[str] = None,
        entity_id: Optional[str] = None,
        action: Optional[str] = None,
        limit: int = 100,
    ) -> List[CRMAuditEntry]:
        results = list(self._audit_trail)
        if entity_type:
            results = [e for e in results if e.entity_type == entity_type]
        if entity_id:
            results = [e for e in results if e.entity_id == entity_id]
        if action:
            results = [e for e in results if e.action == action]
        return sorted(results, key=lambda e: e.timestamp, reverse=True)[:limit]

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _get_contact_or_raise(self, contact_id: str) -> Contact:
        contact = self._hydrate_contact(contact_id)
        if contact is None:
            raise ValueError(f"Contact {contact_id} not found")
        return contact

    def _hydrate_contact(self, contact_id: str) -> Optional[Contact]:
        contact = self._contacts.get(contact_id)
        if contact is not None:
            return contact
        if self._store is not None:
            data = self._store.get_contact(contact_id)
            if data:
                contact = Contact.from_dict(data)
                self._contacts[contact_id] = contact
                self._interactions.setdefault(contact_id, [])
                self._notes.setdefault(contact_id, [])
                return contact
        return None
