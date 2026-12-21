"""Tests for the read-only Investec PB client — all HTTP mocked, no network."""

from __future__ import annotations

import os
import sys

import httpx
import pytest

SERVICE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# services/ siblings each own a top-level config.py. In a combined pytest session
# the first suite to import wins, so purge and re-prepend before importing ours.
for _name in ("app", "config", "eventbus", "investec_client"):
    sys.modules.pop(_name, None)
while SERVICE_DIR in sys.path:
    sys.path.remove(SERVICE_DIR)
sys.path.insert(0, SERVICE_DIR)

from investec_client import InvestecClient, InvestecError  # noqa: E402

from config import InvestecConfig  # noqa: E402

_CFG = InvestecConfig(
    client_id="cid",
    client_secret="secret",
    api_key="apikey",
    api_base="https://openapi.example.test",
    timeout_s=5.0,
)


def _handler(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith("/identity/v2/oauth2/token"):
        assert request.headers["Authorization"].startswith("Basic ")
        assert request.headers["x-api-key"] == "apikey"
        return httpx.Response(200, json={"access_token": "tok", "expires_in": 1800})
    if request.url.path.endswith("/za/pb/v1/accounts"):
        assert request.headers["Authorization"] == "Bearer tok"
        assert request.headers["x-api-key"] == "apikey"
        return httpx.Response(200, json={"data": {"accounts": [{"accountId": "A1"}]}})
    if request.url.path.endswith("/balance"):
        return httpx.Response(200, json={"data": {"currentBalance": 100.0}})
    if request.url.path.endswith("/transactions"):
        return httpx.Response(200, json={"data": {"transactions": []}})
    if request.url.path.endswith("/profiles/P1/accounts/A1/beneficiaries"):
        return httpx.Response(
            200,
            json={"data": [{"beneficiaryId": "B1", "accountNumber": "1234"}]},
        )
    return httpx.Response(404, json={"error": "not found"})


def _client(handler=_handler, cfg: InvestecConfig = _CFG) -> InvestecClient:
    return InvestecClient(
        cfg, client=httpx.Client(transport=httpx.MockTransport(handler))
    )


def test_get_accounts_authenticates_and_returns_data():
    c = _client()
    result = c.get_accounts()
    assert result["data"]["accounts"][0]["accountId"] == "A1"


def test_token_is_cached_between_calls():
    calls = {"token": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth2/token"):
            calls["token"] += 1
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 1800})
        return httpx.Response(200, json={"data": {}})

    c = _client(handler)
    c.get_accounts()
    c.get_balance("A1")
    assert calls["token"] == 1  # token fetched once, then cached


def test_get_balance_and_transactions():
    c = _client()
    assert c.get_balance("A1")["data"]["currentBalance"] == 100.0
    assert (
        c.get_transactions("A1", "2026-01-01", "2026-02-01")["data"]["transactions"]
        == []
    )


def test_transaction_decimals_are_not_rounded_by_gateway_serialization():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth2/token"):
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 1800})
        return httpx.Response(
            200,
            content=b'{"data":{"transactions":[{"amount":12345678901234567890.123456789012345678,"postingDate":"2026-01-02"}]}}',
        )

    result = _client(handler).get_transactions("A1")
    assert result["data"]["transactions"][0]["amount"] == (
        "12345678901234567890.123456789012345678"
    )
    assert result["data"]["transactions"][0]["postingDate"] == "2026-01-02"


@pytest.mark.parametrize("value", [b"NaN", b"Infinity", b"-Infinity"])
def test_non_finite_transaction_values_fail_closed(value):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth2/token"):
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 1800})
        return httpx.Response(
            200, content=b'{"data":{"transactions":[{"amount":' + value + b"}]}}"
        )

    with pytest.raises(InvestecError, match="inexact value"):
        _client(handler).get_transactions("A1")


def test_get_beneficiaries_uses_official_profile_account_path():
    c = _client()
    result = c.get_beneficiaries("P1", "A1")
    assert result["data"][0]["beneficiaryId"] == "B1"


def test_missing_credentials_fails_closed():
    cfg = InvestecConfig(
        client_id="", client_secret="", api_key="", api_base="x", timeout_s=5.0
    )
    c = InvestecClient(
        cfg, client=httpx.Client(transport=httpx.MockTransport(_handler))
    )
    with pytest.raises(InvestecError):
        c.get_accounts()


def test_non_2xx_upstream_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth2/token"):
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 1800})
        return httpx.Response(500, json={"error": "boom"})

    c = _client(handler)
    with pytest.raises(InvestecError) as ei:
        c.get_accounts()
    assert ei.value.status == 500


def test_token_failure_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "unauthorized"})

    c = _client(handler)
    with pytest.raises(InvestecError):
        c.get_accounts()


@pytest.mark.parametrize("code", ["invalid_client", "invalid_api_key", "access_denied"])
def test_oauth_rejection_preserves_only_allowlisted_diagnostics(code):
    calls = []
    request_id = "00000000-0000-0000-0000-000000000003"

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return httpx.Response(
            403,
            headers={"x-request-id": request_id},
            json={
                "error": code,
                "error_description": "private-client-secret",
                "access_token": "private-token",
            },
        )

    with pytest.raises(InvestecError) as raised:
        _client(handler).get_accounts()
    assert calls == ["/identity/v2/oauth2/token"]
    assert raised.value.status == 403
    assert raised.value.diagnostics == {
        "stage": "oauth-token",
        "providerCode": code,
        "providerRequestId": request_id,
        "providerResponseFormat": "json",
    }
    assert "private-" not in str(raised.value) + str(raised.value.diagnostics)


@pytest.mark.parametrize(
    "body,content_type,response_format",
    [
        (b"<html>private-waf-body</html>", "text/html", "non-json"),
        (b"private-invalid-json", "application/json", "invalid-json"),
        (b'{"error":"private-unknown-code"}', "application/json", "json"),
    ],
)
def test_unknown_rejection_reason_is_not_guessed_or_exposed(
    body, content_type, response_format
):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            content=body,
            headers={
                "content-type": content_type,
                "x-request-id": "private-invalid-request-id",
            },
        )

    with pytest.raises(InvestecError) as raised:
        _client(handler).get_accounts()
    assert raised.value.diagnostics["providerCode"] is None
    assert raised.value.diagnostics["providerRequestId"] is None
    assert raised.value.diagnostics["providerResponseFormat"] == response_format
    assert "private-" not in str(raised.value) + str(raised.value.diagnostics)
