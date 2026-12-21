"""
KoreNet BIC Validation Service
Validates Bank Identifier Codes per ISO 9362.

Requirements:
- Validate ISO 9362 format (8 or 11 alphanumeric characters)
- Flag outdated or invalid BICs
- Ensure substring "ABOR" does not appear -> INVALID_BIC_PATTERN
- Expose via REST API, gRPC service, event-driven validation
"""

import re
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.BICValidator")

# ISO 9362 pattern: 4 alpha (bank) + 2 alpha (country) + 2 alphanum (location) + optional 3 alphanum (branch)
_BIC_PATTERN = re.compile(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$")

# Forbidden substring
_FORBIDDEN_PATTERN = "ABOR"


@dataclass
class BICValidationResult:
    """Result of a BIC validation check."""

    bic: str
    valid: bool
    iso_9362_format: bool
    abor_check_passed: bool
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    bank_code: Optional[str] = None
    country_code: Optional[str] = None
    location_code: Optional[str] = None
    branch_code: Optional[str] = None
    validated_at: str = ""

    def __post_init__(self) -> None:
        if not self.validated_at:
            self.validated_at = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "bic": self.bic,
            "valid": self.valid,
            "iso_9362_format": self.iso_9362_format,
            "abor_check_passed": self.abor_check_passed,
            "error_code": self.error_code,
            "error_message": self.error_message,
            "bank_code": self.bank_code,
            "country_code": self.country_code,
            "location_code": self.location_code,
            "branch_code": self.branch_code,
            "validated_at": self.validated_at,
        }


class BICValidator:
    """
    BIC Validation Service.

    Validates BIC codes against ISO 9362 standard and applies
    KoreNet-specific rules (ABOR pattern rejection).
    """

    def __init__(self) -> None:
        self._validation_history: List[BICValidationResult] = []
        logger.info("BICValidator initialized")

    def validate(self, bic: str) -> BICValidationResult:
        """
        Validate a BIC code.

        Checks:
        1. ISO 9362 format (8 or 11 chars, proper structure)
        2. ABOR substring detection
        3. Parses bank/country/location/branch codes
        """
        bic_upper = bic.strip().upper()

        # Check ISO 9362 format
        iso_valid = bool(_BIC_PATTERN.match(bic_upper))

        # Check ABOR pattern
        abor_ok = _FORBIDDEN_PATTERN not in bic_upper

        # Parse components if format is valid
        bank_code = bic_upper[:4] if len(bic_upper) >= 4 else None
        country_code = bic_upper[4:6] if len(bic_upper) >= 6 else None
        location_code = bic_upper[6:8] if len(bic_upper) >= 8 else None
        branch_code = bic_upper[8:11] if len(bic_upper) == 11 else None

        # Determine error
        error_code = None
        error_message = None
        if not iso_valid:
            error_code = "INVALID_ISO_9362"
            error_message = (
                f"BIC '{bic_upper}' does not match ISO 9362 format "
                "(expected 8 or 11 alphanumeric characters: "
                "4 alpha bank + 2 alpha country + 2 alphanum location + optional 3 alphanum branch)"
            )
        elif not abor_ok:
            error_code = "INVALID_BIC_PATTERN"
            error_message = f"BIC '{bic_upper}' contains forbidden pattern '{_FORBIDDEN_PATTERN}'"

        overall_valid = iso_valid and abor_ok

        result = BICValidationResult(
            bic=bic_upper,
            valid=overall_valid,
            iso_9362_format=iso_valid,
            abor_check_passed=abor_ok,
            error_code=error_code,
            error_message=error_message,
            bank_code=bank_code,
            country_code=country_code,
            location_code=location_code,
            branch_code=branch_code,
        )

        self._validation_history.append(result)
        logger.info(
            "BIC validation: %s -> valid=%s (iso=%s, abor=%s)",
            bic_upper,
            overall_valid,
            iso_valid,
            abor_ok,
        )
        return result

    def validate_batch(self, bics: List[str]) -> List[BICValidationResult]:
        """Validate a list of BICs."""
        return [self.validate(bic) for bic in bics]

    @property
    def validation_history(self) -> List[BICValidationResult]:
        return list(self._validation_history)

    def to_dict(self) -> Dict[str, Any]:
        total = len(self._validation_history)
        valid_count = sum(1 for r in self._validation_history if r.valid)
        return {
            "service": "BICValidator",
            "total_validations": total,
            "valid_count": valid_count,
            "invalid_count": total - valid_count,
        }
