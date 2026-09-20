from __future__ import annotations

import adapters
import pytest
import requests
from adapters import AdapterError, TierOneUpstreamAdapter


class Token:
    token = "federated-access-token"


class Credential:
    def __init__(self):
        self.scopes = []

    def get_token(self, scope):
        self.scopes.append(scope)
        return Token()


class Response:
    def __init__(self, payload=None, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def json(self):
        return self._payload


class Session:
    def __init__(self, get_response=None, post_response=None):
        self.get_response = get_response
        self.post_response = post_response
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append(("GET", url, kwargs))
        return self.get_response

    def post(self, url, **kwargs):
        self.calls.append(("POST", url, kwargs))
        return self.post_response


def test_unconfigured_panel_is_explicitly_unavailable(monkeypatch):
    monkeypatch.delenv("TIER_ONE_MARKET_DATA_URL", raising=False)
    result = TierOneUpstreamAdapter(Session()).read_panel("markets", "corr-1")

    assert result.as_dict() == {
        "status": "UNAVAILABLE",
        "panel": "markets",
        "source": None,
        "data": None,
        "reason": "TIER_ONE_MARKET_DATA_URL_NOT_CONFIGURED",
    }


def test_panel_returns_upstream_payload_without_inventing_values(monkeypatch):
    monkeypatch.setenv("TIER_ONE_MARKET_DATA_URL", "https://market.example")
    monkeypatch.setenv("TIER_ONE_ALLOWED_UPSTREAM_HOSTS", "market.example")
    payload = {"records": [{"pair": "verified-upstream-value"}]}
    session = Session(get_response=Response(payload))

    result = TierOneUpstreamAdapter(session).read_panel("markets", "corr-2")

    assert result.data is payload
    assert session.calls[0][2]["headers"]["X-Correlation-ID"] == "corr-2"


def test_market_panel_uses_workload_identity_and_koreoracle_summary(monkeypatch):
    monkeypatch.setenv(
        "TIER_ONE_MARKET_DATA_URL",
        "http://koreoracle.korenet.svc.cluster.local:8080",
    )
    monkeypatch.setenv(
        "TIER_ONE_ALLOWED_UPSTREAM_HOSTS",
        "koreoracle.korenet.svc.cluster.local",
    )
    monkeypatch.setenv(
        "TIER_ONE_UPSTREAM_TOKEN_SCOPE", "api://korenet-production/.default"
    )
    credential = Credential()
    session = Session(get_response=Response({"markets": []}))

    result = TierOneUpstreamAdapter(
        session=session, credential=credential
    ).read_panel("markets", "corr-market")

    method, url, options = session.calls[0]
    assert method == "GET"
    assert url == (
        "http://koreoracle.korenet.svc.cluster.local:8080/api/v1/market/summary"
        "?symbol=BTC/USD&symbol=ETH/USD&symbol=USD/ZAR"
    )
    assert options["headers"] == {
        "X-Correlation-ID": "corr-market",
        "Authorization": "Bearer federated-access-token",
    }
    assert credential.scopes == ["api://korenet-production/.default"]
    assert result.status == "AVAILABLE"


def _market_upstream(monkeypatch):
    monkeypatch.setenv(
        "TIER_ONE_MARKET_DATA_URL",
        "http://koreoracle.korenet.svc.cluster.local:8080",
    )
    monkeypatch.setenv(
        "TIER_ONE_ALLOWED_UPSTREAM_HOSTS",
        "koreoracle.korenet.svc.cluster.local",
    )
    monkeypatch.setenv(
        "TIER_ONE_UPSTREAM_TOKEN_SCOPE", "api://korenet-production/.default"
    )
    monkeypatch.delenv("TIER_ONE_UPSTREAM_CLIENT_ID", raising=False)


def test_webhook_injected_client_id_satisfies_workload_identity(monkeypatch):
    _market_upstream(monkeypatch)
    monkeypatch.setenv("AZURE_CLIENT_ID", "5d840fb2-3819-45ca-b8ca-4448f49942b1")
    monkeypatch.setenv("AZURE_TENANT_ID", "c44685be-fd01-4433-a3b6-c46d3e11b82c")
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", "/var/run/secrets/azure/token")
    built = {}

    def fake_credential(**kwargs):
        built.update(kwargs)
        return Credential()

    monkeypatch.setattr(adapters, "WorkloadIdentityCredential", fake_credential)
    session = Session(get_response=Response({"markets": []}))

    result = TierOneUpstreamAdapter(session=session).read_panel("markets", "corr-wi")

    assert built == {
        "client_id": "5d840fb2-3819-45ca-b8ca-4448f49942b1",
        "tenant_id": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
        "token_file_path": "/var/run/secrets/azure/token",
    }
    assert result.status == "AVAILABLE"
    assert session.calls[0][2]["headers"]["Authorization"] == (
        "Bearer federated-access-token"
    )


def test_absent_workload_identity_stays_explicitly_unavailable(monkeypatch):
    _market_upstream(monkeypatch)
    monkeypatch.delenv("AZURE_CLIENT_ID", raising=False)
    monkeypatch.delenv("AZURE_TENANT_ID", raising=False)
    monkeypatch.delenv("AZURE_FEDERATED_TOKEN_FILE", raising=False)

    result = TierOneUpstreamAdapter(Session()).read_panel("markets", "corr-no-wi")

    assert result.status == "UNAVAILABLE"
    assert result.reason == "UPSTREAM_WORKLOAD_IDENTITY_NOT_CONFIGURED"


def test_source_panel_selects_one_record_from_project_inventory(monkeypatch):
    monkeypatch.setenv("TIER_ONE_DATA_SOURCES_URL", "https://kcm2.example")
    monkeypatch.setenv("TIER_ONE_ALLOWED_UPSTREAM_HOSTS", "kcm2.example")
    payload = {
        "dataSources": [
            {"key": "crm", "name": "CRM", "state": "CONFIGURED"},
            {"key": "ncd", "name": "NCD", "state": "CONFIGURED"},
        ]
    }
    session = Session(get_response=Response(payload))

    result = TierOneUpstreamAdapter(session).read_panel("source-crm", "corr-source")

    assert result.status == "AVAILABLE"
    assert result.data == payload["dataSources"][0]
    assert session.calls[0][1] == (
        "https://kcm2.example/api/ecosystem-control/project-inventory"
    )


def test_source_panel_fails_closed_for_missing_or_invalid_inventory(monkeypatch):
    monkeypatch.setenv("TIER_ONE_DATA_SOURCES_URL", "https://kcm2.example")
    monkeypatch.setenv("TIER_ONE_ALLOWED_UPSTREAM_HOSTS", "kcm2.example")

    invalid = TierOneUpstreamAdapter(
        Session(get_response=Response({"sources": []}))
    ).read_panel("source-crm", "corr-invalid")
    missing = TierOneUpstreamAdapter(
        Session(get_response=Response({"dataSources": []}))
    ).read_panel("source-crm", "corr-missing")

    assert invalid.status == "UNAVAILABLE"
    assert invalid.reason == "UPSTREAM_SOURCE_SCHEMA_INVALID"
    assert missing.status == "UNAVAILABLE"
    assert missing.reason == "UPSTREAM_SOURCE_NOT_FOUND"


def test_mint_is_only_a_bpm_proposal(monkeypatch):
    monkeypatch.setenv("TIER_ONE_BPM_URL", "https://bpm.example")
    monkeypatch.setenv("TIER_ONE_ALLOWED_UPSTREAM_HOSTS", "bpm.example")
    session = Session(post_response=Response({"proposalId": "proposal-123"}))

    result = TierOneUpstreamAdapter(session).create_proposal(
        "asset-mint", {"asset": "KUSD", "amount": "100.00"}, "corr-3", "operator"
    )

    assert result["status"] == "PENDING_APPROVAL"
    assert result["executed"] is False
    posted = session.calls[0][2]["json"]
    assert posted["approvalMode"] == "BPM_APPROVAL"
    assert posted["autonomous"] is False


def test_human_rbac_action_cannot_use_bpm_proposal_adapter(monkeypatch):
    monkeypatch.setenv("TIER_ONE_BPM_URL", "https://bpm.example")
    monkeypatch.setenv("TIER_ONE_ALLOWED_UPSTREAM_HOSTS", "bpm.example")
    with pytest.raises(AdapterError, match="ACTION_NOT_BPM_GATED"):
        TierOneUpstreamAdapter(Session()).create_proposal(
            "trade-order", {}, "corr-4", "operator"
        )


def test_failed_bpm_call_fails_closed(monkeypatch):
    monkeypatch.setenv("TIER_ONE_BPM_URL", "https://bpm.example")
    monkeypatch.setenv("TIER_ONE_ALLOWED_UPSTREAM_HOSTS", "bpm.example")
    session = Session(post_response=Response({}, status_code=503))

    with pytest.raises(AdapterError, match="BPM_PROPOSAL_FAILED"):
        TierOneUpstreamAdapter(session).create_proposal(
            "settlement", {"instruction": "proposal-only"}, "corr-5", "operator"
        )


def test_configured_upstream_must_be_explicitly_allowlisted(monkeypatch):
    monkeypatch.setenv("TIER_ONE_MARKET_DATA_URL", "http://169.254.169.254")
    monkeypatch.setenv("TIER_ONE_ALLOWED_UPSTREAM_HOSTS", "market.example")

    result = TierOneUpstreamAdapter(Session()).read_panel("markets", "corr-6")

    assert result.status == "UNAVAILABLE"
    assert result.reason == "TIER_ONE_MARKET_DATA_URL_HOST_NOT_ALLOWED"
