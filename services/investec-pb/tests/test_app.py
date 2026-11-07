"""Tests for the Investec PB FastAPI surface — client mocked, no network."""

from __future__ import annotations

import os
import sys

import httpx
from fastapi.testclient import TestClient

SERVICE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# services/ siblings each own a top-level config.py / app.py. In a combined pytest
# session the first suite to import wins, so purge and re-prepend before ours.
for _name in ("app", "config", "eventbus", "investec_client"):
    sys.modules.pop(_name, None)
while SERVICE_DIR in sys.path:
    sys.path.remove(SERVICE_DIR)
sys.path.insert(0, SERVICE_DIR)

import app as appmod  # noqa: E402
from investec_client import InvestecClient  # noqa: E402

from config import InvestecConfig  # noqa: E402


def _handler(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith("/oauth2/token"):
        return httpx.Response(200, json={"access_token": "tok", "expires_in": 1800})
    if request.url.path.endswith("/za/pb/v1/accounts"):
        return httpx.Response(200, json={"data": {"accounts": [{"accountId": "A1"}]}})
    if request.url.path.endswith("/balance"):
        return httpx.Response(200, json={"data": {"currentBalance": 42.0}})
    if request.url.path.endswith("/transactions"):
        return httpx.Response(
            200, json={"data": {"transactions": [{"description": "x"}]}}
        )
    if request.url.path.endswith("/profiles/P1/accounts/A1/beneficiaries"):
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "beneficiaryId": "sensitive-beneficiary-id",
                        "accountNumber": "63143136273",
                        "bank": "FIRST NATIONAL BANK",
                        "beneficiaryName": "Sensitive Name",
                        "lastPaymentDate": "2026-08-01",
                        "fasterPaymentAllowed": True,
                    }
                ]
            },
        )
    return httpx.Response(404, json={})


_CFG = InvestecConfig(
    client_id="cid",
    client_secret="s",
    api_key="k",
    api_base="https://x.test",
    timeout_s=5.0,
)


def _inject_client():
    appmod._client = InvestecClient(
        _CFG, client=httpx.Client(transport=httpx.MockTransport(_handler))
    )


def test_health_always_ok():
    with TestClient(appmod.app) as tc:
        r = tc.get("/health")
        assert r.status_code == 200
        assert r.json()["service"] == "investec-pb"


def test_readyz_fails_closed_without_credentials(monkeypatch):
    monkeypatch.setattr(appmod, "_config", InvestecConfig("", "", "", "x", 5.0))
    with TestClient(appmod.app) as tc:
        r = tc.get("/readyz")
        assert r.status_code == 503
        assert r.json()["credentialsPresent"] is False


def test_readyz_ready_with_credentials(monkeypatch):
    monkeypatch.setattr(appmod, "_config", _CFG)
    with TestClient(appmod.app) as tc:
        r = tc.get("/readyz")
        assert r.status_code == 200
        assert r.json()["credentialsPresent"] is True
        assert r.json()["bankAccessChecked"] is False


def test_accounts_endpoint_returns_data():
    _inject_client()
    with TestClient(appmod.app) as tc:
        r = tc.get("/api/v1/accounts", headers={"x-correlation-id": "cid-1"})
        assert r.status_code == 200
        body = r.json()
        assert body["correlationId"] == "cid-1"
        assert body["data"]["data"]["accounts"][0]["accountId"] == "A1"


def test_balance_and_transactions_endpoints():
    _inject_client()
    with TestClient(appmod.app) as tc:
        assert (
            tc.get("/api/v1/accounts/A1/balance").json()["data"]["data"][
                "currentBalance"
            ]
            == 42.0
        )
        txns = tc.get("/api/v1/accounts/A1/transactions?fromDate=2026-01-01").json()
        assert txns["data"]["data"]["transactions"][0]["description"] == "x"


def test_beneficiary_readiness_returns_only_masked_verification():
    _inject_client()
    with TestClient(appmod.app) as tc:
        response = tc.get(
            "/api/v1/profiles/P1/accounts/A1/beneficiary-readiness",
            params={"accountLast4": "6273", "bank": "FNB"},
            headers={"x-correlation-id": "cid-beneficiary"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["correlationId"] == "cid-beneficiary"
    assert body["data"] == {
        "beneficiaryFound": True,
        "matchCount": 1,
        "accountNumberMasked": "*******6273",
        "bank": "FNB",
        "beneficiaryIdPresent": True,
        "priorPaymentRecorded": True,
        "fasterPaymentAllowed": True,
    }
    serialized = response.text
    assert "sensitive-beneficiary-id" not in serialized
    assert "Sensitive Name" not in serialized
    assert "63143136273" not in serialized


def test_beneficiary_readiness_rejects_invalid_last_four():
    _inject_client()
    with TestClient(appmod.app) as tc:
        response = tc.get(
            "/api/v1/profiles/P1/accounts/A1/beneficiary-readiness",
            params={"accountLast4": "123", "bank": "FNB"},
        )

    assert response.status_code == 400


def test_upstream_error_maps_to_502(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth2/token"):
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 1800})
        return httpx.Response(500, json={})

    appmod._client = InvestecClient(
        _CFG, client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    with TestClient(appmod.app) as tc:
        assert tc.get("/api/v1/accounts").status_code == 502


def test_oauth_rejection_evidence_reaches_response_logs_and_eventbus(
    monkeypatch, capsys
):
    publications = []

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            json={"error": "invalid_client", "error_description": "private-credential"},
        )

    appmod._client = InvestecClient(
        _CFG, client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    monkeypatch.setattr(
        appmod.eventbus,
        "publish_error",
        lambda *args, **kwargs: publications.append((args, kwargs)),
    )
    with TestClient(appmod.app) as client:
        response = client.get(
            "/api/v1/accounts", headers={"x-correlation-id": "corr-auth-rejection"}
        )
    assert response.status_code == 503
    detail = response.json()["detail"]
    assert detail["correlationId"] == "corr-auth-rejection"
    assert detail["diagnostics"]["stage"] == "oauth-token"
    assert detail["diagnostics"]["providerCode"] == "invalid_client"
    assert publications[0][0][0] == "corr-auth-rejection"
    assert publications[0][1]["context"]["diagnostics"] == detail["diagnostics"]
    logged = capsys.readouterr().out
    assert "invalid_client" in logged
    assert "private-credential" not in response.text + logged + str(publications)
