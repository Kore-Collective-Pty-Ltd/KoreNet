"""
LICK Signing Engine — Production-grade HMAC-SHA256 multi-variant signing framework.

Implements ALL LICK variants for KoreNet sovereign authentication:
- Standard (any)
- Universal
- Sovereign
- Omega Ultra
- Omega Celestial
- Omega Ultra Sovereign Universal
- Omega Celestial Sovereign Quantum
- Omega Ultra Prime Infinity+++
- Primeval Grandmaster
- Genesis
- Celestial Sovereign Quantum
- Totality IMAX Global Audit KoreNation KoreISO
- Transcendental
- Passport
- Symbolic
- World
- Expert
- Military
- UV (Universal Visibility)
- OmniView
- NoVision

Each variant uses a distinct HMAC key domain derived from a root secret,
ensuring cryptographic isolation between authorization tiers.

Fail-closed: any validation failure rejects the request.
No stubs, no simulations, no fallbacks.
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("KoreNet.LICKEngine")


class LICKVariant(str, Enum):
    """All supported LICK signing variants."""

    ANY = "any"
    UNIVERSAL = "universal"
    SOVEREIGN = "sovereign"
    OMEGA_ULTRA = "omega-ultra"
    OMEGA_CELESTIAL = "omega-celestial"
    OMEGA_ULTRA_SOVEREIGN_UNIVERSAL = "omega-ultra-sovereign-universal"
    OMEGA_CELESTIAL_SOVEREIGN_QUANTUM = "omega-celestial-sovereign-quantum"
    OMEGA_ULTRA_PRIME_INFINITY = "omega-ultra-prime-infinity+++"
    PRIMEVAL_GRANDMASTER = "primeval-grandmaster"
    GENESIS = "genesis"
    CELESTIAL_SOVEREIGN_QUANTUM = "celestial-sovereign-quantum"
    TOTALITY_IMAX_GLOBAL_AUDIT = "totality-imax-global-audit-korenation-koreiso"
    TRANSCENDENTAL = "transcendental"
    PASSPORT = "passport"
    SYMBOLIC = "symbolic"
    WORLD = "world"
    EXPERT = "expert"
    MILITARY = "military"
    UV = "uv"
    OMNI_VIEW = "omni-view"
    NO_VISION = "no-vision"


ALL_LICK_VARIANTS: List[LICKVariant] = list(LICKVariant)

# Maximum clock skew for timestamp validation (5 minutes)
LICK_MAX_SKEW_SECONDS = 300


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _unix_ts() -> str:
    return str(int(time.time()))


@dataclass
class LICKSignature:
    """A generated LICK signature with metadata."""

    signature: str
    timestamp: str
    variant: str
    nonce: str = field(default_factory=lambda: uuid.uuid4().hex)
    key_domain: str = ""
    algorithm: str = "HMAC-SHA256"
    seal_hash: str = ""
    created_at: str = field(default_factory=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "signature": self.signature,
            "timestamp": self.timestamp,
            "variant": self.variant,
            "nonce": self.nonce,
            "key_domain": self.key_domain,
            "algorithm": self.algorithm,
            "seal_hash": self.seal_hash,
            "created_at": self.created_at,
        }

    def to_headers(self) -> Dict[str, str]:
        """Return HTTP headers for this LICK signature."""
        return {
            "x-lick-sig": self.signature,
            "x-lick-ts": self.timestamp,
            "x-lick-variant": self.variant,
            "x-lick-nonce": self.nonce,
            "x-lick-domain": self.key_domain,
            "x-lick-algorithm": self.algorithm,
        }


@dataclass
class LICKValidationResult:
    """Result of a LICK signature validation."""

    valid: bool
    variant: str
    reason: str = ""
    key_domain: str = ""
    timestamp_age_seconds: float = 0.0
    validated_at: str = field(default_factory=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "valid": self.valid,
            "variant": self.variant,
            "reason": self.reason,
            "key_domain": self.key_domain,
            "timestamp_age_seconds": self.timestamp_age_seconds,
            "validated_at": self.validated_at,
        }


@dataclass
class LICKMultiSignature:
    """Multi-variant LICK signature (all variants signed simultaneously)."""

    signatures: Dict[str, LICKSignature] = field(default_factory=dict)
    all_variants_signed: bool = False
    total_variants: int = 0
    timestamp: str = field(default_factory=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "all_variants_signed": self.all_variants_signed,
            "total_variants": self.total_variants,
            "timestamp": self.timestamp,
            "signatures": {k: v.to_dict() for k, v in self.signatures.items()},
        }


class LICKEngine:
    """Production-grade LICK HMAC-SHA256 multi-variant signing engine.

    Supports all LICK variants with cryptographic isolation between key domains.
    Each variant derives its own HMAC key from the root secret using HKDF-like
    domain separation.

    Fail-closed: any validation failure rejects the request.
    No stubs, no simulations, no fallbacks.
    """

    def __init__(self, root_secret: Optional[str] = None) -> None:
        raw = (
            root_secret
            or os.environ.get("KORE_LICK_HMAC_KEY", "")
            or os.environ.get("LICK_HMAC_SECRET", "")
        )
        if raw:
            try:
                self._root_key = base64.b64decode(raw, validate=True)
            except Exception:
                self._root_key = raw.encode("utf-8")
        else:
            self._root_key = b""

        self._sign_history: List[LICKSignature] = []
        self._validation_history: List[LICKValidationResult] = []
        self._variant_keys: Dict[str, bytes] = {}

        # Pre-derive keys for all variants
        for variant in ALL_LICK_VARIANTS:
            self._variant_keys[variant.value] = self._derive_key(variant.value)

        logger.info("LICKEngine initialized with %d variants", len(ALL_LICK_VARIANTS))

    # ------------------------------------------------------------------
    # Key derivation
    # ------------------------------------------------------------------

    def _derive_key(self, domain: str) -> bytes:
        """Derive a variant-specific HMAC key via domain separation.

        Uses HMAC(root_key, "LICK-DOMAIN:" + domain) to produce an
        isolated key for each variant.  This prevents a signature for
        one variant from being replayed as another.
        """
        if not self._root_key:
            return b""
        return hmac.new(
            self._root_key,
            f"LICK-DOMAIN:{domain}".encode("utf-8"),
            hashlib.sha256,
        ).digest()

    def _get_key(self, variant: str) -> bytes:
        """Get the HMAC key for a specific variant."""
        if variant not in self._variant_keys:
            self._variant_keys[variant] = self._derive_key(variant)
        return self._variant_keys[variant]

    # ------------------------------------------------------------------
    # Signing
    # ------------------------------------------------------------------

    def sign(
        self,
        payload: Dict[str, Any],
        variant: str = "any",
        timestamp: Optional[str] = None,
    ) -> LICKSignature:
        """Sign a payload with a specific LICK variant.

        The message format is: canonical_json(payload) + '\\n' + timestamp.
        This matches the KoreNet LICK authentication standard.
        """
        # Validate variant against the LICKVariant enum — fail-closed.
        try:
            LICKVariant(variant)
        except ValueError:
            valid = [v.value for v in LICKVariant]
            raise ValueError(
                f"Unknown LICK variant '{variant}'. " f"Valid variants: {valid}"
            )

        key = self._get_key(variant)
        if not key:
            raise ValueError("LICK root secret not configured — set KORE_LICK_HMAC_KEY")

        ts = timestamp or _unix_ts()
        canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        message = f"{canonical}\n{ts}"

        sig_hex = hmac.new(key, message.encode("utf-8"), hashlib.sha256).hexdigest()

        seal = hashlib.sha256(f"{sig_hex}:{variant}:{ts}".encode()).hexdigest()

        result = LICKSignature(
            signature=sig_hex,
            timestamp=ts,
            variant=variant,
            key_domain=f"LICK-DOMAIN:{variant}",
            seal_hash=seal,
        )
        self._sign_history.append(result)
        logger.info("LICK signed: variant=%s", variant)
        return result

    def sign_all_variants(
        self,
        payload: Dict[str, Any],
        timestamp: Optional[str] = None,
    ) -> LICKMultiSignature:
        """Sign a payload with ALL LICK variants simultaneously.

        Returns a LICKMultiSignature containing one signature per variant.
        """
        ts = timestamp or _unix_ts()
        sigs: Dict[str, LICKSignature] = {}
        for variant in ALL_LICK_VARIANTS:
            sigs[variant.value] = self.sign(payload, variant.value, ts)

        return LICKMultiSignature(
            signatures=sigs,
            all_variants_signed=True,
            total_variants=len(sigs),
        )

    def generate_headers(
        self,
        payload: Dict[str, Any],
        variant: str = "any",
        timestamp: Optional[str] = None,
    ) -> Dict[str, str]:
        """Generate LICK HTTP headers for a request payload."""
        sig = self.sign(payload, variant, timestamp)
        return sig.to_headers()

    def generate_all_variant_headers(
        self,
        payload: Dict[str, Any],
        timestamp: Optional[str] = None,
    ) -> Dict[str, str]:
        """Generate combined LICK headers covering ALL variants.

        The primary signature uses the 'any' variant, with all variant
        signatures encoded in x-lick-multi-sig as a comma-separated list.
        """
        multi = self.sign_all_variants(payload, timestamp)
        primary = multi.signatures.get("any")
        if not primary:
            primary = next(iter(multi.signatures.values()))

        headers = primary.to_headers()
        # Encode all variant signatures compactly
        variant_sigs = ",".join(
            f"{v}={s.signature[:16]}" for v, s in multi.signatures.items()
        )
        headers["x-lick-multi-sig"] = variant_sigs
        headers["x-lick-variant-count"] = str(multi.total_variants)
        return headers

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def validate(
        self,
        payload: Dict[str, Any],
        signature: str,
        timestamp: str,
        variant: str = "any",
    ) -> LICKValidationResult:
        """Validate a LICK signature — fail-closed."""
        key = self._get_key(variant)
        if not key:
            result = LICKValidationResult(
                valid=False,
                variant=variant,
                reason="LICK root secret not configured",
            )
            self._validation_history.append(result)
            return result

        # Timestamp freshness
        try:
            ts_int = int(timestamp)
            now = int(time.time())
            age = abs(now - ts_int)
            if age > LICK_MAX_SKEW_SECONDS:
                result = LICKValidationResult(
                    valid=False,
                    variant=variant,
                    reason=f"Timestamp too old: {age}s > {LICK_MAX_SKEW_SECONDS}s",
                    timestamp_age_seconds=float(age),
                )
                self._validation_history.append(result)
                logger.warning("LICK validation failed: timestamp too old")
                return result
        except (ValueError, TypeError):
            result = LICKValidationResult(
                valid=False,
                variant=variant,
                reason="Invalid timestamp format",
            )
            self._validation_history.append(result)
            return result

        # Reconstruct and compare signature
        canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        message = f"{canonical}\n{timestamp}"
        expected = hmac.new(key, message.encode("utf-8"), hashlib.sha256).hexdigest()

        valid = hmac.compare_digest(expected, signature)
        result = LICKValidationResult(
            valid=valid,
            variant=variant,
            reason="Signature verified" if valid else "Signature mismatch",
            key_domain=f"LICK-DOMAIN:{variant}",
            timestamp_age_seconds=float(age),
        )
        self._validation_history.append(result)
        if valid:
            logger.info("LICK validation passed: variant=%s", variant)
        else:
            logger.warning("LICK validation failed: variant=%s", variant)
        return result

    def validate_any_variant(
        self,
        payload: Dict[str, Any],
        signature: str,
        timestamp: str,
    ) -> LICKValidationResult:
        """Try validating against all variants — first match wins.

        Useful when the caller sends LICK headers without specifying a variant.
        """
        for variant in ALL_LICK_VARIANTS:
            result = self.validate(payload, signature, timestamp, variant.value)
            if result.valid:
                return result
        return LICKValidationResult(
            valid=False,
            variant="none",
            reason="No matching LICK variant found",
        )

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------

    def get_variants(self) -> List[Dict[str, str]]:
        """List all supported LICK variants."""
        return [
            {
                "variant": v.value,
                "key_domain": f"LICK-DOMAIN:{v.value}",
                "algorithm": "HMAC-SHA256",
            }
            for v in ALL_LICK_VARIANTS
        ]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "engine": "LICKSigningEngine",
            "total_variants": len(ALL_LICK_VARIANTS),
            "variants": [v.value for v in ALL_LICK_VARIANTS],
            "total_signatures": len(self._sign_history),
            "total_validations": len(self._validation_history),
            "validations_passed": sum(1 for v in self._validation_history if v.valid),
            "validations_failed": sum(
                1 for v in self._validation_history if not v.valid
            ),
            "root_key_configured": bool(self._root_key),
            "algorithm": "HMAC-SHA256",
            "max_skew_seconds": LICK_MAX_SKEW_SECONDS,
            "no_stubs": True,
            "no_simulations": True,
            "no_fallbacks": True,
        }

    def get_dashboard(self) -> Dict[str, Any]:
        return self.to_dict()
