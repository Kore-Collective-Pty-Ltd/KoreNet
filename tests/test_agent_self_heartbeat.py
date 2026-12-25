"""Tests for the shared fleet agent self-heartbeat emitter."""

import base64
import hashlib
import hmac
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.shared.agent_self_heartbeat import (  # noqa: E402
    AgentHeartbeatConfig,
    HeartbeatConfigurationError,
    decode_lick_key,
    emit_once,
    heartbeat_envelope,
    lick_headers_for_empty_body,
)


def test_lick_empty_body_signature_matches_dotnet_canonical_contract():
    key_bytes = b"0123456789abcdef0123456789abcdef"
    key = base64.b64encode(key_bytes).decode()
    headers = lick_headers_for_empty_body(key, "agent-test", timestamp=1234567890)
    expected = hmac.new(key_bytes, b"\n1234567890", hashlib.sha256).hexdigest()
    assert headers == {
        "x-lick-sig": expected,
        "x-lick-ts": "1234567890",
        "x-lick-agent": "agent-test",
    }


def test_decode_lick_key_accepts_hex_bootstrap_shape():
    assert decode_lick_key("0x0102ff") == b"\x01\x02\xff"


def test_decode_lick_key_accepts_plain_hex_key_vault_shape():
    assert decode_lick_key("00" * 32) == b"\x00" * 32


def test_environment_config_uses_agent_identity_without_secret_exposure():
    key = base64.b64encode(b"k" * 32).decode()
    cfg = AgentHeartbeatConfig.from_environment(
        {
            "FLEET_AGENT_ID": "agent-test",
            "KORE_LICK_HMAC_KEY": key,
            "KORENET_API_BASE": "http://korenet-api:8080/",
        }
    )
    assert cfg.agent_id == "agent-test"
    assert cfg.api_base == "http://korenet-api:8080"
    cfg.validate()


def test_envelope_is_self_reported_and_never_synthetic():
    cfg = AgentHeartbeatConfig(agent_id="agent-test", lick_key="not-needed")
    envelope = heartbeat_envelope(cfg, "corr-1")
    assert envelope["agentId"] == "agent-test"
    assert envelope["source"] == "agent-self:agent-test"
    assert envelope["correlationId"] == "corr-1"
    assert "synthetic" not in envelope


def test_config_fails_closed_without_agent_identity_or_auth():
    try:
        AgentHeartbeatConfig(agent_id="").validate()
    except HeartbeatConfigurationError as exc:
        assert "AGENT_ID" in str(exc)
    else:
        raise AssertionError("missing agent identity must fail closed")


def test_environment_prefers_dedicated_and_bond_heartbeat_bus_wiring():
    cfg = AgentHeartbeatConfig.from_environment(
        {
            "FLEET_AGENT_ID": "agent-test",
            "FLEET_HEARTBEAT_SERVICEBUS_CONNECTION_STRING": "Endpoint=sb://dedicated.example/;SharedAccessKeyName=x;SharedAccessKey=y",
            "AZURE_SERVICEBUS_BOND_CONNECTION_STRING": "Endpoint=sb://bond.example/;SharedAccessKeyName=x;SharedAccessKey=y",
            "SERVICEBUS_CONNECTION_STRING": "Endpoint=sb://legacy.example/;SharedAccessKeyName=x;SharedAccessKey=y",
        }
    )
    assert "dedicated.example" in cfg.servicebus_connection_string

    cfg = AgentHeartbeatConfig.from_environment(
        {
            "FLEET_AGENT_ID": "agent-test",
            "AZURE_SERVICEBUS_BOND_CONNECTION_STRING": "Endpoint=sb://bond.example/;SharedAccessKeyName=x;SharedAccessKey=y",
            "SERVICEBUS_CONNECTION_STRING": "Endpoint=sb://legacy.example/;SharedAccessKeyName=x;SharedAccessKey=y",
        }
    )
    assert "bond.example" in cfg.servicebus_connection_string


def test_keyvault_reference_satisfies_http_auth_configuration():
    cfg = AgentHeartbeatConfig.from_environment(
        {
            "FLEET_AGENT_ID": "agent-test",
            "FLEET_LICK_KEYVAULT_SECRET_NAME": "fleet-agent-test-lick-hmac-key",
            "AZURE_KEYVAULT_URL": "https://example.vault.azure.net/",
        }
    )
    assert cfg.lick_key_vault_secret_name == "fleet-agent-test-lick-hmac-key"
    cfg.validate()


def test_keyvault_reference_without_hydrated_key_refuses_unsigned_emit():
    cfg = AgentHeartbeatConfig.from_environment(
        {
            "FLEET_AGENT_ID": "agent-test",
            "FLEET_LICK_KEYVAULT_SECRET_NAME": "fleet-agent-test-lick-hmac-key",
            "AZURE_KEYVAULT_URL": "https://example.vault.azure.net/",
        }
    )

    try:
        emit_once(cfg)
    except HeartbeatConfigurationError as exc:
        assert "not hydrated" in str(exc)
    else:
        raise AssertionError("an unhydrated key must not emit an unsigned heartbeat")
