"""Tests for the KoreNet FNB bank-facing node.

Inline module purge (see services/fnb-agent-node/tests for why a conftest purge
does not work here): sibling services share top-level ``app.py`` / ``config.py``
module names and the first suite to import wins.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import sys

for _name in (
    "app",
    "config",
    "eventbus",
    "peer",
    "probe",
    "schemas",
    "shadow_ledger",
    "states",
    "handshake",
    "readiness",
):
    sys.modules.pop(_name, None)

SERVICE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
while SERVICE_DIR in sys.path:
    sys.path.remove(SERVICE_DIR)
sys.path.insert(0, SERVICE_DIR)

import peer as peer_module  # noqa: E402
import pytest  # noqa: E402


def _build(**overrides):
    keys = (
        "FNB_ENVIRONMENT",
        "KORENET_REGION",
        "FNB_API_BASE",
        "FNB_INBOUND_HOST",
        "FNB_CALLBACK_SECRET",
        "FNB_CREDENTIAL_REFERENCE",
        "FNB_CERTIFICATE_REFERENCE",
        "FNB_AGENT_NODE_URL",
        "FNB_BANK_NODE_ENABLED",
        "FNB_PRODUCTION_ENABLED",
    )
    saved = {k: os.environ.get(k) for k in keys}
    for k in keys:
        os.environ.pop(k, None)
    os.environ.update(
        {
            "FNB_ENVIRONMENT": "production",
            "KORENET_REGION": "southafricanorth",
            **overrides,
        }
    )
    try:
        return peer_module.load_peer_config()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


_FULLY_PROVISIONED = {
    "FNB_API_BASE": "https://api.fnb.co.za",
    "FNB_INBOUND_HOST": "fnb.korenet.cloud",
    "FNB_CALLBACK_SECRET": "a-real-issued-secret",
    "FNB_CREDENTIAL_REFERENCE": "FNB-CLIENT-ID",
    "FNB_CERTIFICATE_REFERENCE": "FNB-TRANSPORT-CERT-PFX",
}


# ---------------------------------------------------------------- state
def test_bare_node_is_endpoint_pending():
    assert _build().state() == "ENDPOINT_PENDING"


def test_endpoint_without_credentials_is_credential_pending():
    assert _build(FNB_API_BASE="https://api.fnb.co.za").state() == "CREDENTIAL_PENDING"


def test_disabled_node_is_not_configured():
    assert (
        _build(FNB_BANK_NODE_ENABLED="false", **_FULLY_PROVISIONED).state()
        == "NOT_CONFIGURED"
    )


def test_provisioned_but_unactivated_node_is_configured_not_reachable():
    """Having credentials is not the same as being live. The activation gate is
    a separate, deliberate act."""
    assert _build(**_FULLY_PROVISIONED).state() == "CONFIGURED"


def test_activation_moves_state_forward_without_a_source_change():
    cfg = _build(FNB_PRODUCTION_ENABLED="true", **_FULLY_PROVISIONED)
    assert cfg.state() == "BANK_AGENT_REACHABLE"
    assert cfg.unmet_requirements() == []


# ---------------------------------------------------------------- fail-closed
def test_inbound_is_closed_without_a_callback_secret():
    """Accepting unauthenticated callbacks would let anyone who can reach the pod
    inject a transaction into the shadow ledger."""
    cfg = _build(
        FNB_API_BASE="https://api.fnb.co.za", FNB_INBOUND_HOST="fnb.korenet.cloud"
    )
    assert cfg.inbound_ready is False
    assert any("callback secret" in g for g in cfg.unmet_requirements())


def test_inbound_is_closed_without_an_inbound_host():
    cfg = _build(FNB_API_BASE="https://api.fnb.co.za", FNB_CALLBACK_SECRET="s")
    assert cfg.inbound_ready is False


def test_inbound_opens_only_when_fully_provisioned():
    assert _build(**_FULLY_PROVISIONED).inbound_ready is True


def test_no_endpoint_is_defaulted_to_a_plausible_guess():
    """The estate previously carried an unverified api.fnb.co.za OAuth URL as a
    code default and it became treated as fact. Absent must stay absent."""
    cfg = _build()
    assert cfg.endpoint == ""
    assert cfg.public_descriptor()["outbound"]["endpoint"] is None


def test_incomplete_descriptor_raises_rather_than_half_populating():
    with pytest.raises(peer_module.PeerDescriptorIncomplete):
        _build().require_complete()


def test_complete_descriptor_does_not_raise():
    _build(**_FULLY_PROVISIONED).require_complete()


# ---------------------------------------------------------------- disclosure
def test_descriptor_never_exposes_the_callback_secret():
    cfg = _build(**_FULLY_PROVISIONED)
    blob = str(cfg.public_descriptor())
    assert "a-real-issued-secret" not in blob


def test_descriptor_exposes_only_a_secret_fingerprint():
    cfg = _build(**_FULLY_PROVISIONED)
    fingerprint = cfg.public_descriptor()["inbound"]["secretFingerprint"]
    assert fingerprint and len(fingerprint) == 12
    assert fingerprint != "a-real-issued-secret"


def test_descriptor_reports_references_not_values():
    refs = _build(**_FULLY_PROVISIONED).public_descriptor()["references"]
    assert refs["credential"] == "FNB-CLIENT-ID"
    assert refs["keyVault"] == "koreconfigsa"


# ---------------------------------------------------------------- signature
def _signature(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_hmac_signature_round_trips():
    body = b'{"amount":"1.00"}'
    secret = "shared"
    assert hmac.compare_digest(_signature(body, secret), _signature(body, secret))


def test_hmac_signature_changes_when_body_changes():
    secret = "shared"
    assert _signature(b'{"amount":"1.00"}', secret) != _signature(
        b'{"amount":"1000000.00"}', secret
    )


def test_hmac_signature_changes_when_secret_changes():
    body = b"{}"
    assert _signature(body, "a") != _signature(body, "b")


# ---------------------------------------------------------------- url safety
@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.invalid/x",
        "data:text/plain,hello",
        "gopher://example.invalid",
    ],
)
def test_non_http_schemes_are_refused(url):
    """urlopen honours file:// and friends, so a config value could otherwise make
    the node read a local path and forward its contents."""
    with pytest.raises(peer_module.UnsafePeerUrlError):
        peer_module.validate_http_url(url, field="FNB_AGENT_NODE_URL")


def test_url_without_a_host_is_refused():
    with pytest.raises(peer_module.UnsafePeerUrlError):
        peer_module.validate_http_url("http:///nohost", field="FNB_AGENT_NODE_URL")


@pytest.mark.parametrize(
    "url",
    [
        "http://fnb-agent-node.korenet.svc.cluster.local:8080",
        "https://example.internal/api",
    ],
)
def test_http_and_https_are_permitted(url):
    assert peer_module.validate_http_url(url, field="x") == url.rstrip("/")


def test_empty_url_is_passed_through_not_rejected():
    """An unset URL is an absent-configuration case reported by unmetRequirements,
    not a scheme violation."""
    assert peer_module.validate_http_url("", field="x") == ""


def test_config_load_refuses_an_unsafe_agent_node_url():
    with pytest.raises(peer_module.UnsafePeerUrlError):
        _build(FNB_AGENT_NODE_URL="file:///etc/passwd")
