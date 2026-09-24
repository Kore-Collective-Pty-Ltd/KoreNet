"""Enhancement #34 — PQC crypto-agility framework.

A crypto-agile provider abstraction over every signing surface. The goal is
that algorithms can be swapped (classical -> hybrid -> PQC) without touching
call sites, and that every unwired provider **fails closed** rather than
fabricating a signature (no mocks in production runtime).

Contents:
  * ``AlgorithmClass`` — classical / post-quantum / hybrid taxonomy.
  * ``SigningProvider`` — abstract sign/verify interface (HSM-safe: providers
    may hold key material out of process; this layer only moves bytes/handles).
  * ``HmacSha256Provider`` — a real, symmetric provider using stdlib ``hmac``.
    Used for internal service-to-service / LICK-style envelopes. Real crypto.
  * ``UnwiredProvider`` — a fail-closed placeholder for HSM / PQC slots that
    raises ``ProviderNotWiredError`` until a real provider is registered.
  * ``CryptoAgilityRegistry`` — the single place algorithms are resolved.
"""

from __future__ import annotations

import hashlib
import hmac
from abc import ABC, abstractmethod
from enum import Enum
from typing import Dict, Optional

from .errors import ProviderNotWiredError, SignatureVerificationError


class AlgorithmClass(str, Enum):
    CLASSICAL = "CLASSICAL"
    POST_QUANTUM = "POST_QUANTUM"
    HYBRID = "HYBRID"


class SigningProvider(ABC):
    """Abstract signing surface. Implementations may be HSM- or PQC-backed."""

    #: stable algorithm identifier carried in the SignatureEnvelope
    algorithm: str = ""
    algorithm_class: AlgorithmClass = AlgorithmClass.CLASSICAL

    @abstractmethod
    def sign(self, data: bytes, *, key_id: str) -> bytes:
        """Return a signature over ``data`` for ``key_id``. Fail closed."""

    @abstractmethod
    def verify(self, data: bytes, signature: bytes, *, key_id: str) -> bool:
        """Return True iff ``signature`` is valid over ``data`` for ``key_id``."""


class HmacSha256Provider(SigningProvider):
    """Real symmetric provider (HMAC-SHA256) for internal envelopes.

    Keys are supplied by a resolver (in prod: Key Vault via Workload Identity;
    the resolver is injected, never inlined). If a key cannot be resolved the
    provider fails closed.
    """

    algorithm = "HMAC-SHA256"
    algorithm_class = AlgorithmClass.CLASSICAL

    def __init__(self, key_resolver) -> None:
        if key_resolver is None:
            raise ProviderNotWiredError("HmacSha256Provider requires a key_resolver")
        self._resolve = key_resolver

    def _key(self, key_id: str) -> bytes:
        key = self._resolve(key_id)
        if not key:
            raise ProviderNotWiredError(f"no key material for key_id '{key_id}'")
        return key if isinstance(key, bytes) else str(key).encode("utf-8")

    def sign(self, data: bytes, *, key_id: str) -> bytes:
        # Return the raw MAC; base64 transport encoding is applied by the
        # envelope layer so all providers speak raw bytes uniformly.
        return hmac.new(self._key(key_id), data, hashlib.sha256).digest()

    def verify(self, data: bytes, signature: bytes, *, key_id: str) -> bool:
        expected = self.sign(data, key_id=key_id)
        # constant-time comparison
        return hmac.compare_digest(expected, signature)


class UnwiredProvider(SigningProvider):
    """Fail-closed placeholder for an HSM- or PQC-backed slot.

    Registered so call sites can select ``DILITHIUM-5`` etc. today; any attempt
    to sign/verify before a real provider is wired raises, never fabricates.
    """

    def __init__(self, algorithm: str, algorithm_class: AlgorithmClass) -> None:
        self.algorithm = algorithm
        self.algorithm_class = algorithm_class

    def _refuse(self) -> None:
        raise ProviderNotWiredError(
            f"algorithm '{self.algorithm}' ({self.algorithm_class.value}) has no "
            f"backend wired; refusing to fabricate a signature"
        )

    def sign(self, data: bytes, *, key_id: str) -> bytes:  # noqa: ARG002
        self._refuse()
        raise AssertionError("unreachable")  # pragma: no cover

    def verify(
        self, data: bytes, signature: bytes, *, key_id: str
    ) -> bool:  # noqa: ARG002
        self._refuse()
        raise AssertionError("unreachable")  # pragma: no cover


class Ed25519Provider(SigningProvider):
    """Real classical *asymmetric* provider (Ed25519) via ``cryptography``.

    Complements ``HmacSha256Provider`` (symmetric) so the classical component of
    a hybrid signature can be a public-key signature — the verifier never needs
    the signing key. Key material is supplied by injected resolvers (in prod:
    Key Vault via Workload Identity; the resolvers are injected, never inlined):

      * ``private_key_resolver(key_id) -> bytes | Ed25519PrivateKey`` for signing
      * ``public_key_resolver(key_id)  -> bytes | Ed25519PublicKey``  for verify

    Both raw-byte forms are 32-byte seeds/keys. If only a private-key resolver is
    wired, the public key is derived for verification (useful for self-test).
    Fails closed (``ProviderNotWiredError``) if the backend or key is missing.
    """

    algorithm = "ED25519"
    algorithm_class = AlgorithmClass.CLASSICAL

    def __init__(
        self,
        *,
        private_key_resolver=None,
        public_key_resolver=None,
    ) -> None:
        if private_key_resolver is None and public_key_resolver is None:
            raise ProviderNotWiredError(
                "Ed25519Provider requires a private and/or public key resolver"
            )
        try:  # backend availability is a fail-closed condition, never fabricate
            from cryptography.exceptions import InvalidSignature
            from cryptography.hazmat.primitives.asymmetric.ed25519 import (
                Ed25519PrivateKey,
                Ed25519PublicKey,
            )
        except Exception as exc:  # noqa: BLE001 - surfaced, never swallowed
            raise ProviderNotWiredError(
                f"Ed25519 backend unavailable ('cryptography' not importable): {exc}"
            ) from exc
        self._PrivateKey = Ed25519PrivateKey
        self._PublicKey = Ed25519PublicKey
        self._InvalidSignature = InvalidSignature
        self._priv = private_key_resolver
        self._pub = public_key_resolver

    def _load_private(self, key_id: str):
        if self._priv is None:
            raise ProviderNotWiredError(
                f"Ed25519Provider has no private key resolver for '{key_id}'"
            )
        raw = self._priv(key_id)
        if not raw:
            raise ProviderNotWiredError(
                f"no private key material for key_id '{key_id}'"
            )
        if isinstance(raw, self._PrivateKey):
            return raw
        raw_bytes = raw if isinstance(raw, (bytes, bytearray)) else str(raw).encode()
        try:
            return self._PrivateKey.from_private_bytes(bytes(raw_bytes))
        except Exception as exc:  # noqa: BLE001 - invalid key = fail closed
            raise ProviderNotWiredError(
                f"invalid Ed25519 private key for '{key_id}': {exc}"
            ) from exc

    def _load_public(self, key_id: str):
        if self._pub is not None:
            raw = self._pub(key_id)
            if not raw:
                raise ProviderNotWiredError(
                    f"no public key material for key_id '{key_id}'"
                )
            if isinstance(raw, self._PublicKey):
                return raw
            raw_bytes = (
                raw if isinstance(raw, (bytes, bytearray)) else str(raw).encode()
            )
            try:
                return self._PublicKey.from_public_bytes(bytes(raw_bytes))
            except Exception as exc:  # noqa: BLE001 - invalid key = fail closed
                raise ProviderNotWiredError(
                    f"invalid Ed25519 public key for '{key_id}': {exc}"
                ) from exc
        # No public resolver: derive from the private key (self-verify path).
        return self._load_private(key_id).public_key()

    def sign(self, data: bytes, *, key_id: str) -> bytes:
        return self._load_private(key_id).sign(data)

    def verify(self, data: bytes, signature: bytes, *, key_id: str) -> bool:
        try:
            self._load_public(key_id).verify(signature, data)
            return True
        except self._InvalidSignature:
            return False


class DelegatedSigningProvider(SigningProvider):
    """Real provider that delegates sign/verify to an injected backend.

    This is how an HSM- or PQC-backed engine (e.g. liboqs / ML-DSA, Azure
    Managed HSM) is wired into a slot at runtime *without changing call sites*:
    pass any backend exposing ``sign(data, *, key_id) -> bytes`` and
    ``verify(data, signature, *, key_id) -> bool``. Fails closed if the backend
    is missing or malformed — it never fabricates a signature itself.
    """

    def __init__(
        self, algorithm: str, algorithm_class: AlgorithmClass, backend
    ) -> None:
        if not algorithm:
            raise ProviderNotWiredError(
                "DelegatedSigningProvider requires an algorithm id"
            )
        if backend is None:
            raise ProviderNotWiredError(f"no backend wired for algorithm '{algorithm}'")
        for method in ("sign", "verify"):
            if not callable(getattr(backend, method, None)):
                raise ProviderNotWiredError(
                    f"backend for '{algorithm}' is missing a callable '{method}'"
                )
        self.algorithm = algorithm
        self.algorithm_class = algorithm_class
        self._backend = backend

    def sign(self, data: bytes, *, key_id: str) -> bytes:
        sig = self._backend.sign(data, key_id=key_id)
        if not isinstance(sig, (bytes, bytearray)) or not sig:
            raise SignatureVerificationError(
                f"delegated backend for '{self.algorithm}' returned no signature"
            )
        return bytes(sig)

    def verify(self, data: bytes, signature: bytes, *, key_id: str) -> bool:
        return bool(self._backend.verify(data, signature, key_id=key_id))


# Algorithm identifiers the platform commits to supporting (matches the
# quantum_handshake_engine PQC vocabulary).
PQC_SIGNATURE_ALGORITHMS = ("DILITHIUM-5", "FALCON-1024", "SPHINCS+-256")


class CryptoAgilityRegistry:
    """Single resolution point for signing providers by algorithm id."""

    def __init__(self) -> None:
        self._providers: Dict[str, SigningProvider] = {}

    def register(self, provider: SigningProvider) -> None:
        if not provider.algorithm:
            raise ProviderNotWiredError("provider has no algorithm id")
        self._providers[provider.algorithm] = provider

    def register_unwired_pqc_slots(self) -> None:
        """Pre-register PQC algorithms as fail-closed slots (migration-ready)."""
        for alg in PQC_SIGNATURE_ALGORITHMS:
            self._providers.setdefault(
                alg, UnwiredProvider(alg, AlgorithmClass.POST_QUANTUM)
            )

    def wire_pqc_backend(
        self,
        algorithm: str,
        backend,
        *,
        algorithm_class: AlgorithmClass = AlgorithmClass.POST_QUANTUM,
    ) -> "DelegatedSigningProvider":
        """Wire a real HSM/PQC backend into a fail-closed slot at runtime.

        Turns an ``UnwiredProvider`` (or an absent slot) into a real
        ``DelegatedSigningProvider`` backed by ``backend``. Refuses to overwrite
        an already-real provider so a wired backend can never be silently
        replaced. This is the supported path to bring ML-DSA (Dilithium) etc.
        online once a liboqs/Managed-HSM backend is available — no call site
        changes, and unwired slots keep failing closed until wired.
        """
        existing = self._providers.get(algorithm)
        if existing is not None and not isinstance(existing, UnwiredProvider):
            raise ProviderNotWiredError(
                f"algorithm '{algorithm}' already has a real provider; "
                f"refusing to overwrite it"
            )
        provider = DelegatedSigningProvider(algorithm, algorithm_class, backend)
        self._providers[algorithm] = provider
        return provider

    def get(self, algorithm: str) -> SigningProvider:
        provider = self._providers.get(algorithm)
        if provider is None:
            raise ProviderNotWiredError(f"no provider registered for '{algorithm}'")
        return provider

    def available(self) -> Dict[str, str]:
        return {
            alg: (
                "UNWIRED" if isinstance(p, UnwiredProvider) else p.algorithm_class.value
            )
            for alg, p in self._providers.items()
        }

    def sign(self, algorithm: str, data: bytes, *, key_id: str) -> bytes:
        return self.get(algorithm).sign(data, key_id=key_id)

    def verify(
        self, algorithm: str, data: bytes, signature: bytes, *, key_id: str
    ) -> bool:
        ok = self.get(algorithm).verify(data, signature, key_id=key_id)
        if not ok:
            raise SignatureVerificationError(
                f"signature invalid for algorithm '{algorithm}' key '{key_id}'"
            )
        return True
