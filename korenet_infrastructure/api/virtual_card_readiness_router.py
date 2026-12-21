"""
REST API for read-only virtual card readiness & compliance verification.
"""
from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from korenet_infrastructure.services.virtual_card_readiness_verification import (
    EmployeeHashBinding,
    LicensedProviderVirtualCardRecord,
    ReadinessVerificationPolicy,
    VirtualCardReadinessVerificationError,
    VirtualCardReadinessVerificationService,
    _STANDARD_DISCLAIMERS,
)

logger = logging.getLogger("KoreNet.VirtualCardReadiness")

router = APIRouter(
    prefix="/api/v1/payments/virtual-cards",
    tags=["Virtual Card Readiness"],
)

_service = VirtualCardReadinessVerificationService()


class ComplianceAttestationsModel(BaseModel):
    kyc_completed: bool = Field(False, alias="kycCompleted")
    aml_checks_passed: bool = Field(False, alias="amlChecksPassed")
    sanctions_screening_passed: bool = Field(
        False, alias="sanctionsScreeningPassed"
    )

    model_config = {"populate_by_name": True}


class AllowedUseFlagsModel(BaseModel):
    ecommerce_enabled: bool = Field(False, alias="ecommerceEnabled")
    international_enabled: bool = Field(False, alias="internationalEnabled")

    model_config = {"populate_by_name": True}


class VirtualCardProviderRecordModel(BaseModel):
    card_id: str = Field(..., alias="cardId")
    issuer_name: str = Field(..., alias="issuerName")
    program_id: str = Field(..., alias="programId")
    card_status: str = Field(..., alias="cardStatus")
    compliance_attestations: ComplianceAttestationsModel = Field(
        ..., alias="complianceAttestations"
    )
    cardholder_profile_hash: str = Field(..., alias="cardholderProfileHash")
    billing_address_hash: str = Field(..., alias="billingAddressHash")
    allowed_use_flags: AllowedUseFlagsModel = Field(
        default_factory=AllowedUseFlagsModel, alias="allowedUseFlags"
    )
    issuer_signature: str = Field(..., alias="issuerSignature")
    issuer_ready_for_use: bool = Field(False, alias="issuerReadyForUse")
    provider_acceptance_notes: str = Field("", alias="providerAcceptanceNotes")
    provider_limits_metadata: Dict[str, Any] = Field(
        default_factory=dict, alias="providerLimitsMetadata"
    )

    model_config = {"populate_by_name": True}


class EmployeeHashBindingModel(BaseModel):
    employee_profile_hash: str = Field(..., alias="employeeProfileHash")
    employee_address_hash: str = Field(..., alias="employeeAddressHash")

    model_config = {"populate_by_name": True}


class ReadinessPolicyModel(BaseModel):
    require_ecommerce: bool = Field(True, alias="requireEcommerce")
    require_international: bool = Field(False, alias="requireInternational")

    model_config = {"populate_by_name": True}


class VerifyVirtualCardReadinessRequest(BaseModel):
    card_record: VirtualCardProviderRecordModel = Field(..., alias="cardRecord")
    employee_binding: EmployeeHashBindingModel = Field(..., alias="employeeBinding")
    policy: ReadinessPolicyModel = Field(default_factory=ReadinessPolicyModel)
    correlation_id: Optional[str] = Field(None, alias="correlationId")

    model_config = {"populate_by_name": True}


@router.post("/readiness/verify")
def verify_virtual_card_readiness(
    body: VerifyVirtualCardReadinessRequest,
) -> Dict[str, Any]:
    """
    Read-only verification of a licensed issuer virtual card record.

    Does not issue cards, load funds, or process PII/biometrics.
    """
    correlation_id = body.correlation_id or f"VCRV-{uuid.uuid4().hex[:16]}"
    try:
        record = LicensedProviderVirtualCardRecord.from_mapping(
            body.card_record.model_dump(by_alias=True)
        )
        employee = EmployeeHashBinding.from_mapping(
            body.employee_binding.model_dump(by_alias=True)
        )
        policy = ReadinessVerificationPolicy.from_mapping(
            body.policy.model_dump(by_alias=True)
        )
        report = _service.verify(
            record,
            employee,
            policy=policy,
            correlation_id=correlation_id,
        )
        return report.to_dict()
    except VirtualCardReadinessVerificationError as exc:
        logger.warning(
            "Virtual card readiness verify failed correlationId=%s reasons=%s",
            exc.correlation_id,
            exc.failure_reasons,
        )
        raise HTTPException(
            status_code=422,
            detail={
                "error": "VERIFICATION_FAILED_CLOSED",
                "correlationId": exc.correlation_id,
                "failureReasons": exc.failure_reasons,
                "disclaimers": list(_STANDARD_DISCLAIMERS),
            },
        ) from exc


@router.get("/readiness/reports/{verification_id}")
def get_readiness_report(verification_id: str) -> Dict[str, Any]:
    report = _service.get_report(verification_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Readiness report not found")
    return report.to_dict()


@router.get("/readiness/reports/by-card/{card_id}")
def list_readiness_reports_for_card(card_id: str) -> Dict[str, Any]:
    reports = _service.list_reports_for_card(card_id)
    return {
        "cardId": card_id,
        "reports": [r.to_dict()["readinessReport"] for r in reports],
    }


@router.get("/readiness/audit")
def get_readiness_audit_log(
    card_id: Optional[str] = None,
    correlation_id: Optional[str] = None,
) -> Dict[str, Any]:
    entries: List[Dict[str, Any]] = _service.get_audit_log(
        card_id=card_id,
        correlation_id=correlation_id,
    )
    return {"entries": entries, "count": len(entries)}
