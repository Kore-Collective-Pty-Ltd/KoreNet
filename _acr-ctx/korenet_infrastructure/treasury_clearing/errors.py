"""Typed exceptions for the segregated treasury clearing core.

Every exception carries a machine-readable ``code`` and an error ``category``
that maps directly onto the KoreNet Service Bus error-routing table
(see .github/copilot-instructions.md §7), so callers can fail closed and route
the error to the correct topic without string-matching messages.
"""

from __future__ import annotations


class TreasuryClearingError(Exception):
    """Base class for all treasury-clearing failures (fail closed)."""

    code = "TREASURY_CLEARING_ERROR"
    category = "settlement"  # -> korenet-settlement-errors

    def __init__(
        self, message: str, *, code: str | None = None, category: str | None = None
    ):
        super().__init__(message)
        if code is not None:
            self.code = code
        if category is not None:
            self.category = category

    def to_dict(self) -> dict:
        return {"code": self.code, "category": self.category, "message": str(self)}


class UetrFormatError(TreasuryClearingError):
    code = "UETR_FORMAT_INVALID"
    category = "settlement"


class UetrWireFormatError(UetrFormatError):
    """The SWIFT-facing (wire) UETR is not a canonical lowercase UUIDv4."""

    code = "UETR_WIRE_FORMAT_INVALID"
    category = "settlement"


class UetrAnchorConflict(UetrFormatError):
    """Attempt to re-anchor an internal UETR to a different wire UETR (fail closed)."""

    code = "UETR_ANCHOR_CONFLICT"
    category = "settlement"


class TreasuryPolicyViolation(TreasuryClearingError):
    code = "TREASURY_POLICY_VIOLATION"
    category = "compliance"  # -> korenet-compliance-errors


class PurityViolation(TreasuryPolicyViolation):
    code = "TREASURY_PURITY_VIOLATION"
    category = "compliance"


class PayrollRingFenceViolation(TreasuryPolicyViolation):
    code = "PAYROLL_RINGFENCE_VIOLATION"
    category = "compliance"


class NoBypassViolation(TreasuryClearingError):
    code = "NO_BYPASS_VIOLATION"
    category = "settlement"


class ClearingError(TreasuryClearingError):
    code = "CLEARING_ERROR"
    category = "settlement"


class InsufficientFundingError(ClearingError):
    code = "INSUFFICIENT_FUNDING"
    category = "settlement"


class InvalidStateTransition(ClearingError):
    code = "INVALID_STATE_TRANSITION"
    category = "settlement"


class SecuritiesError(TreasuryClearingError):
    """Base for securities-overlay failures (bonds / NCDs / T-bills)."""

    code = "SECURITIES_ERROR"
    category = "settlement"


class SecuritiesValidationError(SecuritiesError):
    code = "SECURITIES_VALIDATION_ERROR"
    category = "settlement"


class InstrumentEncumberedError(SecuritiesError):
    """Raised when encumbered inventory is used as if it were free liquidity."""

    code = "INSTRUMENT_ENCUMBERED"
    category = "compliance"
