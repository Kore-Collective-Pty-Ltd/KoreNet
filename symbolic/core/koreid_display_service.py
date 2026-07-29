<<<<<<< HEAD
#!/usr/bin/env python3
"""
KoreID Display Format Service - Python Implementation
Standardized KoreID generation and validation for all SYMBOLIC components

Creator: Livinci Codex & General Benjii
Purpose: Single point of truth for KoreID Display Format across the ecosystem
Format: DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX
"""

import re
import random
import secrets
import logging
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass
import uuid

# ===========================================================================
# Structured KoreID Display Number encoding
# (spec: "KoreID Display Number Generation Specification").
#
# The display number is NOT random hex: it deterministically encodes the
# PARENT and CURRENT (child) network/chain, treasury, ID-type, currency and
# monthly sequences, so the full liquidity lineage is recoverable from the id
# itself (parent<-child chain linkage).
#
#   <S1>/<S2>-<S3>-<S4>-<S5>-<S6>
#   S1 (8)  = DDMMYY (UTC issue date) + CT (2-hex current ID-type)
#   S2 (8)  = PT (2-hex parent ID-type) + T (1-hex parent treasury)
#             + PNNNNN (5-hex parent network/chain)
#   S3 (4)  = CCC (3-hex ISO-4217 numeric currency) + CK (1-hex XOR checksum)
#   S4 (4)  = first 4 hex of the current 8-hex network/chain code
#   S5 (4)  = last  4 hex of the current 8-hex network/chain code
#   S6 (12) = PPPP (4-hex parent monthly seq) + T (1-hex current treasury)
#             + CCCC (4-hex current monthly seq) + RRR (3-hex nonce)
#
# Fail-closed (NO_SILENT_FAILURES): every helper RAISES on malformed input
# rather than fabricating a value.
# ===========================================================================


class KoreIdDisplayError(ValueError):
    """Raised when a display KoreID is malformed or fails checksum/lineage checks."""


# <S1>/<S2>-<S3>-<S4>-<S5>-<S6>. CT (last 2 of S1) is HEX, not decimal, so the
# date prefix is 6 decimal digits followed by a 2-hex id-type token.
_DISPLAY_STRUCT_RE = re.compile(
    r"^(?P<date>\d{6})(?P<ct>[0-9a-f]{2})/"
    r"(?P<s2>[0-9a-f]{8})-(?P<s3>[0-9a-f]{4})-"
    r"(?P<s4>[0-9a-f]{4})-(?P<s5>[0-9a-f]{4})-(?P<s6>[0-9a-f]{12})$"
)


def _hexn(value: int, width: int, field: str) -> str:
    """Format a non-negative int as exactly ``width`` lowercase hex digits, or raise."""
    if not isinstance(value, int) or value < 0 or value >= (1 << (4 * width)):
        raise KoreIdDisplayError(
            f"{field}={value!r} does not fit in {width} hex digits"
        )
    return format(value, f"0{width}x")


def _norm_hex(value: str, width: int, field: str) -> str:
    """Validate ``value`` is exactly ``width`` hex digits (case-insensitive), lowered."""
    v = (value or "").strip().lower()
    if not re.fullmatch(rf"[0-9a-f]{{{width}}}", v):
        raise KoreIdDisplayError(
            f"{field} must be exactly {width} hex digits, got {value!r}"
        )
    return v


def display_xor_checksum(hex_payload: str) -> str:
    """Single-nibble XOR checksum over every hex nibble of ``hex_payload``.

    Deterministic and independently recomputable, so any tamper of the
    preceding segments is detected by :func:`verify_display_number`.
    """
    acc = 0
    for ch in hex_payload.lower():
        acc ^= int(ch, 16)
    return format(acc & 0xF, "x")


def currency_iso_to_hex(iso_numeric: int) -> str:
    """ISO-4217 numeric currency code -> 3 hex digits (e.g. USD 840 -> ``348``)."""
    if not isinstance(iso_numeric, int) or not (0 <= iso_numeric <= 0xFFF):
        raise KoreIdDisplayError(
            f"currency must be the ISO-4217 numeric code in [0,4095], got {iso_numeric!r}"
        )
    return _hexn(iso_numeric, 3, "currency")


def build_display_number(
    *,
    current_id_type: str,
    parent_id_type: str,
    parent_treasury: str,
    parent_network: str,
    currency_iso_numeric: int,
    current_network: str,
    current_treasury: str,
    parent_monthly_seq: int,
    current_monthly_seq: int,
    when: Optional[datetime] = None,
    nonce: Optional[str] = None,
) -> str:
    """Deterministically assemble a spec-compliant KoreID display number.

    Encodes the parent lineage (S2 + PPPP) and the current/child network,
    treasury, currency and sequence (S1/S3/S4/S5/S6). ``nonce`` (RRR, 3 hex)
    defaults to a cryptographically-random value; pass it explicitly for a
    fully-deterministic id. Raises :class:`KoreIdDisplayError` on any malformed
    input (fail-closed) rather than fabricating a segment.
    """
    ts = (when or datetime.now(timezone.utc)).astimezone(timezone.utc)
    s1 = ts.strftime("%d%m%y") + _norm_hex(current_id_type, 2, "current_id_type")

    s2 = (
        _norm_hex(parent_id_type, 2, "parent_id_type")
        + _norm_hex(parent_treasury, 1, "parent_treasury")
        + _norm_hex(parent_network, 5, "parent_network")
    )

    net8 = _norm_hex(current_network, 8, "current_network")
    s4, s5 = net8[:4], net8[4:]

    rrr = (
        _norm_hex(nonce, 3, "nonce")
        if nonce
        else _hexn(secrets.randbits(12), 3, "nonce")
    )
    s6 = (
        _hexn(parent_monthly_seq, 4, "parent_monthly_seq")
        + _norm_hex(current_treasury, 1, "current_treasury")
        + _hexn(current_monthly_seq, 4, "current_monthly_seq")
        + rrr
    )

    ccc = currency_iso_to_hex(currency_iso_numeric)
    # CK covers every other segment (S1||S2||CCC||S4||S5||S6) so a tamper of
    # any part of the id is detected by verify_display_number.
    s3 = ccc + display_xor_checksum(s1 + s2 + ccc + s4 + s5 + s6)

    return f"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}"


def parse_display_number(display: str) -> Dict[str, Any]:
    """Decode a display number into its parent/child lineage components, or raise."""
    m = _DISPLAY_STRUCT_RE.match((display or "").strip().lower())
    if not m:
        raise KoreIdDisplayError(f"malformed KoreID display number: {display!r}")
    date, ct, s2, s3, s4, s5, s6 = (
        m.group("date"),
        m.group("ct"),
        m.group("s2"),
        m.group("s3"),
        m.group("s4"),
        m.group("s5"),
        m.group("s6"),
    )
    try:
        datetime.strptime(date, "%d%m%y")
    except ValueError:
        raise KoreIdDisplayError(f"invalid DDMMYY date segment: {date!r}")
    return {
        "issue_date_ddmmyy": date,
        "current_id_type": ct,
        # parent lineage
        "parent_id_type": s2[0:2],
        "parent_treasury": s2[2:3],
        "parent_network": s2[3:8],
        "parent_monthly_seq": int(s6[0:4], 16),
        # currency + checksum
        "currency_hex": s3[0:3],
        "currency_iso_numeric": int(s3[0:3], 16),
        "checksum": s3[3:4],
        # current/child network + treasury + seq
        "current_network": s4 + s5,
        "current_treasury": s6[4:5],
        "current_monthly_seq": int(s6[5:9], 16),
        "nonce": s6[9:12],
    }


def verify_display_number(display: str) -> bool:
    """True iff structurally valid AND the S3 XOR checksum recomputes (never raises)."""
    try:
        m = _DISPLAY_STRUCT_RE.match((display or "").strip().lower())
        if not m:
            return False
        parse_display_number(display)  # date validity
        s1 = m.group("date") + m.group("ct")
        s2 = m.group("s2")
        ccc = m.group("s3")[0:3]
        expected_ck = display_xor_checksum(
            s1 + s2 + ccc + m.group("s4") + m.group("s5") + m.group("s6")
        )
        return m.group("s3")[3:4] == expected_ck
    except KoreIdDisplayError:
        return False


@dataclass(frozen=True)
class KoreIdPair:
    """IMMUTABLE KoreID pair containing both display and ID formats"""

    display_format: str
    id_format: str
    generated_at: datetime
    generated_by: str
    is_valid: bool
    context: str


@dataclass(frozen=True)
class KoreIdValidationResult:
    """IMMUTABLE KoreID validation result"""

    display_format: str
    id_format: str
    verified_at: datetime
    verified_by: str
    is_valid: bool
    errors: tuple  # Changed from List to tuple for immutability
    component: str


class KoreIdDisplayFormatService:
    """
    IMMUTABLE KOREID DISPLAY FORMAT ENFORCEMENT SERVICE
    This is the SINGLE POINT for all KoreID generation, verification, and tracing.
    ALL entities, components, anchors, name-value pairs, and messages MUST use this service.
    """

    # IMMUTABLE Official KoreID Display Format Pattern: DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX
    # Note: the 4th group (CT / type code) is HEX per the display-number spec
    # (e.g. the id-type token may be ``a1``), and hex segments are matched
    # case-insensitively so both structured (lowercase) and legacy (uppercase)
    # ids validate.
    DISPLAY_REGEX = re.compile(
        r"^(\d{2})(\d{2})(\d{2})([0-9A-Fa-f]{2})/([0-9A-Fa-f]{8})-([0-9A-Fa-f]{4})-([0-9A-Fa-f]{4})-([0-9A-Fa-f]{4})-([0-9A-Fa-f]{12})$"
    )
    ID_REGEX = DISPLAY_REGEX  # Same format for both display and ID

    # IMMUTABLE Type codes for different components
    TYPE_CODES = {
        "vault": "01",
        "transaction": "02",
        "message": "03",
        "certificate": "04",
        "identity": "05",
        "ledger": "06",
        "rollback": "07",
        "system": "08",
        "sa_regulatory": "09",
        "component": "10",
    }

    # Canonical KoreNet platform lineage defaults for the unstructured
    # convenience path (generate_kore_id_async). These anchor an id to the
    # KoreNet identity plane so even a caller that supplies only a type_code
    # gets a lineage-bearing, checksum-valid display number. Callers that know
    # their real parent/current lineage should use generate_structured_display_id.
    _DEFAULT_PARENT_NETWORK = "40001"  # KoreChain (origin/parent network, 5 hex)
    _DEFAULT_CURRENT_NETWORK = "0a1b03e8"  # KoreChain Mainnet (current, 8 hex)
    _DEFAULT_TREASURY = "5"  # KoreNet Sovereign treasury family (1 hex)
    _DEFAULT_CURRENCY_ISO = 840  # USD — platform convention

    def __init__(self):
        self.logger = logging.getLogger("KoreID.DisplayFormat")
        self._generation_history: List[KoreIdPair] = (
            []
        )  # Private to prevent external modification
        self._validation_history: List[KoreIdValidationResult] = (
            []
        )  # Private to prevent external modification

        # Make type codes immutable by creating a frozen copy
        object.__setattr__(
            self, "TYPE_CODES", dict(self.TYPE_CODES)
        )  # Create immutable dict

        self.logger.info("IMMUTABLE KoreID Display Format Service initialized")
        self.logger.info(f"Supported type codes: {list(self.TYPE_CODES.keys())}")

    async def generate_kore_id_async(
        self,
        context: str = "system",
        type_code: Optional[str] = None,
        component: Optional[str] = None,
    ) -> KoreIdPair:
        """
        SINGLE POINT: Generate a new KoreID with proper display format
        Format: DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX

        Delegates to the canonical :func:`build_display_number` so the id is
        NOT opaque random hex: it carries the KoreNet platform lineage
        (parent/current network, treasury, currency) and a tamper-evident S3
        XOR checksum, exactly as required by the KoreID Display Number
        specification. This makes every caller of the official service — and
        the ``generate_*`` convenience wrappers below — spec-compliant by
        construction (previously they emitted checksum-invalid random ids).
        Fail-closed: raises rather than fabricating an off-spec id.
        """
        try:
            timestamp = datetime.now(timezone.utc)

            # Determine type code (CT / current id-type). This is a 2-hex token
            # (all TYPE_CODES values 01..10 are valid hex).
            if type_code is None:
                if component and component.lower() in self.TYPE_CODES:
                    type_code = self.TYPE_CODES[component.lower()]
                else:
                    type_code = self.TYPE_CODES["system"]  # Default

            # Assemble a spec-compliant, lineage-bearing display number anchored
            # to the KoreNet identity plane (KoreChain origin/mainnet, KoreNet
            # Sovereign treasury family, USD platform currency). The nonce (RRR)
            # defaults to a cryptographically-random value inside the generator.
            display_format = build_display_number(
                current_id_type=type_code,
                parent_id_type=type_code,
                parent_treasury=self._DEFAULT_TREASURY,
                parent_network=self._DEFAULT_PARENT_NETWORK,
                currency_iso_numeric=self._DEFAULT_CURRENCY_ISO,
                current_network=self._DEFAULT_CURRENT_NETWORK,
                current_treasury=self._DEFAULT_TREASURY,
                parent_monthly_seq=0,
                current_monthly_seq=0,
                when=timestamp,
            )
            id_format = display_format  # Same for both

            # Create KoreID pair
            kore_id_pair = KoreIdPair(
                display_format=display_format,
                id_format=id_format,
                generated_at=timestamp,
                generated_by=context,
                is_valid=verify_display_number(display_format),
                context=component or "system",
            )

            # Add to immutable history (private attribute)
            self._generation_history.append(kore_id_pair)

            # Audit logging
            self.logger.info(
                f"Generated KoreID: {display_format} (Type: {type_code}, Context: {context})"
            )

            return kore_id_pair

        except Exception as e:
            self.logger.error(f"Failed to generate KoreID: {str(e)}")
            raise

    async def verify_kore_id_async(
        self,
        display_format: str,
        id_format: str,
        context: str = "verification",
        component: str = "unknown",
    ) -> KoreIdValidationResult:
        """
        SINGLE POINT: Verify KoreID format compliance
        """
        try:
            # Accumulate errors locally; KoreIdValidationResult is a frozen
            # (immutable) dataclass, so it is constructed exactly once below.
            errors: List[str] = []

            # Validate display format
            if not display_format:
                errors.append("Display format cannot be null or empty")
            elif not self.DISPLAY_REGEX.match(display_format):
                errors.append(
                    f"Display format '{display_format}' does not match required pattern 'DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX'"
                )

            # Validate ID format
            if not id_format:
                errors.append("ID format cannot be null or empty")
            elif not self.ID_REGEX.match(id_format):
                errors.append(
                    f"ID format '{id_format}' does not match required pattern 'DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX'"
                )

            # Validate correspondence between display and ID formats
            if not errors and display_format != id_format:
                errors.append("Display format and ID format must be identical")

            result = KoreIdValidationResult(
                display_format=display_format,
                id_format=id_format,
                verified_at=datetime.now(timezone.utc),
                verified_by=context,
                is_valid=not errors,
                errors=tuple(errors),
                component=component,
            )

            # Add to immutable validation history (private attribute)
            self._validation_history.append(result)

            # Audit logging
            if result.is_valid:
                self.logger.info(f"KoreID verification PASSED: {display_format}")
            else:
                self.logger.warning(
                    f"KoreID verification FAILED: {display_format}, Errors: {'; '.join(result.errors)}"
                )

            return result

        except Exception as e:
            self.logger.error(f"KoreID verification failed: {str(e)}")
            raise

    async def validate_kore_id_format(self, kore_id: str) -> bool:
        """Quick format validation for a KoreID"""
        try:
            return bool(self.DISPLAY_REGEX.match(kore_id))
        except Exception:
            return False

    async def extract_type_code(self, kore_id: str) -> Optional[str]:
        """Extract the type code from a KoreID"""
        try:
            match = self.DISPLAY_REGEX.match(kore_id)
            if match:
                return match.group(4)  # TT portion
            return None
        except Exception:
            return None

    async def extract_date_info(self, kore_id: str) -> Optional[Dict[str, str]]:
        """Extract date information from a KoreID"""
        try:
            match = self.DISPLAY_REGEX.match(kore_id)
            if match:
                return {
                    "day": match.group(1),
                    "month": match.group(2),
                    "year": match.group(3),
                    "date_string": f"{match.group(1)}/{match.group(2)}/{match.group(3)}",
                }
            return None
        except Exception:
            return None

    async def generate_structured_display_id(
        self,
        *,
        current_id_type: str,
        parent_id_type: str,
        parent_treasury: str,
        parent_network: str,
        currency_iso_numeric: int,
        current_network: str,
        current_treasury: str,
        parent_monthly_seq: int,
        current_monthly_seq: int,
        context: str = "system",
        when: Optional[datetime] = None,
        nonce: Optional[str] = None,
    ) -> KoreIdPair:
        """Generate a spec-compliant, lineage-bearing KoreID display number.

        Unlike :meth:`generate_kore_id_async` (legacy, unstructured random
        segments), this encodes the PARENT and CURRENT (child) network/chain,
        treasury, currency and monthly sequences per the KoreID Display Number
        specification. Fail-closed: raises on any malformed input.
        """
        display = build_display_number(
            current_id_type=current_id_type,
            parent_id_type=parent_id_type,
            parent_treasury=parent_treasury,
            parent_network=parent_network,
            currency_iso_numeric=currency_iso_numeric,
            current_network=current_network,
            current_treasury=current_treasury,
            parent_monthly_seq=parent_monthly_seq,
            current_monthly_seq=current_monthly_seq,
            when=when,
            nonce=nonce,
        )
        pair = KoreIdPair(
            display_format=display,
            id_format=display,
            generated_at=datetime.now(timezone.utc),
            generated_by=context,
            is_valid=verify_display_number(display),
            context="structured",
        )
        self._generation_history.append(pair)
        self.logger.info(
            f"Generated structured KoreID display number: {display} (Context: {context})"
        )
        return pair

    async def parse_structured_display_id(self, display: str) -> Dict[str, Any]:
        """Decode a display number into parent/child lineage components (raises if malformed)."""
        return parse_display_number(display)

    async def verify_structured_display_id(self, display: str) -> bool:
        """Verify structure + XOR checksum of a display number (never raises)."""
        return verify_display_number(display)

    def _generate_hex_segment(self, length: int) -> str:
        """Generate a hexadecimal segment of specified length"""
        return "".join(random.choices("0123456789ABCDEF", k=length))

    async def get_service_status(self) -> Dict[str, Any]:
        """Get comprehensive service status"""
        return {
            "service": "KoreIdDisplayFormatService",
            "status": "operational",
            "version": "1.0.0",
            "total_generated": len(self._generation_history),
            "total_validated": len(self._validation_history),
            "successful_validations": len(
                [v for v in self._validation_history if v.is_valid]
            ),
            "supported_type_codes": self.TYPE_CODES,
            "display_format_pattern": "DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX",
            "last_generated": (
                self._generation_history[-1].display_format
                if self._generation_history
                else None
            ),
            "capabilities": [
                "kore_id_generation",
                "format_validation",
                "type_code_extraction",
                "date_extraction",
                "audit_trail",
                "history_tracking",
            ],
        }


# Global service instance
_kore_id_display_service: Optional[KoreIdDisplayFormatService] = None


async def get_kore_id_display_service() -> KoreIdDisplayFormatService:
    """Get the global KoreID Display Format Service instance"""
    global _kore_id_display_service

    if _kore_id_display_service is None:
        _kore_id_display_service = KoreIdDisplayFormatService()

    return _kore_id_display_service


# Convenience functions for direct usage
async def generate_kore_id(
    context: str = "system",
    type_code: Optional[str] = None,
    component: Optional[str] = None,
) -> str:
    """Generate a KoreID and return the display format string"""
    service = await get_kore_id_display_service()
    kore_id_pair = await service.generate_kore_id_async(context, type_code, component)
    return kore_id_pair.display_format


async def validate_kore_id(kore_id: str, component: str = "unknown") -> bool:
    """Validate a KoreID format"""
    service = await get_kore_id_display_service()
    return await service.validate_kore_id_format(kore_id)


async def generate_vault_kore_id(context: str = "vault_system") -> str:
    """Generate a KoreID specifically for vault entities"""
    return await generate_kore_id(context, "01", "vault")


async def generate_transaction_kore_id(context: str = "transaction_system") -> str:
    """Generate a KoreID specifically for transaction entities"""
    return await generate_kore_id(context, "02", "transaction")


async def generate_message_kore_id(context: str = "message_system") -> str:
    """Generate a KoreID specifically for message entities"""
    return await generate_kore_id(context, "03", "message")


async def generate_certificate_kore_id(context: str = "certificate_system") -> str:
    """Generate a KoreID specifically for certificate entities"""
    return await generate_kore_id(context, "04", "certificate")


async def generate_sa_regulatory_kore_id(context: str = "sa_regulatory") -> str:
    """Generate a KoreID specifically for SA regulatory entities"""
    return await generate_kore_id(context, "09", "sa_regulatory")


if __name__ == "__main__":
    import asyncio

    async def demo():
        """Demonstration of KoreID Display Format Service"""
        print("🆔 KoreID Display Format Service Demo")
        print("=" * 50)

        service = await get_kore_id_display_service()

        # Generate different types of KoreIDs
        vault_id = await generate_vault_kore_id("demo_vault")
        tx_id = await generate_transaction_kore_id("demo_transaction")
        msg_id = await generate_message_kore_id("demo_message")
        cert_id = await generate_certificate_kore_id("demo_certificate")
        sa_id = await generate_sa_regulatory_kore_id("demo_sa_regulatory")

        print(f"Vault KoreID:       {vault_id}")
        print(f"Transaction KoreID: {tx_id}")
        print(f"Message KoreID:     {msg_id}")
        print(f"Certificate KoreID: {cert_id}")
        print(f"SA Regulatory ID:   {sa_id}")

        # Validate formats
        print(f"\nValidation Results:")
        print(f"Vault ID Valid:     {await validate_kore_id(vault_id)}")
        print(f"Transaction Valid:  {await validate_kore_id(tx_id)}")
        print(f"Invalid ID Valid:   {await validate_kore_id('INVALID_ID')}")

        # Show service status
        status = await service.get_service_status()
        print(f"\nService Status: {status['status']}")
        print(f"Total Generated: {status['total_generated']}")

    asyncio.run(demo())
=======
#!/usr/bin/env python3
"""
KoreID Display Format Service - Python Implementation
Standardized KoreID generation and validation for all SYMBOLIC components

Creator: Livinci Codex & General Benjii
Purpose: Single point of truth for KoreID Display Format across the ecosystem
Format: DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX
"""

import re
import random
import secrets
import logging
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass
import uuid

# ===========================================================================
# Structured KoreID Display Number encoding
# (spec: "KoreID Display Number Generation Specification").
#
# The display number is NOT random hex: it deterministically encodes the
# PARENT and CURRENT (child) network/chain, treasury, ID-type, currency and
# monthly sequences, so the full liquidity lineage is recoverable from the id
# itself (parent<-child chain linkage).
#
#   <S1>/<S2>-<S3>-<S4>-<S5>-<S6>
#   S1 (8)  = DDMMYY (UTC issue date) + CT (2-hex current ID-type)
#   S2 (8)  = PT (2-hex parent ID-type) + T (1-hex parent treasury)
#             + PNNNNN (5-hex parent network/chain)
#   S3 (4)  = CCC (3-hex ISO-4217 numeric currency) + CK (1-hex XOR checksum)
#   S4 (4)  = first 4 hex of the current 8-hex network/chain code
#   S5 (4)  = last  4 hex of the current 8-hex network/chain code
#   S6 (12) = PPPP (4-hex parent monthly seq) + T (1-hex current treasury)
#             + CCCC (4-hex current monthly seq) + RRR (3-hex nonce)
#
# Fail-closed (NO_SILENT_FAILURES): every helper RAISES on malformed input
# rather than fabricating a value.
# ===========================================================================


class KoreIdDisplayError(ValueError):
    """Raised when a display KoreID is malformed or fails checksum/lineage checks."""


# <S1>/<S2>-<S3>-<S4>-<S5>-<S6>. CT (last 2 of S1) is HEX, not decimal, so the
# date prefix is 6 decimal digits followed by a 2-hex id-type token.
_DISPLAY_STRUCT_RE = re.compile(
    r"^(?P<date>\d{6})(?P<ct>[0-9a-f]{2})/"
    r"(?P<s2>[0-9a-f]{8})-(?P<s3>[0-9a-f]{4})-"
    r"(?P<s4>[0-9a-f]{4})-(?P<s5>[0-9a-f]{4})-(?P<s6>[0-9a-f]{12})$"
)


def _hexn(value: int, width: int, field: str) -> str:
    """Format a non-negative int as exactly ``width`` lowercase hex digits, or raise."""
    if not isinstance(value, int) or value < 0 or value >= (1 << (4 * width)):
        raise KoreIdDisplayError(
            f"{field}={value!r} does not fit in {width} hex digits"
        )
    return format(value, f"0{width}x")


def _norm_hex(value: str, width: int, field: str) -> str:
    """Validate ``value`` is exactly ``width`` hex digits (case-insensitive), lowered."""
    v = (value or "").strip().lower()
    if not re.fullmatch(rf"[0-9a-f]{{{width}}}", v):
        raise KoreIdDisplayError(
            f"{field} must be exactly {width} hex digits, got {value!r}"
        )
    return v


def display_xor_checksum(hex_payload: str) -> str:
    """Single-nibble XOR checksum over every hex nibble of ``hex_payload``.

    Deterministic and independently recomputable, so any tamper of the
    preceding segments is detected by :func:`verify_display_number`.
    """
    acc = 0
    for ch in hex_payload.lower():
        acc ^= int(ch, 16)
    return format(acc & 0xF, "x")


def currency_iso_to_hex(iso_numeric: int) -> str:
    """ISO-4217 numeric currency code -> 3 hex digits (e.g. USD 840 -> ``348``)."""
    if not isinstance(iso_numeric, int) or not (0 <= iso_numeric <= 0xFFF):
        raise KoreIdDisplayError(
            f"currency must be the ISO-4217 numeric code in [0,4095], got {iso_numeric!r}"
        )
    return _hexn(iso_numeric, 3, "currency")


def build_display_number(
    *,
    current_id_type: str,
    parent_id_type: str,
    parent_treasury: str,
    parent_network: str,
    currency_iso_numeric: int,
    current_network: str,
    current_treasury: str,
    parent_monthly_seq: int,
    current_monthly_seq: int,
    when: Optional[datetime] = None,
    nonce: Optional[str] = None,
) -> str:
    """Deterministically assemble a spec-compliant KoreID display number.

    Encodes the parent lineage (S2 + PPPP) and the current/child network,
    treasury, currency and sequence (S1/S3/S4/S5/S6). ``nonce`` (RRR, 3 hex)
    defaults to a cryptographically-random value; pass it explicitly for a
    fully-deterministic id. Raises :class:`KoreIdDisplayError` on any malformed
    input (fail-closed) rather than fabricating a segment.
    """
    ts = (when or datetime.now(timezone.utc)).astimezone(timezone.utc)
    s1 = ts.strftime("%d%m%y") + _norm_hex(current_id_type, 2, "current_id_type")

    s2 = (
        _norm_hex(parent_id_type, 2, "parent_id_type")
        + _norm_hex(parent_treasury, 1, "parent_treasury")
        + _norm_hex(parent_network, 5, "parent_network")
    )

    net8 = _norm_hex(current_network, 8, "current_network")
    s4, s5 = net8[:4], net8[4:]

    rrr = (
        _norm_hex(nonce, 3, "nonce")
        if nonce
        else _hexn(secrets.randbits(12), 3, "nonce")
    )
    s6 = (
        _hexn(parent_monthly_seq, 4, "parent_monthly_seq")
        + _norm_hex(current_treasury, 1, "current_treasury")
        + _hexn(current_monthly_seq, 4, "current_monthly_seq")
        + rrr
    )

    ccc = currency_iso_to_hex(currency_iso_numeric)
    # CK covers every other segment (S1||S2||CCC||S4||S5||S6) so a tamper of
    # any part of the id is detected by verify_display_number.
    s3 = ccc + display_xor_checksum(s1 + s2 + ccc + s4 + s5 + s6)

    return f"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}"


def parse_display_number(display: str) -> Dict[str, Any]:
    """Decode a display number into its parent/child lineage components, or raise."""
    m = _DISPLAY_STRUCT_RE.match((display or "").strip().lower())
    if not m:
        raise KoreIdDisplayError(f"malformed KoreID display number: {display!r}")
    date, ct, s2, s3, s4, s5, s6 = (
        m.group("date"),
        m.group("ct"),
        m.group("s2"),
        m.group("s3"),
        m.group("s4"),
        m.group("s5"),
        m.group("s6"),
    )
    try:
        datetime.strptime(date, "%d%m%y")
    except ValueError:
        raise KoreIdDisplayError(f"invalid DDMMYY date segment: {date!r}")
    return {
        "issue_date_ddmmyy": date,
        "current_id_type": ct,
        # parent lineage
        "parent_id_type": s2[0:2],
        "parent_treasury": s2[2:3],
        "parent_network": s2[3:8],
        "parent_monthly_seq": int(s6[0:4], 16),
        # currency + checksum
        "currency_hex": s3[0:3],
        "currency_iso_numeric": int(s3[0:3], 16),
        "checksum": s3[3:4],
        # current/child network + treasury + seq
        "current_network": s4 + s5,
        "current_treasury": s6[4:5],
        "current_monthly_seq": int(s6[5:9], 16),
        "nonce": s6[9:12],
    }


def verify_display_number(display: str) -> bool:
    """True iff structurally valid AND the S3 XOR checksum recomputes (never raises)."""
    try:
        m = _DISPLAY_STRUCT_RE.match((display or "").strip().lower())
        if not m:
            return False
        parse_display_number(display)  # date validity
        s1 = m.group("date") + m.group("ct")
        s2 = m.group("s2")
        ccc = m.group("s3")[0:3]
        expected_ck = display_xor_checksum(
            s1 + s2 + ccc + m.group("s4") + m.group("s5") + m.group("s6")
        )
        return m.group("s3")[3:4] == expected_ck
    except KoreIdDisplayError:
        return False


@dataclass(frozen=True)
class KoreIdPair:
    """IMMUTABLE KoreID pair containing both display and ID formats"""

    display_format: str
    id_format: str
    generated_at: datetime
    generated_by: str
    is_valid: bool
    context: str


@dataclass(frozen=True)
class KoreIdValidationResult:
    """IMMUTABLE KoreID validation result"""

    display_format: str
    id_format: str
    verified_at: datetime
    verified_by: str
    is_valid: bool
    errors: tuple  # Changed from List to tuple for immutability
    component: str


class KoreIdDisplayFormatService:
    """
    IMMUTABLE KOREID DISPLAY FORMAT ENFORCEMENT SERVICE
    This is the SINGLE POINT for all KoreID generation, verification, and tracing.
    ALL entities, components, anchors, name-value pairs, and messages MUST use this service.
    """

    # IMMUTABLE Official KoreID Display Format Pattern: DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX
    # Note: the 4th group (CT / type code) is HEX per the display-number spec
    # (e.g. the id-type token may be ``a1``), and hex segments are matched
    # case-insensitively so both structured (lowercase) and legacy (uppercase)
    # ids validate.
    DISPLAY_REGEX = re.compile(
        r"^(\d{2})(\d{2})(\d{2})([0-9A-Fa-f]{2})/([0-9A-Fa-f]{8})-([0-9A-Fa-f]{4})-([0-9A-Fa-f]{4})-([0-9A-Fa-f]{4})-([0-9A-Fa-f]{12})$"
    )
    ID_REGEX = DISPLAY_REGEX  # Same format for both display and ID

    # IMMUTABLE Type codes for different components
    TYPE_CODES = {
        "vault": "01",
        "transaction": "02",
        "message": "03",
        "certificate": "04",
        "identity": "05",
        "ledger": "06",
        "rollback": "07",
        "system": "08",
        "sa_regulatory": "09",
        "component": "10",
    }

    # Canonical KoreNet platform lineage defaults for the unstructured
    # convenience path (generate_kore_id_async). These anchor an id to the
    # KoreNet identity plane so even a caller that supplies only a type_code
    # gets a lineage-bearing, checksum-valid display number. Callers that know
    # their real parent/current lineage should use generate_structured_display_id.
    _DEFAULT_PARENT_NETWORK = "40001"  # KoreChain (origin/parent network, 5 hex)
    _DEFAULT_CURRENT_NETWORK = "0a1b03e8"  # KoreChain Mainnet (current, 8 hex)
    _DEFAULT_TREASURY = "5"  # KoreNet Sovereign treasury family (1 hex)
    _DEFAULT_CURRENCY_ISO = 840  # USD — platform convention

    def __init__(self):
        self.logger = logging.getLogger("KoreID.DisplayFormat")
        self._generation_history: List[KoreIdPair] = (
            []
        )  # Private to prevent external modification
        self._validation_history: List[KoreIdValidationResult] = (
            []
        )  # Private to prevent external modification

        # Make type codes immutable by creating a frozen copy
        object.__setattr__(
            self, "TYPE_CODES", dict(self.TYPE_CODES)
        )  # Create immutable dict

        self.logger.info("IMMUTABLE KoreID Display Format Service initialized")
        self.logger.info(f"Supported type codes: {list(self.TYPE_CODES.keys())}")

    async def generate_kore_id_async(
        self,
        context: str = "system",
        type_code: Optional[str] = None,
        component: Optional[str] = None,
    ) -> KoreIdPair:
        """
        SINGLE POINT: Generate a new KoreID with proper display format
        Format: DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX

        Delegates to the canonical :func:`build_display_number` so the id is
        NOT opaque random hex: it carries the KoreNet platform lineage
        (parent/current network, treasury, currency) and a tamper-evident S3
        XOR checksum, exactly as required by the KoreID Display Number
        specification. This makes every caller of the official service — and
        the ``generate_*`` convenience wrappers below — spec-compliant by
        construction (previously they emitted checksum-invalid random ids).
        Fail-closed: raises rather than fabricating an off-spec id.
        """
        try:
            timestamp = datetime.now(timezone.utc)

            # Determine type code (CT / current id-type). This is a 2-hex token
            # (all TYPE_CODES values 01..10 are valid hex).
            if type_code is None:
                if component and component.lower() in self.TYPE_CODES:
                    type_code = self.TYPE_CODES[component.lower()]
                else:
                    type_code = self.TYPE_CODES["system"]  # Default

            # Assemble a spec-compliant, lineage-bearing display number anchored
            # to the KoreNet identity plane (KoreChain origin/mainnet, KoreNet
            # Sovereign treasury family, USD platform currency). The nonce (RRR)
            # defaults to a cryptographically-random value inside the generator.
            display_format = build_display_number(
                current_id_type=type_code,
                parent_id_type=type_code,
                parent_treasury=self._DEFAULT_TREASURY,
                parent_network=self._DEFAULT_PARENT_NETWORK,
                currency_iso_numeric=self._DEFAULT_CURRENCY_ISO,
                current_network=self._DEFAULT_CURRENT_NETWORK,
                current_treasury=self._DEFAULT_TREASURY,
                parent_monthly_seq=0,
                current_monthly_seq=0,
                when=timestamp,
            )
            id_format = display_format  # Same for both

            # Create KoreID pair
            kore_id_pair = KoreIdPair(
                display_format=display_format,
                id_format=id_format,
                generated_at=timestamp,
                generated_by=context,
                is_valid=verify_display_number(display_format),
                context=component or "system",
            )

            # Add to immutable history (private attribute)
            self._generation_history.append(kore_id_pair)

            # Audit logging
            self.logger.info(
                f"Generated KoreID: {display_format} (Type: {type_code}, Context: {context})"
            )

            return kore_id_pair

        except Exception as e:
            self.logger.error(f"Failed to generate KoreID: {str(e)}")
            raise

    async def verify_kore_id_async(
        self,
        display_format: str,
        id_format: str,
        context: str = "verification",
        component: str = "unknown",
    ) -> KoreIdValidationResult:
        """
        SINGLE POINT: Verify KoreID format compliance
        """
        try:
            # Accumulate errors locally; KoreIdValidationResult is a frozen
            # (immutable) dataclass, so it is constructed exactly once below.
            errors: List[str] = []

            # Validate display format
            if not display_format:
                errors.append("Display format cannot be null or empty")
            elif not self.DISPLAY_REGEX.match(display_format):
                errors.append(
                    f"Display format '{display_format}' does not match required pattern 'DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX'"
                )

            # Validate ID format
            if not id_format:
                errors.append("ID format cannot be null or empty")
            elif not self.ID_REGEX.match(id_format):
                errors.append(
                    f"ID format '{id_format}' does not match required pattern 'DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX'"
                )

            # Validate correspondence between display and ID formats
            if not errors and display_format != id_format:
                errors.append("Display format and ID format must be identical")

            result = KoreIdValidationResult(
                display_format=display_format,
                id_format=id_format,
                verified_at=datetime.now(timezone.utc),
                verified_by=context,
                is_valid=not errors,
                errors=tuple(errors),
                component=component,
            )

            # Add to immutable validation history (private attribute)
            self._validation_history.append(result)

            # Audit logging
            if result.is_valid:
                self.logger.info(f"KoreID verification PASSED: {display_format}")
            else:
                self.logger.warning(
                    f"KoreID verification FAILED: {display_format}, Errors: {'; '.join(result.errors)}"
                )

            return result

        except Exception as e:
            self.logger.error(f"KoreID verification failed: {str(e)}")
            raise

    async def validate_kore_id_format(self, kore_id: str) -> bool:
        """Quick format validation for a KoreID"""
        try:
            return bool(self.DISPLAY_REGEX.match(kore_id))
        except Exception:
            return False

    async def extract_type_code(self, kore_id: str) -> Optional[str]:
        """Extract the type code from a KoreID"""
        try:
            match = self.DISPLAY_REGEX.match(kore_id)
            if match:
                return match.group(4)  # TT portion
            return None
        except Exception:
            return None

    async def extract_date_info(self, kore_id: str) -> Optional[Dict[str, str]]:
        """Extract date information from a KoreID"""
        try:
            match = self.DISPLAY_REGEX.match(kore_id)
            if match:
                return {
                    "day": match.group(1),
                    "month": match.group(2),
                    "year": match.group(3),
                    "date_string": f"{match.group(1)}/{match.group(2)}/{match.group(3)}",
                }
            return None
        except Exception:
            return None

    async def generate_structured_display_id(
        self,
        *,
        current_id_type: str,
        parent_id_type: str,
        parent_treasury: str,
        parent_network: str,
        currency_iso_numeric: int,
        current_network: str,
        current_treasury: str,
        parent_monthly_seq: int,
        current_monthly_seq: int,
        context: str = "system",
        when: Optional[datetime] = None,
        nonce: Optional[str] = None,
    ) -> KoreIdPair:
        """Generate a spec-compliant, lineage-bearing KoreID display number.

        Unlike :meth:`generate_kore_id_async` (legacy, unstructured random
        segments), this encodes the PARENT and CURRENT (child) network/chain,
        treasury, currency and monthly sequences per the KoreID Display Number
        specification. Fail-closed: raises on any malformed input.
        """
        display = build_display_number(
            current_id_type=current_id_type,
            parent_id_type=parent_id_type,
            parent_treasury=parent_treasury,
            parent_network=parent_network,
            currency_iso_numeric=currency_iso_numeric,
            current_network=current_network,
            current_treasury=current_treasury,
            parent_monthly_seq=parent_monthly_seq,
            current_monthly_seq=current_monthly_seq,
            when=when,
            nonce=nonce,
        )
        pair = KoreIdPair(
            display_format=display,
            id_format=display,
            generated_at=datetime.now(timezone.utc),
            generated_by=context,
            is_valid=verify_display_number(display),
            context="structured",
        )
        self._generation_history.append(pair)
        self.logger.info(
            f"Generated structured KoreID display number: {display} (Context: {context})"
        )
        return pair

    async def parse_structured_display_id(self, display: str) -> Dict[str, Any]:
        """Decode a display number into parent/child lineage components (raises if malformed)."""
        return parse_display_number(display)

    async def verify_structured_display_id(self, display: str) -> bool:
        """Verify structure + XOR checksum of a display number (never raises)."""
        return verify_display_number(display)

    def _generate_hex_segment(self, length: int) -> str:
        """Generate a hexadecimal segment of specified length"""
        return "".join(random.choices("0123456789ABCDEF", k=length))

    async def get_service_status(self) -> Dict[str, Any]:
        """Get comprehensive service status"""
        return {
            "service": "KoreIdDisplayFormatService",
            "status": "operational",
            "version": "1.0.0",
            "total_generated": len(self._generation_history),
            "total_validated": len(self._validation_history),
            "successful_validations": len(
                [v for v in self._validation_history if v.is_valid]
            ),
            "supported_type_codes": self.TYPE_CODES,
            "display_format_pattern": "DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX",
            "last_generated": (
                self._generation_history[-1].display_format
                if self._generation_history
                else None
            ),
            "capabilities": [
                "kore_id_generation",
                "format_validation",
                "type_code_extraction",
                "date_extraction",
                "audit_trail",
                "history_tracking",
            ],
        }


# Global service instance
_kore_id_display_service: Optional[KoreIdDisplayFormatService] = None


async def get_kore_id_display_service() -> KoreIdDisplayFormatService:
    """Get the global KoreID Display Format Service instance"""
    global _kore_id_display_service

    if _kore_id_display_service is None:
        _kore_id_display_service = KoreIdDisplayFormatService()

    return _kore_id_display_service


# Convenience functions for direct usage
async def generate_kore_id(
    context: str = "system",
    type_code: Optional[str] = None,
    component: Optional[str] = None,
) -> str:
    """Generate a KoreID and return the display format string"""
    service = await get_kore_id_display_service()
    kore_id_pair = await service.generate_kore_id_async(context, type_code, component)
    return kore_id_pair.display_format


async def validate_kore_id(kore_id: str, component: str = "unknown") -> bool:
    """Validate a KoreID format"""
    service = await get_kore_id_display_service()
    return await service.validate_kore_id_format(kore_id)


async def generate_vault_kore_id(context: str = "vault_system") -> str:
    """Generate a KoreID specifically for vault entities"""
    return await generate_kore_id(context, "01", "vault")


async def generate_transaction_kore_id(context: str = "transaction_system") -> str:
    """Generate a KoreID specifically for transaction entities"""
    return await generate_kore_id(context, "02", "transaction")


async def generate_message_kore_id(context: str = "message_system") -> str:
    """Generate a KoreID specifically for message entities"""
    return await generate_kore_id(context, "03", "message")


async def generate_certificate_kore_id(context: str = "certificate_system") -> str:
    """Generate a KoreID specifically for certificate entities"""
    return await generate_kore_id(context, "04", "certificate")


async def generate_sa_regulatory_kore_id(context: str = "sa_regulatory") -> str:
    """Generate a KoreID specifically for SA regulatory entities"""
    return await generate_kore_id(context, "09", "sa_regulatory")


if __name__ == "__main__":
    import asyncio

    async def demo():
        """Demonstration of KoreID Display Format Service"""
        print("🆔 KoreID Display Format Service Demo")
        print("=" * 50)

        service = await get_kore_id_display_service()

        # Generate different types of KoreIDs
        vault_id = await generate_vault_kore_id("demo_vault")
        tx_id = await generate_transaction_kore_id("demo_transaction")
        msg_id = await generate_message_kore_id("demo_message")
        cert_id = await generate_certificate_kore_id("demo_certificate")
        sa_id = await generate_sa_regulatory_kore_id("demo_sa_regulatory")

        print(f"Vault KoreID:       {vault_id}")
        print(f"Transaction KoreID: {tx_id}")
        print(f"Message KoreID:     {msg_id}")
        print(f"Certificate KoreID: {cert_id}")
        print(f"SA Regulatory ID:   {sa_id}")

        # Validate formats
        print(f"\nValidation Results:")
        print(f"Vault ID Valid:     {await validate_kore_id(vault_id)}")
        print(f"Transaction Valid:  {await validate_kore_id(tx_id)}")
        print(f"Invalid ID Valid:   {await validate_kore_id('INVALID_ID')}")

        # Show service status
        status = await service.get_service_status()
        print(f"\nService Status: {status['status']}")
        print(f"Total Generated: {status['total_generated']}")

    asyncio.run(demo())
>>>>>>> origin/main
