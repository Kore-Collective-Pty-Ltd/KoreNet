from __future__ import annotations

import pytest
import requests
from adapters import AdapterError, TierOneUpstreamAdapter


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
