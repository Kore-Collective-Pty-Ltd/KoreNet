from __future__ import annotations

import importlib
import sys
import time
from pathlib import Path

import jwt
import pytest
import yaml

SERVICE_ROOT = Path(__file__).resolve().parents[1]


class FakeApi:
    def __init__(self) -> None:
        self.posts: list[tuple[str, dict]] = []
        self.gets: list[tuple[str, dict]] = []

    def get(self, path: str, **_kwargs) -> dict:
        self.gets.append((path, _kwargs))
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
    monkeypatch.setattr(module, "route_incident", lambda **_kwargs: {"delivered": True})
    module.app.config.update(TESTING=True)
    return module, fake_api


def _auth_headers(module) -> dict[str, str]:
    email = "bryan@korenet.cloud"
    token = jwt.encode(
        {
            "sub": email,
            "email": email,
            "roles": ["Employee"],
            "exp": int(time.time()) + 300,
        },
        "test-jwt-secret-key-with-sufficient-length",
        algorithm="HS256",
    )
    return {
        "Host": "localhost",
        "Authorization": f"Bearer {token}",
    }


@pytest.mark.parametrize("host", ["korebank.korenet.cloud", "banking.korenet.cloud"])
@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/api/apex-elite/master-dashboard"),
        ("POST", "/api/apex-elite/toggles/test"),
        ("POST", "/api/apex-elite/fabric/execute"),
        ("POST", "/api/apex-elite/autonomy/arm-all"),
        ("POST", "/api/apex-elite/autonomy/kill-switch"),
    ],
)
def test_customer_hosts_do_not_register_administrative_routes(
    portal, monkeypatch, host, method, path
):
    module, fake_api = portal
    monkeypatch.setattr(module, "CANONICAL_HOST", host)
    headers = {**_auth_headers(module), "Host": host}

    response = module.app.test_client().open(path, method=method, headers=headers)

    assert response.status_code == 404
    assert not any(
        rule.rule.startswith("/api/apex-elite/")
        for rule in module.app.url_map.iter_rules()
    )
    assert fake_api.gets == []
    assert fake_api.posts == []


def test_card_management_directory_is_scoped_and_backend_independent(portal) -> None:
    module, fake_api = portal
    response = module.app.test_client().get(
        "/cards/management", headers=_auth_headers(module)
    )
    assert response.status_code == 200
    for url in (
        "https://cards.korenet.cloud/",
        "https://kcm2.korenet.cloud/",
        "https://card-issuance.korenet.cloud/",
        "/cards",
        "/wallets",
        "/payments",
        "/vault",
        "/profile",
        "https://cardportal.korenet.cloud/",
        "https://virtualcards.korenet.cloud/",
        "https://korevirtualcardmanager.korenet.cloud/",
        "https://card-pairing.korenet.cloud/",
        "https://api.korenet.cloud/cards-dashboard.html",
        "https://cardgateway.korenet.cloud/",
        "https://cardprocessor.korenet.cloud/",
    ):
        assert f'href="{url}"'.encode() in response.data
    assert b'aria-label="Cards navigation"' in response.data
    assert fake_api.gets == []
    denied = module.app.test_client().get(
        "/cards/management", headers=_role_headers(["Treasury"])
    )
    assert denied.status_code == 403


def test_malformed_upstream_json_returns_502_and_routes_incident(portal, monkeypatch):
    module, _ = portal
    client = module.KoreNetClient()
    response = module.requests.Response()
    response.status_code = 200
    response._content = b"not-json-private-upstream-content"
    monkeypatch.setattr(client._session, "get", lambda *_args, **_kwargs: response)
    monkeypatch.setattr(module, "_api", client)
    incidents = []
    monkeypatch.setattr(
        module, "route_incident", lambda **kwargs: incidents.append(kwargs)
    )

    result = module.app.test_client().get("/accounts", headers=_auth_headers(module))

    assert result.status_code == 502
    assert len(incidents) == 1
    assert incidents[0]["event_type"] == "banking.backend.error"
    assert incidents[0]["category"] == "infrastructure"
    assert incidents[0]["correlation_id"]
    assert incidents[0]["context"]["upstreamStatus"] == 200
    assert "invalid JSON" in incidents[0]["message"]
    assert b"private-upstream-content" not in result.data
    assert "private-upstream-content" not in str(incidents)


@pytest.mark.parametrize(
    "destinations,teams_status",
    [(("Teams",), 403), (("EventBus",), None), (("EventBus", "Teams"), 410)],
)
def test_backend_and_routing_failure_preserves_destination_evidence(
    portal, monkeypatch, destinations, teams_status
):
    module, backend = portal

    def backend_unavailable(*args, **kwargs):
        raise module.KoreNetAPIError(
            "Backend returned HTTP 503: GET /api/banking/transactions",
            upstream_status=503,
        )

    def routing_unavailable(**kwargs):
        raise module.IncidentRoutingError(
            "Incident delivery failed",
            failed_destinations=destinations,
            teams_http_status=teams_status,
        )

    monkeypatch.setattr(backend, "get", backend_unavailable)
    monkeypatch.setattr(module, "route_incident", routing_unavailable)
    response = module.app.test_client().get(
        "/api/v2/accounts/transactions",
        headers={**_auth_headers(module), "X-Correlation-ID": "corr-routing"},
    )

    assert response.status_code == 503
    assert response.get_json() == {
        "error": "Backend and incident routing unavailable",
        "correlation_id": "corr-routing",
        "upstream_status": 503,
        "incident_routing": {
            "failed_destinations": list(destinations),
            "teams_http_status": teams_status,
        },
    }
    assert backend.posts == []


def _nostro_headers(roles):
    token = jwt.encode(
        {
            "sub": "bryan@korenet.cloud", "email": "bryan@korenet.cloud",
            "roles": roles, "tid": "00000000-0000-0000-0000-000000000001",
            "exp": int(time.time()) + 300,
        },
        "test-jwt-secret-key-with-sufficient-length", algorithm="HS256",
    )
    return {"Host": "localhost", "Authorization": f"Bearer {token}", "X-Correlation-ID": "corr-nostro"}


@pytest.fixture()
def nostro_reads(portal, monkeypatch):
    module, _ = portal
    calls, audits = [], []
    monkeypatch.setenv("KOREBANK_TRANSACTION_SOURCE", "investec-nostro")

    def read(**kwargs):
        calls.append(kwargs)
        customer = kwargs["scope"] == "customer"
        return {
            "transactions": [{
                "reference": "Own allocation" if customer else "Institutional reference",
                "amount": "25.00" if customer else "100.00",
                "description": "Personal allocation" if customer else "Institutional bank activity",
                "date": "2026-01-02", "currency": "ZAR",
                "status": "allocated" if customer else None,
            }],
            "source": "investec-pb", "scope": kwargs["scope"],
            "fromDate": "2026-01-01", "toDate": "2026-01-02",
            "allocationSource": "operator-reviewed-register" if customer else None,
            "timestamp": "2026-01-02T00:00:00Z", "financialExecution": False,
            "availableCount": 1, "truncated": False,
            "historyCoverage": "reviewed-allocations-only" if customer else "bank-response",
        }

    monkeypatch.setattr(module, "read_activity", read)
    monkeypatch.setattr(module, "route_incident", lambda **kwargs: audits.append(kwargs))
    return module, calls, audits


@pytest.mark.parametrize("path", ["/", "/dashboard", "/transactions", "/api/v2/accounts/transactions"])
def test_investec_personal_source_is_wired_across_all_history_surfaces(nostro_reads, path):
    module, calls, audits = nostro_reads
    response = module.app.test_client().get(
        path, headers=_nostro_headers(["Employee", "Treasury"])
    )
    assert response.status_code == 200
    assert len(calls) == 1
    assert calls[0]["scope"] == "customer"
    assert calls[0]["email"] == "bryan@korenet.cloud"
    assert calls[0]["correlation_id"] == "corr-nostro"
    assert "Personal allocation" in response.get_data(as_text=True)
    assert "Institutional bank activity" not in response.get_data(as_text=True)
    assert "no-store" in response.headers["Cache-Control"]
    assert audits[0]["event_type"] == "banking.investec.nostro.read"
    assert audits[0]["context"] == {"scope": "customer", "returnedCount": 1}
    if path.startswith("/api/"):
        assert response.get_json()["scope"] == "customer"
        assert response.get_json()["financialExecution"] is False
    assert all(path != "/api/banking/transactions" for path, _ in module._api.gets)
    assert module._api.posts == []


@pytest.mark.parametrize("path", ["/nostro", "/api/v2/treasury/nostro/transactions"])
def test_treasury_view_uses_separate_role_and_institutional_scope(nostro_reads, path):
    module, calls, _ = nostro_reads
    denied = module.app.test_client().get(path, headers=_nostro_headers(["Employee"]))
    assert denied.status_code == 403
    assert calls == []
    allowed = module.app.test_client().get(path, headers=_nostro_headers(["Treasury"]))
    assert allowed.status_code == 200
    assert calls[0]["scope"] == "institutional"
    assert "Institutional bank activity" in allowed.get_data(as_text=True)
    assert "Personal allocation" not in allowed.get_data(as_text=True)
    assert "no-store" in allowed.headers["Cache-Control"]


def test_nostro_read_audit_failure_withholds_all_returned_data(nostro_reads, monkeypatch):
    module, _, _ = nostro_reads

    def unavailable(**kwargs):
        raise module.IncidentRoutingError("Teams alert delivery failed", failed_destinations=("Teams",))

    monkeypatch.setattr(module, "route_incident", unavailable)
    response = module.app.test_client().get("/nostro", headers=_nostro_headers(["Treasury"]))
    assert response.status_code == 503
    assert b"Institutional bank activity" not in response.data


@pytest.mark.parametrize("parameters", ["accountId=OTHER", "tenantId=OTHER", "scope=customer", "limit=1&limit=2"])
def test_nostro_account_and_tenant_cannot_be_selected_by_query(nostro_reads, parameters):
    module, calls, _ = nostro_reads
    response = module.app.test_client().get(
        "/api/v2/treasury/nostro/transactions?" + parameters,
        headers=_nostro_headers(["Treasury"]),
    )
    assert response.status_code == 400
    assert calls == []


def test_nostro_source_failures_are_audited_without_empty_success(nostro_reads, monkeypatch):
    module, _, audits = nostro_reads

    def unavailable(**kwargs):
        raise module.NostroReadError("customer_ledger_scope_unavailable")

    monkeypatch.setattr(module, "read_activity", unavailable)
    response = module.app.test_client().get(
        "/api/v2/accounts/transactions", headers=_nostro_headers(["Employee"])
    )
    assert response.status_code == 503
    assert "transactions" not in response.get_json()
    assert audits[0]["event_type"] == "banking.backend.error"


def test_unhandled_error_reports_routing_destinations(portal, monkeypatch):
    module, backend = portal

    def backend_unavailable(*args, **kwargs):
        raise RuntimeError("private-upstream-content")

    def routing_unavailable(**kwargs):
        raise module.IncidentRoutingError(
            "Teams alert delivery failed",
            failed_destinations=("Teams",),
            teams_http_status=401,
        )

    monkeypatch.setattr(backend, "get", backend_unavailable)
    monkeypatch.setattr(module, "route_incident", routing_unavailable)
    response = module.app.test_client().get("/accounts", headers=_auth_headers(module))

    assert response.status_code == 503
    assert response.get_json()["incident_routing"] == {
        "failed_destinations": ["Teams"],
        "teams_http_status": 401,
    }
    assert b"private-upstream-content" not in response.data
    assert backend.posts == []


@pytest.mark.parametrize("path", ["/cards/management", "/payroll", "/accounts"])
def test_korenation_shell_preserves_authorized_navigation(portal, path):
    module, fake_api = portal
    response = module.app.test_client().get(path, headers=_auth_headers(module))
    assert response.status_code == 200
    assert b"<h1>KoreNation</h1>" in response.data
    assert b'aria-label="KoreNation Sovereign - KoreBank"' in response.data
    assert b'aria-label="Primary navigation"' in response.data
    for destination in ("/cards", "/payroll", "/accounts", "/profile"):
        assert f'href="{destination}"'.encode() in response.data
    assert fake_api.posts == []


def test_card_directory_catalog_is_unique_sourced_and_not_a_health_claim(portal):
    module, _ = portal
    links = module.card_management_links(frozenset({"Cards"}))
    assert len({link["url"] for link in links}) == len(links)
    assert module.card_management_links(frozenset()) == []
    assert not any(link["url"] == "/wallets" for link in links)
    for link in links:
        assert link["source"]
        if link["external"]:
            assert link["url"].startswith("https://")
            assert link["availability"] == "not-verified"
    assert any(link["category"] == "Hub" for link in links)
    assert any(link["category"] == "gRPC endpoint" for link in links)


@pytest.mark.parametrize(
    "asset", ["korenation_crest.png", "korenation_seal.png", "korelation_logo.png"]
)
def test_brand_assets_are_public_and_match_original_artwork(portal, asset):
    module, backend = portal
    response = module.app.test_client().get(
        f"/static/branding/{asset}", headers={"Host": "localhost"}
    )
    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert (
        response.data
        == (SERVICE_ROOT.parents[1] / "assets/branding" / asset).read_bytes()
    )
    assert backend.gets == []
    assert backend.posts == []


def test_brand_artwork_is_rendered_without_changing_authentication(portal):
    module, backend = portal
    client = module.app.test_client()
    login = client.get("/auth/login", headers={"Host": "localhost"})
    for asset in ("korenation_crest.png", "korenation_seal.png", "korelation_logo.png"):
        assert f'src="/static/branding/{asset}"'.encode() in login.data
    assert b'href="/auth/login/m365"' in login.data
    for route in ("/cards/management", "/payroll", "/accounts"):
        response = client.get(route, headers=_auth_headers(module))
        assert response.status_code == 200
        assert b'alt="KoreNation crest"' in response.data
        assert b'alt="KoreNation seal"' in response.data
    assert backend.posts == []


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

    pipeline = client.get("/pipeline-project", headers=_role_headers(["Administrator"]))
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
    assert b"KoreNation Sovereign - KoreBank" in response.data
    assert b"Everyday account" in response.data
    assert b"Salary" in response.data
    assert b"position:fixed;left:0" not in response.data


@pytest.mark.parametrize(
    "page,endpoint,key",
    [
        ("/dashboard", "/api/banking/accounts", "accounts"),
        ("/dashboard", "/api/payment-rails", "rails"),
        ("/dashboard", "/api/banking/transactions", "transactions"),
        ("/dashboard", "/api/banking/fx/rates", "rates"),
        ("/transactions", "/api/banking/transactions", "transactions"),
    ],
)
@pytest.mark.parametrize("invalid", ["missing", "null", "object", "row", "failed"])
def test_pages_reject_missing_banking_collections(
    portal, monkeypatch, page, endpoint, key, invalid
):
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
    monkeypatch.setattr(
        module, "route_incident", lambda **kwargs: incidents.append(kwargs)
    )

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


@pytest.mark.parametrize("page", ["/dashboard", "/transactions"])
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
    expected = (
        b"No recent transactions."
        if page == "/dashboard"
        else b"No transactions returned from the backend."
    )
    assert expected in response.data


@pytest.mark.parametrize("page", ["/dashboard", "/transactions"])
def test_pages_preserve_transaction_backend_failure(portal, monkeypatch, page):
    module, fake_api = portal
    original_get = fake_api.get
    incidents = []
    monkeypatch.setattr(
        module, "route_incident", lambda **kwargs: incidents.append(kwargs)
    )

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


def _role_headers(roles: list[str]) -> dict[str, str]:
    token = jwt.encode(
        {
            "sub": "bryan@korenet.cloud",
            "email": "bryan@korenet.cloud",
            "roles": roles,
            "exp": int(time.time()) + 300,
        },
        "test-jwt-secret-key-with-sufficient-length",
        algorithm="HS256",
    )
    return {"Host": "localhost", "Authorization": f"Bearer {token}"}


def test_employee_header_and_contextual_navigation(portal) -> None:
    module, _ = portal
    response = module.app.test_client().get(
        "/accounts", headers=_role_headers(["Employee"])
    )

    assert response.status_code == 200
    assert b'aria-label="Primary navigation"' in response.data
    assert b'aria-label="Accounts navigation"' in response.data
    assert b'href="/payments"' in response.data
    assert b'href="/treasury"' not in response.data
    assert b'href="/admin"' not in response.data


@pytest.mark.parametrize(
    "modifier",
    [
        "OMEGA_FULL",
        "OMEGA_ULTRA",
        "OMEGAFINAL",
        "QUANTUM",
        "PASSPORT",
        "SYMBOLIC",
        "SOVEREIGN",
        "OMEGA_INFINITY",
    ],
)
@pytest.mark.parametrize(
    "path",
    [
        "/accounts",
        "/cards/management",
        "/payroll",
        "/profile",
        "/api/v2/accounts",
        "/api/v2/payments/options",
    ],
)
@pytest.mark.parametrize("employee", [False, True])
def test_modifier_labels_do_not_grant_module_authority(
    portal, modifier, path, employee
):
    module, backend = portal
    roles = ["Employee", modifier] if employee else [modifier]
    headers = {
        **_role_headers(roles),
        "X-Mode": modifier,
        "X-Sovereign-Stack": modifier,
    }
    response = module.app.test_client().get(path, headers=headers)
    assert response.status_code == (200 if employee else 403)
    assert backend.posts == []
    if not employee:
        assert backend.gets == []


@pytest.mark.parametrize("roles", [["Treasury"], ["Administrator"], [], ["Unknown"]])
def test_account_routes_require_employee_module(portal, roles) -> None:
    module, _ = portal
    response = module.app.test_client().get("/accounts", headers=_role_headers(roles))

    assert response.status_code == 403


def test_manager_inherits_employee_navigation(portal) -> None:
    module, _ = portal
    response = module.app.test_client().get(
        "/accounts", headers=_role_headers(["Manager"])
    )

    assert response.status_code == 200
    assert b'href="/payments"' in response.data


def test_authenticated_platform_handoff_routes_are_registered(portal) -> None:
    module, _ = portal
    client = module.app.test_client()
    headers = _role_headers(["Administrator"])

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
    assert b"KoreNation Sovereign" in response.data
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


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/dashboard",
        "/accounts",
        "/transactions",
        "/wallets",
        "/transfer",
        "/payments",
        "/api/v2/accounts",
        "/api/v2/accounts/transactions",
        "/api/v2/payments/options",
    ],
)
def test_aliases_and_api_denials_do_not_call_backend(portal, path) -> None:
    module, fake_api = portal
    response = module.app.test_client().get(path, headers=_role_headers(["Treasury"]))
    assert response.status_code == 403
    assert fake_api.gets == []
    assert fake_api.posts == []


def test_v2_account_read_binds_identity_and_correlation(portal) -> None:
    module, fake_api = portal
    headers = {**_role_headers(["Employee"]), "X-Correlation-ID": "navigation-test"}
    response = module.app.test_client().get("/api/v2/accounts", headers=headers)
    assert response.status_code == 200
    assert response.get_json()["accounts"][0]["balance"] == "1250.00"
    assert fake_api.gets[-1][1]["params"] == {"email": "bryan@korenet.cloud"}
    assert fake_api.gets[-1][1]["correlation_id"] == "navigation-test"
    assert "no-store" in response.headers["Cache-Control"]


@pytest.mark.parametrize(
    "roles",
    [
        ["Employee"],
        ["Manager"],
        ["Employee", "Treasury"],
        ["Employee", "Administrator"],
    ],
)
@pytest.mark.parametrize(
    "path",
    [
        "/api/v2/accounts",
        "/api/v2/accounts/transactions",
        "/transactions",
        "/wallets",
        "/vault",
    ],
)
def test_personal_banking_refuses_employer_selected_identity(portal, roles, path):
    module, backend = portal
    response = module.app.test_client().get(
        path + "?email=other@example.test&employeeId=other&koreId=other&tenantId=other",
        headers=_role_headers(roles),
    )
    assert response.status_code == 403
    assert response.get_json()["reason"] == "personal_ledger_identity_override"
    assert backend.gets == []
    assert backend.posts == []


@pytest.mark.parametrize(
    "roles",
    [
        ["Employee"],
        ["Manager"],
        ["Employee", "Treasury"],
        ["Employee", "Administrator"],
    ],
)
@pytest.mark.parametrize(
    "path", ["/api/v2/accounts", "/transactions", "/wallets", "/vault"]
)
def test_personal_banking_always_reads_the_signed_in_employee(portal, roles, path):
    module, backend = portal
    response = module.app.test_client().get(path, headers=_role_headers(roles))
    assert response.status_code == 200
    assert backend.gets
    assert all(
        call[1]["params"]["email"] == "bryan@korenet.cloud" for call in backend.gets
    )
    assert all("tenantId" not in call[1]["params"] for call in backend.gets)
    assert "no-store" in response.headers["Cache-Control"]
    assert backend.posts == []


def test_identity_override_is_audited_and_fails_closed_without_audit(
    portal, monkeypatch
):
    module, backend = portal
    incidents = []
    monkeypatch.setattr(
        module, "route_incident", lambda **kwargs: incidents.append(kwargs)
    )
    denied = module.app.test_client().get(
        "/api/v2/accounts?onBehalfOf=other@example.test",
        headers=_role_headers(["Employee", "Treasury"]),
    )
    assert denied.status_code == 403
    assert len(incidents) == 1
    assert incidents[0]["category"] == "compliance"
    assert incidents[0]["context"]["parameters"] == ["onBehalfOf"]
    assert incidents[0]["context"]["operationalRoles"] == ["Treasury"]

    def unavailable(**_kwargs):
        raise module.IncidentRoutingError("Unavailable")

    monkeypatch.setattr(module, "route_incident", unavailable)
    unaudited = module.app.test_client().get(
        "/api/v2/accounts?email=other@example.test", headers=_role_headers(["Employee"])
    )
    assert unaudited.status_code == 503
    assert backend.gets == []


@pytest.mark.parametrize(
    "roles",
    [
        ["Payroll"],
        ["PayrollAdministrator"],
        ["Treasury"],
        ["Administrator"],
        ["Compliance"],
    ],
)
def test_operational_role_alone_cannot_read_employee_spending(portal, roles):
    module, backend = portal
    response = module.app.test_client().get(
        "/api/v2/accounts/transactions?email=other@example.test",
        headers=_role_headers(roles),
    )
    assert response.status_code == 403
    assert backend.gets == []
    assert backend.posts == []


@pytest.mark.parametrize("limit", ["0", "101", "1.5", "-1", "invalid"])
def test_v2_transactions_reject_invalid_limits(portal, limit) -> None:
    module, fake_api = portal
    response = module.app.test_client().get(
        f"/api/v2/accounts/transactions?limit={limit}",
        headers=_role_headers(["Employee"]),
    )
    assert response.status_code == 400
    assert fake_api.gets == []


def test_v2_navigation_reports_only_role_scoped_implementation(portal) -> None:
    module, _ = portal
    response = module.app.test_client().get(
        "/api/v2/navigation", headers=_role_headers(["Employee"])
    )
    data = response.get_json()
    assert data["internalVersion"] == module.INTERNAL_VERSION
    assert data["implementationStatus"] == "PARTIAL"
    assert data["designationsAssertCapability"] is False
    assert {
        "omegafinal",
        "omega777",
        "infinity-prime",
        "onekore",
        "quest",
        "aiml",
    }.issubset(data["designations"])
    assert data["employeePrivacy"]["callerSelectedIdentity"] == "REJECTED"
    assert data["employeePrivacy"]["backendOwnershipEnforcement"] == "NOT_VERIFIED"
    assert data["employeeActivation"]["enforcementEnabled"] is False
    assert data["employeeActivation"]["eligibilitySourceStatus"] == "NOT_WIRED"
    assert data["unimplementedModules"] == []
    assert [item["module"] for item in data["primaryNavigation"]] == [
        "Dashboard",
        "Accounts",
        "Payments",
        "ETransfer",
        "Cards",
        "Payroll",
        "Vault",
        "Support",
        "Profile",
    ]
    assert data["financialExecution"] is False


def test_authorization_audit_failure_stays_closed(portal, monkeypatch) -> None:
    module, fake_api = portal

    def unavailable(**_kwargs):
        raise module.IncidentRoutingError("Unavailable")

    monkeypatch.setattr(module, "route_incident", unavailable)
    response = module.app.test_client().get("/accounts", headers=_role_headers([]))
    assert response.status_code == 503
    assert fake_api.gets == []


def test_missing_account_collection_is_not_reported_as_empty(
    portal, monkeypatch
) -> None:
    module, _ = portal
    monkeypatch.setattr(module._api, "get", lambda *_args, **_kwargs: {})
    response = module.app.test_client().get(
        "/api/v2/accounts", headers=_role_headers(["Employee"])
    )
    assert response.status_code == 502


@pytest.mark.parametrize("balance", [0, "0.00", None])
def test_account_balance_preserves_zero_and_unavailable(
    portal, monkeypatch, balance
) -> None:
    module, _ = portal
    monkeypatch.setattr(
        module._api,
        "get",
        lambda *_args, **_kwargs: {
            "accounts": [
                {"account_name": "Test account", "balance": balance, "currency": "ZAR"}
            ]
        },
    )
    response = module.app.test_client().get(
        "/accounts", headers=_role_headers(["Employee"])
    )
    expected = "Unavailable" if balance is None else str(balance)
    assert f'<div class="num">{expected}</div>'.encode() in response.data


def test_account_page_rejects_missing_collection(portal, monkeypatch) -> None:
    module, _ = portal
    monkeypatch.setattr(module._api, "get", lambda *_args, **_kwargs: {})
    response = module.app.test_client().get(
        "/accounts", headers=_role_headers(["Employee"])
    )
    assert response.status_code == 502


def test_v2_positive_reads_and_registered_navigation(portal) -> None:
    module, fake_api = portal
    client = module.app.test_client()
    headers = _role_headers(["Employee", "Treasury", "Administrator"])
    transactions = client.get("/api/v2/accounts/transactions?limit=3", headers=headers)
    assert transactions.status_code == 200
    assert fake_api.gets[-1][1]["params"] == {
        "email": "bryan@korenet.cloud",
        "limit": 3,
    }
    assert transactions.get_json()["transactions"][0]["description"] == "Salary"
    options = client.get("/api/v2/payments/options", headers=headers)
    assert options.status_code == 200
    assert options.get_json()["rails"] == [{"id": "internal"}]
    assert options.get_json()["currencies"] == [{"code": "ZAR"}]
    navigation = client.get("/api/v2/navigation", headers=headers).get_json()
    routes = {rule.rule for rule in module.app.url_map.iter_rules()}
    for item in navigation["primaryNavigation"]:
        assert item["route"] in routes
    assert fake_api.posts == []


@pytest.mark.parametrize(
    "roles", [[], ["Unknown"], ["banking_user"], ["EmployeeUnknown"], ["employee"]]
)
def test_unknown_roles_do_not_inherit_navigation(portal, roles) -> None:
    module, _ = portal
    response = module.app.test_client().get(
        "/api/v2/navigation", headers=_role_headers(roles)
    )
    assert response.status_code == 200
    assert response.get_json()["primaryNavigation"] == []
    assert response.get_json()["apiRoutes"] == {}


def test_v2_requires_authentication(portal) -> None:
    module, fake_api = portal
    response = module.app.test_client().get(
        "/api/v2/accounts", headers={"Host": "localhost"}
    )
    assert response.status_code == 401
    assert fake_api.gets == []


def test_employee_cannot_open_administration_routes(portal) -> None:
    module, fake_api = portal
    for path in (
        "/platform-readiness",
        "/api/v1/platform-handoff",
        "/pipeline-project",
        "/fx",
    ):
        response = module.app.test_client().get(
            path, headers=_role_headers(["Employee"])
        )
        assert response.status_code == 403
    assert fake_api.gets == []


def test_openapi_matches_versioned_read_routes(portal) -> None:
    module, _ = portal
    contract = yaml.safe_load(
        (SERVICE_ROOT / "openapi.v2.yaml").read_text(encoding="utf-8")
    )
    routes = {
        rule.rule
        for rule in module.app.url_map.iter_rules()
        if rule.rule.startswith("/api/v2/")
    }
    documented_v1 = {
        "/api/v1/platform-handoff",
        "/api/v1/continuity",
        "/api/v1/kyc",
        "/api/v1/kyc/status",
    }
    assert set(contract["paths"]) == routes | documented_v1
    assert documented_v1.issubset(
        {rule.rule for rule in module.app.url_map.iter_rules()}
    )
    operation_ids = []
    for path, methods in contract["paths"].items():
        assert set(methods) == {"get"}
        operation = methods["get"]
        operation_ids.append(operation["operationId"])
        assert operation["x-ms-visibility"] in {"important", "advanced"}
        assert "401" in operation["responses"]
        assert "200" in operation["responses"]
    assert len(operation_ids) == len(set(operation_ids))


def test_readiness_is_correlated_private_and_does_not_claim_employee_acceptance(portal):
    module, backend = portal
    response = module.app.test_client().get(
        "/api/v1/platform-handoff",
        headers={
            **_role_headers(["Administrator"]),
            "X-Correlation-ID": "employee-handoff-test",
        },
    )
    assert response.status_code == 200
    result = response.get_json()
    assert result["correlationId"] == "employee-handoff-test"
    assert result["handoff"]["productionReady"] is False
    assert (
        result["employeeBanking"]["privacyPolicy"]["enforcementStatus"]
        == "NOT_VERIFIED"
    )
    assert "no-store" in response.headers["Cache-Control"]
    assert backend.gets == []
    assert backend.posts == []


def test_public_health_identifies_candidate_without_claiming_completion(portal) -> None:
    module, _ = portal
    client = module.app.test_client()
    health = client.get("/health").get_json()
    capabilities = client.get("/health/site-capabilities").get_json()
    assert health["internalVersion"] == module.INTERNAL_VERSION
    assert health["internalVersion"].startswith("2.0.0+omegafinal")
    assert health["financialExecution"] is False
    assert capabilities["navigationContract"] == "/api/v2/navigation"
    assert capabilities["versionedReadApis"] == [
        "/api/v2/accounts",
        "/api/v2/accounts/transactions",
        "/api/v2/payments/options",
    ]


def test_profile_uses_only_authenticated_identity(portal) -> None:
    module, backend = portal
    client = module.app.test_client()
    headers = _role_headers(["Employee"])
    refused = client.get(
        "/api/v2/profile?email=other@example.com&roles=Administrator", headers=headers
    )
    assert refused.status_code == 403
    response = client.get("/api/v2/profile", headers=headers)
    assert response.status_code == 200
    profile = response.get_json()
    assert profile["email"] == "bryan@korenet.cloud"
    assert profile["roles"] == ["Employee"]
    assert profile["name"] == "bryan@korenet.cloud"
    assert set(profile) == {
        "email",
        "name",
        "koreId",
        "roles",
        "authenticationMethod",
        "correlationId",
    }
    assert "no-store" in response.headers["Cache-Control"]
    page = client.get("/profile", headers=headers)
    assert page.status_code == 200
    assert b"bryan@korenet.cloud" in page.data
    assert b'aria-label="Profile navigation"' in page.data
    assert backend.gets == []


@pytest.mark.parametrize("path", ["/profile", "/api/v2/profile"])
def test_profile_denies_roles_without_employee_access(portal, path) -> None:
    module, backend = portal
    response = module.app.test_client().get(
        path, headers=_role_headers(["Administrator"])
    )
    assert response.status_code == 403
    assert backend.gets == []
