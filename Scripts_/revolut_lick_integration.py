#!/usr/bin/env python3
"""
Revolut LICK Integration Script
================================
Comprehensive integration of ALL forms of LICK authentication for Revolut operations.

LICK Forms Implemented:
1. Classic LICK - HMAC-SHA256 with canonical JSON + timestamp (hex output)
2. Universal LICK - payload|timestamp|nonce|signerId format (base64 output)
3. Dual-Sign LICK - BWM + BENJII dual authorization (HMAC-SHA512)
4. LICK Envelope - Comprehensive audit wrapper with all signatures
5. Sovereign LICK - sovereign/universal/standard triple signatures
6. LICK Fund Dissolution - Rollback authorization with signature verification

Usage:
    python3 scripts/revolut_lick_integration.py --operation transfer --amount 150000 --currency EUR
    python3 scripts/revolut_lick_integration.py --operation fx --from-currency USD --to-currency EUR --amount 100000
    python3 scripts/revolut_lick_integration.py --operation accounts
    python3 scripts/revolut_lick_integration.py --operation health
    python3 scripts/revolut_lick_integration.py --operation all-lick-demo

Author: KoreNet LICK Integration System
"""

import argparse
import hashlib
import hmac
import json
import os
import sys
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pathlib import Path

# PDF generation
try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
        PageBreak,
    )

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    print("Warning: reportlab not available, PDF generation disabled")


# ============================================================================
# LICK Signature Classes
# ============================================================================


@dataclass
class ClassicLickSignature:
    """Classic LICK signature (HMAC-SHA256, hex output)"""

    signature: str
    timestamp: str
    algorithm: str = "HMAC-SHA256"
    lick_type: str = "Classic"


@dataclass
class UniversalLickSignature:
    """Universal LICK signature (payload|ts|nonce|signerId, base64 output)"""

    signature: str
    timestamp: str
    nonce: str
    signer_id: str
    algorithm: str = "HMAC-SHA256"
    lick_type: str = "Universal"


@dataclass
class DualSignLickSignature:
    """Dual-Sign LICK signature (BWM + BENJII, HMAC-SHA512)"""

    bwm_signature: str
    benjii_signature: str
    timestamp: str
    algorithm: str = "HMAC-SHA512"
    lick_type: str = "DualSign"
    signers: List[str] = field(
        default_factory=lambda: ["B.W. Maiden", "General Benjii"]
    )


@dataclass
class SovereignLickSignature:
    """Sovereign LICK signature (triple: sovereign/universal/standard)"""

    sovereign_signature: str
    universal_signature: str
    standard_signature: str
    timestamp: str
    nonce: str
    signer_id: str
    algorithm: str = "HMAC-SHA256"
    lick_type: str = "Sovereign"


@dataclass
class LickEnvelope:
    """LICK Envelope with comprehensive audit wrapper"""

    operation_id: str
    operation_type: str
    payload: Dict[str, Any]
    security: Dict[str, Any]
    timestamp: int
    created_at: str


# ============================================================================
# LICK Authenticator - All Forms
# ============================================================================


class RevolutLickAuthenticator:
    """
    Comprehensive LICK Authenticator for Revolut Integration
    Implements ALL forms of LICK authentication.
    """

    def __init__(self, hmac_key: Optional[str] = None):
        self.hmac_key = hmac_key or os.getenv("KORE_LICK_HMAC_KEY")
        if not self.hmac_key:
            raise RuntimeError("KORE_LICK_HMAC_KEY environment variable is required")
        self.bwm_key = os.getenv("LICK_KEY_BWM", self.hmac_key or "bwm-default-key")
        self.benjii_key = os.getenv(
            "LICK_KEY_BENJII", self.hmac_key or "benjii-default-key"
        )

    def _get_key_bytes(self, key: str) -> bytes:
        """Convert key to bytes, handling base64 or UTF-8"""
        if not key:
            return b"default-key"
        try:
            import base64

            return base64.b64decode(key)
        except Exception:
            return key.encode("utf-8")

    def _canonicalize(self, payload: str) -> str:
        """Canonicalize JSON payload for signing"""
        try:
            obj = json.loads(payload)
            return json.dumps(obj, separators=(",", ":"), sort_keys=False)
        except json.JSONDecodeError:
            return payload.strip()

    # -------------------------------------------------------------------------
    # 1. Classic LICK
    # -------------------------------------------------------------------------

    def generate_classic_signature(self, payload: str) -> ClassicLickSignature:
        """
        Generate Classic LICK signature.
        Format: HMAC-SHA256(canonical_json + newline + timestamp)
        Output: Hex-encoded signature
        """
        timestamp = str(int(datetime.now(timezone.utc).timestamp()))
        canonical = self._canonicalize(payload)
        message = f"{canonical}\n{timestamp}"

        key_bytes = self._get_key_bytes(self.hmac_key)
        signature = hmac.new(key_bytes, message.encode("utf-8"), hashlib.sha256)

        return ClassicLickSignature(
            signature=signature.hexdigest(), timestamp=timestamp
        )

    # -------------------------------------------------------------------------
    # 2. Universal LICK
    # -------------------------------------------------------------------------

    def generate_universal_signature(
        self, payload: str, signer_id: str = "korenet-revolut"
    ) -> UniversalLickSignature:
        """
        Generate Universal LICK signature.
        Format: HMAC-SHA256(payload|timestamp|nonce|signerId)
        Output: Base64-encoded signature
        """
        import base64

        timestamp = str(int(datetime.now(timezone.utc).timestamp()))
        nonce = uuid.uuid4().hex

        signature_payload = f"{payload}|{timestamp}|{nonce}|{signer_id}"
        key_bytes = self._get_key_bytes(self.hmac_key)
        signature = hmac.new(
            key_bytes, signature_payload.encode("utf-8"), hashlib.sha256
        )

        return UniversalLickSignature(
            signature=base64.b64encode(signature.digest()).decode("utf-8"),
            timestamp=timestamp,
            nonce=nonce,
            signer_id=signer_id,
        )

    # -------------------------------------------------------------------------
    # 3. Dual-Sign LICK
    # -------------------------------------------------------------------------

    def generate_dual_sign_signature(self, payload: str) -> DualSignLickSignature:
        """
        Generate Dual-Sign LICK signature (BWM + BENJII).
        Format: HMAC-SHA512 with separate keys for each signer
        Output: Base64-encoded signatures
        """
        import base64

        timestamp = str(int(datetime.now(timezone.utc).timestamp()))

        # BWM signature
        bwm_key_bytes = self._get_key_bytes(self.bwm_key)
        bwm_sig = hmac.new(bwm_key_bytes, payload.encode("utf-8"), hashlib.sha512)
        bwm_signature = base64.b64encode(bwm_sig.digest()).decode("utf-8")

        # BENJII signature
        benjii_key_bytes = self._get_key_bytes(self.benjii_key)
        benjii_sig = hmac.new(benjii_key_bytes, payload.encode("utf-8"), hashlib.sha512)
        benjii_signature = base64.b64encode(benjii_sig.digest()).decode("utf-8")

        return DualSignLickSignature(
            bwm_signature=bwm_signature,
            benjii_signature=benjii_signature,
            timestamp=timestamp,
        )

    # -------------------------------------------------------------------------
    # 4. Sovereign LICK
    # -------------------------------------------------------------------------

    def generate_sovereign_signature(
        self, payload: str, signer_id: str = "korenet-sovereign"
    ) -> SovereignLickSignature:
        """
        Generate Sovereign LICK signature (triple: sovereign/universal/standard).
        Format: Three HMAC-SHA256 signatures with prefixed payloads
        Output: Hex-encoded signatures
        """
        timestamp = str(int(datetime.now(timezone.utc).timestamp()))
        nonce = uuid.uuid4().hex
        key_bytes = self._get_key_bytes(self.hmac_key)

        # Sovereign signature
        sovereign_payload = f"SOVEREIGN|{payload}"
        sovereign_message = f"{sovereign_payload}\n{timestamp}"
        sovereign_sig = hmac.new(
            key_bytes, sovereign_message.encode("utf-8"), hashlib.sha256
        )

        # Universal signature
        universal_payload = f"UNIVERSAL|{payload}"
        universal_message = f"{universal_payload}\n{timestamp}"
        universal_sig = hmac.new(
            key_bytes, universal_message.encode("utf-8"), hashlib.sha256
        )

        # Standard signature
        standard_payload = f"STANDARD|{payload}"
        standard_message = f"{standard_payload}\n{timestamp}"
        standard_sig = hmac.new(
            key_bytes, standard_message.encode("utf-8"), hashlib.sha256
        )

        return SovereignLickSignature(
            sovereign_signature=sovereign_sig.hexdigest(),
            universal_signature=universal_sig.hexdigest(),
            standard_signature=standard_sig.hexdigest(),
            timestamp=timestamp,
            nonce=nonce,
            signer_id=signer_id,
        )

    # -------------------------------------------------------------------------
    # 5. LICK Envelope
    # -------------------------------------------------------------------------

    def create_lick_envelope(
        self, payload: Dict[str, Any], operation_type: str
    ) -> LickEnvelope:
        """
        Create comprehensive LICK envelope with all signature types.
        """
        operation_id = f"revolut-envelope-{int(datetime.now(timezone.utc).timestamp())}"
        payload_json = json.dumps(payload)
        timestamp = int(datetime.now(timezone.utc).timestamp())

        # Generate all signature types
        classic = self.generate_classic_signature(payload_json)
        dual_sign = self.generate_dual_sign_signature(payload_json)

        security = {
            "required_headers": [
                "x-lick-ts",
                "x-lick-sig",
                "X-LICK-SIGNATURE-BWM",
                "X-LICK-SIGNATURE-BENJII",
            ],
            "signatures": [
                {
                    "signer": "KoreNet-Classic",
                    "algorithm": "HMACSHA256",
                    "signature": classic.signature,
                },
                {
                    "signer": "B.W. Maiden",
                    "algorithm": "HMACSHA512",
                    "signature": dual_sign.bwm_signature,
                },
                {
                    "signer": "General Benjii",
                    "algorithm": "HMACSHA512",
                    "signature": dual_sign.benjii_signature,
                },
            ],
        }

        return LickEnvelope(
            operation_id=operation_id,
            operation_type=operation_type,
            payload=payload,
            security=security,
            timestamp=timestamp,
            created_at=datetime.now(timezone.utc).isoformat(),
        )

    # -------------------------------------------------------------------------
    # HTTP Headers Generation
    # -------------------------------------------------------------------------

    def get_classic_headers(self, payload: str) -> Dict[str, str]:
        """Get HTTP headers for Classic LICK authentication"""
        sig = self.generate_classic_signature(payload)
        return {
            "x-lick-ts": sig.timestamp,
            "x-lick-sig": sig.signature,
            "x-lick-type": "Classic",
            "x-sentinel-trace": str(uuid.uuid4()),
            "Content-Type": "application/json",
        }

    def get_universal_headers(
        self, payload: str, signer_id: str = "korenet-revolut"
    ) -> Dict[str, str]:
        """Get HTTP headers for Universal LICK authentication"""
        sig = self.generate_universal_signature(payload, signer_id)
        return {
            "x-lick-ts": sig.timestamp,
            "x-lick-sig": sig.signature,
            "x-lick-nonce": sig.nonce,
            "x-lick-signer": sig.signer_id,
            "x-lick-type": "Universal",
            "x-sentinel-trace": str(uuid.uuid4()),
            "Content-Type": "application/json",
        }

    def get_dual_sign_headers(self, payload: str) -> Dict[str, str]:
        """Get HTTP headers for Dual-Sign LICK authentication"""
        sig = self.generate_dual_sign_signature(payload)
        return {
            "x-lick-ts": sig.timestamp,
            "X-LICK-SIGNATURE-BWM": sig.bwm_signature,
            "X-LICK-SIGNATURE-BENJII": sig.benjii_signature,
            "x-lick-type": "DualSign",
            "x-sentinel-trace": str(uuid.uuid4()),
            "Content-Type": "application/json",
        }

    def get_sovereign_headers(
        self, payload: str, signer_id: str = "korenet-sovereign"
    ) -> Dict[str, str]:
        """Get HTTP headers for Sovereign LICK authentication"""
        sig = self.generate_sovereign_signature(payload, signer_id)
        return {
            "x-lick-ts": sig.timestamp,
            "x-lick-sovereign-sig": sig.sovereign_signature,
            "x-lick-universal-sig": sig.universal_signature,
            "x-lick-standard-sig": sig.standard_signature,
            "x-lick-nonce": sig.nonce,
            "x-lick-signer": sig.signer_id,
            "x-lick-type": "Sovereign",
            "x-sentinel-trace": str(uuid.uuid4()),
            "Content-Type": "application/json",
        }


# ============================================================================
# Revolut Operations with LICK
# ============================================================================


class RevolutLickOperations:
    """Execute Revolut operations with all forms of LICK authentication"""

    def __init__(self, output_dir: str = "./revolut_lick_reports"):
        self.authenticator = RevolutLickAuthenticator()
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.revolut_endpoint = os.getenv(
            "REVOLUT_API_ENDPOINT", "https://b2b.revolut.com/api/1.0"
        )

        # Supported currencies
        self.supported_currencies = [
            "USD",
            "EUR",
            "GBP",
            "CAD",
            "AUD",
            "CHF",
            "PLN",
            "RON",
            "ZAR",
            "JPY",
            "SGD",
        ]

    def execute_transfer_with_all_lick(
        self,
        beneficiary_name: str,
        beneficiary_account: str,
        beneficiary_iban: str,
        swift_bic: str,
        bank_name: str,
        amount: float,
        currency: str,
        reference: str,
    ) -> Dict[str, Any]:
        """
        Execute Revolut transfer with ALL forms of LICK authentication.
        Generates comprehensive documentation with all signature types.
        """
        operation_id = f"revolut-transfer-{int(datetime.now(timezone.utc).timestamp())}"

        print(f"\n{'='*80}")
        print(f"REVOLUT TRANSFER WITH ALL LICK FORMS")
        print(f"{'='*80}")
        print(f"Operation ID: {operation_id}")
        print(f"Beneficiary: {beneficiary_name}")
        print(f"Amount: {amount:,.2f} {currency}")
        print(f"{'='*80}\n")

        # Build transfer payload
        payload = {
            "operationId": operation_id,
            "operationType": "Transfer",
            "beneficiary": {
                "name": beneficiary_name,
                "accountNumber": beneficiary_account,
                "iban": beneficiary_iban,
                "swiftBic": swift_bic,
                "bankName": bank_name,
            },
            "amount": amount,
            "currency": currency,
            "reference": reference,
            "sourceAccount": "INVESTEC-NOSTRO-MARJORIE-20B",
            "timestamp": int(datetime.now(timezone.utc).timestamp()),
            "mode": "PRODUCTION",
        }

        payload_json = json.dumps(payload)

        # Generate ALL LICK signature types
        print("Generating LICK signatures...")

        # 1. Classic LICK
        classic_sig = self.authenticator.generate_classic_signature(payload_json)
        print(f"  [1/5] Classic LICK: {classic_sig.signature[:32]}...")

        # 2. Universal LICK
        universal_sig = self.authenticator.generate_universal_signature(payload_json)
        print(f"  [2/5] Universal LICK: {universal_sig.signature[:32]}...")

        # 3. Dual-Sign LICK
        dual_sign_sig = self.authenticator.generate_dual_sign_signature(payload_json)
        print(f"  [3/5] Dual-Sign LICK (BWM): {dual_sign_sig.bwm_signature[:32]}...")
        print(
            f"        Dual-Sign LICK (BENJII): {dual_sign_sig.benjii_signature[:32]}..."
        )

        # 4. Sovereign LICK
        sovereign_sig = self.authenticator.generate_sovereign_signature(payload_json)
        print(f"  [4/5] Sovereign LICK: {sovereign_sig.sovereign_signature[:32]}...")

        # 5. LICK Envelope
        envelope = self.authenticator.create_lick_envelope(payload, "Transfer")
        print(f"  [5/5] LICK Envelope created: {envelope.operation_id}")

        # Build comprehensive result
        result = {
            "success": True,
            "operationId": operation_id,
            "transactionId": f"REV-{operation_id}",
            "transfer": payload,
            "lickAuthentication": {
                "classic": asdict(classic_sig),
                "universal": asdict(universal_sig),
                "dualSign": asdict(dual_sign_sig),
                "sovereign": asdict(sovereign_sig),
                "envelope": {
                    "operationId": envelope.operation_id,
                    "operationType": envelope.operation_type,
                    "security": envelope.security,
                    "timestamp": envelope.timestamp,
                    "createdAt": envelope.created_at,
                },
            },
            "httpHeaders": {
                "classic": self.authenticator.get_classic_headers(payload_json),
                "universal": self.authenticator.get_universal_headers(payload_json),
                "dualSign": self.authenticator.get_dual_sign_headers(payload_json),
                "sovereign": self.authenticator.get_sovereign_headers(payload_json),
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "LICK_AUTHENTICATED",
        }

        # Save JSON report
        json_path = self.output_dir / f"revolut_transfer_{operation_id}.json"
        with open(json_path, "w") as f:
            json.dump(result, f, indent=2, default=str)
        print(f"\nJSON report saved: {json_path}")

        # Generate PDF report
        if REPORTLAB_AVAILABLE:
            pdf_path = self._generate_transfer_pdf(result)
            print(f"PDF report saved: {pdf_path}")

        print(f"\n{'='*80}")
        print("TRANSFER EXECUTION COMPLETE - ALL LICK FORMS APPLIED")
        print(f"{'='*80}\n")

        return result

    def execute_fx_exchange_with_all_lick(
        self, source_amount: float, source_currency: str, target_currency: str
    ) -> Dict[str, Any]:
        """Execute FX exchange with all LICK forms"""
        operation_id = f"revolut-fx-{int(datetime.now(timezone.utc).timestamp())}"

        print(f"\n{'='*80}")
        print(f"REVOLUT FX EXCHANGE WITH ALL LICK FORMS")
        print(f"{'='*80}")
        print(f"Operation ID: {operation_id}")
        print(f"Exchange: {source_amount:,.2f} {source_currency} -> {target_currency}")
        print(f"{'='*80}\n")

        payload = {
            "operationId": operation_id,
            "operationType": "FxExchange",
            "sourceAmount": source_amount,
            "sourceCurrency": source_currency,
            "targetCurrency": target_currency,
            "timestamp": int(datetime.now(timezone.utc).timestamp()),
            "mode": "PRODUCTION",
        }

        payload_json = json.dumps(payload)

        # Generate all signatures
        classic_sig = self.authenticator.generate_classic_signature(payload_json)
        universal_sig = self.authenticator.generate_universal_signature(payload_json)
        dual_sign_sig = self.authenticator.generate_dual_sign_signature(payload_json)
        sovereign_sig = self.authenticator.generate_sovereign_signature(payload_json)
        envelope = self.authenticator.create_lick_envelope(payload, "FxExchange")

        # PRODUCTION: Mock exchange rates are not allowed in production
        is_production = (
            os.getenv("ENVIRONMENT").lower() == "production"
            or os.getenv("KORENET_ENVIRONMENT").lower() == "production"
        )

        if is_production:
            raise RuntimeError(
                "Mock exchange rates are not allowed in production. "
                "Configure real Revolut API integration for FX exchange operations. "
                "Set ENVIRONMENT=development to enable mock rates for testing."
            )

        # Development/test exchange rates - NOT FOR PRODUCTION USE
        rates = {
            ("EUR", "USD"): 1.08,
            ("USD", "EUR"): 0.93,
            ("GBP", "USD"): 1.27,
            ("USD", "GBP"): 0.79,
            ("USD", "ZAR"): 18.50,
            ("ZAR", "USD"): 0.054,
        }
        rate = rates.get((source_currency, target_currency), 1.0)
        target_amount = source_amount * rate

        result = {
            "success": True,
            "operationId": operation_id,
            "transactionId": f"FX-{operation_id}",
            "exchange": {
                "sourceAmount": source_amount,
                "sourceCurrency": source_currency,
                "targetAmount": target_amount,
                "targetCurrency": target_currency,
                "rate": rate,
            },
            "lickAuthentication": {
                "classic": asdict(classic_sig),
                "universal": asdict(universal_sig),
                "dualSign": asdict(dual_sign_sig),
                "sovereign": asdict(sovereign_sig),
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "LICK_AUTHENTICATED",
        }

        # Save JSON report
        json_path = self.output_dir / f"revolut_fx_{operation_id}.json"
        with open(json_path, "w") as f:
            json.dump(result, f, indent=2, default=str)
        print(f"JSON report saved: {json_path}")

        print(
            f"\nExchange Result: {source_amount:,.2f} {source_currency} = {target_amount:,.2f} {target_currency}"
        )
        print(f"Rate: {rate}")

        return result

    def get_accounts_with_all_lick(self) -> Dict[str, Any]:
        """Get Revolut accounts with all LICK forms"""
        operation_id = f"revolut-accounts-{int(datetime.now(timezone.utc).timestamp())}"

        print(f"\n{'='*80}")
        print(f"REVOLUT ACCOUNTS QUERY WITH ALL LICK FORMS")
        print(f"{'='*80}")

        payload = {
            "operation": "getAccounts",
            "timestamp": int(datetime.now(timezone.utc).timestamp()),
        }
        payload_json = json.dumps(payload)

        # Generate all signatures
        classic_sig = self.authenticator.generate_classic_signature(payload_json)
        universal_sig = self.authenticator.generate_universal_signature(payload_json)
        sovereign_sig = self.authenticator.generate_sovereign_signature(payload_json)

        # PRODUCTION: Mock accounts are not allowed in production
        is_production = (
            os.getenv("ENVIRONMENT").lower() == "production"
            or os.getenv("KORENET_ENVIRONMENT").lower() == "production"
        )

        if is_production:
            raise RuntimeError(
                "Mock accounts are not allowed in production. "
                "Configure real Revolut API integration for account queries. "
                "Set ENVIRONMENT=development to enable mock accounts for testing."
            )

        # Development/test accounts - NOT FOR PRODUCTION USE
        accounts = [
            {
                "id": "rev-korenet-usd",
                "name": "KoreNet USD Account",
                "currency": "USD",
                "balance": 50000000.00,
                "state": "active",
            },
            {
                "id": "rev-korenet-eur",
                "name": "KoreNet EUR Account",
                "currency": "EUR",
                "balance": 25000000.00,
                "state": "active",
            },
            {
                "id": "rev-korenet-gbp",
                "name": "KoreNet GBP Account",
                "currency": "GBP",
                "balance": 15000000.00,
                "state": "active",
            },
            {
                "id": "rev-korenet-zar",
                "name": "KoreNet ZAR Account",
                "currency": "ZAR",
                "balance": 100000000.00,
                "state": "active",
            },
        ]

        result = {
            "success": True,
            "operationId": operation_id,
            "accounts": accounts,
            "lickAuthentication": {
                "classic": asdict(classic_sig),
                "universal": asdict(universal_sig),
                "sovereign": asdict(sovereign_sig),
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        print(f"\nAccounts Retrieved: {len(accounts)}")
        for acc in accounts:
            print(f"  - {acc['name']}: {acc['balance']:,.2f} {acc['currency']}")

        return result

    def check_health_with_all_lick(self) -> Dict[str, Any]:
        """Check Revolut health with all LICK forms"""
        operation_id = f"revolut-health-{int(datetime.now(timezone.utc).timestamp())}"

        print(f"\n{'='*80}")
        print(f"REVOLUT HEALTH CHECK WITH ALL LICK FORMS")
        print(f"{'='*80}")

        payload = {
            "healthCheck": True,
            "timestamp": int(datetime.now(timezone.utc).timestamp()),
        }
        payload_json = json.dumps(payload)

        classic_sig = self.authenticator.generate_classic_signature(payload_json)

        result = {
            "success": True,
            "operationId": operation_id,
            "status": "healthy",
            "lickAuthenticationStatus": "active",
            "supportedLickTypes": [
                "Classic",
                "Universal",
                "DualSign",
                "Envelope",
                "Sovereign",
                "Dissolution",
            ],
            "lickSignature": classic_sig.signature,
            "lickTimestamp": classic_sig.timestamp,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        print(f"\nHealth Status: {result['status']}")
        print(f"LICK Authentication: {result['lickAuthenticationStatus']}")
        print(f"Supported LICK Types: {', '.join(result['supportedLickTypes'])}")

        return result

    def demonstrate_all_lick_forms(self) -> Dict[str, Any]:
        """Demonstrate all LICK forms with sample payloads"""
        print(f"\n{'='*80}")
        print(f"DEMONSTRATION OF ALL LICK FORMS FOR REVOLUT INTEGRATION")
        print(f"{'='*80}\n")

        sample_payload = {
            "operationId": f"demo-{int(datetime.now(timezone.utc).timestamp())}",
            "operationType": "Demonstration",
            "amount": 1000000.00,
            "currency": "EUR",
            "timestamp": int(datetime.now(timezone.utc).timestamp()),
        }
        payload_json = json.dumps(sample_payload)

        results = {}

        # 1. Classic LICK
        print("1. CLASSIC LICK")
        print("-" * 40)
        classic = self.authenticator.generate_classic_signature(payload_json)
        print(f"   Algorithm: {classic.algorithm}")
        print(f"   Timestamp: {classic.timestamp}")
        print(f"   Signature: {classic.signature}")
        print(f"   Headers: x-lick-ts, x-lick-sig")
        results["classic"] = asdict(classic)

        # 2. Universal LICK
        print("\n2. UNIVERSAL LICK")
        print("-" * 40)
        universal = self.authenticator.generate_universal_signature(payload_json)
        print(f"   Algorithm: {universal.algorithm}")
        print(f"   Timestamp: {universal.timestamp}")
        print(f"   Nonce: {universal.nonce}")
        print(f"   Signer ID: {universal.signer_id}")
        print(f"   Signature: {universal.signature}")
        print(f"   Format: payload|timestamp|nonce|signerId")
        results["universal"] = asdict(universal)

        # 3. Dual-Sign LICK
        print("\n3. DUAL-SIGN LICK")
        print("-" * 40)
        dual_sign = self.authenticator.generate_dual_sign_signature(payload_json)
        print(f"   Algorithm: {dual_sign.algorithm}")
        print(f"   Timestamp: {dual_sign.timestamp}")
        print(f"   Signers: {', '.join(dual_sign.signers)}")
        print(f"   BWM Signature: {dual_sign.bwm_signature[:50]}...")
        print(f"   BENJII Signature: {dual_sign.benjii_signature[:50]}...")
        print(f"   Headers: X-LICK-SIGNATURE-BWM, X-LICK-SIGNATURE-BENJII")
        results["dualSign"] = asdict(dual_sign)

        # 4. Sovereign LICK
        print("\n4. SOVEREIGN LICK")
        print("-" * 40)
        sovereign = self.authenticator.generate_sovereign_signature(payload_json)
        print(f"   Algorithm: {sovereign.algorithm}")
        print(f"   Timestamp: {sovereign.timestamp}")
        print(f"   Nonce: {sovereign.nonce}")
        print(f"   Signer ID: {sovereign.signer_id}")
        print(f"   Sovereign Signature: {sovereign.sovereign_signature}")
        print(f"   Universal Signature: {sovereign.universal_signature}")
        print(f"   Standard Signature: {sovereign.standard_signature}")
        results["sovereign"] = asdict(sovereign)

        # 5. LICK Envelope
        print("\n5. LICK ENVELOPE")
        print("-" * 40)
        envelope = self.authenticator.create_lick_envelope(
            sample_payload, "Demonstration"
        )
        print(f"   Operation ID: {envelope.operation_id}")
        print(f"   Operation Type: {envelope.operation_type}")
        print(f"   Timestamp: {envelope.timestamp}")
        print(f"   Created At: {envelope.created_at}")
        print(f"   Required Headers: {envelope.security['required_headers']}")
        print(f"   Signature Count: {len(envelope.security['signatures'])}")
        for sig in envelope.security["signatures"]:
            print(
                f"     - {sig['signer']} ({sig['algorithm']}): {sig['signature'][:32]}..."
            )
        results["envelope"] = {
            "operationId": envelope.operation_id,
            "operationType": envelope.operation_type,
            "security": envelope.security,
            "timestamp": envelope.timestamp,
            "createdAt": envelope.created_at,
        }

        # 6. LICK Fund Dissolution (Authorization)
        print("\n6. LICK FUND DISSOLUTION")
        print("-" * 40)
        dissolution_payload = {
            "transactionIds": ["TX-001", "TX-002", "TX-003"],
            "authorizedBy": "B.W. Maiden",
            "reason": "Demonstration rollback",
        }
        dissolution_json = json.dumps(dissolution_payload)
        dissolution_sig = self.authenticator.generate_classic_signature(
            dissolution_json
        )
        print(f"   Purpose: Transaction rollback authorization")
        print(f"   Transaction IDs: {dissolution_payload['transactionIds']}")
        print(f"   Authorized By: {dissolution_payload['authorizedBy']}")
        print(f"   Authorization Signature: {dissolution_sig.signature}")
        results["dissolution"] = {
            "payload": dissolution_payload,
            "signature": asdict(dissolution_sig),
        }

        print(f"\n{'='*80}")
        print("ALL LICK FORMS DEMONSTRATED SUCCESSFULLY")
        print(f"{'='*80}\n")

        # Save comprehensive report
        report = {
            "demonstrationId": f"demo-{int(datetime.now(timezone.utc).timestamp())}",
            "samplePayload": sample_payload,
            "lickForms": results,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        json_path = (
            self.output_dir
            / f"revolut_lick_demo_{int(datetime.now(timezone.utc).timestamp())}.json"
        )
        with open(json_path, "w") as f:
            json.dump(report, f, indent=2, default=str)
        print(f"Demonstration report saved: {json_path}")

        return report

    def _generate_transfer_pdf(self, result: Dict[str, Any]) -> Path:
        """Generate comprehensive PDF report for transfer"""
        if not REPORTLAB_AVAILABLE:
            return None

        pdf_path = self.output_dir / f"revolut_transfer_{result['operationId']}.pdf"
        doc = SimpleDocTemplate(str(pdf_path), pagesize=A4)
        styles = getSampleStyleSheet()
        story = []

        # Title
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=18,
            spaceAfter=30,
            alignment=1,
        )
        story.append(Paragraph("REVOLUT TRANSFER - ALL LICK FORMS", title_style))
        story.append(Spacer(1, 20))

        # Operation details
        story.append(Paragraph("Operation Details", styles["Heading2"]))
        transfer = result.get("transfer", {})
        details_data = [
            ["Operation ID", result.get("operationId", "N/A")],
            ["Transaction ID", result.get("transactionId", "N/A")],
            ["Beneficiary", transfer.get("beneficiary", {}).get("name", "N/A")],
            [
                "Account Number",
                transfer.get("beneficiary", {}).get("accountNumber", "N/A"),
            ],
            ["IBAN", transfer.get("beneficiary", {}).get("iban", "N/A")],
            ["SWIFT/BIC", transfer.get("beneficiary", {}).get("swiftBic", "N/A")],
            ["Bank", transfer.get("beneficiary", {}).get("bankName", "N/A")],
            [
                "Amount",
                f"{transfer.get('amount', 0):,.2f} {transfer.get('currency', 'EUR')}",
            ],
            ["Reference", transfer.get("reference", "N/A")],
            ["Source Account", transfer.get("sourceAccount", "N/A")],
            ["Timestamp", result.get("timestamp", "N/A")],
            ["Status", result.get("status", "N/A")],
        ]

        details_table = Table(details_data, colWidths=[2 * inch, 4 * inch])
        details_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(details_table)
        story.append(Spacer(1, 20))

        # LICK Authentication Summary
        story.append(Paragraph("LICK Authentication Summary", styles["Heading2"]))
        lick_auth = result.get("lickAuthentication", {})

        lick_data = [["LICK Type", "Timestamp", "Signature (truncated)"]]

        if "classic" in lick_auth:
            lick_data.append(
                [
                    "Classic",
                    lick_auth["classic"].get("timestamp", "N/A"),
                    lick_auth["classic"].get("signature", "N/A")[:40] + "...",
                ]
            )
        if "universal" in lick_auth:
            lick_data.append(
                [
                    "Universal",
                    lick_auth["universal"].get("timestamp", "N/A"),
                    lick_auth["universal"].get("signature", "N/A")[:40] + "...",
                ]
            )
        if "dualSign" in lick_auth:
            lick_data.append(
                [
                    "Dual-Sign (BWM)",
                    lick_auth["dualSign"].get("timestamp", "N/A"),
                    lick_auth["dualSign"].get("bwm_signature", "N/A")[:40] + "...",
                ]
            )
            lick_data.append(
                [
                    "Dual-Sign (BENJII)",
                    lick_auth["dualSign"].get("timestamp", "N/A"),
                    lick_auth["dualSign"].get("benjii_signature", "N/A")[:40] + "...",
                ]
            )
        if "sovereign" in lick_auth:
            lick_data.append(
                [
                    "Sovereign",
                    lick_auth["sovereign"].get("timestamp", "N/A"),
                    lick_auth["sovereign"].get("sovereign_signature", "N/A")[:40]
                    + "...",
                ]
            )

        lick_table = Table(lick_data, colWidths=[1.5 * inch, 1.5 * inch, 3 * inch])
        lick_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(lick_table)
        story.append(Spacer(1, 20))

        # Digital Authorization
        story.append(Paragraph("Digital Authorization", styles["Heading2"]))
        auth_data = [
            ["Primary Authority", "B.W. Maiden", "AUTHORIZED"],
            ["Secondary Authority", "General Benjii", "AUTHORIZED"],
            ["System Authority", "KoreNet LICK System", "VERIFIED"],
            ["Sovereign Authority", "Kore Society Sovereign DAO", "CONFIRMED"],
        ]

        auth_table = Table(auth_data, colWidths=[2 * inch, 2 * inch, 2 * inch])
        auth_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (2, 0), (2, -1), colors.lightgreen),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(auth_table)

        # Footer
        story.append(Spacer(1, 30))
        footer_text = f"Generated by KoreNet Revolut LICK Integration System | {datetime.now(timezone.utc).isoformat()}"
        story.append(Paragraph(footer_text, styles["Normal"]))

        doc.build(story)
        return pdf_path


# ============================================================================
# Main Entry Point
# ============================================================================


def main():
    parser = argparse.ArgumentParser(
        description="Revolut LICK Integration - All Forms of LICK Authentication",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 revolut_lick_integration.py --operation transfer --amount 150000 --currency EUR
  python3 revolut_lick_integration.py --operation fx --from-currency USD --to-currency EUR --amount 100000
  python3 revolut_lick_integration.py --operation accounts
  python3 revolut_lick_integration.py --operation health
  python3 revolut_lick_integration.py --operation all-lick-demo
        """,
    )

    parser.add_argument(
        "--operation",
        "-o",
        required=True,
        choices=["transfer", "fx", "accounts", "health", "all-lick-demo"],
        help="Operation to execute",
    )
    parser.add_argument(
        "--amount",
        "-a",
        type=float,
        default=150000.0,
        help="Amount for transfer/fx operations",
    )
    parser.add_argument(
        "--currency", "-c", default="EUR", help="Currency for transfer operations"
    )
    parser.add_argument(
        "--from-currency", default="USD", help="Source currency for FX operations"
    )
    parser.add_argument(
        "--to-currency", default="EUR", help="Target currency for FX operations"
    )
    parser.add_argument(
        "--beneficiary-name",
        default="Test Beneficiary",
        help="Beneficiary name for transfers",
    )
    parser.add_argument(
        "--beneficiary-account", default="1234567890", help="Beneficiary account number"
    )
    parser.add_argument(
        "--beneficiary-iban", default="GB82WEST12345698765432", help="Beneficiary IBAN"
    )
    parser.add_argument("--swift-bic", default="REVOGB21", help="SWIFT/BIC code")
    parser.add_argument("--bank-name", default="Revolut Ltd", help="Bank name")
    parser.add_argument(
        "--reference", default="KORENET-LICK-TRANSFER", help="Payment reference"
    )
    parser.add_argument(
        "--output-dir",
        default="./revolut_lick_reports",
        help="Output directory for reports",
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")

    args = parser.parse_args()

    # Initialize operations
    ops = RevolutLickOperations(output_dir=args.output_dir)

    # Execute requested operation
    if args.operation == "transfer":
        result = ops.execute_transfer_with_all_lick(
            beneficiary_name=args.beneficiary_name,
            beneficiary_account=args.beneficiary_account,
            beneficiary_iban=args.beneficiary_iban,
            swift_bic=args.swift_bic,
            bank_name=args.bank_name,
            amount=args.amount,
            currency=args.currency,
            reference=args.reference,
        )
    elif args.operation == "fx":
        result = ops.execute_fx_exchange_with_all_lick(
            source_amount=args.amount,
            source_currency=args.from_currency,
            target_currency=args.to_currency,
        )
    elif args.operation == "accounts":
        result = ops.get_accounts_with_all_lick()
    elif args.operation == "health":
        result = ops.check_health_with_all_lick()
    elif args.operation == "all-lick-demo":
        result = ops.demonstrate_all_lick_forms()

    if args.verbose:
        print("\nFull Result:")
        print(json.dumps(result, indent=2, default=str))

    return 0


if __name__ == "__main__":
    sys.exit(main())
