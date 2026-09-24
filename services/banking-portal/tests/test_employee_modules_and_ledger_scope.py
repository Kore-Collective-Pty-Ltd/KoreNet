from __future__ import annotations

import importlib
import json
import sys
import time
from pathlib import Path

import jwt
import pytest

SERVICE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = SERVICE_ROOT.parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

from employee_activation import REQUIRED_ELIGIBILITY_CHECKS, register_record

EMPLOYEE = "bryan@korenet.cloud"
CONTROLLER = (
    REPO_ROOT / "KoreNet.API" / "Controllers"
    / "CoreLedgerAccountsController.BankingBff.cs"
)


def _activated_entry() -> dict:
    return {
        "employeeEmail": EMPLOYEE,
        "status": "ACTIVATED",
        "koreId": "12072605/05540001-348b-0a1b-03e8-003d5003d6b9",
        "checks": {name: "PASS" for name in REQUIRED_ELIGIBILITY_CHECKS},
        "employeeIdentifier": "EMP-1",
        "verificationSource": "operator-register",
        "approvedBy": "owner",
        "activationReceiptId": "ACT-1",
        "verifiedAtUtc": "2026-01-01T00:00:00Z",
    }


def _write_register(tmp_path, entries: dict) -> str:
    path = tmp_path / "activation-register.json"
    path.write_text(json.dumps({"employees": entries}), encoding="utf-8")
    return str(path)


def test_register_returns_the_approved_employee_record(tmp_path) -> None:
    location = _write_register(tmp_path, {EMPLOYEE: _activated_entry()})

    record = register_record(EMPLOYEE, {"KOREBANK_ACTIVATION_REGISTER": location})

    assert record is not None
    assert record["activationReceiptId"] == "ACT-1"


def test_register_lookup_is_case_insensitive(tmp_path) -> None:
    location = _write_register(tmp_path, {"Bryan@KoreNet.Cloud": _activated_entry()})

    assert register_record(EMPLOYEE, {"KOREBANK_ACTIVATION_REGISTER": location}) is not None


def test_register_never_returns_another_employees_record(tmp_path) -> None:
    location = _write_register(tmp_path, {"someone@korenet.cloud": _activated_entry()})

    assert register_record(EMPLOYEE, {"KOREBANK_ACTIVATION_REGISTER": location}) is None


@pytest.mark.parametrize("content", ["not json", '{"employees": []}', '{"employees": {"a@b.c": 1}}', "{}"])
def test_unusable_register_yields_no_record(tmp_path, content) -> None:
    path = tmp_path / "register.json"
    path.write_text(content, encoding="utf-8")

    assert register_record(EMPLOYEE, {"KOREBANK_ACTIVATION_REGISTER": str(path)}) is None


def test_missing_or_unconfigured_register_yields_no_record(tmp_path) -> None:
    assert register_record(EMPLOYEE, {}) is None
    assert register_record(EMPLOYEE, {"KOREBANK_ACTIVATION_REGISTER": str(tmp_path / "absent.json")}) is None
    assert register_record("", {"KOREBANK_ACTIVATION_REGISTER": str(tmp_path)}) is None


# ── Customer ledger scope must stay closed ──────────────────────────────────
# linked_bank_accounts holds only institutional/vault roles, and joining it to
# settlement_transactions returns third-party institutional settlements, rows
# owned by the literal string "unknown", and duplicate postings. Serving those
# as an employee's own history would breach the privacy boundary.

def test_employee_ledger_reads_never_query_institutional_settlement_tables() -> None:
    controller = CONTROLLER.read_text(encoding="utf-8")

    for method, resource in (
        ("BankingTransactionsByEmail", "transactions"),
        ("BankingStatements", "statements"),
    ):
        body = controller.split(f"public async Task<IActionResult> {method}(", 1)[1]
        before_guard, _after = body.split(
            f'CustomerLedgerScopeUnavailableAsync("{resource}", correlationId);', 1
        )
        assert "settlement_transactions" not in before_guard
        assert "ledger_finality" not in before_guard
        assert "OpenFabricConnection" not in before_guard


def test_scope_guard_fails_closed_and_publishes_an_error() -> None:
    controller = CONTROLLER.read_text(encoding="utf-8")
    guard = controller.split(
        "private async Task<IActionResult> CustomerLedgerScopeUnavailableAsync(", 1
    )[1].split("\n        }", 1)[0]

    assert 'Response.Headers.CacheControl = "no-store"' in guard
    assert "korenet-infrastructure-errors" in guard
    assert "StatusCode(503" in guard
    assert "customer_ledger_scope_unavailable" in guard


@pytest.fixture()
def portal(monkeypatch):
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
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("KOREBANK_SUPPORT_CHANNEL", raising=False)
    monkeypatch.delenv("KOREBANK_ACTIVATION_REGISTER", raising=False)
    monkeypatch.syspath_prepend(str(SERVICE_ROOT))
    sys.modules.pop("app", None)
    module = importlib.import_module("app")
    monkeypatch.setattr(module, "route_incident", lambda **_kwargs: {"delivered": True})
    monkeypatch.setattr(module, "_api", type("Api", (), {
        "get": lambda self, path, **_kwargs: {"rails": [{"id": "interac", "status": "active"}]},
    })())
    module.app.config.update(TESTING=True)
    return module


def _headers(roles: list[str] | None = None) -> dict[str, str]:
    token = jwt.encode(
        {
            "sub": EMPLOYEE, "email": EMPLOYEE,
            "roles": roles if roles is not None else ["Employee"],
            "exp": int(time.time()) + 300,
        },
        "test-jwt-secret-key-with-sufficient-length",
        algorithm="HS256",
    )
    return {"Host": "localhost", "Authorization": f"Bearer {token}"}


def test_etransfer_offers_no_send_path_without_certification(portal) -> None:
    response = portal.app.test_client().get("/etransfer", headers=_headers())

    assert response.status_code == 200
    assert b"not enabled" in response.data
    assert b"Not certified" in response.data
    assert b"<form" not in response.data
    assert b'href="/payments"' in response.data


def test_support_reports_the_reference_and_no_invented_channel(portal) -> None:
    response = portal.app.test_client().get("/support", headers=_headers())

    assert response.status_code == 200
    assert b"No support channel is configured" in response.data
    assert b"bryan@korenet.cloud" in response.data


def test_support_shows_a_configured_channel(portal, monkeypatch) -> None:
    monkeypatch.setenv("KOREBANK_SUPPORT_CHANNEL", "korebank-support@korenet.cloud")

    response = portal.app.test_client().get("/support", headers=_headers())

    assert b"korebank-support@korenet.cloud" in response.data
    assert b"No support channel is configured" not in response.data


def test_security_states_the_controls_without_claiming_device_trust(portal) -> None:
    response = portal.app.test_client().get("/security", headers=_headers())

    assert response.status_code == 200
    assert b"Refused and recorded" in response.data
    assert b"Not enforced" in response.data
    assert b"are not available in this release" in response.data


@pytest.mark.parametrize("path", ["/etransfer", "/support", "/security"])
def test_new_modules_reject_identity_override_and_unauthorized_roles(portal, path) -> None:
    client = portal.app.test_client()

    denied = client.get(path, headers=_headers(roles=["Treasury"]))
    assert denied.status_code == 403

    unauthenticated = client.get(path, headers={"Host": "localhost"})
    assert unauthenticated.status_code == 302


def test_new_routes_are_registered_in_navigation(portal) -> None:
    navigation = portal.app.test_client().get("/api/v2/navigation", headers=_headers()).get_json()
    routes = {rule.rule for rule in portal.app.url_map.iter_rules()}

    assert {"/etransfer", "/support", "/security", "/continuity"}.issubset(routes)
    for item in navigation["primaryNavigation"]:
        assert item["route"] in routes


def test_continuity_is_an_operations_view_not_an_employee_one(portal) -> None:
    client = portal.app.test_client()

    assert client.get("/continuity", headers=_headers(roles=["Employee"])).status_code == 403
    assert client.get("/api/v1/continuity", headers=_headers(roles=["Employee"])).status_code == 403

    operator = client.get("/continuity", headers=_headers(roles=["Administrator"]))
    assert operator.status_code == 200
    assert b"Continuity" in operator.data
    assert b"not validated" in operator.data


def test_continuity_api_reports_blockers_without_claiming_recovery(portal) -> None:
    response = portal.app.test_client().get(
        "/api/v1/continuity", headers=_headers(roles=["Administrator"])
    )

    assert response.status_code == 200
    posture = response.get_json()
    assert posture["disasterRecoveryValidated"] is False
    assert posture["status"] == "NOT_VALIDATED"
    assert posture["blockers"]
    assert posture["correlationId"]
    assert "no-store" in response.headers["Cache-Control"]


# ── Operator-approved activation, enforcement enabled ───────────────────────

@pytest.fixture()
def enforced_portal(monkeypatch, tmp_path):
    """Portal with activation enforcement ON and an operator register available."""
    def build(entries: dict):
        values = {
            "KORENET_API_URL": "http://backend.test",
            "LICK_HMAC_KEY": "test-lick-key",
            "JWT_SECRET_KEY": "test-jwt-secret-key-with-sufficient-length",
            "KORENET_JWT_SECRET": "test-jwt-secret-key-with-sufficient-length",
            "BANKING_AUTHORIZED_EMAILS": "@korenet.cloud",
            "BANKING_INTERNAL_TOKEN": "test-internal-token",
            "KOREBANK_CANONICAL_HOST": "localhost",
            "SERVICE_BUS_CONNECTION_STRING": "test-service-bus",
            "TEAMS_WEBHOOK_URL": "https://example.invalid/teams",
            "BANKING_MODULE_URL": "http://banking.test",
            "AUTH_SESSION_SECRET": "test-session-secret-with-sufficient-length",
            "AUTH_SESSION_COOKIE_SECURE": "false",
            "AUTH_ALLOW_ALL_M365_USERS": "true",
            "KOREBANK_REQUIRE_EMPLOYEE_ACTIVATION": "true",
            "KOREBANK_ACTIVATION_REGISTER": _write_register(tmp_path, entries),
        }
        for name, value in values.items():
            monkeypatch.setenv(name, value)
        monkeypatch.delenv("KOREBANK_ACTIVATION_PATH", raising=False)
        monkeypatch.syspath_prepend(str(SERVICE_ROOT))
        sys.modules.pop("app", None)
        module = importlib.import_module("app")
        monkeypatch.setattr(module, "route_incident", lambda **_kwargs: {"delivered": True})
        reads: list[dict] = []

        def get(path, **kwargs):
            reads.append({"path": path, **kwargs.get("params", {})})
            return {"accounts": [{"account_name": "Everyday", "balance": "10.00", "currency": "ZAR"}]}

        monkeypatch.setattr(module, "_api", type("Api", (), {"get": staticmethod(get)})())
        module.app.config.update(TESTING=True)
        return module, reads

    return build


def _token(email: str) -> dict[str, str]:
    token = jwt.encode(
        {"sub": email, "email": email, "roles": ["Employee"], "exp": int(time.time()) + 300},
        "test-jwt-secret-key-with-sufficient-length",
        algorithm="HS256",
    )
    return {"Host": "localhost", "Authorization": f"Bearer {token}"}


def test_operator_approved_employee_is_admitted_to_gated_banking(enforced_portal):
    module, reads = enforced_portal({EMPLOYEE: _activated_entry()})

    response = module.app.test_client().get("/api/v2/accounts", headers=_token(EMPLOYEE))

    assert response.status_code == 200
    assert response.get_json()["accounts"][0]["balance"] == "10.00"
    assert [read["email"] for read in reads] == [EMPLOYEE]


def test_approval_does_not_activate_a_different_employee(enforced_portal):
    module, reads = enforced_portal({EMPLOYEE: _activated_entry()})

    response = module.app.test_client().get(
        "/api/v2/accounts", headers=_token("colleague@korenet.cloud")
    )

    assert response.status_code == 403
    assert response.get_json()["reason"] == "employee_activation_required"
    assert reads == []


@pytest.mark.parametrize("mutation,blocker", [
    ({"status": "PENDING"}, "ACTIVATION_STATUS_NOT_ACTIVATED"),
    ({"approvedBy": ""}, "ACTIVATION_RECEIPT_INCOMPLETE:approvedBy"),
    ({"verifiedAtUtc": "2999-01-01T00:00:00Z"}, "ACTIVATION_RECEIPT_INCOMPLETE:verifiedAtUtc"),
])
def test_incomplete_register_approval_still_denies_gated_banking(enforced_portal, mutation, blocker):
    entry = {**_activated_entry(), **mutation}
    module, reads = enforced_portal({EMPLOYEE: entry})

    response = module.app.test_client().get("/api/v2/accounts", headers=_token(EMPLOYEE))

    assert response.status_code == 403
    assert reads == []


def test_activated_employee_still_cannot_select_another_identity(enforced_portal):
    module, reads = enforced_portal({EMPLOYEE: _activated_entry()})

    response = module.app.test_client().get(
        "/api/v2/accounts?email=colleague@korenet.cloud", headers=_token(EMPLOYEE)
    )

    assert response.status_code == 403
    assert response.get_json()["reason"] == "personal_ledger_identity_override"
    assert reads == []


def test_activation_posture_reports_the_operator_register(enforced_portal):
    module, _reads = enforced_portal({EMPLOYEE: _activated_entry()})

    navigation = module.app.test_client().get(
        "/api/v2/navigation", headers=_token(EMPLOYEE)
    ).get_json()

    assert navigation["employeeActivation"]["enforcementEnabled"] is True
    assert navigation["employeeActivation"]["eligibilitySourceStatus"] == "OPERATOR_REGISTER"
