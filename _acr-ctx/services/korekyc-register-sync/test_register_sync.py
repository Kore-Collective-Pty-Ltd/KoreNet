"""Mapping tests for the shared KoreKYC -> KoreBank register module."""
from __future__ import annotations

import register_sync as sync


def approved_payload(**overrides):
    payload = {
        "caseId": "11111111-2222-3333-4444-555555555555",
        "status": "approved",
        "revision": 4,
        "ownerId": "aaaa-bbbb",
        "ownerUpn": "employee.one@korenet.cloud",
        "documentType": "identity_card",
        "evidenceKinds": ["identity_front", "address", "selfie"],
        "biometric": {"status": "not_verified", "provider": None},
        "decision": {"outcome": "approved", "reviewedAt": "2026-09-25T12:00:00.000Z",
                     "scope": "documentary_review_only"},
        "updatedAt": "2026-09-25T12:00:00.000Z",
    }
    payload.update(overrides)
    return payload


def test_approved_decision_maps_to_full_register_record():
    fields = sync.normalize_decision(approved_payload())
    record = sync.register_record(fields, "employee.one@korenet.cloud", {})
    assert record["state"] == "APPROVED"
    assert record["identityDocuments"][0]["verificationResult"] == "PASS"
    assert record["identityDocuments"][0]["type"] == "national_identity_card"
    assert record["residentialAddresses"][0]["verificationResult"] == "PASS"
    assert record["kycVerificationId"] == "korekyc:11111111-2222-3333-4444-555555555555"
    assert record["verificationProvider"] == "korekyc-documentary-review"
    assert record["verifiedAtUtc"] == "2026-09-25T12:00:00.000Z"
    results = {c["name"]: c["result"] for c in record["additionalChecks"]}
    assert results["korekyc_documentary_review"] == "PASS"


def test_approval_without_address_evidence_does_not_pass_address():
    fields = sync.normalize_decision(
        approved_payload(evidenceKinds=["identity_front", "selfie"]))
    record = sync.register_record(fields, "employee.one@korenet.cloud", {})
    assert record["residentialAddresses"][0]["verificationResult"] == "PENDING"


def test_rejected_and_withdrawn_map_to_gate_states():
    for status, expected in [("rejected", "REJECTED"), ("withdrawn", "PENDING"),
                             ("changes_requested", "REVIEW_REQUIRED")]:
        fields = sync.normalize_decision(approved_payload(status=status))
        record = sync.register_record(fields, "employee.one@korenet.cloud", {})
        assert record["state"] == expected
        assert record["verifiedAtUtc"] is None


def test_biometric_verified_switches_provider_and_check():
    fields = sync.normalize_decision(approved_payload(
        biometric={"status": "verified", "provider": "fixture-vendor"}))
    record = sync.register_record(fields, "employee.one@korenet.cloud", {})
    assert record["verificationProvider"] == "korekyc-biometric:fixture-vendor"
    results = {c["name"]: c["result"] for c in record["additionalChecks"]}
    assert results["korekyc_biometric_verification"] == "PASS"


def test_merge_preserves_existing_checks_and_identifier():
    existing = {"employeeIdentifier": "EMP-1", "additionalChecks": [
        {"name": "sanctions_screening", "required": True, "result": "PASS"}]}
    fields = sync.normalize_decision(approved_payload())
    record = sync.register_record(fields, "employee.one@korenet.cloud", existing)
    assert record["employeeIdentifier"] == "EMP-1"
    names = [c["name"] for c in record["additionalChecks"]]
    assert "sanctions_screening" in names and "korekyc_documentary_review" in names


def test_migrate_register_normalises_legacy_records():
    register = {"employees": {
        "a@korenet.cloud": {"state": "PENDING",
                            "additionalChecks": {"sanctions": "PASS"}},
        "b@korenet.cloud": {"state": "PENDING", "additionalChecks": [
            {"name": "x", "required": True, "result": "PASS"}]},
    }}
    changed = sync.migrate_register(register)
    a = register["employees"]["a@korenet.cloud"]
    assert isinstance(a["additionalChecks"], list)
    assert a["additionalChecks"][0]["name"] == "sanctions"
    assert a["identityDocuments"] == [] and a["residentialAddresses"] == []
    assert "korekycReview" in a
    assert changed == 2  # both records gain the v1.1 keys
    assert sync.migrate_register(register) == 0  # idempotent
