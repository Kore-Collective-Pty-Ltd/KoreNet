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

Version: 1.0.0
"""

import os
import json
import hashlib
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from pathlib import Path


# Registry file location
REGISTRY_DIR = Path(__file__).parent.parent / "registries"
ISIN_REGISTRY_FILE = REGISTRY_DIR / "isin_registry.json"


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
            digits += str(ord(char) - ord('A') + 10)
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
        # Generate 9-character alphanumeric NSIN
        nsin_base = uuid.uuid4().hex[:9].upper()
    else:
        nsin_base = nsin_base.upper()[:9].ljust(9, '0')
    
    isin_without_check = f"{country_code}{nsin_base}"
    check_digit = calculate_isin_check_digit(isin_without_check)
    
    return f"{isin_without_check}{check_digit}"


def validate_isin(isin: str) -> bool:
    """
    Validate an ISIN's check digit.
    
    Args:
        isin: 12-character ISIN to validate
    
    Returns:
        True if valid, False otherwise
    """
    if len(isin) != 12:
        return False
    
    isin_without_check = isin[:11]
    expected_check = calculate_isin_check_digit(isin_without_check)
    
    return isin[11] == expected_check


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
            with open(self.registry_file, 'r') as f:
                self.registry = json.load(f)
        else:
            self.registry = {
                "metadata": {
                    "registry_name": "KoreNet ISIN Registry",
                    "version": "1.0.0",
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "last_updated": datetime.now(timezone.utc).isoformat(),
                    "total_isins": 0
                },
                "isins": {}
            }
            self._save_registry()
    
    def _save_registry(self) -> None:
        """Save the registry to disk."""
        self.registry["metadata"]["last_updated"] = datetime.now(timezone.utc).isoformat()
        self.registry["metadata"]["total_isins"] = len(self.registry["isins"])
        
        with open(self.registry_file, 'w') as f:
            json.dump(self.registry, f, indent=2)
    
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
        additional_data: Dict[str, Any] = None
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
        
        Returns:
            Registration record with generated ISIN
        """
        # Generate valid ISIN
        isin = generate_valid_isin(country_code)
        
        # Generate CoreLedger ISIN reference
        coreledger_isin = f"CLBK{datetime.now(timezone.utc).strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}"
        
        # Create registration record
        registration_id = f"ISIN-REG-{uuid.uuid4().hex[:12].upper()}"
        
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
                "country_code": country_code.upper()
            },
            "blockchain_anchor": hashlib.sha256(
                f"{isin}:{registration_id}:{datetime.now(timezone.utc).isoformat()}".encode()
            ).hexdigest(),
            "additional_data": additional_data or {}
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
    
    def search_isins(
        self,
        issuer: str = None,
        instrument_type: str = None,
        currency: str = None,
        holder: str = None,
        deposit_reference: str = None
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
            if deposit_reference and deposit_reference.lower() not in (record.get("deposit_reference") or "").lower():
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
            "last_updated": self.registry["metadata"]["last_updated"]
        }


# CLI interface
def main():
    """Command-line interface for ISIN registry operations."""
    import argparse
    
    parser = argparse.ArgumentParser(description="KoreNet ISIN Registry")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Register command
    register_parser = subparsers.add_parser("register", help="Register a new ISIN")
    register_parser.add_argument("--country", required=True, help="2-letter country code")
    register_parser.add_argument("--type", required=True, help="Instrument type (NCD, BOND, MTN)")
    register_parser.add_argument("--issuer", required=True, help="Issuer name")
    register_parser.add_argument("--principal", type=float, required=True, help="Principal amount")
    register_parser.add_argument("--currency", required=True, help="Currency code")
    register_parser.add_argument("--issue-date", required=True, help="Issue date (YYYY-MM-DD)")
    register_parser.add_argument("--maturity-date", required=True, help="Maturity date (YYYY-MM-DD)")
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
            deposit_reference=args.deposit_ref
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
            deposit_reference=args.deposit_ref
        )
        print(f"\nFound {len(results)} matching ISINs:")
        for record in results:
            print(f"  - {record['isin']}: {record['instrument_type']} | {record['issuer']} | {record['currency']} {record['principal']:,.2f}")
    
    elif args.command == "list":
        isins = registry.list_all_isins()
        print(f"\nAll Registered ISINs ({len(isins)} total):")
        for record in isins:
            print(f"  - {record['isin']}: {record['instrument_type']} | {record['issuer']} | {record['currency']} {record['principal']:,.2f}")
    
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
    
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
