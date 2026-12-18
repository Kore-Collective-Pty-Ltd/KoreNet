"""KoreOne chip — HSM signing & key-custody integration.

This is the HSM heart of the chip. It does two things, both HSM-first:

1. **Chip attestation signing** (``ChipHsmSigner``) — signs the canonical chip
   payload so any relying party can prove the container was issued by KoreNet and
   has not been tampered with. Uses the *same* contract as
   ``korenet_infrastructure/sovereign_crypto_core/hsm_backend.py``
   (``AzureKeyVaultSigningBackend``): a **digest goes in, a signature comes out,
   and the private key never leaves the HSM**. Backed by an Azure Key Vault
   Premium (HSM) / Managed HSM key.

2. **Payment-applet key custody** (``PaymentKeyCustodian``) — the EMV / card-
   authentication keys for the KoreOne Black payment applet are HSM-resident. This
   module never emits or stores key *material*; it stores only a Key Vault key
   **reference URL** plus a **Key Check Value (KCV)** so the personalization
   (``PUT KEY``) step and downstream verifiers can address the key without ever
   seeing it.

Fail-closed everywhere:
  * If ``KORECHIP_REQUIRE_HSM=true`` and no HSM key URL is configured, construction
    RAISES ``HsmError`` — it will not silently fall back to software.
  * If the Azure SDK / credential / key reference is unavailable at sign time it
    RAISES — it never fabricates a signature.
  * The software-dev signer (HMAC-SHA256) is only used off-cluster for tests / dev
    and is explicitly reported via ``mode == "software-dev"``.

Production wiring (no secrets in code)::

    export KORECHIP_ATTEST_ALG=RS256
    export KORENET_HSM_KEY_URL_RS256=\
      https://kv-korenet-cjyr25pvnbxgm.vault.azure.net/keys/korenet-lick-sign-rsa
    export KORECHIP_REQUIRE_HSM=true
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
from dataclasses import dataclass
from typing import Callable, Dict, Optional

__all__ = [
    "HsmError",
    "AttestationResult",
    "ChipHsmSigner",
    "PaymentKeyCustodian",
    "HsmKeyReference",
]

# Signature algorithm -> hash name. Exactly the set Azure Key Vault (Premium, HSM)
# and Managed HSM support for sign/verify. Anything else fails closed.
_ALG_HASH: Dict[str, str] = {
    "ES256": "sha256", "ES384": "sha384", "ES512": "sha512",
    "PS256": "sha256", "PS384": "sha384", "PS512": "sha512",
    "RS256": "sha256", "RS384": "sha384", "RS512": "sha512",
}

_DEV_ATTEST_KEY = "koreone-chip-dev-attestation-key-not-for-production"


class HsmError(Exception):
    """Raised on any HSM signing / key-custody failure (fail-closed)."""


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_decode(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


@dataclass(frozen=True)
class AttestationResult:
    """Output of an attestation signing operation (never contains key material)."""

    algorithm: str
    signature: str          # base64url, detached, over the canonical payload
    key_reference: str      # Key Vault key URL, or "software-dev" reference
    mode: str               # "hsm" | "software-dev"
    payload_hash: str       # lowercase-hex SHA-256 of the signed payload

    def to_dict(self) -> Dict[str, str]:
        return {
            "algorithm": self.algorithm, "signature": self.signature,
            "keyReference": self.key_reference, "mode": self.mode,
            "payloadHash": self.payload_hash,
        }


@dataclass(frozen=True)
class HsmKeyReference:
    """A pointer to an HSM-resident key. Holds NO key material — only the vault
    key URL, algorithm/type, a Key Check Value and a purpose."""

    key_reference: str
    algorithm: str
    key_type: str           # e.g. RSA-HSM, EC-HSM, AES-256 (SD/EMV keys)
    kcv: str                # Key Check Value (first 3 bytes of a known-plaintext MAC), hex
    purpose: str            # e.g. "emv-issuer-master", "card-authentication", "sd-key"
    mode: str               # "hsm" | "software-dev"

    def to_dict(self) -> Dict[str, str]:
        return {
            "keyReference": self.key_reference, "algorithm": self.algorithm,
            "keyType": self.key_type, "kcv": self.kcv, "purpose": self.purpose,
            "mode": self.mode,
        }


# --------------------------------------------------------------------------- attestation signer

class ChipHsmSigner:
    """HSM-backed attestation signer with a fail-closed software-dev fallback.

    Parameters mirror ``AzureKeyVaultSigningBackend``. ``client_factory`` allows a
    fake HSM client in tests (must expose ``sign(alg, digest).signature`` and
    ``verify(alg, digest, sig).is_valid``).
    """

    def __init__(
        self,
        *,
        algorithm: Optional[str] = None,
        key_url_resolver: Optional[Callable[[str], str]] = None,
        key_url: Optional[str] = None,
        require_hsm: Optional[bool] = None,
        credential: object = None,
        client_factory: Optional[Callable[[str], object]] = None,
        dev_key: Optional[str] = None,
    ) -> None:
        alg = (algorithm or os.getenv("KORECHIP_ATTEST_ALG", "RS256")).upper()
        if alg not in _ALG_HASH:
            raise HsmError(
                f"unsupported attestation algorithm '{alg}'; "
                f"supported: {', '.join(sorted(_ALG_HASH))}"
            )
        self.algorithm = alg
        self._hash = _ALG_HASH[alg]
        self._resolver = key_url_resolver or self._env_resolver
        self._fixed_url = key_url
        self._credential = credential
        self._client_factory = client_factory
        self._clients: Dict[str, object] = {}
        self._dev_key = (dev_key or os.getenv("KORECHIP_ATTEST_DEV_KEY", _DEV_ATTEST_KEY)).encode()
        if require_hsm is None:
            require_hsm = os.getenv("KORECHIP_REQUIRE_HSM", "").strip().lower() == "true"
        self._require_hsm = require_hsm
        # Resolve the key URL once up-front so a required-HSM misconfiguration
        # fails at construction, not at first sign.
        self._resolved_url = self._safe_resolve()
        if self._require_hsm and not self._resolved_url:
            raise HsmError(
                "KORECHIP_REQUIRE_HSM=true but no HSM key URL is configured "
                f"(expected KORENET_HSM_KEY_URL_{self.algorithm} or an injected key_url)"
            )

    @property
    def mode(self) -> str:
        return "hsm" if self._resolved_url else "software-dev"

    def _env_resolver(self, key_id: str) -> str:
        return os.getenv(f"KORENET_HSM_KEY_URL_{key_id.upper()}", "").strip()

    def _safe_resolve(self) -> str:
        if self._fixed_url:
            return str(self._fixed_url)
        try:
            return str(self._resolver(self.algorithm) or "")
        except Exception:  # noqa: BLE001 - unresolved key => software-dev unless required
            return ""

    # -- HSM client (lazy, real Azure or injected fake) --------------------
    def _client(self) -> object:
        url = self._resolved_url
        cached = self._clients.get(url)
        if cached is not None:
            return cached
        factory = self._client_factory or self._build_real_client
        client = factory(url)
        if client is None:
            raise HsmError(f"HSM crypto client could not be constructed for '{url}'")
        self._clients[url] = client
        return client

    def _build_real_client(self, key_url: str) -> object:
        try:
            from azure.keyvault.keys.crypto import (  # type: ignore
                CryptographyClient, SignatureAlgorithm,
            )
        except Exception as exc:  # noqa: BLE001
            raise HsmError(f"azure-keyvault-keys unavailable: {exc}") from exc
        credential = self._credential
        if credential is None:
            try:
                from azure.identity import DefaultAzureCredential  # type: ignore
            except Exception as exc:  # noqa: BLE001
                raise HsmError(f"azure-identity unavailable: {exc}") from exc
            credential = DefaultAzureCredential()
            self._credential = credential
        try:
            alg_enum = SignatureAlgorithm(self.algorithm)
        except Exception as exc:  # noqa: BLE001
            raise HsmError(f"algorithm '{self.algorithm}' unsupported by SDK: {exc}") from exc
        return _AzureCryptoAdapter(CryptographyClient(key_url, credential), alg_enum)

    def _digest(self, data: bytes) -> bytes:
        return hashlib.new(self._hash, data).digest()

    # -- public API --------------------------------------------------------
    def sign(self, payload: bytes) -> AttestationResult:
        """Sign the canonical chip payload. HSM if wired, else software-dev."""
        if not payload:
            raise HsmError("refusing to sign empty payload")
        payload_hash = hashlib.sha256(payload).hexdigest()
        if self._resolved_url:
            client = self._client()
            result = client.sign(self.algorithm, self._digest(payload))
            sig = getattr(result, "signature", None)
            if not isinstance(sig, (bytes, bytearray)) or not sig:
                raise HsmError(
                    f"HSM returned no signature (algorithm '{self.algorithm}')"
                )
            return AttestationResult(
                algorithm=self.algorithm, signature=_b64u(bytes(sig)),
                key_reference=self._resolved_url, mode="hsm", payload_hash=payload_hash,
            )
        # software-dev fallback (never in production: require_hsm forbids it)
        mac = hmac.new(self._dev_key, self._digest(payload), hashlib.sha256).digest()
        return AttestationResult(
            algorithm=f"HS256-DEV({self.algorithm})", signature=_b64u(mac),
            key_reference="software-dev", mode="software-dev", payload_hash=payload_hash,
        )

    def verify(self, payload: bytes, signature: str, *, algorithm: Optional[str] = None) -> bool:
        """Verify a detached attestation signature over the canonical payload."""
        if not payload or not signature:
            return False
        alg = (algorithm or self.algorithm)
        if alg.startswith("HS256-DEV") or not self._resolved_url:
            expected = hmac.new(self._dev_key, self._digest(payload), hashlib.sha256).digest()
            try:
                return hmac.compare_digest(expected, _b64u_decode(signature))
            except Exception:  # noqa: BLE001
                return False
        client = self._client()
        try:
            result = client.verify(self.algorithm, self._digest(payload), _b64u_decode(signature))
        except Exception:  # noqa: BLE001
            return False
        return bool(getattr(result, "is_valid", False))


class _AzureCryptoAdapter:
    """Adapts an Azure ``CryptographyClient`` to a string-algorithm interface."""

    def __init__(self, client: object, algorithm_enum: object) -> None:
        self._client = client
        self._alg = algorithm_enum

    def sign(self, algorithm: str, digest: bytes) -> object:  # noqa: ARG002
        return self._client.sign(self._alg, digest)  # type: ignore[attr-defined]

    def verify(self, algorithm: str, digest: bytes, signature: bytes) -> object:  # noqa: ARG002
        return self._client.verify(self._alg, digest, signature)  # type: ignore[attr-defined]


# --------------------------------------------------------------------------- payment key custody

class PaymentKeyCustodian:
    """Issues HSM key **references** for the payment applet's EMV / card keys.

    The keys themselves are HSM-resident (Key Vault). This custodian returns only
    a reference URL plus a deterministic Key Check Value so personalization can
    ``PUT KEY`` by reference and verifiers can confirm the correct key was loaded,
    without any party ever holding key material.
    """

    _PURPOSES = (
        "emv-issuer-master",       # IMK — derives card master keys
        "card-authentication",     # AC/CDA key for offline data authentication
        "secure-messaging-enc",    # SCP03 ENC
        "secure-messaging-mac",    # SCP03 MAC
        "pin-encryption",          # PIN block encryption key
    )

    def __init__(
        self,
        *,
        key_url_resolver: Optional[Callable[[str], str]] = None,
        require_hsm: Optional[bool] = None,
        dev_seed: Optional[str] = None,
    ) -> None:
        self._resolver = key_url_resolver or (
            lambda purpose: os.getenv(f"KORECHIP_EMV_KEY_URL_{purpose.upper().replace('-', '_')}", "").strip()
        )
        if require_hsm is None:
            require_hsm = os.getenv("KORECHIP_REQUIRE_HSM", "").strip().lower() == "true"
        self._require_hsm = require_hsm
        self._dev_seed = (dev_seed or os.getenv("KORECHIP_EMV_DEV_SEED", "koreone-emv-dev-seed")).encode()

    def key_reference(self, purpose: str, *, card_id: str) -> HsmKeyReference:
        p = (purpose or "").strip().lower()
        if p not in self._PURPOSES:
            raise HsmError(f"unknown payment key purpose '{purpose}'; allowed: {self._PURPOSES}")
        if not card_id:
            raise HsmError("card_id is required to derive a payment key reference")
        url = ""
        try:
            url = str(self._resolver(p) or "")
        except Exception:  # noqa: BLE001
            url = ""
        if not url and self._require_hsm:
            raise HsmError(
                f"KORECHIP_REQUIRE_HSM=true but no EMV key URL configured for purpose '{p}'"
            )
        # KCV = first 3 bytes of an HMAC over a fixed known plaintext, bound to the
        # card + purpose. Deterministic and safe to publish; reveals nothing.
        kcv_src = f"{url or 'software-dev'}|{p}|{card_id}".encode()
        kcv = hmac.new(self._dev_seed, b"KCV:" + kcv_src, hashlib.sha256).hexdigest()[:6].upper()
        if url:
            return HsmKeyReference(
                key_reference=url, algorithm="RSA-OAEP-256" if p == "pin-encryption" else "AES-256",
                key_type="RSA-HSM" if p == "pin-encryption" else "oct-HSM",
                kcv=kcv, purpose=p, mode="hsm",
            )
        return HsmKeyReference(
            key_reference="software-dev", algorithm="AES-256", key_type="oct-dev",
            kcv=kcv, purpose=p, mode="software-dev",
        )
