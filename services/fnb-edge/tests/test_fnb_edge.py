"""Fail-closed guarantees for the FNB sovereign edge.

The edge sits on a money path, so the property that matters most is negative:
without provisioned transport credentials it must REFUSE, and a refusal must
never be mistakable for a bank response.
"""

from __future__ import annotations

import base64
import os
import sys

import pytest
from fastapi.testclient import TestClient

SERVICE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# services/ siblings each own a top-level config.py / app.py. In a combined pytest
# session the first suite to import wins, so purge and re-prepend before ours.
for _name in ("app", "config", "eventbus", "fnb_client", "fnb_qa_client", "fnb_transport", "qa_calendar"):
    sys.modules.pop(_name, None)
while SERVICE_DIR in sys.path:
    sys.path.remove(SERVICE_DIR)
sys.path.insert(0, SERVICE_DIR)

import app as edge_app  # noqa: E402
from config import QA_ONLY_HOST, FnbEdgeConfig, load_config  # noqa: E402
from fnb_client import FnbClient, FnbUpstreamError  # noqa: E402
from fnb_transport import FnbTransportError, materialise_client_certificate  # noqa: E402


def _config(**overrides) -> FnbEdgeConfig:
    base = dict(
        client_id="",
        client_secret="",
        transport_cert_pfx_base64="",
        transport_cert_password="",
        trusted_topology=False,
        ap_number="",
        api_base="https://api.fnb.co.za",
        auth_url="https://api.fnb.co.za/oauth2/token",
        timeout_s=5.0,
    )
    base.update(overrides)
    return FnbEdgeConfig(**base)


# -- transport gate mirrors the .NET resolver ------------------------------
def test_no_credentials_means_not_configured():
    assert _config().transport_configured is False


def test_certificate_alone_satisfies_transport():
    assert _config(transport_cert_pfx_base64="TUlJ").transport_configured is True


def test_trusted_topology_requires_both_flag_and_ap_number():
    assert _config(trusted_topology=True).transport_configured is False
    assert _config(ap_number="AS65000").transport_configured is False
    assert _config(trusted_topology=True, ap_number="AS65000").transport_configured is True


def test_ready_requires_transport_and_oauth():
    transport_only = _config(transport_cert_pfx_base64="TUlJ")
    assert transport_only.ready is False
    assert transport_only.oauth_credentials_present is False

    full = _config(transport_cert_pfx_base64="TUlJ", client_id="id", client_secret="sec")
    assert full.ready is True
    assert full.unmet_requirements() == []


def test_unmet_requirements_never_leak_secret_values():
    cfg = _config(transport_cert_pfx_base64="", client_secret="super-secret-value")
    joined = " ".join(cfg.unmet_requirements())
    assert "super-secret-value" not in joined


# -- client refuses before touching the network ----------------------------
class _ExplodingClient:
    def request(self, *args, **kwargs):  # pragma: no cover - must never run
        raise AssertionError("network must not be touched when failing closed")

    def post(self, *args, **kwargs):  # pragma: no cover - must never run
        raise AssertionError("network must not be touched when failing closed")


def test_forward_refuses_without_transport_and_makes_no_call():
    client = FnbClient(_config(client_id="id", client_secret="sec"), client=_ExplodingClient())
    with pytest.raises(FnbTransportError):
        client.forward("POST", "payments/v1/transfer", correlation_id="c-1")


def test_forward_refuses_without_oauth_and_makes_no_call():
    client = FnbClient(
        _config(transport_cert_pfx_base64="TUlJ"), client=_ExplodingClient()
    )
    with pytest.raises(FnbUpstreamError):
        client.forward("POST", "payments/v1/transfer", correlation_id="c-1")


# -- corrupt certificate must not downgrade to plain TLS -------------------
def test_corrupt_base64_raises_rather_than_downgrading():
    with pytest.raises(FnbTransportError):
        materialise_client_certificate(_config(transport_cert_pfx_base64="not-base64!!"))


def test_valid_base64_but_not_pkcs12_raises():
    payload = base64.b64encode(b"definitely not a pkcs12 bundle").decode()
    with pytest.raises(FnbTransportError):
        materialise_client_certificate(_config(transport_cert_pfx_base64=payload))


# -- HTTP surface ----------------------------------------------------------
def test_health_is_up_even_when_unprovisioned():
    edge_app._config = _config()
    response = TestClient(edge_app.app).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_readyz_fails_closed_and_names_the_gaps():
    edge_app._config = _config()
    response = TestClient(edge_app.app).get("/readyz")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not-ready"
    assert body["transportConfigured"] is False
    assert body["transportMode"] == "none"
    assert body["unmetRequirements"]


def test_proxy_refuses_with_503_and_marks_not_forwarded():
    edge_app._config = _config()
    edge_app._client = FnbClient(edge_app._config, client=_ExplodingClient())
    response = TestClient(edge_app.app).post(
        "/api/v1/fnb/payments/v1/transfer",
        json={"amount": "25000000.00"},
        headers={"X-Correlation-Id": "corr-abc"},
    )
    assert response.status_code == 503
    body = response.json()
    assert body["error"] == "FNB_EDGE_TRANSPORT_NOT_PROVISIONED"
    assert body["forwarded"] is False
    assert body["correlationId"] == "corr-abc"
    # a refusal must never look like a settled transfer
    assert "transferId" not in body
    assert "status" not in body


def test_load_config_defaults_are_failclosed(monkeypatch):
    for name in (
        "FNB_CLIENT_ID",
        "FNB_CLIENT_SECRET",
        "FNB_TRANSPORT_CERT_PFX_BASE64",
        "FNB_TRUSTED_TOPOLOGY",
        "KORENET_AP_NUMBER",
    ):
        monkeypatch.delenv(name, raising=False)
    cfg = load_config()
    assert cfg.ready is False
    assert cfg.transport_configured is False


# -- QA-host guard ---------------------------------------------------------
# The FNB-CLIENT-* and fnb-qa-* Key Vault entries are byte-identical, so a rail left
# on the QA host sends what we believe are production credentials to the sandbox.
def _qa_hosted(**overrides) -> FnbEdgeConfig:
    base = dict(
        client_id="id",
        client_secret="secret",
        transport_cert_pfx_base64="pfx",
        api_base=f"https://{QA_ONLY_HOST}/apigateway",
        auth_url=f"https://{QA_ONLY_HOST}/apigateway/oauth2/token/v2",
    )
    base.update(overrides)
    return _config(**base)


def test_fully_provisioned_edge_is_not_ready_while_pointed_at_the_qa_host():
    cfg = _qa_hosted()
    assert cfg.transport_configured is True
    assert cfg.oauth_credentials_present is True
    assert cfg.points_at_qa_host is True
    assert cfg.ready is False
    assert any(QA_ONLY_HOST in gap for gap in cfg.unmet_requirements())


def test_written_confirmation_from_fnb_releases_the_qa_host_gate():
    cfg = _qa_hosted(host_confirmed_production=True)
    assert cfg.points_at_qa_host is True
    assert cfg.unmet_requirements() == []
    assert cfg.ready is True


def test_a_non_qa_host_needs_no_confirmation():
    cfg = _qa_hosted(
        api_base="https://api.fnb.co.za/apigateway",
        auth_url="https://api.fnb.co.za/apigateway/oauth2/token/v2",
    )
    assert cfg.points_at_qa_host is False
    assert cfg.ready is True


def test_auth_url_left_on_qa_is_caught_even_when_the_api_base_looks_production():
    cfg = _qa_hosted(api_base="https://api.fnb.co.za/apigateway")
    assert cfg.points_at_qa_host is True
    assert cfg.ready is False


def test_the_shipped_default_host_trips_the_guard(monkeypatch):
    for name in ("FNB_API_BASE", "FNB_AUTH_URL", "FNB_HOST_CONFIRMED_PRODUCTION"):
        monkeypatch.delenv(name, raising=False)
    cfg = load_config()
    assert cfg.points_at_qa_host is True
    assert cfg.host_confirmed_production is False


def test_qa_host_gap_names_the_remedy_without_leaking_credentials():
    gap = next(g for g in _qa_hosted().unmet_requirements() if QA_ONLY_HOST in g)
    assert "FNB_HOST_CONFIRMED_PRODUCTION" in gap
    assert "secret" not in gap
    assert "pfx" not in gap
