"""
Virtual Card Readiness & Compliance Verification (read-only).

Confirms licensed third-party issued virtual cards are operationally ready and
compliance-attested. Does NOT issue cards, move funds, collect biometrics/IDs,
or guarantee merchant acceptance.
"""
from __future__ import annotations

import hashlib
import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

ACCEPTANCE_DISCLAIMER = (
    "Acceptance depends on merchant, network, and issuer rules."
)
NO_MERCHANT_GUARANTEE = (
    "KoreNet does not guarantee merchant acceptance for any virtual card."
)
ATTESTATION_ONLY_DISCLAIMER = (
    "Compliance checks rely solely on issuer-signed attestations; "
    "underlying KYC documents and biometrics are not collected or stored."
)
READ_ONLY_DISCLAIMER = (
    "This workflow is read-only: no card issuance, funding, or remediation."
)

_STANDARD_DISCLAIMERS = (
    ACCEPTANCE_DISCLAIMER,
    NO_MERCHANT_GUARANTEE,
    ATTESTATION_ONLY_DISCLAIMER,
    READ_ONLY_DISCLAIMER,
)


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class AllowedUseFlags:
    ecommerce_enabled: bool = False
    international_enabled: bool = False

    @classmethod
    def from_mapping(cls, data: Optional[Dict[str, Any]]) -> "AllowedUseFlags":
        if not data:
            return cls()
        return cls(
            ecommerce_enabled=bool(
                data.get("ecommerceEnabled", data.get("ecommerce_enabled", False))
            ),
            international_enabled=bool(
                data.get(
                    "internationalEnabled",
                    data.get("international_enabled", False),
                )
            ),
        )


@dataclass(frozen=True)
class ComplianceAttestations:
    kyc_completed: bool = False
    aml_checks_passed: bool = False
    sanctions_screening_passed: bool = False

    @classmethod
    def from_mapping(cls, data: Optional[Dict[str, Any]]) -> "ComplianceAttestations":
        if not data:
            return cls()
        return cls(
            kyc_completed=bool(
                data.get("kycCompleted", data.get("kyc_completed", False))
            ),
            aml_checks_passed=bool(
                data.get("amlChecksPassed", data.get("aml_checks_passed", False))
            ),
            sanctions_screening_passed=bool(
                data.get(
                    "sanctionsScreeningPassed",
                    data.get("sanctions_screening_passed", False),
                )
            ),
        )


@dataclass(frozen=True)
class LicensedProviderVirtualCardRecord:
    """Provider-supplied virtual card snapshot (attestation/status APIs only)."""

    card_id: str
    issuer_name: str
    program_id: str
    card_status: str
    compliance_attestations: ComplianceAttestations
    cardholder_profile_hash: str
    billing_address_hash: str
    allowed_use_flags: AllowedUseFlags
    issuer_signature: str
    issuer_ready_for_use: bool = False
    provider_acceptance_notes: str = ""
    provider_limits_metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_mapping(cls, data: Dict[str, Any]) -> "LicensedProviderVirtualCardRecord":
        return cls(
            card_id=str(data.get("cardId", data.get("card_id", ""))).strip(),
            issuer_name=str(data.get("issuerName", data.get("issuer_name", ""))).strip(),
            program_id=str(data.get("programId", data.get("program_id", ""))).strip(),
            card_status=str(data.get("cardStatus", data.get("card_status", ""))).strip(),
            compliance_attestations=ComplianceAttestations.from_mapping(
                data.get("complianceAttestations", data.get("compliance_attestations"))
            ),
            cardholder_profile_hash=str(
                data.get(
                    "cardholderProfileHash",
                    data.get("cardholder_profile_hash", ""),
                )
            ).strip(),
            billing_address_hash=str(
                data.get("billingAddressHash", data.get("billing_address_hash", ""))
            ).strip(),
            allowed_use_flags=AllowedUseFlags.from_mapping(
                data.get("allowedUseFlags", data.get("allowed_use_flags"))
            ),
            issuer_signature=str(
                data.get("issuerSignature", data.get("issuer_signature", ""))
            ).strip(),
            issuer_ready_for_use=bool(
                data.get(
                    "issuerReadyForUse",
                    data.get("issuer_ready_for_use", False),
                )
            ),
            provider_acceptance_notes=str(
                data.get(
                    "providerAcceptanceNotes",
                    data.get("provider_acceptance_notes", ""),
                )
            ).strip(),
            provider_limits_metadata=dict(
                data.get(
                    "providerLimitsMetadata",
                    data.get("provider_limits_metadata", {}),
                )
                or {}
            ),
        )


@dataclass(frozen=True)
class EmployeeHashBinding:
    """Non-reversible employee hashes for configuration consistency checks."""

    employee_profile_hash: str
    employee_address_hash: str

    @classmethod
    def from_mapping(cls, data: Dict[str, Any]) -> "EmployeeHashBinding":
        return cls(
            employee_profile_hash=str(
                data.get(
                    "employeeProfileHash",
                    data.get("employee_profile_hash", ""),
                )
            ).strip(),
            employee_address_hash=str(
                data.get(
                    "employeeAddressHash",
                    data.get("employee_address_hash", ""),
                )
            ).strip(),
        )


@dataclass(frozen=True)
class ReadinessVerificationPolicy:
    require_ecommerce: bool = True
    require_international: bool = False

    @classmethod
    def from_mapping(
        cls, data: Optional[Dict[str, Any]] = None
    ) -> "ReadinessVerificationPolicy":
        if not data:
            return cls()
        return cls(
            require_ecommerce=bool(
                data.get("requireEcommerce", data.get("require_ecommerce", True))
            ),
            require_international=bool(
                data.get(
                    "requireInternational",
                    data.get("require_international", False),
                )
            ),
        )


@dataclass
class VirtualCardReadinessReport:
    card_id: str
    issuer_name: str
    activation_verified: bool
    compliance_attested: bool
    configuration_verified: bool
    usage_flags_verified: bool
    disclaimers: List[str]
    timestamp: str
    issuer_signature: str
    program_id: str = ""
    verification_id: str = field(
        default_factory=lambda: f"VCRV-{uuid.uuid4().hex[:12].upper()}"
    )
    overall_ready: bool = False
    failure_reasons: List[str] = field(default_factory=list)
    provider_limits_metadata: Dict[str, Any] = field(default_factory=dict)
    provider_acceptance_notes: str = ""
    correlation_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "readinessReport": {
                "verificationId": self.verification_id,
                "cardId": self.card_id,
                "issuerName": self.issuer_name,
                "programId": self.program_id,
                "activationVerified": self.activation_verified,
                "complianceAttested": self.compliance_attested,
                "configurationVerified": self.configuration_verified,
                "usageFlagsVerified": self.usage_flags_verified,
                "overallReady": self.overall_ready,
                "disclaimers": list(self.disclaimers),
                "timestamp": self.timestamp,
                "issuerSignature": self.issuer_signature,
                "failureReasons": list(self.failure_reasons),
                "providerLimitsMetadata": dict(self.provider_limits_metadata),
                "providerAcceptanceNotes": self.provider_acceptance_notes,
                "correlationId": self.correlation_id,
            }
        }


@dataclass(frozen=True)
class ImmutableAuditEntry:
    entry_id: str
    event_type: str
    card_id: str
    correlation_id: str
    payload_hash: str
    timestamp: str
    details: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entryId": self.entry_id,
            "eventType": self.event_type,
            "cardId": self.card_id,
            "correlationId": self.correlation_id,
            "payloadHash": self.payload_hash,
            "timestamp": self.timestamp,
            "details": self.details,
        }


class VirtualCardReadinessVerificationError(Exception):
    """Fail-closed verification error (no remediation)."""

    def __init__(
        self,
        message: str,
        *,
        correlation_id: str,
        failure_reasons: Optional[List[str]] = None,
    ) -> None:
        super().__init__(message)
        self.correlation_id = correlation_id
        self.failure_reasons = failure_reasons or [message]


def _payload_hash(payload: Dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _log_failure(
    correlation_id: str,
    card_id: str,
    reasons: List[str],
    check: str,
) -> None:
    logger.warning(
        json.dumps(
            {
                "event": "virtual_card_readiness_verification_failed",
                "correlationId": correlation_id,
                "cardId": card_id,
                "check": check,
                "failureReasons": reasons,
                "timestamp": _utcnow_iso(),
            }
        )
    )


class VirtualCardReadinessVerificationService:
    """
    Read-only verification of licensed issuer virtual cards.

    No issuance, funding, PII/biometric processing, or merchant acceptance guarantees.
    """

    def __init__(self) -> None:
        self._reports: Dict[str, VirtualCardReadinessReport] = {}
        self._reports_by_card: Dict[str, List[str]] = {}
        self._audit_log: List[ImmutableAuditEntry] = []

    def _append_audit(
        self,
        *,
        event_type: str,
        card_id: str,
        correlation_id: str,
        details: Dict[str, Any],
    ) -> ImmutableAuditEntry:
        payload = {
            "eventType": event_type,
            "cardId": card_id,
            "correlationId": correlation_id,
            "details": details,
        }
        entry = ImmutableAuditEntry(
            entry_id=f"VCRV-AUD-{uuid.uuid4().hex[:12].upper()}",
            event_type=event_type,
            card_id=card_id,
            correlation_id=correlation_id,
            payload_hash=_payload_hash(payload),
            timestamp=_utcnow_iso(),
            details=details,
        )
        self._audit_log.append(entry)
        return entry

    @staticmethod
    def _validate_required_inputs(
        record: LicensedProviderVirtualCardRecord,
        employee: EmployeeHashBinding,
        correlation_id: str,
    ) -> List[str]:
        reasons: List[str] = []
        if not record.card_id:
            reasons.append("cardId is required")
        if not record.issuer_name:
            reasons.append("issuerName is required")
        if not record.program_id:
            reasons.append("programId is required")
        if not record.issuer_signature:
            reasons.append("issuerSignature is required (fail-closed)")
        if not employee.employee_profile_hash:
            reasons.append("employeeProfileHash is required for hash comparison")
        if not employee.employee_address_hash:
            reasons.append("employeeAddressHash is required for hash comparison")
        if not record.cardholder_profile_hash:
            reasons.append("cardholderProfileHash is required from issuer")
        if not record.billing_address_hash:
            reasons.append("billingAddressHash is required from issuer")
        if reasons:
            _log_failure(correlation_id, record.card_id or "unknown", reasons, "input")
        return reasons

    @staticmethod
    def _verify_activation(
        record: LicensedProviderVirtualCardRecord,
    ) -> tuple[bool, List[str]]:
        reasons: List[str] = []
        status = record.card_status.lower()
        if status != "activated":
            reasons.append(
                f"cardStatus must be 'activated' (received: {record.card_status!r})"
            )
        if not record.issuer_ready_for_use:
            reasons.append("issuer ready-for-use status not reported")
        return (len(reasons) == 0, reasons)

    @staticmethod
    def _verify_compliance_attestations(
        record: LicensedProviderVirtualCardRecord,
    ) -> tuple[bool, List[str]]:
        att = record.compliance_attestations
        reasons: List[str] = []
        if not att.kyc_completed:
            reasons.append("KYC completion attestation missing or false")
        if not att.aml_checks_passed:
            reasons.append("AML screening attestation missing or false")
        if not att.sanctions_screening_passed:
            reasons.append("Sanctions screening attestation missing or false")
        if not record.issuer_signature:
            reasons.append("issuer-signed attestations require issuerSignature")
        return (len(reasons) == 0, reasons)

    @staticmethod
    def _verify_configuration(
        record: LicensedProviderVirtualCardRecord,
        employee: EmployeeHashBinding,
    ) -> tuple[bool, List[str]]:
        reasons: List[str] = []
        if record.cardholder_profile_hash != employee.employee_profile_hash:
            reasons.append("cardholderProfileHash does not match employeeProfileHash")
        if record.billing_address_hash != employee.employee_address_hash:
            reasons.append("billingAddressHash does not match employeeAddressHash")
        return (len(reasons) == 0, reasons)

    @staticmethod
    def _verify_usage_flags(
        record: LicensedProviderVirtualCardRecord,
        policy: ReadinessVerificationPolicy,
    ) -> tuple[bool, List[str]]:
        reasons: List[str] = []
        flags = record.allowed_use_flags
        if policy.require_ecommerce and not flags.ecommerce_enabled:
            reasons.append("ecommerceEnabled must be true per policy")
        if policy.require_international and not flags.international_enabled:
            reasons.append("internationalEnabled must be true per policy")
        return (len(reasons) == 0, reasons)

    @staticmethod
    def _build_disclaimers(
        record: LicensedProviderVirtualCardRecord,
    ) -> List[str]:
        disclaimers = list(_STANDARD_DISCLAIMERS)
        if record.provider_acceptance_notes:
            disclaimers.append(f"Issuer notes: {record.provider_acceptance_notes}")
        return disclaimers

    def verify(
        self,
        card_record: LicensedProviderVirtualCardRecord,
        employee_binding: EmployeeHashBinding,
        *,
        policy: Optional[ReadinessVerificationPolicy] = None,
        correlation_id: Optional[str] = None,
    ) -> VirtualCardReadinessReport:
        """
        Run all readiness checks and persist an immutable audit record.

        Raises VirtualCardReadinessVerificationError on fail-closed input/attestation gaps.
        """
        policy = policy or ReadinessVerificationPolicy()
        correlation_id = (correlation_id or f"VCRV-{uuid.uuid4().hex[:16]}").strip()

        input_failures = self._validate_required_inputs(
            card_record, employee_binding, correlation_id
        )
        if input_failures:
            self._append_audit(
                event_type="verification_rejected",
                card_id=card_record.card_id or "unknown",
                correlation_id=correlation_id,
                details={"failureReasons": input_failures},
            )
            raise VirtualCardReadinessVerificationError(
                "Virtual card readiness verification failed (fail-closed)",
                correlation_id=correlation_id,
                failure_reasons=input_failures,
            )

        activation_ok, activation_reasons = self._verify_activation(card_record)
        compliance_ok, compliance_reasons = self._verify_compliance_attestations(
            card_record
        )
        config_ok, config_reasons = self._verify_configuration(
            card_record, employee_binding
        )
        usage_ok, usage_reasons = self._verify_usage_flags(card_record, policy)

        all_reasons = (
            activation_reasons
            + compliance_reasons
            + config_reasons
            + usage_reasons
        )
        if all_reasons:
            _log_failure(
                correlation_id,
                card_record.card_id,
                all_reasons,
                "verification_checks",
            )

        if not compliance_ok:
            self._append_audit(
                event_type="compliance_attestation_failed",
                card_id=card_record.card_id,
                correlation_id=correlation_id,
                details={"failureReasons": compliance_reasons},
            )
            raise VirtualCardReadinessVerificationError(
                "Missing or incomplete issuer compliance attestations (fail-closed)",
                correlation_id=correlation_id,
                failure_reasons=compliance_reasons,
            )

        overall_ready = (
            activation_ok and compliance_ok and config_ok and usage_ok
        )
        report = VirtualCardReadinessReport(
            card_id=card_record.card_id,
            issuer_name=card_record.issuer_name,
            program_id=card_record.program_id,
            activation_verified=activation_ok,
            compliance_attested=compliance_ok,
            configuration_verified=config_ok,
            usage_flags_verified=usage_ok,
            disclaimers=self._build_disclaimers(card_record),
            timestamp=_utcnow_iso(),
            issuer_signature=card_record.issuer_signature,
            overall_ready=overall_ready,
            failure_reasons=all_reasons,
            provider_limits_metadata=dict(card_record.provider_limits_metadata),
            provider_acceptance_notes=card_record.provider_acceptance_notes,
            correlation_id=correlation_id,
        )

        self._reports[report.verification_id] = report
        self._reports_by_card.setdefault(card_record.card_id, []).append(
            report.verification_id
        )

        self._append_audit(
            event_type="readiness_report_persisted",
            card_id=card_record.card_id,
            correlation_id=correlation_id,
            details={
                "verificationId": report.verification_id,
                "overallReady": overall_ready,
                "failureReasons": all_reasons,
                "report": report.to_dict()["readinessReport"],
            },
        )

        logger.info(
            json.dumps(
                {
                    "event": "virtual_card_readiness_verification_complete",
                    "correlationId": correlation_id,
                    "cardId": card_record.card_id,
                    "verificationId": report.verification_id,
                    "overallReady": overall_ready,
                    "timestamp": report.timestamp,
                }
            )
        )
        return report

    def get_report(self, verification_id: str) -> Optional[VirtualCardReadinessReport]:
        return self._reports.get(verification_id)

    def list_reports_for_card(self, card_id: str) -> List[VirtualCardReadinessReport]:
        ids = self._reports_by_card.get(card_id, [])
        return [self._reports[i] for i in ids if i in self._reports]

    def get_audit_log(
        self,
        *,
        card_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        entries = self._audit_log
        if card_id:
            entries = [e for e in entries if e.card_id == card_id]
        if correlation_id:
            entries = [e for e in entries if e.correlation_id == correlation_id]
        return [e.to_dict() for e in entries]
