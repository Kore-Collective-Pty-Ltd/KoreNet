"""Tests for read-only virtual card readiness & compliance verification."""
from __future__ import annotations

<<<<<<< HEAD
import json
from pathlib import Path

=======
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
import pytest

from korenet_infrastructure.services.virtual_card_readiness_verification import (
    ACCEPTANCE_DISCLAIMER,
    AllowedUseFlags,
    ComplianceAttestations,
    EmployeeHashBinding,
    LicensedProviderVirtualCardRecord,
    ReadinessVerificationPolicy,
    VirtualCardReadinessVerificationError,
    VirtualCardReadinessVerificationService,
    _STANDARD_DISCLAIMERS,
)


def _valid_record(**overrides) -> LicensedProviderVirtualCardRecord:
    base = dict(
        card_id="issuer-card-abc123",
        issuer_name="Licensed Issuer Co",
        program_id="prog-payroll-001",
        card_status="activated",
        compliance_attestations=ComplianceAttestations(
            kyc_completed=True,
            aml_checks_passed=True,
            sanctions_screening_passed=True,
        ),
        cardholder_profile_hash="sha256-profile-employee",
        billing_address_hash="sha256-address-employee",
        allowed_use_flags=AllowedUseFlags(
            ecommerce_enabled=True,
            international_enabled=True,
        ),
        issuer_signature="issuer-hmac-sig-xyz",
        issuer_ready_for_use=True,
        provider_acceptance_notes="Subject to network rules.",
        provider_limits_metadata={"dailySpendLimit": "5000", "currency": "ZAR"},
    )
    base.update(overrides)
    return LicensedProviderVirtualCardRecord(**base)


def _employee_binding() -> EmployeeHashBinding:
    return EmployeeHashBinding(
        employee_profile_hash="sha256-profile-employee",
        employee_address_hash="sha256-address-employee",
    )


class TestVirtualCardReadinessVerification:
    def test_full_pass_produces_ready_report(self):
        svc = VirtualCardReadinessVerificationService()
        report = svc.verify(
            _valid_record(),
            _employee_binding(),
            correlation_id="corr-pass-001",
        )
        assert report.overall_ready is True
        assert report.activation_verified is True
        assert report.compliance_attested is True
        assert report.configuration_verified is True
        assert report.usage_flags_verified is True
        assert report.failure_reasons == []
        assert ACCEPTANCE_DISCLAIMER in report.disclaimers
        assert report.correlation_id == "corr-pass-001"
        assert report.issuer_signature == "issuer-hmac-sig-xyz"

        payload = report.to_dict()["readinessReport"]
        assert payload["cardId"] == "issuer-card-abc123"
        assert payload["overallReady"] is True

    def test_fail_closed_missing_compliance_attestations(self):
        svc = VirtualCardReadinessVerificationService()
        record = _valid_record(
            compliance_attestations=ComplianceAttestations(
                kyc_completed=False,
                aml_checks_passed=True,
                sanctions_screening_passed=True,
            ),
        )
        with pytest.raises(VirtualCardReadinessVerificationError) as exc_info:
            svc.verify(record, _employee_binding(), correlation_id="corr-kyc-fail")
        assert "KYC" in exc_info.value.failure_reasons[0]
        audit = svc.get_audit_log(correlation_id="corr-kyc-fail")
        assert any(e["eventType"] == "compliance_attestation_failed" for e in audit)

    def test_fail_closed_missing_issuer_signature_on_input(self):
        svc = VirtualCardReadinessVerificationService()
        record = _valid_record(issuer_signature="")
        with pytest.raises(VirtualCardReadinessVerificationError):
            svc.verify(record, _employee_binding())

    def test_activation_not_verified_when_status_not_activated(self):
        svc = VirtualCardReadinessVerificationService()
        report = svc.verify(
            _valid_record(card_status="issued"),
            _employee_binding(),
        )
        assert report.activation_verified is False
        assert report.overall_ready is False
        assert any("activated" in r for r in report.failure_reasons)

    def test_configuration_hash_mismatch(self):
        svc = VirtualCardReadinessVerificationService()
        report = svc.verify(
            _valid_record(cardholder_profile_hash="wrong-hash"),
            _employee_binding(),
        )
        assert report.configuration_verified is False
        assert report.overall_ready is False

    def test_usage_flags_policy_require_international(self):
        svc = VirtualCardReadinessVerificationService()
        report = svc.verify(
            _valid_record(
                allowed_use_flags=AllowedUseFlags(
                    ecommerce_enabled=True,
                    international_enabled=False,
                )
            ),
            _employee_binding(),
            policy=ReadinessVerificationPolicy(
                require_ecommerce=True,
                require_international=True,
            ),
        )
        assert report.usage_flags_verified is False

    def test_immutable_audit_log_persisted(self):
        svc = VirtualCardReadinessVerificationService()
        svc.verify(_valid_record(), _employee_binding(), correlation_id="corr-audit")
        entries = svc.get_audit_log(card_id="issuer-card-abc123")
        assert any(e["eventType"] == "readiness_report_persisted" for e in entries)
        ids = {e["entryId"] for e in entries}
        assert len(ids) == len(entries)

    def test_standard_disclaimers_include_acceptance_notice(self):
        assert ACCEPTANCE_DISCLAIMER in _STANDARD_DISCLAIMERS
        report = VirtualCardReadinessVerificationService().verify(
            _valid_record(), _employee_binding()
        )
        for d in _STANDARD_DISCLAIMERS:
            assert d in report.disclaimers

    def test_from_mapping_accepts_camel_case(self):
        record = LicensedProviderVirtualCardRecord.from_mapping(
            {
                "cardId": "c1",
                "issuerName": "Issuer",
                "programId": "p1",
                "cardStatus": "activated",
                "complianceAttestations": {
                    "kycCompleted": True,
                    "amlChecksPassed": True,
                    "sanctionsScreeningPassed": True,
                },
                "cardholderProfileHash": "h1",
                "billingAddressHash": "h2",
                "allowedUseFlags": {"ecommerceEnabled": True},
                "issuerSignature": "sig",
                "issuerReadyForUse": True,
            }
        )
        assert record.card_id == "c1"
        assert record.compliance_attestations.kyc_completed is True
        assert record.allowed_use_flags.ecommerce_enabled is True

    def test_service_has_no_issuance_or_funding_methods(self):
        forbidden = (
            "issue",
            "fund",
            "load",
            "transfer",
            "provision",
            "biometric",
            "government_id",
        )
        for name in dir(VirtualCardReadinessVerificationService):
            if name.startswith("_"):
                continue
            lower = name.lower()
            for token in forbidden:
                assert token not in lower, f"unexpected method {name}"
<<<<<<< HEAD

    def test_emp001_attestation_payload_passes_readiness(self):
        """EMP-001 virtual card must pass after FIRNZAJJ sovereign signoff backfill."""
        repo_root = Path(__file__).resolve().parents[1]
        payload_path = (
            repo_root
            / "artifacts"
            / "virtual_card_readiness"
            / "2026-05"
            / "emergency_payroll_virtual_cards_attestation_payload.json"
        )
        payload = json.loads(payload_path.read_text(encoding="utf-8"))
        entry = next(
            c for c in payload["cards"] if c.get("employeeId") == "EMP-001"
        )
        record = LicensedProviderVirtualCardRecord.from_mapping(
            entry["cardRecord"]
        )
        employee = EmployeeHashBinding.from_mapping(entry["employeeBinding"])
        report = VirtualCardReadinessVerificationService().verify(
            record,
            employee,
            correlation_id="corr-emp-001-readiness",
        )
        assert report.overall_ready is True
        assert report.card_id == "PROV-VIRT-EMP-001"
        assert report.issuer_signature == "SOV-SIGNOFF-STACK-FIRNZAJJ-20260525"
=======
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
