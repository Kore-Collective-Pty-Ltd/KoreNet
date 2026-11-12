"""Enhancement #34/#35 — Azure Key Vault / Managed HSM signing backend.

Wires an **HSM-backed asymmetric signing key** (a Premium Key Vault EC-HSM /
RSA-HSM key, or an Azure Managed HSM key) into a
:class:`~korenet_infrastructure.sovereign_crypto_core.crypto_agility.CryptoAgilityRegistry`
slot via :class:`DelegatedSigningProvider`, **without changing any call site**.

Design contract (matches ``DelegatedSigningProvider``):
  * The backend only moves a **digest in** and a **signature out** — the private
    key material never leaves the HSM.
  * Every unconfigured path **fails closed** (``ProviderNotWiredError``): missing
    Azure SDK, missing credential, missing/unknown key reference, or a backend
    that returns no signature. It never fabricates a signature.
  * No secrets are inlined. The Key Vault / Managed HSM key **identifier URL** is
    supplied by an injected resolver (prod: from env / Key Vault via Workload
    Identity), exactly like the symmetric ``HmacSha256Provider`` key resolver.

Algorithm support (what Premium Key Vault + Managed HSM can actually do today):
  * ``ES256`` / ``ES384`` / ``ES512`` — ECDSA over EC-HSM P-256 / P-384 / P-521.
  * ``PS256`` / ``PS384`` / ``PS512`` — RSA-PSS over RSA-HSM.
  * ``RS256`` / ``RS384`` / ``RS512`` — RSA PKCS#1 v1.5 over RSA-HSM.
Ed25519/EdDSA is Managed-HSM-only and handled by the classical ``Ed25519Provider``
when its resolver is HSM-backed; post-quantum (Dilithium/Falcon) has no Azure GA
backend and therefore stays a fail-closed ``UnwiredProvider`` slot by design.

Prod wiring (no secrets in code)::

    import os
    from korenet_infrastructure.sovereign_crypto_core.hsm_backend import (
        AzureKeyVaultSigningBackend, wire_azure_kv_signing,
    )

    backend = AzureKeyVaultSigningBackend(
        signature_algorithm="ES256",
        # e.g. https://kv-korenet-cjyr25pvnbxgm.vault.azure.net/keys/lick-sign/<ver>
        key_url_resolver=lambda kid: os.environ[f"KORENET_HSM_KEY_URL_{kid.upper()}"],
    )
    wire_azure_kv_signing(registry, backend=backend)   # registers slot "ES256"
"""

from __future__ import annotations

import hashlib
from typing import Callable, Dict, Optional

from .crypto_agility import AlgorithmClass, CryptoAgilityRegistry, DelegatedSigningProvider
from .errors import ProviderNotWiredError, SignatureVerificationError

# Signature algorithm -> hash constructor. This is the exact set Azure Key Vault
# (Premium, HSM-backed) and Managed HSM support for the ``sign``/``verify``
# operations. Anything outside this set fails closed.
_ALG_HASH: Dict[str, str] = {
    "ES256": "sha256",
    "ES384": "sha384",
    "ES512": "sha512",
    "PS256": "sha256",
    "PS384": "sha384",
    "PS512": "sha512",
    "RS256": "sha256",
    "RS384": "sha384",
    "RS512": "sha512",
}


class AzureKeyVaultSigningBackend:
    """HSM-backed sign/verify backend for a crypto-agility slot.

    Conforms to the ``DelegatedSigningProvider`` backend protocol:
    ``sign(data, *, key_id) -> bytes`` and
    ``verify(data, signature, *, key_id) -> bool``.

    Parameters
    ----------
    signature_algorithm:
        One of the keys in :data:`_ALG_HASH` (e.g. ``"ES256"``). Doubles as the
        registry slot id when wired via :func:`wire_azure_kv_signing`.
    key_url_resolver:
        ``key_id -> str`` returning the full Key Vault / Managed HSM **key
        identifier URL** for that logical key id. Preferred (multi-key) form.
    key_url:
        A single fixed key identifier URL used for every ``key_id`` (the
        ``key_id`` argument is then advisory only). Provide this *or*
        ``key_url_resolver`` — at least one is required or construction fails
        closed.
    credential:
        An injected Azure token credential. If omitted, a lazily-constructed
        ``DefaultAzureCredential`` (Workload Identity in-cluster) is used.
    client_factory:
        ``key_url -> client`` returning an object exposing
        ``sign(alg, digest)`` (result has ``.signature``) and
        ``verify(alg, digest, signature)`` (result has ``.is_valid``). Used for
        dependency injection in tests; in production the default factory builds a
        real ``azure.keyvault.keys.crypto.CryptographyClient`` adapter.
    """

    def __init__(
        self,
        *,
        signature_algorithm: str = "ES256",
        key_url_resolver: Optional[Callable[[str], str]] = None,
        key_url: Optional[str] = None,
        credential: object = None,
        client_factory: Optional[Callable[[str], object]] = None,
    ) -> None:
        alg = (signature_algorithm or "").upper()
        if alg not in _ALG_HASH:
            raise ProviderNotWiredError(
                f"unsupported HSM signature algorithm '{signature_algorithm}'; "
                f"supported: {', '.join(sorted(_ALG_HASH))}"
            )
        if key_url_resolver is None and not key_url:
            raise ProviderNotWiredError(
                "AzureKeyVaultSigningBackend requires a key_url_resolver or a "
                "fixed key_url; refusing to sign without an HSM key reference"
            )
        self.signature_algorithm = alg
        self.algorithm_class = AlgorithmClass.CLASSICAL
        self._hash = _ALG_HASH[alg]
        self._resolver = key_url_resolver
        self._fixed_url = key_url
        self._credential = credential
        self._client_factory = client_factory
        self._clients: Dict[str, object] = {}

    # -- key + client resolution -------------------------------------------
    def _key_url(self, key_id: str) -> str:
        if self._resolver is not None:
            url = self._resolver(key_id)
            if not url:
                raise ProviderNotWiredError(
                    f"no HSM key URL resolved for key_id '{key_id}'"
                )
            return str(url)
        # _fixed_url is guaranteed set by __init__ when resolver is None.
        return str(self._fixed_url)

    def _client(self, key_id: str) -> object:
        url = self._key_url(key_id)
        cached = self._clients.get(url)
        if cached is not None:
            return cached
        factory = self._client_factory or self._build_real_client
        client = factory(url)
        if client is None:
            raise ProviderNotWiredError(
                f"HSM crypto client could not be constructed for '{url}'"
            )
        self._clients[url] = client
        return client

    def _build_real_client(self, key_url: str) -> object:
        """Build a real Azure Key Vault / Managed HSM crypto client adapter.

        Lazily imports the Azure SDK so the module has no hard dependency; an
        unavailable SDK is a fail-closed condition, never a fabricated signature.
        """
        try:
            from azure.keyvault.keys.crypto import (  # type: ignore
                CryptographyClient,
                SignatureAlgorithm,
            )
        except Exception as exc:  # noqa: BLE001 - surfaced, never swallowed
            raise ProviderNotWiredError(
                "azure-keyvault-keys is not importable; HSM signing backend "
                f"unavailable: {exc}"
            ) from exc

        credential = self._credential
        if credential is None:
            try:
                from azure.identity import DefaultAzureCredential  # type: ignore
            except Exception as exc:  # noqa: BLE001
                raise ProviderNotWiredError(
                    f"azure-identity is not importable: {exc}"
                ) from exc
            credential = DefaultAzureCredential()
            self._credential = credential

        try:
            alg_enum = SignatureAlgorithm(self.signature_algorithm)
        except Exception as exc:  # noqa: BLE001
            raise ProviderNotWiredError(
                f"algorithm '{self.signature_algorithm}' not supported by the "
                f"installed azure-keyvault-keys: {exc}"
            ) from exc

        client = CryptographyClient(key_url, credential)
        return _AzureCryptoAdapter(client, alg_enum)

    # -- digest ------------------------------------------------------------
    def _digest(self, data: bytes) -> bytes:
        return hashlib.new(self._hash, data).digest()

    # -- DelegatedSigningProvider backend protocol -------------------------
    def sign(self, data: bytes, *, key_id: str) -> bytes:
        client = self._client(key_id)
        result = client.sign(self.signature_algorithm, self._digest(data))
        sig = getattr(result, "signature", None)
        if not isinstance(sig, (bytes, bytearray)) or not sig:
            raise SignatureVerificationError(
                f"HSM backend returned no signature for key_id '{key_id}' "
                f"(algorithm '{self.signature_algorithm}')"
            )
        return bytes(sig)

    def verify(self, data: bytes, signature: bytes, *, key_id: str) -> bool:
        client = self._client(key_id)
        result = client.verify(self.signature_algorithm, self._digest(data), signature)
        return bool(getattr(result, "is_valid", False))


class _AzureCryptoAdapter:
    """Adapts an Azure ``CryptographyClient`` to the string-algorithm backend
    protocol used above (uniform for real + injected fake clients)."""

    def __init__(self, client: object, algorithm_enum: object) -> None:
        self._client = client
        self._alg = algorithm_enum

    def sign(self, algorithm: str, digest: bytes) -> object:  # noqa: ARG002
        return self._client.sign(self._alg, digest)  # type: ignore[attr-defined]

    def verify(self, algorithm: str, digest: bytes, signature: bytes) -> object:  # noqa: ARG002, E501
        return self._client.verify(self._alg, digest, signature)  # type: ignore[attr-defined]


def wire_azure_kv_signing(
    registry: CryptoAgilityRegistry,
    *,
    backend: AzureKeyVaultSigningBackend,
    algorithm: Optional[str] = None,
    algorithm_class: AlgorithmClass = AlgorithmClass.CLASSICAL,
) -> DelegatedSigningProvider:
    """Wire an :class:`AzureKeyVaultSigningBackend` into ``registry``.

    The slot id defaults to the backend's ``signature_algorithm`` (e.g.
    ``"ES256"``). Refuses to overwrite an already-real provider (delegates to
    ``CryptoAgilityRegistry.wire_pqc_backend`` which enforces that). Returns the
    created :class:`DelegatedSigningProvider`.
    """
    slot = algorithm or backend.signature_algorithm
    return registry.wire_pqc_backend(slot, backend, algorithm_class=algorithm_class)
