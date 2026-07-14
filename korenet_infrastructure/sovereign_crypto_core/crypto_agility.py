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
