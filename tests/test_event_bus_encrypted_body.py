"""Python consumers can read bodies sealed by KoreNet.Messaging.DefaultMessageEncryptor."""

from __future__ import annotations

import json

import pytest

from korenet_infrastructure.middleware import event_bus_connector

# Produced by .NET System.Security.Cryptography.Aes with the exact
# DefaultMessageEncryptor derivation, using the throwaway key below.
TEST_KEY = "unit-test-only-key"
DOTNET_CIPHERTEXT = (
    "c5G/KXn9jifclutqCksD7RUoWWgqsK2UCFz1tyaq7vgrmuF+kuszXXe0WJlvU1w5"
    "lhaZd2wSUDlGokM11HhRViJhnvC/Yl7ASnoqZ649TT4="
)
EXPECTED = {
    "EventType": "ull.uetr.search",
    "Uetr": "eb6305c9-1f7f-49de-aed0-16487c27b42d",
}


def test_plaintext_json_is_unchanged(monkeypatch) -> None:
    monkeypatch.delenv("MESSAGING_ENCRYPTION_KEY", raising=False)
    assert event_bus_connector._decode_message_body(json.dumps(EXPECTED)) == EXPECTED


def test_dotnet_encrypted_body_is_decrypted(monkeypatch) -> None:
    monkeypatch.setenv("MESSAGING_ENCRYPTION_KEY", TEST_KEY)
    assert event_bus_connector._decode_message_body(DOTNET_CIPHERTEXT) == EXPECTED


def test_encrypted_body_without_key_stays_unparseable(monkeypatch) -> None:
    monkeypatch.delenv("MESSAGING_ENCRYPTION_KEY", raising=False)
    with pytest.raises(json.JSONDecodeError):
        event_bus_connector._decode_message_body(DOTNET_CIPHERTEXT)


def test_wrong_key_stays_unparseable(monkeypatch) -> None:
    monkeypatch.setenv("MESSAGING_ENCRYPTION_KEY", "some-other-key")
    with pytest.raises(json.JSONDecodeError):
        event_bus_connector._decode_message_body(DOTNET_CIPHERTEXT)


def test_garbage_body_stays_unparseable(monkeypatch) -> None:
    monkeypatch.setenv("MESSAGING_ENCRYPTION_KEY", TEST_KEY)
    with pytest.raises(json.JSONDecodeError):
        event_bus_connector._decode_message_body("not json, not base64 !!")
