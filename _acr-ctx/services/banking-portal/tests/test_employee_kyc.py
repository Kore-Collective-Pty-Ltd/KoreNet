from __future__ import annotations

import importlib
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest

SERVICE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

from employee_kyc import (
    GATED_ENDPOINT_FUNCTIONS,
    KYC_STATES,
    NON_SPENDING_FUNCTIONS,
    REASON_CODES,
    SPENDING_FUNCTIONS,
    enforcement_enabled,
    evaluate_kyc,
    kyc_posture,
    kyc_register_record,
    spending_function_for,
)

EMPLOYEE = "bryan@korenet.cloud"


def _approved_record(**overrides) -> dict:
    record = {
        "employeeEmail": EMPLOYEE,
        "state": "APPROVED",
        "kycVerificationId": "KYC-1",
        "employeeIdentifier": "EMP-1",
        "verificationProvider": "kore-id-verify",
        "verificationReceipt": "RCPT-1",
        "correlationId": "corr-1",
        "verifiedAtUtc": "2026-01-01T00:00:00Z",
        "identityDocuments": [
            {"type": "passport", "verificationResult": "PASS"},
        ],
        "residentialAddress": {
            "verificationResult": "PASS",
            "evidenceType": "utility_bill",
        },
    }
    record.update(overrides)
    return record


def test_approved_record_with_minimum_evidence_allows_spending() -> None:
    decision = evaluate_kyc(_approved_record(), employee_email=EMPLOYEE)

    assert decision["state"] == "APPROVED"
    assert decision["spendingAllowed"] is True
    assert decision["reasonCode"] is None
    assert decision["blockers"] == []
    assert decision["minimumRequirement"]["governmentIssuedIdentification"]["satisfied"] is True
    assert decision["minimumRequirement"]["residentialAddress"]["satisfied"] is True
    assert decision["evidence"]["kycVerificationId"] == "KYC-1"


@pytest.mark.parametrize("state,reason", [
    ("PENDING", "KYC_PENDING"),
    ("REJECTED", "KYC_REJECTED"),
    ("EXPIRED", "KYC_EXPIRED"),
    ("REVIEW_REQUIRED", "KYC_REVIEW_REQUIRED"),
])
def test_undecided_or_failed_states_block_spending(state, reason) -> None:
    decision = evaluate_kyc(_approved_record(state=state), employee_email=EMPLOYEE)

    assert decision["state"] == state
    assert decision["spendingAllowed"] is False
    assert decision["reasonCode"] == reason
    assert f"KYC_STATE_{state}" in decision["blockers"]


@pytest.mark.parametrize("record", [None, "approved", [], 42])
def test_unusable_records_fail_closed(record) -> None:
    decision = evaluate_kyc(record, employee_email=EMPLOYEE)

    assert decision["state"] == "UNKNOWN"
    assert decision["spendingAllowed"] is False
    assert decision["reasonCode"] == "KYC_REVIEW_REQUIRED"
    assert "KYC_RECORD_UNAVAILABLE" in decision["blockers"]


@pytest.mark.parametrize("state", ["approved", "", "VERIFIED", None, 7])
def test_unrecognised_states_block_spending(state) -> None:
    decision = evaluate_kyc(_approved_record(state=state), employee_email=EMPLOYEE)

    assert decision["spendingAllowed"] is False
    assert decision["reasonCode"] == "KYC_REVIEW_REQUIRED"
    assert "KYC_STATE_INVALID" in decision["blockers"]


def test_approval_cannot_be_claimed_for_another_employee() -> None:
    decision = evaluate_kyc(_approved_record(), employee_email="someone@korenet.cloud")

    assert decision["spendingAllowed"] is False
    assert decision["reasonCode"] == "KYC_REVIEW_REQUIRED"
    assert "KYC_RECORD_IDENTITY_MISMATCH" in decision["blockers"]


@pytest.mark.parametrize("documents", [
    [],
    [{"type": "passport"}],
    [{"type": "passport", "verificationResult": "FAIL"}],
    [{"type": "passport", "verificationResult": "PENDING"}],
    [{"type": "birth_certificate", "verificationResult": "PASS"}],
    [{"type": "library_card", "verificationResult": "PASS"}],
])
def test_without_one_verified_government_id_spending_is_blocked(documents) -> None:
    decision = evaluate_kyc(
        _approved_record(identityDocuments=documents), employee_email=EMPLOYEE
    )

    assert decision["spendingAllowed"] is False
    assert decision["reasonCode"] in {
        "IDENTITY_DOCUMENT_MISSING",
        "IDENTITY_DOCUMENT_VERIFICATION_FAILED",
    }
    assert decision["minimumRequirement"]["governmentIssuedIdentification"]["satisfied"] is False


@pytest.mark.parametrize("doc_type", [
    "passport",
    "drivers_license",
    "provincial_or_state_identity_card",
    "national_identity_card",
    "other_provider_approved_government_identification",
])
def test_each_accepted_government_document_satisfies_the_minimum(doc_type) -> None:
    decision = evaluate_kyc(
        _approved_record(identityDocuments=[{"type": doc_type, "verificationResult": "PASS"}]),
        employee_email=EMPLOYEE,
    )

    assert decision["minimumRequirement"]["governmentIssuedIdentification"]["satisfied"] is True
    assert decision["spendingAllowed"] is True


@pytest.mark.parametrize("address", [
    None,
    {},
    {"verificationResult": "FAIL"},
    {"verificationResult": "PENDING"},
])
def test_unverified_residential_address_blocks_spending(address) -> None:
    record = _approved_record()
    record.pop("residentialAddress")
    record["residentialAddresses"] = [
        {"type": "home_or_primary_residential_address", **(address or {})}
    ] if address is not None else []

    decision = evaluate_kyc(record, employee_email=EMPLOYEE)

    assert decision["spendingAllowed"] is False
    assert decision["reasonCode"] in {
        "RESIDENTIAL_ADDRESS_MISSING",
        "RESIDENTIAL_ADDRESS_VERIFICATION_FAILED",
    }
    assert decision["minimumRequirement"]["residentialAddress"]["satisfied"] is False


def test_non_residential_address_does_not_satisfy_the_minimum() -> None:
    decision = evaluate_kyc(
        _approved_record(
            residentialAddress=None,
            residentialAddresses=[
                {"type": "business", "verificationResult": "PASS"},
                {"type": "po_box", "verificationResult": "PASS"},
            ],
        ),
        employee_email=EMPLOYEE,
    )

    assert decision["spendingAllowed"] is False
    assert decision["reasonCode"] == "RESIDENTIAL_ADDRESS_MISSING"


def test_required_additional_checks_gate_spending_without_bypassing_the_floor() -> None:
    record = _approved_record(
        additionalChecks=[
            {"name": "sanctions_screening", "required": True, "result": "PENDING"},
            {"name": "optional_score", "required": False, "result": "FAIL"},
        ]
    )

    decision = evaluate_kyc(record, employee_email=EMPLOYEE)

    assert decision["spendingAllowed"] is False
    assert decision["reasonCode"] == "KYC_REVIEW_REQUIRED"
    assert "ADDITIONAL_CHECK_NOT_PASSED:sanctions_screening" in decision["blockers"]
    assert all("optional_score" not in blocker for blocker in decision["blockers"])


@pytest.mark.parametrize("field", [
    "kycVerificationId", "employeeIdentifier", "verificationProvider",
    "verificationReceipt", "correlationId",
])
def test_incomplete_decision_receipt_blocks_even_an_approved_state(field) -> None:
    record = _approved_record()
    record[field] = "  "

    decision = evaluate_kyc(record, employee_email=EMPLOYEE)

    assert decision["spendingAllowed"] is False
    assert f"KYC_EVIDENCE_INCOMPLETE:{field}" in decision["blockers"]


@pytest.mark.parametrize("timestamp", [
    (datetime.now(timezone.utc) + timedelta(days=1)).isoformat().replace("+00:00", "Z"),
    "2026-01-01T00:00:00",
    "not-a-timestamp",
    None,
])
def test_unverifiable_decision_time_blocks_spending(timestamp) -> None:
    decision = evaluate_kyc(
        _approved_record(verifiedAtUtc=timestamp), employee_email=EMPLOYEE
    )

    assert decision["spendingAllowed"] is False
    assert "KYC_EVIDENCE_INCOMPLETE:verifiedAtUtc" in decision["blockers"]


def test_reason_codes_match_the_handoff_contract() -> None:
    assert REASON_CODES == {
        "KYC_PENDING", "KYC_REJECTED", "KYC_EXPIRED", "KYC_REVIEW_REQUIRED",
        "IDENTITY_DOCUMENT_MISSING", "RESIDENTIAL_ADDRESS_MISSING",
        "IDENTITY_DOCUMENT_VERIFICATION_FAILED",
        "RESIDENTIAL_ADDRESS_VERIFICATION_FAILED",
    }
    assert KYC_STATES == {"PENDING", "APPROVED", "REJECTED", "EXPIRED", "REVIEW_REQUIRED"}


def test_spending_function_inventory_matches_the_handoff() -> None:
    assert set(SPENDING_FUNCTIONS) == {
        "card_usage", "merchant_payment", "cash_withdrawal", "wallet_funding",
        "wallet_transfer", "bank_transfer", "wire_transfer", "SWIFT",
        "Interac_e_Transfer", "Wise", "foreign_exchange", "beneficiary_payment",
        "scheduled_payment", "recurring_payment", "external_payment_rail_access",
    }
    assert set(NON_SPENDING_FUNCTIONS) == {
        "secure_sign_in", "profile_completion", "KYC_document_submission",
        "KYC_status_view", "support_contact", "mandatory_disclosure_view",
    }


def test_only_money_moving_endpoints_are_kyc_gated() -> None:
    assert spending_function_for("transfer_submit") == "bank_transfer"
    assert spending_function_for("api_fx_convert") == "foreign_exchange"
    assert spending_function_for("api_cards_wallet_provision") == "card_usage"
    for endpoint in (
        "api_v2_accounts", "api_v2_transactions", "api_v2_profile",
        "api_v1_kyc", "api_v1_kyc_status", "dashboard", "support_page", None,
    ):
        assert spending_function_for(endpoint) is None


@pytest.mark.parametrize("value,expected", [
    ("true", True), ("TRUE", True), (" true ", True),
    ("false", False), ("1", False), ("yes", False), ("", False),
])
def test_kyc_enforcement_requires_explicit_true(value, expected) -> None:
    assert enforcement_enabled({"KOREBANK_REQUIRE_PRESPEND_KYC": value}) is expected


def _write_register(tmp_path, entries: dict) -> str:
    path = tmp_path / "kyc-register.json"
    path.write_text(json.dumps({"employees": entries}), encoding="utf-8")
    return str(path)


def test_kyc_register_returns_the_employee_record(tmp_path) -> None:
    location = _write_register(tmp_path, {EMPLOYEE: _approved_record()})

    record = kyc_register_record(EMPLOYEE, {"KOREBANK_KYC_REGISTER": location})

    assert record is not None
    assert record["kycVerificationId"] == "KYC-1"


def test_kyc_register_never_returns_another_employees_record(tmp_path) -> None:
    location = _write_register(tmp_path, {"other@korenet.cloud": _approved_record()})

    assert kyc_register_record(EMPLOYEE, {"KOREBANK_KYC_REGISTER": location}) is None


@pytest.mark.parametrize("location", ["", "/nonexistent/kyc.json"])
def test_kyc_register_without_a_readable_source_yields_no_record(location, tmp_path) -> None:
    assert kyc_register_record(EMPLOYEE, {"KOREBANK_KYC_REGISTER": location}) is None
    malformed = tmp_path / "malformed.json"
    malformed.write_text("{not json", encoding="utf-8")
    assert kyc_register_record(EMPLOYEE, {"KOREBANK_KYC_REGISTER": str(malformed)}) is None


def test_kyc_posture_declares_minimum_and_fail_closed_gate() -> None:
    posture = kyc_posture({})

    assert posture["requiredBeforeSpending"] is True
    assert posture["enforcementEnabled"] is False
    assert posture["decisionSourceStatus"] == "NOT_WIRED"
    assert posture["providerCertification"] == "UNKNOWN"
    assert posture["minimumRequirement"]["governmentIssuedIdentification"]["minimumDocuments"] == 1
    assert posture["minimumRequirement"]["residentialAddress"]["verificationRequired"] is True


@pytest.fixture()
def gated_portal(monkeypatch, tmp_path):
    activation_register = tmp_path / "activation-register.json"
    activation_register.write_text(json.dumps({"employees": {EMPLOYEE: {
        "employeeEmail": EMPLOYEE,
        "status": "ACTIVATED",
        "koreId": "12072605/05540001-348b-0a1b-03e8-003d5003d6b9",
        "checks": {
            "identityVerification": "PASS",
            "employmentRelationship": "PASS",
            "payrollEnrollment": "PASS",
            "destinationOwnership": "PASS",
            "taxAndPayrollRecords": "PASS",
            "providerOnboarding": "PASS",
        },
        "employeeIdentifier": "EMP-1",
        "verificationSource": "operator-register",
        "approvedBy": "owner",
        "activationReceiptId": "ACT-1",
        "verifiedAtUtc": "2026-01-01T00:00:00Z",
    }}}), encoding="utf-8")
    values = {
        "KORENET_API_URL": "http://backend.test",
        "LICK_HMAC_KEY": "test-lick-key",
        "JWT_SECRET_KEY": "test-jwt-secret-key-with-sufficient-length",
        "KORENET_JWT_SECRET": "test-jwt-secret-key-with-sufficient-length",
        "BANKING_AUTHORIZED_EMAILS": EMPLOYEE,
        "BANKING_INTERNAL_TOKEN": "test-internal-token",
        "KOREBANK_CANONICAL_HOST": "localhost",
        "SERVICE_BUS_CONNECTION_STRING": "test-service-bus",
        "TEAMS_WEBHOOK_URL": "https://example.invalid/teams",
        "BANKING_MODULE_URL": "http://banking.test",
        "AUTH_SESSION_SECRET": "test-session-secret-with-sufficient-length",
        "AUTH_SESSION_COOKIE_SECURE": "false",
        "AUTH_ALLOW_ALL_M365_USERS": "true",
        "KOREBANK_REQUIRE_EMPLOYEE_ACTIVATION": "true",
        "KOREBANK_ACTIVATION_REGISTER": str(activation_register),
        "KOREBANK_REQUIRE_PRESPEND_KYC": "true",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    monkeypatch.syspath_prepend(str(SERVICE_ROOT))
    sys.modules.pop("app", None)
    module = importlib.import_module("app")
    monkeypatch.setattr(module, "route_incident", lambda **_kwargs: {"delivered": True})
    module.app.config.update(TESTING=True)
    return module


def _headers(roles=None) -> dict[str, str]:
    token = jwt.encode(
        {
            "sub": EMPLOYEE,
            "email": EMPLOYEE,
            "roles": roles if roles is not None else ["Employee"],
            "exp": int(time.time()) + 300,
        },
        "test-jwt-secret-key-with-sufficient-length",
        algorithm="HS256",
    )
    return {"Host": "localhost", "Authorization": f"Bearer {token}"}


class _FakeApi:
    def __init__(self, kyc_record=None):
        self.kyc_record = kyc_record
        self.gets: list[tuple[str, dict]] = []
        self.posts: list[tuple[str, dict]] = []

    def get(self, path, params=None, **kwargs):
        self.gets.append((path, params or {}))
        if path == "/api/banking/kyc":
            if self.kyc_record is None:
                raise _kyc_backend_error()
            return self.kyc_record
        if "fx" in path:
            return {"rate": "18.4"}
        return {"items": []}

    def post(self, path, payload=None, **kwargs):
        self.posts.append((path, payload or {}))
        return {"requestId": "REQ-1"}


def _kyc_backend_error():
    import app as module
    return module.KoreNetAPIError("KYC source unavailable", status_code=503)


def _wire_backend(module, monkeypatch, kyc_record=None):
    backend = _FakeApi(kyc_record)
    monkeypatch.setattr(module._api, "get", backend.get)
    monkeypatch.setattr(module._api, "post", backend.post)
    monkeypatch.setenv("KOREBANK_KYC_PATH", "/api/banking/kyc")
    return backend


def test_spending_is_denied_fail_closed_when_no_kyc_source_exists(gated_portal, monkeypatch):
    module = gated_portal
    backend = _wire_backend(module, monkeypatch, kyc_record=None)

    response = module.app.test_client().post(
        "/transfer",
        headers=_headers(),
        data={
            "rail": "internal", "beneficiary": "acct-1",
            "beneficiary_name": "Self", "amount": "10.00", "currency": "ZAR",
        },
    )

    assert response.status_code == 403
    body = response.get_json()
    assert body["reason"] == "pre_spend_kyc_required"
    assert body["reasonCode"] == "KYC_REVIEW_REQUIRED"
    assert body["kycState"] == "UNKNOWN"
    assert body["spendingFunction"] == "bank_transfer"
    assert body["correlationId"]
    assert backend.posts == []


@pytest.mark.parametrize("state,reason", [
    ("PENDING", "KYC_PENDING"),
    ("REJECTED", "KYC_REJECTED"),
    ("EXPIRED", "KYC_EXPIRED"),
    ("REVIEW_REQUIRED", "KYC_REVIEW_REQUIRED"),
])
def test_each_unapproved_state_denies_spending_with_its_reason_code(
    gated_portal, monkeypatch, state, reason,
):
    module = gated_portal
    backend = _wire_backend(module, monkeypatch, _approved_record(state=state))

    response = module.app.test_client().post(
        "/transfer",
        headers=_headers(),
        data={
            "rail": "internal", "beneficiary": "acct-1",
            "beneficiary_name": "Self", "amount": "10.00", "currency": "ZAR",
        },
    )

    assert response.status_code == 403
    assert response.get_json()["reasonCode"] == reason
    assert backend.posts == []


def test_approved_kyc_allows_the_transfer_to_proceed(gated_portal, monkeypatch):
    module = gated_portal
    backend = _wire_backend(module, monkeypatch, _approved_record())

    response = module.app.test_client().post(
        "/transfer",
        headers=_headers(),
        data={
            "rail": "internal", "beneficiary": "acct-1",
            "beneficiary_name": "Self", "amount": "10.00", "currency": "ZAR",
        },
    )

    assert response.status_code == 200
    assert backend.posts


def test_fx_conversion_is_gated_for_operational_roles_too(gated_portal, monkeypatch):
    module = gated_portal
    _wire_backend(module, monkeypatch, _approved_record(state="PENDING"))

    response = module.app.test_client().get(
        "/api/fx/convert?from=USD&to=ZAR&amount=1",
        headers=_headers(["Treasury"]),
    )

    assert response.status_code == 403
    assert response.get_json()["reasonCode"] == "KYC_PENDING"
    assert response.get_json()["spendingFunction"] == "foreign_exchange"


def test_wallet_provisioning_is_gated_as_card_usage(gated_portal, monkeypatch):
    module = gated_portal
    _wire_backend(module, monkeypatch, _approved_record(state="REVIEW_REQUIRED"))

    response = module.app.test_client().post(
        "/api/cards/wallet/provision",
        headers=_headers(),
        json={"wallet": "google_pay"},
    )

    assert response.status_code == 403
    assert response.get_json()["reasonCode"] == "KYC_REVIEW_REQUIRED"
    assert response.get_json()["spendingFunction"] == "card_usage"


def test_non_spending_functions_stay_reachable_while_kyc_is_pending(gated_portal, monkeypatch):
    module = gated_portal
    _wire_backend(module, monkeypatch, _approved_record(state="PENDING"))
    client = module.app.test_client()

    status = client.get("/api/v1/kyc/status", headers=_headers())
    assert status.status_code == 200
    assert status.get_json()["state"] == "PENDING"
    assert status.get_json()["spendingAllowed"] is False
    assert status.get_json()["reasonCode"] == "KYC_PENDING"

    detail = client.get("/api/v1/kyc", headers=_headers())
    assert detail.status_code == 200
    body = detail.get_json()
    assert body["minimumRequirement"]["governmentIssuedIdentification"]["satisfied"] is True
    assert set(body["spendingFunctionsBlockedUntilApproved"]) == set(SPENDING_FUNCTIONS)

    assert client.get("/api/v2/profile", headers=_headers()).status_code == 200
    assert client.get("/support", headers=_headers()).status_code == 200


def test_status_endpoint_reports_approved_state(gated_portal, monkeypatch):
    module = gated_portal
    _wire_backend(module, monkeypatch, _approved_record())

    response = module.app.test_client().get("/api/v1/kyc/status", headers=_headers())

    assert response.status_code == 200
    body = response.get_json()
    assert body["state"] == "APPROVED"
    assert body["spendingAllowed"] is True
    assert body["reasonCode"] is None
    assert body["kycVerificationId"] == "KYC-1"


def test_kyc_status_rejects_caller_selected_identity(gated_portal, monkeypatch):
    module = gated_portal
    backend = _wire_backend(module, monkeypatch, _approved_record())

    response = module.app.test_client().get(
        "/api/v1/kyc/status?email=other@example.test", headers=_headers()
    )

    assert response.status_code == 403
    assert response.get_json()["reason"] == "personal_ledger_identity_override"
    assert backend.gets == []


def test_gate_disabled_by_default_leaves_spending_ungated(gated_portal, monkeypatch):
    module = gated_portal
    backend = _wire_backend(module, monkeypatch, kyc_record=None)
    monkeypatch.setenv("KOREBANK_REQUIRE_PRESPEND_KYC", "false")

    response = module.app.test_client().post(
        "/transfer",
        headers=_headers(),
        data={
            "rail": "internal", "beneficiary": "acct-1",
            "beneficiary_name": "Self", "amount": "10.00", "currency": "ZAR",
        },
    )

    assert response.status_code == 200
    assert backend.posts


def test_identity_override_still_denies_before_the_kyc_gate(gated_portal, monkeypatch):
    module = gated_portal
    backend = _wire_backend(module, monkeypatch, _approved_record())

    response = module.app.test_client().post(
        "/transfer?onBehalfOf=other@example.test",
        headers=_headers(),
        data={
            "rail": "internal", "beneficiary": "acct-1",
            "beneficiary_name": "Self", "amount": "10.00", "currency": "ZAR",
        },
    )

    assert response.status_code == 403
    assert response.get_json()["reason"] == "personal_ledger_identity_override"
    assert backend.posts == []
