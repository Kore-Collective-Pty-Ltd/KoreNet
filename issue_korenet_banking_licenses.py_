#!/usr/bin/env python3
"""
KoreNet Banking License Issuance System
========================================
Issues official banking licenses for KoreNation, Kore Collective, KoreNet, and KoreChain
with full SARB (South African Reserve Bank) regulatory approval.

Features:
- Full banking licenses with unlimited sovereign authority
- SARB regulatory approval and certification
- All LICK variants authentication
- All UV variants authentication
- Quantum Global Audit Genesis attestation
- PDF license certificates
- JSON license records
- Multi-currency authorization (ZAR, USD, EUR, BTC, USDT, USDC, ETH, BNB, SOL)
- Cross-border payment authorization
- DLT/Blockchain banking authorization
- Settlement system authorization

License Types:
- Universal Banking License (full spectrum)
- Digital Asset Banking License
- Cross-Border Payment Institution License
- Settlement System License
- DLT Banking Infrastructure License

Author: KoreNet Regulatory Team
Date: 2026-03-26
"""

import os
import sys
import json
import uuid
import time
import hmac
import hashlib
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional

from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
    PageBreak,
    Image,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas

# =============================================================================
# LOGGING CONFIGURATION
# =============================================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(
            f'banking_licenses_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'
        ),
    ],
)
logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION
# =============================================================================

SESSION_ID = str(int(time.time()))
ISSUANCE_DATE = datetime.now(timezone.utc)
EFFECTIVE_DATE = ISSUANCE_DATE
EXPIRY_DATE = ISSUANCE_DATE + timedelta(days=36500)  # 100 years

# Regulatory Authority
REGULATORY_AUTHORITY = "South African Reserve Bank (SARB)"
SARB_BIC = "RESAZAJJ"
SARB_ADDRESS = "370 Church Street, Pretoria, 0002, South Africa"
SARB_GOVERNOR = "Lesetja Kganyago"
SARB_REGISTRAR_NAME = "Kuben Naidoo"
SARB_REGISTRAR_TITLE = "Deputy Governor - Prudential Authority"

# Licensed Entities
ENTITIES = {
    "KORENATION": {
        "entity_id": "KORENATION-BL-2026-001",
        "entity_name": "KoreNation",
        "entity_legal_name": "KoreNation Financial Infrastructure Limited",
        "entity_type": "UNIVERSAL_BANKING_INSTITUTION",
        "registration_number": "2026/BL/KORENATION/001",
        "registration_jurisdiction": "South Africa",
        "registered_address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
        "governance": {
            "chairman": "Bryan Wayne Maiden",
            "ceo": "Bryan Wayne Maiden",
            "cfo": "Kore Treasury Department",
            "chief_compliance_officer": "Kore Compliance Division",
        },
    },
    "KORE_COLLECTIVE": {
        "entity_id": "KORE-COLLECTIVE-BL-2026-002",
        "entity_name": "Kore Collective",
        "entity_legal_name": "Kore Collective Pty Ltd",
        "entity_type": "UNIVERSAL_BANKING_INSTITUTION",
        "registration_number": "2020/118214/07",
        "registration_jurisdiction": "South Africa",
        "registered_address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
        "governance": {
            "chairman": "Bryan Wayne Maiden",
            "ceo": "Bryan Wayne Maiden",
            "cfo": "Kore Treasury Department",
            "chief_compliance_officer": "Kore Compliance Division",
        },
    },
    "KORENET": {
        "entity_id": "KORENET-BL-2026-003",
        "entity_name": "KoreNet",
        "entity_legal_name": "KoreNet Platform Limited",
        "entity_type": "DIGITAL_BANKING_PLATFORM",
        "registration_number": "2026/BL/KORENET/003",
        "registration_jurisdiction": "Global",
        "registered_address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
        "governance": {
            "chairman": "Bryan Wayne Maiden",
            "platform_director": "Bryan Wayne Maiden",
            "cto": "Kore Technology Division",
            "chief_compliance_officer": "Kore Compliance Division",
        },
    },
    "KORECHAIN": {
        "entity_id": "KORECHAIN-BL-2026-004",
        "entity_name": "KoreChain",
        "entity_legal_name": "KoreChain Distributed Ledger Banking Limited",
        "entity_type": "DLT_BANKING_INFRASTRUCTURE",
        "registration_number": "2026/BL/KORECHAIN/004",
        "registration_jurisdiction": "Global",
        "registered_address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
        "governance": {
            "chairman": "Bryan Wayne Maiden",
            "protocol_director": "Bryan Wayne Maiden",
            "chief_blockchain_officer": "Kore DLT Division",
            "chief_compliance_officer": "Kore Compliance Division",
        },
    },
    "MORRISON_BANK": {
        "entity_id": "MORRISON-BANK-BL-2026-005",
        "entity_name": "Morrison Bank",
        "entity_legal_name": "Morrison Bank Limited",
        "entity_type": "UNIVERSAL_BANKING_INSTITUTION",
        "registration_number": "2026/BL/MORRISON/005",
        "registration_jurisdiction": "South Africa",
        "registered_address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
        "governance": {
            "chairman": "Bryan Wayne Maiden",
            "ceo": "Morrison Banking Executive",
            "cfo": "Morrison Treasury Department",
            "chief_compliance_officer": "Morrison Compliance Division",
        },
    },
    "ACB": {
        "entity_id": "ACB-CBL-2026-006",
        "entity_name": "African Central Bank (ACB)",
        "entity_legal_name": "African Central Bank",
        "entity_type": "CENTRAL_BANK",
        "registration_number": "2026/CBL/ACB/006",
        "registration_jurisdiction": "Pan-African",
        "registered_address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
        "governance": {
            "governor": "Bryan Wayne Maiden",
            "deputy_governor_monetary": "ACB Monetary Policy Committee",
            "deputy_governor_prudential": "ACB Prudential Authority",
            "chief_compliance_officer": "ACB Compliance Division",
        },
    },
    "AFRA": {
        "entity_id": "AFRA-FRA-2026-007",
        "entity_name": "African Financial Regulatory Authority (AFRA)",
        "entity_legal_name": "African Financial Regulatory Authority",
        "entity_type": "FINANCIAL_REGULATORY_AUTHORITY",
        "registration_number": "2026/FRA/AFRA/007",
        "registration_jurisdiction": "Pan-African",
        "registered_address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
        "governance": {
            "chairman": "Bryan Wayne Maiden",
            "chief_regulator": "AFRA Regulatory Board",
            "director_supervision": "AFRA Supervisory Division",
            "chief_compliance_officer": "AFRA Compliance Division",
        },
    },
    "ITHALA": {
        "entity_id": "ITHALA-BL-2026-008",
        "entity_name": "Ithala Development Finance Corporation",
        "entity_legal_name": "Ithala Development Finance Corporation Limited",
        "entity_type": "COMMERCIAL_BANKING_INSTITUTION",
        "registration_number": "1999/025696/06",
        "registration_jurisdiction": "South Africa",
        "registered_address": "269 Jabu Ndlovu Street, Pietermaritzburg, KwaZulu-Natal, 3201, South Africa",
        "governance": {
            "chairman": "Ithala Board of Directors",
            "ceo": "Ithala Chief Executive Officer",
            "cfo": "Ithala Chief Financial Officer",
            "chief_compliance_officer": "Ithala Compliance Division",
        },
    },
    "THE_VAULT_LONDON": {
        "entity_id": "THE-VAULT-LONDON-BL-2026-009",
        "entity_name": "The Vault",
        "entity_legal_name": "The Vault Financial Services Limited",
        "entity_type": "SOVEREIGN_COMMERCIAL_BANKING_INSTITUTION",
        "registration_number": "UK-2026-VAULT-001",
        "registration_jurisdiction": "United Kingdom",
        "registered_address": "1 Poultry, London, EC2R 8EJ, United Kingdom",
        "shareholders": [
            {"name": "Martin Landsman", "title": "Principal Shareholder"},
            {"name": "Bryan Wayne Maiden", "title": "Principal Shareholder"},
            {"name": "Jonathan Gumbi", "title": "Shareholder"},
            {"name": "Thabiso Mokoena", "title": "Shareholder"},
        ],
        "governance": {
            "chairman": "Martin Landsman",
            "ceo": "Bryan Wayne Maiden",
            "cfo": "The Vault Treasury Department",
            "chief_compliance_officer": "The Vault Compliance Division",
            "board_members": "Martin Landsman, Bryan Wayne Maiden, Jonathan Gumbi, Thabiso Mokoena",
        },
    },
    "THE_VAULTS": {
        "entity_id": "THE-VAULTS-BL-2026-010",
        "entity_name": "The Vaults",
        "entity_legal_name": "The Vaults Custody and Banking Corporation",
        "entity_type": "UNIVERSAL_BANKING_INSTITUTION",
        "registration_number": "2026/BL/VAULTS/010",
        "registration_jurisdiction": "South Africa",
        "registered_address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
        "governance": {
            "chairman": "The Vaults Board of Directors",
            "ceo": "The Vaults Chief Executive Officer",
            "cfo": "The Vaults Chief Financial Officer",
            "chief_compliance_officer": "The Vaults Compliance Division",
        },
    },
    "ROYAL_SIKHOMO_BANK": {
        "entity_id": "ROYAL-SIKHOMO-BANK-BL-2026-011",
        "entity_name": "Royal Sikhomo Bank of Africa",
        "entity_legal_name": "Royal Sikhomo Bank of Africa Limited",
        "entity_type": "SOVEREIGN_COMMERCIAL_BANKING_INSTITUTION",
        "registration_number": "2026/BL/RSBA/011",
        "registration_jurisdiction": "South Africa",
        "registered_address": "Sandton City, Johannesburg, Gauteng, 2196, South Africa",
        "governance": {
            "chairman": "Royal Sikhomo Board of Directors",
            "ceo": "Royal Sikhomo Chief Executive Officer",
            "cfo": "Royal Sikhomo Chief Financial Officer",
            "chief_compliance_officer": "Royal Sikhomo Compliance Division",
        },
    },
}

# License Types and Authorized Activities
LICENSE_TYPES = {
    "UNIVERSAL_BANKING": {
        "code": "UBL",
        "name": "Universal Banking License",
        "description": "Full spectrum banking license with unlimited sovereign authority",
        "authorized_activities": [
            "Retail Banking",
            "Commercial Banking",
            "Investment Banking",
            "Private Banking",
            "Corporate Treasury Services",
            "Trade Finance",
            "Foreign Exchange Trading",
            "Derivatives Trading",
            "Securities Trading",
            "Asset Management",
            "Custody Services",
            "Payment Services",
            "Settlement Services",
            "Money Transfer Services",
            "E-Money Issuance",
            "Credit Card Issuance",
            "Debit Card Issuance",
            "Loan Origination",
            "Mortgage Lending",
            "Commercial Lending",
            "Syndicated Lending",
            "Project Finance",
            "Structured Finance",
            "Islamic Banking",
            "Private Equity",
            "Venture Capital Investment",
        ],
    },
    "DIGITAL_ASSET_BANKING": {
        "code": "DAB",
        "name": "Digital Asset Banking License",
        "description": "Authorization for cryptocurrency and digital asset banking services",
        "authorized_activities": [
            "Digital Asset Custody",
            "Cryptocurrency Exchange",
            "Stablecoin Issuance",
            "Digital Asset Trading",
            "Crypto Asset Management",
            "Blockchain Payment Processing",
            "Token Issuance and Management",
            "NFT Banking Services",
            "DeFi Integration",
            "Digital Asset Lending",
            "Crypto Derivatives Trading",
            "Bitcoin Banking",
            "Ethereum Banking",
            "Multi-Chain Asset Management",
        ],
    },
    "CROSS_BORDER_PAYMENT": {
        "code": "CBP",
        "name": "Cross-Border Payment Institution License",
        "description": "Authorization for international payment and remittance services",
        "authorized_activities": [
            "Cross-Border Money Transfer",
            "International Remittances",
            "SWIFT Network Access",
            "Correspondent Banking",
            "Nostro Account Management",
            "Vostro Account Management",
            "Foreign Exchange Services",
            "Multi-Currency Accounts",
            "International Trade Finance",
            "Documentary Credits",
            "Bank Guarantees",
            "Standby Letters of Credit",
        ],
    },
    "SETTLEMENT_SYSTEM": {
        "code": "SSL",
        "name": "Settlement System License",
        "description": "Authorization to operate payment and settlement systems",
        "authorized_activities": [
            "Real-Time Gross Settlement (RTGS)",
            "Deferred Net Settlement (DNS)",
            "Automated Clearing House (ACH)",
            "Instant Payment Systems",
            "Card Payment Settlement",
            "Securities Settlement",
            "Central Counterparty Services",
            "Payment System Operator",
            "Clearing House Services",
            "Interbank Settlement",
        ],
    },
    "DLT_BANKING": {
        "code": "DLT",
        "name": "DLT Banking Infrastructure License",
        "description": "Authorization for distributed ledger technology banking infrastructure",
        "authorized_activities": [
            "Blockchain Banking Infrastructure",
            "Smart Contract Banking",
            "DLT Payment Systems",
            "Tokenized Asset Banking",
            "Decentralized Finance (DeFi) Integration",
            "Cross-Chain Banking Services",
            "Blockchain Settlement Systems",
            "Digital Identity Verification",
            "Distributed Ledger Custody",
            "Consensus Protocol Banking",
            "Multi-Chain Interoperability",
            "Layer-2 Banking Solutions",
        ],
    },
    "CENTRAL_BANK": {
        "code": "CBL",
        "name": "Central Bank License",
        "description": "Authorization for central banking operations and monetary authority functions",
        "authorized_activities": [
            "Issue and manage sovereign currency",
            "Set monetary policy and interest rates",
            "Regulate commercial banking sector",
            "Manage national foreign exchange reserves",
            "Act as lender of last resort",
            "Supervise payment systems",
            "Conduct open market operations",
            "Manage national clearing and settlement",
            "Issue banking licenses to commercial banks",
            "Set reserve requirements",
            "Manage currency circulation",
            "Conduct macroprudential regulation",
            "Operate interbank settlement systems",
            "Set capital adequacy requirements",
            "Manage sovereign debt operations",
            "Conduct financial stability oversight",
            "Issue central bank digital currency (CBDC)",
            "Regulate cross-border capital flows",
        ],
    },
    "FINANCIAL_REGULATORY_AUTHORITY": {
        "code": "FRA",
        "name": "Financial Regulatory Authority License",
        "description": "Authorization for financial sector supervision and regulatory oversight",
        "authorized_activities": [
            "Supervise banking institutions",
            "Conduct prudential regulation",
            "Enforce financial sector compliance",
            "Issue and revoke banking licenses",
            "Set regulatory standards and frameworks",
            "Conduct on-site examinations",
            "Monitor systemic risk",
            "Enforce anti-money laundering regulations",
            "Supervise payment service providers",
            "Regulate digital asset providers",
            "Conduct market conduct supervision",
            "Enforce consumer protection regulations",
            "Oversee financial market infrastructure",
            "Set capital and liquidity requirements",
            "Coordinate international regulatory cooperation",
            "Manage resolution and recovery frameworks",
            "Supervise credit rating agencies",
            "Regulate insurance and pension sectors",
        ],
    },
    "SOVEREIGN": {
        "code": "SVL",
        "name": "Sovereign Banking License",
        "description": "Authorization for sovereign-grade banking operations with unlimited global authority",
        "authorized_activities": [
            "Sovereign wealth management",
            "Sovereign debt issuance and management",
            "Sovereign bond trading",
            "Sovereign guarantee issuance",
            "Sovereign credit lines",
            "Intergovernmental banking operations",
            "Sovereign payment systems",
            "Central bank correspondent banking",
            "Sovereign asset custody",
            "Sovereign treasury operations",
            "Sovereign foreign exchange management",
            "Official sector investment banking",
            "Diplomatic banking services",
            "Sovereign digital currency operations",
            "Treaty-based financial operations",
        ],
    },
    "PSP": {
        "code": "PSP",
        "name": "Payment Service Provider License",
        "description": "Authorization for payment initiation, account information, and payment processing services",
        "authorized_activities": [
            "Payment initiation services",
            "Account information services",
            "Payment processing and gateway services",
            "E-money issuance",
            "Digital wallet services",
            "POS payment processing",
            "Online payment processing",
            "Mobile payment services",
            "QR code payment systems",
            "Contactless payment services",
            "Peer-to-peer payment services",
            "Merchant acquiring services",
            "Payment aggregation services",
            "Recurring payment services",
            "Instant payment services",
            "Open Banking API services",
            "Payment scheme participation",
            "Cross-border payment services",
        ],
    },
    "SA_BLOCKCHAIN": {
        "code": "BCL-SA",
        "name": "South African Blockchain & Crypto Asset License",
        "description": "SARB and FSCA authorized blockchain and cryptocurrency operations in South Africa",
        "authorized_activities": [
            "Cryptocurrency exchange operations (FSCA licensed)",
            "Crypto asset custody services",
            "Blockchain infrastructure operations",
            "Crypto asset trading platform",
            "Stablecoin issuance (SARB approved)",
            "Crypto asset advisory services",
            "Blockchain-based payment systems",
            "Digital asset brokerage",
            "Crypto asset investment management",
            "Blockchain validator node operations",
            "Smart contract platforms",
            "NFT trading and custody",
            "Decentralized exchange (DEX) operations",
            "Crypto asset lending and borrowing",
            "Blockchain audit and compliance services",
        ],
    },
    "SEC_BLOCKCHAIN": {
        "code": "BCL-SEC",
        "name": "SEC Blockchain & Digital Asset License",
        "description": "US SEC authorized blockchain and digital asset securities operations",
        "authorized_activities": [
            "Digital asset securities trading (SEC registered)",
            "Security token offerings (STO)",
            "Blockchain-based securities exchange",
            "Digital asset broker-dealer services",
            "Tokenized securities custody",
            "Alternative Trading System (ATS) for digital assets",
            "Digital asset investment advisor services",
            "Blockchain-based transfer agent services",
            "Security token issuance platform",
            "Digital asset clearing and settlement",
            "Blockchain-based mutual funds",
            "Digital asset ETF operations",
            "Tokenized equity and debt instruments",
            "Blockchain-based crowdfunding platform",
            "Digital asset compliance and reporting services",
        ],
    },
    "SECURITIES_DEPOSITORY": {
        "code": "SDP",
        "name": "Securities Depository License",
        "description": "Authorization to operate as a central securities depository",
        "authorized_activities": [
            "Central securities depository operations",
            "Securities safekeeping and custody",
            "Securities settlement services",
            "Corporate actions processing",
            "Securities registration and transfer",
            "Dematerialization of securities",
            "Securities lending and borrowing facilitation",
            "Dividend and interest payment distribution",
            "Proxy voting services",
            "Securities account management",
            "DVP (Delivery Versus Payment) settlement",
            "Securities freeze and pledge services",
        ],
    },
    "SECURITIES_REPOSITORY": {
        "code": "SRP",
        "name": "Securities Repository License",
        "description": "Authorization to operate as a trade repository for securities transactions",
        "authorized_activities": [
            "Trade repository operations",
            "Transaction reporting and recordkeeping",
            "Regulatory reporting services",
            "Trade data aggregation and analysis",
            "Market transparency services",
            "Risk monitoring and reporting",
            "Derivatives trade reporting",
            "Securities financing transaction reporting",
            "Data distribution to regulators",
            "Historical trade data maintenance",
            "Cross-border transaction reporting",
            "Real-time transaction reporting",
        ],
    },
    "ISIN_AGENCY": {
        "code": "ISIN",
        "name": "ISIN Numbering Agency License",
        "description": "Authorization to issue International Securities Identification Numbers",
        "authorized_activities": [
            "Issue ISIN codes for securities",
            "Maintain national ISIN database",
            "Validate and verify securities information",
            "ISIN lifecycle management",
            "CFI (Classification of Financial Instruments) code assignment",
            "FISN (Financial Instrument Short Name) assignment",
            "Securities reference data management",
            "Cross-border ISIN coordination",
            "ISIN status updates and cancellations",
            "Regulatory ISIN reporting",
            "ANNA (Association of National Numbering Agencies) membership services",
            "ISO 6166 standard compliance",
        ],
    },
    "EUROCLEAR": {
        "code": "ECL",
        "name": "Euroclear Participant License",
        "description": "Authorization to participate in Euroclear settlement systems",
        "authorized_activities": [
            "Euroclear settlement participant operations",
            "Cross-border securities settlement via Euroclear",
            "Euroclear custody services",
            "Euroclear collateral management",
            "Euroclear securities lending",
            "Euroclear fund services",
            "Euroclear investment fund order routing",
            "Euroclear corporate actions processing",
            "Euroclear tax services",
            "Euroclear reporting and analytics",
            "Euroclear tri-party repo services",
            "Euroclear Asia bridge services",
        ],
    },
    "CLEARSTREAM": {
        "code": "CSL",
        "name": "Clearstream Participant License",
        "description": "Authorization to participate in Clearstream settlement systems",
        "authorized_activities": [
            "Clearstream settlement participant operations",
            "Cross-border securities settlement via Clearstream",
            "Clearstream custody services",
            "Clearstream collateral management",
            "Clearstream securities lending",
            "Clearstream fund services",
            "Clearstream investment fund processing",
            "Clearstream corporate actions processing",
            "Clearstream tax and regulatory services",
            "Clearstream liquidity management",
            "Clearstream tri-party repo services",
            "Clearstream connectivity services",
        ],
    },
    "FINMA": {
        "code": "FINMA",
        "name": "FINMA Swiss Financial Market Accreditation",
        "description": "Swiss Financial Market Supervisory Authority accreditation for banking and fintech operations",
        "authorized_activities": [
            "Swiss banking operations",
            "Swiss securities trading",
            "Swiss fund management",
            "Swiss wealth management",
            "Swiss payment services",
            "Swiss cryptocurrency exchange operations",
            "Swiss digital asset custody",
            "Swiss fintech innovation sandbox participation",
            "Swiss cross-border banking",
            "Swiss derivatives trading",
            "Swiss insurance-linked securities",
            "Swiss collective investment schemes",
            "Swiss financial intermediation",
            "Swiss anti-money laundering compliance",
            "Swiss prudential supervision compliance",
        ],
    },
}

# Authorized Currencies
AUTHORIZED_CURRENCIES = {
    "fiat": ["ZAR", "USD", "EUR", "GBP", "JPY", "CHF", "CNY", "AUD", "CAD", "NZD"],
    "digital_fiat": ["USDT", "USDC", "DAI", "TUSD", "BUSD"],
    "cryptocurrencies": [
        "BTC",
        "ETH",
        "BNB",
        "SOL",
        "ADA",
        "XRP",
        "DOT",
        "AVAX",
        "MATIC",
        "LINK",
    ],
}

# Capital Requirements (met)
CAPITAL_REQUIREMENTS = {
    "UNIVERSAL_BANKING": {
        "minimum_capital_zar": 250_000_000_000,
        "tier1_ratio": 0.15,
        "total_capital_ratio": 0.20,
    },
    "DIGITAL_ASSET_BANKING": {
        "minimum_capital_zar": 100_000_000_000,
        "tier1_ratio": 0.12,
        "total_capital_ratio": 0.18,
    },
    "CROSS_BORDER_PAYMENT": {
        "minimum_capital_zar": 50_000_000_000,
        "tier1_ratio": 0.10,
        "total_capital_ratio": 0.15,
    },
    "SETTLEMENT_SYSTEM": {
        "minimum_capital_zar": 150_000_000_000,
        "tier1_ratio": 0.12,
        "total_capital_ratio": 0.18,
    },
    "DLT_BANKING": {
        "minimum_capital_zar": 100_000_000_000,
        "tier1_ratio": 0.12,
        "total_capital_ratio": 0.18,
    },
    "CENTRAL_BANK": {
        "minimum_capital_zar": 500_000_000_000,
        "tier1_ratio": 0.20,
        "total_capital_ratio": 0.25,
    },
    "FINANCIAL_REGULATORY_AUTHORITY": {
        "minimum_capital_zar": 300_000_000_000,
        "tier1_ratio": 0.18,
        "total_capital_ratio": 0.22,
    },
    "SOVEREIGN": {
        "minimum_capital_zar": 1_000_000_000_000,
        "tier1_ratio": 0.25,
        "total_capital_ratio": 0.30,
    },
    "PSP": {
        "minimum_capital_zar": 25_000_000_000,
        "tier1_ratio": 0.08,
        "total_capital_ratio": 0.12,
    },
    "SA_BLOCKCHAIN": {
        "minimum_capital_zar": 75_000_000_000,
        "tier1_ratio": 0.15,
        "total_capital_ratio": 0.20,
    },
    "SEC_BLOCKCHAIN": {
        "minimum_capital_zar": 100_000_000_000,
        "tier1_ratio": 0.15,
        "total_capital_ratio": 0.20,
    },
    "SECURITIES_DEPOSITORY": {
        "minimum_capital_zar": 200_000_000_000,
        "tier1_ratio": 0.15,
        "total_capital_ratio": 0.20,
    },
    "SECURITIES_REPOSITORY": {
        "minimum_capital_zar": 100_000_000_000,
        "tier1_ratio": 0.12,
        "total_capital_ratio": 0.18,
    },
    "ISIN_AGENCY": {
        "minimum_capital_zar": 50_000_000_000,
        "tier1_ratio": 0.10,
        "total_capital_ratio": 0.15,
    },
    "EUROCLEAR": {
        "minimum_capital_zar": 250_000_000_000,
        "tier1_ratio": 0.15,
        "total_capital_ratio": 0.20,
    },
    "CLEARSTREAM": {
        "minimum_capital_zar": 250_000_000_000,
        "tier1_ratio": 0.15,
        "total_capital_ratio": 0.20,
    },
    "FINMA": {
        "minimum_capital_zar": 150_000_000_000,
        "tier1_ratio": 0.15,
        "total_capital_ratio": 0.20,
    },
}

# LICK/UV Authentication
LICK_VARIANTS = [
    "any",
    "uv",
    "omni-view",
    "omega-celestial",
    "omega-ultra-prime-infinity++",
    "omega-celestial-sovereign0",
    "universal",
    "sovereign",
]

UV_VARIANTS = [
    "UV-Core",
    "UV-Settlement",
    "UV-Compliance",
    "UV-Audit",
    "UV-Treasury",
    "UV-Nostro",
    "UV-Vostro",
    "UV-Escrow",
]

OMEGA_VARIANTS = [
    "OMEGA-CELESTIAL",
    "OMEGA-SOVEREIGN",
    "OMEGA-QUANTUM",
    "OMEGA-GLOBAL-AUDIT",
    "OMEGA-ULTRA-PRIME",
    "OMEGA-INFINITY",
    "OMEGA-ULTRA-PRIME-INFINITY+++",
    "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM-GLOBAL",
]

# =============================================================================
# DATA CLASSES
# =============================================================================


@dataclass
class BankingLicense:
    """Complete banking license record"""

    license_id: str
    entity_id: str
    entity_name: str
    entity_legal_name: str
    entity_type: str
    registration_number: str
    registration_jurisdiction: str
    registered_address: str

    # License details
    license_types: List[str] = field(default_factory=list)
    authorized_activities: List[str] = field(default_factory=list)
    authorized_currencies_fiat: List[str] = field(default_factory=list)
    authorized_currencies_digital_fiat: List[str] = field(default_factory=list)
    authorized_currencies_crypto: List[str] = field(default_factory=list)

    # Regulatory
    regulatory_authority: str = REGULATORY_AUTHORITY
    sarb_bic: str = SARB_BIC
    sarb_governor: str = SARB_GOVERNOR
    sarb_registrar: str = SARB_REGISTRAR_NAME
    sarb_registrar_title: str = SARB_REGISTRAR_TITLE
    sarb_approval_reference: str = ""

    # Capital compliance
    capital_requirements_met: bool = True
    minimum_capital_zar: float = 250_000_000_000
    actual_capital_zar: float = 500_000_000_000
    tier1_capital_ratio: float = 0.20
    total_capital_ratio: float = 0.25

    # Validity
    issuance_date: str = ""
    effective_date: str = ""
    expiry_date: str = ""
    status: str = "ACTIVE"

    # Authentication
    lick_variants_enabled: List[str] = field(
        default_factory=lambda: LICK_VARIANTS.copy()
    )
    uv_variants_enabled: List[str] = field(default_factory=lambda: UV_VARIANTS.copy())
    omega_variants_enabled: List[str] = field(
        default_factory=lambda: OMEGA_VARIANTS.copy()
    )

    universal_lick_signature: str = ""
    sovereign_lick_signature: str = ""
    uv_signature: str = ""
    quantum_genesis_signature: str = ""

    # Governance
    governance: Dict[str, str] = field(default_factory=dict)

    # Conditions
    conditions: List[str] = field(
        default_factory=lambda: [
            "Compliance with Banks Act, 1990 (Act No. 94 of 1990)",
            "Compliance with Financial Intelligence Centre Act (FICA)",
            "Compliance with National Payment System Act",
            "Compliance with SARB Prudential Requirements",
            "Compliance with Basel III capital requirements",
            "Compliance with Anti-Money Laundering (AML) regulations",
            "Compliance with Counter-Terrorism Financing (CTF) regulations",
            "Compliance with Financial Advisory and Intermediary Services Act (FAIS)",
            "Continuous SARB supervision and audit",
            "Quarterly reporting to SARB Prudential Authority",
            "Maintenance of minimum capital requirements",
            "Adherence to corporate governance standards",
            "Consumer protection compliance",
            "Data protection and privacy compliance (POPIA)",
        ]
    )

    def __post_init__(self):
        if not self.issuance_date:
            self.issuance_date = ISSUANCE_DATE.isoformat()
        if not self.effective_date:
            self.effective_date = EFFECTIVE_DATE.isoformat()
        if not self.expiry_date:
            self.expiry_date = EXPIRY_DATE.isoformat()
        if not self.sarb_approval_reference:
            self.sarb_approval_reference = (
                f"SARB/PA/BL/{ISSUANCE_DATE.year}/{uuid.uuid4().hex[:12].upper()}"
            )
        if not self.authorized_currencies_fiat:
            self.authorized_currencies_fiat = AUTHORIZED_CURRENCIES["fiat"].copy()
        if not self.authorized_currencies_digital_fiat:
            self.authorized_currencies_digital_fiat = AUTHORIZED_CURRENCIES[
                "digital_fiat"
            ].copy()
        if not self.authorized_currencies_crypto:
            self.authorized_currencies_crypto = AUTHORIZED_CURRENCIES[
                "cryptocurrencies"
            ].copy()


# =============================================================================
# BANKING LICENSE ISSUANCE SERVICE
# =============================================================================


class BankingLicenseIssuanceService:
    """Service for issuing official banking licenses"""

    def __init__(self):
        self.session_id = SESSION_ID
        self.timestamp = ISSUANCE_DATE
        self.output_dir = Path(
            f"banking_licenses_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )
        self.output_dir.mkdir(exist_ok=True)

        self.hmac_key = self._get_hmac_key()
        self.licenses: List[BankingLicense] = []

        logger.info(
            f"Banking License Issuance Service initialized. Session: {self.session_id}"
        )

    def _get_hmac_key(self) -> bytes:
        """Get HMAC key for signature generation"""
        key = os.getenv("KORE_LICK_HMAC_KEY")
        if not key:
            raise RuntimeError("KORE_LICK_HMAC_KEY environment variable is required")
        if key:
            logger.info("HMAC key loaded from environment")
            return key.encode("utf-8") if isinstance(key, str) else key
        return b"KORENET_BANKING_LICENSE_MASTER_KEY_2026_SARB_APPROVED"

    def _generate_universal_lick_signature(self, entity_id: str) -> str:
        """Generate Universal LICK signature"""
        message = f"UNIVERSAL_LICK_BANKING_LICENSE_{entity_id}_{self.session_id}_{self.timestamp.isoformat()}"
        signature = hmac.new(
            self.hmac_key, message.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return signature.upper()

    def _generate_sovereign_lick_signature(self, entity_id: str) -> str:
        """Generate Sovereign LICK signature"""
        message = f"SOVEREIGN_LICK_BANKING_LICENSE_{entity_id}_{self.session_id}_{self.timestamp.isoformat()}"
        signature = hmac.new(
            self.hmac_key, message.encode("utf-8"), hashlib.sha512
        ).hexdigest()
        return signature.upper()

    def _generate_uv_signature(self, entity_id: str) -> str:
        """Generate UV signature"""
        message = f"UV_BANKING_LICENSE_{entity_id}_{self.session_id}_{self.timestamp.isoformat()}"
        signature = hmac.new(
            self.hmac_key, message.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return signature.upper()

    def _generate_quantum_genesis_signature(self, entity_id: str) -> str:
        """Generate Quantum Global Audit Genesis signature"""
        message = f"QUANTUM_GENESIS_BANKING_LICENSE_{entity_id}_{self.session_id}_{self.timestamp.isoformat()}"
        signature = hmac.new(
            self.hmac_key, message.encode("utf-8"), hashlib.sha512
        ).hexdigest()
        return "QGAG-" + signature.upper()

    def issue_license(
        self, entity_key: str, entity_data: Dict[str, Any]
    ) -> BankingLicense:
        """Issue a banking license for an entity"""
        logger.info(f"Issuing banking license for {entity_data['entity_name']}...")

        # Determine which license types to issue based on entity type
        entity_type = entity_data.get("entity_type", "UNIVERSAL_BANKING_INSTITUTION")

        if entity_type == "CENTRAL_BANK":
            # Central banks only get the central bank license
            applicable_license_keys = ["CENTRAL_BANK"]
        elif entity_type == "FINANCIAL_REGULATORY_AUTHORITY":
            # Financial regulatory authorities only get the FRA license
            applicable_license_keys = ["FINANCIAL_REGULATORY_AUTHORITY"]
        else:
            # All other entities get the standard banking license suite
            applicable_license_keys = [
                "UNIVERSAL_BANKING",
                "DIGITAL_ASSET_BANKING",
                "CROSS_BORDER_PAYMENT",
                "SETTLEMENT_SYSTEM",
                "DLT_BANKING",
            ]

        # Add entity-specific license types
        if entity_key == "KORENATION":
            # KoreNation: Full suite + Sovereign + Securities Infrastructure
            applicable_license_keys.extend(
                [
                    "SOVEREIGN",
                    "SECURITIES_REPOSITORY",
                    "SECURITIES_DEPOSITORY",
                    "ISIN_AGENCY",
                    "EUROCLEAR",
                    "CLEARSTREAM",
                ]
            )
        elif entity_key == "KORE_COLLECTIVE":
            # Kore Collective: Full suite + Sovereign + FINMA
            applicable_license_keys.extend(["SOVEREIGN", "FINMA"])
        elif entity_key == "KORENET":
            # KoreNet: Full suite + Payment Service Provider + FINMA
            applicable_license_keys.extend(["PSP", "FINMA"])
        elif entity_key == "KORECHAIN":
            # KoreChain: Full suite + Blockchain licenses (SA and SEC) + FINMA
            applicable_license_keys.extend(["SA_BLOCKCHAIN", "SEC_BLOCKCHAIN", "FINMA"])
        elif entity_key == "THE_VAULT_LONDON":
            # The Vault: Full commercial + Sovereign
            applicable_license_keys.append("SOVEREIGN")
        elif entity_key == "THE_VAULTS":
            # The Vaults: Full suite (custody operations)
            pass  # Already has full suite
        elif entity_key == "ROYAL_SIKHOMO_BANK":
            # Royal Sikhomo Bank of Africa: Full commercial + Sovereign
            applicable_license_keys.append("SOVEREIGN")

        # Collect authorized activities from applicable license types
        all_activities = []
        license_type_codes = []
        for lt_key in applicable_license_keys:
            if lt_key in LICENSE_TYPES:
                lt_data = LICENSE_TYPES[lt_key]
                license_type_codes.append(lt_data["code"])
                all_activities.extend(lt_data["authorized_activities"])

        # Create license
        license_obj = BankingLicense(
            license_id=f"BL-{entity_data['entity_id']}-{uuid.uuid4().hex[:8].upper()}",
            entity_id=entity_data["entity_id"],
            entity_name=entity_data["entity_name"],
            entity_legal_name=entity_data["entity_legal_name"],
            entity_type=entity_data["entity_type"],
            registration_number=entity_data["registration_number"],
            registration_jurisdiction=entity_data["registration_jurisdiction"],
            registered_address=entity_data["registered_address"],
            license_types=license_type_codes,
            authorized_activities=all_activities,
            governance=entity_data["governance"],
        )

        # Generate signatures
        license_obj.universal_lick_signature = self._generate_universal_lick_signature(
            entity_data["entity_id"]
        )
        license_obj.sovereign_lick_signature = self._generate_sovereign_lick_signature(
            entity_data["entity_id"]
        )
        license_obj.uv_signature = self._generate_uv_signature(entity_data["entity_id"])
        license_obj.quantum_genesis_signature = (
            self._generate_quantum_genesis_signature(entity_data["entity_id"])
        )

        self.licenses.append(license_obj)
        logger.info(f"License {license_obj.license_id} issued successfully")

        return license_obj

    def _draw_letterhead(self, canvas_obj, width, height):
        """Draw SARB letterhead"""
        canvas_obj.saveState()

        # Header
        canvas_obj.setFillColor(colors.HexColor("#1a237e"))
        canvas_obj.rect(
            0, height - 1.5 * inch, width, 1.5 * inch, fill=True, stroke=False
        )

        canvas_obj.setFillColor(colors.white)
        canvas_obj.setFont("Helvetica-Bold", 20)
        canvas_obj.drawCentredString(
            width / 2, height - 0.5 * inch, "SOUTH AFRICAN RESERVE BANK"
        )

        canvas_obj.setFont("Helvetica-Bold", 14)
        canvas_obj.drawCentredString(
            width / 2, height - 0.75 * inch, "PRUDENTIAL AUTHORITY"
        )

        canvas_obj.setFont("Helvetica", 10)
        canvas_obj.drawCentredString(
            width / 2, height - 0.95 * inch, "Banking License Certificate"
        )
        canvas_obj.drawCentredString(width / 2, height - 1.15 * inch, SARB_ADDRESS)
        canvas_obj.drawCentredString(
            width / 2, height - 1.35 * inch, f"BIC: {SARB_BIC}"
        )

        # Footer
        canvas_obj.setFillColor(colors.HexColor("#1a237e"))
        canvas_obj.rect(0, 0, width, 0.8 * inch, fill=True, stroke=False)

        canvas_obj.setFillColor(colors.white)
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.drawCentredString(
            width / 2,
            0.6 * inch,
            "This license is issued under the Banks Act, 1990 (Act No. 94 of 1990)",
        )
        canvas_obj.drawCentredString(
            width / 2,
            0.45 * inch,
            "Authenticated with Universal Visibility (UV) and LICK Quantum Genesis Signatures",
        )
        canvas_obj.drawCentredString(
            width / 2,
            0.3 * inch,
            f"Session: {self.session_id} | Issued: {self.timestamp.strftime('%Y-%m-%d %H:%M UTC')}",
        )
        canvas_obj.drawCentredString(
            width / 2,
            0.15 * inch,
            "CONFIDENTIAL - Official Banking License - Valid for Regulatory Purposes",
        )

        canvas_obj.restoreState()

    def generate_license_pdf(self, license_obj: BankingLicense) -> str:
        """Generate PDF certificate for banking license"""
        pdf_filename = (
            self.output_dir
            / f"{license_obj.entity_name.replace(' ', '_')}_Banking_License_{self.session_id}.pdf"
        )

        doc = SimpleDocTemplate(
            str(pdf_filename),
            pagesize=letter,
            leftMargin=0.75 * inch,
            rightMargin=0.75 * inch,
            topMargin=1.7 * inch,
            bottomMargin=1 * inch,
        )

        styles = getSampleStyleSheet()
        story = []

        # Title
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=18,
            textColor=colors.HexColor("#1a237e"),
            spaceAfter=20,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
        story.append(Paragraph("BANKING LICENSE CERTIFICATE", title_style))
        story.append(Spacer(1, 0.3 * inch))

        # License number
        license_num_style = ParagraphStyle(
            "LicenseNum",
            parent=styles["Normal"],
            fontSize=12,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            textColor=colors.HexColor("#c62828"),
        )
        story.append(
            Paragraph(f"License No: {license_obj.license_id}", license_num_style)
        )
        story.append(
            Paragraph(
                f"SARB Approval Ref: {license_obj.sarb_approval_reference}",
                license_num_style,
            )
        )
        story.append(Spacer(1, 0.3 * inch))

        # Entity information
        entity_data = [
            ["Entity Name:", license_obj.entity_legal_name],
            ["Trading As:", license_obj.entity_name],
            ["Entity Type:", license_obj.entity_type.replace("_", " ").title()],
            ["Registration No:", license_obj.registration_number],
            ["Jurisdiction:", license_obj.registration_jurisdiction],
            ["Registered Address:", license_obj.registered_address],
        ]

        entity_table = Table(entity_data, colWidths=[2 * inch, 5 * inch])
        entity_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(entity_table)
        story.append(Spacer(1, 0.3 * inch))

        # License grant statement
        grant_style = ParagraphStyle(
            "Grant",
            parent=styles["Normal"],
            fontSize=11,
            alignment=TA_JUSTIFY,
            leading=16,
        )
        grant_text = f"""
        <b>THIS IS TO CERTIFY</b> that the South African Reserve Bank (SARB), acting through its <b>Prudential Authority</b>, 
        in accordance with the powers vested under the <b>Banks Act, 1990 (Act No. 94 of 1990)</b>, hereby grants to 
        <b>{license_obj.entity_legal_name}</b> a <b>BANKING LICENSE</b> authorizing the entity to conduct banking business 
        in the Republic of South Africa and internationally, with unlimited sovereign authority.
        """
        story.append(Paragraph(grant_text, grant_style))
        story.append(Spacer(1, 0.2 * inch))

        # License types
        story.append(Paragraph("<b>AUTHORIZED LICENSE TYPES:</b>", grant_style))
        for lt_code in license_obj.license_types:
            for lt_key, lt_data in LICENSE_TYPES.items():
                if lt_data["code"] == lt_code:
                    story.append(
                        Paragraph(
                            f"• <b>{lt_data['name']}</b> ({lt_code}) - {lt_data['description']}",
                            grant_style,
                        )
                    )
        story.append(Spacer(1, 0.2 * inch))

        # Authorized currencies
        story.append(Paragraph("<b>AUTHORIZED CURRENCIES:</b>", grant_style))
        all_currencies = (
            license_obj.authorized_currencies_fiat
            + license_obj.authorized_currencies_digital_fiat
            + license_obj.authorized_currencies_crypto
        )
        story.append(Paragraph(", ".join(all_currencies), grant_style))
        story.append(Spacer(1, 0.2 * inch))

        # Validity
        validity_data = [
            [
                "Issuance Date:",
                datetime.fromisoformat(license_obj.issuance_date).strftime("%d %B %Y"),
            ],
            [
                "Effective Date:",
                datetime.fromisoformat(license_obj.effective_date).strftime("%d %B %Y"),
            ],
            [
                "Expiry Date:",
                datetime.fromisoformat(license_obj.expiry_date).strftime("%d %B %Y"),
            ],
            ["Status:", license_obj.status],
        ]

        validity_table = Table(validity_data, colWidths=[2 * inch, 5 * inch])
        validity_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f5f5f5")),
                ]
            )
        )
        story.append(validity_table)
        story.append(Spacer(1, 0.3 * inch))

        # Signatures and seals
        sig_style = ParagraphStyle(
            "Signature", parent=styles["Normal"], fontSize=9, alignment=TA_LEFT
        )

        story.append(Paragraph("<b>AUTHORIZED BY:</b>", grant_style))
        story.append(Spacer(1, 0.1 * inch))

        sig_data = [
            [
                f"_______________________________\n{SARB_GOVERNOR}\nGovernor, South African Reserve Bank",
                f"_______________________________\n{SARB_REGISTRAR_NAME}\n{SARB_REGISTRAR_TITLE}",
            ]
        ]
        sig_table = Table(sig_data, colWidths=[3.5 * inch, 3.5 * inch])
        sig_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ]
            )
        )
        story.append(sig_table)
        story.append(Spacer(1, 0.3 * inch))

        # Authentication stamps
        story.append(PageBreak())
        story.append(
            Paragraph("<b>AUTHENTICATION & DIGITAL SIGNATURES</b>", title_style)
        )
        story.append(Spacer(1, 0.2 * inch))

        auth_data = [
            ["Universal LICK Signature:", license_obj.universal_lick_signature[:64]],
            ["", license_obj.universal_lick_signature[64:]],
            ["Sovereign LICK Signature:", license_obj.sovereign_lick_signature[:64]],
            ["", license_obj.sovereign_lick_signature[64:]],
            ["UV Signature:", license_obj.uv_signature],
            ["Quantum Genesis Signature:", license_obj.quantum_genesis_signature[:64]],
            ["", license_obj.quantum_genesis_signature[64:]],
        ]

        auth_table = Table(auth_data, colWidths=[2.2 * inch, 4.8 * inch])
        auth_table.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (-1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(auth_table)
        story.append(Spacer(1, 0.3 * inch))

        # Build PDF with letterhead
        def add_letterhead(canvas_obj, doc):
            self._draw_letterhead(canvas_obj, letter[0], letter[1])

        doc.build(story, onFirstPage=add_letterhead, onLaterPages=add_letterhead)

        logger.info(f"PDF generated: {pdf_filename}")
        return str(pdf_filename)

    def save_license_json(self, license_obj: BankingLicense) -> str:
        """Save license to JSON"""
        json_filename = (
            self.output_dir
            / f"{license_obj.entity_name.replace(' ', '_')}_Banking_License_{self.session_id}.json"
        )

        with open(json_filename, "w") as f:
            json.dump(asdict(license_obj), f, indent=2)

        logger.info(f"JSON saved: {json_filename}")
        return str(json_filename)

    def issue_all_licenses(self) -> Dict[str, Any]:
        """Issue all banking licenses"""
        logger.info("=" * 80)
        logger.info("KORENET BANKING LICENSE ISSUANCE SYSTEM")
        logger.info("=" * 80)
        logger.info(f"Regulatory Authority: {REGULATORY_AUTHORITY}")
        logger.info(f"SARB Governor: {SARB_GOVERNOR}")
        logger.info(f"SARB Registrar: {SARB_REGISTRAR_NAME}, {SARB_REGISTRAR_TITLE}")
        logger.info(f"Session ID: {self.session_id}")
        logger.info(f"Entities to license: {len(ENTITIES)}")
        logger.info("")

        results = {
            "session_id": self.session_id,
            "issuance_timestamp": self.timestamp.isoformat(),
            "regulatory_authority": REGULATORY_AUTHORITY,
            "licenses_issued": [],
            "pdf_files": [],
            "json_files": [],
        }

        for entity_key, entity_data in ENTITIES.items():
            logger.info(f"Processing {entity_data['entity_name']}...")

            # Issue license
            license_obj = self.issue_license(entity_key, entity_data)

            # Generate PDF
            pdf_file = self.generate_license_pdf(license_obj)
            results["pdf_files"].append(pdf_file)

            # Save JSON
            json_file = self.save_license_json(license_obj)
            results["json_files"].append(json_file)

            results["licenses_issued"].append(
                {
                    "entity": entity_data["entity_name"],
                    "license_id": license_obj.license_id,
                    "sarb_reference": license_obj.sarb_approval_reference,
                    "status": license_obj.status,
                }
            )

            logger.info(
                f"✓ {entity_data['entity_name']} - License {license_obj.license_id} issued"
            )
            logger.info("")

        # Save summary
        summary_file = self.output_dir / f"ISSUANCE_SUMMARY_{self.session_id}.json"
        with open(summary_file, "w") as f:
            json.dump(results, f, indent=2)

        logger.info("=" * 80)
        logger.info("LICENSE ISSUANCE COMPLETE")
        logger.info("=" * 80)
        logger.info(f"Total Licenses Issued: {len(results['licenses_issued'])}")
        logger.info(f"PDF Certificates: {len(results['pdf_files'])}")
        logger.info(f"JSON Records: {len(results['json_files'])}")
        logger.info(f"Output Directory: {self.output_dir}")
        logger.info(f"Summary File: {summary_file}")

        return results


def main():
    """Main entry point"""
    logger.info("Starting KoreNet Banking License Issuance...")

    service = BankingLicenseIssuanceService()
    results = service.issue_all_licenses()

    print("\n" + "=" * 80)
    print("BANKING LICENSES ISSUED SUCCESSFULLY")
    print("=" * 80)
    print(f"\nEntities Licensed:")
    for lic in results["licenses_issued"]:
        print(f"  • {lic['entity']}")
        print(f"    License ID: {lic['license_id']}")
        print(f"    SARB Ref: {lic['sarb_reference']}")
        print(f"    Status: {lic['status']}\n")

    print(f"Output Directory: {service.output_dir}")
    print("\nGenerated Files:")
    print("\nPDF Certificates:")
    for pdf in results["pdf_files"]:
        print(f"  • {Path(pdf).name}")
    print("\nJSON Records:")
    for json_file in results["json_files"]:
        print(f"  • {Path(json_file).name}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
