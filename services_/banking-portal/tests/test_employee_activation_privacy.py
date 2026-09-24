from __future__ import annotations

import importlib
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest

SERVICE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

from employee_activation import (
    REQUIRED_ELIGIBILITY_CHECKS,
    enforcement_enabled,
    evaluate_activation,
    module_requires_activation,
)
from employee_privacy import (
    employer_roles_present,
    identity_override_parameters,
    is_personal_ledger,
)

EMPLOYEE = "bryan@korenet.cloud"


def _activated_record(**overrides) -> dict:
    record = {
        "employeeEmail": EMPLOYEE,
        "status": "ACTIVATED",
        "koreId": "12072605/05540001-348b-0a1b-03e8-003d5003d6b9",
        "checks": {name: "PASS" for name in REQUIRED_ELIGIBILITY_CHECKS},
        "employeeIdentifier": "EMP-1",
        "verificationSource": "kore-id",
        "approvedBy": "operator",
        "activationReceiptId": "ACT-1",
        "verifiedAtUtc": "2026-01-01T00:00:00Z",
    }
    record.update(overrides)
    return record


def test_complete_eligibility_activates_the_employee() -> None:
    decision = evaluate_activation(_activated_record(), employee_email=EMPLOYEE)

    assert decision["activated"] is True
    assert decision["blockers"] == []
    assert set(decision["checks"]) == set(REQUIRED_ELIGIBILITY_CHECKS)
    assert decision["koreId"] == "12072605/05540001-348b-0a1b-03e8-003d5003d6b9"


@pytest.mark.parametrize("kore_id", [None, "", "   ", 12345, ["id"]])
def test_activation_requires_an_issued_koreid(kore_id) -> None:
    record = _activated_record()
    record["koreId"] = kore_id

    decision = evaluate_activation(record, employee_email=EMPLOYEE)

    assert decision["activated"] is False
    assert "ACTIVATION_RECEIPT_INCOMPLETE:koreId" in decision["blockers"]
    assert decision["koreId"] is None


@pytest.mark.parametrize("check", REQUIRED_ELIGIBILITY_CHECKS)
@pytest.mark.parametrize("status", ["FAIL", "PENDING", "UNKNOWN", "", None])
def test_any_unpassed_eligibility_check_blocks_activation(check, status) -> None:
    record = _activated_record()
    record["checks"][check] = status

    decision = evaluate_activation(record, employee_email=EMPLOYEE)

    assert decision["activated"] is False
    assert f"ELIGIBILITY_CHECK_NOT_PASSED:{check}" in decision["blockers"]


@pytest.mark.parametrize("field", [
    "employeeIdentifier", "verificationSource", "approvedBy", "activationReceiptId",
])
def test_incomplete_activation_receipt_blocks_activation(field) -> None:
    record = _activated_record()
    record[field] = "   "

    decision = evaluate_activation(record, employee_email=EMPLOYEE)

    assert decision["activated"] is False
    assert f"ACTIVATION_RECEIPT_INCOMPLETE:{field}" in decision["blockers"]


@pytest.mark.parametrize("record,blocker", [
    (None, "ELIGIBILITY_RECORD_UNAVAILABLE"),
    ("activated", "ELIGIBILITY_RECORD_UNAVAILABLE"),
    ({}, "ELIGIBILITY_RECORD_IDENTITY_MISMATCH"),
])
def test_unusable_eligibility_records_fail_closed(record, blocker) -> None:
    decision = evaluate_activation(record, employee_email=EMPLOYEE)

    assert decision["activated"] is False
    assert blocker in decision["blockers"]


def test_activation_cannot_be_claimed_for_another_employee() -> None:
    decision = evaluate_activation(_activated_record(), employee_email="someone@korenet.cloud")

    assert decision["activated"] is False
    assert "ELIGIBILITY_RECORD_IDENTITY_MISMATCH" in decision["blockers"]


@pytest.mark.parametrize("timestamp", [
    (datetime.now(timezone.utc) + timedelta(days=1)).isoformat().replace("+00:00", "Z"),
    "2026-01-01T00:00:00",
    "not-a-timestamp",
    None,
])
def test_unverifiable_activation_time_blocks_activation(timestamp) -> None:
    decision = evaluate_activation(
        _activated_record(verifiedAtUtc=timestamp), employee_email=EMPLOYEE
    )

    assert decision["activated"] is False
    assert "ACTIVATION_RECEIPT_INCOMPLETE:verifiedAtUtc" in decision["blockers"]


def test_pending_status_blocks_even_when_checks_pass() -> None:
    decision = evaluate_activation(
        _activated_record(status="PENDING"), employee_email=EMPLOYEE
    )

    assert decision["activated"] is False
    assert "ACTIVATION_STATUS_NOT_ACTIVATED" in decision["blockers"]


@pytest.mark.parametrize("value,expected", [
    ("true", True), ("TRUE", True), (" true ", True),
    ("false", False), ("1", False), ("yes", False), ("", False),
])
def test_activation_enforcement_requires_explicit_true(value, expected) -> None:
    assert enforcement_enabled({"KOREBANK_REQUIRE_EMPLOYEE_ACTIVATION": value}) is expected


def test_money_bearing_modules_are_activation_gated() -> None:
    for module in ("Accounts", "Payments", "Cards", "Payroll", "Vault"):
        assert module_requires_activation(module) is True
    for module in ("Profile", "Support", "System", None):
        assert module_requires_activation(module) is False


@pytest.mark.parametrize("parameter", [
    "email", "Email", "EMAIL", "employeeId", "employee_id", "koreId", "kore_id",
    "onBehalfOf", "on_behalf_of", "tenantId", "impersonate", "actAs", "owner_email",
])
def test_identity_selecting_parameters_are_detected(parameter) -> None:
    assert identity_override_parameters("api_v2_accounts", {parameter: "x"}) == [parameter]


@pytest.mark.parametrize("parameter", ["limit", "from", "to", "amount", "currency", "page"])
def test_ordinary_parameters_are_not_treated_as_identity_selection(parameter) -> None:
    assert identity_override_parameters("api_v2_transactions", {parameter: "5"}) == []


def test_operational_endpoints_are_not_personal_ledger_surfaces() -> None:
    assert identity_override_parameters("platform_readiness", {"email": "x"}) == []
    assert is_personal_ledger("api_v2_accounts") is True
    assert is_personal_ledger("platform_readiness") is False


def test_override_detection_spans_query_and_form_sources() -> None:
    attempted = identity_override_parameters(
        "transfer_submit", {"koreId": "a"}, {"email": "b"}, {"limit": "5"}
    )

    assert attempted == ["email", "koreId"]


def test_employer_roles_are_reported_for_privileged_access_audit() -> None:
    assert employer_roles_present(["Employee", "Treasury", "Payroll"]) == ["Payroll", "Treasury"]
    assert employer_roles_present(["Employee"]) == []
    assert employer_roles_present("Treasury") == []


@pytest.fixture()
def gated_portal(monkeypatch):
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
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    monkeypatch.syspath_prepend(str(SERVICE_ROOT))
    sys.modules.pop("app", None)
    module = importlib.import_module("app")
    monkeypatch.setattr(module, "route_incident", lambda **_kwargs: {"delivered": True})
    module.app.config.update(TESTING=True)
    return module


def _headers() -> dict[str, str]:
    token = jwt.encode(
        {"sub": EMPLOYEE, "email": EMPLOYEE, "roles": ["Employee"], "exp": int(time.time()) + 300},
        "test-jwt-secret-key-with-sufficient-length",
        algorithm="HS256",
    )
    return {"Host": "localhost", "Authorization": f"Bearer {token}"}


def test_enforcement_without_an_eligibility_source_denies_banking(gated_portal, monkeypatch):
    module = gated_portal
    calls: list[str] = []
    monkeypatch.setattr(module, "_api", type("Api", (), {
        "get": lambda self, path, **_kwargs: calls.append(path),
    })())

    response = module.app.test_client().get("/api/v2/accounts", headers=_headers())

    assert response.status_code == 403
    assert response.get_json()["reason"] == "employee_activation_required"
    assert calls == []


def test_activated_employee_passes_the_gate_and_reads_own_accounts(gated_portal, monkeypatch):
    module = gated_portal
    monkeypatch.setenv("KOREBANK_ACTIVATION_PATH", "/api/banking/eligibility")
    requested: list[tuple[str, dict]] = []

    def get(path, **kwargs):
        requested.append((path, kwargs.get("params", {})))
        if path == "/api/banking/eligibility":
            return _activated_record()
        return {"accounts": [{"account_name": "Everyday", "balance": "10.00", "currency": "ZAR"}]}

    monkeypatch.setattr(module._api, "get", get)

    response = module.app.test_client().get("/api/v2/accounts", headers=_headers())

    assert response.status_code == 200
    assert requested[0] == ("/api/banking/eligibility", {"email": EMPLOYEE})
    assert all(params.get("email") == EMPLOYEE for _path, params in requested)


def test_unactivated_employee_is_denied_when_the_source_responds(gated_portal, monkeypatch):
    module = gated_portal
    monkeypatch.setenv("KOREBANK_ACTIVATION_PATH", "/api/banking/eligibility")
    record = _activated_record()
    record["checks"]["employmentRelationship"] = "PENDING"
    monkeypatch.setattr(module._api, "get", lambda path, **_kwargs: record)

    response = module.app.test_client().get("/api/v2/accounts", headers=_headers())

    assert response.status_code == 403
    assert response.get_json()["reason"] == "employee_activation_required"


def test_unevidenced_provider_closes_cards_without_closing_core_banking(gated_portal, monkeypatch):
    """Provider onboarding gates issued instruments, not reading your own balance."""
    module = gated_portal
    monkeypatch.setenv("KOREBANK_ACTIVATION_PATH", "/api/banking/eligibility")
    record = _activated_record()
    record["checks"]["providerOnboarding"] = "NOT_EVIDENCED"
    record["checks"]["taxAndPayrollRecords"] = "NOT_EVIDENCED"

    def get(path, **_kwargs):
        if path == "/api/banking/eligibility":
            return record
        return {"accounts": [{"account_name": "Everyday", "balance": "10.00", "currency": "ZAR"}]}

    monkeypatch.setattr(module._api, "get", get)
    client = module.app.test_client()

    assert client.get("/api/v2/accounts", headers=_headers()).status_code == 200
    denied = client.get("/cards", headers=_headers())
    assert denied.status_code == 403
    assert denied.get_json()["reason"] == "employee_activation_required"


def test_eligibility_source_failure_denies_rather_than_assumes(gated_portal, monkeypatch):
    module = gated_portal
    monkeypatch.setenv("KOREBANK_ACTIVATION_PATH", "/api/banking/eligibility")

    def unavailable(path, **_kwargs):
        raise module.KoreNetAPIError("Eligibility source unavailable", status_code=503)

    monkeypatch.setattr(module._api, "get", unavailable)

    response = module.app.test_client().get("/api/v2/accounts", headers=_headers())

    assert response.status_code == 403
    assert response.get_json()["reason"] == "employee_activation_required"


def test_profile_and_readiness_remain_reachable_while_unactivated(gated_portal, monkeypatch):
    module = gated_portal
    monkeypatch.setattr(module, "_api", type("Api", (), {
        "get": lambda self, *a, **k: pytest.fail("unactivated employee must not reach banking data"),
    })())

    assert module.app.test_client().get("/api/v2/profile", headers=_headers()).status_code == 200
    assert module.app.test_client().get("/api/v2/navigation", headers=_headers()).status_code == 200
