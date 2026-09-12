from __future__ import annotations

import importlib
import sys
import time
from pathlib import Path

import jwt
import pytest

SERVICE_ROOT = Path(__file__).resolve().parents[1]


class FakeApi:
    def __init__(self) -> None:
        self.posts: list[tuple[str, dict]] = []

    def get(self, path: str, **_kwargs) -> dict:
        responses = {
            "/api/banking/accounts": {
                "accounts": [
                    {
                        "account_name": "Everyday account",
                        "balance": "1250.00",
                        "currency": "ZAR",
                    }
                ]
            },
            "/api/banking/transactions": {
                "transactions": [
                    {
                        "description": "Salary",
                        "amount": "1250.00",
                        "currency": "ZAR",
                        "status": "settled",
                    }
                ]
            },
            "/api/banking/fx/rates": {"rates": []},
            "/api/v1/pipeline-project": {
                "correlationId": "pipeline-correlation",
                "source": "config/pipeline-project-m365.json",
                "payload": {
                    "project": "PipelineProject",
                    "status": "planning",
                    "version": "2026-08-24",
                },
            },
            "/api/korenet/orchestrator/kcm1-go-live/health": {
                "success": True,
                "service": "kcm1-go-live",
                "phases": ["gbcc_session", "kors_session"],
                "gate": "pnr-preflight (fail-closed)",
                "mode": "LIVE",
            },
            "/api/payment-rails": {"rails": [{"id": "internal"}]},
            "/api/currencies": {"currencies": [{"code": "ZAR"}]},
        }
        return responses[path]

    def post(self, path: str, *, payload: dict, **_kwargs) -> dict:
        self.posts.append((path, payload))
        return {
            "requestId": "review-1",
            "approvalBand": "BAND_1",
            "requiredApprovalCount": 1,
            "financialExecution": False,
        }


@pytest.fixture()
def portal(monkeypatch):
    values = {
        "KORENET_API_URL": "http://backend.test",
        "LICK_HMAC_KEY": "test-lick-key",
        "JWT_SECRET_KEY": "test-jwt-secret-key-with-sufficient-length",
        "KORENET_JWT_SECRET": "test-jwt-secret-key-with-sufficient-length",
        "BANKING_AUTHORIZED_EMAILS": "bryan@korenet.cloud",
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
    monkeypatch.syspath_prepend(str(SERVICE_ROOT))
    sys.modules.pop("app", None)
    module = importlib.import_module("app")
    fake_api = FakeApi()
    monkeypatch.setattr(module, "_api", fake_api)
    module.app.config.update(TESTING=True)
    return module, fake_api


def _auth_headers(module) -> dict[str, str]:
    email = "bryan@korenet.cloud"
    token = jwt.encode(
        {
            "sub": email,
            "email": email,
            "roles": ["banking_user"],
            "exp": int(time.time()) + 300,
        },
        "test-jwt-secret-key-with-sufficient-length",
        algorithm="HS256",
    )
    return {
        "Host": "localhost",
        "Authorization": f"Bearer {token}",
    }


def test_korenet_domain_is_authorized_without_ip_policy(portal) -> None:
    module, _ = portal
    module.AUTHORIZED_EMAILS = ["@korenet.cloud"]

    assert module.email_authorized("operator@korenet.cloud") is True
    assert module.email_authorized("operator@example.com") is False


def test_ip_and_forwarded_email_headers_do_not_authorize(portal) -> None:
    module, _ = portal
    response = module.app.test_client().get(
        "/",
        headers={
            "Host": "localhost",
            "X-Forwarded-For": "127.0.0.1",
            "X-Banking-User-Email": "bryan@korenet.cloud",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"].startswith("/auth/login")


def test_pipeline_and_payroll_views_render_live_contracts(portal) -> None:
    module, _ = portal
    client = module.app.test_client()

    pipeline = client.get("/pipeline-project", headers=_auth_headers(module))
    payroll = client.get("/payroll-readiness", headers=_auth_headers(module))

    assert pipeline.status_code == 200
    assert b"PipelineProject" in pipeline.data
    assert b"planning" in pipeline.data
    assert payroll.status_code == 200
    assert b"kcm1-go-live" in payroll.data
    assert b"READY" in payroll.data
    assert b"This view does not execute payroll" in payroll.data


def test_authenticated_dashboard_uses_new_workspace_shell(portal) -> None:
    module, _ = portal
    response = module.app.test_client().get("/", headers=_auth_headers(module))

    assert response.status_code == 200
    assert b"Private banking workspace" in response.data
    assert b"Everyday account" in response.data
    assert b"Salary" in response.data
    assert b"position:fixed;left:0" not in response.data


@pytest.mark.parametrize(
    "page,endpoint,key",
    [
        ("/", "/api/banking/accounts", "accounts"),
        ("/", "/api/payment-rails", "rails"),
        ("/", "/api/banking/transactions", "transactions"),
        ("/", "/api/banking/fx/rates", "rates"),
        ("/transactions", "/api/banking/transactions", "transactions"),
    ],
)
@pytest.mark.parametrize("invalid", ["missing", "null", "object", "row", "failed"])
def test_pages_reject_missing_banking_collections(portal, monkeypatch, page, endpoint, key, invalid):
    module, fake_api = portal
    original_get = fake_api.get
    responses = {
        "missing": {},
        "null": {key: None, "items": []},
        "object": {key: {}},
        "row": {key: [None]},
        "failed": {"success": False, key: []},
    }
    incidents = []
    monkeypatch.setattr(module, "route_incident", lambda **kwargs: incidents.append(kwargs))

    def get(path, **kwargs):
        return responses[invalid] if path == endpoint else original_get(path, **kwargs)

    monkeypatch.setattr(fake_api, "get", get)
    response = module.app.test_client().get(page, headers=_auth_headers(module))

    assert response.status_code == 502
    assert b"No recent transactions." not in response.data
    assert b"No transactions returned from the backend." not in response.data
    assert len(incidents) == 1
    assert incidents[0]["event_type"] == "banking.backend.error"
    assert incidents[0]["correlation_id"]


@pytest.mark.parametrize("page", ["/", "/transactions"])
@pytest.mark.parametrize("key", ["transactions", "items"])
def test_pages_preserve_explicit_empty_transactions(portal, monkeypatch, page, key):
    module, fake_api = portal
    original_get = fake_api.get

    def get(path, **kwargs):
        if path == "/api/banking/transactions":
            return {key: []}
        return original_get(path, **kwargs)

    monkeypatch.setattr(fake_api, "get", get)
    response = module.app.test_client().get(page, headers=_auth_headers(module))
    assert response.status_code == 200
    expected = b"No recent transactions." if page == "/" else b"No transactions returned from the backend."
    assert expected in response.data


@pytest.mark.parametrize("page", ["/", "/transactions"])
def test_pages_preserve_transaction_backend_failure(portal, monkeypatch, page):
    module, fake_api = portal
    original_get = fake_api.get
    incidents = []
    monkeypatch.setattr(module, "route_incident", lambda **kwargs: incidents.append(kwargs))

    def get(path, **kwargs):
        if path == "/api/banking/transactions":
            raise module.KoreNetAPIError("Customer ledger unavailable", status_code=503)
        return original_get(path, **kwargs)

    monkeypatch.setattr(fake_api, "get", get)
    response = module.app.test_client().get(page, headers=_auth_headers(module))
    assert response.status_code == 503
    assert b"No recent transactions." not in response.data
    assert b"No transactions returned from the backend." not in response.data
    assert len(incidents) == 1


def test_authenticated_platform_handoff_routes_are_registered(portal) -> None:
    module, _ = portal
    client = module.app.test_client()
    headers = _auth_headers(module)

    panel = client.get("/platform-readiness", headers=headers)
    api = client.get("/api/v1/platform-handoff", headers=headers)

    assert panel.status_code == 200
    assert b"Platform Readiness" in panel.data
    assert b"Agreement Support Pending" in panel.data
    assert b"AGR-PAYMENT-PROVIDERS" in panel.data
    assert api.status_code == 200
    payload = api.get_json()
    assert payload["implementationStatus"] == "CORE_VERIFIED_EXTERNALS_PENDING"
    assert payload["verification"]["status"] == "PARTIALLY_VERIFIED"
    assert payload["agreementSupport"]["pending"] == 5
    assert payload["handoff"]["productionReady"] is False


def test_favicon_is_public_and_console_clean(portal) -> None:
    module, _ = portal
    response = module.app.test_client().get("/favicon.ico")

    assert response.status_code == 204
    assert response.data == b""


def test_korebank_uses_dedicated_login_surface(portal) -> None:
    module, _ = portal
    response = module.app.test_client().get("/auth/login")

    assert response.status_code == 200
    assert b'data-korebank-surface="independent-v2"' in response.data
    assert b"Money in motion." in response.data
    assert b"KoreNet Sovereign Platform" not in response.data


def test_transfer_posts_exact_decimal_string_for_checker_review(portal) -> None:
    module, fake_api = portal
    client = module.app.test_client()

    response = client.post(
        "/transfer",
        data={
            "rail": "internal",
            "beneficiary": "account-1",
            "beneficiary_name": "Employee One",
            "amount": "123456789.123456789",
            "currency": "ZAR",
            "reference": "SALARY-1",
            "swift_bic": "FIRNZAJJ",
        },
        headers=_auth_headers(module),
    )

    assert response.status_code == 200
    path, payload = fake_api.posts[0]
    assert path == "/api/banking/transfers"
    assert payload["amount"] == "123456789.123456789"
    assert b"review-1" in response.data
