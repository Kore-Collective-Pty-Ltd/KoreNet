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
