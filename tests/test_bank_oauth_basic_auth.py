"""OAuth token requests must use HTTP Basic auth (RFC 6749 client_secret_basic).

Investec's Open API explicitly requires ``Authorization: Basic
base64(client_id:client_secret)``; credentials sent in the form body are
rejected. Its token endpoint rejects ``x-api-key``, so the connector omits it
there (``include_api_key=False``). ABSA's Marketplace gateway follows the same default.
Regression guard: _authenticate must pass creds via basic_auth, never in the
form body.
"""

import pytest

from korenet_infrastructure.banking_rails.absa_connector import ABSAConnector
from korenet_infrastructure.banking_rails.investec_connector import InvestecConnector


@pytest.mark.parametrize(
    "cls,prefix",
    [(InvestecConnector, "INVESTEC"), (ABSAConnector, "ABSA")],
)
def test_authenticate_uses_basic_auth_not_form_body(cls, prefix, monkeypatch):
    connector = cls()
    connector._client_id = "cid-123"
    connector._client_secret = "secret-xyz"
    connector._oauth_token = None
    connector._token_expiry = None

    captured = {}

    def fake_post_form(url, form_data, timeout=10, basic_auth=None, **kwargs):
        captured["url"] = url
        captured["form_data"] = dict(form_data)
        captured["basic_auth"] = basic_auth
        return {
            "ok": True,
            "status_code": 200,
            "body": {"access_token": "tok", "expires_in": 1800},
        }

    monkeypatch.setattr(connector, "_http_post_form", fake_post_form)
    connector._authenticate()

    assert captured["basic_auth"] == ("cid-123", "secret-xyz")
    assert "client_secret" not in captured["form_data"]
    assert "client_id" not in captured["form_data"]
    assert captured["form_data"]["grant_type"] == "client_credentials"
    assert connector._oauth_token == "tok"


def test_basic_auth_header_is_base64(monkeypatch):
    connector = InvestecConnector()
    connector._api_key = "k"
    captured = {}

    import requests

    class FakeResp:
        ok = True
        status_code = 200

        def json(self):
            return {}

    def fake_post(url, data=None, headers=None, timeout=10, **kwargs):
        captured["headers"] = headers
        return FakeResp()

    monkeypatch.setattr(requests, "post", fake_post)
    connector._http_post_form(
        "https://example.test/token",
        {"grant_type": "client_credentials"},
        basic_auth=("abc", "def"),
    )
    assert captured["headers"]["Authorization"] == "Basic YWJjOmRlZg=="
    assert captured["headers"]["x-api-key"] == "k"
