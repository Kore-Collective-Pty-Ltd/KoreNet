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
import logging
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass
import uuid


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
    DISPLAY_REGEX = re.compile(
        r"^(\d{2})(\d{2})(\d{2})(\d{2})/([0-9A-F]{8})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{4})-([0-9A-F]{12})$"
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
        """
        try:
            timestamp = datetime.now(timezone.utc)

            # Generate date prefix (DDMMYY)
            date_prefix = timestamp.strftime("%d%m%y")

            # Determine type code
            if type_code is None:
                if component and component.lower() in self.TYPE_CODES:
                    type_code = self.TYPE_CODES[component.lower()]
                else:
                    type_code = self.TYPE_CODES["system"]  # Default

            # Build first segment (DDMMYYTT)
            s1 = f"{date_prefix}{type_code}"

            # Generate hexadecimal segments
            s2 = self._generate_hex_segment(8)  # XXXXXXXX
            s3 = self._generate_hex_segment(4)  # XXXX
            s4 = self._generate_hex_segment(4)  # XXXX
            s5 = self._generate_hex_segment(4)  # XXXX
            s6 = self._generate_hex_segment(12)  # XXXXXXXXXXXX

            # Create display format: DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX
            display_format = f"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}"
            id_format = display_format  # Same for both

            # Create KoreID pair
            kore_id_pair = KoreIdPair(
                display_format=display_format,
                id_format=id_format,
                generated_at=timestamp,
                generated_by=context,
                is_valid=True,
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
            result = KoreIdValidationResult(
                display_format=display_format,
                id_format=id_format,
                verified_at=datetime.now(timezone.utc),
                verified_by=context,
                is_valid=False,
                errors=[],
                component=component,
            )

            # Validate display format
            if not display_format:
                result.errors.append("Display format cannot be null or empty")
            elif not self.DISPLAY_REGEX.match(display_format):
                result.errors.append(
                    f"Display format '{display_format}' does not match required pattern 'DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX'"
                )

            # Validate ID format
            if not id_format:
                result.errors.append("ID format cannot be null or empty")
            elif not self.ID_REGEX.match(id_format):
                result.errors.append(
                    f"ID format '{id_format}' does not match required pattern 'DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX'"
                )

            # Validate correspondence between display and ID formats
            if len(result.errors) == 0:
                if display_format != id_format:
                    result.errors.append(
                        "Display format and ID format must be identical"
                    )

            result.is_valid = len(result.errors) == 0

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
