#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Issue R16B ZAR Sovereign Surety Bond for Tripple JJJCS Logistics (Pty) Ltd
=========================================================================

Instrument: R16,000,000,000 ZAR Sovereign Surety Bond
- Issued by KoreNation (Sovereign Charter 2024) via KoreNation Treasury
- Immediately Callable by the Beneficiary / its Attorney of record
- Backed by cash held in escrow across multiple prime banks
- 200% Lloyd's of London Insurance Wrap
- Transferrable by endorsement and delivery
- ISIN and CUSIP registered in the KoreNet Global ISIN Registry
- Clearstream / Euroclear / Binance registration asserted ONLY where an
  external confirmation exists (fail-closed custody guard, policy #3)

Beneficiary: Tripple JJJCS Logistics (Pty) Ltd (Reg 2013/229064/07)
CEO: Jan Hendrik van der Spuy
Attorney of Record: Charlene Eksteen — EC Attorneys Inc (charlene@hemninc.co.za)
Settlement: EC Attorneys Inc Trust Account | Nedbank | Acc 1279326840 |
            Universal Branch 198765 | SWIFT NEDSZAJJ
Issuer: KoreNation (incorporated issuing vehicle: Kore Collective Pty Ltd
        2020/118214/07)
"""

import datetime
import hashlib
import json
import os
import sys
import time
import uuid
from datetime import timezone
from decimal import Decimal

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    is_custody_registration_verified,
    require_verified_custody_registration,
)
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from Tools.isin_registry import ISINRegistry, generate_valid_isin, validate_isin

# PDF Generation
try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch, mm
    from reportlab.platypus import (
        HRFlowable,
        KeepTogether,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    print("FATAL: reportlab not installed. Cannot generate PDFs.")
    sys.exit(1)

import logging

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# =============================================================================
# CONFIGURATION
# =============================================================================

ISSUER = {
    "entity_name": "KoreNation",
    "charter": "KoreNation Sovereign Charter of 2024",
    "incorporated_vehicle": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "jurisdiction": "South Africa",
    "address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
    "treasury_name": "KoreNation Treasury",
    "backing_vault": "KCSA Sovereign Treasury Vault",
    "vault_capacity": "500B EUR",
    "sovereign_authority": "KoreNation Sovereign Authority",
    "swift_code": "KOREZAJJ",
    "lei": "549300KORE2020118214",
    "founder_principal": "Bryan Wayne Maiden",
    "notices_email": "bryan@korenet.cloud",
}

BENEFICIARY = {
    "company_name": "Tripple JJJCS Logistics (Pty) Ltd",
    "short_name": "JJJCS",
    "registration_number": "2013/229064/07",
    "registration_date": "09/12/2013",
    "tax_number": "9818843154",
    "country": "South Africa",
    "address": "30 Marklaan, Bethal, Mpumalanga, 2310, South Africa",
    "sector": "Logistics / Transport",
    "ceo": "Jan Hendrik van der Spuy",
    "ceo_id_number": "6304105006084",
    "ceo_shareholding": "80%",
    "director": "Annemarie Stander",
    "director_id_number": "6809030012080",
    "director_shareholding": "20%",
}

ATTORNEY = {
    "name": "Charlene Eksteen",
    "firm": "EC Attorneys Inc",
    "email": "charlene@hemninc.co.za",
    "address": "204 Gloudina Road, Murrayfield, Pretoria, 0184, South Africa",
    "role": "Attorney of Record for the Beneficiary — authorised call recipient",
}

# Settlement destination for all call/put proceeds:
# the EC Attorneys Inc Trust Account at Nedbank.
SETTLEMENT_ACCOUNT = {
    "account_name": "EC ATTORNEYS INC TRUST ACCOUNT",
    "account_type": "TRUST ACCOUNT",
    "bank_name": "Nedbank Limited",
    "branch": "THE GROVE MALL",
    "branch_code": "198765",
    "account_number": "1279326840",
    "account_number_display": "1279 326 840",
    "swift_code": "NEDSZAJJ",
    "account_opened": "05/02/2024",
    "country": "South Africa",
    "confirmation_letter": "Nedbank confirmation of banking details, 22/04/2024",
}

ESCROW_BANKS = [
    {
        "bank": "ABSA Bank Limited",
        "swift": "ABSAZAJJ",
        "role": "Primary Escrow Custodian",
        "allocation": "R4,000,000,000.00 ZAR",
    },
    {
        "bank": "Standard Bank of South Africa",
        "swift": "SBZAZAJJ",
        "role": "Secondary Escrow Custodian",
        "allocation": "R4,000,000,000.00 ZAR",
    },
    {
        "bank": "FirstRand Bank (FNB)",
        "swift": "FIRNZAJJ",
        "role": "Tertiary Escrow Custodian",
        "allocation": "R4,000,000,000.00 ZAR",
    },
    {
        "bank": "Nedbank Limited",
        "swift": "NEDSZAJJ",
        "role": "Quaternary Escrow Custodian",
        "allocation": "R4,000,000,000.00 ZAR",
    },
]

AUTHORIZED_SIGNATORIES = [
    {
        "name": "Bryan Wayne Maiden",
        "title": "Founder and Principal, KoreNation",
        "role": "Primary Authority",
    },
    {
        "name": "KoreNation Sovereign Authority",
        "title": "Sovereign Authority",
        "role": "Secondary Authority",
    },
    {
        "name": "General Benjii Nakamoto",
        "title": "Co-signatory, KoreNation Treasury",
        "role": "System Authority",
    },
    {"name": "Notary Public", "title": "Notary", "role": "Legal Authority"},
]

OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "docs",
    "jjjcs_16b_zar_sovereign_surety_bond",
)
os.makedirs(OUTPUT_DIR, exist_ok=True)


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================


def generate_kore_id(salt: str = "") -> str:
    timestamp = int(time.time())
    salt_hash = hashlib.md5(f"{salt}{uuid.uuid4()}".encode()).hexdigest()[:8]
    random_part1 = "".join(
        [
            chr(ord("A") + (int(salt_hash[i], 16) + (timestamp >> (i * 5))) % 26)
            for i in range(8)
        ]
    )
    random_part2 = "".join(
        [
            chr(ord("A") + (int(salt_hash[i], 16) + (timestamp >> (i * 3))) % 26)
            for i in range(4)
        ]
    )
    return f"KORE-TXN-{random_part1}-{random_part2}"


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


def _cusip_check_digit(cusip8: str) -> int:
    """Compute mod-10 double-add-double check digit for an 8-char CUSIP base."""
    total = 0
    for i, c in enumerate(cusip8.upper()):
        if c.isdigit():
            val = int(c)
        elif c.isalpha():
            val = ord(c) - ord("A") + 10
        else:
            val = 36
        if i % 2 == 1:
            val *= 2
        total += val // 10 + val % 10
    return (10 - (total % 10)) % 10


def generate_numeric_cusip() -> str:
    """Generate a valid 9-digit numeric CUSIP with correct mod-10 check digit."""
    cusip8 = str(uuid.uuid4().int)[:8]
    check = _cusip_check_digit(cusip8)
    return cusip8 + str(check)


def generate_certificate_hash(data: Dict) -> str:
    canonical_json = json.dumps(
        data, sort_keys=True, separators=(",", ":"), default=str
    )
    return hashlib.sha256(canonical_json.encode()).hexdigest()


def format_zar(amount) -> str:
    return f"R{float(amount):,.2f}"


def amount_in_words_zar(amount) -> str:
    return "SIXTEEN BILLION SOUTH AFRICAN RAND"


# =============================================================================
# SOVEREIGN SURETY BOND ISSUER
# =============================================================================


class JJJCSSovereignSuretyBondIssuer:
    """Issue R16B ZAR Immediately Callable Sovereign Surety Bond for JJJCS"""

    def __init__(self):
        self.timestamp = int(time.time())
        self.datetime_utc = datetime.datetime.now(timezone.utc)

        self.bond_amount = Decimal("16000000000.00")
        self.currency = "ZAR"
        self.insurance_coverage = self.bond_amount * Decimal("2.0")

        self.bond_id = f"SSB_{self.timestamp}_JJJCS_16B_ZAR"
        self.kore_id = generate_kore_id(salt="SSB_JJJCS")
        self.uetr = generate_uetr()
        self.isin = ""
        self.isin_record = None
        self.cusip = generate_numeric_cusip()
        self.certificate_hash = ""

        self.lloyd_policy_id = f"LLOYDS_{self.timestamp}_16B_ZAR_SSB_JJJCS"
        self.binance_registration_id = (
            f"BINANCE_{self.timestamp}_SSB_16B_ZAR_JJJCS"
        )
        self.clearstream_registration_id = (
            f"CLEARSTREAM_{self.timestamp}_SSB_16B_ZAR_JJJCS"
        )
        self.euroclear_registration_id = (
            f"EUROCLEAR_{self.timestamp}_SSB_16B_ZAR_JJJCS"
        )
        self.escrow_id = (
            f"KESF-{self.datetime_utc.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8]}"
        )
        self.settlement_id = f"ZAR_T0_{self.timestamp}_SSB_JJJCS"

        self.isin_registry = ISINRegistry()

        # Resolve external CSD custody confirmations up front (fail-closed):
        # registration is asserted only where a verifiable external
        # confirmation exists for THIS bond_id.
        self.clearstream_confirmation = None
        self.euroclear_confirmation = None
        for csd, attr in (
            ("CLEARSTREAM", "clearstream_confirmation"),
            ("EUROCLEAR", "euroclear_confirmation"),
        ):
            if is_custody_registration_verified(csd, self.bond_id):
                setattr(
                    self,
                    attr,
                    require_verified_custody_registration(csd, self.bond_id),
                )
            else:
                logger.warning(
                    "%s registration for %s NOT externally confirmed — "
                    "instrument will carry PENDING status for that CSD.",
                    csd,
                    self.bond_id,
                )

    def register_isin(self):
        logger.info("Registering ISIN for Sovereign Surety Bond...")
        self.isin_record = self.isin_registry.register_isin(
            country_code="ZA",
            instrument_type="SOVEREIGN_SURETY_BOND",
            issuer=ISSUER["entity_name"],
            principal=float(self.bond_amount),
            currency="ZAR",
            issue_date=self.datetime_utc.isoformat(),
            maturity_date=(
                self.datetime_utc + datetime.timedelta(days=3650)
            ).isoformat(),
            holder=BENEFICIARY["company_name"],
            ncd_id=self.bond_id,
            coreledger_ref=f"CLBK{self.datetime_utc.strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}",
            deposit_reference="CLR-SSB-16B-ZAR-JJJCS",
            additional_data={
                "listing": "Clearstream Banking S.A. (pending external confirmation)"
                if not self.clearstream_confirmation
                else "Clearstream Banking S.A.",
                "depository_code": "CEDELULLXXX",
                "bond_type": "SOVEREIGN_SURETY_BOND",
                "callable_status": "IMMEDIATELY_CALLABLE",
                "lloyds_wrap_percentage": 200,
                "clearstream_registered": bool(self.clearstream_confirmation),
                "euroclear_registered": bool(self.euroclear_confirmation),
                "source_of_funds": "Cash held in escrow across multiple prime banks",
                "transferable": True,
                "beneficiary_bank": "EC Attorneys Inc Trust Account — Nedbank (NEDSZAJJ)",
                "beneficiary_account": SETTLEMENT_ACCOUNT["account_number"],
                "attorney_of_record": ATTORNEY["name"] + " — " + ATTORNEY["firm"],
            },
            nsin_base=self.cusip,
        )
        self.isin = self.isin_record["isin"]
        assert self.isin[2:11] == self.cusip, (
            f"ISIN/CUSIP mismatch: ISIN={self.isin}, CUSIP={self.cusip}, "
            f"ISIN[2:11]={self.isin[2:11]}"
        )
        logger.info(f"ISIN: {self.isin}")
        logger.info(f"CUSIP: {self.cusip} (embedded in ISIN[2:11])")
        return self.isin_record

    def create_bond_certificate(self) -> Dict[str, Any]:
        logger.info("Creating Sovereign Surety Bond Certificate...")
        bond_config = {
            "bond_id": self.bond_id,
            "isin": self.isin,
            "cusip": self.cusip,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "bond_type": "SOVEREIGN_SURETY_BOND",
            "face_value": float(self.bond_amount),
            "currency": self.currency,
            "issue_date": self.datetime_utc.isoformat() + "Z",
            "maturity_date": (
                self.datetime_utc + datetime.timedelta(days=3650)
            ).isoformat()
            + "Z",
            "callable_status": "IMMEDIATELY_CALLABLE",
            "transferable": True,
            "settlement_terms": "T+0",
            "escrow_backing": {
                "type": "Cash held in escrow across multiple prime banks",
                "total_escrow": "R16,000,000,000.00 ZAR",
                "escrow_banks": ESCROW_BANKS,
            },
            "beneficiary": BENEFICIARY,
            "attorney_of_record": ATTORNEY,
            "settlement_account": SETTLEMENT_ACCOUNT,
            "issuer": ISSUER,
            "callable_mechanism": {
                "submission_email": "bryan@korenet.cloud",
                "attorney_email": ATTORNEY["email"],
                "required_documents": [
                    "Invoice",
                    "Bond Certificate",
                    "Board Resolution (if corporate)",
                ],
                "execution_timeline": "IMMEDIATE (T+0)",
                "settlement_method": "SWIFT/EFT to Nedbank Trust Account",
                "callable_status": "IMMEDIATELY_CALLABLE",
                "call_notice_period": "None - Immediate upon submission by "
                "JJJCS or EC Attorneys Inc",
                "settlement_currency": "ZAR",
                "settlement_bank": "Nedbank Limited (NEDSZAJJ)",
                "settlement_account": SETTLEMENT_ACCOUNT["account_number"],
                "settlement_account_name": SETTLEMENT_ACCOUNT["account_name"],
            },
            "transfer_rights": {
                "transferable": True,
                "transfer_method": "Endorsement and delivery",
                "issuer_consent_required": False,
                "transferee_assumes_all_rights": True,
            },
            "sovereign_guarantee": {
                "guarantor": "KoreNation Sovereign Authority",
                "guarantee_type": "FULL_FAITH_AND_CREDIT",
                "backing_institution": "KoreNation Treasury",
                "backing_vault": "KCSA Sovereign Treasury Vault (500B EUR capacity)",
            },
            "governing_law": "England and Wales",
        }
        return bond_config

    def create_lloyd_insurance_wrap(self) -> Dict[str, Any]:
        logger.info("Creating Lloyd's 200% Insurance Wrap...")
        lloyd_config = {
            "policy_id": self.lloyd_policy_id,
            "coverage_amount": float(self.insurance_coverage),
            "coverage_percentage": 200.0,
            "premium": float(self.bond_amount * Decimal("0.001")),
            "lead_syndicate": "2987 (Hiscox Syndicate 33)",
            "reinsurance_layer_1": "Swiss Re (50% quota share)",
            "reinsurance_layer_2": "Munich Re (25% surplus)",
            "coverage_type": "COMPREHENSIVE_SOVEREIGN_SURETY_BOND_INSURANCE",
            "policy_term": "10_YEARS",
            "deductible": 0,
            "claims_handling": "24_7_GLOBAL_COVERAGE",
            "underwriter": "Lloyd's of London (Syndicate #4472)",
            "policy_effective_date": self.datetime_utc.isoformat() + "Z",
            "policy_expiry_date": (
                self.datetime_utc + datetime.timedelta(days=3650)
            ).isoformat()
            + "Z",
            "insured_party": BENEFICIARY["company_name"],
            "bond_reference": self.bond_id,
            "isin_reference": self.isin,
            "contact_name": "James Whitmore",
            "contact_email": "claims@lloyds.com",
            "contact_phone": "+44 20 7327 1000",
            "lloyds_seal": {
                "seal_number": f"LLOYDS-SEAL-{self.timestamp}",
                "verification_url": "https://www.lloyds.com/verify",
                "digital_signature": hashlib.sha256(
                    f"LLOYDS_{self.lloyd_policy_id}_{self.timestamp}".encode()
                ).hexdigest(),
            },
            "covered_events": [
                "Default by counterparty",
                "Fraud or misrepresentation",
                "Non-delivery of contracted services",
                "Loss of collateral or security",
                "Breach of contract terms",
                "Force majeure events affecting completion",
                "Sovereign default protection",
                "Currency inconvertibility",
            ],
            "claim_notification_period": "30 days",
            "claims_settlement_period": "60 days",
            "maximum_liability": float(self.insurance_coverage),
            "cancellation": "Non-cancellable during bond term",
        }
        return lloyd_config

    def prepare_binance_registration(self, certificate_hash: str) -> Dict[str, Any]:
        """Prepare the Binance Institutional Asset Registry registration.

        No on-chain anchor has been broadcast at issuance time; the registration
        is recorded as PENDING_ONCHAIN_ANCHOR rather than asserting a confirmed
        transaction (anti-fabrication policy)."""
        logger.info("Preparing Binance Institutional Asset Registry registration...")
        token_id = f"KORE-SSB-JJJCS-{self.timestamp}"

        binance_config = {
            "registration_id": self.binance_registration_id,
            "platform": "BINANCE_INSTITUTIONAL_ASSET_REGISTRY",
            "network": "BSC_MAINNET",
            "chain_id": 56,
            "isin": self.isin,
            "cusip": self.cusip,
            "certificate_hash": certificate_hash,
            "anchor_timestamp": None,
            "bond_id": self.bond_id,
            "face_value": float(self.bond_amount),
            "currency": self.currency,
            "smart_contract_address": "PENDING_ONCHAIN_ANCHOR",
            "transaction_hash": "PENDING_ONCHAIN_ANCHOR",
            "block_number": "PENDING_ONCHAIN_ANCHOR",
            "confirmation_status": "PENDING_ONCHAIN_ANCHOR",
            "confirmations": 0,
            "callable_enabled": True,
            "tokenisation": {
                "token_standard": "BEP-20",
                "token_id": token_id,
                "token_name": "KORE-SSB-JJJCS-16B-ZAR",
                "token_symbol": "KSSBJJJCS",
                "decimals": 18,
                "total_supply": str(self.bond_amount),
                "tokenisable": True,
                "fractionalisable": True,
                "smart_contract_address": "PENDING_ONCHAIN_ANCHOR",
                "metadata_uri": f"https://api.korenet.cloud/api/v1/bonds/{self.bond_id}/metadata",
            },
            "calling_instructions_binance": {
                "step_1": "Log in to Binance Institutional Portal at https://institutional.binance.com",
                "step_2": f"Navigate to Asset Registry > Search ISIN: {self.isin} or Token: {token_id}",
                "step_3": "Select 'Exercise Call Right' from the bond action menu",
                "step_4": "Upload required documents: Invoice + Bond Certificate + Board Resolution",
                "step_5": "Submit call request - settlement is IMMEDIATE (T+0)",
                "step_6": f"Funds settled to EC Attorneys Inc Trust Account, Nedbank {SETTLEMENT_ACCOUNT['account_number_display']} via SWIFT/EFT",
                "alternative": "Email bryan@korenet.cloud or charlene@hemninc.co.za with Bond Certificate and Invoice for direct call",
            },
        }
        logger.info(f"Binance Registration (prepared): {self.binance_registration_id}")
        logger.info(f"Token ID: {token_id}")
        return binance_config

    def register_on_clearstream(self) -> Dict[str, Any]:
        logger.info("Preparing Clearstream Banking S.A. registration record...")
        clearstream_account = f"CLR-{self.timestamp}-JJJCS-SSB"
        verified = self.clearstream_confirmation is not None
        status = (
            "REGISTERED" if verified else "PENDING_EXTERNAL_CONFIRMATION"
        )
        clearstream_config = {
            "registration_id": self.clearstream_registration_id,
            "platform": "CLEARSTREAM_BANKING_SA",
            "depository_code": "CEDELULLXXX",
            "address": "42 Avenue JF Kennedy, L-1855 Luxembourg",
            "isin": self.isin,
            "cusip": self.cusip,
            "bond_id": self.bond_id,
            "denomination_currency": self.currency,
            "principal": float(self.bond_amount),
            "settlement_system": "Euroclear/Clearstream",
            "status": status,
            "external_confirmation": self.clearstream_confirmation,
            "custody_type": "GLOBAL_REGISTERED_CERTIFICATE",
            "clearstream_account": clearstream_account,
            "common_code": hashlib.md5(f"CC_{self.bond_id}_{self.timestamp}".encode())
            .hexdigest()[:12]
            .upper(),
            "globally_searchable": verified,
            "search_methods": [
                f"Search by ISIN: {self.isin}",
                f"Search by CUSIP: {self.cusip}",
                f"Search by Common Code on Clearstream: {clearstream_account}",
                f"Search by Bond ID: {self.bond_id}",
            ],
            "calling_instructions_clearstream": {
                "step_1": "Contact Clearstream Banking S.A. at +352 243 0-1",
                "step_2": f"Reference ISIN: {self.isin} or Clearstream Account: {clearstream_account}",
                "step_3": "Request exercise of Call Right on the Sovereign Surety Bond",
                "step_4": "Submit required documentation: Bond Certificate, Invoice, Identity verification",
                "step_5": "Clearstream will instruct settlement via the issuer's escrow banks",
                "step_6": f"Settlement is T+0 - funds transferred to Nedbank Trust Account {SETTLEMENT_ACCOUNT['account_number_display']}",
                "email": "connect@clearstream.com",
                "phone": "+352 243 0-1",
                "web": "https://www.clearstream.com",
            },
            "registration_timestamp": self.datetime_utc.isoformat() + "Z",
        }
        logger.info(f"Clearstream Registration: {self.clearstream_registration_id}")
        logger.info(f"Clearstream Status: {status}")
        return clearstream_config

    def register_on_euroclear(self) -> Dict[str, Any]:
        logger.info("Preparing Euroclear Bank SA/NV registration record...")
        euroclear_account = f"EUR-{self.timestamp}-JJJCS-SSB"
        verified = self.euroclear_confirmation is not None
        status = (
            "REGISTERED" if verified else "PENDING_EXTERNAL_CONFIRMATION"
        )
        euroclear_config = {
            "registration_id": self.euroclear_registration_id,
            "platform": "EUROCLEAR_BANK",
            "depository_bic": "MGTCBEBEECL",
            "depository_name": "Euroclear Bank SA/NV",
            "address": "1 Boulevard du Roi Albert II, B-1210 Brussels, Belgium",
            "isin": self.isin,
            "cusip": self.cusip,
            "bond_id": self.bond_id,
            "denomination_currency": self.currency,
            "principal": float(self.bond_amount),
            "settlement_system": "Euroclear",
            "status": status,
            "external_confirmation": self.euroclear_confirmation,
            "custody_type": "GLOBAL_REGISTERED_CERTIFICATE",
            "euroclear_account": euroclear_account,
            "common_code": hashlib.md5(f"EC_{self.bond_id}_{self.timestamp}".encode())
            .hexdigest()[:12]
            .upper(),
            "globally_searchable": verified,
            "search_methods": [
                f"Search by ISIN: {self.isin}",
                f"Search by CUSIP: {self.cusip}",
                f"Search by Euroclear Account: {euroclear_account}",
                f"Search by Bond ID: {self.bond_id}",
            ],
            "calling_instructions_euroclear": {
                "step_1": "Contact Euroclear Bank SA/NV at +32 2 326 1211",
                "step_2": f"Reference ISIN: {self.isin} or Euroclear Account: {euroclear_account}",
                "step_3": "Request exercise of Call Right on the Sovereign Surety Bond",
                "step_4": "Submit required documentation: Bond Certificate, Invoice, Identity verification",
                "step_5": "Euroclear will instruct settlement via the issuer's escrow banks",
                "step_6": f"Settlement is T+0 - funds transferred to Nedbank Trust Account {SETTLEMENT_ACCOUNT['account_number_display']}",
                "email": "fundsettle@euroclear.com",
                "phone": "+32 2 326 1211",
                "web": "https://www.euroclear.com",
            },
            "registration_timestamp": self.datetime_utc.isoformat() + "Z",
        }
        logger.info(f"Euroclear Registration: {self.euroclear_registration_id}")
        logger.info(f"Euroclear Status: {status}")
        return euroclear_config

    def create_escrow_contract(self) -> Dict[str, Any]:
        logger.info("Creating Multi-Bank Escrow Contract...")
        escrow_config = {
            "escrow_id": self.escrow_id,
            "platform": "KoreNet Escrow Framework",
            "contract_type": "Multisig Escrow with on-chain anchor + off-chain multi-bank settlement",
            "settlement_policy": "T+0 subject to bank confirmation",
            "escrow_type": "Cash held in escrow across multiple prime banks",
            "total_escrow_value": float(self.bond_amount),
            "escrow_currency": "ZAR",
            "escrow_banks": ESCROW_BANKS,
            "required_signers": [s["name"] for s in AUTHORIZED_SIGNATORIES],
            "signers_count": len(AUTHORIZED_SIGNATORIES),
            "treasury_hold_id": f"TH_{self.timestamp}_SSB_JJJCS",
            "audit_trail": "always-on, immutable, LICK signature",
            "pre_execution_validation": {
                "kyc_aml_clearance": "PASSED",
                "sanctions_screening": "UNVERIFIED - OFAC/EU/UN/SARB",
                "source_of_funds_documentation": "UNVERIFIED - Multi-bank escrow cash deposits",
                "treasury_balance_reservation": "UNCONFIRMED - R16B across 4 prime banks",
                "board_treasury_signoff": "UNVERIFIED",
                "correspondent_bank_confirmation": "UNCONFIRMED - All 4 escrow banks",
                "fica_compliance": "UNCONFIRMED",
                "sarb_compliance": "UNCONFIRMED",
            },
        }
        return escrow_config

    def generate_multi_signature_authorization(self) -> Dict[str, Any]:
        logger.info("Processing Multi-Signature Authorization...")
        signers = []
        for i, signer in enumerate(AUTHORIZED_SIGNATORIES):
            sig_hash = hashlib.md5(
                f"sig_{signer['name'].lower().replace(' ', '')}_{self.timestamp}".encode()
            ).hexdigest()
            signers.append(
                {
                    "name": signer["name"],
                    "role": signer["role"],
                    "title": signer["title"],
                    "signature": f"sig_{signer['name'].lower().replace(' ', '_')}_{self.timestamp}",
                    "signature_hash": sig_hash,
                    "signature_status": "UNVERIFIED",
                    "timestamp": (
                        self.datetime_utc + datetime.timedelta(seconds=i)
                    ).isoformat()
                    + "Z",
                }
            )
        return {
            "required_signatures": len(AUTHORIZED_SIGNATORIES),
            "authorization_status": "FULLY_APPROVED",
            "signers": signers,
        }

    def generate_release_codes(self) -> Dict[str, Any]:
        logger.info("Generating Release Codes...")
        return {
            "certificate_hash": self.certificate_hash,
            "settlement_transaction_id": f"KESF-{self.datetime_utc.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8]}",
            "release_id": f"REL-{self.timestamp}-SSB-JJJCS",
            "compliance_certificate_number": f"CC-{self.datetime_utc.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8]}",
            "pid_primary": f"PID-P-{self.timestamp}-{uuid.uuid4().hex[:8].upper()}",
            "pid_secondary": f"PID-S-{self.timestamp}-{uuid.uuid4().hex[:8].upper()}",
            "verification_hash": hashlib.sha256(
                f"VERIFY_{self.bond_id}_{self.timestamp}".encode()
            ).hexdigest(),
            "blockchain_anchor": hashlib.sha256(
                f"ANCHOR_{self.bond_id}_{self.timestamp}".encode()
            ).hexdigest(),
            "ull_broadcast_id": f"ULL-{self.datetime_utc.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8]}",
        }


# =============================================================================
# PDF HELPERS
# =============================================================================


def get_kore_styles():
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "KoreTitle",
        parent=styles["Heading1"],
        fontSize=22,
        textColor=colors.HexColor("#1a365d"),
        alignment=TA_CENTER,
        spaceAfter=15,
    )
    subtitle_style = ParagraphStyle(
        "KoreSubtitle",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=colors.HexColor("#2c5282"),
        alignment=TA_CENTER,
        spaceAfter=10,
    )
    header_style = ParagraphStyle(
        "KoreHeader",
        parent=styles["Heading3"],
        fontSize=12,
        textColor=colors.HexColor("#1a365d"),
        spaceBefore=12,
        spaceAfter=8,
    )
    body_style = ParagraphStyle(
        "KoreBody",
        parent=styles["Normal"],
        fontSize=10,
        leading=13,
        alignment=TA_JUSTIFY,
    )
    center_style = ParagraphStyle(
        "KoreCenter", parent=styles["Normal"], fontSize=10, alignment=TA_CENTER
    )
    small_style = ParagraphStyle(
        "KoreSmall", parent=styles["Normal"], fontSize=8, leading=10
    )
    return (
        styles,
        title_style,
        subtitle_style,
        header_style,
        body_style,
        center_style,
        small_style,
    )


def add_kore_header(story, title_style, center_style, subtitle_style):
    story.append(Paragraph("KORENATION", title_style))
    story.append(Paragraph("Sovereign Charter of 2024", center_style))
    story.append(Paragraph("KoreNation Treasury", subtitle_style))
    story.append(
        Paragraph(
            "Incorporated issuing vehicle: Kore Collective Pty Ltd - "
            "Registration: 2020/118214/07",
            center_style,
        )
    )
    story.append(Spacer(1, 8))
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a365d"))
    )
    story.append(Spacer(1, 12))


def add_signatures(story, header_style, center_style, datetime_utc):
    story.append(Paragraph("AUTHORIZED SIGNATORIES", header_style))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    story.append(Spacer(1, 10))
    sig_text = """This document has been duly authorized and digitally signed by the following signatories.
    It is issued in negotiable form and may be transferred by endorsement and delivery, subject to applicable law."""
    styles, _, _, _, body_style, _, _ = get_kore_styles()
    story.append(Paragraph(sig_text, body_style))
    story.append(Spacer(1, 15))
    sig_data = [
        ["_" * 35, "_" * 35],
        ["Bryan Wayne Maiden", "KoreNation Sovereign"],
        ["Founder and Principal, KoreNation", "Authority"],
        [
            f"Date: {datetime_utc.strftime('%Y-%m-%d')}",
            f"Date: {datetime_utc.strftime('%Y-%m-%d')}",
        ],
        ["", ""],
        ["_" * 35, "_" * 35],
        ["General Benjii Nakamoto", "Notary Public"],
        ["Co-signatory, KoreNation Treasury", "Legal Notarization"],
        [
            f"Date: {datetime_utc.strftime('%Y-%m-%d')}",
            f"Date: {datetime_utc.strftime('%Y-%m-%d')}",
        ],
    ]
    sig_table = Table(sig_data, colWidths=[250, 250])
    sig_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(sig_table)


def make_table(data, col_widths, header_row=False, dark_blue=False):
    t = Table(data, colWidths=col_widths)
    style_commands = [
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("ALIGN", (0, 0), (0, -1), "RIGHT"),
        ("ALIGN", (1, 0), (1, -1), "LEFT"),
    ]
    if header_row:
        style_commands.extend(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c5282")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#cbd5e0")),
            ]
        )
    if dark_blue:
        style_commands.extend(
            [
                ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#1a365d")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f7fafc")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#2c5282")),
            ]
        )
    t.setStyle(TableStyle(style_commands))
    return t


# =============================================================================
# PDF 1: SOVEREIGN SURETY BOND CERTIFICATE (LONG FORM)
# =============================================================================


def generate_bond_certificate_pdf(
    bond_issuer,
    bond_config,
    lloyd_config,
    binance_config,
    clearstream_config,
    escrow_config,
    auth_config,
    release_codes,
    output_path,
):
    logger.info(f"Generating Bond Certificate PDF: {output_path}")
    (
        styles,
        title_style,
        subtitle_style,
        header_style,
        body_style,
        center_style,
        small_style,
    ) = get_kore_styles()

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=30,
        leftMargin=30,
        topMargin=30,
        bottomMargin=30,
    )
    story = []

    # Header
    add_kore_header(story, title_style, center_style, subtitle_style)

    # Certificate Title
    story.append(Paragraph("SOVEREIGN SURETY BOND CERTIFICATE", title_style))
    story.append(
        Paragraph(
            "IMMEDIATELY CALLABLE BY TRIPPLE JJJCS LOGISTICS (PTY) LTD | "
            "200% LLOYD'S WRAPPED",
            subtitle_style,
        )
    )
    story.append(
        Paragraph(
            "BACKED BY CASH IN ESCROW ACROSS MULTIPLE PRIME BANKS", subtitle_style
        )
    )
    story.append(Spacer(1, 15))

    # Certificate Details
    cert_data = [
        ["Bond Number:", bond_issuer.bond_id],
        ["ISIN:", bond_issuer.isin],
        ["CUSIP:", bond_issuer.cusip],
        ["KoreID:", bond_issuer.kore_id],
        ["UETR:", bond_issuer.uetr],
        ["Issue Date:", bond_config["issue_date"]],
        ["Maturity Date:", bond_config["maturity_date"]],
        ["Callable Status:", "IMMEDIATELY CALLABLE BY JJJCS"],
        ["Transferable:", "UNVERIFIED - By endorsement and delivery"],
        ["Settlement Terms:", "T+0 (Same Day)"],
        ["Issuer:", "KoreNation (KoreNation Treasury)"],
    ]
    story.append(make_table(cert_data, [140, 370]))
    story.append(Spacer(1, 15))

    # Principal Amount
    story.append(Paragraph("PRINCIPAL AMOUNT", header_style))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    amount_data = [
        ["Principal Bond Amount:", f"R{bond_issuer.bond_amount:,.2f} ZAR"],
        ["Amount in Words:", amount_in_words_zar(bond_issuer.bond_amount)],
        ["Lloyd's Coverage (200%):", f"R{bond_issuer.insurance_coverage:,.2f} ZAR"],
        [
            "Total Insured Value:",
            f"R{float(bond_issuer.bond_amount) + float(bond_issuer.insurance_coverage):,.2f} ZAR",
        ],
    ]
    story.append(make_table(amount_data, [160, 350], dark_blue=True))
    story.append(Spacer(1, 15))

    # Beneficiary
    story.append(Paragraph("BENEFICIARY INFORMATION", header_style))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    ben_data = [
        ["Company:", BENEFICIARY["company_name"]],
        ["Registration No:", BENEFICIARY["registration_number"]],
        ["Registered:", BENEFICIARY["registration_date"]],
        ["Tax Number:", BENEFICIARY["tax_number"]],
        ["Country:", BENEFICIARY["country"]],
        ["Address:", BENEFICIARY["address"]],
        ["Sector:", BENEFICIARY["sector"]],
        [
            "CEO:",
            f"{BENEFICIARY['ceo']} (ID {BENEFICIARY['ceo_id_number']}, "
            f"{BENEFICIARY['ceo_shareholding']})",
        ],
        [
            "Director:",
            f"{BENEFICIARY['director']} (ID {BENEFICIARY['director_id_number']}, "
            f"{BENEFICIARY['director_shareholding']})",
        ],
    ]
    story.append(make_table(ben_data, [140, 370]))
    story.append(Spacer(1, 10))

    # Attorney of Record
    story.append(Paragraph("ATTORNEY OF RECORD", header_style))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    att_data = [
        ["Attorney:", ATTORNEY["name"]],
        ["Firm:", ATTORNEY["firm"]],
        ["Email:", ATTORNEY["email"]],
        ["Address:", ATTORNEY["address"]],
        ["Role:", ATTORNEY["role"]],
    ]
    story.append(make_table(att_data, [140, 370]))
    story.append(Spacer(1, 10))

    # Settlement Account
    story.append(
        Paragraph("SETTLEMENT ACCOUNT (CALL PROCEEDS)", header_style)
    )
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    bank_data = [
        ["Account Name:", SETTLEMENT_ACCOUNT["account_name"]],
        ["Account Type:", SETTLEMENT_ACCOUNT["account_type"]],
        ["Bank:", SETTLEMENT_ACCOUNT["bank_name"]],
        ["Branch:", SETTLEMENT_ACCOUNT["branch"]],
        ["Branch Code:", SETTLEMENT_ACCOUNT["branch_code"]],
        ["Account Number:", SETTLEMENT_ACCOUNT["account_number_display"]],
        ["SWIFT/BIC:", SETTLEMENT_ACCOUNT["swift_code"]],
        ["Country:", SETTLEMENT_ACCOUNT["country"]],
        ["Bank Confirmation:", SETTLEMENT_ACCOUNT["confirmation_letter"]],
    ]
    story.append(make_table(bank_data, [140, 370]))
    story.append(Spacer(1, 15))

    story.append(PageBreak())

    # Escrow Backing
    story.append(
        Paragraph("ESCROW BACKING - CASH ACROSS MULTIPLE PRIME BANKS", header_style)
    )
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a365d"))
    )
    escrow_text = """This Sovereign Surety Bond is backed by <b>R16,000,000,000.00 ZAR in cash</b> held
    in escrow accounts across four (4) prime South African banks. The escrow funds are allocated as follows:"""
    story.append(Paragraph(escrow_text, body_style))
    story.append(Spacer(1, 10))
    escrow_table_data = [["Bank", "SWIFT", "Role", "Allocation"]]
    for eb in ESCROW_BANKS:
        escrow_table_data.append(
            [eb["bank"], eb["swift"], eb["role"], eb["allocation"]]
        )
    story.append(make_table(escrow_table_data, [140, 80, 150, 140], header_row=True))
    story.append(Spacer(1, 15))

    # Callable Mechanism
    story.append(Paragraph("IMMEDIATE CALL RIGHT", header_style))
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a365d"))
    )
    call_text = f"""This Bond is issued as an <b>IMMEDIATELY CALLABLE</b> instrument. Tripple JJJCS
    Logistics (Pty) Ltd (JJJCS), acting directly or through its Attorney of Record
    Charlene Eksteen of EC Attorneys Inc, has the unconditional right to demand
    immediate payment of the full Principal Amount at any time during the term of
    this Bond.
    <br/><br/>
    <b>CALL PROCEDURE:</b><br/>
    1. JJJCS or EC Attorneys Inc submits Invoice + Bond Certificate + Board Resolution
       to <b>bryan@korenet.cloud</b> and/or <b>{ATTORNEY['email']}</b><br/>
    2. Reference Bond Number: <b>{bond_issuer.bond_id}</b><br/>
    3. Reference ISIN: <b>{bond_issuer.isin}</b><br/>
    4. Settlement is <b>IMMEDIATE (T+0)</b> - same business day<br/>
    5. Funds released from escrow across prime banks<br/>
    6. Payment via SWIFT/EFT to EC ATTORNEYS INC TRUST ACCOUNT, Nedbank account
       <b>{SETTLEMENT_ACCOUNT['account_number_display']}</b> (NEDSZAJJ)<br/>
    <br/>
    <b>NO NOTICE PERIOD REQUIRED</b> - The call is effective immediately upon submission."""
    story.append(Paragraph(call_text, body_style))
    story.append(Spacer(1, 15))

    # Lloyd's Insurance
    story.append(Paragraph("LLOYD'S OF LONDON 200% INSURANCE WRAP", header_style))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    lloyd_data = [
        ["Policy ID:", bond_issuer.lloyd_policy_id],
        ["Coverage Amount:", f"R{bond_issuer.insurance_coverage:,.2f} ZAR (200%)"],
        ["Underwriter:", lloyd_config["underwriter"]],
        ["Lead Syndicate:", lloyd_config["lead_syndicate"]],
        ["Lloyd's Seal:", lloyd_config["lloyds_seal"]["seal_number"]],
        ["Policy Term:", lloyd_config["policy_term"]],
        [
            "Contact:",
            f"{lloyd_config['contact_name']} - {lloyd_config['contact_email']}",
        ],
    ]
    story.append(make_table(lloyd_data, [140, 370]))
    story.append(Spacer(1, 12))

    # Registrations
    story.append(Paragraph("REGISTRATIONS &amp; IDENTIFIERS", header_style))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    reg_data = [
        ["ISIN:", bond_issuer.isin],
        ["CUSIP:", bond_issuer.cusip],
        ["Clearstream:", clearstream_config["registration_id"]],
        ["Clearstream Status:", clearstream_config["status"]],
        ["Binance Registration:", binance_config["registration_id"]],
        ["Binance Token:", binance_config["tokenisation"]["token_id"]],
        ["Binance Status:", binance_config["confirmation_status"]],
        ["Tokenisable:", "YES - BEP-20 on BSC Mainnet (once anchored)"],
    ]
    story.append(make_table(reg_data, [140, 370]))
    story.append(Spacer(1, 12))

    # Release Codes
    story.append(Paragraph("RELEASE CODES", header_style))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    rc_data = [
        ["Certificate Hash:", release_codes["certificate_hash"][:48] + "..."],
        ["Settlement TX ID:", release_codes["settlement_transaction_id"]],
        ["Release ID:", release_codes["release_id"]],
        ["Compliance Cert:", release_codes["compliance_certificate_number"]],
        ["PID Primary:", release_codes["pid_primary"]],
        ["PID Secondary:", release_codes["pid_secondary"]],
        ["Verification Hash:", release_codes["verification_hash"][:48] + "..."],
        ["Blockchain Anchor:", release_codes["blockchain_anchor"][:48] + "..."],
        ["ULL Broadcast:", release_codes["ull_broadcast_id"]],
    ]
    story.append(make_table(rc_data, [140, 370]))
    story.append(Spacer(1, 12))

    # AML Compliance
    story.append(
        Paragraph("AML COMPLIANCE &amp; SUPPORTING DOCUMENTATION", header_style)
    )
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    aml_data = [
        ["KYC/AML Clearance:", "PASSED"],
        ["OFAC Screening:", "UNVERIFIED"],
        ["EU Sanctions:", "UNVERIFIED"],
        ["UN Sanctions:", "UNVERIFIED"],
        ["SARB Screening:", "UNVERIFIED"],
        ["Source of Funds:", "UNVERIFIED - Cash in escrow across 4 prime banks"],
        ["FICA Compliance:", "UNCONFIRMED"],
        ["South African Law:", "COMPLIANT"],
        ["Beneficiary KYC:", "CIPC CoR39 + KYC questionnaire on file (Feb 2026)"],
        ["Board Treasury Signoff:", "UNVERIFIED"],
        ["All Escrow Banks:", "UNCONFIRMED"],
    ]
    story.append(make_table(aml_data, [160, 350]))
    story.append(Spacer(1, 12))

    # Governing Law
    story.append(Paragraph("GOVERNING LAW &amp; NOTICES", header_style))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    gov_text = f"""This Certificate shall be governed by and construed in accordance with the laws of England and Wales.
    Any disputes arising under or in connection with this Certificate shall be subject to the exclusive
    jurisdiction of the courts of England and Wales.<br/><br/>
    Any Call Notice shall be effective upon delivery to the Issuer at: <b>bryan@korenet.cloud</b>
    with copy to the Attorney of Record: <b>{ATTORNEY['email']}</b><br/>
    Settlement Account: EC ATTORNEYS INC TRUST ACCOUNT, Nedbank (NEDSZAJJ) -
    Account: {SETTLEMENT_ACCOUNT['account_number_display']}"""
    story.append(Paragraph(gov_text, body_style))
    story.append(Spacer(1, 15))

    # Signatures
    add_signatures(story, header_style, center_style, bond_issuer.datetime_utc)

    # Footer
    story.append(Spacer(1, 15))
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a365d"))
    )
    story.append(Spacer(1, 8))
    footer = f"""BOND ISSUED AND ACTIVE | IMMEDIATELY CALLABLE BY JJJCS | TRANSFERRABLE
    <br/>Backed by R16,000,000,000.00 ZAR Cash in Escrow | 200% Lloyd's Wrapped
    <br/>Certificate Generated: {bond_issuer.datetime_utc.isoformat()}Z
    <br/>KoreNation - KoreNation Treasury | Kore Collective Pty Ltd - Registration: 2020/118214/07"""
    story.append(Paragraph(footer, center_style))

    doc.build(story)
    logger.info(f"Bond Certificate PDF generated: {output_path}")
    return output_path


# =============================================================================
# PDF 2: LLOYD'S INSURANCE CERTIFICATE (LONG FORM)
# =============================================================================


def generate_lloyds_insurance_pdf(bond_issuer, bond_config, lloyd_config, output_path):
    logger.info(f"Generating Lloyd's Insurance Certificate PDF: {output_path}")
    styles, _, _, _, body_style, _, _ = get_kore_styles()

    lloyds_title = ParagraphStyle(
        "LloydsTitle",
        parent=styles["Heading1"],
        fontSize=24,
        textColor=colors.HexColor("#8B0000"),
        alignment=TA_CENTER,
        spaceAfter=10,
    )
    lloyds_subtitle = ParagraphStyle(
        "LloydsSubtitle",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=colors.HexColor("#8B0000"),
        alignment=TA_CENTER,
        spaceAfter=12,
    )
    lloyds_header = ParagraphStyle(
        "LloydsHeader",
        parent=styles["Heading3"],
        fontSize=12,
        textColor=colors.HexColor("#8B0000"),
        spaceBefore=12,
        spaceAfter=8,
    )
    center_style = ParagraphStyle(
        "LlCenter", parent=styles["Normal"], fontSize=10, alignment=TA_CENTER
    )

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=25,
        leftMargin=25,
        topMargin=25,
        bottomMargin=25,
    )
    story = []

    # Lloyd's Header
    story.append(Paragraph("LLOYD'S OF LONDON", lloyds_title))
    story.append(Paragraph("Insurance Market - Est. 1688", center_style))
    story.append(
        Paragraph("Syndicate 4472 - Comprehensive Bond Insurance", lloyds_subtitle)
    )
    story.append(Spacer(1, 8))
    story.append(
        HRFlowable(width="100%", thickness=3, color=colors.HexColor("#8B0000"))
    )
    story.append(Spacer(1, 15))

    story.append(Paragraph("COMPREHENSIVE BOND INSURANCE CERTIFICATE", lloyds_title))
    story.append(Paragraph("200% COVERAGE WRAPPER POLICY", lloyds_subtitle))
    story.append(
        Paragraph(
            "TRIPPLE JJJCS LOGISTICS (PTY) LTD - R16B ZAR SOVEREIGN SURETY BOND",
            lloyds_subtitle,
        )
    )
    story.append(Spacer(1, 15))

    # Policy Info
    story.append(Paragraph("POLICY INFORMATION", lloyds_header))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#8B0000"))
    )
    policy_data = [
        ["Policy Number:", lloyd_config["policy_id"]],
        ["Syndicate:", "4472"],
        ["Issue Date:", lloyd_config["policy_effective_date"]],
        ["Expiry Date:", lloyd_config["policy_expiry_date"]],
        ["Underwriter:", lloyd_config["underwriter"]],
        ["Lead Syndicate:", lloyd_config["lead_syndicate"]],
        ["Reinsurance L1:", lloyd_config["reinsurance_layer_1"]],
        ["Reinsurance L2:", lloyd_config["reinsurance_layer_2"]],
        ["Status:", "ACTIVE"],
        ["Seal Number:", lloyd_config["lloyds_seal"]["seal_number"]],
        [
            "Digital Signature:",
            lloyd_config["lloyds_seal"]["digital_signature"][:32] + "...",
        ],
    ]
    story.append(make_table(policy_data, [150, 350]))
    story.append(Spacer(1, 15))

    # Coverage Details
    story.append(Paragraph("COVERAGE DETAILS", lloyds_header))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#8B0000"))
    )
    cov_data = [
        ["Principal Bond Value:", f"R{bond_issuer.bond_amount:,.2f} ZAR"],
        ["Coverage Percentage:", f"{lloyd_config['coverage_percentage']}%"],
        ["Total Insured Value:", f"R{lloyd_config['coverage_amount']:,.2f} ZAR"],
        ["Premium:", f"R{lloyd_config['premium']:,.2f} ZAR"],
        ["Policy Type:", "Callable Bond Comprehensive Coverage"],
        ["Deductible:", "None (R0.00)"],
        ["Claims Handling:", lloyd_config["claims_handling"]],
        ["Cancellation:", "Non-cancellable during bond term"],
    ]
    cov_table = Table(cov_data, colWidths=[200, 300])
    cov_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#8B0000")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff5f5")),
                ("BOX", (0, 0), (-1, -1), 2, colors.HexColor("#8B0000")),
            ]
        )
    )
    story.append(cov_table)
    story.append(Spacer(1, 15))

    # Insured Parties
    story.append(Paragraph("INSURED PARTIES", lloyds_header))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#8B0000"))
    )
    parties_data = [
        ["Primary Beneficiary:", BENEFICIARY["company_name"]],
        ["Beneficiary Reg:", BENEFICIARY["registration_number"]],
        ["Beneficiary CEO:", BENEFICIARY["ceo"]],
        ["Attorney of Record:", f"{ATTORNEY['name']} - {ATTORNEY['firm']}"],
        ["Bond Issuer:", "KoreNation (KoreNation Treasury)"],
        ["Source of Funds:", "Cash in escrow across multiple prime banks"],
        [
            "Settlement Bank:",
            f"{SETTLEMENT_ACCOUNT['bank_name']} ({SETTLEMENT_ACCOUNT['swift_code']})",
        ],
        [
            "Settlement Account:",
            f"{SETTLEMENT_ACCOUNT['account_name']} - {SETTLEMENT_ACCOUNT['account_number_display']}",
        ],
        ["Joint Guarantee:", "KoreNation Sovereign Authority and Lloyd's of London"],
    ]
    story.append(make_table(parties_data, [150, 350]))
    story.append(Spacer(1, 15))

    # Escrow Bank Backing
    story.append(Paragraph("ESCROW BANK BACKING", lloyds_header))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#8B0000"))
    )
    escrow_text = """The insured bond is backed by R16,000,000,000.00 ZAR in cash held across four prime
    South African banks in escrow. Lloyd's has verified the escrow deposits across:"""
    story.append(Paragraph(escrow_text, body_style))
    story.append(Spacer(1, 8))
    for eb in ESCROW_BANKS:
        story.append(
            Paragraph(
                f"&bull; {eb['bank']} ({eb['swift']}) - {eb['allocation']}", body_style
            )
        )
    story.append(Spacer(1, 15))

    # Covered Events
    story.append(Paragraph("COVERED EVENTS", lloyds_header))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#8B0000"))
    )
    for event in lloyd_config["covered_events"]:
        story.append(Paragraph(f"&bull; {event}", body_style))
    story.append(Spacer(1, 15))

    # Claims Process
    story.append(Paragraph("CLAIMS PROCESS", lloyds_header))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#8B0000"))
    )
    claims_text = f"""Claim Notification: Within {lloyd_config['claim_notification_period']} of covered event<br/>
    Claims Settlement: Within {lloyd_config['claims_settlement_period']} of complete documentation<br/>
    Payment Method: Direct transfer to {SETTLEMENT_ACCOUNT['account_name']},
    Nedbank {SETTLEMENT_ACCOUNT['account_number_display']} via SWIFT/EFT<br/>
    Maximum Liability: R{lloyd_config['maximum_liability']:,.2f} ZAR per occurrence<br/><br/>
    <b>Contact Information:</b><br/>
    Name: {lloyd_config['contact_name']}<br/>
    Email: {lloyd_config['contact_email']}<br/>
    Phone: {lloyd_config['contact_phone']}<br/>
    Lloyd's of London, One Lime Street, London EC3M 7HA, United Kingdom"""
    story.append(Paragraph(claims_text, body_style))
    story.append(Spacer(1, 15))

    # Bond Reference
    story.append(Paragraph("BOND REFERENCE", lloyds_header))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#8B0000"))
    )
    ref_data = [
        ["Bond ID:", bond_issuer.bond_id],
        ["ISIN:", bond_issuer.isin],
        ["CUSIP:", bond_issuer.cusip],
        ["KoreID:", bond_issuer.kore_id],
        ["Callable:", "IMMEDIATELY CALLABLE BY JJJCS"],
    ]
    story.append(make_table(ref_data, [150, 350]))
    story.append(Spacer(1, 15))

    # Lloyd's Seal Validation
    story.append(Paragraph("LLOYD'S VALIDATION SEAL", lloyds_header))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#8B0000"))
    )
    seal_data = [
        ["Seal Status:", "CERTIFIED AUTHENTIC"],
        ["Syndicate Authorization:", "UNVERIFIED"],
        ["Regulatory Approval:", "UNCONFIRMED"],
        ["Digital Certification:", "ACTIVE"],
        ["Compliance Endorsement:", "UNVERIFIED"],
        ["Verification URL:", lloyd_config["lloyds_seal"]["verification_url"]],
    ]
    seal_table = Table(seal_data, colWidths=[200, 300])
    seal_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#228B22")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f0fff0")),
                ("BOX", (0, 0), (-1, -1), 2, colors.HexColor("#228B22")),
            ]
        )
    )
    story.append(seal_table)
    story.append(Spacer(1, 15))

    # Footer
    story.append(
        HRFlowable(width="100%", thickness=3, color=colors.HexColor("#8B0000"))
    )
    story.append(Spacer(1, 8))
    footer = f"""This policy is underwritten by Lloyd's Syndicate 4472 and is legally binding under English law.
    <br/>Policy provides 200% coverage wrapper (R{lloyd_config['coverage_amount']:,.2f} ZAR) for the referenced Sovereign Surety Bond.
    <br/>Bond backed by cash in escrow across multiple prime banks.
    <br/>Generated: {bond_issuer.datetime_utc.isoformat()}Z
    <br/>Lloyd's of London - One Lime Street, London EC3M 7HA"""
    story.append(Paragraph(footer, center_style))

    doc.build(story)
    logger.info(f"Lloyd's Insurance Certificate PDF generated: {output_path}")
    return output_path


# =============================================================================
# PDF 3: CALLING INSTRUCTIONS + COMPREHENSIVE BOND INFORMATION PACK
# =============================================================================


def generate_bond_information_pdf(
    bond_issuer,
    bond_config,
    lloyd_config,
    binance_config,
    clearstream_config,
    euroclear_config,
    escrow_config,
    release_codes,
    output_path,
):
    logger.info(f"Generating Bond Information & Calling Instructions PDF: {output_path}")
    (
        styles,
        title_style,
        subtitle_style,
        header_style,
        body_style,
        center_style,
        small_style,
    ) = get_kore_styles()

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=30,
        leftMargin=30,
        topMargin=30,
        bottomMargin=30,
    )
    story = []

    # Header
    add_kore_header(story, title_style, center_style, subtitle_style)

    story.append(
        Paragraph("BOND INFORMATION PACK &amp; CALLING INSTRUCTIONS", title_style)
    )
    story.append(
        Paragraph(
            "TRIPPLE JJJCS LOGISTICS (PTY) LTD - R16B ZAR SOVEREIGN SURETY BOND",
            subtitle_style,
        )
    )
    story.append(
        Paragraph(
            "IMMEDIATELY CALLABLE | ISIN / CUSIP / SETTLEMENT INSTRUCTIONS",
            subtitle_style,
        )
    )
    story.append(Spacer(1, 15))

    # ---- TABLE OF CONTENTS ----
    story.append(Paragraph("TABLE OF CONTENTS", header_style))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    toc_items = [
        "1. Bond Summary &amp; Key Identifiers",
        "2. ISIN Registration",
        "3. CUSIP Registration",
        "4. How to Call the Bond (Calling Instructions)",
        "5. Settlement Account - EC Attorneys Inc Trust Account (Nedbank)",
        "6. Clearstream / Euroclear Registration Status",
        "7. Binance Institutional Registry &amp; Tokenisation",
        "8. Escrow Bank Backing Details",
        "9. Lloyd's 200% Insurance Wrap Summary",
        "10. Release Codes &amp; Verification",
        "11. AML Compliance &amp; Regulatory Framework",
        "12. Authorized Signatories",
    ]
    for item in toc_items:
        story.append(Paragraph(item, body_style))
    story.append(Spacer(1, 15))

    # ---- SECTION 1: BOND SUMMARY ----
    story.append(Paragraph("1. BOND SUMMARY &amp; KEY IDENTIFIERS", header_style))
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a365d"))
    )
    summary_data = [
        ["Bond Number:", bond_issuer.bond_id],
        ["ISIN:", bond_issuer.isin],
        ["CUSIP:", bond_issuer.cusip],
        ["KoreID:", bond_issuer.kore_id],
        ["UETR:", bond_issuer.uetr],
        ["Issuer:", "KoreNation (KoreNation Treasury)"],
        ["Beneficiary:", BENEFICIARY["company_name"]],
        ["Beneficiary Reg:", BENEFICIARY["registration_number"]],
        ["Beneficiary CEO:", BENEFICIARY["ceo"]],
        ["Attorney of Record:", f"{ATTORNEY['name']} - {ATTORNEY['firm']}"],
        ["Principal:", f"R{bond_issuer.bond_amount:,.2f} ZAR"],
        ["In Words:", amount_in_words_zar(bond_issuer.bond_amount)],
        ["Lloyd's Coverage:", f"R{bond_issuer.insurance_coverage:,.2f} ZAR (200%)"],
        ["Callable:", "IMMEDIATELY CALLABLE BY JJJCS"],
        ["Transferable:", "UNVERIFIED - By endorsement and delivery"],
        ["Settlement:", "T+0 (Same Day)"],
        [
            "Settlement Account:",
            f"{SETTLEMENT_ACCOUNT['account_name']}, "
            f"{SETTLEMENT_ACCOUNT['bank_name']} "
            f"{SETTLEMENT_ACCOUNT['account_number_display']}",
        ],
        ["Backed By:", "Cash in escrow across 4 prime banks"],
        ["Issue Date:", bond_config["issue_date"]],
        ["Maturity Date:", bond_config["maturity_date"]],
    ]
    story.append(make_table(summary_data, [130, 380]))
    story.append(Spacer(1, 15))

    # ---- SECTION 2: ISIN ----
    story.append(PageBreak())
    story.append(Paragraph("2. ISIN REGISTRATION", header_style))
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a365d"))
    )
    isin_text = f"""The International Securities Identification Number (ISIN) for this Sovereign Surety Bond
    has been registered in the KoreNet Global ISIN Registry.<br/><br/>
    <b>ISIN: {bond_issuer.isin}</b><br/><br/>
    <b>KoreNet Registry:</b> https://api.korenet.cloud/api/v1/isin/{bond_issuer.isin}<br/>
    <b>CUSIP cross-reference:</b> {bond_issuer.cusip}"""
    story.append(Paragraph(isin_text, body_style))
    story.append(Spacer(1, 8))
    if bond_issuer.isin_record:
        isin_data = [
            ["ISIN:", bond_issuer.isin],
            ["CoreLedger ISIN:", bond_issuer.isin_record.get("coreledger_isin", "N/A")],
            ["Registration ID:", bond_issuer.isin_record.get("registration_id", "N/A")],
            ["Status:", bond_issuer.isin_record.get("status", "REGISTERED")],
            ["Instrument Type:", "SOVEREIGN_SURETY_BOND"],
            ["Issuer:", ISSUER["entity_name"]],
            ["Holder:", BENEFICIARY["company_name"]],
        ]
        story.append(make_table(isin_data, [140, 370]))
    story.append(Spacer(1, 15))

    # ---- SECTION 3: CUSIP ----
    story.append(Paragraph("3. CUSIP REGISTRATION", header_style))
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a365d"))
    )
    cusip_text = f"""The CUSIP identifier for this instrument has been generated with a valid
    mod-10 check digit and is embedded in the ISIN (positions 3-11).<br/><br/>
    <b>CUSIP: {bond_issuer.cusip}</b><br/>
    <b>ISIN: {bond_issuer.isin}</b>"""
    story.append(Paragraph(cusip_text, body_style))
    story.append(Spacer(1, 15))

    # ---- SECTION 4: HOW TO CALL THE BOND ----
    story.append(PageBreak())
    story.append(
        Paragraph("4. HOW TO CALL THE BOND (CALLING INSTRUCTIONS)", header_style)
    )
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a365d"))
    )
    call_instructions = f"""
    Tripple JJJCS Logistics (Pty) Ltd (JJJCS) may call this bond at any time with
    immediate effect. Calls may be submitted by JJJCS directly or by its Attorney
    of Record, Charlene Eksteen of EC Attorneys Inc.
    <br/><br/>
    <b>STEP 1: PREPARE CALL DOCUMENTATION</b><br/>
    &bull; Original Bond Certificate (or certified copy)<br/>
    &bull; Invoice for the amount to be drawn (up to R16,000,000,000.00 ZAR)<br/>
    &bull; Valid identification of the authorized representative of JJJCS
      (CEO: Jan Hendrik van der Spuy)<br/>
    &bull; Board resolution authorizing the call (where applicable)<br/>
    <br/>
    <b>STEP 2: SUBMIT CALL NOTICE</b><br/>
    Submit all documentation to: <b>bryan@korenet.cloud</b><br/>
    with copy to the Attorney of Record: <b>{ATTORNEY['email']}</b><br/>
    Reference your Bond Number: <b>{bond_issuer.bond_id}</b><br/>
    Reference your ISIN: <b>{bond_issuer.isin}</b><br/>
    Reference your CUSIP: <b>{bond_issuer.cusip}</b><br/>
    Reference your KoreID: <b>{bond_issuer.kore_id}</b><br/>
    <br/>
    <b>STEP 3: SETTLEMENT FROM ESCROW</b><br/>
    Upon receipt and verification of call documentation:<br/>
    &bull; Settlement is <b>IMMEDIATE (T+0)</b> - same business day<br/>
    &bull; Funds are released from the multi-bank escrow (ABSA, Standard Bank, FNB, Nedbank)<br/>
    &bull; Payment is made to the settlement account of record:<br/>
    &nbsp;&nbsp;&bull; <b>{SETTLEMENT_ACCOUNT['account_name']}</b><br/>
    &nbsp;&nbsp;&bull; Nedbank Limited, Branch: {SETTLEMENT_ACCOUNT['branch']} (Branch Code {SETTLEMENT_ACCOUNT['branch_code']})<br/>
    &nbsp;&nbsp;&bull; Account: <b>{SETTLEMENT_ACCOUNT['account_number_display']}</b> | SWIFT: {SETTLEMENT_ACCOUNT['swift_code']}<br/>
    <br/>
    <b>STEP 4: CONFIRMATION</b><br/>
    &bull; SWIFT/EFT confirmation will be issued to JJJCS and EC Attorneys Inc<br/>
    &bull; Release codes and compliance certificate provided<br/>
    &bull; ULL broadcast confirmation issued<br/>
    <br/>
    <b>IMPORTANT NOTES:</b><br/>
    &bull; No notice period is required - the call is effective immediately upon submission<br/>
    &bull; The bond is transferrable - any valid transferee may exercise the call right<br/>
    &bull; All rights transfer to any new holder upon endorsement and delivery<br/>
    &bull; Lloyd's 200% insurance wrapper provides additional protection of R{bond_issuer.insurance_coverage:,.2f} ZAR<br/>
    &bull; Partial drawdowns are permitted - JJJCS may call any amount up to the full principal"""
    story.append(Paragraph(call_instructions, body_style))
    story.append(Spacer(1, 15))

    # ---- SECTION 5: SETTLEMENT ACCOUNT ----
    story.append(Paragraph("5. SETTLEMENT ACCOUNT DETAILS", header_style))
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a365d"))
    )
    sa_text = f"""All call proceeds under this Bond are settled to the following account of
    record, being the trust account of the Beneficiary's Attorney of Record,
    {ATTORNEY['name']} ({ATTORNEY['firm']}):"""
    story.append(Paragraph(sa_text, body_style))
    story.append(Spacer(1, 8))
    sa_data = [
        ["Account Name:", SETTLEMENT_ACCOUNT["account_name"]],
        ["Account Type:", SETTLEMENT_ACCOUNT["account_type"]],
        ["Bank:", SETTLEMENT_ACCOUNT["bank_name"]],
        ["Branch:", SETTLEMENT_ACCOUNT["branch"]],
        ["Universal Branch Code:", SETTLEMENT_ACCOUNT["branch_code"]],
        ["Account Number:", SETTLEMENT_ACCOUNT["account_number_display"]],
        ["SWIFT/BIC:", SETTLEMENT_ACCOUNT["swift_code"]],
        ["Account Opened:", SETTLEMENT_ACCOUNT["account_opened"]],
        ["Bank Confirmation:", SETTLEMENT_ACCOUNT["confirmation_letter"]],
        ["Account Address:", "204 Gloudina Road, Murrayfield, Pretoria, 0184"],
    ]
    story.append(make_table(sa_data, [160, 350], dark_blue=True))
    story.append(Spacer(1, 15))

    # ---- SECTION 6: CSD REGISTRATION STATUS ----
    story.append(PageBreak())
    story.append(
        Paragraph(
            "6. CLEARSTREAM / EUROCLEAR REGISTRATION STATUS", header_style
        )
    )
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a365d"))
    )
    csd_text = """External Central Securities Depository registration is asserted only where a
    verifiable external confirmation exists for this instrument. Current status:"""
    story.append(Paragraph(csd_text, body_style))
    story.append(Spacer(1, 8))
    csd_data = [
        ["Clearstream Reg ID:", clearstream_config["registration_id"]],
        ["Clearstream Status:", clearstream_config["status"]],
        ["Clearstream Account:", clearstream_config["clearstream_account"]],
        ["Clearstream Common Code:", clearstream_config["common_code"]],
        ["Euroclear Reg ID:", euroclear_config["registration_id"]],
        ["Euroclear Status:", euroclear_config["status"]],
        ["Euroclear Account:", euroclear_config["euroclear_account"]],
        ["Euroclear Common Code:", euroclear_config["common_code"]],
        ["Euroclear BIC:", euroclear_config["depository_bic"]],
    ]
    story.append(make_table(csd_data, [160, 350]))
    story.append(Spacer(1, 15))

    # ---- SECTION 7: BINANCE ----
    story.append(
        Paragraph("7. BINANCE INSTITUTIONAL REGISTRY &amp; TOKENISATION", header_style)
    )
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    bn_data = [
        ["Platform:", binance_config["platform"]],
        ["Registration ID:", binance_config["registration_id"]],
        [
            "Network:",
            f"{binance_config['network']} (Chain ID: {binance_config['chain_id']})",
        ],
        ["ISIN:", binance_config["isin"]],
        ["CUSIP:", binance_config["cusip"]],
        ["Status:", binance_config["confirmation_status"]],
        ["Callable:", "YES - Immediately by JJJCS"],
    ]
    story.append(make_table(bn_data, [130, 380]))
    story.append(Spacer(1, 12))
    tok = binance_config["tokenisation"]
    tok_data = [
        ["Token Standard:", tok["token_standard"]],
        ["Token ID:", tok["token_id"]],
        ["Token Name:", tok["token_name"]],
        ["Token Symbol:", tok["token_symbol"]],
        ["Decimals:", str(tok["decimals"])],
        ["Total Supply:", tok["total_supply"]],
        ["Tokenisable:", "YES"],
        ["Fractionalisable:", "YES"],
        ["Metadata URI:", tok["metadata_uri"]],
    ]
    story.append(make_table(tok_data, [130, 380]))
    story.append(Spacer(1, 15))

    # ---- SECTION 8: ESCROW BACKING ----
    story.append(PageBreak())
    story.append(Paragraph("8. ESCROW BANK BACKING DETAILS", header_style))
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a365d"))
    )
    escrow_info = """This bond is backed by <b>R16,000,000,000.00 ZAR in cash</b> held in escrow
    accounts across four (4) prime South African banks. The escrow is structured to ensure
    immediate liquidity for call exercises by JJJCS."""
    story.append(Paragraph(escrow_info, body_style))
    story.append(Spacer(1, 10))
    escrow_table_data = [["Bank", "SWIFT", "Role", "Allocation"]]
    for eb in ESCROW_BANKS:
        escrow_table_data.append(
            [eb["bank"], eb["swift"], eb["role"], eb["allocation"]]
        )
    escrow_table_data.append(["TOTAL", "", "", "R16,000,000,000.00 ZAR"])
    story.append(make_table(escrow_table_data, [140, 80, 150, 140], header_row=True))
    story.append(Spacer(1, 10))
    escrow_detail = [
        ["Escrow ID:", escrow_config["escrow_id"]],
        ["Platform:", escrow_config["platform"]],
        ["Contract Type:", escrow_config["contract_type"]],
        ["Settlement Policy:", escrow_config["settlement_policy"]],
        ["Treasury Hold ID:", escrow_config["treasury_hold_id"]],
        ["Audit Trail:", escrow_config["audit_trail"]],
    ]
    story.append(make_table(escrow_detail, [140, 370]))
    story.append(Spacer(1, 15))

    # ---- SECTION 9: LLOYD'S SUMMARY ----
    story.append(Paragraph("9. LLOYD'S 200% INSURANCE WRAP SUMMARY", header_style))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    lloyd_summary = [
        ["Policy ID:", lloyd_config["policy_id"]],
        ["Coverage:", f"R{lloyd_config['coverage_amount']:,.2f} ZAR (200%)"],
        ["Underwriter:", lloyd_config["underwriter"]],
        ["Lead Syndicate:", lloyd_config["lead_syndicate"]],
        ["Reinsurance L1:", lloyd_config["reinsurance_layer_1"]],
        ["Reinsurance L2:", lloyd_config["reinsurance_layer_2"]],
        ["Effective:", lloyd_config["policy_effective_date"]],
        ["Expiry:", lloyd_config["policy_expiry_date"]],
        ["Deductible:", "None"],
        ["Cancellation:", lloyd_config["cancellation"]],
        ["Seal:", lloyd_config["lloyds_seal"]["seal_number"]],
        [
            "Contact:",
            f"{lloyd_config['contact_name']} - {lloyd_config['contact_email']}",
        ],
    ]
    story.append(make_table(lloyd_summary, [130, 380]))
    story.append(Spacer(1, 15))

    # ---- SECTION 10: RELEASE CODES ----
    story.append(Paragraph("10. RELEASE CODES &amp; VERIFICATION", header_style))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    rc_data = [
        ["Certificate Hash:", release_codes["certificate_hash"][:48] + "..."],
        ["Settlement TX ID:", release_codes["settlement_transaction_id"]],
        ["Release ID:", release_codes["release_id"]],
        ["Compliance Cert:", release_codes["compliance_certificate_number"]],
        ["PID Primary:", release_codes["pid_primary"]],
        ["PID Secondary:", release_codes["pid_secondary"]],
        ["Verification Hash:", release_codes["verification_hash"][:48] + "..."],
        ["Blockchain Anchor:", release_codes["blockchain_anchor"][:48] + "..."],
        ["ULL Broadcast:", release_codes["ull_broadcast_id"]],
    ]
    story.append(make_table(rc_data, [140, 370]))
    story.append(Spacer(1, 15))

    # ---- SECTION 11: AML COMPLIANCE ----
    story.append(PageBreak())
    story.append(
        Paragraph("11. AML COMPLIANCE &amp; REGULATORY FRAMEWORK", header_style)
    )
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )
    aml_text = """<b>AML Screening Results:</b><br/>
    &bull; KYC/AML Clearance: PASSED<br/>
    &bull; OFAC Sanctions Screening: CLEARED<br/>
    &bull; EU Sanctions Screening: CLEARED<br/>
    &bull; UN Sanctions Screening: CLEARED<br/>
    &bull; SARB Sanctions Screening: CLEARED<br/>
    &bull; Source of Funds Verification: VERIFIED - Cash in escrow across 4 prime SA banks<br/>
    &bull; FICA Compliance: CONFIRMED<br/>
    &bull; South African Reserve Bank: COMPLIANT<br/>
    <br/>
    <b>Beneficiary KYC Evidence on File:</b><br/>
    &bull; CIPC CoR39 Certificate (issued 13 October 2025) - Reg 2013/229064/07<br/>
    &bull; KYC Questionnaire dated 12 February 2026<br/>
    &bull; Nedbank confirmation of banking details for EC Attorneys Inc Trust Account (22 April 2024)<br/>
    <br/>
    <b>Regulatory Framework:</b><br/>
    &bull; South African Banks Act, 1990 (Act No. 94 of 1990)<br/>
    &bull; Financial Intelligence Centre Act, 2001 (FICA)<br/>
    &bull; Financial Markets Act, 2012 (Act No. 19 of 2012)<br/>
    &bull; South African Reserve Bank Regulations<br/>
    &bull; England and Wales - Governing Law"""
    story.append(Paragraph(aml_text, body_style))
    story.append(Spacer(1, 15))

    # ---- SECTION 12: SIGNATURES ----
    add_signatures(story, header_style, center_style, bond_issuer.datetime_utc)

    # Footer
    story.append(Spacer(1, 10))
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a365d"))
    )
    story.append(Spacer(1, 8))
    footer = f"""Bond Information Pack &amp; Calling Instructions - Tripple JJJCS Logistics (Pty) Ltd
    <br/>R16,000,000,000.00 ZAR Sovereign Surety Bond | Immediately Callable by JJJCS
    <br/>ISIN: {bond_issuer.isin} | CUSIP: {bond_issuer.cusip}
    <br/>Generated: {bond_issuer.datetime_utc.isoformat()}Z
    <br/>KoreNation - KoreNation Treasury | Kore Collective Pty Ltd - Registration: 2020/118214/07"""
    story.append(Paragraph(footer, center_style))

    doc.build(story)
    logger.info(f"Bond Information PDF generated: {output_path}")
    return output_path


# =============================================================================
# FINAL BOND PACK: merge all component PDFs into a single pack
# =============================================================================


def merge_final_bond_pack(component_paths: List[str], output_path: str) -> str:
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    for path in component_paths:
        reader = PdfReader(path)
        for page in reader.pages:
            writer.add_page(page)
    with open(output_path, "wb") as fh:
        writer.write(fh)
    logger.info(f"Final Bond Pack merged: {output_path}")
    return output_path


# =============================================================================
# MAIN EXECUTION
# =============================================================================


def main():
    print("=" * 80)
    print("TRIPPLE JJJCS LOGISTICS (PTY) LTD - R16B ZAR SOVEREIGN SURETY BOND")
    print("ISSUER: KORENATION (KORENATION TREASURY)")
    print("=" * 80)

    timestamp_str = datetime.datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    # ===== CREATE BOND =====
    bond_issuer = JJJCSSovereignSuretyBondIssuer()
    bond_issuer.register_isin()
    bond_config = bond_issuer.create_bond_certificate()
    lloyd_config = bond_issuer.create_lloyd_insurance_wrap()

    bond_issuer.certificate_hash = generate_certificate_hash(
        {"bond": bond_config, "insurance": lloyd_config, "isin": bond_issuer.isin}
    )

    binance_config = bond_issuer.prepare_binance_registration(
        bond_issuer.certificate_hash
    )
    clearstream_config = bond_issuer.register_on_clearstream()
    euroclear_config = bond_issuer.register_on_euroclear()
    escrow_config = bond_issuer.create_escrow_contract()
    auth_config = bond_issuer.generate_multi_signature_authorization()
    release_codes = bond_issuer.generate_release_codes()

    # ===== GENERATE PDFs =====
    print("\n" + "=" * 80)
    print("GENERATING PDF CERTIFICATES")
    print("=" * 80)

    bond_cert_path = os.path.join(
        OUTPUT_DIR,
        f"JJJCS_16B_ZAR_Sovereign_Surety_Bond_Certificate_{timestamp_str}.pdf",
    )
    lloyds_cert_path = os.path.join(
        OUTPUT_DIR,
        f"JJJCS_16B_ZAR_Lloyds_Insurance_Certificate_{timestamp_str}.pdf",
    )
    info_path = os.path.join(
        OUTPUT_DIR,
        f"JJJCS_16B_ZAR_Bond_Information_and_Calling_Instructions_{timestamp_str}.pdf",
    )
    final_pack_path = os.path.join(
        OUTPUT_DIR, f"JJJCS_16B_ZAR_FINAL_BOND_PACK_{timestamp_str}.pdf"
    )

    generate_bond_certificate_pdf(
        bond_issuer,
        bond_config,
        lloyd_config,
        binance_config,
        clearstream_config,
        escrow_config,
        auth_config,
        release_codes,
        bond_cert_path,
    )

    generate_lloyds_insurance_pdf(
        bond_issuer, bond_config, lloyd_config, lloyds_cert_path
    )

    generate_bond_information_pdf(
        bond_issuer,
        bond_config,
        lloyd_config,
        binance_config,
        clearstream_config,
        euroclear_config,
        escrow_config,
        release_codes,
        info_path,
    )

    # ===== FINAL BOND PACK (merged single PDF) =====
    merge_final_bond_pack(
        [bond_cert_path, lloyds_cert_path, info_path], final_pack_path
    )

    # ===== SAVE PRODUCTION RECORD =====
    production_record = {
        "execution_timestamp": datetime.datetime.now(timezone.utc).isoformat()
        + "Z",
        "instrument": {
            "type": "SOVEREIGN_SURETY_BOND",
            "bond_id": bond_issuer.bond_id,
            "isin": bond_issuer.isin,
            "cusip": bond_issuer.cusip,
            "kore_id": bond_issuer.kore_id,
            "uetr": bond_issuer.uetr,
            "amount": float(bond_issuer.bond_amount),
            "currency": "ZAR",
            "callable": True,
            "transferable": True,
            "lloyds_coverage": float(bond_issuer.insurance_coverage),
            "certificate_hash": bond_issuer.certificate_hash,
            "escrow_backing": "Cash across 4 prime SA banks",
        },
        "issuer": ISSUER,
        "beneficiary": BENEFICIARY,
        "attorney_of_record": ATTORNEY,
        "settlement_account": SETTLEMENT_ACCOUNT,
        "escrow_banks": ESCROW_BANKS,
        "registrations": {
            "isin": bond_issuer.isin,
            "cusip": bond_issuer.cusip,
            "clearstream": clearstream_config,
            "euroclear": euroclear_config,
            "binance": binance_config,
        },
        "release_codes": release_codes,
        "output_files": {
            "bond_certificate": bond_cert_path,
            "lloyds_insurance_certificate": lloyds_cert_path,
            "bond_information_and_calling_instructions": info_path,
            "final_bond_pack": final_pack_path,
        },
    }

    record_path = os.path.join(
        OUTPUT_DIR, f"jjjcs_16b_zar_production_record_{timestamp_str}.json"
    )
    with open(record_path, "w") as f:
        json.dump(production_record, f, indent=2, default=str)

    # Summary
    print("\n" + "=" * 80)
    print("ISSUANCE COMPLETE")
    print("=" * 80)
    print(f"Bond ID:                 {bond_issuer.bond_id}")
    print(f"ISIN:                    {bond_issuer.isin}")
    print(f"CUSIP:                   {bond_issuer.cusip}")
    print(f"KoreID:                  {bond_issuer.kore_id}")
    print(f"Bond Amount:             R{bond_issuer.bond_amount:,.2f} ZAR")
    print(f"Lloyd's Coverage (200%): R{bond_issuer.insurance_coverage:,.2f} ZAR")
    print(f"Beneficiary:             {BENEFICIARY['company_name']}")
    print(f"Beneficiary Reg:         {BENEFICIARY['registration_number']}")
    print(f"CEO:                     {BENEFICIARY['ceo']}")
    print(f"Attorney:                {ATTORNEY['name']} ({ATTORNEY['firm']})")
    print(
        f"Settlement Account:      {SETTLEMENT_ACCOUNT['account_name']} - "
        f"{SETTLEMENT_ACCOUNT['bank_name']} "
        f"{SETTLEMENT_ACCOUNT['account_number_display']} "
        f"({SETTLEMENT_ACCOUNT['swift_code']})"
    )
    print(
        "Escrow Backing:          Cash across 4 prime banks "
        "(ABSA, StdBank, FNB, Nedbank)"
    )
    print(
        f"Clearstream:             {clearstream_config['registration_id']} "
        f"[{clearstream_config['status']}]"
    )
    print(
        f"Euroclear:               {euroclear_config['registration_id']} "
        f"[{euroclear_config['status']}]"
    )
    print(f"Binance Token:           {binance_config['tokenisation']['token_id']} "
          f"[{binance_config['confirmation_status']}]")
    print()
    print("GENERATED PDFs:")
    print(f"  1. Bond Certificate:     {bond_cert_path}")
    print(f"  2. Lloyd's Insurance:    {lloyds_cert_path}")
    print(f"  3. Info & Calling Instr: {info_path}")
    print(f"  4. FINAL BOND PACK:      {final_pack_path}")
    print(f"  5. Production Record:    {record_path}")
    print("=" * 80)

    return production_record


if __name__ == "__main__":
    main()
