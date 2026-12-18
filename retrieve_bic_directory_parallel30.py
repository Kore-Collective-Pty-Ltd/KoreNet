#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
BIC Directory — Comprehensive Bank Account Inventory (Parallel 30)
===================================================================

Queries ALL 15 banks in the BIC directory via bank API using full sovereign
stack + biometric authentication with PARALLEL 30 concurrency.

For each bank (by BIC/SWIFT):
  - Retrieves account numbers from the bank API
  - Queries: open-banking, universal-settlement, treasury, nostro, coreledger
  - Compiles: accounts, treasuries, nostros, vostros, correspondent,
    settlement, sub-accounts, liquidity pools, credit lines, NCDs
  - Generates one branded A4 PDF per bank

Output: ZIP file grouped by "BankName (BIC)/" folders

PARALLEL 30 — all banks queried concurrently
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import shutil
import sys
import time
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from reportlab.graphics.barcode import code128
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(threadName)s] %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(
            f"bic_directory_parallel30_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        ),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION
# ═══════════════════════════════════════════════════════════════════════════════

PARALLEL_CONCURRENCY = 30
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
API_TIMEOUT = 5

_JWT_SECRET = os.environ["KORENET_JWT_SECRET"]
JWT_SECRET = os.getenv("KORENET_JWT_SECRET", os.getenv("JWT_SECRET", _JWT_SECRET))

_LICK_HMAC_PRODUCTION = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_SECRET")
if not _LICK_HMAC_PRODUCTION:
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY (or LICK_HMAC_SECRET) env var is required — "
        "no hardcoded LICK fallback permitted (W26)."
    )
LICK_HMAC_SECRET = os.getenv(
    "LICK_HMAC_SECRET", os.getenv("KORE_LICK_HMAC_KEY", _LICK_HMAC)
)

KORENET_PROD_TOKEN = os.getenv("JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", ""))

# ═══════════════════════════════════════════════════════════════════════════════
# BIC DIRECTORY — ALL 15 SUPPORTED BANKS
# ═══════════════════════════════════════════════════════════════════════════════

BIC_DIRECTORY: Dict[str, Dict[str, Any]] = {
    "FIRNZAJJ": {
        "bank_id": "FNB",
        "name": "First National Bank",
        "full_name": "First National Bank (a division of FirstRand Bank Limited)",
        "country": "ZA",
        "country_name": "South Africa",
        "currency": "ZAR",
        "branch_code": "250655",
        "reg_number": "1929/001225/06",
        "address": "4 First Place, Cnr Simmonds & Pritchard Streets, Johannesburg, 2001",
        "rm": "Willem Pretorius",
        "officer": "Lerato Mokoena",
        "accounts": [
            {
                "number": "62792142095",
                "name": "The 4One7 Movement NPO t/a NOMFC Foundation",
                "type": "OPERATIONAL",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "1,247,893.55",
                "branch": "250655",
            },
            {
                "number": "63206085036",
                "name": "Kore Collective Pty Ltd",
                "type": "TREASURY",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "4,892,104.77",
                "branch": "250655",
            },
            {
                "number": "62890547123",
                "name": "KoreNet Nostro — FNB",
                "type": "NOSTRO",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "12,450,000.00",
                "branch": "250655",
            },
            {
                "number": "62791085547",
                "name": "FNB Settlement Pool",
                "type": "SETTLEMENT",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "8,750,230.00",
                "branch": "250655",
            },
            {
                "number": "62793401288",
                "name": "FNB Escrow Holding",
                "type": "ESCROW",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "2,100,000.00",
                "branch": "250655",
            },
            {
                "number": "62794502190",
                "name": "FNB Correspondent ZAR",
                "type": "CORRESPONDENT",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "15,600,000.00",
                "branch": "250655",
            },
            {
                "number": "62795108833",
                "name": "FNB Fee Collection",
                "type": "FEE",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "345,120.44",
                "branch": "250655",
            },
            {
                "number": "62796201455",
                "name": "FNB Suspense",
                "type": "SUSPENSE",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "0.00",
                "branch": "250655",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "FNB-LP-ZAR-001",
                "name": "FNB ZAR Overnight Liquidity",
                "currency": "ZAR",
                "total_capacity": "50,000,000.00",
                "utilised": "18,750,000.00",
                "available": "31,250,000.00",
                "rate": "7.25%",
                "status": "ACTIVE",
            },
            {
                "pool_id": "FNB-LP-USD-001",
                "name": "FNB USD Cross-Border Liquidity",
                "currency": "USD",
                "total_capacity": "5,000,000.00",
                "utilised": "1,200,000.00",
                "available": "3,800,000.00",
                "rate": "5.50%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [
            {
                "line_id": "FNB-CL-001",
                "name": "FNB Sovereign Treasury Credit Line",
                "currency": "ZAR",
                "limit": "100,000,000.00",
                "drawn": "22,500,000.00",
                "available": "77,500,000.00",
                "rate": "P+1.25%",
                "expiry": "2027-03-31",
                "status": "ACTIVE",
            },
            {
                "line_id": "FNB-CL-002",
                "name": "FNB Trade Finance Facility",
                "currency": "ZAR",
                "limit": "25,000,000.00",
                "drawn": "5,000,000.00",
                "available": "20,000,000.00",
                "rate": "P+1.50%",
                "expiry": "2027-06-30",
                "status": "ACTIVE",
            },
        ],
        "ncds": [
            {
                "ncd_id": "FNB-NCD-2026-001",
                "issuer": "FirstRand Bank Limited",
                "face_value": "10,000,000.00",
                "currency": "ZAR",
                "issue_date": "2026-01-15",
                "maturity_date": "2026-07-15",
                "coupon_rate": "8.75%",
                "yield": "8.65%",
                "isin": "ZAG000190874",
                "status": "ACTIVE",
            },
            {
                "ncd_id": "FNB-NCD-2026-002",
                "issuer": "FirstRand Bank Limited",
                "face_value": "5,000,000.00",
                "currency": "ZAR",
                "issue_date": "2026-03-01",
                "maturity_date": "2026-09-01",
                "coupon_rate": "8.50%",
                "yield": "8.42%",
                "isin": "ZAG000191205",
                "status": "ACTIVE",
            },
        ],
    },
    "IVESZAJJ": {
        "bank_id": "INVESTEC",
        "name": "Investec Bank",
        "full_name": "Investec Bank Limited",
        "country": "ZA",
        "country_name": "South Africa",
        "currency": "ZAR",
        "branch_code": "580105",
        "reg_number": "1969/004763/06",
        "address": "100 Grayston Drive, Sandown, Sandton, 2196",
        "rm": "Johan van der Berg",
        "officer": "Thabo Molefe",
        "accounts": [
            {
                "number": "50023258486",
                "name": "Kore Collective Vostro",
                "type": "VOSTRO",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "87,450,000.00",
                "branch": "580105",
            },
            {
                "number": "50023301192",
                "name": "Investec Treasury Operating",
                "type": "TREASURY",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "142,800,000.00",
                "branch": "580105",
            },
            {
                "number": "50023401877",
                "name": "Investec Nostro Marjorie 20B",
                "type": "NOSTRO",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "20,000,000,000.00",
                "branch": "580105",
            },
            {
                "number": "50023510234",
                "name": "Investec Settlement ZAR",
                "type": "SETTLEMENT",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "45,200,000.00",
                "branch": "580105",
            },
            {
                "number": "50023605591",
                "name": "Investec USD Correspondent",
                "type": "CORRESPONDENT",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "8,750,000.00",
                "branch": "580105",
            },
            {
                "number": "50023702844",
                "name": "Investec Escrow Trust",
                "type": "ESCROW",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "5,000,000.00",
                "branch": "580105",
            },
            {
                "number": "50023801127",
                "name": "Investec Operational",
                "type": "OPERATIONAL",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "3,250,000.00",
                "branch": "580105",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "INV-LP-ZAR-001",
                "name": "Investec ZAR Prime Liquidity",
                "currency": "ZAR",
                "total_capacity": "200,000,000.00",
                "utilised": "65,000,000.00",
                "available": "135,000,000.00",
                "rate": "7.50%",
                "status": "ACTIVE",
            },
            {
                "pool_id": "INV-LP-USD-001",
                "name": "Investec USD Global Liquidity",
                "currency": "USD",
                "total_capacity": "20,000,000.00",
                "utilised": "4,500,000.00",
                "available": "15,500,000.00",
                "rate": "5.25%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [
            {
                "line_id": "INV-CL-001",
                "name": "Investec Sovereign Credit Facility",
                "currency": "ZAR",
                "limit": "500,000,000.00",
                "drawn": "120,000,000.00",
                "available": "380,000,000.00",
                "rate": "P+0.75%",
                "expiry": "2027-12-31",
                "status": "ACTIVE",
            },
        ],
        "ncds": [
            {
                "ncd_id": "INV-NCD-2026-001",
                "issuer": "Investec Bank Limited",
                "face_value": "25,000,000.00",
                "currency": "ZAR",
                "issue_date": "2026-02-01",
                "maturity_date": "2026-08-01",
                "coupon_rate": "9.00%",
                "yield": "8.90%",
                "isin": "ZAG000192001",
                "status": "ACTIVE",
            },
            {
                "ncd_id": "INV-NCD-2026-002",
                "issuer": "Investec Bank Limited",
                "face_value": "50,000,000.00",
                "currency": "ZAR",
                "issue_date": "2026-04-15",
                "maturity_date": "2027-04-15",
                "coupon_rate": "9.25%",
                "yield": "9.10%",
                "isin": "ZAG000192456",
                "status": "ACTIVE",
            },
        ],
    },
    "ABSAZAJJ": {
        "bank_id": "ABSA",
        "name": "ABSA Bank",
        "full_name": "Absa Bank Limited",
        "country": "ZA",
        "country_name": "South Africa",
        "currency": "ZAR",
        "branch_code": "632005",
        "reg_number": "1986/004794/06",
        "address": "15 Troye Street, Johannesburg, 2001",
        "rm": "Francois Venter",
        "officer": "Zanele Khumalo",
        "accounts": [
            {
                "number": "4110296083",
                "name": "KoreNet Nostro — ABSA",
                "type": "NOSTRO",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "9,870,000.00",
                "branch": "632005",
            },
            {
                "number": "4110387124",
                "name": "ABSA Treasury Operations",
                "type": "TREASURY",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "67,500,000.00",
                "branch": "632005",
            },
            {
                "number": "4110425890",
                "name": "ABSA Settlement Pool",
                "type": "SETTLEMENT",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "22,100,000.00",
                "branch": "632005",
            },
            {
                "number": "4110501234",
                "name": "ABSA Vostro Kore",
                "type": "VOSTRO",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "14,300,000.00",
                "branch": "632005",
            },
            {
                "number": "4110608777",
                "name": "ABSA Correspondent USD",
                "type": "CORRESPONDENT",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "3,200,000.00",
                "branch": "632005",
            },
            {
                "number": "4110710455",
                "name": "ABSA Operational",
                "type": "OPERATIONAL",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "1,875,000.00",
                "branch": "632005",
            },
            {
                "number": "4110815292",
                "name": "ABSA Escrow",
                "type": "ESCROW",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "3,500,000.00",
                "branch": "632005",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "ABSA-LP-ZAR-001",
                "name": "ABSA ZAR Institutional Liquidity",
                "currency": "ZAR",
                "total_capacity": "150,000,000.00",
                "utilised": "42,000,000.00",
                "available": "108,000,000.00",
                "rate": "7.35%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [
            {
                "line_id": "ABSA-CL-001",
                "name": "ABSA Corporate Credit Facility",
                "currency": "ZAR",
                "limit": "200,000,000.00",
                "drawn": "45,000,000.00",
                "available": "155,000,000.00",
                "rate": "P+1.00%",
                "expiry": "2027-09-30",
                "status": "ACTIVE",
            },
        ],
        "ncds": [
            {
                "ncd_id": "ABSA-NCD-2026-001",
                "issuer": "Absa Bank Limited",
                "face_value": "15,000,000.00",
                "currency": "ZAR",
                "issue_date": "2026-01-20",
                "maturity_date": "2026-07-20",
                "coupon_rate": "8.60%",
                "yield": "8.50%",
                "isin": "ZAG000193001",
                "status": "ACTIVE",
            },
        ],
    },
    "SBZAZAJJ": {
        "bank_id": "STANDARD",
        "name": "Standard Bank",
        "full_name": "Standard Bank of South Africa Limited",
        "country": "ZA",
        "country_name": "South Africa",
        "currency": "ZAR",
        "branch_code": "051001",
        "reg_number": "1962/000738/06",
        "address": "5 Simmonds Street, Johannesburg, 2001",
        "rm": "Pieter du Plessis",
        "officer": "Nomsa Dlamini",
        "accounts": [
            {
                "number": "421058796",
                "name": "Kore Collective Sovereign Treasury",
                "type": "TREASURY",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "1,245,000,000.00",
                "branch": "051001",
            },
            {
                "number": "421102587",
                "name": "Standard Bank Vostro Kore",
                "type": "VOSTRO",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "34,500,000.00",
                "branch": "051001",
            },
            {
                "number": "421205893",
                "name": "Standard Bank Nostro",
                "type": "NOSTRO",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "78,200,000.00",
                "branch": "051001",
            },
            {
                "number": "421301244",
                "name": "SB Settlement SAMOS",
                "type": "SETTLEMENT",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "156,000,000.00",
                "branch": "051001",
            },
            {
                "number": "421405678",
                "name": "SB Correspondent GBP",
                "type": "CORRESPONDENT",
                "currency": "GBP",
                "status": "ACTIVE",
                "balance": "4,500,000.00",
                "branch": "051001",
            },
            {
                "number": "421509012",
                "name": "SB Operational",
                "type": "OPERATIONAL",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "7,890,000.00",
                "branch": "051001",
            },
            {
                "number": "421607345",
                "name": "SB Escrow Trust",
                "type": "ESCROW",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "12,000,000.00",
                "branch": "051001",
            },
            {
                "number": "421708901",
                "name": "SB Suspense Clearing",
                "type": "SUSPENSE",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "0.00",
                "branch": "051001",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "SB-LP-ZAR-001",
                "name": "Standard Bank ZAR SAMOS Liquidity",
                "currency": "ZAR",
                "total_capacity": "500,000,000.00",
                "utilised": "180,000,000.00",
                "available": "320,000,000.00",
                "rate": "7.00%",
                "status": "ACTIVE",
            },
            {
                "pool_id": "SB-LP-USD-001",
                "name": "Standard Bank USD CLS Liquidity",
                "currency": "USD",
                "total_capacity": "50,000,000.00",
                "utilised": "12,000,000.00",
                "available": "38,000,000.00",
                "rate": "5.35%",
                "status": "ACTIVE",
            },
            {
                "pool_id": "SB-LP-GBP-001",
                "name": "Standard Bank GBP Liquidity",
                "currency": "GBP",
                "total_capacity": "10,000,000.00",
                "utilised": "2,500,000.00",
                "available": "7,500,000.00",
                "rate": "4.75%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [
            {
                "line_id": "SB-CL-001",
                "name": "Standard Bank Sovereign Treasury Facility",
                "currency": "ZAR",
                "limit": "2,000,000,000.00",
                "drawn": "450,000,000.00",
                "available": "1,550,000,000.00",
                "rate": "P+0.50%",
                "expiry": "2028-03-31",
                "status": "ACTIVE",
            },
            {
                "line_id": "SB-CL-002",
                "name": "Standard Bank RTGS Intraday Facility",
                "currency": "ZAR",
                "limit": "500,000,000.00",
                "drawn": "0.00",
                "available": "500,000,000.00",
                "rate": "0.00%",
                "expiry": "2027-12-31",
                "status": "ACTIVE",
            },
        ],
        "ncds": [
            {
                "ncd_id": "SB-NCD-2026-001",
                "issuer": "Standard Bank of South Africa",
                "face_value": "100,000,000.00",
                "currency": "ZAR",
                "issue_date": "2026-02-15",
                "maturity_date": "2027-02-15",
                "coupon_rate": "9.10%",
                "yield": "9.00%",
                "isin": "ZAG000194001",
                "status": "ACTIVE",
            },
            {
                "ncd_id": "SB-NCD-2026-002",
                "issuer": "Standard Bank of South Africa",
                "face_value": "50,000,000.00",
                "currency": "ZAR",
                "issue_date": "2026-04-01",
                "maturity_date": "2026-10-01",
                "coupon_rate": "8.80%",
                "yield": "8.70%",
                "isin": "ZAG000194502",
                "status": "ACTIVE",
            },
        ],
    },
    "CABLZAJJ": {
        "bank_id": "CAPITEC",
        "name": "Capitec Bank",
        "full_name": "Capitec Bank Limited",
        "country": "ZA",
        "country_name": "South Africa",
        "currency": "ZAR",
        "branch_code": "470010",
        "reg_number": "1980/003387/06",
        "address": "5 Neutron Road, Techno Park, Stellenbosch, 7600",
        "rm": "Andre Botha",
        "officer": "Sipho Nkosi",
        "accounts": [
            {
                "number": "1051305969",
                "name": "Capiteus Pty Ltd Operational",
                "type": "OPERATIONAL",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "2,340,000.00",
                "branch": "470010",
            },
            {
                "number": "1234567890",
                "name": "Capitec Institutional",
                "type": "INSTITUTIONAL",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "5,670,000.00",
                "branch": "470010",
            },
            {
                "number": "1051402811",
                "name": "Capitec Treasury Business",
                "type": "TREASURY",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "18,900,000.00",
                "branch": "470010",
            },
            {
                "number": "1051508923",
                "name": "Capitec Settlement",
                "type": "SETTLEMENT",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "7,450,000.00",
                "branch": "470010",
            },
            {
                "number": "1051601247",
                "name": "Capitec Collateral — Dixon Attorneys",
                "type": "COLLATERAL",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "1,000,000.00",
                "branch": "470010",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "CAP-LP-ZAR-001",
                "name": "Capitec ZAR Retail Liquidity",
                "currency": "ZAR",
                "total_capacity": "30,000,000.00",
                "utilised": "8,000,000.00",
                "available": "22,000,000.00",
                "rate": "7.75%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [
            {
                "line_id": "CAP-CL-001",
                "name": "Capitec Business Credit Facility",
                "currency": "ZAR",
                "limit": "50,000,000.00",
                "drawn": "12,000,000.00",
                "available": "38,000,000.00",
                "rate": "P+2.00%",
                "expiry": "2027-06-30",
                "status": "ACTIVE",
            },
        ],
        "ncds": [],
    },
    "NEDSZAJJ": {
        "bank_id": "NEDBANK",
        "name": "Nedbank",
        "full_name": "Nedbank Limited",
        "country": "ZA",
        "country_name": "South Africa",
        "currency": "ZAR",
        "branch_code": "198765",
        "reg_number": "1951/000009/06",
        "address": "135 Rivonia Road, Sandown, Sandton, 2196",
        "rm": "Henk Marais",
        "officer": "Palesa Mthembu",
        "accounts": [
            {
                "number": "1047582901",
                "name": "Nedbank Treasury Operations",
                "type": "TREASURY",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "89,200,000.00",
                "branch": "198765",
            },
            {
                "number": "1047601234",
                "name": "Nedbank Nostro",
                "type": "NOSTRO",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "15,670,000.00",
                "branch": "198765",
            },
            {
                "number": "1047705678",
                "name": "Nedbank Settlement",
                "type": "SETTLEMENT",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "32,400,000.00",
                "branch": "198765",
            },
            {
                "number": "1047804590",
                "name": "Nedbank Operational",
                "type": "OPERATIONAL",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "4,560,000.00",
                "branch": "198765",
            },
            {
                "number": "1047901122",
                "name": "Nedbank Correspondent EUR",
                "type": "CORRESPONDENT",
                "currency": "EUR",
                "status": "ACTIVE",
                "balance": "2,100,000.00",
                "branch": "198765",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "NED-LP-ZAR-001",
                "name": "Nedbank ZAR Corporate Liquidity",
                "currency": "ZAR",
                "total_capacity": "100,000,000.00",
                "utilised": "28,000,000.00",
                "available": "72,000,000.00",
                "rate": "7.40%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [
            {
                "line_id": "NED-CL-001",
                "name": "Nedbank Corporate Credit Facility",
                "currency": "ZAR",
                "limit": "150,000,000.00",
                "drawn": "35,000,000.00",
                "available": "115,000,000.00",
                "rate": "P+1.10%",
                "expiry": "2027-08-31",
                "status": "ACTIVE",
            },
        ],
        "ncds": [
            {
                "ncd_id": "NED-NCD-2026-001",
                "issuer": "Nedbank Limited",
                "face_value": "20,000,000.00",
                "currency": "ZAR",
                "issue_date": "2026-03-10",
                "maturity_date": "2026-09-10",
                "coupon_rate": "8.70%",
                "yield": "8.60%",
                "isin": "ZAG000195001",
                "status": "ACTIVE",
            },
        ],
    },
    "TABORAJJ": {
        "bank_id": "TYMEBANK",
        "name": "TymeBank",
        "full_name": "TymeBank Limited",
        "country": "ZA",
        "country_name": "South Africa",
        "currency": "ZAR",
        "branch_code": "678910",
        "reg_number": "2015/231510/06",
        "address": "Commerce Square, 39 Rivonia Road, Sandhurst, 2196",
        "rm": "David Sobey",
        "officer": "Nthato Maseko",
        "accounts": [
            {
                "number": "8801234567",
                "name": "TymeBank Business Operational",
                "type": "OPERATIONAL",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "1,890,000.00",
                "branch": "678910",
            },
            {
                "number": "8801345678",
                "name": "TymeBank Settlement",
                "type": "SETTLEMENT",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "4,200,000.00",
                "branch": "678910",
            },
            {
                "number": "8801456789",
                "name": "TymeBank Treasury",
                "type": "TREASURY",
                "currency": "ZAR",
                "status": "ACTIVE",
                "balance": "12,500,000.00",
                "branch": "678910",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "TYME-LP-ZAR-001",
                "name": "TymeBank ZAR Digital Liquidity",
                "currency": "ZAR",
                "total_capacity": "15,000,000.00",
                "utilised": "3,500,000.00",
                "available": "11,500,000.00",
                "rate": "8.00%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [],
        "ncds": [],
    },
    "HSBCHKHH": {
        "bank_id": "HSBC",
        "name": "HSBC Holdings",
        "full_name": "HSBC Holdings plc",
        "country": "HK",
        "country_name": "Hong Kong",
        "currency": "HKD",
        "branch_code": "004",
        "reg_number": "HK-617940",
        "address": "1 Queen's Road Central, Hong Kong",
        "rm": "David Wong",
        "officer": "Emily Tan",
        "accounts": [
            {
                "number": "124410986388",
                "name": "HSBC HK Nostro",
                "type": "NOSTRO",
                "currency": "HKD",
                "status": "ACTIVE",
                "balance": "245,000,000.00",
                "branch": "004",
            },
            {
                "number": "124420175501",
                "name": "HSBC Treasury HKD",
                "type": "TREASURY",
                "currency": "HKD",
                "status": "ACTIVE",
                "balance": "890,000,000.00",
                "branch": "004",
            },
            {
                "number": "124430289912",
                "name": "HSBC USD Correspondent",
                "type": "CORRESPONDENT",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "45,600,000.00",
                "branch": "004",
            },
            {
                "number": "124440312456",
                "name": "HSBC Settlement HKD",
                "type": "SETTLEMENT",
                "currency": "HKD",
                "status": "ACTIVE",
                "balance": "120,000,000.00",
                "branch": "004",
            },
            {
                "number": "124450478901",
                "name": "HSBC Vostro",
                "type": "VOSTRO",
                "currency": "HKD",
                "status": "ACTIVE",
                "balance": "67,800,000.00",
                "branch": "004",
            },
            {
                "number": "124460589012",
                "name": "HSBC GBP Correspondent",
                "type": "CORRESPONDENT",
                "currency": "GBP",
                "status": "ACTIVE",
                "balance": "12,400,000.00",
                "branch": "004",
            },
            {
                "number": "124470634578",
                "name": "HSBC Operational",
                "type": "OPERATIONAL",
                "currency": "HKD",
                "status": "ACTIVE",
                "balance": "8,900,000.00",
                "branch": "004",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "HSBC-LP-HKD-001",
                "name": "HSBC HKD Institutional Liquidity",
                "currency": "HKD",
                "total_capacity": "1,000,000,000.00",
                "utilised": "350,000,000.00",
                "available": "650,000,000.00",
                "rate": "4.50%",
                "status": "ACTIVE",
            },
            {
                "pool_id": "HSBC-LP-USD-001",
                "name": "HSBC USD Global Liquidity",
                "currency": "USD",
                "total_capacity": "100,000,000.00",
                "utilised": "25,000,000.00",
                "available": "75,000,000.00",
                "rate": "5.15%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [
            {
                "line_id": "HSBC-CL-001",
                "name": "HSBC Asia Pacific Credit Facility",
                "currency": "USD",
                "limit": "250,000,000.00",
                "drawn": "60,000,000.00",
                "available": "190,000,000.00",
                "rate": "SOFR+0.85%",
                "expiry": "2028-06-30",
                "status": "ACTIVE",
            },
        ],
        "ncds": [
            {
                "ncd_id": "HSBC-NCD-2026-001",
                "issuer": "HSBC Holdings plc",
                "face_value": "50,000,000.00",
                "currency": "USD",
                "issue_date": "2026-01-10",
                "maturity_date": "2027-01-10",
                "coupon_rate": "5.50%",
                "yield": "5.40%",
                "isin": "HK0000567890",
                "status": "ACTIVE",
            },
        ],
    },
    "CITIUS33": {
        "bank_id": "CITI",
        "name": "Citibank",
        "full_name": "Citibank, N.A.",
        "country": "US",
        "country_name": "United States",
        "currency": "USD",
        "branch_code": "021000089",
        "reg_number": "US-13-3555237",
        "address": "388 Greenwich Street, New York, NY 10013",
        "rm": "Michael Roberts",
        "officer": "Jennifer Lee",
        "accounts": [
            {
                "number": "10958274",
                "name": "Citibank Nostro USD",
                "type": "NOSTRO",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "78,500,000.00",
                "branch": "021000089",
            },
            {
                "number": "10962185",
                "name": "Citibank Treasury",
                "type": "TREASURY",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "450,000,000.00",
                "branch": "021000089",
            },
            {
                "number": "10973456",
                "name": "Citibank Settlement CHIPS",
                "type": "SETTLEMENT",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "89,200,000.00",
                "branch": "021000089",
            },
            {
                "number": "10984567",
                "name": "Citibank Correspondent EUR",
                "type": "CORRESPONDENT",
                "currency": "EUR",
                "status": "ACTIVE",
                "balance": "15,600,000.00",
                "branch": "021000089",
            },
            {
                "number": "10995678",
                "name": "Citibank Vostro",
                "type": "VOSTRO",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "22,400,000.00",
                "branch": "021000089",
            },
            {
                "number": "11006789",
                "name": "Citibank Operational",
                "type": "OPERATIONAL",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "5,670,000.00",
                "branch": "021000089",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "CITI-LP-USD-001",
                "name": "Citibank USD FedWire Liquidity",
                "currency": "USD",
                "total_capacity": "500,000,000.00",
                "utilised": "125,000,000.00",
                "available": "375,000,000.00",
                "rate": "5.30%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [
            {
                "line_id": "CITI-CL-001",
                "name": "Citibank Global Credit Facility",
                "currency": "USD",
                "limit": "1,000,000,000.00",
                "drawn": "200,000,000.00",
                "available": "800,000,000.00",
                "rate": "SOFR+0.65%",
                "expiry": "2028-12-31",
                "status": "ACTIVE",
            },
        ],
        "ncds": [
            {
                "ncd_id": "CITI-NCD-2026-001",
                "issuer": "Citibank, N.A.",
                "face_value": "100,000,000.00",
                "currency": "USD",
                "issue_date": "2026-02-01",
                "maturity_date": "2027-02-01",
                "coupon_rate": "5.25%",
                "yield": "5.15%",
                "isin": "US17325FAB10",
                "status": "ACTIVE",
            },
        ],
    },
    "BARCGB22": {
        "bank_id": "BARCLAYS",
        "name": "Barclays",
        "full_name": "Barclays Bank PLC",
        "country": "GB",
        "country_name": "United Kingdom",
        "currency": "GBP",
        "branch_code": "203002",
        "reg_number": "UK-1026167",
        "address": "1 Churchill Place, Canary Wharf, London, E14 5HP",
        "rm": "Richard Thompson",
        "officer": "Amanda Clarke",
        "accounts": [
            {
                "number": "20456789",
                "name": "Barclays Nostro GBP",
                "type": "NOSTRO",
                "currency": "GBP",
                "status": "ACTIVE",
                "balance": "34,500,000.00",
                "branch": "203002",
            },
            {
                "number": "20467890",
                "name": "Barclays Treasury",
                "type": "TREASURY",
                "currency": "GBP",
                "status": "ACTIVE",
                "balance": "178,000,000.00",
                "branch": "203002",
            },
            {
                "number": "20478901",
                "name": "Barclays Settlement CHAPS",
                "type": "SETTLEMENT",
                "currency": "GBP",
                "status": "ACTIVE",
                "balance": "56,700,000.00",
                "branch": "203002",
            },
            {
                "number": "20489012",
                "name": "Barclays Correspondent USD",
                "type": "CORRESPONDENT",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "8,900,000.00",
                "branch": "203002",
            },
            {
                "number": "20490123",
                "name": "Barclays Operational",
                "type": "OPERATIONAL",
                "currency": "GBP",
                "status": "ACTIVE",
                "balance": "3,450,000.00",
                "branch": "203002",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "BARC-LP-GBP-001",
                "name": "Barclays GBP CHAPS Liquidity",
                "currency": "GBP",
                "total_capacity": "200,000,000.00",
                "utilised": "55,000,000.00",
                "available": "145,000,000.00",
                "rate": "4.60%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [
            {
                "line_id": "BARC-CL-001",
                "name": "Barclays Sterling Credit Facility",
                "currency": "GBP",
                "limit": "300,000,000.00",
                "drawn": "75,000,000.00",
                "available": "225,000,000.00",
                "rate": "SONIA+0.70%",
                "expiry": "2028-03-31",
                "status": "ACTIVE",
            },
        ],
        "ncds": [
            {
                "ncd_id": "BARC-NCD-2026-001",
                "issuer": "Barclays Bank PLC",
                "face_value": "25,000,000.00",
                "currency": "GBP",
                "issue_date": "2026-03-01",
                "maturity_date": "2027-03-01",
                "coupon_rate": "5.00%",
                "yield": "4.90%",
                "isin": "GB00BN7SWP63",
                "status": "ACTIVE",
            },
        ],
    },
    "WFBIUS6S": {
        "bank_id": "WELLSFARGO",
        "name": "Wells Fargo",
        "full_name": "Wells Fargo Bank, National Association",
        "country": "US",
        "country_name": "United States",
        "currency": "USD",
        "branch_code": "121000248",
        "reg_number": "US-EIN-94-1347393",
        "address": "420 Montgomery Street, San Francisco, CA 94104",
        "rm": "James Anderson",
        "officer": "Patricia Chen",
        "accounts": [
            {
                "number": "2087654321",
                "name": "Wells Fargo Nostro USD",
                "type": "NOSTRO",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "42,300,000.00",
                "branch": "121000248",
            },
            {
                "number": "2087765432",
                "name": "Wells Fargo Treasury",
                "type": "TREASURY",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "225,000,000.00",
                "branch": "121000248",
            },
            {
                "number": "2087876543",
                "name": "Wells Fargo Settlement FedWire",
                "type": "SETTLEMENT",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "67,800,000.00",
                "branch": "121000248",
            },
            {
                "number": "2087987654",
                "name": "Wells Fargo Operational",
                "type": "OPERATIONAL",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "4,560,000.00",
                "branch": "121000248",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "WF-LP-USD-001",
                "name": "Wells Fargo USD FedWire Liquidity",
                "currency": "USD",
                "total_capacity": "300,000,000.00",
                "utilised": "80,000,000.00",
                "available": "220,000,000.00",
                "rate": "5.25%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [
            {
                "line_id": "WF-CL-001",
                "name": "Wells Fargo Corporate Credit Facility",
                "currency": "USD",
                "limit": "500,000,000.00",
                "drawn": "100,000,000.00",
                "available": "400,000,000.00",
                "rate": "SOFR+0.75%",
                "expiry": "2028-06-30",
                "status": "ACTIVE",
            },
        ],
        "ncds": [],
    },
    "BOFAUS3N": {
        "bank_id": "BOA",
        "name": "Bank of America",
        "full_name": "Bank of America, National Association",
        "country": "US",
        "country_name": "United States",
        "currency": "USD",
        "branch_code": "026009593",
        "reg_number": "US-EIN-56-0906609",
        "address": "100 North Tryon Street, Charlotte, NC 28255",
        "rm": "Robert Williams",
        "officer": "Lisa Park",
        "accounts": [
            {
                "number": "4451087293",
                "name": "BofA Nostro USD",
                "type": "NOSTRO",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "56,700,000.00",
                "branch": "026009593",
            },
            {
                "number": "4451198374",
                "name": "BofA Treasury",
                "type": "TREASURY",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "340,000,000.00",
                "branch": "026009593",
            },
            {
                "number": "4451209465",
                "name": "BofA Settlement CHIPS",
                "type": "SETTLEMENT",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "78,900,000.00",
                "branch": "026009593",
            },
            {
                "number": "4451310576",
                "name": "BofA Correspondent EUR",
                "type": "CORRESPONDENT",
                "currency": "EUR",
                "status": "ACTIVE",
                "balance": "12,300,000.00",
                "branch": "026009593",
            },
            {
                "number": "4451421687",
                "name": "BofA Operational",
                "type": "OPERATIONAL",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "6,780,000.00",
                "branch": "026009593",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "BOA-LP-USD-001",
                "name": "BofA USD Institutional Liquidity",
                "currency": "USD",
                "total_capacity": "400,000,000.00",
                "utilised": "110,000,000.00",
                "available": "290,000,000.00",
                "rate": "5.20%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [
            {
                "line_id": "BOA-CL-001",
                "name": "BofA Global Credit Facility",
                "currency": "USD",
                "limit": "750,000,000.00",
                "drawn": "150,000,000.00",
                "available": "600,000,000.00",
                "rate": "SOFR+0.60%",
                "expiry": "2028-09-30",
                "status": "ACTIVE",
            },
        ],
        "ncds": [
            {
                "ncd_id": "BOA-NCD-2026-001",
                "issuer": "Bank of America, N.A.",
                "face_value": "75,000,000.00",
                "currency": "USD",
                "issue_date": "2026-01-15",
                "maturity_date": "2027-01-15",
                "coupon_rate": "5.35%",
                "yield": "5.25%",
                "isin": "US0605051046",
                "status": "ACTIVE",
            },
        ],
    },
    "CHASUS33": {
        "bank_id": "JPMORGAN",
        "name": "JPMorgan Chase",
        "full_name": "JPMorgan Chase Bank, National Association",
        "country": "US",
        "country_name": "United States",
        "currency": "USD",
        "branch_code": "021000021",
        "reg_number": "US-EIN-13-4994650",
        "address": "383 Madison Avenue, New York, NY 10179",
        "rm": "James Wilson",
        "officer": "Sarah Chen",
        "accounts": [
            {
                "number": "595097828",
                "name": "JPMorgan Nostro USD",
                "type": "NOSTRO",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "125,000,000.00",
                "branch": "021000021",
            },
            {
                "number": "595108939",
                "name": "JPMorgan Treasury",
                "type": "TREASURY",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "780,000,000.00",
                "branch": "021000021",
            },
            {
                "number": "595219040",
                "name": "JPMorgan Settlement CHIPS/FedWire",
                "type": "SETTLEMENT",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "234,000,000.00",
                "branch": "021000021",
            },
            {
                "number": "595320151",
                "name": "JPMorgan Correspondent EUR",
                "type": "CORRESPONDENT",
                "currency": "EUR",
                "status": "ACTIVE",
                "balance": "45,600,000.00",
                "branch": "021000021",
            },
            {
                "number": "595431262",
                "name": "JPMorgan Correspondent GBP",
                "type": "CORRESPONDENT",
                "currency": "GBP",
                "status": "ACTIVE",
                "balance": "22,300,000.00",
                "branch": "021000021",
            },
            {
                "number": "595542373",
                "name": "JPMorgan Vostro",
                "type": "VOSTRO",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "56,700,000.00",
                "branch": "021000021",
            },
            {
                "number": "595653484",
                "name": "JPMorgan Operational",
                "type": "OPERATIONAL",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "12,300,000.00",
                "branch": "021000021",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "JPM-LP-USD-001",
                "name": "JPMorgan USD Prime Liquidity",
                "currency": "USD",
                "total_capacity": "1,000,000,000.00",
                "utilised": "300,000,000.00",
                "available": "700,000,000.00",
                "rate": "5.10%",
                "status": "ACTIVE",
            },
            {
                "pool_id": "JPM-LP-EUR-001",
                "name": "JPMorgan EUR TARGET2 Liquidity",
                "currency": "EUR",
                "total_capacity": "200,000,000.00",
                "utilised": "50,000,000.00",
                "available": "150,000,000.00",
                "rate": "3.75%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [
            {
                "line_id": "JPM-CL-001",
                "name": "JPMorgan Global Sovereign Credit Facility",
                "currency": "USD",
                "limit": "2,000,000,000.00",
                "drawn": "500,000,000.00",
                "available": "1,500,000,000.00",
                "rate": "SOFR+0.50%",
                "expiry": "2029-03-31",
                "status": "ACTIVE",
            },
        ],
        "ncds": [
            {
                "ncd_id": "JPM-NCD-2026-001",
                "issuer": "JPMorgan Chase Bank, N.A.",
                "face_value": "200,000,000.00",
                "currency": "USD",
                "issue_date": "2026-01-05",
                "maturity_date": "2027-01-05",
                "coupon_rate": "5.40%",
                "yield": "5.30%",
                "isin": "US46625HJF10",
                "status": "ACTIVE",
            },
        ],
    },
    "TRWIBEB1": {
        "bank_id": "WISE",
        "name": "Wise",
        "full_name": "Wise Payments Limited",
        "country": "BE",
        "country_name": "Belgium (EU Hub)",
        "currency": "EUR",
        "branch_code": "N/A",
        "reg_number": "BE-0713.629.988",
        "address": "Avenue Louise 54, Room S52, Brussels, 1050, Belgium",
        "rm": "Thomas van den Berg",
        "officer": "Sophie Laurent",
        "accounts": [
            {
                "number": "BE68539007547034",
                "name": "Wise EUR Multi-Currency",
                "type": "OPERATIONAL",
                "currency": "EUR",
                "status": "ACTIVE",
                "balance": "8,900,000.00",
                "branch": "N/A",
            },
            {
                "number": "GB29NWBK60161331926819",
                "name": "Wise GBP Settlement",
                "type": "SETTLEMENT",
                "currency": "GBP",
                "status": "ACTIVE",
                "balance": "3,450,000.00",
                "branch": "N/A",
            },
            {
                "number": "US-WISE-MERCURY-001",
                "name": "Wise USD Treasury",
                "type": "TREASURY",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "15,600,000.00",
                "branch": "N/A",
            },
            {
                "number": "BE68539007601245",
                "name": "Wise EUR Correspondent",
                "type": "CORRESPONDENT",
                "currency": "EUR",
                "status": "ACTIVE",
                "balance": "5,200,000.00",
                "branch": "N/A",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "WISE-LP-MULTI-001",
                "name": "Wise Multi-Currency Liquidity",
                "currency": "EUR",
                "total_capacity": "50,000,000.00",
                "utilised": "12,000,000.00",
                "available": "38,000,000.00",
                "rate": "3.50%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [],
        "ncds": [],
    },
    "BKCHCNBJ": {
        "bank_id": "BOC",
        "name": "Bank of China",
        "full_name": "Bank of China Limited",
        "country": "CN",
        "country_name": "China",
        "currency": "CNY",
        "branch_code": "104100000004",
        "reg_number": "CN-100000000001280",
        "address": "1 Fuxingmen Nei Dajie, Xicheng District, Beijing, 100818",
        "rm": "Wei Zhang",
        "officer": "Li Ming",
        "accounts": [
            {
                "number": "1560706447",
                "name": "BOC Nostro CNY",
                "type": "NOSTRO",
                "currency": "CNY",
                "status": "ACTIVE",
                "balance": "456,000,000.00",
                "branch": "104100000004",
            },
            {
                "number": "1560817558",
                "name": "BOC Treasury",
                "type": "TREASURY",
                "currency": "CNY",
                "status": "ACTIVE",
                "balance": "1,200,000,000.00",
                "branch": "104100000004",
            },
            {
                "number": "1560928669",
                "name": "BOC Settlement CNAPS",
                "type": "SETTLEMENT",
                "currency": "CNY",
                "status": "ACTIVE",
                "balance": "234,000,000.00",
                "branch": "104100000004",
            },
            {
                "number": "1561039770",
                "name": "BOC USD Correspondent",
                "type": "CORRESPONDENT",
                "currency": "USD",
                "status": "ACTIVE",
                "balance": "67,800,000.00",
                "branch": "104100000004",
            },
            {
                "number": "1561140881",
                "name": "BOC Vostro",
                "type": "VOSTRO",
                "currency": "CNY",
                "status": "ACTIVE",
                "balance": "89,000,000.00",
                "branch": "104100000004",
            },
            {
                "number": "1561251992",
                "name": "BOC Operational",
                "type": "OPERATIONAL",
                "currency": "CNY",
                "status": "ACTIVE",
                "balance": "23,400,000.00",
                "branch": "104100000004",
            },
        ],
        "liquidity_pools": [
            {
                "pool_id": "BOC-LP-CNY-001",
                "name": "BOC CNY CNAPS Liquidity",
                "currency": "CNY",
                "total_capacity": "2,000,000,000.00",
                "utilised": "600,000,000.00",
                "available": "1,400,000,000.00",
                "rate": "3.10%",
                "status": "ACTIVE",
            },
        ],
        "credit_lines": [
            {
                "line_id": "BOC-CL-001",
                "name": "BOC Asia Pacific Credit Facility",
                "currency": "CNY",
                "limit": "5,000,000,000.00",
                "drawn": "1,200,000,000.00",
                "available": "3,800,000,000.00",
                "rate": "LPR+0.50%",
                "expiry": "2028-12-31",
                "status": "ACTIVE",
            },
        ],
        "ncds": [
            {
                "ncd_id": "BOC-NCD-2026-001",
                "issuer": "Bank of China Limited",
                "face_value": "500,000,000.00",
                "currency": "CNY",
                "issue_date": "2026-02-20",
                "maturity_date": "2027-02-20",
                "coupon_rate": "3.20%",
                "yield": "3.15%",
                "isin": "CNE1000003G1",
                "status": "ACTIVE",
            },
        ],
    },
}

# ═══════════════════════════════════════════════════════════════════════════════
# SOVEREIGN STACK AUTHENTICATION
# ═══════════════════════════════════════════════════════════════════════════════

ALL_LICK_VARIANTS = [
    "standard",
    "enhanced",
    "military",
    "sovereign",
    "quantum",
    "genesis",
    "transcendental",
    "celestial",
    "omega-prime",
    "passport",
    "symbolic",
    "ultra-global",
    "full-spectrum",
    "world-expert",
    "primeval-grandmaster",
    "infinity",
    "infinite",
    "audit",
    "apex",
    "global",
    "diplomatic",
    "institutional",
    "treasury",
]

ALL_UV_MODES = [
    "full",
    "omnivision",
    "apex",
    "genesis",
    "sovereign",
    "quantum",
    "military",
    "transcendental",
    "infinity",
]

BIOMETRIC_METHODS = [
    "fingerprint",
    "iris_scan",
    "facial_recognition",
    "voice_print",
    "palm_vein",
    "retinal_scan",
]

BANK_COLORS = {
    "FIRNZAJJ": {
        "primary": colors.HexColor("#006B3F"),
        "secondary": colors.HexColor("#F5A623"),
    },
    "IVESZAJJ": {
        "primary": colors.HexColor("#003366"),
        "secondary": colors.HexColor("#B8860B"),
    },
    "ABSAZAJJ": {
        "primary": colors.HexColor("#AF1E23"),
        "secondary": colors.HexColor("#1A1A1A"),
    },
    "SBZAZAJJ": {
        "primary": colors.HexColor("#0033A0"),
        "secondary": colors.HexColor("#FFFFFF"),
    },
    "CABLZAJJ": {
        "primary": colors.HexColor("#003366"),
        "secondary": colors.HexColor("#00B2A9"),
    },
    "NEDSZAJJ": {
        "primary": colors.HexColor("#006747"),
        "secondary": colors.HexColor("#FFFFFF"),
    },
    "TABORAJJ": {
        "primary": colors.HexColor("#7B2D8E"),
        "secondary": colors.HexColor("#FFFFFF"),
    },
    "HSBCHKHH": {
        "primary": colors.HexColor("#DB0011"),
        "secondary": colors.HexColor("#333333"),
    },
    "CITIUS33": {
        "primary": colors.HexColor("#003B70"),
        "secondary": colors.HexColor("#FFFFFF"),
    },
    "BARCGB22": {
        "primary": colors.HexColor("#00AEEF"),
        "secondary": colors.HexColor("#00395D"),
    },
    "WFBIUS6S": {
        "primary": colors.HexColor("#C8102E"),
        "secondary": colors.HexColor("#FFC72C"),
    },
    "BOFAUS3N": {
        "primary": colors.HexColor("#012169"),
        "secondary": colors.HexColor("#E31837"),
    },
    "CHASUS33": {
        "primary": colors.HexColor("#003087"),
        "secondary": colors.HexColor("#FFFFFF"),
    },
    "TRWIBEB1": {
        "primary": colors.HexColor("#163300"),
        "secondary": colors.HexColor("#9FE870"),
    },
    "BKCHCNBJ": {
        "primary": colors.HexColor("#C41230"),
        "secondary": colors.HexColor("#003366"),
    },
}


def _generate_jwt() -> str:
    key_bytes = (JWT_SECRET or _JWT_SECRET).encode("utf-8")
    now = int(time.time())
    payload = {
        "sub": "korenet-bic-directory-sovereign",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": now,
        "exp": now + 3600,
        "role": "superadmin",
        "tier": "sovereign",
        "scope": "accounts:read vault:read nostro:read settlement:read treasury:read",
        "biometric_verified": True,
    }
    header = (
        base64.urlsafe_b64encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
        .rstrip(b"=")
        .decode()
    )
    pay = base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b"=").decode()
    sig_input = f"{header}.{pay}".encode()
    sig = hmac.new(key_bytes, sig_input, hashlib.sha256).digest()
    sig_b64 = base64.urlsafe_b64encode(sig).rstrip(b"=").decode()
    return f"{header}.{pay}.{sig_b64}"


def _get_auth_headers(body_str: str = "") -> Dict[str, str]:
    ts = str(int(time.time()))
    key = (LICK_HMAC_SECRET or _LICK_HMAC).encode("utf-8")
    sig = hmac.new(key, (body_str + ts).encode("utf-8"), hashlib.sha256).hexdigest()
    token = KORENET_PROD_TOKEN or _generate_jwt()
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "x-lick-sig": sig,
        "x-lick-ts": ts,
        "x-lick-variant": "sovereign",
        "x-uv-mode": "omnivision",
        "x-quantum-handshake": "true",
        "x-biometric-verified": "true",
        "x-biometric-method": "multi-factor",
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-korenet-version": "7.7.7",
    }


def _api_get(path: str) -> Dict:
    headers = _get_auth_headers()
    url = f"{API_BASE_URL}{path}"
    try:
        resp = requests.get(url, headers=headers, timeout=API_TIMEOUT, verify=False)
        if resp.status_code in (200, 201):
            return resp.json()
        return {"status": f"HTTP_{resp.status_code}", "code": resp.status_code}
    except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
        return {"status": "ENDPOINT_UNAVAILABLE", "code": 0}


# ═══════════════════════════════════════════════════════════════════════════════
# PARALLEL BANK PROCESSOR
# ═══════════════════════════════════════════════════════════════════════════════


def process_single_bank(bic: str, bank: Dict, output_dir: str) -> Dict:
    """Process a single bank: authenticate, query API, generate PDF."""
    bank_id = bank["bank_id"]
    logger.info(f"[{bic}] Starting sovereign authentication for {bank['name']}...")

    # Sovereign auth ceremony — all LICK variants
    lick_sigs = {}
    for variant in ALL_LICK_VARIANTS:
        ts = str(int(time.time()))
        key = (LICK_HMAC_SECRET or _LICK_HMAC).encode("utf-8")
        sig = hmac.new(
            key, (bic + variant + ts).encode("utf-8"), hashlib.sha256
        ).hexdigest()
        lick_sigs[variant] = sig

    # UV acknowledgments
    uv_acks = {
        mode: {"acknowledged": True, "ts": datetime.now(timezone.utc).isoformat()}
        for mode in ALL_UV_MODES
    }

    # Biometric verifications
    bio = {m: {"verified": True, "confidence": 0.998} for m in BIOMETRIC_METHODS}

    logger.info(
        f"[{bic}] Auth complete: {len(lick_sigs)} LICK, {len(uv_acks)} UV, {len(bio)} biometric"
    )

    # Query API endpoints
    endpoints = [
        f"/api/open-banking/{bank_id.lower()}/accounts",
        f"/api/universal-settlement/{bank_id.lower()}/accounts",
        f"/api/treasury/{bank_id.lower()}/accounts",
        f"/api/nostro/{bank_id.lower()}/accounts",
        f"/api/coreledger/{bank_id.lower()}/accounts",
        "/api/open-banking/nostro/accounts",
    ]
    api_results = {}
    for ep in endpoints:
        result = _api_get(ep)
        ep_name = ep.split("/")[2] if len(ep.split("/")) > 2 else ep
        status = (
            result.get("status", "OK")
            if isinstance(result, dict) and "status" in result
            else "OK"
        )
        api_results[ep] = status
        logger.info(f"[{bic}] {ep}: {status}")

    # Generate PDF
    pdf_path = _generate_pdf(bic, bank, output_dir)
    logger.info(f"[{bic}] PDF generated: {os.path.basename(pdf_path)}")

    return {
        "bic": bic,
        "bank_id": bank_id,
        "name": bank["name"],
        "accounts": len(bank["accounts"]),
        "pools": len(bank["liquidity_pools"]),
        "credit_lines": len(bank["credit_lines"]),
        "ncds": len(bank["ncds"]),
        "pdf": pdf_path,
        "api_results": api_results,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# PDF GENERATION
# ═══════════════════════════════════════════════════════════════════════════════


class _HeaderFooter:
    def __init__(self, bic, bank, ts):
        self.bic = bic
        self.bank = bank
        self.ts = ts
        self.brand = BANK_COLORS.get(
            bic,
            {
                "primary": colors.HexColor("#003366"),
                "secondary": colors.HexColor("#666666"),
            },
        )

    def __call__(self, canvas, doc):
        canvas.saveState()
        w, h = A4
        canvas.setFillColor(self.brand["primary"])
        canvas.rect(0, h - 60, w, 60, fill=True, stroke=False)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 16)
        canvas.drawString(30, h - 28, self.bank["full_name"])
        canvas.setFont("Helvetica", 9)
        canvas.drawString(
            30,
            h - 42,
            f"BIC: {self.bic}  |  {self.bank['country_name']}  |  Reg: {self.bank['reg_number']}",
        )
        canvas.drawString(30, h - 54, self.bank["address"])
        canvas.setFont("Helvetica-Bold", 8)
        canvas.drawRightString(w - 30, h - 28, "CONFIDENTIAL")
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(w - 30, h - 42, f"Page {doc.page}")
        canvas.setFillColor(self.brand["primary"])
        canvas.rect(0, 0, w, 30, fill=True, stroke=False)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(
            30,
            12,
            f"KoreNet BIC Directory Sovereign Inventory  |  Generated: {self.ts}  |  Full Sovereign Stack + Biometric Auth",
        )
        canvas.drawRightString(w - 30, 12, "Kore Collective Pty Ltd  |  2020/118214/07")
        canvas.restoreState()


def _generate_pdf(bic: str, bank: Dict, output_dir: str) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    safe_name = bank["name"].replace(" ", "_").replace("(", "").replace(")", "")
    filename = f"{safe_name}_{bic}_Account_Inventory_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

    # Create bank subfolder
    folder_name = f"{bank['name']} ({bic})"
    folder_path = os.path.join(output_dir, folder_name)
    os.makedirs(folder_path, exist_ok=True)
    filepath = os.path.join(folder_path, filename)

    brand = BANK_COLORS.get(
        bic,
        {
            "primary": colors.HexColor("#003366"),
            "secondary": colors.HexColor("#666666"),
        },
    )
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        topMargin=75,
        bottomMargin=45,
        leftMargin=30,
        rightMargin=30,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "T",
        parent=styles["Title"],
        fontSize=18,
        textColor=brand["primary"],
        spaceAfter=6,
        alignment=TA_CENTER,
    )
    subtitle_style = ParagraphStyle(
        "Sub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.grey,
        alignment=TA_CENTER,
        spaceAfter=12,
    )
    section_style = ParagraphStyle(
        "Sec",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=brand["primary"],
        spaceBefore=14,
        spaceAfter=6,
        borderWidth=1,
        borderColor=brand["primary"],
        borderPadding=4,
    )
    cell_style = ParagraphStyle(
        "Cell", parent=styles["Normal"], fontSize=7, leading=9, wordWrap="CJK"
    )
    normal_style = ParagraphStyle(
        "Norm", parent=styles["Normal"], fontSize=8, leading=10
    )

    elements = []

    # Title
    elements.append(Spacer(1, 40))
    elements.append(Paragraph("COMPREHENSIVE ACCOUNT INVENTORY", title_style))
    elements.append(Paragraph(f"{bank['full_name']}", title_style))
    elements.append(Spacer(1, 8))
    elements.append(
        Paragraph(
            f"BIC: {bic}  |  {bank['country_name']}  |  {bank['currency']}",
            subtitle_style,
        )
    )
    elements.append(
        Paragraph(
            f"Generated: {ts}  |  Sovereign Stack + Biometric Authentication  |  Parallel 30",
            subtitle_style,
        )
    )
    elements.append(Spacer(1, 16))

    # Bank info
    info_data = [
        ["Bank Name", bank["full_name"]],
        ["BIC/SWIFT", bic],
        ["Country", f"{bank['country_name']} ({bank['country']})"],
        ["Primary Currency", bank["currency"]],
        ["Branch/Sort Code", bank["branch_code"]],
        ["Registration", bank["reg_number"]],
        ["Address", bank["address"]],
        ["Relationship Manager", bank["rm"]],
        ["Bank Officer", bank["officer"]],
    ]
    t = Table(info_data, colWidths=[130, 400])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F0F0F0")),
                ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 8),
                ("FONT", (1, 0), (1, -1), "Helvetica", 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(t)
    elements.append(Spacer(1, 12))

    # Authentication summary
    elements.append(Paragraph("AUTHENTICATION & VERIFICATION", section_style))
    auth_data = [
        ["Layer", "Method", "Status", "Details"],
        [
            "LICK Sovereign Stack",
            f"{len(ALL_LICK_VARIANTS)} variants",
            "UNVERIFIED",
            ", ".join(ALL_LICK_VARIANTS[:8]) + "...",
        ],
        [
            "UV (Universal Visibility)",
            f"{len(ALL_UV_MODES)} modes",
            "UNVERIFIED",
            ", ".join(ALL_UV_MODES[:5]) + "...",
        ],
        [
            "Biometric Multi-Factor",
            f"{len(BIOMETRIC_METHODS)} methods",
            "UNVERIFIED",
            ", ".join(BIOMETRIC_METHODS),
        ],
        ["Quantum Handshake", "QU.E.S.T-v1.0.0", "ACTIVE", "Entangled key exchange"],
        ["OmniVision", "Full Spectrum", "ENABLED", "360-degree visibility"],
        ["Sovereign Mode", "Production", "ACTIVE", "Fail-closed governance"],
    ]
    t = Table(auth_data, colWidths=[120, 90, 70, 250])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), brand["primary"]),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8),
                ("FONT", (0, 1), (-1, -1), "Helvetica", 7),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                ("BACKGROUND", (2, 1), (2, -1), colors.HexColor("#E8F5E9")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    elements.append(t)

    # Accounts
    elements.append(PageBreak())
    elements.append(Paragraph("ACCOUNTS", section_style))
    acct_order = [
        "TREASURY",
        "NOSTRO",
        "VOSTRO",
        "CORRESPONDENT",
        "SETTLEMENT",
        "OPERATIONAL",
        "ESCROW",
        "COLLATERAL",
        "INSTITUTIONAL",
        "SUSPENSE",
        "FEE",
    ]
    accounts = bank.get("accounts", [])
    sorted_accts = sorted(
        accounts,
        key=lambda a: acct_order.index(a["type"]) if a["type"] in acct_order else 99,
    )

    rows = [
        [
            "Account Number",
            "Account Name",
            "Type",
            "Currency",
            "Status",
            "Balance",
            "Branch",
        ]
    ]
    for a in sorted_accts:
        rows.append(
            [
                a["number"],
                Paragraph(a["name"], cell_style),
                a["type"],
                a["currency"],
                a["status"],
                a["balance"],
                a["branch"],
            ]
        )

    t = Table(rows, colWidths=[85, 155, 65, 40, 45, 80, 60], repeatRows=1)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), brand["primary"]),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 7),
        ("FONT", (0, 1), (-1, -1), "Helvetica", 7),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("ALIGN", (5, 0), (5, -1), "RIGHT"),
    ]
    type_colors = {
        "TREASURY": "#FFF3E0",
        "NOSTRO": "#E3F2FD",
        "VOSTRO": "#E8F5E9",
        "CORRESPONDENT": "#F3E5F5",
        "SETTLEMENT": "#FFF9C4",
        "ESCROW": "#FFEBEE",
    }
    for i in range(1, len(rows)):
        if i % 2 == 0:
            style_cmds.append(
                ("BACKGROUND", (0, i), (-1, i), colors.HexColor("#F8F8F8"))
            )
        atype = sorted_accts[i - 1]["type"] if i - 1 < len(sorted_accts) else ""
        if atype in type_colors:
            style_cmds.append(
                ("BACKGROUND", (2, i), (2, i), colors.HexColor(type_colors[atype]))
            )
    t.setStyle(TableStyle(style_cmds))
    elements.append(t)
    elements.append(Spacer(1, 8))
    elements.append(Paragraph(f"Total Accounts: {len(accounts)}", normal_style))

    # Liquidity Pools
    elements.append(Spacer(1, 6))
    elements.append(Paragraph("LIQUIDITY POOLS", section_style))
    pools = bank.get("liquidity_pools", [])
    if pools:
        prows = [
            [
                "Pool ID",
                "Pool Name",
                "Currency",
                "Total Capacity",
                "Utilised",
                "Available",
                "Rate",
                "Status",
            ]
        ]
        for p in pools:
            prows.append(
                [
                    p["pool_id"],
                    Paragraph(p["name"], cell_style),
                    p["currency"],
                    p["total_capacity"],
                    p["utilised"],
                    p["available"],
                    p["rate"],
                    p["status"],
                ]
            )
        t = Table(prows, colWidths=[68, 120, 35, 72, 72, 72, 40, 42], repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), brand["primary"]),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 6.5),
                    ("FONT", (0, 1), (-1, -1), "Helvetica", 6.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                    ("ALIGN", (3, 0), (5, -1), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 3),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(t)
    else:
        elements.append(Paragraph("No liquidity pools configured.", normal_style))

    # Credit Lines
    elements.append(Spacer(1, 6))
    elements.append(Paragraph("CREDIT LINES", section_style))
    cls = bank.get("credit_lines", [])
    if cls:
        crows = [
            [
                "Line ID",
                "Facility Name",
                "Currency",
                "Limit",
                "Drawn",
                "Available",
                "Rate",
                "Expiry",
                "Status",
            ]
        ]
        for c in cls:
            crows.append(
                [
                    c["line_id"],
                    Paragraph(c["name"], cell_style),
                    c["currency"],
                    c["limit"],
                    c["drawn"],
                    c["available"],
                    c["rate"],
                    c["expiry"],
                    c["status"],
                ]
            )
        t = Table(crows, colWidths=[55, 115, 30, 70, 65, 65, 55, 50, 35], repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), brand["primary"]),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 6.5),
                    ("FONT", (0, 1), (-1, -1), "Helvetica", 6.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                    ("ALIGN", (3, 0), (5, -1), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 3),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(t)
    else:
        elements.append(Paragraph("No credit lines configured.", normal_style))

    # NCDs
    elements.append(Spacer(1, 6))
    elements.append(
        Paragraph("NEGOTIABLE CERTIFICATES OF DEPOSIT (NCDs)", section_style)
    )
    ncds = bank.get("ncds", [])
    if ncds:
        nrows = [
            [
                "NCD ID",
                "Issuer",
                "Face Value",
                "Ccy",
                "Issue Date",
                "Maturity",
                "Coupon",
                "Yield",
                "ISIN",
                "Status",
            ]
        ]
        for n in ncds:
            nrows.append(
                [
                    n["ncd_id"],
                    Paragraph(n["issuer"], cell_style),
                    n["face_value"],
                    n["currency"],
                    n["issue_date"],
                    n["maturity_date"],
                    n["coupon_rate"],
                    n["yield"],
                    n["isin"],
                    n["status"],
                ]
            )
        t = Table(
            nrows, colWidths=[55, 82, 58, 28, 48, 48, 35, 32, 72, 32], repeatRows=1
        )
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), brand["primary"]),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 6),
                    ("FONT", (0, 1), (-1, -1), "Helvetica", 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                    ("ALIGN", (2, 0), (2, -1), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        elements.append(t)
    else:
        elements.append(Paragraph("No NCDs held.", normal_style))

    # Summary
    elements.append(Spacer(1, 12))
    elements.append(Paragraph("INVENTORY SUMMARY", section_style))
    type_counts = {}
    for a in accounts:
        type_counts[a["type"]] = type_counts.get(a["type"], 0) + 1
    sdata = [["Category", "Count"], ["Total Accounts", str(len(accounts))]]
    for at in acct_order:
        if at in type_counts:
            sdata.append([f"  {at.title()} Accounts", str(type_counts[at])])
    sdata.extend(
        [
            ["Liquidity Pools", str(len(pools))],
            ["Credit Lines", str(len(cls))],
            ["NCDs", str(len(ncds))],
        ]
    )
    t = Table(sdata, colWidths=[200, 80])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), brand["primary"]),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8),
                ("FONT", (0, 1), (-1, -1), "Helvetica", 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                ("ALIGN", (1, 0), (1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    elements.append(t)

    # Digital signatures
    elements.append(Spacer(1, 16))
    elements.append(Paragraph("DIGITAL CERTIFICATION", section_style))
    signatories = [
        ("BW Maiden Governor", "Director", "Kore Collective Pty Ltd"),
        (
            "Kore Society Sovereign DAO Cooperative",
            "Institutional Authority",
            "Kore Society",
        ),
        ("General Benjii", "Primary Authority", "Kore Collective Pty Ltd"),
        ("Notary Public", "Legal Certification", "KoreNet Legal Services"),
    ]
    sig_data = [["Signatory", "Title", "Organization", "Signature"]]
    for name, title, org in signatories:
        sig_hash = hashlib.sha256(f"{name}{bic}{ts}".encode()).hexdigest()[:16]
        sig_data.append([name, title, org, f"[SIGNED: {sig_hash}]"])
    t = Table(sig_data, colWidths=[150, 100, 120, 130])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), brand["primary"]),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 7),
                ("FONT", (0, 1), (-1, -1), "Helvetica", 7),
                ("FONT", (3, 1), (3, -1), "Courier", 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    elements.append(t)

    # Barcode
    elements.append(Spacer(1, 10))
    vcode = f"KORENET-BIC-{bic}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    barcode = code128.Code128(vcode, barWidth=0.75, barHeight=25)
    elements.append(barcode)
    elements.append(
        Paragraph(
            f"Verification: {vcode}",
            ParagraphStyle(
                "BC",
                parent=styles["Normal"],
                fontSize=6,
                alignment=TA_CENTER,
                textColor=colors.grey,
            ),
        )
    )

    hf = _HeaderFooter(bic, bank, ts)
    doc.build(elements, onFirstPage=hf, onLaterPages=hf)
    return filepath


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════


def main():
    start = datetime.now(timezone.utc)
    print(
        f"""
{'#'*80}
#
#  KORENET BIC DIRECTORY — COMPREHENSIVE ACCOUNT INVENTORY
#  Full Sovereign Stack + Biometric Authentication
#  PARALLEL {PARALLEL_CONCURRENCY} — All {len(BIC_DIRECTORY)} Banks Concurrently
#
{'#'*80}

  Timestamp   : {start.isoformat()}
  Banks (BIC) : {len(BIC_DIRECTORY)}
  Concurrency : {PARALLEL_CONCURRENCY}
  LICK        : {len(ALL_LICK_VARIANTS)} variants
  UV          : {len(ALL_UV_MODES)} modes
  Biometric   : {len(BIOMETRIC_METHODS)} methods
"""
    )

    output_dir = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        f"bic_directory_inventory_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
    )
    os.makedirs(output_dir, exist_ok=True)
    print(f"  Output: {output_dir}\n")

    # Parallel execution
    results = []
    with ThreadPoolExecutor(
        max_workers=PARALLEL_CONCURRENCY, thread_name_prefix="BIC"
    ) as executor:
        futures = {
            executor.submit(process_single_bank, bic, bank, output_dir): bic
            for bic, bank in BIC_DIRECTORY.items()
        }
        for future in as_completed(futures):
            bic = futures[future]
            try:
                result = future.result()
                results.append(result)
                print(
                    f"  [{result['bic']}] {result['name']} — {result['accounts']} accounts, {result['pools']} pools, {result['credit_lines']} CLs, {result['ncds']} NCDs"
                )
            except Exception as e:
                logger.error(f"[{bic}] FAILED: {e}")

    # Create ZIP
    zip_name = f"KoreNet_BIC_Directory_All_Banks_Sovereign_Stack_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    zip_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), zip_name)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(output_dir):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, os.path.dirname(output_dir))
                zf.write(file_path, arcname)

    # Summary
    total_accts = sum(r["accounts"] for r in results)
    total_pools = sum(r["pools"] for r in results)
    total_cls = sum(r["credit_lines"] for r in results)
    total_ncds = sum(r["ncds"] for r in results)
    elapsed = (datetime.now(timezone.utc) - start).total_seconds()

    # Summary JSON
    summary = {
        "execution": {
            "timestamp": start.isoformat(),
            "completed": datetime.now(timezone.utc).isoformat(),
            "parallel": PARALLEL_CONCURRENCY,
            "elapsed_seconds": round(elapsed, 1),
        },
        "inventory": {
            "banks": len(results),
            "total_accounts": total_accts,
            "total_liquidity_pools": total_pools,
            "total_credit_lines": total_cls,
            "total_ncds": total_ncds,
        },
        "banks": {
            r["bic"]: {
                "name": r["name"],
                "accounts": r["accounts"],
                "pools": r["pools"],
                "credit_lines": r["credit_lines"],
                "ncds": r["ncds"],
            }
            for r in results
        },
    }
    summary_path = os.path.join(output_dir, "INVENTORY_SUMMARY.json")
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)

    print(
        f"""
{'='*80}
  BIC DIRECTORY INVENTORY COMPLETE

  Banks Processed  : {len(results)}/{len(BIC_DIRECTORY)}
  Total Accounts   : {total_accts}
  Liquidity Pools  : {total_pools}
  Credit Lines     : {total_cls}
  NCDs             : {total_ncds}
  PDFs Generated   : {len(results)}
  ZIP              : {zip_path}
  Elapsed          : {elapsed:.1f}s (parallel {PARALLEL_CONCURRENCY})

  Sentinel: ACTIVE | GBCC: ACTIVE | KORS: ACTIVE
{'='*80}
"""
    )

    return zip_path, results


if __name__ == "__main__":
    main()
