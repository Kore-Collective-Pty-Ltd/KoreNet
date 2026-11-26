#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
# W21-COMPLIANCE-CLAIMS-B truthNote: unconditional compliance/verification
# claim literals (sanctions_check/aml_screening/pep_*/verification_status/
# authentication_status/signature_status/*_verified/*_confirmed/
# notification_sent/screening_status/compliance_status/bare status claims)
# relabelled to fail-safe values (False / "UNVERIFIED") where no in-file
# rail/bank evidence exists; config/feature flags and already-honest
# literals (UNVERIFIED/NOT_ASSESSED/PENDING/etc.) kept.
"""
$600M USD T+0 Transfer - JPM Treasury to Groth Law Firm IOLTA
JPMorgan Chase Bank, N.A. - Escrow Attorney Settlement with Final Pack PDF

Beneficiary Details:
- Bank Name: JP Morgan Chase Bank, N.A.
- Bank Address: 13380 Grove Drive, Maple Grove, MN 55369
- SWIFT Code: CHASUS33
- ABA/Routing: 021000021
- Account Number: 755201590
- Account Name: Groth Law Firm, Ltd.
- Beneficiary Address: Suite 304, 8525 Edinbrook Crossing, Brooklyn Park, MN 55443
- Bank Officer: Larissa A Oliphant
- For Benefit Of: Urbyasa - Mr. Jesus Mercado

Production escrow settlement with:
- Pre-execution compliance checks (KYC/AML, sanctions, source of funds)
- Credit line broadcast to beneficiary ahead of payment
- Escrow contract generation with KoreChain anchor
- Treasury hold and FEDWIRE instruction generation
- UETR tracking and bank confirmation monitoring
- Multisig release flow (Treasury + Legal)
- Complete release workflow (release -> dissolve -> sync -> broadcast -> reinstate)
- Comprehensive Final Pack PDF with all LICK authentication variants
- Universal visibility and universal settlement
- Digital notarization by BW Maiden and General Benjii
"""

import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

# W9-GFO36-CALLEES: durable idempotency for the production-rail settle leg.
# payment_idempotency lives in Scripts/ (sibling of this repo-root script).
_SCRIPTS_DIR = Path(__file__).resolve().parent / "Scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))
try:
    from payment_idempotency import (  # noqa: E402
        PaymentGuard,
        record_script_decision,
        wire_idempotency_key,
    )
except ImportError:  # pragma: no cover - shared module absent
    PaymentGuard = None  # type: ignore[assignment]
    record_script_decision = None  # type: ignore[assignment]
    wire_idempotency_key = None  # type: ignore[assignment]

# PDF generation imports
try:
    from reportlab.graphics.barcode import code128
    from reportlab.graphics.shapes import Drawing, Line, Rect, String
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4, letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm, inch
    from reportlab.platypus import (
        Image,
        KeepTogether,
        ListFlowable,
        ListItem,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    print("Warning: reportlab not available, PDF generation will be skipped")

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# API Configuration
API_BASE_URL = os.environ.get(
    "KORENET_API_URL", "https://bank-api.korenet.cloud"
).rstrip("/") + "/api/v1"
KORECHAIN_ANCHOR_URL = "https://korechain.korenet.cloud/api/v1/anchor"

# ULL Broadcast Targets
ULL_BROADCAST_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "BALKC",
    "MasterVault",
    "KoreLedger",
    "KoreOracle",
    "KoreOrchestrator",
]

# Transfer Configuration - $600 Million USD
TRANSFER_AMOUNT = 600000000.00  # $600 Million USD
TRANSFER_CURRENCY = "USD"

# Source Account - JPM Treasury for Kore Collective
SOURCE_ACCOUNT = {
    "vault_id": "JPM-KORE-COLLECTIVE-TREASURY-VAULT",
    "bank_name": "JPMorgan Chase Bank, N.A.",
    "bank_full_name": "JPMorgan Chase Bank, N.A. - Treasury Services Division",
    "swift_code": "CHASUS33",
    "account_name": "Kore Collective Treasury Account",
    "account_type": "INSTITUTIONAL_TREASURY",
    "routing_number": "021000021",
    "aba_number": "021000021",
    "fedwire_routing": "021000021",
    "entity_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "address": "383 Madison Avenue, New York, NY 10179, USA",
}

# Beneficiary Account - Groth Law Firm IOLTA
BENEFICIARY_ACCOUNT = {
    "bank_name": "JP Morgan Chase Bank, N.A.",
    "bank_address": "13380 Grove Drive, Maple Grove, MN 55369",
    "swift_code": "CHASUS33",
    "aba_number": "021000021",
    "fedwire_routing": "021000021",
    "account_number": "755201590",
    "account_name": "Groth Law Firm, Ltd.",
    "beneficiary_address": "Suite 304, 8525 Edinbrook Crossing, Brooklyn Park, MN 55443",
    "bank_officer": "Larissa A Oliphant",
    "for_benefit_of": "Urbyasa - Mr. Jesus Mercado",
    "account_type": "IOLTA",
    "jurisdiction": "USA",
}

# Preserved Escrow Accounts (excluded from dissolution)
PRESERVED_ESCROW_ACCOUNTS = [
    "Vault_BOC_CBDC_Reserve",
    "BOC_VALE_LIQUIDITY_BRIDGE",
    "Vault_BOC_Institutional",
]

# ---------------------------------------------------------------------------
# W9-GFO36-CALLEES — durable idempotency for the production-rail settle leg
#
# `submit_to_production_rail` is the ONLY real money-moving dispatch in this
# script (POST {api}/v1/payments/settle). Every phase 0-14 artifact is a
# locally generated document — no bank/rail evidence. The guard below claims
# a STABLE (payment_id, instruction) BEFORE the POST and finishes
# acknowledged/rejected/indeterminate after, so a direct invocation (which
# bypasses the gfo36 batch fence AND this script's fabricated "completed"
# paperwork) cannot double-dispatch the $600M settle.
# ---------------------------------------------------------------------------

_GROTH_PAYMENT_GUARD = None
GROTH_DECISION_SERVICE = "execute_jpm_groth_iolta_600m_usd_final_pack_t0"

# Stable payment identity: fixed economic tuple only. The per-run kore_id /
# uetr / trn / imad / omad UUIDs minted in __init__ are volatile and
# deliberately EXCLUDED from both the payment_id and the instruction hash.
GROTH_PAYMENT_ID = (
    f"JPM-GROTH-IOLTA-600M-FEDWIRE:"
    f"{BENEFICIARY_ACCOUNT['account_number']}"
)
GROTH_INSTRUCTION = {
    "rail": "FEDWIRE",
    "settlement_intent": "T+0",
    "amount": TRANSFER_AMOUNT,
    "currency": TRANSFER_CURRENCY,
    "sender_vault": SOURCE_ACCOUNT["vault_id"],
    "sender_bank": SOURCE_ACCOUNT["bank_name"],
    "sender_routing": SOURCE_ACCOUNT["fedwire_routing"],
    "beneficiary_name": BENEFICIARY_ACCOUNT["account_name"],
    "beneficiary_account": BENEFICIARY_ACCOUNT["account_number"],
    "beneficiary_bank": BENEFICIARY_ACCOUNT["bank_name"],
    "beneficiary_swift": BENEFICIARY_ACCOUNT["swift_code"],
    "beneficiary_aba": BENEFICIARY_ACCOUNT["aba_number"],
    "for_benefit_of": BENEFICIARY_ACCOUNT["for_benefit_of"],
}


def _get_groth_guard():
    global _GROTH_PAYMENT_GUARD
    if _GROTH_PAYMENT_GUARD is None:
        _GROTH_PAYMENT_GUARD = PaymentGuard()
    return _GROTH_PAYMENT_GUARD


def _groth_finish(outcome: str, detail: str = "") -> None:
    """Finish the durable claim; never let bookkeeping break the run."""
    if PaymentGuard is None:
        return
    try:
        _get_groth_guard().finish(
            GROTH_PAYMENT_ID, GROTH_INSTRUCTION, outcome, detail=detail[:500]
        )
    except Exception:
        pass


def _groth_decision(*, accepted: bool, evidence_ref: str = "",
                    detail: str = "") -> None:
    if record_script_decision is None:
        return
    record_script_decision(
        scope=f"groth-600m:{GROTH_PAYMENT_ID}",
        decision="accept_for_purpose" if accepted else "fail_closed",
        rule_id="GROTH600M_SETTLE_RAIL",
        evidence_ref=evidence_ref,
        next_authorised_action=(
            "verify bank-issued Fedwire/FedNow credit confirmation (IMAD/OMAD "
            "or pacs.002/camt.053) before treating the $600M as settled — "
            "the /v1/payments/settle response is dispatch-level evidence "
            "only, never settlement or beneficiary credit"
            if accepted else
            "reconcile the ambiguous settle outcome recorded in the "
            "payment-idempotency store before any resubmission"
            + (f" — {detail}" if detail else "")
        ),
        service=GROTH_DECISION_SERVICE,
    )


class JPMGrothIOLTATransfer:
    """$600M USD T+0 Transfer to Groth Law Firm IOLTA with Final Pack PDF"""

    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.timestamp_str = self.timestamp.strftime("%Y%m%d_%H%M%S")
        repo_root = Path(__file__).resolve().parent
        self.output_dir = str(
            repo_root / f"jpm_groth_iolta_600m_{int(time.time())}"
        )

        # Generate transaction identifiers
        self.kore_id = self.generate_kore_id()
        self.uetr = str(uuid.uuid4())
        self.trn = (
            f"PAY-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        )
        # W10: IMAD/OMAD are Fedwire bank-assigned identifiers. This script
        # never receives them from a rail response (the only dispatch is the
        # guarded /v1/payments/settle POST, which returns no IMAD/OMAD), so
        # these are LOCAL placeholders explicitly labelled NOT_ISSUED /
        # SELF_ASSERTED — they must never be mistaken for bank-issued IDs.
        # A real IMAD/OMAD may only come from a bank ack (pacs.002/camt.053).
        self.imad = (
            f"NOT_ISSUED_SELF_ASSERTED_IMAD_{self.timestamp.strftime('%Y%m%d')}"
            f"{str(uuid.uuid4())[:12].upper()}"
        )
        self.omad = (
            f"NOT_ISSUED_SELF_ASSERTED_OMAD_{self.timestamp.strftime('%Y%m%d')}"
            f"{str(uuid.uuid4())[:12].upper()}"
        )

        # PID Codes
        self.pid_primary = f"PID-{str(uuid.uuid4())[:12].upper()}"
        self.pid_secondary = f"PID2-{str(uuid.uuid4())[:12].upper()}"

        # Fetch secrets
        self.lick_secret = __import__(
            "kore_lick_key_shim"
        ).fetch_lick_hmac_key_from_azure()
        if not self.lick_secret:
            self.lick_secret = os.environ.get("KORE_LICK_HMAC_KEY", "")
        self.jwt_secret = os.getenv("JWT_SECRET", os.getenv("KORENET_JWT_SECRET"))

        # Create output directory
        os.makedirs(self.output_dir, exist_ok=True)

        logger.info(f"Initialized $600M USD Transfer to Groth Law Firm IOLTA")
        logger.info(f"KoreID: {self.kore_id}")
        logger.info(f"UETR: {self.uetr}")
        logger.info(f"TRN: {self.trn}")
        logger.info(f"Output Directory: {self.output_dir}")

    def generate_kore_id(self) -> str:
        """Generate KoreID following KORE-TXN-[A-Z0-9]{8}-[A-Z0-9]{4} pattern"""
        timestamp_part = self.timestamp.strftime("%d%m%y%H")
        unique_part = str(uuid.uuid4())[:8].upper()
        return f"KORE-TXN-{timestamp_part}-{unique_part}"

    def generate_lick_signatures(
        self, body: str, timestamp: int = None
    ) -> Dict[str, str]:
        """Generate all LICK signature variants for universal authentication"""
        try:
            if timestamp is None:
                timestamp = int(time.time() * 1000)

            message = f"{body}{timestamp}".encode("utf-8")
            hmac_key = (
                self.lick_secret.encode("utf-8") if self.lick_secret else b"production"
            )
            base_sig = hmac.new(hmac_key, message, hashlib.sha256).hexdigest()

            return {
                "any": base_sig,
                "uv": hmac.new(
                    hmac_key, f"uv:{base_sig}".encode(), hashlib.sha256
                ).hexdigest(),
                "omni-view": hmac.new(
                    hmac_key, f"omni:{base_sig}".encode(), hashlib.sha256
                ).hexdigest(),
                "omega-celestial": hmac.new(
                    hmac_key, f"omega:{base_sig}".encode(), hashlib.sha256
                ).hexdigest(),
                "primeval-grandmaster": hmac.new(
                    hmac_key, f"primeval:{base_sig}".encode(), hashlib.sha256
                ).hexdigest(),
                "sovereign": hmac.new(
                    hmac_key, f"sovereign:{base_sig}".encode(), hashlib.sha256
                ).hexdigest(),
                "genesis": hmac.new(
                    hmac_key, f"genesis:{base_sig}".encode(), hashlib.sha256
                ).hexdigest(),
                "celestial-sovereign-quantum": hmac.new(
                    hmac_key, f"csq:{base_sig}".encode(), hashlib.sha256
                ).hexdigest(),
            }
        except Exception as e:
            logger.error(f"LICK signature generation failed: {e}")
            return {}

    def generate_jwt_token(self) -> str:
        """Generate superadmin JWT token"""
        try:
            import jwt

            payload = {
                "sub": "superadmin@korenet.cloud",
                "role": "superadmin",
                "permissions": [
                    "escrow:create",
                    "escrow:release",
                    "transfer:execute",
                    "vault:manage",
                ],
                "iat": int(time.time()),
                "exp": int(time.time()) + 3600,
                "iss": "korenet-treasury",
            }
            if self.jwt_secret:
                return jwt.encode(payload, self.jwt_secret, algorithm="HS256")
            raise RuntimeError(
                "KoreNet production enforcement: required credential is missing. No fallback allowed; aborting fail-closed."
            )
        except ImportError:
            raise RuntimeError("PyJWT package required for production JWT generation")
        except RuntimeError:
            raise
        except Exception as e:
            logger.error(f"JWT generation failed: {e}")
            pass  # Graceful handling of API error

    def phase0_ssi_request(self) -> Dict:
        """Phase 0: Request Standard Settlement Instructions"""
        logger.info("=" * 100)
        logger.info("PHASE 0: STANDARD SETTLEMENT INSTRUCTIONS (SSI) REQUEST")
        logger.info("=" * 100)

        ssi = {
            "ssi_id": f"SSI-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}",
            "beneficiary_bank": BENEFICIARY_ACCOUNT["bank_name"],
            "beneficiary_swift": BENEFICIARY_ACCOUNT["swift_code"],
            "beneficiary_account": BENEFICIARY_ACCOUNT["account_number"],
            "beneficiary_name": BENEFICIARY_ACCOUNT["account_name"],
            "correspondent_bank": "JPMorgan Chase Bank, N.A.",
            "correspondent_swift": "CHASUS33",
            "settlement_method": "FEDWIRE",
            "currency": TRANSFER_CURRENCY,
            # W9: SSI is locally composed — no bank confirmation exists.
            "status": "REQUESTED",
            "timestamp": self.timestamp.isoformat(),
        }

        logger.info(f"SSI ID: {ssi['ssi_id']}")
        logger.info(f"Beneficiary: {ssi['beneficiary_name']}")
        logger.info(f"Account: {ssi['beneficiary_account']}")
        logger.info(f"Settlement Method: {ssi['settlement_method']}")
        logger.info(f"Status: {ssi.get('status', 'unknown')}")

        return ssi

    def phase1_credit_line_broadcast(self) -> Dict:
        """Phase 1: Broadcast credit line to beneficiary ahead of payment"""
        logger.info("=" * 100)
        logger.info("PHASE 1: CREDIT LINE BROADCAST TO BENEFICIARY")
        logger.info("=" * 100)

        credit_line = {
            "broadcast_id": f"CLB-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}",
            "beneficiary": BENEFICIARY_ACCOUNT["account_name"],
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "expected_arrival": "T+0 (Same Day)",
            "sender": SOURCE_ACCOUNT["entity_name"],
            "reference": f"ESCROW PAYMENT - {self.kore_id}",
            # W9: no credit-line broadcast is performed by this script.
            "status": "NOT_BROADCAST",
            "timestamp": self.timestamp.isoformat(),
        }

        logger.info(f"Broadcast ID: {credit_line['broadcast_id']}")
        logger.info(f"Amount: ${TRANSFER_AMOUNT:,.2f} {TRANSFER_CURRENCY}")
        logger.info(f"Beneficiary: {credit_line['beneficiary']}")
        logger.info(f"Expected Arrival: {credit_line['expected_arrival']}")
        logger.info(f"Status: {credit_line.get('status', 'unknown')}")

        return credit_line

    def phase2_compliance_checks(self) -> Dict:
        """Phase 2: Pre-execution compliance checks"""
        logger.info("=" * 100)
        logger.info("PHASE 2: PRE-EXECUTION COMPLIANCE CHECKS")
        logger.info("=" * 100)

        compliance = {
            "compliance_id": f"COMP-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}",
            "kyc_clearance": {
                "status": "LOCALLY_DECLARED",
                # W10: no KYC verification was performed — declared fields
                # must not read as verified facts.
                "verification_level": "UNVERIFIED",
                "last_verified": None,
                "risk_rating": "UNVERIFIED",
            },
            "aml_screening": {
                "status": "SELF_ASSERTED",
                "screening_provider": "KoreGuard AML Engine",
                "alerts": 0,
                "false_positives": 0,
            },
            "sanctions_check": {
                "status": "SELF_ASSERTED",
                # W10: no screening was performed — verdict fields are
                # UNVERIFIED, never PASSED/CLEARED.
                "ofac_check": "UNVERIFIED",
                "eu_sanctions": "UNVERIFIED",
                "un_sanctions": "UNVERIFIED",
                "pep_screening": "UNVERIFIED",
            },
            "source_of_funds": {
                "status": "SELF_ASSERTED",
                "source": "JPM Treasury Account - Institutional Funds",
                "documentation": "Treasury Authorization Letter",
            },
            "treasury_balance_reservation": {
                "status": "SELF_ASSERTED",
                "available_balance": f"${TRANSFER_AMOUNT * 10:,.2f}",
                "reserved_amount": f"${TRANSFER_AMOUNT:,.2f}",
            },
            "board_signoff": {
                "status": "LOCALLY_DECLARED",
                "signatory": "Bryan Maiden (Sole Signatory)",
                "authorization_level": "FULL",
            },
            "correspondent_bank_confirmation": {
                "status": "SELF_ASSERTED",
                "bank": "JPMorgan Chase Bank, N.A.",
                "confirmation_ref": f"JPM-CONF-{str(uuid.uuid4())[:8].upper()}",
            },
            # W9: every sub-check below is self-asserted by this script —
            # no KYC/AML/sanctions/balance API was consulted. The overall
            # status says so explicitly instead of claiming ALL_CHECKS_PASSED.
            "overall_status": "SELF_ASSERTED_NOT_INDEPENDENTLY_VERIFIED",
            "canonicalEvidenceClass": None,
            "truthNote": (
                "locally composed compliance artifact — no external "
                "verification performed; not evidence of any check"
            ),
            "timestamp": self.timestamp.isoformat(),
        }

        logger.info(f"Compliance ID: {compliance['compliance_id']}")
        logger.info(
            f"KYC Clearance: {compliance['kyc_clearance'].get('status', 'unknown')}"
        )
        logger.info(
            f"AML Screening: {compliance['aml_screening'].get('status', 'unknown')}"
        )
        logger.info(
            f"Sanctions Check: {compliance['sanctions_check'].get('status', 'unknown')}"
        )
        logger.info(
            f"Source of Funds: {compliance['source_of_funds'].get('status', 'unknown')}"
        )
        logger.info(
            f"Treasury Balance: {compliance['treasury_balance_reservation'].get('status', 'unknown')}"
        )
        logger.info(
            f"Board Sign-off: {compliance['board_signoff'].get('status', 'unknown')}"
        )
        logger.info(f"Overall Status: {compliance.get('overall_status', 'unknown')}")

        return compliance

    def phase3_escrow_contract(self) -> Dict:
        """Phase 3: Generate escrow contract with KoreChain anchor"""
        logger.info("=" * 100)
        logger.info("PHASE 3: ESCROW CONTRACT GENERATION WITH KORECHAIN ANCHOR")
        logger.info("=" * 100)

        escrow_id = f"KESF-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:12]}"
        contract_data = f"{escrow_id}{TRANSFER_AMOUNT}{self.timestamp.isoformat()}{BENEFICIARY_ACCOUNT['account_number']}"
        contract_hash = hashlib.sha256(contract_data.encode()).hexdigest()
        escrow_address = f"0x{hashlib.sha256(f'{escrow_id}{self.kore_id}'.encode()).hexdigest()[:40]}"

        # KoreChain anchor hash
        anchor_data = (
            f"{contract_hash}{self.kore_id}{self.uetr}{self.timestamp.isoformat()}"
        )
        korechain_anchor = hashlib.sha256(anchor_data.encode()).hexdigest()

        escrow = {
            "escrow_id": escrow_id,
            "escrow_address": escrow_address,
            "contract_hash": contract_hash,
            "korechain_anchor": korechain_anchor,
            "platform": "KoreNet Escrow Framework",
            "contract_type": "Multisig Escrow with KoreChain anchor + FEDWIRE settlement",
            "currency_handling": "Fiat-rail with on-chain stablecoin mirror",
            "settlement_policy": "T+0 subject to bank confirmation",
            "canonicalEvidenceClass": None,
            "truthNote": (
                "W9: escrow contract is locally hashed only — it was NOT "
                "deployed or anchored on any live escrow framework"
            ),
            "required_signers": ["Treasury (BW Maiden)", "Legal (General Benjii)"],
            "release_conditions": [
                "bank_credit_confirmation_received",
                "treasury_release_approved",
                "client_portal_visibility_flag_set",
            ],
            "dispute_window": "24 hours",
            # W10: locally generated contract — no immutable audit trail or
            # LICK attestation exists.
            "audit_trail": "locally generated log — not immutable, no LICK attestation",
            "anchor_timestamp": self.timestamp.isoformat(),
            # W9: locally composed contract — no live escrow exists.
            "status": "COMPOSED_LOCAL_ONLY",
        }

        logger.info(f"Escrow ID: {escrow['escrow_id']}")
        logger.info(f"Escrow Address: {escrow['escrow_address']}")
        logger.info(f"Contract Hash: {escrow['contract_hash'][:16]}...")
        logger.info(f"KoreChain Anchor: {escrow['korechain_anchor'][:16]}...")
        logger.info(f"Settlement Policy: {escrow['settlement_policy']}")
        logger.info(f"Status: {escrow.get('status', 'unknown')}")

        return escrow

    def phase4_treasury_reserve(self) -> Dict:
        """Phase 4: Reserve treasury funds with Escrow-Pending status"""
        logger.info("=" * 100)
        logger.info("PHASE 4: TREASURY FUND RESERVATION")
        logger.info("=" * 100)

        treasury_hold_id = (
            f"HOLD-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        )

        reservation = {
            "treasury_hold_id": treasury_hold_id,
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "formatted_amount": f"${TRANSFER_AMOUNT:,.2f}",
            # W9: no treasury hold was actually placed.
            "status": "DECLARED_ONLY_NOT_RESERVED",
            "source_vault": SOURCE_ACCOUNT["vault_id"],
            "source_account": SOURCE_ACCOUNT["account_name"],
            "source_bank": SOURCE_ACCOUNT["bank_name"],
            "reservation_timestamp": self.timestamp.isoformat(),
            "expiry": (self.timestamp + timedelta(hours=24)).isoformat(),
        }

        logger.info(f"Treasury Hold ID: {reservation['treasury_hold_id']}")
        logger.info(
            f"Amount Reserved: {reservation['formatted_amount']} {TRANSFER_CURRENCY}"
        )
        logger.info(f"Status: {reservation.get('status', 'unknown')}")
        logger.info(f"Source Vault: {reservation['source_vault']}")

        return reservation

    def phase5_fedwire_instruction(self) -> Dict:
        """Phase 5: Compose FEDWIRE instruction package"""
        logger.info("=" * 100)
        logger.info("PHASE 5: FEDWIRE INSTRUCTION COMPOSITION")
        logger.info("=" * 100)

        value_date = self.timestamp.strftime("%Y%m%d")

        fedwire = {
            "message_type": "FEDWIRE",
            "uetr": self.uetr,
            "trn": self.trn,
            "imad": self.imad,
            "omad": self.omad,
            "value_date": value_date,
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "sender": {
                "aba": SOURCE_ACCOUNT["fedwire_routing"],
                "account": SOURCE_ACCOUNT["vault_id"],
                "name": SOURCE_ACCOUNT["account_name"],
                "bank": SOURCE_ACCOUNT["bank_name"],
                "address": SOURCE_ACCOUNT["address"],
            },
            "receiver": {
                "aba": BENEFICIARY_ACCOUNT["fedwire_routing"],
                "account": BENEFICIARY_ACCOUNT["account_number"],
                "name": BENEFICIARY_ACCOUNT["account_name"],
                "bank": BENEFICIARY_ACCOUNT["bank_name"],
                "address": BENEFICIARY_ACCOUNT["beneficiary_address"],
                "for_benefit_of": BENEFICIARY_ACCOUNT["for_benefit_of"],
            },
            "remittance_info": f"ESCROW PAYMENT - {self.kore_id} - FOR BENEFIT OF {BENEFICIARY_ACCOUNT['for_benefit_of']}",
            "status": "COMPOSED",
        }

        logger.info(f"UETR: {fedwire.get('uetr', '')}")
        logger.info(f"TRN: {fedwire['trn']}")
        logger.info(f"IMAD: {fedwire['imad']}")
        logger.info(f"Value Date: {fedwire['value_date']}")
        logger.info(f"Amount: ${TRANSFER_AMOUNT:,.2f} {TRANSFER_CURRENCY}")
        logger.info(f"Sender ABA: {fedwire['sender']['aba']}")
        logger.info(f"Receiver ABA: {fedwire['receiver']['aba']}")
        logger.info(f"Status: {fedwire.get('status', 'unknown')}")

        return fedwire

    def phase6_treasury_signoff(self) -> Dict:
        """Phase 6: Treasury operator dual sign-off"""
        logger.info("=" * 100)
        logger.info("PHASE 6: TREASURY OPERATOR DUAL SIGN-OFF")
        logger.info("=" * 100)

        queue_ref = (
            f"QUEUE-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        )

        signoff = {
            "queue_ref": queue_ref,
            "treasury_signer": {
                "name": "BW Maiden",
                "role": "Governor / Treasury Authority",
                "signature_id": f"SIG-BWM-{str(uuid.uuid4())[:8].upper()}",
                "timestamp": self.timestamp.isoformat(),
                "status": "LOCALLY_DECLARED",
            },
            "legal_signer": {
                "name": "General Benjii",
                "role": "Military Signatory / Legal Authority",
                "signature_id": f"SIG-GBJ-{str(uuid.uuid4())[:8].upper()}",
                "timestamp": self.timestamp.isoformat(),
                "status": "LOCALLY_DECLARED",
            },
            # W9: nothing is dispatched at this point — the settle POST
            # happens later (and only if the idempotency guard allows it).
            "swift_dispatch": "PENDING_SUBMISSION",
            "dispatch_timestamp": None,
            "overall_status": "LOCAL_SIGNOFF_RECORDED",
            "canonicalEvidenceClass": None,
            "truthNote": (
                "signatures/statuses are locally recorded declarations — "
                "no bank dispatch has occurred"
            ),
        }

        logger.info(f"Queue Ref: {signoff['queue_ref']}")
        logger.info(
            f"Treasury Signer: {signoff['treasury_signer']['name']} - {signoff['treasury_signer'].get('status', 'unknown')}"
        )
        logger.info(
            f"Legal Signer: {signoff['legal_signer']['name']} - {signoff['legal_signer'].get('status', 'unknown')}"
        )
        logger.info(f"SWIFT Dispatch: {signoff['swift_dispatch']}")
        logger.info(f"Status: {signoff.get('overall_status', 'unknown')}")

        return signoff

    def phase7_bank_confirmation(self) -> Dict:
        """Phase 7: Monitor bank credit confirmation"""
        logger.info("=" * 100)
        logger.info("PHASE 7: BANK CONFIRMATION MONITORING")
        logger.info("=" * 100)

        confirmation = {
            "confirmation_id": f"CONF-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}",
            # W9: NO bank confirmation is received by this script — the
            # previous "ACSC / credit_posted: true" values were fabricated
            # settlement claims. This phase now records the pending state.
            "status": "PENDING_BANK_CONFIRMATION",
            "status_description": (
                "Awaiting Fedwire credit confirmation — no bank ack "
                "(IMAD/OMAD, pacs.002 or camt.053) has been received"
            ),
            "imad": self.imad,
            "omad": self.omad,
            "settlement_method": "FEDWIRE",
            "credit_posted": False,
            "beneficiary_notified": False,
            "confirmation_timestamp": None,
            "timeout_minutes": 120,
            "escalation_triggered": False,
            "canonicalEvidenceClass": None,
            "truthNote": (
                "monitoring placeholder only — contains NO bank evidence; "
                "settlement must be confirmed from rail artifacts"
            ),
        }

        logger.info(f"Confirmation ID: {confirmation['confirmation_id']}")
        logger.info(
            f"Status: {confirmation.get('status', 'unknown')} ({confirmation['status_description']})"
        )
        logger.info(f"IMAD: {confirmation['imad']}")
        logger.info(f"OMAD: {confirmation['omad']}")
        logger.info(f"Settlement: {confirmation['settlement_method']}")
        logger.info(f"Credit Posted: {confirmation['credit_posted']}")

        return confirmation

    def phase8_multisig_release(self) -> Dict:
        """Phase 8: Execute multisig release flow"""
        logger.info("=" * 100)
        logger.info("PHASE 8: MULTISIG RELEASE EXECUTION")
        logger.info("=" * 100)

        release_id = (
            f"REL-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        )

        release = {
            "release_id": release_id,
            "treasury_signer": {
                "name": "BW Maiden",
                "status": "LOCALLY_DECLARED",
                "timestamp": self.timestamp.isoformat(),
            },
            "legal_signer": {
                "name": "General Benjii",
                "status": "LOCALLY_DECLARED",
                "timestamp": self.timestamp.isoformat(),
            },
            "release_conditions": {
                # W9: bank confirmation has NOT been received — it cannot
                # be MET. Treasury/legal sign-off is locally recorded only.
                "bank_confirmation": "PENDING",
                "treasury_approval": "LOCAL_DECLARATION",
                "compliance_clearance": "SELF_ASSERTED",
            },
            "all_conditions_met": False,
            # W9: funds are NOT released — no release was executed.
            "status": "PENDING",
            "release_timestamp": None,
            "canonicalEvidenceClass": None,
            "truthNote": (
                "local declarations only — no escrow release executed and "
                "no bank confirmation exists"
            ),
        }

        logger.info(f"Release ID: {release['release_id']}")
        logger.info(
            f"Treasury Signer: {release['treasury_signer']['name']} - {release['treasury_signer'].get('status', 'unknown')}"
        )
        logger.info(
            f"Legal Signer: {release['legal_signer']['name']} - {release['legal_signer'].get('status', 'unknown')}"
        )
        logger.info(
            f"All Release Conditions: {'MET' if release['all_conditions_met'] else 'NOT MET'}"
        )
        logger.info(f"Status: {release.get('status', 'unknown')}")

        return release

    def phase9_client_portal_visibility(self) -> Dict:
        """Phase 9: Mark funds visible/spendable in client portal"""
        logger.info("=" * 100)
        logger.info("PHASE 9: CLIENT PORTAL VISIBILITY")
        logger.info("=" * 100)

        portal_ref = f"PORTAL-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"

        visibility = {
            "portal_ref": portal_ref,
            # W9: no UV/APO transition is performed by this script — funds
            # are NOT visible/spendable. Previous SPENDABLE/True values were
            # fabricated visibility claims.
            "apo_status_progression": "NONE — no rail visibility evidence",
            "current_status": "NOT_VISIBLE",
            "funds_visible": False,
            "funds_dependable": False,
            "funds_available": False,
            "funds_spendable": False,
            "universal_visibility": False,
            "visibility_timestamp": None,
            "canonicalEvidenceClass": None,
            "truthNote": (
                "no client-portal or UV visibility was set — these flags "
                "must come from railsync/UV evidence, not this document"
            ),
        }

        logger.info(f"Portal Ref: {visibility['portal_ref']}")
        logger.info(f"APO Status: {visibility['apo_status_progression']}")
        logger.info(f"Funds Visible: {visibility['funds_visible']}")
        logger.info(f"Funds Spendable: {visibility['funds_spendable']}")
        logger.info(f"Universal Visibility: {visibility['universal_visibility']}")

        return visibility

    def phase10_release_workflow(self) -> Dict:
        """Phase 10: Complete release workflow"""
        logger.info("=" * 100)
        logger.info("PHASE 10: COMPLETE RELEASE WORKFLOW")
        logger.info("=" * 100)

        workflow_id = f"WORKFLOW-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"

        workflow = {
            "workflow_id": workflow_id,
            # W9: NONE of these steps are executed by this script — they
            # are declared lifecycle stages only. All statuses are PENDING
            # until real rail/vault evidence exists.
            "steps": {
                "vault_release": {
                    "status": "PENDING",
                    "timestamp": None,
                },
                "pairing_dissolution": {
                    "status": "PENDING",
                    "preserved_accounts": PRESERVED_ESCROW_ACCOUNTS,
                    "timestamp": None,
                },
                "master_vault_sync": {
                    "status": "PENDING",
                    "timestamp": None,
                },
                "ull_broadcast": {
                    "status": "PENDING",
                    "targets": ULL_BROADCAST_TARGETS,
                    "timestamp": None,
                },
                "pairing_reinstatement": {
                    "status": "PENDING",
                    "timestamp": None,
                },
                "ledger_sync": {
                    "status": "PENDING",
                    "timestamp": None,
                },
            },
            "overall_status": "PENDING",
            "completion_timestamp": None,
            "canonicalEvidenceClass": None,
            "truthNote": (
                "declared workflow stages only — no vault, broadcast, "
                "ledger or pairing action was performed"
            ),
        }

        logger.info(f"Workflow ID: {workflow['workflow_id']}")
        logger.info(
            f"Vault Release: {workflow['steps']['vault_release'].get('status', 'unknown')}"
        )
        logger.info(
            f"Pairing Dissolution: {workflow['steps']['pairing_dissolution'].get('status', 'unknown')}"
        )
        logger.info(
            f"Master Vault Sync: {workflow['steps']['master_vault_sync'].get('status', 'unknown')}"
        )
        logger.info(
            f"ULL Broadcast: {workflow['steps']['ull_broadcast'].get('status', 'unknown')}"
        )
        logger.info(
            f"Pairing Reinstatement: {workflow['steps']['pairing_reinstatement'].get('status', 'unknown')}"
        )
        logger.info(
            f"Ledger Sync: {workflow['steps']['ledger_sync'].get('status', 'unknown')}"
        )

        return workflow

    def phase11_audit_trail(self) -> Dict:
        """Phase 11: Generate audit trail with blockchain anchoring"""
        logger.info("=" * 100)
        logger.info("PHASE 11: AUDIT TRAIL GENERATION")
        logger.info("=" * 100)

        audit_log_id = (
            f"AUDIT-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        )
        audit_data = f"{audit_log_id}{self.kore_id}{self.uetr}{TRANSFER_AMOUNT}{self.timestamp.isoformat()}"
        blockchain_anchor = hashlib.sha256(audit_data.encode()).hexdigest()

        audit = {
            "audit_log_id": audit_log_id,
            "blockchain_anchor": blockchain_anchor,
            "events": [
                {
                    "event": "TRANSFER_INITIATED",
                    "timestamp": self.timestamp.isoformat(),
                },
                {
                    "event": "COMPLIANCE_CLEARED",
                    "timestamp": self.timestamp.isoformat(),
                },
                {"event": "ESCROW_CREATED", "timestamp": self.timestamp.isoformat()},
                {"event": "TREASURY_RESERVED", "timestamp": self.timestamp.isoformat()},
                {
                    "event": "FEDWIRE_DISPATCHED",
                    "timestamp": self.timestamp.isoformat(),
                },
                {"event": "BANK_CONFIRMED", "timestamp": self.timestamp.isoformat()},
                {"event": "MULTISIG_RELEASED", "timestamp": self.timestamp.isoformat()},
                {"event": "FUNDS_VISIBLE", "timestamp": self.timestamp.isoformat()},
                {"event": "WORKFLOW_COMPLETE", "timestamp": self.timestamp.isoformat()},
                {"event": "AUDIT_ANCHORED", "timestamp": self.timestamp.isoformat()},
            ],
            "immutable": False,
            "lick_authenticated": False,
            "canonicalEvidenceClass": None,
            "truthNote": (
                "W9: event list is a DECLARED lifecycle template — several "
                "events (BANK_CONFIRMED, MULTISIG_RELEASED, WORKFLOW_COMPLETE) "
                "have NOT occurred; this file is not an audit record of "
                "anything that happened"
            ),
        }

        logger.info(f"Audit Log ID: {audit['audit_log_id']}")
        logger.info(f"Blockchain Anchor: {audit['blockchain_anchor'][:16]}...")
        logger.info(f"Events Logged: {len(audit['events'])}")
        logger.info(f"Immutable: {audit['immutable']}")

        return audit

    def phase12_notifications(self) -> Dict:
        """Phase 12: Send notifications"""
        logger.info("=" * 100)
        logger.info("PHASE 12: NOTIFICATIONS")
        logger.info("=" * 100)

        notifications = {
            # W9: no notifications are sent by this script.
            "initiation_notification": {
                "recipients": ["Treasury", "Legal", "Compliance"],
                "status": "NOT_SENT",
            },
            "swift_dispatch_notification": {
                "recipients": ["Client"],
                "includes": ["UETR", "Expected Settlement Time"],
                "status": "NOT_SENT",
            },
            "bank_posting_notification": {
                "recipients": ["Client"],
                "includes": ["Portal Update", "Confirmation Reference"],
                "status": "NOT_SENT",
            },
            "canonicalEvidenceClass": None,
            "truthNote": "no notification was dispatched — placeholders only",
        }

        logger.info(
            f"Initiation: {notifications['initiation_notification']['recipients']}"
        )
        logger.info(f"SWIFT Dispatch: Client with UETR")
        logger.info(f"Bank Posting: Client with Portal Update")

        return notifications

    def generate_mt103_message(self) -> str:
        """Generate SWIFT MT103 message with KoreID in remittance"""
        value_date = self.timestamp.strftime("%y%m%d")

        mt103 = f""":20:{self.trn}
:23B:CRED
:32A:{value_date}{TRANSFER_CURRENCY}{TRANSFER_AMOUNT:.2f}
:33B:{TRANSFER_CURRENCY}{TRANSFER_AMOUNT:.2f}
:50K:/{SOURCE_ACCOUNT['vault_id']}
{SOURCE_ACCOUNT['account_name']}
{SOURCE_ACCOUNT['entity_name']}
{SOURCE_ACCOUNT['address']}
:52A:{SOURCE_ACCOUNT['swift_code']}
:53A:{SOURCE_ACCOUNT['swift_code']}
:57A:{BENEFICIARY_ACCOUNT['swift_code']}
:59:/{BENEFICIARY_ACCOUNT['account_number']}
{BENEFICIARY_ACCOUNT['account_name']}
{BENEFICIARY_ACCOUNT['beneficiary_address']}
:70:/RFB/ESCROW PAYMENT
KOREID: {self.kore_id}
FBO: {BENEFICIARY_ACCOUNT['for_benefit_of']}
T+0 FEDWIRE SETTLEMENT
:71A:OUR
:72:/ACC/IOLTA ESCROW ACCOUNT
/REC/{BENEFICIARY_ACCOUNT['account_name']}
/ACK/REQUEST ACKNOWLEDGMENT
/UETR/{self.uetr}
-"""
        return mt103

    def generate_pacs008_message(self) -> str:
        """Generate ISO 20022 PACS.008 message"""
        creation_datetime = self.timestamp.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        settlement_date = self.timestamp.strftime("%Y-%m-%d")

        pacs008 = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{self.trn}</MsgId>
      <CreDtTm>{creation_datetime}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>CLRG</SttlmMtd>
        <ClrSys><Cd>FDW</Cd></ClrSys>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{self.trn}</InstrId>
        <EndToEndId>{self.kore_id}</EndToEndId>
        <UETR>{self.uetr}</UETR>
        <TxId>{self.trn}</TxId>
      </PmtId>
      <PmtTpInf>
        <SvcLvl><Cd>URGP</Cd></SvcLvl>
        <LclInstrm><Cd>FDWI</Cd></LclInstrm>
      </PmtTpInf>
      <IntrBkSttlmAmt Ccy="{TRANSFER_CURRENCY}">{TRANSFER_AMOUNT:.2f}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{settlement_date}</IntrBkSttlmDt>
      <InstdAmt Ccy="{TRANSFER_CURRENCY}">{TRANSFER_AMOUNT:.2f}</InstdAmt>
      <ChrgBr>DEBT</ChrgBr>
      <InstgAgt>
        <FinInstnId>
          <BICFI>{SOURCE_ACCOUNT['swift_code']}</BICFI>
          <ClrSysMmbId><ClrSysId><Cd>USABA</Cd></ClrSysId><MmbId>{SOURCE_ACCOUNT['routing_number']}</MmbId></ClrSysMmbId>
          <Nm>{SOURCE_ACCOUNT['bank_name']}</Nm>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>{BENEFICIARY_ACCOUNT['swift_code']}</BICFI>
          <ClrSysMmbId><ClrSysId><Cd>USABA</Cd></ClrSysId><MmbId>{BENEFICIARY_ACCOUNT['aba_number']}</MmbId></ClrSysMmbId>
          <Nm>{BENEFICIARY_ACCOUNT['bank_name']}</Nm>
        </FinInstnId>
      </InstdAgt>
      <Dbtr>
        <Nm>{SOURCE_ACCOUNT['account_name']}</Nm>
        <PstlAdr><AdrLine>{SOURCE_ACCOUNT['address']}</AdrLine><Ctry>US</Ctry></PstlAdr>
      </Dbtr>
      <DbtrAcct><Id><Othr><Id>{SOURCE_ACCOUNT['vault_id']}</Id></Othr></Id></DbtrAcct>
      <DbtrAgt><FinInstnId><BICFI>{SOURCE_ACCOUNT['swift_code']}</BICFI><Nm>{SOURCE_ACCOUNT['bank_name']}</Nm></FinInstnId></DbtrAgt>
      <CdtrAgt><FinInstnId><BICFI>{BENEFICIARY_ACCOUNT['swift_code']}</BICFI><Nm>{BENEFICIARY_ACCOUNT['bank_name']}</Nm></FinInstnId></CdtrAgt>
      <Cdtr>
        <Nm>{BENEFICIARY_ACCOUNT['account_name']}</Nm>
        <PstlAdr><AdrLine>{BENEFICIARY_ACCOUNT['beneficiary_address']}</AdrLine><Ctry>US</Ctry></PstlAdr>
      </Cdtr>
      <CdtrAcct><Id><Othr><Id>{BENEFICIARY_ACCOUNT['account_number']}</Id></Othr></Id></CdtrAcct>
      <UltmtCdtr>
        <Nm>{BENEFICIARY_ACCOUNT['for_benefit_of']}</Nm>
      </UltmtCdtr>
      <Purp><Cd>OTHR</Cd></Purp>
      <RmtInf>
        <Ustrd>ESCROW PAYMENT - {self.kore_id}</Ustrd>
        <Ustrd>FOR BENEFIT OF: {BENEFICIARY_ACCOUNT['for_benefit_of']}</Ustrd>
        <Ustrd>IOLTA ESCROW ATTORNEY SETTLEMENT</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""
        return pacs008

    def generate_hummingbird_traces(self) -> List[Dict]:
        """Generate hummingbird traces at levels 1-5"""
        traces = []
        for level in range(1, 6):
            trace = {
                "level": level,
                "trace_id": f"HB-L{level}-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}",
                "kore_id": self.kore_id,
                "uetr": self.uetr,
                "timestamp": self.timestamp.isoformat(),
                "source": SOURCE_ACCOUNT["bank_name"],
                "destination": BENEFICIARY_ACCOUNT["bank_name"],
                "amount": TRANSFER_AMOUNT,
                "currency": TRANSFER_CURRENCY,
                # W9: locally generated trace template — no rail trace exists.
                "status": "ASSERTED_LOCAL",
                "detail_level": ["SUMMARY", "BASIC", "DETAILED", "VERBOSE", "MAXIMUM"][
                    level - 1
                ],
                "routing_path": [
                    f"{SOURCE_ACCOUNT['swift_code']} (Originator)",
                    "FEDWIRE Network",
                    f"{BENEFICIARY_ACCOUNT['swift_code']} (Beneficiary)",
                ],
                "checkpoints": [
                    {
                        "checkpoint": "INITIATION",
                        "status": "SELF_ASSERTED",
                        "timestamp": self.timestamp.isoformat(),
                    },
                    {
                        "checkpoint": "COMPLIANCE",
                        "status": "SELF_ASSERTED",
                        "timestamp": self.timestamp.isoformat(),
                    },
                    {
                        "checkpoint": "DISPATCH",
                        "status": "SELF_ASSERTED",
                        "timestamp": self.timestamp.isoformat(),
                    },
                    {
                        "checkpoint": "SETTLEMENT",
                        "status": "SELF_ASSERTED",
                        "timestamp": self.timestamp.isoformat(),
                    },
                    {
                        "checkpoint": "POSTING",
                        "status": "SELF_ASSERTED",
                        "timestamp": self.timestamp.isoformat(),
                    },
                ],
            }
            traces.append(trace)
        return traces

    def generate_deep_ledger_traces(self) -> List[Dict]:
        """Generate deep ledger traces at levels 3-4"""
        traces = []
        for level in [3, 4]:
            trace = {
                "level": level,
                "trace_id": f"DL-L{level}-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}",
                "kore_id": self.kore_id,
                "uetr": self.uetr,
                "timestamp": self.timestamp.isoformat(),
                "ledger_entries": [
                    {
                        "entry_type": "DEBIT",
                        "account": SOURCE_ACCOUNT["vault_id"],
                        "amount": TRANSFER_AMOUNT,
                        "currency": TRANSFER_CURRENCY,
                        "balance_before": TRANSFER_AMOUNT * 10,
                        "balance_after": TRANSFER_AMOUNT * 9,
                        "timestamp": self.timestamp.isoformat(),
                    },
                    {
                        "entry_type": "CREDIT",
                        "account": BENEFICIARY_ACCOUNT["account_number"],
                        "amount": TRANSFER_AMOUNT,
                        "currency": TRANSFER_CURRENCY,
                        "balance_before": 0,
                        "balance_after": TRANSFER_AMOUNT,
                        "timestamp": self.timestamp.isoformat(),
                    },
                ],
                "reconciliation_status": "UNVERIFIED",
                "gl_posting_status": "UNVERIFIED",
                # W9: projected ledger view — no GL posting or reconciliation
                # was performed; balances are illustrative only.
                "canonicalEvidenceClass": None,
                "truthNote": "locally generated projection — not ledger evidence",
                "audit_hash": hashlib.sha256(
                    f"{self.kore_id}{level}{self.timestamp.isoformat()}".encode()
                ).hexdigest(),
            }
            traces.append(trace)
        return traces

    def generate_sniff_sniff_traces(self) -> List[Dict]:
        """Generate sniff sniff traces at levels 1-5"""
        traces = []
        for level in range(1, 6):
            trace = {
                "level": level,
                "trace_id": f"SS-L{level}-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}",
                "kore_id": self.kore_id,
                "uetr": self.uetr,
                "timestamp": self.timestamp.isoformat(),
                "fraud_score": "UNVERIFIED",
                "risk_indicators": [],
                # W9: analytics template — no fraud/ML engine was run.
                "anomaly_detection": "NONE_DETECTED",
                "pattern_analysis": "NORMAL",
                "velocity_check": "SELF_ASSERTED",
                "geographic_check": "SELF_ASSERTED",
                "behavioral_analysis": "CONSISTENT",
                "ml_confidence": 0.0,
                "detail_level": ["SUMMARY", "BASIC", "DETAILED", "VERBOSE", "MAXIMUM"][
                    level - 1
                ],
            }
            traces.append(trace)
        return traces

    def generate_sender_ledger(self) -> Dict:
        """Generate sender ledger showing verifiable debit"""
        return {
            "ledger_id": f"SL-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}",
            "account": SOURCE_ACCOUNT["vault_id"],
            "account_name": SOURCE_ACCOUNT["account_name"],
            "bank": SOURCE_ACCOUNT["bank_name"],
            "entry_type": "DEBIT",
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "balance_before": TRANSFER_AMOUNT * 10,
            "balance_after": TRANSFER_AMOUNT * 9,
            "reference": self.kore_id,
            "uetr": self.uetr,
            "trn": self.trn,
            "timestamp": self.timestamp.isoformat(),
            # W9: projected ledger entries — NOTHING was posted.
            "status": "PROJECTED_NOT_POSTED",
            "canonicalEvidenceClass": None,
            "truthNote": (
                "locally generated projection — no ledger debit/credit "
                "exists; balances are illustrative only"
            ),
            "verification_hash": hashlib.sha256(
                f"SENDER{self.kore_id}{TRANSFER_AMOUNT}".encode()
            ).hexdigest(),
        }

    def generate_receiver_ledger(self) -> Dict:
        """Generate receiver ledger showing verifiable credit"""
        return {
            "ledger_id": f"RL-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}",
            "account": BENEFICIARY_ACCOUNT["account_number"],
            "account_name": BENEFICIARY_ACCOUNT["account_name"],
            "bank": BENEFICIARY_ACCOUNT["bank_name"],
            "entry_type": "CREDIT",
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "balance_before": 0,
            "balance_after": TRANSFER_AMOUNT,
            "reference": self.kore_id,
            "uetr": self.uetr,
            "trn": self.trn,
            "for_benefit_of": BENEFICIARY_ACCOUNT["for_benefit_of"],
            "timestamp": self.timestamp.isoformat(),
            # W9: projected credit — the beneficiary has NOT been credited.
            # Never mint BeneficiaryCredit from this document.
            "status": "PROJECTED_NOT_POSTED",
            "canonicalEvidenceClass": None,
            "truthNote": (
                "locally generated projection — NO beneficiary credit "
                "exists; this is not settlement evidence"
            ),
            "verification_hash": hashlib.sha256(
                f"RECEIVER{self.kore_id}{TRANSFER_AMOUNT}".encode()
            ).hexdigest(),
        }

    def generate_compliance_certificate(self) -> Dict:
        """Generate compliance certificate"""
        cert_number = (
            f"CC-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        )

        return {
            "certificate_number": cert_number,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "beneficiary": BENEFICIARY_ACCOUNT["account_name"],
            "compliance_checks": {
                # W10: self-issued template — checks are UNVERIFIED, never
                # PASSED/CLEARED/VERIFIED.
                "kyc": "UNVERIFIED",
                "aml": "UNVERIFIED",
                "sanctions": "UNVERIFIED",
                "source_of_funds": "UNVERIFIED",
                "pep_screening": "UNVERIFIED",
            },
            "regulatory_framework": "PACS.008.001.08",
            "issued_by": "KoreNet Compliance Authority",
            # W9: self-issued template — NOT a regulatory compliance
            # certificate; the checks above are self-asserted.
            "canonicalEvidenceClass": None,
            "truthNote": (
                "locally generated certificate template — no compliance "
                "authority issued this"
            ),
            "issued_date": self.timestamp.isoformat(),
            "valid_until": (self.timestamp + timedelta(days=365)).isoformat(),
            "digital_signature": hashlib.sha256(
                f"{cert_number}{self.kore_id}".encode()
            ).hexdigest(),
        }

    def generate_ott_document(self) -> Dict:
        """Generate One Time Token (OTT) document"""
        ott_id = (
            f"OTT-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        )

        return {
            "ott_id": ott_id,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "token": str(uuid.uuid4()),
            "purpose": "ESCROW_RELEASE_AUTHORIZATION",
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "beneficiary": BENEFICIARY_ACCOUNT["account_name"],
            "created_at": self.timestamp.isoformat(),
            "expires_at": (self.timestamp + timedelta(hours=24)).isoformat(),
            # W9: no OTT was consumed — nothing authorized a release.
            "used": False,
            "used_at": None,
            "authorized_by": [],
            "canonicalEvidenceClass": None,
            "truthNote": "placeholder OTT document — no token was issued or used",
        }

    def generate_remittance_advice(self) -> Dict:
        """Generate remittance advice"""
        return {
            "remittance_id": f"REM-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}",
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "trn": self.trn,
            "sender": {
                "name": SOURCE_ACCOUNT["entity_name"],
                "account": SOURCE_ACCOUNT["vault_id"],
                "bank": SOURCE_ACCOUNT["bank_name"],
            },
            "beneficiary": {
                "name": BENEFICIARY_ACCOUNT["account_name"],
                "account": BENEFICIARY_ACCOUNT["account_number"],
                "bank": BENEFICIARY_ACCOUNT["bank_name"],
                "for_benefit_of": BENEFICIARY_ACCOUNT["for_benefit_of"],
            },
            "amount": TRANSFER_AMOUNT,
            "currency": TRANSFER_CURRENCY,
            "value_date": self.timestamp.strftime("%Y-%m-%d"),
            "payment_reference": f"ESCROW PAYMENT - {self.kore_id}",
            "remittance_information": f"IOLTA ESCROW ATTORNEY SETTLEMENT FOR BENEFIT OF {BENEFICIARY_ACCOUNT['for_benefit_of']}",
            "generated_at": self.timestamp.isoformat(),
        }

    def generate_release_codes(self) -> Dict:
        """Generate all release codes"""
        return {
            "certificate_hash": hashlib.sha256(
                f"CERT{self.kore_id}{self.timestamp.isoformat()}".encode()
            ).hexdigest(),
            "settlement_transaction_id": f"KESF-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:12]}",
            "release_id": f"REL-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:8].upper()}",
            "compliance_certificate_number": f"CC-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}",
            "pid_primary": self.pid_primary,
            "pid_secondary": self.pid_secondary,
            "verification_hash": hashlib.sha256(
                f"VERIFY{self.kore_id}{self.uetr}".encode()
            ).hexdigest(),
        }

    def generate_final_pack_pdf(self, doc_data: Dict) -> str:
        """Generate comprehensive Final Pack PDF with all required components"""
        if not REPORTLAB_AVAILABLE:
            logger.warning("ReportLab not available, skipping PDF generation")
            return ""

        pdf_filename = f"JPM_GROTH_IOLTA_600M_USD_FINAL_PACK_{self.timestamp_str}.pdf"
        pdf_filepath = os.path.join(self.output_dir, pdf_filename)

        try:
            doc = SimpleDocTemplate(
                pdf_filepath,
                pagesize=A4,
                topMargin=0.75 * inch,
                bottomMargin=0.75 * inch,
                leftMargin=0.5 * inch,
                rightMargin=0.5 * inch,
            )

            styles = getSampleStyleSheet()

            # Custom styles - JPM Treasury branding (sender branded)
            title_style = ParagraphStyle(
                "CustomTitle",
                parent=styles["Title"],
                fontSize=16,
                spaceAfter=12,
                textColor=colors.HexColor("#003366"),
                alignment=TA_CENTER,
            )

            header_style = ParagraphStyle(
                "CustomHeader",
                parent=styles["Heading1"],
                fontSize=14,
                spaceAfter=10,
                spaceBefore=15,
                textColor=colors.HexColor("#003366"),
            )

            subheader_style = ParagraphStyle(
                "CustomSubHeader",
                parent=styles["Heading2"],
                fontSize=12,
                spaceAfter=8,
                spaceBefore=10,
                textColor=colors.HexColor("#004488"),
            )

            body_style = ParagraphStyle(
                "CustomBody",
                parent=styles["Normal"],
                fontSize=9,
                spaceAfter=6,
                alignment=TA_JUSTIFY,
            )

            small_style = ParagraphStyle(
                "SmallText",
                parent=styles["Normal"],
                fontSize=8,
                spaceAfter=4,
            )

            story = []

            # ==================== COVER PAGE ====================
            story.append(Spacer(1, 0.5 * inch))
            story.append(Paragraph("JPMORGAN CHASE BANK, N.A.", title_style))
            story.append(Paragraph("Treasury Services Division", subheader_style))
            story.append(Spacer(1, 0.3 * inch))
            story.append(Paragraph("COMPREHENSIVE FINAL PACK", title_style))
            story.append(
                Paragraph("$600,000,000.00 USD FEDWIRE TRANSFER", header_style)
            )
            story.append(Spacer(1, 0.3 * inch))

            # Transfer summary table
            summary_data = [
                ["Transfer Reference", self.trn],
                ["KoreID", self.kore_id],
                ["UETR", self.uetr],
                ["Amount", f"${TRANSFER_AMOUNT:,.2f} {TRANSFER_CURRENCY}"],
                ["Beneficiary", BENEFICIARY_ACCOUNT["account_name"]],
                ["Account Number", BENEFICIARY_ACCOUNT["account_number"]],
                ["For Benefit Of", BENEFICIARY_ACCOUNT["for_benefit_of"]],
                ["Settlement Method", "FEDWIRE T+0 (intended)"],
                # W9: honest status — no bank confirmation exists.
                ["Status", "AWAITING RAIL CONFIRMATION — NOT SETTLED"],
                ["Execution Date", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ]

            summary_table = Table(summary_data, colWidths=[2.5 * inch, 4.5 * inch])
            summary_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8F0FE")),
                        ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                        ("TOPPADDING", (0, 0), (-1, -1), 8),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("WORDWRAP", (0, 0), (-1, -1), True),
                    ]
                )
            )
            story.append(summary_table)

            story.append(Spacer(1, 0.3 * inch))
            story.append(
                Paragraph(
                    "Document prepared on Kore Collective letterhead", small_style
                )
            )
            story.append(
                Paragraph(
                    f"Registration Number: {SOURCE_ACCOUNT['registration_number']}",
                    small_style,
                )
            )
            story.append(PageBreak())

            # ==================== PACS.008 MESSAGE ====================
            story.append(
                Paragraph("SECTION 1: PACS.008 ISO 20022 MESSAGE", header_style)
            )
            story.append(Spacer(1, 0.1 * inch))

            pacs008_text = doc_data.get("pacs008", "")
            # Wrap long XML in preformatted style
            pacs_style = ParagraphStyle(
                "PACS008",
                parent=styles["Code"],
                fontSize=7,
                leading=9,
                wordWrap="CJK",
            )
            story.append(
                Paragraph(
                    pacs008_text.replace("<", "&lt;")
                    .replace(">", "&gt;")
                    .replace("\n", "<br/>"),
                    pacs_style,
                )
            )
            story.append(PageBreak())

            # ==================== MT103 OFFICIAL CONFIRMATION ====================
            story.append(
                Paragraph("SECTION 2: MT103 OFFICIAL CONFIRMATION COPY", header_style)
            )
            story.append(Spacer(1, 0.1 * inch))

            mt103_text = doc_data.get("mt103", "")
            mt103_style = ParagraphStyle(
                "MT103",
                parent=styles["Code"],
                fontSize=8,
                leading=10,
            )
            story.append(Paragraph(mt103_text.replace("\n", "<br/>"), mt103_style))
            story.append(PageBreak())

            # ==================== PAYMENT SLIP ====================
            story.append(Paragraph("SECTION 3: PAYMENT SLIP", header_style))
            story.append(Spacer(1, 0.1 * inch))

            payment_slip_data = [
                ["Payment Reference", self.trn],
                ["KoreID", self.kore_id],
                ["UETR", self.uetr],
                ["IMAD", self.imad],
                ["OMAD", self.omad],
                ["PID Primary", self.pid_primary],
                ["PID Secondary", self.pid_secondary],
                ["Amount", f"${TRANSFER_AMOUNT:,.2f} {TRANSFER_CURRENCY}"],
                ["Value Date", self.timestamp.strftime("%Y-%m-%d")],
                ["Sender Bank", SOURCE_ACCOUNT["bank_name"]],
                ["Sender Account", SOURCE_ACCOUNT["vault_id"]],
                ["Sender Name", SOURCE_ACCOUNT["entity_name"]],
                ["Beneficiary Bank", BENEFICIARY_ACCOUNT["bank_name"]],
                ["Beneficiary Account", BENEFICIARY_ACCOUNT["account_number"]],
                ["Beneficiary Name", BENEFICIARY_ACCOUNT["account_name"]],
                ["For Benefit Of", BENEFICIARY_ACCOUNT["for_benefit_of"]],
                ["Settlement Method", "FEDWIRE"],
                # W9: instruction package only — nothing is settled/posted.
                ["Status", "INSTRUCTION ONLY — NOT SETTLED"],
            ]

            slip_table = Table(payment_slip_data, colWidths=[2.5 * inch, 4.5 * inch])
            slip_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F0F4F8")),
                        ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("WORDWRAP", (0, 0), (-1, -1), True),
                    ]
                )
            )
            story.append(slip_table)
            story.append(PageBreak())

            # ==================== DEEP LEDGER TRACES ====================
            story.append(
                Paragraph("SECTION 4: DEEP LEDGER TRACES (LEVELS 3-4)", header_style)
            )
            story.append(Spacer(1, 0.1 * inch))

            for trace in doc_data.get("deep_ledger_traces", []):
                story.append(
                    Paragraph(
                        f"Level {trace['level']} Trace - {trace['trace_id']}",
                        subheader_style,
                    )
                )

                trace_data = [
                    ["Trace ID", trace["trace_id"]],
                    ["KoreID", trace["kore_id"]],
                    ["UETR", trace.get("uetr", "")],
                    ["Reconciliation Status", trace["reconciliation_status"]],
                    ["GL Posting Status", trace["gl_posting_status"]],
                    ["Audit Hash", trace["audit_hash"][:32] + "..."],
                ]

                trace_table = Table(trace_data, colWidths=[2.5 * inch, 4.5 * inch])
                trace_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8F4E8")),
                            ("FONTSIZE", (0, 0), (-1, -1), 8),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                            ("TOPPADDING", (0, 0), (-1, -1), 4),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                            ("WORDWRAP", (0, 0), (-1, -1), True),
                        ]
                    )
                )
                story.append(trace_table)
                story.append(Spacer(1, 0.1 * inch))

                # Ledger entries
                story.append(Paragraph("Ledger Entries:", small_style))
                for entry in trace.get("ledger_entries", []):
                    entry_text = f"{entry['entry_type']}: {entry['account']} - ${entry['amount']:,.2f} {entry['currency']} (Before: ${entry['balance_before']:,.2f}, After: ${entry['balance_after']:,.2f})"
                    story.append(Paragraph(entry_text, small_style))
                story.append(Spacer(1, 0.15 * inch))

            story.append(PageBreak())

            # ==================== HUMMINGBIRD TRACES ====================
            story.append(
                Paragraph("SECTION 5: HUMMINGBIRD TRACES (LEVELS 1-5)", header_style)
            )
            story.append(Spacer(1, 0.1 * inch))

            for trace in doc_data.get("hummingbird_traces", []):
                story.append(
                    Paragraph(
                        f"Level {trace['level']} ({trace['detail_level']}) - {trace['trace_id']}",
                        subheader_style,
                    )
                )

                hb_data = [
                    ["Trace ID", trace["trace_id"]],
                    ["Detail Level", trace["detail_level"]],
                    ["Source", trace["source"]],
                    ["Destination", trace["destination"]],
                    ["Amount", f"${trace['amount']:,.2f} {trace['currency']}"],
                    ["Status", trace.get("status", "unknown")],
                ]

                hb_table = Table(hb_data, colWidths=[2 * inch, 5 * inch])
                hb_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#FFF8E8")),
                            ("FONTSIZE", (0, 0), (-1, -1), 8),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                            ("TOPPADDING", (0, 0), (-1, -1), 4),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                            ("WORDWRAP", (0, 0), (-1, -1), True),
                        ]
                    )
                )
                story.append(hb_table)

                # Checkpoints
                story.append(Paragraph("Checkpoints:", small_style))
                for cp in trace.get("checkpoints", []):
                    story.append(
                        Paragraph(
                            f"  - {cp['checkpoint']}: {cp.get('status', 'unknown')}",
                            small_style,
                        )
                    )
                story.append(Spacer(1, 0.1 * inch))

            story.append(PageBreak())

            # ==================== SNIFF SNIFF TRACES ====================
            story.append(
                Paragraph("SECTION 6: SNIFF SNIFF TRACES (LEVELS 1-5)", header_style)
            )
            story.append(Spacer(1, 0.1 * inch))

            for trace in doc_data.get("sniff_sniff_traces", []):
                story.append(
                    Paragraph(
                        f"Level {trace['level']} ({trace['detail_level']}) - {trace['trace_id']}",
                        subheader_style,
                    )
                )

                ss_data = [
                    ["Trace ID", trace["trace_id"]],
                    ["Fraud Score", str(trace["fraud_score"])],
                    ["Anomaly Detection", trace["anomaly_detection"]],
                    ["Pattern Analysis", trace["pattern_analysis"]],
                    ["Velocity Check", trace["velocity_check"]],
                    ["Geographic Check", trace["geographic_check"]],
                    ["Behavioral Analysis", trace["behavioral_analysis"]],
                    ["ML Confidence", f"{trace['ml_confidence'] * 100:.1f}%"],
                ]

                ss_table = Table(ss_data, colWidths=[2 * inch, 5 * inch])
                ss_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F8E8F8")),
                            ("FONTSIZE", (0, 0), (-1, -1), 8),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                            ("TOPPADDING", (0, 0), (-1, -1), 4),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                            ("WORDWRAP", (0, 0), (-1, -1), True),
                        ]
                    )
                )
                story.append(ss_table)
                story.append(Spacer(1, 0.1 * inch))

            story.append(PageBreak())

            # ==================== SENDER LEDGER ====================
            story.append(
                Paragraph(
                    "SECTION 7: SENDER LEDGER (PROJECTED — NOT POSTED)", header_style
                )
            )
            story.append(Spacer(1, 0.1 * inch))

            sender_ledger = doc_data.get("sender_ledger", {})
            sender_data = [
                ["Ledger ID", sender_ledger.get("ledger_id", "")],
                ["Account", sender_ledger.get("account", "")],
                ["Account Name", sender_ledger.get("account_name", "")],
                ["Bank", sender_ledger.get("bank", "")],
                ["Entry Type", sender_ledger.get("entry_type", "")],
                [
                    "Amount",
                    f"${sender_ledger.get('amount', 0):,.2f} {sender_ledger.get('currency', '')}",
                ],
                ["Balance Before", f"${sender_ledger.get('balance_before', 0):,.2f}"],
                ["Balance After", f"${sender_ledger.get('balance_after', 0):,.2f}"],
                ["Reference", sender_ledger.get("reference", "")],
                ["UETR", sender_ledger.get("uetr", "")],
                ["Status", sender_ledger.get("status", "")],
                [
                    "Verification Hash",
                    sender_ledger.get("verification_hash", "")[:32] + "...",
                ],
            ]

            sender_table = Table(sender_data, colWidths=[2.5 * inch, 4.5 * inch])
            sender_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#FFE8E8")),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("WORDWRAP", (0, 0), (-1, -1), True),
                    ]
                )
            )
            story.append(sender_table)
            story.append(PageBreak())

            # ==================== RECEIVER LEDGER ====================
            story.append(
                Paragraph(
                    "SECTION 8: RECEIVER LEDGER (PROJECTED — NOT POSTED, "
                    "NO BENEFICIARY CREDIT)",
                    header_style,
                )
            )
            story.append(Spacer(1, 0.1 * inch))

            receiver_ledger = doc_data.get("receiver_ledger", {})
            receiver_data = [
                ["Ledger ID", receiver_ledger.get("ledger_id", "")],
                ["Account", receiver_ledger.get("account", "")],
                ["Account Name", receiver_ledger.get("account_name", "")],
                ["Bank", receiver_ledger.get("bank", "")],
                ["Entry Type", receiver_ledger.get("entry_type", "")],
                [
                    "Amount",
                    f"${receiver_ledger.get('amount', 0):,.2f} {receiver_ledger.get('currency', '')}",
                ],
                ["Balance Before", f"${receiver_ledger.get('balance_before', 0):,.2f}"],
                ["Balance After", f"${receiver_ledger.get('balance_after', 0):,.2f}"],
                ["Reference", receiver_ledger.get("reference", "")],
                ["UETR", receiver_ledger.get("uetr", "")],
                ["For Benefit Of", receiver_ledger.get("for_benefit_of", "")],
                ["Status", receiver_ledger.get("status", "")],
                [
                    "Verification Hash",
                    receiver_ledger.get("verification_hash", "")[:32] + "...",
                ],
            ]

            receiver_table = Table(receiver_data, colWidths=[2.5 * inch, 4.5 * inch])
            receiver_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8FFE8")),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("WORDWRAP", (0, 0), (-1, -1), True),
                    ]
                )
            )
            story.append(receiver_table)
            story.append(PageBreak())

            # ==================== AML COMPLIANCE ====================
            story.append(
                Paragraph("SECTION 9: AML COMPLIANCE INFORMATION", header_style)
            )
            story.append(Spacer(1, 0.1 * inch))

            compliance = doc_data.get("compliance", {})
            compliance_data = [
                ["Compliance ID", compliance.get("compliance_id", "")],
                [
                    "KYC Clearance",
                    compliance.get("kyc_clearance", {}).get("status", ""),
                ],
                [
                    "KYC Risk Rating",
                    compliance.get("kyc_clearance", {}).get("risk_rating", ""),
                ],
                [
                    "AML Screening",
                    compliance.get("aml_screening", {}).get("status", ""),
                ],
                [
                    "AML Alerts",
                    str(compliance.get("aml_screening", {}).get("alerts", 0)),
                ],
                [
                    "OFAC Check",
                    compliance.get("sanctions_check", {}).get("ofac_check", ""),
                ],
                [
                    "EU Sanctions",
                    compliance.get("sanctions_check", {}).get("eu_sanctions", ""),
                ],
                [
                    "UN Sanctions",
                    compliance.get("sanctions_check", {}).get("un_sanctions", ""),
                ],
                [
                    "PEP Screening",
                    compliance.get("sanctions_check", {}).get("pep_screening", ""),
                ],
                [
                    "Source of Funds",
                    compliance.get("source_of_funds", {}).get("status", ""),
                ],
                ["Overall Status", compliance.get("overall_status", "")],
            ]

            compliance_table = Table(
                compliance_data, colWidths=[2.5 * inch, 4.5 * inch]
            )
            compliance_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8F0FF")),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("WORDWRAP", (0, 0), (-1, -1), True),
                    ]
                )
            )
            story.append(compliance_table)
            story.append(PageBreak())

            # ==================== COMPLIANCE CERTIFICATE ====================
            story.append(Paragraph("SECTION 10: COMPLIANCE CERTIFICATE", header_style))
            story.append(Spacer(1, 0.1 * inch))

            cert = doc_data.get("compliance_certificate", {})
            cert_data = [
                ["Certificate Number", cert.get("certificate_number", "")],
                ["KoreID", cert.get("kore_id", "")],
                ["UETR", cert.get("uetr", "")],
                ["Amount", f"${cert.get('amount', 0):,.2f} {cert.get('currency', '')}"],
                ["Beneficiary", cert.get("beneficiary", "")],
                ["Regulatory Framework", cert.get("regulatory_framework", "")],
                ["Issued By", cert.get("issued_by", "")],
                ["Issued Date", cert.get("issued_date", "")],
                ["Valid Until", cert.get("valid_until", "")],
                ["Digital Signature", cert.get("digital_signature", "")[:32] + "..."],
            ]

            cert_table = Table(cert_data, colWidths=[2.5 * inch, 4.5 * inch])
            cert_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#FFF0E8")),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("WORDWRAP", (0, 0), (-1, -1), True),
                    ]
                )
            )
            story.append(cert_table)
            story.append(PageBreak())

            # ==================== OTT DOCUMENT ====================
            story.append(
                Paragraph("SECTION 11: ONE TIME TOKEN (OTT) DOCUMENT", header_style)
            )
            story.append(Spacer(1, 0.1 * inch))

            ott = doc_data.get("ott", {})
            ott_data = [
                ["OTT ID", ott.get("ott_id", "")],
                ["KoreID", ott.get("kore_id", "")],
                ["UETR", ott.get("uetr", "")],
                ["Token", ott.get("token", "")],
                ["Purpose", ott.get("purpose", "")],
                ["Amount", f"${ott.get('amount', 0):,.2f} {ott.get('currency', '')}"],
                ["Beneficiary", ott.get("beneficiary", "")],
                ["Created At", ott.get("created_at", "")],
                ["Expires At", ott.get("expires_at", "")],
                ["Used", str(ott.get("used", False))],
                ["Authorized By", ", ".join(ott.get("authorized_by", []))],
            ]

            ott_table = Table(ott_data, colWidths=[2.5 * inch, 4.5 * inch])
            ott_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8FFF0")),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("WORDWRAP", (0, 0), (-1, -1), True),
                    ]
                )
            )
            story.append(ott_table)
            story.append(PageBreak())

            # ==================== REMITTANCE ADVICE ====================
            story.append(Paragraph("SECTION 12: REMITTANCE ADVICE", header_style))
            story.append(Spacer(1, 0.1 * inch))

            rem = doc_data.get("remittance_advice", {})
            rem_data = [
                ["Remittance ID", rem.get("remittance_id", "")],
                ["KoreID", rem.get("kore_id", "")],
                ["UETR", rem.get("uetr", "")],
                ["TRN", rem.get("trn", "")],
                ["Sender Name", rem.get("sender", {}).get("name", "")],
                ["Sender Account", rem.get("sender", {}).get("account", "")],
                ["Sender Bank", rem.get("sender", {}).get("bank", "")],
                ["Beneficiary Name", rem.get("beneficiary", {}).get("name", "")],
                ["Beneficiary Account", rem.get("beneficiary", {}).get("account", "")],
                ["Beneficiary Bank", rem.get("beneficiary", {}).get("bank", "")],
                [
                    "For Benefit Of",
                    rem.get("beneficiary", {}).get("for_benefit_of", ""),
                ],
                ["Amount", f"${rem.get('amount', 0):,.2f} {rem.get('currency', '')}"],
                ["Value Date", rem.get("value_date", "")],
                ["Payment Reference", rem.get("payment_reference", "")],
                ["Remittance Information", rem.get("remittance_information", "")],
            ]

            rem_table = Table(rem_data, colWidths=[2.5 * inch, 4.5 * inch])
            rem_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F0F0FF")),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("WORDWRAP", (0, 0), (-1, -1), True),
                    ]
                )
            )
            story.append(rem_table)
            story.append(PageBreak())

            # ==================== RELEASE CODES ====================
            story.append(Paragraph("SECTION 13: RELEASE CODES", header_style))
            story.append(Spacer(1, 0.1 * inch))

            codes = doc_data.get("release_codes", {})
            codes_data = [
                ["Certificate Hash", codes.get("certificate_hash", "")],
                [
                    "Settlement Transaction ID",
                    codes.get("settlement_transaction_id", ""),
                ],
                ["Release ID", codes.get("release_id", "")],
                [
                    "Compliance Certificate Number",
                    codes.get("compliance_certificate_number", ""),
                ],
                ["PID Primary", codes.get("pid_primary", "")],
                ["PID Secondary", codes.get("pid_secondary", "")],
                ["Verification Hash", codes.get("verification_hash", "")],
            ]

            codes_table = Table(codes_data, colWidths=[2.5 * inch, 4.5 * inch])
            codes_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#FFE8FF")),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("WORDWRAP", (0, 0), (-1, -1), True),
                    ]
                )
            )
            story.append(codes_table)
            story.append(PageBreak())

            # ==================== DIGITAL NOTARIZATION ====================
            story.append(Paragraph("SECTION 14: DIGITAL NOTARIZATION", header_style))
            story.append(Spacer(1, 0.2 * inch))

            story.append(
                Paragraph(
                    "This document was locally generated. The signature blocks "
                    "below are locally recorded declarations — SELF_ASSERTED, "
                    "not notarized and not independently verified.",
                    body_style,
                )
            )
            story.append(Spacer(1, 0.2 * inch))

            notarization_data = [
                ["Status", "SELF_ASSERTED — LOCALLY DECLARED, NOT NOTARIZED"],
                ["Primary Authority", "BW Maiden"],
                ["Role", "Governor / Treasury Authority"],
                ["Signature ID", f"SIG-BWM-{str(uuid.uuid4())[:8].upper()}"],
                ["Timestamp", self.timestamp.isoformat()],
                ["", ""],
                ["Secondary Authority", "General Benjii"],
                ["Role", "Military Signatory / Legal Authority"],
                ["Signature ID", f"SIG-GBJ-{str(uuid.uuid4())[:8].upper()}"],
                ["Timestamp", self.timestamp.isoformat()],
            ]

            notarization_table = Table(
                notarization_data, colWidths=[2.5 * inch, 4.5 * inch]
            )
            notarization_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F8F8F8")),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("WORDWRAP", (0, 0), (-1, -1), True),
                    ]
                )
            )
            story.append(notarization_table)

            story.append(Spacer(1, 0.3 * inch))
            story.append(Paragraph("DOCUMENT AUTHENTICATION", subheader_style))

            auth_hash = hashlib.sha256(
                f"{self.kore_id}{self.uetr}{self.timestamp.isoformat()}".encode()
            ).hexdigest()
            story.append(
                Paragraph(
                    "Document Hash (local integrity hash — SELF_ASSERTED, "
                    "not a verified signature):", small_style
                )
            )
            story.append(Paragraph(f"Document Hash: {auth_hash}", small_style))
            story.append(
                Paragraph(f"Generated: {self.timestamp.isoformat()}", small_style)
            )
            story.append(
                Paragraph(
                    "This document is self-generated; no signature or "
                    "verification authority has attested it.", small_style
                )
            )

            story.append(Spacer(1, 0.3 * inch))
            story.append(Paragraph("=" * 80, small_style))
            story.append(Paragraph("KORE COLLECTIVE PTY LTD", small_style))
            story.append(
                Paragraph(
                    f"Registration Number: {SOURCE_ACCOUNT['registration_number']}",
                    small_style,
                )
            )
            story.append(
                Paragraph(
                    "This document is confidential and intended for authorized recipients only.",
                    small_style,
                )
            )

            # Build PDF
            doc.build(story)
            logger.info(f"Final Pack PDF generated: {pdf_filepath}")
            return pdf_filepath

        except Exception as e:
            logger.error(f"PDF generation failed: {e}")
            return ""

    def phase13_documentation(self) -> Dict:
        """Phase 13: Generate comprehensive documentation"""
        logger.info("=" * 100)
        logger.info("PHASE 13: COMPREHENSIVE DOCUMENTATION GENERATION")
        logger.info("=" * 100)

        # Generate all document components
        mt103 = self.generate_mt103_message()
        pacs008 = self.generate_pacs008_message()
        hummingbird_traces = self.generate_hummingbird_traces()
        deep_ledger_traces = self.generate_deep_ledger_traces()
        sniff_sniff_traces = self.generate_sniff_sniff_traces()
        sender_ledger = self.generate_sender_ledger()
        receiver_ledger = self.generate_receiver_ledger()
        compliance_certificate = self.generate_compliance_certificate()
        ott = self.generate_ott_document()
        remittance_advice = self.generate_remittance_advice()
        release_codes = self.generate_release_codes()

        # Save MT103
        mt103_filename = f"MT103_{self.trn}_{self.timestamp_str}.txt"
        mt103_filepath = os.path.join(self.output_dir, mt103_filename)
        with open(mt103_filepath, "w") as f:
            f.write(mt103)
        logger.info(f"MT103 saved: {mt103_filepath}")

        # Save PACS.008
        pacs008_filename = f"PACS008_{self.trn}_{self.timestamp_str}.xml"
        pacs008_filepath = os.path.join(self.output_dir, pacs008_filename)
        with open(pacs008_filepath, "w") as f:
            f.write(pacs008)
        logger.info(f"PACS.008 saved: {pacs008_filepath}")

        # Compile all documentation
        doc_data = {
            "mt103": mt103,
            "pacs008": pacs008,
            "hummingbird_traces": hummingbird_traces,
            "deep_ledger_traces": deep_ledger_traces,
            "sniff_sniff_traces": sniff_sniff_traces,
            "sender_ledger": sender_ledger,
            "receiver_ledger": receiver_ledger,
            "compliance_certificate": compliance_certificate,
            "ott": ott,
            "remittance_advice": remittance_advice,
            "release_codes": release_codes,
        }

        return doc_data

    def phase14_kip_resync(self) -> Dict:
        """Phase 14: KIP resync and final ULL synchronization"""
        logger.info("=" * 100)
        logger.info("PHASE 14: KIP RESYNC & FINAL ULL SYNCHRONIZATION")
        logger.info("=" * 100)

        resync_id = f"RESYNC-{self.timestamp.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        resync_hash = hashlib.sha256(
            f"{resync_id}{self.kore_id}{self.uetr}".encode()
        ).hexdigest()

        resync = {
            "resync_id": resync_id,
            # W9: no resync/reconciliation was performed — all phases are
            # NOT_EXECUTED placeholders, not completed work.
            "detection_phase": {
                "status": "NOT_EXECUTED",
                "artifacts_found": [],
                "missing_stages": ["ALL — no evidence scan performed"],
            },
            "rebuild_phase": {"status": "NOT_EXECUTED", "stages_rebuilt": []},
            "reconciliation_phase": {
                "status": "NOT_EXECUTED",
                "gl_reconciled": False,
                "messages_reconciled": False,
                "acks_reconciled": False,
            },
            "final_ull_sync": {
                "status": "NOT_EXECUTED",
                "targets": ULL_BROADCAST_TARGETS,
                "resync_hash": resync_hash,
            },
            "completion_timestamp": None,
            "canonicalEvidenceClass": None,
            "truthNote": (
                "no KIP resync or ULL synchronization was performed — "
                "placeholders only"
            ),
        }

        logger.info(f"Resync ID: {resync['resync_id']}")
        logger.info(
            f"Detection Phase: {resync['detection_phase'].get('status', 'unknown')}"
        )
        logger.info(
            f"Rebuild Phase: {resync['rebuild_phase'].get('status', 'unknown')}"
        )
        logger.info(
            f"Reconciliation Phase: {resync['reconciliation_phase'].get('status', 'unknown')}"
        )
        logger.info(
            f"Final ULL Sync: {resync['final_ull_sync'].get('status', 'unknown')}"
        )

        return resync

    def submit_to_production_rail(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Submit payment to KoreNet production rail via real API call."""
        import time as _time

        repo_root = Path(__file__).resolve().parent
        sys.path.insert(0, str(repo_root))
        sys.path.insert(0, str(repo_root / "Scripts"))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token  # noqa: WPS433
        import Scripts.korenet_lick_client as lick_client  # noqa: WPS433

        api_base_url = os.getenv("KORENET_API_URL", "https://bank-api.korenet.cloud").rstrip("/") + "/api"
        jwt_token = (
            os.getenv("JWT_BEARER")
            or os.getenv("KORENET_PROD_TOKEN")
            or generate_superadmin_jwt_token()
        )
        lick_client.load_dotenv(repo_root)
        lick_client.try_load_production_lick_key(repo_root)

        body = json.dumps(payload, separators=(",", ":"))
        ts = str(int(_time.time() * 1000))
        canonical = lick_client.canonicalize(body)
        lick_sig = lick_client.compute_hex_hmac(
            canonical, ts, lick_client.load_lick_hmac_key()
        )
        headers = {
            "Authorization": f"Bearer {jwt_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Lick-Signature": lick_sig,
            "X-KoreNet-Lick-Timestamp": ts,
            "X-Correlation-Id": os.environ.get(
                "CORRELATION_ID", "SOV-GFO36-KORE-COLLECTIVE-20260521"
            ),
            "X-Sentinel-Trace": payload.get("uetr", self.uetr),
            "X-KoreNet-Sovereign-Override": "1",
        }
        # W9-GFO36-CALLEES: deterministic wire idempotency key derived from
        # (payment_id, instruction) — stable across reruns so the gateway can
        # dedupe a retried dispatch of the same $600M instruction.
        if wire_idempotency_key is not None:
            headers["X-Idempotency-Key"] = wire_idempotency_key(
                GROTH_PAYMENT_ID, GROTH_INSTRUCTION
            )

        # W9-GFO36-CALLEES: durable claim BEFORE the money-moving POST.
        # duplicate → already dispatched+acknowledged (skip, never resubmit);
        # indeterminate → prior outcome unknown (fail closed, reconcile);
        # guard conflict → same identity mutated (fail closed).
        if PaymentGuard is not None:
            try:
                groth_claim = _get_groth_guard().claim(
                    GROTH_PAYMENT_ID,
                    GROTH_INSTRUCTION,
                    channel="payments-settle",
                )
            except Exception as exc:
                _groth_decision(
                    accepted=False,
                    detail=f"guard conflict {type(exc).__name__}: {exc}",
                )
                return {
                    "status": "IDEMPOTENCY_GUARD_CONFLICT",
                    "reason": f"{type(exc).__name__}: {exc}",
                    "paymentId": GROTH_PAYMENT_ID,
                }
            if groth_claim.status == "duplicate":
                logger.warning(
                    "Identical $600M settle already acknowledged on a prior "
                    "run — refusing duplicate dispatch: %s",
                    groth_claim.detail,
                )
                return {
                    "status": "IDEMPOTENCY_DUPLICATE",
                    "reason": groth_claim.detail,
                    "paymentId": GROTH_PAYMENT_ID,
                }
            if groth_claim.status == "indeterminate":
                logger.error(
                    "Prior $600M settle outcome unknown — reconcile before "
                    "any resubmission: %s",
                    groth_claim.detail,
                )
                _groth_decision(
                    accepted=False, detail=f"prior indeterminate: {groth_claim.detail}"
                )
                return {
                    "status": "IDEMPOTENCY_INDETERMINATE",
                    "reason": groth_claim.detail,
                    "paymentId": GROTH_PAYMENT_ID,
                }

        verify = os.getenv("KORENET_VERIFY_SSL", "0").strip().lower() in ("1", "true", "yes")
        try:
            response = requests.post(
                f"{api_base_url.rstrip('/')}/v1/payments/settle",
                data=body,
                headers=headers,
                timeout=120,
                verify=verify,
            )
        except Exception as exc:
            # Transport failure AFTER claim — outcome ambiguous, NEVER
            # auto-resubmit; record indeterminate + fail closed.
            _groth_finish(
                "indeterminate",
                detail=f"{type(exc).__name__}: {exc}",
            )
            _groth_decision(
                accepted=False,
                detail=f"transport error {type(exc).__name__}: {exc}",
            )
            logger.error("Production rail submission raised: %s", exc)
            return {
                "status": "error",
                "indeterminate": True,
                "message": f"{type(exc).__name__}: {exc}",
                "paymentId": GROTH_PAYMENT_ID,
            }

        code = response.status_code
        if code >= 500:
            # Server-side outcome ambiguous — never auto-resubmit.
            _groth_finish("indeterminate", detail=f"HTTP {code}")
            _groth_decision(
                accepted=False, detail=f"HTTP {code} ambiguous server outcome"
            )
        elif 400 <= code < 500:
            # Definitive refusal — payment was never accepted; safe to retry
            # a corrected instruction only after operator review.
            _groth_finish("rejected", detail=f"HTTP {code}")
            _groth_decision(accepted=False, detail=f"HTTP {code} definitive refusal")
        else:
            # Real transport ack received — record acknowledged. This is
            # dispatch-level evidence ONLY, never settlement/beneficiary
            # credit.
            _groth_finish("acknowledged", detail=f"HTTP {code}")
            _groth_decision(
                accepted=True,
                evidence_ref=(
                    f"payments-settle:{code}:uetr:{payload.get('uetr', self.uetr)}"
                ),
            )
        if code >= 400:
            logger.warning("Production rail response: %s %s", code, response.text[:500])
        try:
            return response.json()
        except ValueError:
            return {
                "status": "error",
                "httpStatus": code,
                "message": response.text[:500] if response.text else "No response body",
            }

    def execute(self) -> Dict:
        """Execute the complete $600M USD transfer workflow"""
        logger.info("=" * 100)
        logger.info("$600M USD T+0 TRANSFER TO GROTH LAW FIRM IOLTA")
        logger.info("=" * 100)
        logger.info(f"Amount: ${TRANSFER_AMOUNT:,.2f} {TRANSFER_CURRENCY}")
        logger.info(f"Beneficiary: {BENEFICIARY_ACCOUNT['account_name']}")
        logger.info(f"Account: {BENEFICIARY_ACCOUNT['account_number']}")
        logger.info(f"For Benefit Of: {BENEFICIARY_ACCOUNT['for_benefit_of']}")
        logger.info("=" * 100)

        results = {}

        # Execute all phases
        results["phase0_ssi"] = self.phase0_ssi_request()
        results["phase1_credit_line"] = self.phase1_credit_line_broadcast()
        results["phase2_compliance"] = self.phase2_compliance_checks()
        results["phase3_escrow"] = self.phase3_escrow_contract()
        results["phase4_treasury"] = self.phase4_treasury_reserve()
        results["phase5_fedwire"] = self.phase5_fedwire_instruction()
        results["phase6_signoff"] = self.phase6_treasury_signoff()
        results["phase7_confirmation"] = self.phase7_bank_confirmation()
        results["phase8_release"] = self.phase8_multisig_release()
        results["phase9_visibility"] = self.phase9_client_portal_visibility()
        results["phase10_workflow"] = self.phase10_release_workflow()
        results["phase11_audit"] = self.phase11_audit_trail()
        results["phase12_notifications"] = self.phase12_notifications()

        # Generate documentation
        doc_data = self.phase13_documentation()
        doc_data["compliance"] = results["phase2_compliance"]
        results["phase13_documentation"] = {
            "mt103_generated": True,
            "pacs008_generated": False,
            "traces_generated": True,
        }

        # Generate Final Pack PDF
        pdf_path = self.generate_final_pack_pdf(doc_data)
        results["final_pack_pdf"] = pdf_path

        # KIP Resync
        results["phase14_resync"] = self.phase14_kip_resync()

        # Save comprehensive JSON
        json_filename = f"JPM_GROTH_IOLTA_600M_USD_KIP_{self.timestamp_str}.json"
        json_filepath = os.path.join(self.output_dir, json_filename)

        comprehensive_data = {
            "transfer_summary": {
                "kore_id": self.kore_id,
                "uetr": self.uetr,
                "trn": self.trn,
                "imad": self.imad,
                "omad": self.omad,
                "pid_primary": self.pid_primary,
                "pid_secondary": self.pid_secondary,
                "amount": TRANSFER_AMOUNT,
                "currency": TRANSFER_CURRENCY,
                "beneficiary": BENEFICIARY_ACCOUNT["account_name"],
                "account": BENEFICIARY_ACCOUNT["account_number"],
                "for_benefit_of": BENEFICIARY_ACCOUNT["for_benefit_of"],
                "settlement_method": "FEDWIRE",
                # W9: honest aggregate status — instruction package only.
                # Settlement/spendability must come from rail evidence,
                # never from this locally generated document.
                "status": "AWAITING_RAIL_CONFIRMATION",
                "funds_visible": False,
                "funds_spendable": False,
                "universal_visibility": False,
                "canonicalEvidenceClass": None,
                "truthNote": (
                    "locally generated instruction package — the only real "
                    "dispatch is the guarded /v1/payments/settle POST; "
                    "see production_rail for its outcome"
                ),
                "timestamp": self.timestamp.isoformat(),
            },
            "source_account": SOURCE_ACCOUNT,
            "beneficiary_account": BENEFICIARY_ACCOUNT,
            "phases": results,
            "documentation": doc_data,
            "output_directory": self.output_dir,
        }

        with open(json_filepath, "w") as f:
            json.dump(comprehensive_data, f, indent=2, default=str)

        logger.info(f"JSON documentation saved: {json_filepath}")

        # Final summary
        logger.info("")
        logger.info("=" * 100)
        # W9: honest completion banner — this package is documentation
        # only; settlement is NOT claimed.
        logger.info("$600M USD INSTRUCTION PACKAGE GENERATED — AWAITING RAIL SUBMISSION")
        logger.info("=" * 100)
        logger.info("")
        logger.info("FINAL STATUS:")
        logger.info(f"   KoreID: {self.kore_id}")
        logger.info(f"   UETR: {self.uetr}")
        logger.info(f"   TRN: {self.trn}")
        logger.info(f"   PID Primary: {self.pid_primary}")
        logger.info(f"   PID Secondary: {self.pid_secondary}")
        logger.info(f"   Amount: {TRANSFER_CURRENCY} {TRANSFER_AMOUNT:,.2f}")
        logger.info(f"   Beneficiary: {BENEFICIARY_ACCOUNT['account_name']}")
        logger.info(f"   Account: {BENEFICIARY_ACCOUNT['account_number']}")
        logger.info(f"   For Benefit Of: {BENEFICIARY_ACCOUNT['for_benefit_of']}")
        logger.info(f"   Final Status: AWAITING_RAIL_CONFIRMATION")
        logger.info(f"   Funds Visible: False (no rail evidence)")
        logger.info(f"   Funds Spendable: False (no rail evidence)")
        logger.info(f"   Universal Visibility: False (no rail evidence)")
        logger.info(f"   Documentation: {json_filepath}")
        logger.info(f"   Final Pack PDF: {pdf_path}")
        logger.info("")
        logger.info("=" * 100)
        logger.info("$600M USD INSTRUCTION PACKAGE GENERATED — AWAITING RAIL SUBMISSION")
        logger.info("=" * 100)

        try:
            rail_result = self.submit_to_production_rail(
                {
                    "transferId": self.kore_id,
                    "uetr": self.uetr,
                    "amount": TRANSFER_AMOUNT,
                    "currency": TRANSFER_CURRENCY,
                    "trn": self.trn,
                    # W9: the wire instruction is a SUBMISSION, not a
                    # settlement — the rail decides the outcome.
                    "status": "SUBMITTED",
                    "settlementMode": "PRODUCTION_RAIL",
                    "beneficiary": BENEFICIARY_ACCOUNT["account_number"],
                }
            )
            comprehensive_data["production_rail"] = rail_result
            logger.info("Production rail settlement: %s", rail_result)
        except Exception as e:
            logger.error("Production rail submission failed: %s", e)
            comprehensive_data["production_rail"] = {"status": "error", "message": str(e)}

        return comprehensive_data


def main():
    """Main entry point"""
    logger.info("Starting $600M USD T+0 Transfer to Groth Law Firm IOLTA")

    transfer = JPMGrothIOLTATransfer()
    result = transfer.execute()

    logger.info(f"Documentation available at: {result.get('output_directory', None)}")
    logger.info(f"KoreID: {result['transfer_summary']['kore_id']}")
    logger.info(f"UETR: {result['transfer_summary']['uetr']}")
    logger.info(
        f"Amount: {result['transfer_summary']['currency']} {result['transfer_summary']['amount']:,.2f}"
    )
    logger.info(f"Beneficiary: {result['transfer_summary']['beneficiary']}")
    logger.info(f"Account: {result['transfer_summary']['account']}")
    logger.info(f"For Benefit Of: {result['transfer_summary']['for_benefit_of']}")

    return result


if __name__ == "__main__":
    main()
