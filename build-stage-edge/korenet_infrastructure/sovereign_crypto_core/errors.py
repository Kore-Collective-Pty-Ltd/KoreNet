"""Fail-closed error taxonomy for the Sovereign Crypto & Settlement Core.

Every error carries a stable ``code`` and a routing ``category`` so callers can
publish it to the correct Service Bus error topic (see repo doctrine §7).
"""

from __future__ import annotations


class SovereignCoreError(Exception):
    """Base class for all sovereign-core failures. Never silently swallowed."""

    code = "SOVEREIGN_CORE_ERROR"
    category = "infrastructure"

    def to_dict(self) -> dict:
        return {"code": self.code, "category": self.category, "message": str(self)}


class EnvelopeValidationError(SovereignCoreError):
    code = "ENVELOPE_VALIDATION_ERROR"
    category = "infrastructure"


class ProviderNotWiredError(SovereignCoreError):
    """Raised when a crypto provider slot is selected but not configured.

    This is a fail-closed signal — we never fabricate a signature for an
    unwired provider (HSM/PQC), we refuse.
    """

    code = "CRYPTO_PROVIDER_NOT_WIRED"
    category = "vault"


class SignatureVerificationError(SovereignCoreError):
    code = "SIGNATURE_VERIFICATION_ERROR"
    category = "vault"


class FinalityError(SovereignCoreError):
    code = "FINALITY_ERROR"
    category = "settlement"


class CustodyPolicyError(SovereignCoreError):
    code = "CUSTODY_POLICY_ERROR"
    category = "compliance"
