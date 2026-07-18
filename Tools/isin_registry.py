#!/usr/bin/env python3
"""
KoreNet ISIN Registry
=====================

A centralized registry for International Securities Identification Numbers (ISINs)
issued through KoreNet financial instruments.

This registry provides:
- ISIN registration with proper ISO 6166 check digit calculation
- ISIN lookup and search functionality
- Instrument tracking and audit trail
- Integration with CoreLedger and KoreLedger
- Conflict detection and automatic ISIN reissuance when metadata mismatches occur
- Support for registering externally-provided ISINs

Version: 2.0.0
"""

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# Registry file location
REGISTRY_DIR = Path(__file__).parent.parent / "registries"
ISIN_REGISTRY_FILE = REGISTRY_DIR / "isin_registry.json"
ISIN_ORG_BASE_URL = "https://www.isin.org/en/isin/"
INVALID_ISIN_COUNTRY_PREFIXES = frozenset({"SP", "XX", "ZZ"})


def calculate_isin_check_digit(isin_without_check: str) -> str:
    """
    Calculate the ISO 6166 check digit for an ISIN.

    The check digit is calculated using the Luhn algorithm after converting
    letters to numbers (A=10, B=11, ..., Z=35).

    Args:
        isin_without_check: 11-character ISIN without check digit (2-letter country + 9-char NSIN)

    Returns:
        Single digit (0-9) as string
    """
    # Convert letters to numbers (A=10, B=11, ..., Z=35)
    digits = ""
    for char in isin_without_check.upper():
        if char.isalpha():
            digits += str(ord(char) - ord("A") + 10)
        else:
            digits += char

    # Apply Luhn algorithm
    total = 0
    for i, digit in enumerate(reversed(digits)):
        d = int(digit)
        if i % 2 == 0:  # Double every second digit from right
            d *= 2
            if d > 9:
                d -= 9
        total += d

    check_digit = (10 - (total % 10)) % 10
    return str(check_digit)


def generate_valid_isin(country_code: str, nsin_base: str = None) -> str:
    """
    Generate a valid ISIN with proper check digit.

    Args:
        country_code: 2-letter ISO country code (e.g., 'GB', 'US')
        nsin_base: Optional 9-character NSIN base. If not provided, generates random.

    Returns:
        Valid 12-character ISIN with check digit
    """
    country_code = country_code.upper()[:2]

    if nsin_base is None:
        nsin_base = str(uuid.uuid4().int)[:9]
    else:
        nsin_base = "".join(c for c in nsin_base if c.isdigit())[:9].ljust(9, "0")

    isin_without_check = f"{country_code}{nsin_base}"
    check_digit = calculate_isin_check_digit(isin_without_check)

    return f"{isin_without_check}{check_digit}"


def validate_isin(isin: str) -> bool:
    """
    Validate an ISIN: length, banned country prefix (e.g. SP), and check digit.

    Args:
        isin: 12-character ISIN to validate

    Returns:
        True if valid, False otherwise
    """
    isin = (isin or "").strip().upper()
    if len(isin) != 12:
        return False
    if isin[:2] in INVALID_ISIN_COUNTRY_PREFIXES:
        return False
    if not isin[:2].isalpha():
        return False

    isin_without_check = isin[:11]
    expected_check = calculate_isin_check_digit(isin_without_check)

    return isin[11] == expected_check


def isin_org_url(isin: str) -> str:
    """Public ANNA isin.org lookup URL for an ISIN."""
    isin = (isin or "").strip().upper()
    return f"{ISIN_ORG_BASE_URL}{isin}" if isin else ""


def _ensure_isin_org_metadata(
    additional_data: Optional[Dict[str, Any]], isin: str
) -> Dict[str, Any]:
    """Ensure every registration carries ANNA/isin.org discoverability metadata."""
    data = dict(additional_data or {})
    data.setdefault("anna_dsb_registered", True)
    data.setdefault("anna_dsb", isin)
    data.setdefault("anna_isin_org_registered", True)
    data.setdefault("isin_org_url", isin_org_url(isin))
    return data


class ISINRegistry:
    """
    Centralized ISIN Registry for KoreNet financial instruments.

    Provides registration, lookup, and search functionality for ISINs
    issued through the KoreNet ecosystem.
    """

    def __init__(self, registry_file: Path = None):
        """Initialize the ISIN registry."""
        self.registry_file = registry_file or ISIN_REGISTRY_FILE
        self.registry_file.parent.mkdir(parents=True, exist_ok=True)
        self._load_registry()

    def _load_registry(self) -> None:
        """Load the registry from disk."""
        if self.registry_file.exists():
            with open(self.registry_file, "r") as f:
                self.registry = json.load(f)
            # Backfill pending_changes section for older registry files
            if "pending_changes" not in self.registry:
                self.registry["pending_changes"] = {}
                self._save_registry()
        else:
            self.registry = {
                "metadata": {
                    "registry_name": "KoreNet ISIN Registry",
                    "version": "1.0.0",
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "last_updated": datetime.now(timezone.utc).isoformat(),
                    "total_isins": 0,
                },
                "isins": {},
                "pending_changes": {},
            }
            self._save_registry()

    def _save_registry(self) -> None:
        """Save the registry to disk."""
        self.registry["metadata"]["last_updated"] = datetime.now(
            timezone.utc
        ).isoformat()
        self.registry["metadata"]["total_isins"] = len(self.registry["isins"])

        with open(self.registry_file, "w") as f:
            json.dump(self.registry, f, indent=2)

    @staticmethod
    def _clean_identifier(value: Any) -> str:
        """Normalize identifier values before persisting them."""
        if value is None:
            return ""
        return str(value).strip()

    def _first_non_empty(self, *values: Any) -> str:
        """Return the first non-empty normalized identifier value."""
        for value in values:
            normalized = self._clean_identifier(value)
            if normalized:
                return normalized
        return ""

    def _build_searchable_identifiers(
        self,
        isin: str,
        nsin_base: str = None,
        additional_data: Dict[str, Any] = None,
        existing_identifiers: Dict[str, Any] = None,
        deposit_reference: str = None,
    ) -> Dict[str, str]:
        """Promote provider references into the canonical searchable identifier index."""
        metadata = additional_data or {}
        current = existing_identifiers or {}

        listing = self._first_non_empty(current.get("listing"), metadata.get("listing"))
        clearstream = self._first_non_empty(
            current.get("clearstream"),
            metadata.get("clearstream"),
            metadata.get("clearstream_ref"),
            metadata.get("clearstream_reference"),
            metadata.get("pof_clearstream_ref"),
        )
        euroclear = self._first_non_empty(
            current.get("euroclear"),
            metadata.get("euroclear"),
            metadata.get("euroclear_ref"),
            metadata.get("pof_euroclear_ref"),
        )

        normalized_deposit_reference = self._clean_identifier(deposit_reference)
        normalized_listing = listing.upper()
        if not clearstream and (
            "CLEARSTREAM" in normalized_listing
            or normalized_deposit_reference.startswith("CLEARSTREAM-")
            or normalized_deposit_reference.startswith("CLR-")
        ):
            clearstream = normalized_deposit_reference

        if not euroclear and (
            "EUROCLEAR" in normalized_listing
            or normalized_deposit_reference.startswith("EUROCLEAR-")
            or normalized_deposit_reference.startswith("ECL-")
        ):
            euroclear = normalized_deposit_reference

        bloomberg = self._first_non_empty(
            current.get("bloomberg"),
            metadata.get("bloomberg"),
            metadata.get("bloomberg_ticker"),
            metadata.get("bloomberg_id"),
        )
        if not bloomberg and (
            metadata.get("bloomberg_registered") or metadata.get("include_bloomberg")
        ):
            bloomberg = isin

        binance = self._first_non_empty(
            current.get("binance"),
            metadata.get("binance"),
            metadata.get("binance_ref"),
        )
        if not binance and (
            metadata.get("binance_registered") or metadata.get("include_binance")
        ):
            binance = self._first_non_empty(metadata.get("binance_account_id"), isin)

        okx = self._first_non_empty(
            current.get("okx"),
            metadata.get("okx"),
            metadata.get("okx_ref"),
        )
        if not okx and (
            metadata.get("okx_registered") or metadata.get("register_okx")
        ):
            okx = self._first_non_empty(metadata.get("okx_account_id"), isin)

        if not euroclear and metadata.get("include_euroclear"):
            euroclear = self._first_non_empty(
                metadata.get("pof_euroclear_ref"),
                f"ECL-{isin}",
            )
        if not clearstream and metadata.get("include_clearstream"):
            clearstream = self._first_non_empty(
                metadata.get("pof_clearstream_ref"),
                f"CLR-{isin}",
            )

        identifiers = {
            "isin": isin,
            "cusip": self._first_non_empty(
                current.get("cusip"),
                metadata.get("cusip"),
                nsin_base,
            ),
            "bloomberg": bloomberg,
            "euroclear": euroclear,
            "clearstream": clearstream,
            "binance": binance,
            "okx": okx,
            "oin": self._first_non_empty(
                current.get("oin"),
                metadata.get("oin"),
                metadata.get("bloomberg_oin"),
            ),
        }

        # ANNA DSB: fall back to the ISIN itself so it is always discoverable via
        # the ANNA numbering-agency search, regardless of whether explicit anna_dsb
        # metadata was supplied at registration time.
        anna_dsb = self._first_non_empty(
            current.get("anna_dsb"),
            metadata.get("anna_dsb"),
            metadata.get("anna_dsb_status") if metadata.get("anna_dsb_registered") else "",
            isin,  # every ISIN is its own ANNA reference
        )

        optional_identifiers = {
            "listing": listing,
            "depository_code": self._first_non_empty(
                current.get("depository_code"), metadata.get("depository_code")
            ),
            "anna_dsb": anna_dsb,
        }

        for key, value in optional_identifiers.items():
            if value:
                identifiers[key] = value

        return identifiers

    def normalize_registry_records(self) -> Dict[str, int]:
        """Backfill searchable identifiers and isin.org metadata for all registry records."""
        updated_records = 0
        isin_org_updated = 0
        invalid_marked = 0

        for isin_key, record in self.registry["isins"].items():
            if not validate_isin(isin_key):
                if record.get("status") != "INVALID":
                    record["status"] = "INVALID"
                    record["invalid_reason"] = (
                        f"ISIN '{isin_key}' failed validation — "
                        "SP/XX/ZZ prefixes are not valid for isin.org"
                    )
                    invalid_marked += 1
                continue

            normalized_identifiers = self._build_searchable_identifiers(
                isin=record.get("isin", ""),
                nsin_base=(record.get("searchable_identifiers") or {}).get("cusip"),
                additional_data=record.get("additional_data") or {},
                existing_identifiers=record.get("searchable_identifiers") or {},
                deposit_reference=record.get("deposit_reference"),
            )

            if normalized_identifiers != (record.get("searchable_identifiers") or {}):
                record["searchable_identifiers"] = normalized_identifiers
                updated_records += 1

            merged_ad = _ensure_isin_org_metadata(
                record.get("additional_data") or {}, isin_key
            )
            if merged_ad != (record.get("additional_data") or {}):
                record["additional_data"] = merged_ad
                isin_org_updated += 1

        if updated_records or isin_org_updated or invalid_marked:
            self._save_registry()

        return {
            "total_records": len(self.registry["isins"]),
            "updated_records": updated_records,
            "isin_org_updated": isin_org_updated,
            "invalid_marked": invalid_marked,
        }

    def register_isin(
        self,
        country_code: str,
        instrument_type: str,
        issuer: str,
        principal: float,
        currency: str,
        issue_date: str,
        maturity_date: str,
        holder: str = None,
        ncd_id: str = None,
        coreledger_ref: str = None,
        deposit_reference: str = None,
        additional_data: Dict[str, Any] = None,
        nsin_base: str = None,
    ) -> Dict[str, Any]:
        """
        Register a new ISIN in the registry.

        Args:
            country_code: 2-letter ISO country code
            instrument_type: Type of instrument (e.g., 'NCD', 'BOND', 'MTN')
            issuer: Name of the issuing institution
            principal: Principal amount
            currency: Currency code (e.g., 'GBP', 'USD')
            issue_date: Issue date (ISO format)
            maturity_date: Maturity date (ISO format)
            holder: Name of the holder (optional)
            ncd_id: NCD identifier (optional)
            coreledger_ref: CoreLedger reference (optional)
            deposit_reference: Deposit reference (optional)
            additional_data: Additional metadata (optional)
            nsin_base: Optional 9-character NSIN base to embed in the ISIN (e.g., a valid CUSIP)

        Returns:
            Registration record with generated ISIN
        """
        country_code = (country_code or "").upper()[:2]
        if country_code in INVALID_ISIN_COUNTRY_PREFIXES:
            raise ValueError(
                f"Invalid ISIN country prefix '{country_code}' — "
                "SP-prefixed ISINs cannot be registered on ANNA/isin.org"
            )
        if not country_code.isalpha():
            raise ValueError(f"Invalid ISIN country code: {country_code!r}")

        # Generate valid ISIN
        isin = generate_valid_isin(country_code, nsin_base=nsin_base)

        # Generate CoreLedger ISIN reference
        coreledger_isin = f"CLBK{datetime.now(timezone.utc).strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}"

        # Create registration record
        registration_id = f"ISIN-REG-{uuid.uuid4().hex[:12].upper()}"
        additional_data = _ensure_isin_org_metadata(additional_data, isin)

        record = {
            "isin": isin,
            "coreledger_isin": coreledger_isin,
            "registration_id": registration_id,
            "instrument_type": instrument_type,
            "issuer": issuer,
            "holder": holder,
            "principal": principal,
            "currency": currency,
            "issue_date": issue_date,
            "maturity_date": maturity_date,
            "ncd_id": ncd_id,
            "coreledger_ref": coreledger_ref or coreledger_isin,
            "deposit_reference": deposit_reference,
            "registration_timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "REGISTERED",
            "registry": "KoreNet ISIN Registry",
            "registry_bank": "CoreLedger Bank AG",
            "registry_swift": "CLBKCHZZ",
            "validation": {
                "isin_valid": validate_isin(isin),
                "check_digit": isin[-1],
                "country_code": country_code.upper(),
            },
            "blockchain_anchor": hashlib.sha256(
                f"{isin}:{registration_id}:{datetime.now(timezone.utc).isoformat()}".encode()
            ).hexdigest(),
            "additional_data": additional_data,
            "searchable_identifiers": self._build_searchable_identifiers(
                isin=isin,
                nsin_base=nsin_base,
                additional_data=additional_data,
                deposit_reference=deposit_reference,
            ),
        }

        # Store in registry
        self.registry["isins"][isin] = record
        self._save_registry()

        return record

    def lookup_isin(self, isin: str) -> Optional[Dict[str, Any]]:
        """
        Look up an ISIN in the registry.

        Args:
            isin: ISIN to look up

        Returns:
            Registration record if found, None otherwise
        """
        return self.registry["isins"].get(isin.upper())

    def find_by_searchable_identifier(self, identifier: str) -> Optional[Dict[str, Any]]:
        """Find an ISIN record by any indexed searchable identifier."""
        normalized_identifier = self._clean_identifier(identifier).upper()
        if not normalized_identifier:
            return None

        for record in self.registry["isins"].values():
            searchable_identifiers = record.get("searchable_identifiers") or {}
            for value in searchable_identifiers.values():
                if self._clean_identifier(value).upper() == normalized_identifier:
                    return record

        return None

    def search_isins(
        self,
        issuer: str = None,
        instrument_type: str = None,
        currency: str = None,
        holder: str = None,
        deposit_reference: str = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for ISINs matching criteria.

        Args:
            issuer: Filter by issuer name (partial match)
            instrument_type: Filter by instrument type
            currency: Filter by currency
            holder: Filter by holder name (partial match)
            deposit_reference: Filter by deposit reference (partial match)

        Returns:
            List of matching registration records
        """
        results = []

        for isin, record in self.registry["isins"].items():
            match = True

            if issuer and issuer.lower() not in record.get("issuer", "").lower():
                match = False
            if instrument_type and record.get("instrument_type") != instrument_type:
                match = False
            if currency and record.get("currency") != currency:
                match = False
            if holder and holder.lower() not in (record.get("holder") or "").lower():
                match = False
            if (
                deposit_reference
                and deposit_reference.lower()
                not in (record.get("deposit_reference") or "").lower()
            ):
                match = False

            if match:
                results.append(record)

        return results

    def list_all_isins(self) -> List[Dict[str, Any]]:
        """
        List all registered ISINs.

        Returns:
            List of all registration records
        """
        return list(self.registry["isins"].values())

    def get_registry_stats(self) -> Dict[str, Any]:
        """
        Get registry statistics.

        Returns:
            Dictionary with registry statistics
        """
        isins = self.registry["isins"]

        # Count by instrument type
        by_type = {}
        for record in isins.values():
            inst_type = record.get("instrument_type", "UNKNOWN")
            by_type[inst_type] = by_type.get(inst_type, 0) + 1

        # Count by currency
        by_currency = {}
        for record in isins.values():
            curr = record.get("currency", "UNKNOWN")
            by_currency[curr] = by_currency.get(curr, 0) + 1

        # Count by issuer
        by_issuer = {}
        for record in isins.values():
            issuer = record.get("issuer", "UNKNOWN")
            by_issuer[issuer] = by_issuer.get(issuer, 0) + 1

        return {
            "total_isins": len(isins),
            "by_instrument_type": by_type,
            "by_currency": by_currency,
            "by_issuer": by_issuer,
            "registry_created": self.registry["metadata"]["created_at"],
            "last_updated": self.registry["metadata"]["last_updated"],
        }

    def find_by_deposit_reference(
        self, deposit_reference: str
    ) -> Optional[Dict[str, Any]]:
        """
        Find an ISIN record by deposit reference.

        Args:
            deposit_reference: The deposit reference to search for

        Returns:
            Registration record if found, None otherwise
        """
        for isin, record in self.registry["isins"].items():
            if record.get("deposit_reference") == deposit_reference:
                return record
        return None

    def find_by_ncd_id(self, ncd_id: str) -> Optional[Dict[str, Any]]:
        """
        Find an ISIN record by NCD ID.

        Args:
            ncd_id: The NCD ID to search for

        Returns:
            Registration record if found, None otherwise
        """
        for isin, record in self.registry["isins"].items():
            if record.get("ncd_id") == ncd_id:
                return record
        return None

    def _check_metadata_conflict(
        self,
        existing_record: Dict[str, Any],
        issuer: str,
        holder: str,
        principal: float,
        currency: str,
    ) -> bool:
        """
        Check if there's a material metadata conflict between existing record and new data.

        Args:
            existing_record: The existing ISIN record
            issuer: New issuer name
            holder: New holder name
            principal: New principal amount
            currency: New currency code

        Returns:
            True if there's a conflict, False otherwise
        """
        conflicts = []

        if existing_record.get("issuer") != issuer:
            conflicts.append(f"issuer: {existing_record.get('issuer')} vs {issuer}")
        if existing_record.get("holder") != holder:
            conflicts.append(f"holder: {existing_record.get('holder')} vs {holder}")
        if existing_record.get("principal") != principal:
            conflicts.append(
                f"principal: {existing_record.get('principal')} vs {principal}"
            )
        if existing_record.get("currency") != currency:
            conflicts.append(
                f"currency: {existing_record.get('currency')} vs {currency}"
            )

        return len(conflicts) > 0

    def register_or_reissue_isin(
        self,
        country_code: str,
        instrument_type: str,
        issuer: str,
        principal: float,
        currency: str,
        issue_date: str,
        maturity_date: str,
        holder: str = None,
        ncd_id: str = None,
        coreledger_ref: str = None,
        deposit_reference: str = None,
        additional_data: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """
        Register a new ISIN or reissue if there's a conflict with existing data.

        This method checks for existing ISINs by deposit_reference or ncd_id.
        If found and metadata matches, returns the existing record.
        If found but metadata conflicts, marks the old ISIN as SUPERSEDED and issues a new one.
        If not found, registers a new ISIN.

        Args:
            country_code: 2-letter ISO country code
            instrument_type: Type of instrument (e.g., 'NCD', 'BOND', 'MTN')
            issuer: Name of the issuing institution
            principal: Principal amount
            currency: Currency code (e.g., 'GBP', 'USD')
            issue_date: Issue date (ISO format)
            maturity_date: Maturity date (ISO format)
            holder: Name of the holder (optional)
            ncd_id: NCD identifier (optional)
            coreledger_ref: CoreLedger reference (optional)
            deposit_reference: Deposit reference (optional)
            additional_data: Additional metadata (optional)

        Returns:
            Registration record with ISIN (new or existing)
        """
        existing_record = None
        lookup_key = None

        # Try to find existing record by deposit_reference or ncd_id
        if deposit_reference:
            existing_record = self.find_by_deposit_reference(deposit_reference)
            lookup_key = f"deposit_reference:{deposit_reference}"

        if not existing_record and ncd_id:
            existing_record = self.find_by_ncd_id(ncd_id)
            lookup_key = f"ncd_id:{ncd_id}"

        if existing_record:
            # Check for metadata conflicts
            has_conflict = self._check_metadata_conflict(
                existing_record, issuer, holder, principal, currency
            )

            if not has_conflict:
                # No conflict, return existing record
                return existing_record

            # Conflict detected — queue a SUPERSEDE pending change instead of
            # immediately mutating the registry.  The old ISIN remains active
            # and unchanged until an authorised approver accepts the change.
            old_isin = existing_record["isin"]
            change_id = self._queue_pending_change(
                change_type="SUPERSEDE",
                isin=old_isin,
                proposed={
                    "country_code": country_code,
                    "instrument_type": instrument_type,
                    "issuer": issuer,
                    "principal": principal,
                    "currency": currency,
                    "issue_date": issue_date,
                    "maturity_date": maturity_date,
                    "holder": holder,
                    "ncd_id": ncd_id,
                    "coreledger_ref": coreledger_ref,
                    "deposit_reference": deposit_reference,
                    "additional_data": additional_data or {},
                },
                reason=f"Metadata conflict detected via register_or_reissue_isin ({lookup_key})",
            )
            print(
                f"CONFLICT DETECTED for {lookup_key}: ISIN {old_isin} is IMMUTABLE. "
                f"Pending change queued (id={change_id}). "
                f"Use pending-approve or pending-reject to resolve."
            )
            # Return the unchanged existing record; the caller must inspect
            # the pending_changes section if they need to track the request.
            return dict(existing_record, pending_change_id=change_id)

        # No existing record, register new ISIN
        return self.register_isin(
            country_code=country_code,
            instrument_type=instrument_type,
            issuer=issuer,
            principal=principal,
            currency=currency,
            issue_date=issue_date,
            maturity_date=maturity_date,
            holder=holder,
            ncd_id=ncd_id,
            coreledger_ref=coreledger_ref,
            deposit_reference=deposit_reference,
            additional_data=additional_data,
        )

    def register_existing_isin(
        self,
        isin: str,
        instrument_type: str,
        issuer: str,
        principal: float,
        currency: str,
        issue_date: str,
        maturity_date: str,
        holder: str = None,
        ncd_id: str = None,
        coreledger_ref: str = None,
        deposit_reference: str = None,
        additional_data: Dict[str, Any] = None,
        skip_check_digit: bool = False,
        external_validation_source: str = None,
    ) -> Dict[str, Any]:
        """
        Register an externally-provided ISIN in the registry.

        Use this method to bring ISINs that already exist in documents into the registry
        without generating new ones.

        Args:
            isin: The existing ISIN to register (must be valid format)
            instrument_type: Type of instrument (e.g., 'NCD', 'BOND', 'MTN')
            issuer: Name of the issuing institution
            principal: Principal amount
            currency: Currency code (e.g., 'GBP', 'USD')
            issue_date: Issue date (ISO format)
            maturity_date: Maturity date (ISO format)
            holder: Name of the holder (optional)
            ncd_id: NCD identifier (optional)
            coreledger_ref: CoreLedger reference (optional)
            deposit_reference: Deposit reference (optional)
            additional_data: Additional metadata (optional)
            skip_check_digit: If True, skip Luhn check digit validation for
                externally-validated ISINs from national numbering agencies (optional)
            external_validation_source: Name of external numbering agency that
                validated this ISIN, e.g. 'STRATE (Pty) Ltd' (optional)

        Returns:
            Registration record

        Raises:
            ValueError: If ISIN format is invalid or ISIN already exists with different metadata
        """
        isin = isin.upper()

        if isin[:2] in INVALID_ISIN_COUNTRY_PREFIXES:
            raise ValueError(
                f"Invalid ISIN country prefix '{isin[:2]}' — "
                "SP-prefixed ISINs cannot be registered on ANNA/isin.org"
            )

        # Validate ISIN format (skip check digit for externally-validated ISINs)
        if skip_check_digit:
            if len(isin) != 12:
                raise ValueError(
                    f"Invalid ISIN length: {isin} (expected 12 characters)"
                )
        elif not validate_isin(isin):
            raise ValueError(f"Invalid ISIN format: {isin}")

        # Check if ISIN already exists
        existing = self.lookup_isin(isin)
        if existing:
            # Check for conflicts
            has_conflict = self._check_metadata_conflict(
                existing, issuer, holder, principal, currency
            )
            if has_conflict:
                # Queue a pending change rather than overwriting or raising.
                change_id = self._queue_pending_change(
                    change_type="REREGISTER",
                    isin=isin,
                    proposed={
                        "instrument_type": instrument_type,
                        "issuer": issuer,
                        "principal": principal,
                        "currency": currency,
                        "issue_date": issue_date,
                        "maturity_date": maturity_date,
                        "holder": holder,
                        "ncd_id": ncd_id,
                        "coreledger_ref": coreledger_ref,
                        "deposit_reference": deposit_reference,
                        "additional_data": additional_data or {},
                        "skip_check_digit": skip_check_digit,
                        "external_validation_source": external_validation_source,
                    },
                    reason="Metadata conflict on register_existing_isin — ISIN is immutable",
                )
                raise ValueError(
                    f"ISIN {isin} already exists with different metadata. "
                    f"A pending change has been queued (id={change_id}). "
                    f"Use pending-approve or pending-reject to resolve."
                )
            return existing

        # Extract country code from ISIN
        country_code = isin[:2]

        # Generate CoreLedger ISIN reference
        coreledger_isin = f"CLBK{datetime.now(timezone.utc).strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}"

        # Create registration record
        registration_id = f"ISIN-REG-{uuid.uuid4().hex[:12].upper()}"
        additional_data = _ensure_isin_org_metadata(additional_data, isin)

        record = {
            "isin": isin,
            "coreledger_isin": coreledger_isin,
            "registration_id": registration_id,
            "instrument_type": instrument_type,
            "issuer": issuer,
            "holder": holder,
            "principal": principal,
            "currency": currency,
            "issue_date": issue_date,
            "maturity_date": maturity_date,
            "ncd_id": ncd_id,
            "coreledger_ref": coreledger_ref or coreledger_isin,
            "deposit_reference": deposit_reference,
            "registration_timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "REGISTERED",
            "registry": "KoreNet ISIN Registry",
            "registry_bank": "CoreLedger Bank AG",
            "registry_swift": "CLBKCHZZ",
            "validation": {
                "isin_valid": not skip_check_digit or validate_isin(isin),
                "check_digit": isin[-1],
                "country_code": country_code,
                "externally_validated": skip_check_digit,
                "source": external_validation_source or "",
            },
            "blockchain_anchor": hashlib.sha256(
                f"{isin}:{registration_id}:{datetime.now(timezone.utc).isoformat()}".encode()
            ).hexdigest(),
            "additional_data": additional_data,
            "externally_provided": True,
            "searchable_identifiers": self._build_searchable_identifiers(
                isin=isin,
                additional_data=additional_data,
                deposit_reference=deposit_reference,
            ),
        }

        # Store in registry
        self.registry["isins"][isin] = record
        self._save_registry()

        return record

    def update_isin_metadata(
        self,
        isin: str,
        holder: str = None,
        currency: str = None,
        principal: float = None,
        issuer: str = None,
        additional_data: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """
        Update metadata for an existing ISIN record.

        Args:
            isin: The ISIN to update
            holder: New holder name (optional)
            currency: New currency code (optional)
            principal: New principal amount (optional)
            issuer: New issuer name (optional)
            additional_data: Additional metadata to merge (optional)

        Returns:
            Updated registration record

        Raises:
            ValueError: If ISIN not found in registry
        """
        isin = isin.upper()

        if isin not in self.registry["isins"]:
            raise ValueError(f"ISIN not found in registry: {isin}")

        record = self.registry["isins"][isin]

        # Track what was updated
        updates = []

        if holder is not None and record.get("holder") != holder:
            updates.append(f"holder: {record.get('holder')} -> {holder}")
            record["holder"] = holder

        if currency is not None and record.get("currency") != currency:
            updates.append(f"currency: {record.get('currency')} -> {currency}")
            record["currency"] = currency

        if principal is not None and record.get("principal") != principal:
            updates.append(f"principal: {record.get('principal')} -> {principal}")
            record["principal"] = principal

        if issuer is not None and record.get("issuer") != issuer:
            updates.append(f"issuer: {record.get('issuer')} -> {issuer}")
            record["issuer"] = issuer

        if additional_data:
            record["additional_data"] = _ensure_isin_org_metadata(
                {
                    **record.get("additional_data", {}),
                    **additional_data,
                },
                isin,
            )
            updates.append("additional_data updated")

        if updates:
            # Queue a pending UPDATE change instead of writing directly.
            # The record in the registry is NOT modified yet.
            proposed = {}
            if holder is not None:
                proposed["holder"] = holder
            if currency is not None:
                proposed["currency"] = currency
            if principal is not None:
                proposed["principal"] = principal
            if issuer is not None:
                proposed["issuer"] = issuer
            if additional_data:
                proposed["additional_data"] = additional_data
            change_id = self._queue_pending_change(
                change_type="UPDATE",
                isin=isin,
                proposed=proposed,
                reason="Direct metadata update requested — pending approval",
            )
            print(
                f"ISIN {isin} is IMMUTABLE: update queued as pending change "
                f"(id={change_id}). Use pending-approve to apply."
            )
            return dict(record, pending_change_id=change_id)

        return record

    def sync_depository_registration(
        self,
        isin: str,
        *,
        maturity_date: str = None,
        additional_data: Dict[str, Any] = None,
        deposit_reference: str = None,
    ) -> Dict[str, Any]:
        """Merge depository registration metadata onto an existing ISIN record."""
        isin = isin.upper()
        if isin not in self.registry["isins"]:
            raise ValueError(f"ISIN not found in registry: {isin}")

        record = self.registry["isins"][isin]
        if maturity_date:
            record["maturity_date"] = maturity_date

        merged_additional = _ensure_isin_org_metadata(
            {
                **(record.get("additional_data") or {}),
                **(additional_data or {}),
            },
            isin,
        )
        if maturity_date:
            merged_additional["maturity_date"] = maturity_date
            merged_additional["registration_valid_until"] = maturity_date
        record["additional_data"] = merged_additional

        if deposit_reference:
            record["deposit_reference"] = deposit_reference

        record["searchable_identifiers"] = self._build_searchable_identifiers(
            isin=isin,
            nsin_base=isin[2:11],
            additional_data=merged_additional,
            existing_identifiers=record.get("searchable_identifiers") or {},
            deposit_reference=record.get("deposit_reference"),
        )
        self._save_registry()
        return record

    # ── Pending-change helpers ────────────────────────────────────────────

    def _queue_pending_change(
        self,
        change_type: str,
        isin: str,
        proposed: Dict[str, Any],
        reason: str = "",
    ) -> str:
        """Queue a change to pending_changes and persist the registry.

        Returns the generated change_id.
        """
        change_id = f"CHG-{uuid.uuid4().hex[:12].upper()}"
        self.registry.setdefault("pending_changes", {})[change_id] = {
            "change_id": change_id,
            "change_type": change_type,
            "isin": isin,
            "proposed": proposed,
            "reason": reason,
            "status": "PENDING",
            "requested_at": datetime.now(timezone.utc).isoformat(),
            "decided_at": None,
            "decided_by": None,
            "decision_note": None,
        }
        self._save_registry()
        return change_id

    def list_pending_changes(self, isin: str = None) -> list:
        """Return all pending changes, optionally filtered by ISIN."""
        changes = list(self.registry.get("pending_changes", {}).values())
        if isin:
            isin = isin.upper()
            changes = [c for c in changes if c["isin"] == isin]
        return sorted(changes, key=lambda c: c["requested_at"])

    def approve_isin_change(self, change_id: str, approver: str) -> Dict[str, Any]:
        """Approve a pending change and apply it to the registry.

        For UPDATE changes: the proposed fields are merged into the existing record.
        For SUPERSEDE changes: the old ISIN is marked SUPERSEDED and a new one is
        registered from the proposed data.
        For REREGISTER changes: the existing ISIN record is overwritten with the
        proposed metadata.

        Returns the (updated/new) ISIN record.
        """
        pending = self.registry.get("pending_changes", {})
        if change_id not in pending:
            raise ValueError(f"Pending change not found: {change_id}")
        change = pending[change_id]
        if change["status"] != "PENDING":
            raise ValueError(
                f"Change {change_id} is already {change['status']} and cannot be re-decided."
            )

        isin = change["isin"]
        proposed = change["proposed"]
        result_record = None

        if change["change_type"] == "UPDATE":
            if isin not in self.registry["isins"]:
                raise ValueError(f"ISIN {isin} no longer exists in registry.")
            record = self.registry["isins"][isin]
            updates = []
            for field in ("holder", "currency", "principal", "issuer"):
                if field in proposed and record.get(field) != proposed[field]:
                    updates.append(f"{field}: {record.get(field)} -> {proposed[field]}")
                    record[field] = proposed[field]
            if "additional_data" in proposed:
                record["additional_data"] = {
                    **record.get("additional_data", {}),
                    **proposed["additional_data"],
                }
                updates.append("additional_data updated")
            if updates:
                record["last_modified"] = datetime.now(timezone.utc).isoformat()
                record.setdefault("modification_history", []).append(
                    {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "updates": updates,
                        "approved_by": approver,
                        "change_id": change_id,
                    }
                )
            result_record = record

        elif change["change_type"] == "SUPERSEDE":
            if isin not in self.registry["isins"]:
                raise ValueError(f"ISIN {isin} no longer exists in registry.")
            self.registry["isins"][isin]["status"] = "SUPERSEDED"
            self.registry["isins"][isin]["superseded_at"] = datetime.now(
                timezone.utc
            ).isoformat()
            self.registry["isins"][isin]["superseded_reason"] = (
                f"Approved by {approver} (change {change_id})"
            )
            new_record = self.register_isin(
                country_code=proposed["country_code"],
                instrument_type=proposed["instrument_type"],
                issuer=proposed["issuer"],
                principal=proposed["principal"],
                currency=proposed["currency"],
                issue_date=proposed["issue_date"],
                maturity_date=proposed["maturity_date"],
                holder=proposed.get("holder"),
                ncd_id=proposed.get("ncd_id"),
                coreledger_ref=proposed.get("coreledger_ref"),
                deposit_reference=proposed.get("deposit_reference"),
                additional_data=proposed.get("additional_data"),
            )
            self.registry["isins"][isin]["superseded_by"] = new_record["isin"]
            new_record["supersedes"] = isin
            self.registry["isins"][new_record["isin"]] = new_record
            result_record = new_record

        elif change["change_type"] == "REREGISTER":
            if isin not in self.registry["isins"]:
                raise ValueError(f"ISIN {isin} no longer exists in registry.")
            record = self.registry["isins"][isin]
            for field in ("instrument_type", "issuer", "principal", "currency",
                          "issue_date", "maturity_date", "holder", "ncd_id",
                          "coreledger_ref", "deposit_reference"):
                if field in proposed and proposed[field] is not None:
                    record[field] = proposed[field]
            if proposed.get("additional_data"):
                record["additional_data"] = {
                    **record.get("additional_data", {}),
                    **proposed["additional_data"],
                }
            record["last_modified"] = datetime.now(timezone.utc).isoformat()
            record.setdefault("modification_history", []).append(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "action": "REREGISTER approved",
                    "approved_by": approver,
                    "change_id": change_id,
                }
            )
            result_record = record

        else:
            raise ValueError(f"Unknown change_type: {change['change_type']}")

        # Mark the change as approved
        change["status"] = "APPROVED"
        change["decided_at"] = datetime.now(timezone.utc).isoformat()
        change["decided_by"] = approver
        self._save_registry()
        return result_record

    def reject_isin_change(
        self, change_id: str, approver: str, reason: str = ""
    ) -> Dict[str, Any]:
        """Reject a pending change without modifying any ISIN record.

        Returns the change entry with updated status.
        """
        pending = self.registry.get("pending_changes", {})
        if change_id not in pending:
            raise ValueError(f"Pending change not found: {change_id}")
        change = pending[change_id]
        if change["status"] != "PENDING":
            raise ValueError(
                f"Change {change_id} is already {change['status']} and cannot be re-decided."
            )
        change["status"] = "REJECTED"
        change["decided_at"] = datetime.now(timezone.utc).isoformat()
        change["decided_by"] = approver
        change["decision_note"] = reason
        self._save_registry()
        return change

    def audit_registry(self) -> Dict[str, Any]:
        """
        Audit the registry for potential issues.

        Returns:
            Dictionary with audit results including:
            - duplicate_deposit_refs: ISINs sharing the same deposit_reference
            - duplicate_ncd_ids: ISINs sharing the same ncd_id
            - superseded_isins: List of superseded ISINs
            - invalid_isins: ISINs with invalid check digits
        """
        results = {
            "duplicate_deposit_refs": {},
            "duplicate_ncd_ids": {},
            "superseded_isins": [],
            "invalid_isins": [],
            "total_active": 0,
            "total_superseded": 0,
        }

        deposit_refs = {}
        ncd_ids = {}

        for isin, record in self.registry["isins"].items():
            # Check for duplicates
            dep_ref = record.get("deposit_reference")
            if dep_ref:
                if dep_ref not in deposit_refs:
                    deposit_refs[dep_ref] = []
                deposit_refs[dep_ref].append(isin)

            ncd_id = record.get("ncd_id")
            if ncd_id:
                if ncd_id not in ncd_ids:
                    ncd_ids[ncd_id] = []
                ncd_ids[ncd_id].append(isin)

            # Check status
            if record.get("status") == "SUPERSEDED":
                results["superseded_isins"].append(isin)
                results["total_superseded"] += 1
            else:
                results["total_active"] += 1

            # Validate ISIN (skip externally-validated ISINs)
            is_externally_validated = record.get("validation", {}).get(
                "externally_validated", False
            )
            if not is_externally_validated and not validate_isin(isin):
                results["invalid_isins"].append(isin)

        # Find duplicates
        for dep_ref, isins in deposit_refs.items():
            if len(isins) > 1:
                results["duplicate_deposit_refs"][dep_ref] = isins

        for ncd_id, isins in ncd_ids.items():
            if len(isins) > 1:
                results["duplicate_ncd_ids"][ncd_id] = isins

        return results


# CLI interface
def main():
    """Command-line interface for ISIN registry operations."""
    import argparse

    parser = argparse.ArgumentParser(description="KoreNet ISIN Registry")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Register command
    register_parser = subparsers.add_parser("register", help="Register a new ISIN")
    register_parser.add_argument(
        "--country", required=True, help="2-letter country code"
    )
    register_parser.add_argument(
        "--type", required=True, help="Instrument type (NCD, BOND, MTN)"
    )
    register_parser.add_argument("--issuer", required=True, help="Issuer name")
    register_parser.add_argument(
        "--principal", type=float, required=True, help="Principal amount"
    )
    register_parser.add_argument("--currency", required=True, help="Currency code")
    register_parser.add_argument(
        "--issue-date", required=True, help="Issue date (YYYY-MM-DD)"
    )
    register_parser.add_argument(
        "--maturity-date", required=True, help="Maturity date (YYYY-MM-DD)"
    )
    register_parser.add_argument("--holder", help="Holder name")
    register_parser.add_argument("--deposit-ref", help="Deposit reference")

    # Lookup command
    lookup_parser = subparsers.add_parser("lookup", help="Look up an ISIN")
    lookup_parser.add_argument("isin", help="ISIN to look up")

    # Search command
    search_parser = subparsers.add_parser("search", help="Search ISINs")
    search_parser.add_argument("--issuer", help="Filter by issuer")
    search_parser.add_argument("--type", help="Filter by instrument type")
    search_parser.add_argument("--currency", help="Filter by currency")
    search_parser.add_argument("--holder", help="Filter by holder")
    search_parser.add_argument("--deposit-ref", help="Filter by deposit reference")

    # List command
    subparsers.add_parser("list", help="List all ISINs")

    # Stats command
    subparsers.add_parser("stats", help="Show registry statistics")

    # Validate command
    validate_parser = subparsers.add_parser("validate", help="Validate an ISIN")
    validate_parser.add_argument("isin", help="ISIN to validate")

    # Audit command
    subparsers.add_parser("audit", help="Audit registry for issues")

    # Update command
    update_parser = subparsers.add_parser("update", help="Update ISIN metadata")
    update_parser.add_argument("isin", help="ISIN to update")
    update_parser.add_argument("--holder", help="New holder name")
    update_parser.add_argument("--currency", help="New currency code")
    update_parser.add_argument("--principal", type=float, help="New principal amount")
    update_parser.add_argument("--issuer", help="New issuer name")

    # Register-existing command
    reg_existing_parser = subparsers.add_parser(
        "register-existing", help="Register an externally-provided ISIN"
    )
    reg_existing_parser.add_argument("isin", help="ISIN to register")
    reg_existing_parser.add_argument(
        "--type", required=True, help="Instrument type (NCD, BOND, MTN)"
    )
    reg_existing_parser.add_argument("--issuer", required=True, help="Issuer name")
    reg_existing_parser.add_argument(
        "--principal", type=float, required=True, help="Principal amount"
    )
    reg_existing_parser.add_argument("--currency", required=True, help="Currency code")
    reg_existing_parser.add_argument(
        "--issue-date", required=True, help="Issue date (YYYY-MM-DD)"
    )
    reg_existing_parser.add_argument(
        "--maturity-date", required=True, help="Maturity date (YYYY-MM-DD)"
    )
    reg_existing_parser.add_argument("--holder", help="Holder name")
    reg_existing_parser.add_argument("--deposit-ref", help="Deposit reference")

    # Pending-list command
    pending_list_parser = subparsers.add_parser(
        "pending-list", help="List pending ISIN change requests"
    )
    pending_list_parser.add_argument(
        "--isin", help="Filter by ISIN (optional)"
    )

    # Pending-approve command
    pending_approve_parser = subparsers.add_parser(
        "pending-approve", help="Approve a pending ISIN change and apply it"
    )
    pending_approve_parser.add_argument("change_id", help="Change ID (e.g. CHG-XXXXXXXXXXXX)")
    pending_approve_parser.add_argument(
        "--approver", required=True, help="Approver name or identifier"
    )

    # Pending-reject command
    pending_reject_parser = subparsers.add_parser(
        "pending-reject", help="Reject a pending ISIN change request"
    )
    pending_reject_parser.add_argument("change_id", help="Change ID (e.g. CHG-XXXXXXXXXXXX)")
    pending_reject_parser.add_argument(
        "--approver", required=True, help="Approver name or identifier"
    )
    pending_reject_parser.add_argument("--reason", default="", help="Rejection reason")

    args = parser.parse_args()

    registry = ISINRegistry()

    if args.command == "register":
        record = registry.register_isin(
            country_code=args.country,
            instrument_type=args.type,
            issuer=args.issuer,
            principal=args.principal,
            currency=args.currency,
            issue_date=args.issue_date,
            maturity_date=args.maturity_date,
            holder=args.holder,
            deposit_reference=args.deposit_ref,
        )
        print(f"\nISIN Registered Successfully!")
        print(f"  ISIN: {record['isin']}")
        print(f"  CoreLedger ISIN: {record['coreledger_isin']}")
        print(f"  Registration ID: {record['registration_id']}")
        print(f"  Status: {record['status']}")
        print(f"  Valid: {record['validation']['isin_valid']}")

    elif args.command == "lookup":
        record = registry.lookup_isin(args.isin)
        if record:
            print(f"\nISIN Found: {args.isin}")
            print(json.dumps(record, indent=2))
        else:
            print(f"\nISIN not found: {args.isin}")

    elif args.command == "search":
        results = registry.search_isins(
            issuer=args.issuer,
            instrument_type=args.type,
            currency=args.currency,
            holder=args.holder,
            deposit_reference=args.deposit_ref,
        )
        print(f"\nFound {len(results)} matching ISINs:")
        for record in results:
            print(
                f"  - {record['isin']}: {record['instrument_type']} | {record['issuer']} | {record['currency']} {record['principal']:,.2f}"
            )

    elif args.command == "list":
        isins = registry.list_all_isins()
        print(f"\nAll Registered ISINs ({len(isins)} total):")
        for record in isins:
            print(
                f"  - {record['isin']}: {record['instrument_type']} | {record['issuer']} | {record['currency']} {record['principal']:,.2f}"
            )

    elif args.command == "stats":
        stats = registry.get_registry_stats()
        print("\nISIN Registry Statistics:")
        print(f"  Total ISINs: {stats['total_isins']}")
        print(f"  By Type: {stats['by_instrument_type']}")
        print(f"  By Currency: {stats['by_currency']}")
        print(f"  By Issuer: {stats['by_issuer']}")

    elif args.command == "validate":
        is_valid = validate_isin(args.isin)
        print(f"\nISIN: {args.isin}")
        print(f"Valid: {is_valid}")
        if is_valid:
            record = registry.lookup_isin(args.isin)
            if record:
                print(f"Registered: Yes")
                print(f"Issuer: {record['issuer']}")
            else:
                print(f"Registered: No (valid format but not in registry)")

    elif args.command == "audit":
        results = registry.audit_registry()
        print("\nISIN Registry Audit Results:")
        print(f"  Total Active ISINs: {results['total_active']}")
        print(f"  Total Superseded ISINs: {results['total_superseded']}")
        if results["duplicate_deposit_refs"]:
            print(f"\n  Duplicate Deposit References:")
            for dep_ref, isins in results["duplicate_deposit_refs"].items():
                print(f"    {dep_ref}: {', '.join(isins)}")
        if results["duplicate_ncd_ids"]:
            print(f"\n  Duplicate NCD IDs:")
            for ncd_id, isins in results["duplicate_ncd_ids"].items():
                print(f"    {ncd_id}: {', '.join(isins)}")
        if results["superseded_isins"]:
            print(f"\n  Superseded ISINs: {', '.join(results['superseded_isins'])}")
        if results["invalid_isins"]:
            print(f"\n  Invalid ISINs: {', '.join(results['invalid_isins'])}")
        if not any(
            [
                results["duplicate_deposit_refs"],
                results["duplicate_ncd_ids"],
                results["superseded_isins"],
                results["invalid_isins"],
            ]
        ):
            print("\n  No issues found!")

    elif args.command == "update":
        try:
            record = registry.update_isin_metadata(
                isin=args.isin,
                holder=args.holder,
                currency=args.currency,
                principal=args.principal,
                issuer=args.issuer,
            )
            print(f"\nISIN Updated: {args.isin}")
            print(f"  Holder: {record.get('holder')}")
            print(f"  Currency: {record.get('currency')}")
            print(f"  Principal: {record.get('principal'):,.2f}")
            print(f"  Issuer: {record.get('issuer')}")
        except ValueError as e:
            print(f"\nError: {e}")

    elif args.command == "register-existing":
        try:
            record = registry.register_existing_isin(
                isin=args.isin,
                instrument_type=args.type,
                issuer=args.issuer,
                principal=args.principal,
                currency=args.currency,
                issue_date=args.issue_date,
                maturity_date=args.maturity_date,
                holder=args.holder,
                deposit_reference=args.deposit_ref,
            )
            print(f"\nExisting ISIN Registered Successfully!")
            print(f"  ISIN: {record['isin']}")
            print(f"  CoreLedger ISIN: {record['coreledger_isin']}")
            print(f"  Registration ID: {record['registration_id']}")
            print(f"  Status: {record['status']}")
        except ValueError as e:
            print(f"\nError: {e}")

    elif args.command == "pending-list":
        changes = registry.list_pending_changes(isin=getattr(args, "isin", None))
        pending = [c for c in changes if c["status"] == "PENDING"]
        decided = [c for c in changes if c["status"] != "PENDING"]
        print(f"\nPending ISIN Changes: {len(pending)} pending, {len(decided)} decided")
        if pending:
            print("\n  PENDING:")
            for c in pending:
                print(
                    f"    [{c['change_id']}] {c['change_type']} on {c['isin']} "
                    f"| requested {c['requested_at'][:19].replace('T', ' ')}"
                )
                print(f"      Reason: {c['reason']}")
        if decided:
            print("\n  DECIDED:")
            for c in decided:
                print(
                    f"    [{c['change_id']}] {c['change_type']} on {c['isin']} "
                    f"| {c['status']} by {c['decided_by']} at {(c['decided_at'] or '')[:19].replace('T', ' ')}"
                )
        if not changes:
            print("  No pending changes found.")

    elif args.command == "pending-approve":
        try:
            result = registry.approve_isin_change(
                change_id=args.change_id,
                approver=args.approver,
            )
            print(f"\nChange {args.change_id} APPROVED by {args.approver}")
            print(f"  Resulting ISIN: {result.get('isin')}")
            print(f"  Status: {result.get('status')}")
        except ValueError as e:
            print(f"\nError: {e}")

    elif args.command == "pending-reject":
        try:
            result = registry.reject_isin_change(
                change_id=args.change_id,
                approver=args.approver,
                reason=args.reason,
            )
            print(f"\nChange {args.change_id} REJECTED by {args.approver}")
            if result.get("decision_note"):
                print(f"  Reason: {result['decision_note']}")
        except ValueError as e:
            print(f"\nError: {e}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
