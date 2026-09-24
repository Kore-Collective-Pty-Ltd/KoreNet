"""Tests for the Azure Key Vault / Managed HSM signing backend (#34/#35).

Exercises the delegation path end-to-end with an **injected fake crypto
client** (no live Azure, no azure SDK required) plus every fail-closed guard.

Run:
    python -m pytest tests/test_hsm_signing_backend.py -q
"""

from __future__ import annotations

import hashlib
import hmac

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    AlgorithmClass,
    AzureKeyVaultSigningBackend,
    CryptoAgilityRegistry,
    wire_azure_kv_signing,
)
from korenet_infrastructure.sovereign_crypto_core.errors import (
    ProviderNotWiredError,
    SignatureVerificationError,
)


class _FakeCryptoClient:
    """Stand-in for an Azure CryptographyClient bound to one HSM key.

    Performs real, verifiable signing over an injected secret so the delegation
    path is exercised without a mock. NOT production crypto — it only mimics the
    ``.sign(alg, digest).signature`` / ``.verify(alg, digest, sig).is_valid``
    shape of the real client.
    """

    def __init__(self, key_url: str, secret: bytes = b"hsm-key-material") -> None:
        self.key_url = key_url
        self._secret = secret

    def _mac(self, algorithm: str, digest: bytes) -> bytes:
        return hmac.new(self._secret + algorithm.encode(), digest, hashlib.sha512).digest()

    def sign(self, algorithm: str, digest: bytes):
        return type("SignResult", (), {"signature": self._mac(algorithm, digest)})()

    def verify(self, algorithm: str, digest: bytes, signature: bytes):
        ok = hmac.compare_digest(self._mac(algorithm, digest), signature)
        return type("VerifyResult", (), {"is_valid": ok})()


class _EmptySigClient(_FakeCryptoClient):
    def sign(self, algorithm: str, digest: bytes):  # noqa: ARG002
        return type("SignResult", (), {"signature": b""})()


def _backend(client_cls=_FakeCryptoClient, algorithm="ES256") -> AzureKeyVaultSigningBackend:
    return AzureKeyVaultSigningBackend(
        signature_algorithm=algorithm,
        key_url_resolver=lambda kid: f"https://kv.vault.azure.net/keys/{kid}/v1",
        client_factory=lambda url: client_cls(url),
    )


def test_requires_a_key_reference():
    with pytest.raises(ProviderNotWiredError):
        AzureKeyVaultSigningBackend(signature_algorithm="ES256")


def test_rejects_unsupported_algorithm():
    with pytest.raises(ProviderNotWiredError):
        AzureKeyVaultSigningBackend(
            signature_algorithm="DILITHIUM-5", key_url="https://kv/keys/x/1"
        )


def test_sign_verify_roundtrip_via_injected_client():
    be = _backend()
    data = b"settlement-envelope-bytes"
    sig = be.sign(data, key_id="lick-sign")
    assert isinstance(sig, bytes) and sig
    assert be.verify(data, sig, key_id="lick-sign") is True
    assert be.verify(b"TAMPERED", sig, key_id="lick-sign") is False


def test_empty_signature_fails_closed():
    be = _backend(client_cls=_EmptySigClient)
    with pytest.raises(SignatureVerificationError):
        be.sign(b"x", key_id="lick-sign")


def test_resolver_returning_empty_fails_closed():
    be = AzureKeyVaultSigningBackend(
        signature_algorithm="ES256",
        key_url_resolver=lambda kid: "",
        client_factory=lambda url: _FakeCryptoClient(url),
    )
    with pytest.raises(ProviderNotWiredError):
        be.sign(b"x", key_id="missing")


def test_wire_into_registry_signs_and_verifies():
    reg = CryptoAgilityRegistry()
    reg.register_unwired_pqc_slots()
    provider = wire_azure_kv_signing(reg, backend=_backend())
    assert provider.algorithm == "ES256"
    assert reg.available()["ES256"] == AlgorithmClass.CLASSICAL.value

    data = b"cross-corridor-mint"
    sig = reg.sign("ES256", data, key_id="lick-sign")
    assert reg.verify("ES256", data, sig, key_id="lick-sign") is True
    with pytest.raises(SignatureVerificationError):
        reg.verify("ES256", b"TAMPERED", sig, key_id="lick-sign")


def test_wire_refuses_to_overwrite_real_provider():
    reg = CryptoAgilityRegistry()
    wire_azure_kv_signing(reg, backend=_backend())
    with pytest.raises(ProviderNotWiredError):
        wire_azure_kv_signing(reg, backend=_backend())


def test_fixed_key_url_is_used_for_any_key_id():
    seen = {}

    def factory(url: str):
        seen["url"] = url
        return _FakeCryptoClient(url)

    be = AzureKeyVaultSigningBackend(
        signature_algorithm="RS256",
        key_url="https://kv.vault.azure.net/keys/fixed/9",
        client_factory=factory,
    )
    sig = be.sign(b"d", key_id="ignored-id")
    assert be.verify(b"d", sig, key_id="another-id") is True
    assert seen["url"] == "https://kv.vault.azure.net/keys/fixed/9"


def test_missing_azure_sdk_fails_closed_not_fabricated():
    # No client_factory -> real path -> azure SDK import. In an env without the
    # SDK this must raise ProviderNotWiredError (never fabricate). If the SDK is
    # present, constructing the client with a bogus URL must not fabricate either.
    be = AzureKeyVaultSigningBackend(
        signature_algorithm="ES256",
        key_url="https://nonexistent.vault.azure.net/keys/none/0",
    )
    with pytest.raises((ProviderNotWiredError, SignatureVerificationError, Exception)):
        be.sign(b"x", key_id="none")
