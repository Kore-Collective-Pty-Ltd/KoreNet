"""
KoreNet CRM Module API Endpoints

Full CRUD for contacts, beneficiary linking, interactions, notes,
relationships, KYC/compliance, and 360-degree contact views.

All mutations are LICK-signed and audit-anchored.
"""

import logging
import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/crm", tags=["CRM - Beneficiary Management"])

# ---------------------------------------------------------------------------
# Lazy-init: CRM + Beneficiary manager singletons
# ---------------------------------------------------------------------------

_crm_mgr = None
_ben_mgr = None


def _get_crm():
    global _crm_mgr, _ben_mgr
    if _crm_mgr is None:
        from korenet_infrastructure.services.beneficiary_management import (
            BeneficiaryManager,
        )
        from korenet_infrastructure.services.crm_module import CRMManager

        if _ben_mgr is None:
            _ben_mgr = BeneficiaryManager()
        _crm_mgr = CRMManager(beneficiary_manager=_ben_mgr)
    return _crm_mgr


def _get_ben():
    global _ben_mgr
    if _ben_mgr is None:
        from korenet_infrastructure.services.beneficiary_management import (
            BeneficiaryManager,
        )

        _ben_mgr = BeneficiaryManager()
    return _ben_mgr


# ---------------------------------------------------------------------------
# Pydantic request / response models
# ---------------------------------------------------------------------------


class CreateContactRequest(BaseModel):
    contact_type: str = Field(
        default="INDIVIDUAL",
        description="INDIVIDUAL, BUSINESS, INSTITUTION, GOVERNMENT",
    )
    title: str = Field(default="", description="Mr, Mrs, Dr, etc.")
    first_name: str = Field(default="", description="First name")
    last_name: str = Field(default="", description="Last name")
    full_name: str = Field(default="", description="Full name override")
    organization_name: str = Field(default="", description="Organisation/company name")
    registration_number: str = Field(
        default="", description="Business registration number"
    )
    tax_id: str = Field(default="", description="Tax identification number")
    email: str = Field(default="", description="Email address")
    phone: str = Field(default="", description="Phone number")
    mobile: str = Field(default="", description="Mobile number")
    website: str = Field(default="", description="Website URL")
    address_line_1: str = Field(default="", description="Street address")
    address_line_2: str = Field(default="", description="Suite/unit")
    city: str = Field(default="", description="City")
    state_province: str = Field(default="", description="State/province")
    postal_code: str = Field(default="", description="Postal code")
    country: str = Field(default="ZA", description="ISO 3166 country code")
    primary_bic: str = Field(default="", description="Primary BIC (ISO 9362)")
    primary_account: str = Field(default="", description="Primary bank account")
    primary_bank_name: str = Field(default="", description="Primary bank name")
    primary_branch_code: str = Field(default="", description="Primary branch code")
    primary_currency: str = Field(default="ZAR", description="ISO 4217 currency")
    segment: str = Field(default="", description="Customer segment")
    tier: str = Field(default="", description="Service tier")
    tags: List[str] = Field(default_factory=list, description="Tags for segmentation")
    custom_fields: Dict[str, Any] = Field(
        default_factory=dict, description="Custom fields"
    )
    tenant_id: str = Field(default="", description="Tenant ID for multi-tenancy")
    assigned_to: str = Field(default="", description="Assigned representative")
    source_of_funds: str = Field(default="", description="Source of funds declaration")
    source_of_wealth: str = Field(
        default="", description="Source of wealth declaration"
    )


class UpdateContactRequest(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    full_name: Optional[str] = None
    organization_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    website: Optional[str] = None
    address_line_1: Optional[str] = None
    address_line_2: Optional[str] = None
    city: Optional[str] = None
    state_province: Optional[str] = None
    postal_code: Optional[str] = None
    country: Optional[str] = None
    primary_bic: Optional[str] = None
    primary_account: Optional[str] = None
    primary_bank_name: Optional[str] = None
    primary_branch_code: Optional[str] = None
    primary_currency: Optional[str] = None
    segment: Optional[str] = None
    tier: Optional[str] = None
    tags: Optional[List[str]] = None
    custom_fields: Optional[Dict[str, Any]] = None
    assigned_to: Optional[str] = None
    status: Optional[str] = None
    source_of_funds: Optional[str] = None
    source_of_wealth: Optional[str] = None


class KYCUpdateRequest(BaseModel):
    kyc_status: str = Field(
        ...,
        description="NOT_STARTED, IN_PROGRESS, VERIFIED, FAILED, EXPIRED, REQUIRES_REVIEW",
    )
    reviewer: str = Field(default="system", description="Reviewer identity")
    expiry_at: str = Field(default="", description="KYC expiry date (ISO 8601)")
    risk_rating: Optional[str] = Field(
        default=None, description="LOW, MEDIUM, HIGH, CRITICAL"
    )
    pep_status: Optional[str] = Field(default=None, description="PEP screening result")
    sanctions_status: Optional[str] = Field(
        default=None, description="Sanctions screening result"
    )
    adverse_media_status: Optional[str] = Field(
        default=None, description="Adverse media result"
    )


class LinkBeneficiaryRequest(BaseModel):
    beneficiary_id: str = Field(
        ..., description="Beneficiary ID from BeneficiaryManager"
    )
    is_primary: bool = Field(default=False, description="Primary beneficiary flag")


class CreateContactWithBeneficiaryRequest(BaseModel):
    contact: CreateContactRequest
    beneficiary_name: str = Field(
        default="", description="Beneficiary name (defaults to contact name)"
    )
    beneficiary_account_number: str = Field(
        default="", description="Account number (defaults to contact primary)"
    )
    beneficiary_bic: str = Field(
        default="", description="BIC (defaults to contact primary)"
    )
    beneficiary_bank_name: str = Field(default="", description="Bank name")
    beneficiary_branch_code: str = Field(default="", description="Branch code")
    beneficiary_type: str = Field(
        default="", description="INDIVIDUAL, BUSINESS, GOVERNMENT"
    )
    beneficiary_country: str = Field(default="", description="ISO 3166 country")


class AddInteractionRequest(BaseModel):
    interaction_type: str = Field(
        default="NOTE", description="CALL, EMAIL, MEETING, PAYMENT, etc."
    )
    subject: str = Field(default="", description="Subject line")
    description: str = Field(default="", description="Description")
    outcome: str = Field(default="", description="Outcome / result")
    performed_by: str = Field(
        default="system", description="User who performed the interaction"
    )
    reference_id: str = Field(default="", description="External reference ID")
    reference_type: str = Field(
        default="", description="Reference type (PAYMENT, SETTLEMENT, etc.)"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict, description="Additional metadata"
    )


class AddNoteRequest(BaseModel):
    title: str = Field(default="", description="Note title")
    body: str = Field(default="", description="Note body")
    author: str = Field(default="system", description="Note author")
    pinned: bool = Field(default=False, description="Pin note to top")


class UpdateNoteRequest(BaseModel):
    title: Optional[str] = None
    body: Optional[str] = None
    pinned: Optional[bool] = None


class AddRelationshipRequest(BaseModel):
    target_contact_id: str = Field(..., description="Target contact ID")
    relationship_type: str = Field(
        default="PARTNER", description="PARENT_COMPANY, SUBSIDIARY, GUARANTOR, etc."
    )
    description: str = Field(default="", description="Relationship description")
    effective_from: str = Field(default="", description="Start date")
    effective_to: str = Field(default="", description="End date")


class RecordPaymentRequest(BaseModel):
    amount_zar: float = Field(..., gt=0, description="Payment amount in ZAR")
    kore_id: str = Field(default="", description="KoreNet payment ID")
    uetr: str = Field(default="", description="UETR reference")
    payment_type: str = Field(default="EFT", description="Payment type")
    beneficiary_id: str = Field(default="", description="Linked beneficiary ID")


class RecordSettlementRequest(BaseModel):
    settlement_id: str = Field(default="", description="Settlement reference")
    amount_zar: float = Field(default=0.0, description="Settlement amount in ZAR")
    settlement_type: str = Field(default="T+0", description="Settlement type")


# ---------------------------------------------------------------------------
# Contact CRUD endpoints
# ---------------------------------------------------------------------------


@router.get("/dashboard")
async def crm_dashboard():
    """CRM module dashboard with aggregate statistics."""
    return _get_crm().get_dashboard()


@router.post("/contacts", status_code=status.HTTP_201_CREATED)
async def create_contact(req: CreateContactRequest):
    """Create a new CRM contact."""
    try:
        contact = _get_crm().create_contact(
            contact_type=req.contact_type,
            title=req.title,
            first_name=req.first_name,
            last_name=req.last_name,
            full_name=req.full_name,
            organization_name=req.organization_name,
            registration_number=req.registration_number,
            tax_id=req.tax_id,
            email=req.email,
            phone=req.phone,
            mobile=req.mobile,
            website=req.website,
            address_line_1=req.address_line_1,
            address_line_2=req.address_line_2,
            city=req.city,
            state_province=req.state_province,
            postal_code=req.postal_code,
            country=req.country,
            primary_bic=req.primary_bic,
            primary_account=req.primary_account,
            primary_bank_name=req.primary_bank_name,
            primary_branch_code=req.primary_branch_code,
            primary_currency=req.primary_currency,
            segment=req.segment,
            tier=req.tier,
            tags=req.tags,
            custom_fields=req.custom_fields,
            tenant_id=req.tenant_id,
            assigned_to=req.assigned_to,
            source_of_funds=req.source_of_funds,
            source_of_wealth=req.source_of_wealth,
        )
        return contact.to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/contacts")
async def list_contacts(
    tenant_id: Optional[str] = None,
    name: Optional[str] = None,
    email: Optional[str] = None,
    country: Optional[str] = None,
    contact_type: Optional[str] = None,
    status_filter: Optional[str] = None,
    kyc_status: Optional[str] = None,
    risk_rating: Optional[str] = None,
    segment: Optional[str] = None,
    tag: Optional[str] = None,
    bic: Optional[str] = None,
    assigned_to: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
):
    """Search and list CRM contacts with filtering."""
    contacts = _get_crm().search_contacts(
        name=name,
        email=email,
        country=country,
        contact_type=contact_type,
        status=status_filter,
        kyc_status=kyc_status,
        risk_rating=risk_rating,
        segment=segment,
        tag=tag,
        tenant_id=tenant_id,
        bic=bic,
        assigned_to=assigned_to,
        limit=limit,
        offset=offset,
    )
    return {"contacts": [c.to_dict() for c in contacts], "total": len(contacts)}


@router.get("/contacts/{contact_id}")
async def get_contact(contact_id: str):
    """Get a single contact by ID."""
    contact = _get_crm().get_contact(contact_id)
    if contact is None:
        raise HTTPException(status_code=404, detail=f"Contact {contact_id} not found")
    return contact.to_dict()


@router.put("/contacts/{contact_id}")
async def update_contact(contact_id: str, req: UpdateContactRequest):
    """Update contact fields."""
    try:
        updates = {k: v for k, v in req.model_dump().items() if v is not None}
        contact = _get_crm().update_contact(contact_id, **updates)
        return contact.to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.delete("/contacts/{contact_id}")
async def archive_contact(contact_id: str):
    """Soft-delete (archive) a contact."""
    try:
        contact = _get_crm().delete_contact(contact_id)
        return contact.to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.delete("/contacts/{contact_id}/permanent")
async def hard_delete_contact(contact_id: str):
    """Permanently delete a contact and all linked data."""
    try:
        contact = _get_crm().hard_delete_contact(contact_id)
        return {"deleted": True, "contact_id": contact.contact_id}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ---------------------------------------------------------------------------
# 360-degree view
# ---------------------------------------------------------------------------


@router.get("/contacts/{contact_id}/360")
async def contact_360_view(contact_id: str):
    """Full 360-degree view: contact + beneficiaries + interactions + notes + relationships + compliance."""
    try:
        return _get_crm().get_contact_360(contact_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ---------------------------------------------------------------------------
# KYC / Compliance
# ---------------------------------------------------------------------------


@router.put("/contacts/{contact_id}/kyc")
async def update_kyc(contact_id: str, req: KYCUpdateRequest):
    """Update KYC/AML compliance status for a contact."""
    try:
        contact = _get_crm().update_kyc_status(
            contact_id,
            kyc_status=req.kyc_status,
            reviewer=req.reviewer,
            expiry_at=req.expiry_at,
            risk_rating=req.risk_rating,
            pep_status=req.pep_status,
            sanctions_status=req.sanctions_status,
            adverse_media_status=req.adverse_media_status,
        )
        return contact.to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/contacts/{contact_id}/sanctions-screening")
async def run_sanctions_screening(contact_id: str):
    """Run sanctions/PEP/adverse media screening against a contact."""
    try:
        return _get_crm().run_sanctions_screening(contact_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ---------------------------------------------------------------------------
# Beneficiary linking
# ---------------------------------------------------------------------------


@router.post("/contacts/{contact_id}/beneficiaries")
async def link_beneficiary(contact_id: str, req: LinkBeneficiaryRequest):
    """Link an existing beneficiary to a CRM contact."""
    try:
        link = _get_crm().link_beneficiary(
            contact_id,
            req.beneficiary_id,
            is_primary=req.is_primary,
        )
        return link.to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/contacts/{contact_id}/beneficiaries/{beneficiary_id}")
async def unlink_beneficiary(contact_id: str, beneficiary_id: str):
    """Unlink a beneficiary from a CRM contact."""
    try:
        _get_crm().unlink_beneficiary(contact_id, beneficiary_id)
        return {"unlinked": True}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/contacts/{contact_id}/beneficiaries")
async def get_contact_beneficiaries(contact_id: str):
    """List all beneficiaries linked to a contact."""
    try:
        return {"beneficiaries": _get_crm().get_contact_beneficiaries(contact_id)}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/contacts-with-beneficiary", status_code=status.HTTP_201_CREATED)
async def create_contact_with_beneficiary(req: CreateContactWithBeneficiaryRequest):
    """Create a CRM contact and a linked beneficiary in one atomic operation."""
    try:
        contact_kwargs = req.contact.model_dump()
        beneficiary_kwargs = {
            "name": req.beneficiary_name,
            "account_number": req.beneficiary_account_number,
            "bic": req.beneficiary_bic,
            "bank_name": req.beneficiary_bank_name,
            "branch_code": req.beneficiary_branch_code,
            "beneficiary_type": req.beneficiary_type,
            "country": req.beneficiary_country,
        }
        beneficiary_kwargs = {k: v for k, v in beneficiary_kwargs.items() if v}
        return _get_crm().create_contact_with_beneficiary(
            contact_kwargs=contact_kwargs,
            beneficiary_kwargs=beneficiary_kwargs,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/beneficiaries/{beneficiary_id}/contact")
async def get_beneficiary_contact(beneficiary_id: str):
    """Look up the CRM contact linked to a beneficiary."""
    contact = _get_crm().get_beneficiary_contact(beneficiary_id)
    if contact is None:
        raise HTTPException(
            status_code=404,
            detail=f"No CRM contact linked to beneficiary {beneficiary_id}",
        )
    return contact.to_dict()


# ---------------------------------------------------------------------------
# Interactions
# ---------------------------------------------------------------------------


@router.post("/contacts/{contact_id}/interactions")
async def add_interaction(contact_id: str, req: AddInteractionRequest):
    """Record an interaction (call, email, meeting, payment, etc.) on a contact."""
    try:
        interaction = _get_crm().add_interaction(
            contact_id,
            interaction_type=req.interaction_type,
            subject=req.subject,
            description=req.description,
            outcome=req.outcome,
            performed_by=req.performed_by,
            reference_id=req.reference_id,
            reference_type=req.reference_type,
            metadata=req.metadata,
        )
        return interaction.to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/contacts/{contact_id}/interactions")
async def get_interactions(
    contact_id: str,
    interaction_type: Optional[str] = None,
    limit: int = 50,
):
    """List interactions for a contact with optional type filter."""
    try:
        interactions = _get_crm().get_interactions(
            contact_id, interaction_type=interaction_type, limit=limit
        )
        return {"interactions": [i.to_dict() for i in interactions]}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------


@router.post("/contacts/{contact_id}/notes")
async def add_note(contact_id: str, req: AddNoteRequest):
    """Add a note to a contact."""
    try:
        note = _get_crm().add_note(
            contact_id,
            title=req.title,
            body=req.body,
            author=req.author,
            pinned=req.pinned,
        )
        return note.to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/contacts/{contact_id}/notes")
async def get_notes(contact_id: str):
    """List notes for a contact (pinned first, then newest)."""
    try:
        notes = _get_crm().get_notes(contact_id)
        return {"notes": [n.to_dict() for n in notes]}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.put("/notes/{note_id}")
async def update_note(note_id: str, req: UpdateNoteRequest):
    """Update a note."""
    try:
        updates = {k: v for k, v in req.model_dump().items() if v is not None}
        note = _get_crm().update_note(note_id, **updates)
        return note.to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.delete("/notes/{note_id}")
async def delete_note(note_id: str):
    """Delete a note."""
    try:
        note = _get_crm().delete_note(note_id)
        return {"deleted": True, "note_id": note.note_id}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ---------------------------------------------------------------------------
# Relationships
# ---------------------------------------------------------------------------


@router.post("/contacts/{contact_id}/relationships")
async def add_relationship(contact_id: str, req: AddRelationshipRequest):
    """Add a directional relationship between two contacts."""
    try:
        rel = _get_crm().add_relationship(
            contact_id,
            req.target_contact_id,
            relationship_type=req.relationship_type,
            description=req.description,
            effective_from=req.effective_from,
            effective_to=req.effective_to,
        )
        return rel.to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/contacts/{contact_id}/relationships")
async def get_relationships(contact_id: str, direction: str = "all"):
    """List relationships for a contact (direction: all, incoming, outgoing)."""
    try:
        rels = _get_crm().get_relationships(contact_id, direction=direction)
        return {"relationships": [r.to_dict() for r in rels]}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.delete("/relationships/{relationship_id}")
async def remove_relationship(relationship_id: str):
    """Remove a relationship."""
    try:
        rel = _get_crm().remove_relationship(relationship_id)
        return {"deleted": True, "relationship_id": rel.relationship_id}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ---------------------------------------------------------------------------
# Tags
# ---------------------------------------------------------------------------


@router.post("/contacts/{contact_id}/tags")
async def add_tag(contact_id: str, request: Request):
    """Add a tag to a contact."""
    body = await request.json()
    tag = body.get("tag", "")
    if not tag:
        raise HTTPException(status_code=400, detail="tag is required")
    try:
        contact = _get_crm().add_tag(contact_id, tag)
        return {"tags": contact.tags}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.delete("/contacts/{contact_id}/tags/{tag}")
async def remove_tag(contact_id: str, tag: str):
    """Remove a tag from a contact."""
    try:
        contact = _get_crm().remove_tag(contact_id, tag)
        return {"tags": contact.tags}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ---------------------------------------------------------------------------
# Payment / Settlement tracking
# ---------------------------------------------------------------------------


@router.post("/contacts/{contact_id}/payments")
async def record_payment(contact_id: str, req: RecordPaymentRequest):
    """Record a payment against a CRM contact (updates aggregates + interaction log)."""
    try:
        contact = _get_crm().record_payment_for_contact(
            contact_id,
            amount_zar=req.amount_zar,
            kore_id=req.kore_id,
            uetr=req.uetr,
            payment_type=req.payment_type,
            beneficiary_id=req.beneficiary_id,
        )
        return {
            "contact_id": contact.contact_id,
            "total_payments": contact.total_payments,
            "total_payment_value_zar": round(contact.total_payment_value_zar, 2),
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/contacts/{contact_id}/settlements")
async def record_settlement(contact_id: str, req: RecordSettlementRequest):
    """Record a settlement against a CRM contact."""
    try:
        contact = _get_crm().record_settlement_for_contact(
            contact_id,
            settlement_id=req.settlement_id,
            amount_zar=req.amount_zar,
            settlement_type=req.settlement_type,
        )
        return {
            "contact_id": contact.contact_id,
            "total_settlements": contact.total_settlements,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ---------------------------------------------------------------------------
# Audit trail
# ---------------------------------------------------------------------------


@router.get("/audit")
async def get_audit_trail(
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    action: Optional[str] = None,
    limit: int = 100,
):
    """CRM audit trail with optional filtering."""
    entries = _get_crm().get_audit_trail(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        limit=limit,
    )
    return {"audit_entries": [e.to_dict() for e in entries]}
