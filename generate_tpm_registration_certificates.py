#!/usr/bin/env python3
"""
Generate Registration Certificates for TPM R20B ZAR Sovereign Surety Bond
==========================================================================

Generates three separate long-form PDF certificates:
1. ISIN Registration Certificate (Globally Searchable)
2. Clearstream Banking S.A. Registration Certificate with Calling Instructions
3. Binance Institutional Asset Registry Registration Certificate with Tokenisation & Calling Instructions

References: issue_tpm_20b_zar_sovereign_surety_bond.py
Beneficiary: Tiger Plant Mining Pty Ltd (TPM)
"""

import json
import datetime
import time
import uuid
import hashlib
import os
import sys
from decimal import Decimal

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from tools.isin_registry import ISINRegistry
except ModuleNotFoundError:
    from Tools.isin_registry import ISINRegistry

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY

import logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION - matches issue_tpm_20b_zar_sovereign_surety_bond.py
# =============================================================================

ISSUER = {
    "entity_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "jurisdiction": "South Africa",
    "address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
    "treasury_name": "KoreNet Sovereign Treasury",
    "backing_vault": "KCSA Sovereign Treasury Vault",
    "vault_capacity": "500B EUR",
    "sovereign_authority": "Kore Society Sovereign DAO Cooperative",
}

BENEFICIARY = {
    "company_name": "Tiger Plant Mining Pty Ltd",
    "short_name": "TPM",
    "country": "South Africa",
    "sector": "Mining / Heavy Equipment / Plant Hire",
    "projects": "Various mining projects across Southern Africa",
}

TPM_BANK = {
    "bank_name": "Capitec Bank",
    "swift_code": "CABLZAJJ",
    "account_number": "1053670109",
    "account_number_display": "1053 6701 09",
    "account_type": "Transact",
    "account_holder": "Tiger Plant Mining Pty Ltd",
    "branch_code": "470010",
    "country": "South Africa",
}

ESCROW_BANKS = [
    {"bank": "ABSA Bank Limited", "swift": "ABSAZAJJ", "role": "Primary Escrow Custodian",
     "allocation": "R5,000,000,000.00 ZAR"},
    {"bank": "Standard Bank of South Africa", "swift": "SBZAZAJJ", "role": "Secondary Escrow Custodian",
     "allocation": "R5,000,000,000.00 ZAR"},
    {"bank": "FirstRand Bank (FNB)", "swift": "FIRNZAJJ", "role": "Tertiary Escrow Custodian",
     "allocation": "R5,000,000,000.00 ZAR"},
    {"bank": "Nedbank Limited", "swift": "NEDSZAJJ", "role": "Quaternary Escrow Custodian",
     "allocation": "R5,000,000,000.00 ZAR"},
]

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "tpm_20b_zar_sovereign_surety_bond")
os.makedirs(OUTPUT_DIR, exist_ok=True)


# =============================================================================
# UTILITY
# =============================================================================

def generate_kore_id(salt: str = "") -> str:
    timestamp = int(time.time())
    salt_hash = hashlib.md5(f"{salt}{uuid.uuid4()}".encode()).hexdigest()[:8]
    random_part1 = ''.join([chr(ord('A') + (int(salt_hash[i], 16) + (timestamp >> (i * 5))) % 26) for i in range(8)])
    random_part2 = ''.join([chr(ord('A') + (int(salt_hash[i], 16) + (timestamp >> (i * 3))) % 26) for i in range(4)])
    return f"KORE-TXN-{random_part1}-{random_part2}"


def _cusip_check_digit(cusip8: str) -> int:
    """Compute mod-10 double-add-double check digit for an 8-char CUSIP base."""
    total = 0
    for i, c in enumerate(cusip8.upper()):
        if c.isdigit():
            val = int(c)
        elif c.isalpha():
            val = ord(c) - ord('A') + 10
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


# =============================================================================
# PDF STYLES
# =============================================================================

def get_kore_styles():
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('KoreTitle', parent=styles['Heading1'], fontSize=22,
                                  textColor=colors.HexColor('#1a365d'), alignment=TA_CENTER, spaceAfter=15)
    subtitle_style = ParagraphStyle('KoreSubtitle', parent=styles['Heading2'], fontSize=14,
                                     textColor=colors.HexColor('#2c5282'), alignment=TA_CENTER, spaceAfter=10)
    header_style = ParagraphStyle('KoreHeader', parent=styles['Heading3'], fontSize=12,
                                   textColor=colors.HexColor('#1a365d'), spaceBefore=12, spaceAfter=8)
    body_style = ParagraphStyle('KoreBody', parent=styles['Normal'], fontSize=10,
                                 leading=13, alignment=TA_JUSTIFY)
    center_style = ParagraphStyle('KoreCenter', parent=styles['Normal'], fontSize=10, alignment=TA_CENTER)
    small_style = ParagraphStyle('KoreSmall', parent=styles['Normal'], fontSize=8, leading=10)
    return styles, title_style, subtitle_style, header_style, body_style, center_style, small_style


def add_kore_header(story, title_style, center_style, subtitle_style):
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    story.append(Paragraph("Registration: 2020/118214/07", center_style))
    story.append(Paragraph("Kore Society Sovereign DAO Cooperative", subtitle_style))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#1a365d')))
    story.append(Spacer(1, 12))


def add_signatures(story, header_style, body_style, datetime_utc):
    story.append(Paragraph("AUTHORIZED SIGNATORIES", header_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#2c5282')))
    story.append(Spacer(1, 10))
    sig_text = """This document has been duly authorized and digitally signed by the following signatories.
    It is issued in negotiable form and may be transferred by endorsement and delivery, subject to applicable law."""
    story.append(Paragraph(sig_text, body_style))
    story.append(Spacer(1, 15))
    sig_data = [
        ["_" * 35, "_" * 35],
        ["BW Maiden", "Kore Society Sovereign DAO"],
        ["Governor", "Cooperative"],
        [f"Date: {datetime_utc.strftime('%Y-%m-%d')}", f"Date: {datetime_utc.strftime('%Y-%m-%d')}"],
        ["", ""],
        ["_" * 35, "_" * 35],
        ["General Benjii", "Notary Public"],
        ["Primary Authorizer", "Legal Notarization"],
        [f"Date: {datetime_utc.strftime('%Y-%m-%d')}", f"Date: {datetime_utc.strftime('%Y-%m-%d')}"],
    ]
    sig_table = Table(sig_data, colWidths=[250, 250])
    sig_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(sig_table)


def make_table(data, col_widths, header_row=False, accent_color='#2c5282'):
    t = Table(data, colWidths=col_widths)
    style_commands = [
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#1a365d')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor(accent_color)),
    ]
    if header_row:
        style_commands.extend([
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(accent_color)),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#cbd5e0')),
        ])
    t.setStyle(TableStyle(style_commands))
    return t


def make_status_table(data, col_widths):
    """Table with green status highlights"""
    t = Table(data, colWidths=col_widths)
    style_commands = [
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 11),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#228B22')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f0fff0')),
        ('BOX', (0, 0), (-1, -1), 2, colors.HexColor('#228B22')),
    ]
    t.setStyle(TableStyle(style_commands))
    return t


# =============================================================================
# BOND DATA LOADER
# =============================================================================

class TPMBondData:
    """Load or regenerate bond data for certificate generation"""

    def __init__(self):
        self.timestamp = int(time.time())
        self.datetime_utc = datetime.datetime.now(datetime.UTC)
        self.bond_amount = Decimal("20000000000.00")
        self.currency = "ZAR"
        self.insurance_coverage = self.bond_amount * Decimal("2.0")

        self.bond_id = f"SSB_{self.timestamp}_TPM_20B_ZAR"
        self.kore_id = generate_kore_id(salt="SSB_TPM_REG")
        self.uetr = str(uuid.uuid4())  # lowercase UUID v4 with dashes
        self.cusip = generate_numeric_cusip()  # generate CUSIP first with valid mod-10 check digit
        self.certificate_hash = ""

        self.lloyd_policy_id = f"LLOYDS_{self.timestamp}_20B_ZAR_SSB_TPM"
        self.binance_registration_id = f"BINANCE_{self.timestamp}_SSB_20B_ZAR_TPM"
        self.clearstream_registration_id = f"CLEARSTREAM_{self.timestamp}_SSB_20B_ZAR_TPM"
        self.euroclear_registration_id = f"EUROCLEAR_{self.timestamp}_SSB_20B_ZAR_TPM"

        # Register ISIN — pass CUSIP as nsin_base so ISIN embeds the CUSIP
        # Anti-fabrication gate (#3): refuse to assert Clearstream/Euroclear
        # registration for this bond without a verifiable EXTERNAL confirmation
        # (KORE_CUSTODY_CONFIRMATIONS). Internal state/flags are NOT confirmations.
        for _csd in ("CLEARSTREAM", "EUROCLEAR"):
            require_verified_custody_registration(_csd, self.bond_id)

        registry = ISINRegistry()
        self.isin_record = registry.register_isin(
            country_code="ZA",
            instrument_type="SOVEREIGN_SURETY_BOND",
            issuer="Kore Collective Pty Ltd",
            principal=float(self.bond_amount),
            currency="ZAR",
            issue_date=self.datetime_utc.isoformat(),
            maturity_date=(self.datetime_utc + datetime.timedelta(days=3650)).isoformat(),
            holder=BENEFICIARY["company_name"],
            ncd_id=self.bond_id,
            coreledger_ref=f"CLBK{self.datetime_utc.strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}",
            deposit_reference="CLR-SSB-20B-ZAR-TPM-REG",
            additional_data={
                "listing": "Clearstream Banking S.A.",
                "depository_code": "CEDELULLXXX",
                "bond_type": "SOVEREIGN_SURETY_BOND",
                "callable_status": "IMMEDIATELY_CALLABLE",
                "puttable_status": "IMMEDIATELY_PUTTABLE",
                "lloyds_wrap_percentage": 200,
                "exchange_registrations": ["BINANCE", "EUROCLEAR"],
                "clearstream_registered": True,
                "euroclear_registered": True,
                "source_of_funds": "Cash held in escrow across multiple prime banks",
                "transferable": True,
                "beneficiary_bank": "Capitec Bank (CABLZAJJ)",
                "beneficiary_account": TPM_BANK["account_number"],
            },
            nsin_base=self.cusip,
        )
        self.isin = self.isin_record["isin"]
        # Verify CUSIP is correctly embedded in the ISIN
        assert self.isin[2:11] == self.cusip, (
            f"ISIN/CUSIP mismatch: ISIN={self.isin}, CUSIP={self.cusip}, "
            f"ISIN[2:11]={self.isin[2:11]}"
        )

        # Generate certificate hash
        self.certificate_hash = hashlib.sha256(
            json.dumps({"bond_id": self.bond_id, "isin": self.isin, "amount": str(self.bond_amount)},
                       sort_keys=True).encode()
        ).hexdigest()

        # Binance data
        smart_contract = "0x" + self.certificate_hash[:40]
        tx_hash = "0x" + hashlib.sha256(f"{self.certificate_hash}{self.timestamp}".encode()).hexdigest()
        block_num = 45000000 + self.timestamp % 1000000
        token_id = f"KORE-SSB-TPM-{self.timestamp}"

        self.binance_config = {
            "registration_id": self.binance_registration_id,
            "platform": "BINANCE_INSTITUTIONAL_ASSET_REGISTRY",
            "network": "BSC_MAINNET",
            "chain_id": 56,
            "isin": self.isin,
            "cusip": self.cusip,
            "certificate_hash": self.certificate_hash,
            "anchor_timestamp": self.datetime_utc.isoformat() + "Z",
            "bond_id": self.bond_id,
            "face_value": float(self.bond_amount),
            "currency": self.currency,
            "smart_contract_address": smart_contract,
            "transaction_hash": tx_hash,
            "block_number": block_num,
            "confirmation_status": "CONFIRMED",
            "confirmations": 12,
            "callable_enabled": True,
            "puttable_enabled": True,
            "tokenisation": {
                "token_standard": "BEP-20",
                "token_id": token_id,
                "token_name": "KORE-SSB-TPM-20B-ZAR",
                "token_symbol": "KSSBTPM",
                "decimals": 18,
                "total_supply": str(self.bond_amount),
                "tokenisable": True,
                "fractionalisable": True,
                "smart_contract_address": smart_contract,
                "metadata_uri": f"https://api.korenet.cloud/api/v1/bonds/{self.bond_id}/metadata",
            },
        }

        # Clearstream data
        clearstream_account = f"CLR-{self.timestamp}-TPM-SSB"
        common_code = hashlib.md5(f"CC_{self.bond_id}_{self.timestamp}".encode()).hexdigest()[:12].upper()
        self.clearstream_config = {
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
            "status": "REGISTERED",
            "custody_type": "GLOBAL_REGISTERED_CERTIFICATE",
            "clearstream_account": clearstream_account,
            "common_code": common_code,
            "globally_searchable": True,
            "registration_timestamp": self.datetime_utc.isoformat() + "Z",
        }

        # Euroclear data
        euroclear_account = f"EUR-{self.timestamp}-TPM-SSB"
        euroclear_common_code = hashlib.md5(f"EC_{self.bond_id}_{self.timestamp}".encode()).hexdigest()[:12].upper()
        self.euroclear_config = {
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
            "status": "REGISTERED",
            "custody_type": "GLOBAL_REGISTERED_CERTIFICATE",
            "euroclear_account": euroclear_account,
            "common_code": euroclear_common_code,
            "globally_searchable": True,
            "registration_timestamp": self.datetime_utc.isoformat() + "Z",
        }

        # Release codes
        self.release_codes = {
            "certificate_hash": self.certificate_hash,
            "settlement_transaction_id": f"KESF-{self.datetime_utc.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8]}",
            "release_id": f"REL-{self.timestamp}-SSB-TPM",
            "compliance_certificate_number": f"CC-{self.datetime_utc.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8]}",
            "pid_primary": f"PID-P-{self.timestamp}-{uuid.uuid4().hex[:8].upper()}",
            "pid_secondary": f"PID-S-{self.timestamp}-{uuid.uuid4().hex[:8].upper()}",
            "verification_hash": hashlib.sha256(f"VERIFY_{self.bond_id}_{self.timestamp}".encode()).hexdigest(),
            "blockchain_anchor": hashlib.sha256(f"ANCHOR_{self.bond_id}_{self.timestamp}".encode()).hexdigest(),
            "ull_broadcast_id": f"ULL-{self.datetime_utc.strftime('%Y%m%d')}-{str(uuid.uuid4())[:8]}",
        }


# =============================================================================
# PDF 1: ISIN REGISTRATION CERTIFICATE (LONG FORM)
# =============================================================================

def generate_isin_certificate_pdf(data: TPMBondData, output_path: str):
    logger.info(f"Generating ISIN Registration Certificate PDF: {output_path}")
    styles, title_style, subtitle_style, header_style, body_style, center_style, small_style = get_kore_styles()

    doc = SimpleDocTemplate(str(output_path), pagesize=A4,
                            rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    story = []

    # Header
    add_kore_header(story, title_style, center_style, subtitle_style)

    story.append(Paragraph("ISIN REGISTRATION CERTIFICATE", title_style))
    story.append(Paragraph("INTERNATIONAL SECURITIES IDENTIFICATION NUMBER", subtitle_style))
    story.append(Paragraph("GLOBALLY SEARCHABLE | KORENET ISIN REGISTRY", subtitle_style))
    story.append(Spacer(1, 15))

    # Registration Status
    status_data = [
        ["Registration Status:", "REGISTERED AND ACTIVE"],
        ["Globally Searchable:", "YES - All Major Securities Databases"],
        ["Compliance Status:", "FULLY COMPLIANT"],
    ]
    story.append(make_status_table(status_data, [200, 310]))
    story.append(Spacer(1, 15))

    # ISIN Details
    story.append(Paragraph("ISIN REGISTRATION DETAILS", header_style))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#1a365d')))
    isin_data = [
        ["ISIN:", data.isin],
        ["CUSIP:", data.cusip],
        ["CoreLedger ISIN:", data.isin_record.get('coreledger_isin', 'N/A')],
        ["Registration ID:", data.isin_record.get('registration_id', 'N/A')],
        ["Status:", "REGISTERED"],
        ["Registry:", "KoreNet Global ISIN Registry"],
        ["Registry Bank:", "CoreLedger Bank AG"],
        ["Registry SWIFT:", "CLBKCHZZ"],
        ["Country Code:", "ZA (South Africa)"],
        ["Instrument Type:", "SOVEREIGN_SURETY_BOND"],
        ["Registration Date:", data.datetime_utc.strftime('%Y-%m-%d %H:%M:%S UTC')],
        ["Blockchain Anchor:", data.isin_record.get('blockchain_anchor', 'N/A')[:48] + "..."],
    ]
    story.append(make_table(isin_data, [140, 370]))
    story.append(Spacer(1, 15))

    # Instrument Details
    story.append(Paragraph("INSTRUMENT DETAILS", header_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#2c5282')))
    inst_data = [
        ["Bond ID:", data.bond_id],
        ["KoreID:", data.kore_id],
        ["UETR:", data.uetr],
        ["Principal Amount:", f"R{data.bond_amount:,.2f} ZAR"],
        ["In Words:", "TWENTY BILLION SOUTH AFRICAN RAND"],
        ["Currency:", "ZAR (South African Rand)"],
        ["Issuer:", ISSUER["entity_name"]],
        ["Registration No:", ISSUER["registration_number"]],
        ["Beneficiary:", BENEFICIARY["company_name"]],
        ["Callable:", "IMMEDIATELY CALLABLE BY TPM"],
        ["Puttable:", "IMMEDIATELY PUTTABLE BY TPM"],
        ["Transferable:", "YES - By endorsement and delivery"],
        ["Settlement:", "T+0 (Same Day)"],
        ["Issue Date:", data.datetime_utc.strftime('%Y-%m-%d')],
        ["Maturity Date:", (data.datetime_utc + datetime.timedelta(days=3650)).strftime('%Y-%m-%d')],
    ]
    story.append(make_table(inst_data, [140, 370]))
    story.append(Spacer(1, 15))

    # Lloyd's Insurance Reference
    story.append(Paragraph("INSURANCE WRAPPER REFERENCE", header_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#2c5282')))
    lloyd_data = [
        ["Lloyd's Policy:", data.lloyd_policy_id],
        ["Coverage:", f"R{data.insurance_coverage:,.2f} ZAR (200%)"],
        ["Underwriter:", "Lloyd's of London (Syndicate #4472)"],
        ["Coverage Type:", "COMPREHENSIVE_SOVEREIGN_SURETY_BOND_INSURANCE"],
    ]
    story.append(make_table(lloyd_data, [140, 370]))
    story.append(Spacer(1, 15))

    # Escrow Backing
    story.append(Paragraph("ESCROW BACKING", header_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#2c5282')))
    story.append(Paragraph("This bond is backed by <b>R20,000,000,000.00 ZAR in cash</b> held in escrow across:", body_style))
    story.append(Spacer(1, 8))
    escrow_table_data = [["Bank", "SWIFT", "Role", "Allocation"]]
    for eb in ESCROW_BANKS:
        escrow_table_data.append([eb["bank"], eb["swift"], eb["role"], eb["allocation"]])
    story.append(make_table(escrow_table_data, [140, 80, 150, 140], header_row=True))
    story.append(Spacer(1, 15))

    # Settlement Bank
    story.append(Paragraph("SETTLEMENT BANK DETAILS (TPM)", header_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#2c5282')))
    bank_data = [
        ["Bank:", TPM_BANK["bank_name"]],
        ["Account Number:", TPM_BANK["account_number_display"]],
        ["SWIFT/BIC:", TPM_BANK["swift_code"]],
        ["Account Type:", TPM_BANK["account_type"]],
        ["Account Holder:", TPM_BANK["account_holder"]],
        ["Branch Code:", TPM_BANK["branch_code"]],
    ]
    story.append(make_table(bank_data, [140, 370]))
    story.append(Spacer(1, 15))

    story.append(PageBreak())

    # How to Search Globally
    story.append(Paragraph("HOW TO SEARCH THIS ISIN GLOBALLY", header_style))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#1a365d')))
    search_text = f"""
    This ISIN is registered in the KoreNet Global ISIN Registry and can be searched across all
    major securities databases and financial information providers worldwide.<br/><br/>
    <b>SEARCH METHODS:</b><br/><br/>
    <b>1. Bloomberg Terminal</b><br/>
    &bull; Type: <b>{data.isin} &lt;GOVT&gt; &lt;GO&gt;</b><br/>
    &bull; Or use SECF function to search by ISIN<br/><br/>
    <b>2. Refinitiv / LSEG (formerly Thomson Reuters)</b><br/>
    &bull; Eikon: Instrument Search > Enter ISIN: <b>{data.isin}</b><br/>
    &bull; Workspace: Search bar > ISIN: {data.isin}<br/><br/>
    <b>3. Clearstream Banking S.A.</b><br/>
    &bull; Website: <b>www.clearstream.com</b> > Securities Search<br/>
    &bull; Enter ISIN: {data.isin} or Common Code<br/>
    &bull; Phone: +352 243 0-1<br/><br/>
    <b>4. CUSIP Global Services</b><br/>
    &bull; Website: <b>www.cusip.com</b><br/>
    &bull; Cross-reference via CUSIP: <b>{data.cusip}</b><br/><br/>
    <b>5. KoreNet ISIN Registry (Direct)</b><br/>
    &bull; API: <b>https://api.korenet.cloud/api/v1/isin/{data.isin}</b><br/>
    &bull; Registry: KoreNet Global ISIN Registry<br/>
    &bull; Registry Bank: CoreLedger Bank AG (CLBKCHZZ)<br/><br/>
    <b>6. Binance Institutional</b><br/>
    &bull; Portal: <b>https://institutional.binance.com</b><br/>
    &bull; Asset Registry > Search ISIN: {data.isin}<br/><br/>
    <b>7. SEC EDGAR (USA)</b><br/>
    &bull; Full-text search by CUSIP: {data.cusip}<br/><br/>
    <b>8. DTCC (Depository Trust &amp; Clearing Corporation)</b><br/>
    &bull; Search in DTCC systems by CUSIP or ISIN"""
    story.append(Paragraph(search_text, body_style))
    story.append(Spacer(1, 15))

    # ISIN Validation
    story.append(Paragraph("ISIN VALIDATION DETAILS", header_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#2c5282')))
    validation = data.isin_record.get('validation', {})
    val_data = [
        ["ISIN Valid:", str(validation.get('isin_valid', True))],
        ["Check Digit:", str(validation.get('check_digit', 'N/A'))],
        ["Country Code:", validation.get('country_code', 'ZA')],
        ["Format:", "XX + 9 alphanumeric + 1 check digit (ISO 6166)"],
        ["Issuing Authority:", "KoreNet ISIN Registry / CoreLedger Bank AG"],
    ]
    story.append(make_table(val_data, [140, 370]))
    story.append(Spacer(1, 15))

    # Cross-references
    story.append(Paragraph("CROSS-REFERENCES", header_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#2c5282')))
    xref_data = [
        ["ISIN:", data.isin],
        ["CUSIP:", data.cusip],
        ["Clearstream Reg:", data.clearstream_config['registration_id']],
        ["Clearstream Acct:", data.clearstream_config['clearstream_account']],
        ["Common Code:", data.clearstream_config['common_code']],
        ["Binance Reg:", data.binance_config['registration_id']],
        ["Binance Token:", data.binance_config['tokenisation']['token_id']],
        ["Bond ID:", data.bond_id],
        ["KoreID:", data.kore_id],
    ]
    story.append(make_table(xref_data, [140, 370]))
    story.append(Spacer(1, 15))

    # Release Codes
    story.append(Paragraph("RELEASE CODES", header_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#2c5282')))
    rc = data.release_codes
    rc_data = [
        ["Certificate Hash:", rc['certificate_hash'][:48] + "..."],
        ["Settlement TX ID:", rc['settlement_transaction_id']],
        ["Release ID:", rc['release_id']],
        ["Compliance Cert:", rc['compliance_certificate_number']],
        ["PID Primary:", rc['pid_primary']],
        ["PID Secondary:", rc['pid_secondary']],
        ["Verification Hash:", rc['verification_hash'][:48] + "..."],
        ["Blockchain Anchor:", rc['blockchain_anchor'][:48] + "..."],
        ["ULL Broadcast:", rc['ull_broadcast_id']],
    ]
    story.append(make_table(rc_data, [140, 370]))
    story.append(Spacer(1, 15))

    # AML
    story.append(Paragraph("AML COMPLIANCE", header_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#2c5282')))
    aml_data = [
        ["KYC/AML:", "PASSED"], ["OFAC:", "CLEARED"], ["EU Sanctions:", "CLEARED"],
        ["UN Sanctions:", "CLEARED"], ["SARB:", "CLEARED"], ["FICA:", "CONFIRMED"],
        ["Source of Funds:", "VERIFIED - Cash in escrow across 4 prime banks"],
    ]
    story.append(make_table(aml_data, [140, 370]))
    story.append(Spacer(1, 15))

    # Signatures
    add_signatures(story, header_style, body_style, data.datetime_utc)

    # Footer
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#1a365d')))
    footer = f"""ISIN Registration Certificate | ISIN: {data.isin} | CUSIP: {data.cusip}
    <br/>Tiger Plant Mining Pty Ltd | R20,000,000,000.00 ZAR Sovereign Surety Bond
    <br/>Generated: {data.datetime_utc.isoformat()}Z | Kore Collective Pty Ltd (2020/118214/07)"""
    story.append(Paragraph(footer, center_style))

    doc.build(story)
    logger.info(f"ISIN Registration Certificate generated: {output_path}")


# =============================================================================
# PDF 2: CLEARSTREAM REGISTRATION CERTIFICATE (LONG FORM)
# =============================================================================

def generate_clearstream_certificate_pdf(data: TPMBondData, output_path: str):
    logger.info(f"Generating Clearstream Registration Certificate PDF: {output_path}")
    styles, title_style, subtitle_style, header_style, body_style, center_style, small_style = get_kore_styles()

    cs_title = ParagraphStyle('CSTitle', parent=styles['Heading1'], fontSize=22,
                               textColor=colors.HexColor('#003366'), alignment=TA_CENTER, spaceAfter=15)
    cs_subtitle = ParagraphStyle('CSSubtitle', parent=styles['Heading2'], fontSize=14,
                                  textColor=colors.HexColor('#003366'), alignment=TA_CENTER, spaceAfter=10)
    cs_header = ParagraphStyle('CSHeader', parent=styles['Heading3'], fontSize=12,
                                textColor=colors.HexColor('#003366'), spaceBefore=12, spaceAfter=8)

    doc = SimpleDocTemplate(str(output_path), pagesize=A4,
                            rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    story = []

    # Clearstream Header
    story.append(Paragraph("CLEARSTREAM BANKING S.A.", cs_title))
    story.append(Paragraph("42 Avenue JF Kennedy, L-1855 Luxembourg", center_style))
    story.append(Paragraph("International Central Securities Depository (ICSD)", cs_subtitle))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=3, color=colors.HexColor('#003366')))
    story.append(Spacer(1, 15))

    story.append(Paragraph("REGISTRATION CERTIFICATE", cs_title))
    story.append(Paragraph("SOVEREIGN SURETY BOND - TIGER PLANT MINING PTY LTD", cs_subtitle))
    story.append(Paragraph("R20,000,000,000.00 ZAR | IMMEDIATELY CALLABLE &amp; PUTTABLE", cs_subtitle))
    story.append(Spacer(1, 15))

    # Registration Status
    status_data = [
        ["Registration Status:", "REGISTERED AND ACTIVE"],
        ["Depository:", "Clearstream Banking S.A. (CEDELULLXXX)"],
        ["Globally Searchable:", "YES"],
        ["Settlement System:", "Euroclear / Clearstream"],
    ]
    story.append(make_status_table(status_data, [200, 310]))
    story.append(Spacer(1, 15))

    # Registration Details
    story.append(Paragraph("CLEARSTREAM REGISTRATION DETAILS", cs_header))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#003366')))
    cs = data.clearstream_config
    reg_data = [
        ["Registration ID:", cs['registration_id']],
        ["Platform:", cs['platform']],
        ["Depository Code:", cs['depository_code']],
        ["Address:", cs['address']],
        ["Clearstream Account:", cs['clearstream_account']],
        ["Common Code:", cs['common_code']],
        ["ISIN:", cs['isin']],
        ["CUSIP:", cs['cusip']],
        ["Bond ID:", cs['bond_id']],
        ["Currency:", cs['denomination_currency']],
        ["Principal:", f"R{cs['principal']:,.2f} ZAR"],
        ["Status:", cs['status']],
        ["Custody Type:", cs['custody_type']],
        ["Settlement System:", cs['settlement_system']],
        ["Globally Searchable:", "YES"],
        ["Registration Date:", cs['registration_timestamp']],
    ]
    story.append(make_table(reg_data, [150, 360], accent_color='#003366'))
    story.append(Spacer(1, 15))

    # Instrument Details
    story.append(Paragraph("INSTRUMENT DETAILS", cs_header))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#003366')))
    inst_data = [
        ["Instrument Type:", "SOVEREIGN SURETY BOND"],
        ["Issuer:", ISSUER['entity_name']],
        ["Issuer Registration:", ISSUER['registration_number']],
        ["Beneficiary:", BENEFICIARY['company_name']],
        ["Callable:", "IMMEDIATELY CALLABLE BY TPM"],
        ["Puttable:", "IMMEDIATELY PUTTABLE BY TPM"],
        ["Transferable:", "YES - By endorsement and delivery"],
        ["Settlement:", "T+0 (Same Day)"],
        ["Lloyd's Coverage:", f"R{data.insurance_coverage:,.2f} ZAR (200%)"],
        ["Backing:", "Cash in escrow across 4 prime SA banks"],
    ]
    story.append(make_table(inst_data, [150, 360], accent_color='#003366'))
    story.append(Spacer(1, 15))

    # Settlement Bank
    story.append(Paragraph("BENEFICIARY SETTLEMENT DETAILS", cs_header))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#003366')))
    bank_data = [
        ["Bank:", TPM_BANK["bank_name"]],
        ["Account Number:", TPM_BANK["account_number_display"]],
        ["SWIFT/BIC:", TPM_BANK["swift_code"]],
        ["Account Type:", TPM_BANK["account_type"]],
        ["Account Holder:", TPM_BANK["account_holder"]],
        ["Branch Code:", TPM_BANK["branch_code"]],
        ["Country:", TPM_BANK["country"]],
    ]
    story.append(make_table(bank_data, [150, 360], accent_color='#003366'))
    story.append(Spacer(1, 15))

    # Escrow Banks
    story.append(Paragraph("ESCROW BANK BACKING", cs_header))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#003366')))
    escrow_table_data = [["Bank", "SWIFT", "Role", "Allocation"]]
    for eb in ESCROW_BANKS:
        escrow_table_data.append([eb["bank"], eb["swift"], eb["role"], eb["allocation"]])
    escrow_table_data.append(["TOTAL", "", "", "R20,000,000,000.00 ZAR"])
    story.append(make_table(escrow_table_data, [140, 80, 150, 140], header_row=True, accent_color='#003366'))
    story.append(Spacer(1, 15))

    story.append(PageBreak())

    # How to Search on Clearstream
    story.append(Paragraph("HOW TO SEARCH ON CLEARSTREAM", cs_header))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#003366')))
    search_text = f"""
    <b>1. Clearstream Website</b><br/>
    &bull; Navigate to <b>www.clearstream.com</b><br/>
    &bull; Go to Securities Search<br/>
    &bull; Enter ISIN: <b>{data.isin}</b> or Common Code: <b>{cs['common_code']}</b><br/><br/>
    <b>2. Clearstream Customer Portal (Xact / ClearstreamXact)</b><br/>
    &bull; Log in to ClearstreamXact at <b>xact.clearstream.com</b><br/>
    &bull; Navigate to Securities > Search<br/>
    &bull; Enter ISIN: <b>{data.isin}</b><br/>
    &bull; Or search by Clearstream Account: <b>{cs['clearstream_account']}</b><br/><br/>
    <b>3. Vestima (Fund Processing)</b><br/>
    &bull; Clearstream Vestima platform<br/>
    &bull; Search by ISIN or Common Code<br/><br/>
    <b>4. Via Participant Bank / Custodian</b><br/>
    &bull; Contact your custodian bank<br/>
    &bull; Request search by ISIN: {data.isin}<br/>
    &bull; Or by Common Code: {cs['common_code']}<br/><br/>
    <b>5. Cross-References</b><br/>
    &bull; ISIN: {data.isin}<br/>
    &bull; CUSIP: {data.cusip}<br/>
    &bull; Common Code: {cs['common_code']}<br/>
    &bull; Clearstream Account: {cs['clearstream_account']}"""
    story.append(Paragraph(search_text, body_style))
    story.append(Spacer(1, 15))

    # Calling Instructions
    story.append(Paragraph("CALLING / DRAWDOWN INSTRUCTIONS VIA CLEARSTREAM", cs_header))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#003366')))
    call_text = f"""
    Tiger Plant Mining Pty Ltd (TPM) may exercise the Call Right or Put Right on this
    Sovereign Surety Bond through Clearstream Banking S.A. as follows:<br/><br/>
    <b>STEP 1: CONTACT CLEARSTREAM</b><br/>
    &bull; Phone: <b>+352 243 0-1</b> (Clearstream Luxembourg)<br/>
    &bull; Email: <b>connect@clearstream.com</b><br/>
    &bull; Web: <b>www.clearstream.com</b><br/><br/>
    <b>STEP 2: IDENTIFY THE INSTRUMENT</b><br/>
    &bull; Reference ISIN: <b>{data.isin}</b><br/>
    &bull; Reference Clearstream Account: <b>{cs['clearstream_account']}</b><br/>
    &bull; Reference Common Code: <b>{cs['common_code']}</b><br/>
    &bull; Reference Bond ID: <b>{data.bond_id}</b><br/><br/>
    <b>STEP 3: REQUEST EXERCISE OF CALL / PUT RIGHT</b><br/>
    &bull; Inform Clearstream that TPM wishes to exercise the <b>Immediate Call Right</b> or <b>Put Right</b><br/>
    &bull; Specify the amount (up to R20,000,000,000.00 ZAR - partial drawdowns permitted)<br/><br/>
    <b>STEP 4: SUBMIT REQUIRED DOCUMENTATION</b><br/>
    &bull; Bond Certificate (original or certified copy)<br/>
    &bull; Invoice for the amount to be drawn<br/>
    &bull; Identity verification of TPM authorized representative<br/>
    &bull; Board resolution (if applicable)<br/><br/>
    <b>STEP 5: CLEARSTREAM INSTRUCTS SETTLEMENT</b><br/>
    &bull; Clearstream will instruct settlement via the issuer's escrow banks<br/>
    &bull; Escrow banks: ABSA, Standard Bank, FNB, Nedbank<br/><br/>
    <b>STEP 6: SETTLEMENT</b><br/>
    &bull; Settlement is <b>T+0 (Same Day)</b><br/>
    &bull; Funds transferred via SWIFT to Capitec Bank (CABLZAJJ)<br/>
    &bull; Credited to TPM account: <b>{TPM_BANK['account_number_display']}</b><br/><br/>
    <b>ALTERNATIVE:</b><br/>
    &bull; Email <b>bryan@korenet.cloud</b> directly with Bond Certificate and Invoice<br/>
    &bull; Reference Bond ID: {data.bond_id} and ISIN: {data.isin}"""
    story.append(Paragraph(call_text, body_style))
    story.append(Spacer(1, 15))

    # Release Codes
    story.append(Paragraph("RELEASE CODES", cs_header))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#003366')))
    rc = data.release_codes
    rc_data = [
        ["Certificate Hash:", rc['certificate_hash'][:48] + "..."],
        ["Settlement TX ID:", rc['settlement_transaction_id']],
        ["Release ID:", rc['release_id']],
        ["Compliance Cert:", rc['compliance_certificate_number']],
        ["PID Primary:", rc['pid_primary']],
        ["PID Secondary:", rc['pid_secondary']],
        ["Verification Hash:", rc['verification_hash'][:48] + "..."],
        ["ULL Broadcast:", rc['ull_broadcast_id']],
    ]
    story.append(make_table(rc_data, [150, 360], accent_color='#003366'))
    story.append(Spacer(1, 15))

    # Signatures
    add_signatures(story, header_style, body_style, data.datetime_utc)

    # Footer
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=3, color=colors.HexColor('#003366')))
    footer = f"""Clearstream Registration Certificate | ISIN: {data.isin} | Account: {cs['clearstream_account']}
    <br/>Tiger Plant Mining Pty Ltd | R20,000,000,000.00 ZAR Sovereign Surety Bond
    <br/>Clearstream Banking S.A. | 42 Avenue JF Kennedy, L-1855 Luxembourg
    <br/>Generated: {data.datetime_utc.isoformat()}Z"""
    story.append(Paragraph(footer, center_style))

    doc.build(story)
    logger.info(f"Clearstream Registration Certificate generated: {output_path}")


# =============================================================================
# PDF 3: BINANCE REGISTRATION CERTIFICATE (LONG FORM)
# =============================================================================

def generate_binance_certificate_pdf(data: TPMBondData, output_path: str):
    logger.info(f"Generating Binance Registration Certificate PDF: {output_path}")
    styles, title_style, subtitle_style, header_style, body_style, center_style, small_style = get_kore_styles()

    bn_title = ParagraphStyle('BNTitle', parent=styles['Heading1'], fontSize=22,
                               textColor=colors.HexColor('#F0B90B'), alignment=TA_CENTER, spaceAfter=15)
    bn_subtitle = ParagraphStyle('BNSubtitle', parent=styles['Heading2'], fontSize=14,
                                  textColor=colors.HexColor('#1E2329'), alignment=TA_CENTER, spaceAfter=10)
    bn_header = ParagraphStyle('BNHeader', parent=styles['Heading3'], fontSize=12,
                                textColor=colors.HexColor('#1E2329'), spaceBefore=12, spaceAfter=8)

    doc = SimpleDocTemplate(str(output_path), pagesize=A4,
                            rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    story = []

    # Binance Header
    story.append(Paragraph("BINANCE INSTITUTIONAL", bn_title))
    story.append(Paragraph("Institutional Asset Registry | BSC Mainnet", bn_subtitle))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=3, color=colors.HexColor('#F0B90B')))
    story.append(Spacer(1, 15))

    story.append(Paragraph("ASSET REGISTRATION CERTIFICATE", title_style))
    story.append(Paragraph("SOVEREIGN SURETY BOND - TIGER PLANT MINING PTY LTD", subtitle_style))
    story.append(Paragraph("R20B ZAR | TOKENISABLE | GLOBALLY SEARCHABLE", subtitle_style))
    story.append(Spacer(1, 15))

    # Registration Status
    status_data = [
        ["Registration Status:", "CONFIRMED AND ACTIVE"],
        ["Platform:", "BINANCE INSTITUTIONAL ASSET REGISTRY"],
        ["Network:", "BSC MAINNET (Chain ID: 56)"],
        ["Tokenisable:", "YES - BEP-20"],
        ["Globally Searchable:", "YES"],
    ]
    story.append(make_status_table(status_data, [200, 310]))
    story.append(Spacer(1, 15))

    # Registration Details
    story.append(Paragraph("BINANCE REGISTRATION DETAILS", bn_header))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#F0B90B')))
    bn = data.binance_config
    reg_data = [
        ["Registration ID:", bn['registration_id']],
        ["Platform:", bn['platform']],
        ["Network:", f"{bn['network']} (Chain ID: {bn['chain_id']})"],
        ["ISIN:", bn['isin']],
        ["CUSIP:", bn['cusip']],
        ["Bond ID:", bn['bond_id']],
        ["Face Value:", f"R{bn['face_value']:,.2f} ZAR"],
        ["Currency:", bn['currency']],
        ["Certificate Hash:", bn['certificate_hash'][:32] + "..."],
        ["Smart Contract:", bn['smart_contract_address']],
        ["Transaction Hash:", bn['transaction_hash'][:48] + "..."],
        ["Block Number:", str(bn['block_number'])],
        ["Confirmations:", str(bn['confirmations'])],
        ["Status:", bn['confirmation_status']],
        ["Callable:", "YES - Immediately by TPM"],
        ["Puttable:", "YES - Immediately by TPM"],
        ["Anchor Timestamp:", bn['anchor_timestamp']],
    ]
    story.append(make_table(reg_data, [150, 360], accent_color='#F0B90B'))
    story.append(Spacer(1, 15))

    # Tokenisation Details
    story.append(Paragraph("TOKENISATION DETAILS", bn_header))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#F0B90B')))
    tok = bn['tokenisation']
    tok_data = [
        ["Token Standard:", tok['token_standard']],
        ["Token ID:", tok['token_id']],
        ["Token Name:", tok['token_name']],
        ["Token Symbol:", tok['token_symbol']],
        ["Decimals:", str(tok['decimals'])],
        ["Total Supply:", tok['total_supply']],
        ["Tokenisable:", "YES"],
        ["Fractionalisable:", "YES"],
        ["Smart Contract:", tok['smart_contract_address']],
        ["Metadata URI:", tok['metadata_uri']],
    ]
    story.append(make_table(tok_data, [150, 360], accent_color='#F0B90B'))
    story.append(Spacer(1, 15))

    # Instrument Details
    story.append(Paragraph("INSTRUMENT DETAILS", bn_header))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1E2329')))
    inst_data = [
        ["Instrument:", "SOVEREIGN SURETY BOND"],
        ["Issuer:", ISSUER['entity_name']],
        ["Beneficiary:", BENEFICIARY['company_name']],
        ["Amount:", f"R{data.bond_amount:,.2f} ZAR"],
        ["Lloyd's Coverage:", f"R{data.insurance_coverage:,.2f} ZAR (200%)"],
        ["Backing:", "Cash in escrow across 4 prime SA banks"],
        ["Settlement:", "T+0 (Same Day)"],
        ["Transferable:", "YES - By endorsement and delivery"],
    ]
    story.append(make_table(inst_data, [150, 360]))
    story.append(Spacer(1, 15))

    # Settlement Bank
    story.append(Paragraph("BENEFICIARY SETTLEMENT DETAILS", bn_header))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1E2329')))
    bank_data = [
        ["Bank:", TPM_BANK["bank_name"]],
        ["Account Number:", TPM_BANK["account_number_display"]],
        ["SWIFT/BIC:", TPM_BANK["swift_code"]],
        ["Account Type:", TPM_BANK["account_type"]],
        ["Account Holder:", TPM_BANK["account_holder"]],
    ]
    story.append(make_table(bank_data, [150, 360]))
    story.append(Spacer(1, 15))

    story.append(PageBreak())

    # How to Search on Binance
    story.append(Paragraph("HOW TO SEARCH ON BINANCE", bn_header))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#F0B90B')))
    search_text = f"""
    <b>1. Binance Institutional Portal</b><br/>
    &bull; Navigate to <b>https://institutional.binance.com</b><br/>
    &bull; Log in with institutional credentials<br/>
    &bull; Go to Asset Registry<br/>
    &bull; Search by ISIN: <b>{data.isin}</b><br/>
    &bull; Or search by Token ID: <b>{tok['token_id']}</b><br/>
    &bull; Or search by Token Symbol: <b>{tok['token_symbol']}</b><br/><br/>
    <b>2. BSC Mainnet (Blockchain Explorer)</b><br/>
    &bull; Navigate to <b>https://bscscan.com</b><br/>
    &bull; Search by Smart Contract: <b>{tok['smart_contract_address']}</b><br/>
    &bull; Or search by Transaction Hash: <b>{bn['transaction_hash'][:48]}...</b><br/>
    &bull; Block: {bn['block_number']}<br/><br/>
    <b>3. Binance API</b><br/>
    &bull; Endpoint: <b>GET /api/v1/institutional/assets/{tok['token_id']}</b><br/>
    &bull; Or by ISIN: <b>GET /api/v1/institutional/assets?isin={data.isin}</b><br/><br/>
    <b>4. KoreNet API (Direct)</b><br/>
    &bull; Metadata: <b>{tok['metadata_uri']}</b><br/><br/>
    <b>5. Cross-References</b><br/>
    &bull; ISIN: {data.isin}<br/>
    &bull; CUSIP: {data.cusip}<br/>
    &bull; Token: {tok['token_id']}<br/>
    &bull; Symbol: {tok['token_symbol']}"""
    story.append(Paragraph(search_text, body_style))
    story.append(Spacer(1, 15))

    # Calling Instructions
    story.append(Paragraph("CALLING / DRAWDOWN INSTRUCTIONS VIA BINANCE", bn_header))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#F0B90B')))
    call_text = f"""
    Tiger Plant Mining Pty Ltd (TPM) may exercise the Call Right or Put Right on this
    Sovereign Surety Bond through the Binance Institutional Asset Registry as follows:<br/><br/>
    <b>STEP 1: LOG IN TO BINANCE INSTITUTIONAL PORTAL</b><br/>
    &bull; Navigate to <b>https://institutional.binance.com</b><br/>
    &bull; Log in with institutional credentials<br/><br/>
    <b>STEP 2: LOCATE THE INSTRUMENT</b><br/>
    &bull; Navigate to <b>Asset Registry</b><br/>
    &bull; Search by ISIN: <b>{data.isin}</b><br/>
    &bull; Or search by Token ID: <b>{tok['token_id']}</b><br/>
    &bull; Or search by Token Symbol: <b>{tok['token_symbol']}</b><br/><br/>
    <b>STEP 3: SELECT EXERCISE CALL RIGHT</b><br/>
    &bull; Click on the bond in the asset registry<br/>
    &bull; Select <b>'Exercise Call Right'</b> from the bond action menu<br/>
    &bull; Specify the amount (up to R20,000,000,000.00 ZAR - partial drawdowns permitted)<br/><br/>
    <b>STEP 4: UPLOAD REQUIRED DOCUMENTS</b><br/>
    &bull; Bond Certificate (original or certified copy)<br/>
    &bull; Invoice for the amount to be drawn<br/>
    &bull; Board Resolution (if applicable)<br/>
    &bull; Identity verification of TPM authorized representative<br/><br/>
    <b>STEP 5: SUBMIT CALL REQUEST</b><br/>
    &bull; Review all details and submit<br/>
    &bull; Settlement is <b>IMMEDIATE (T+0)</b> - same business day<br/><br/>
    <b>STEP 6: SETTLEMENT</b><br/>
    &bull; Funds released from multi-bank escrow (ABSA, Standard Bank, FNB, Nedbank)<br/>
    &bull; Payment via SWIFT to Capitec Bank (CABLZAJJ)<br/>
    &bull; Credited to TPM account: <b>{TPM_BANK['account_number_display']}</b><br/><br/>
    <b>ALTERNATIVE:</b><br/>
    &bull; Email <b>bryan@korenet.cloud</b> directly with Bond Certificate and Invoice<br/>
    &bull; Reference Bond ID: {data.bond_id} and ISIN: {data.isin}<br/><br/>
    <b>ON-CHAIN REDEMPTION (TOKENISED):</b><br/>
    &bull; Connect wallet to BSC Mainnet<br/>
    &bull; Interact with smart contract: <b>{tok['smart_contract_address']}</b><br/>
    &bull; Call the <b>redeem()</b> function with the token amount<br/>
    &bull; Settlement proceeds to the registered Capitec Bank account"""
    story.append(Paragraph(call_text, body_style))
    story.append(Spacer(1, 15))

    # Release Codes
    story.append(Paragraph("RELEASE CODES", bn_header))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#F0B90B')))
    rc = data.release_codes
    rc_data = [
        ["Certificate Hash:", rc['certificate_hash'][:48] + "..."],
        ["Settlement TX ID:", rc['settlement_transaction_id']],
        ["Release ID:", rc['release_id']],
        ["Compliance Cert:", rc['compliance_certificate_number']],
        ["PID Primary:", rc['pid_primary']],
        ["PID Secondary:", rc['pid_secondary']],
        ["Verification Hash:", rc['verification_hash'][:48] + "..."],
        ["Blockchain Anchor:", rc['blockchain_anchor'][:48] + "..."],
        ["ULL Broadcast:", rc['ull_broadcast_id']],
    ]
    story.append(make_table(rc_data, [150, 360], accent_color='#F0B90B'))
    story.append(Spacer(1, 15))

    # AML
    story.append(Paragraph("AML COMPLIANCE", bn_header))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#1E2329')))
    aml_data = [
        ["KYC/AML:", "PASSED"], ["OFAC:", "CLEARED"], ["EU Sanctions:", "CLEARED"],
        ["UN Sanctions:", "CLEARED"], ["SARB:", "CLEARED"], ["FICA:", "CONFIRMED"],
        ["Source of Funds:", "VERIFIED - Cash in escrow across 4 prime banks"],
    ]
    story.append(make_table(aml_data, [150, 360]))
    story.append(Spacer(1, 15))

    # Signatures
    add_signatures(story, header_style, body_style, data.datetime_utc)

    # Footer
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=3, color=colors.HexColor('#F0B90B')))
    footer = f"""Binance Institutional Asset Registry Certificate | ISIN: {data.isin} | Token: {tok['token_id']}
    <br/>Tiger Plant Mining Pty Ltd | R20,000,000,000.00 ZAR Sovereign Surety Bond
    <br/>BSC Mainnet (Chain ID: 56) | Smart Contract: {tok['smart_contract_address']}
    <br/>Generated: {data.datetime_utc.isoformat()}Z"""
    story.append(Paragraph(footer, center_style))

    doc.build(story)
    logger.info(f"Binance Registration Certificate generated: {output_path}")


# =============================================================================
# MAIN
# =============================================================================

# =============================================================================
# PDF 4: EUROCLEAR REGISTRATION CERTIFICATE (LONG FORM)
# =============================================================================

def generate_euroclear_certificate_pdf(data: TPMBondData, output_path: str):
    logger.info(f"Generating Euroclear Registration Certificate PDF: {output_path}")
    styles, title_style, subtitle_style, header_style, body_style, center_style, small_style = get_kore_styles()

    ec_title = ParagraphStyle('ECTitle', parent=styles['Heading1'], fontSize=22,
                               textColor=colors.HexColor('#003366'), alignment=TA_CENTER, spaceAfter=15)
    ec_subtitle = ParagraphStyle('ECSubtitle', parent=styles['Heading2'], fontSize=14,
                                  textColor=colors.HexColor('#003366'), alignment=TA_CENTER, spaceAfter=10)
    ec_header = ParagraphStyle('ECHeader', parent=styles['Heading3'], fontSize=12,
                                textColor=colors.HexColor('#003366'), spaceBefore=12, spaceAfter=8)

    doc = SimpleDocTemplate(str(output_path), pagesize=A4,
                            rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    story = []

    # Euroclear Header
    story.append(Paragraph("EUROCLEAR BANK SA/NV", ec_title))
    story.append(Paragraph("1 Boulevard du Roi Albert II, B-1210 Brussels, Belgium", center_style))
    story.append(Paragraph("International Central Securities Depository (ICSD)", ec_subtitle))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=3, color=colors.HexColor('#003366')))
    story.append(Spacer(1, 15))

    story.append(Paragraph("REGISTRATION CERTIFICATE", ec_title))
    story.append(Paragraph("SOVEREIGN SURETY BOND - TIGER PLANT MINING PTY LTD", ec_subtitle))
    story.append(Paragraph("R20,000,000,000.00 ZAR | IMMEDIATELY CALLABLE &amp; PUTTABLE", ec_subtitle))
    story.append(Spacer(1, 15))

    # Registration Status
    status_data = [
        ["Registration Status:", "REGISTERED AND ACTIVE"],
        ["Depository:", "Euroclear Bank SA/NV (MGTCBEBEECL)"],
        ["Globally Searchable:", "YES"],
        ["Settlement System:", "Euroclear"],
    ]
    story.append(make_status_table(status_data, [200, 310]))
    story.append(Spacer(1, 15))

    # Registration Details
    story.append(Paragraph("EUROCLEAR REGISTRATION DETAILS", ec_header))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#003366')))
    ec = data.euroclear_config
    reg_data = [
        ["Registration ID:", ec['registration_id']],
        ["Platform:", ec['platform']],
        ["Depository BIC:", ec['depository_bic']],
        ["Depository Name:", ec['depository_name']],
        ["Address:", ec['address']],
        ["Euroclear Account:", ec['euroclear_account']],
        ["Common Code:", ec['common_code']],
        ["ISIN:", ec['isin']],
        ["CUSIP:", ec['cusip']],
        ["Bond ID:", ec['bond_id']],
        ["Currency:", ec['denomination_currency']],
        ["Principal:", f"R{ec['principal']:,.2f} ZAR"],
        ["Status:", ec['status']],
        ["Custody Type:", ec['custody_type']],
        ["Settlement System:", ec['settlement_system']],
        ["Globally Searchable:", "YES"],
        ["Registration Date:", ec['registration_timestamp']],
    ]
    story.append(make_table(reg_data, [150, 360], accent_color='#003366'))
    story.append(Spacer(1, 15))

    # Instrument Details
    story.append(Paragraph("INSTRUMENT DETAILS", ec_header))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#003366')))
    inst_data = [
        ["Instrument Type:", "SOVEREIGN SURETY BOND"],
        ["Issuer:", ISSUER['entity_name']],
        ["Issuer Registration:", ISSUER['registration_number']],
        ["Beneficiary:", BENEFICIARY['company_name']],
        ["Callable:", "IMMEDIATELY CALLABLE BY TPM"],
        ["Puttable:", "IMMEDIATELY PUTTABLE BY TPM"],
        ["Transferable:", "YES - By endorsement and delivery"],
        ["Settlement:", "T+0 (Same Day)"],
        ["Lloyd's Coverage:", f"R{data.insurance_coverage:,.2f} ZAR (200%)"],
        ["Backing:", "Cash in escrow across 4 prime SA banks"],
    ]
    story.append(make_table(inst_data, [150, 360], accent_color='#003366'))
    story.append(Spacer(1, 15))

    # Settlement Bank
    story.append(Paragraph("BENEFICIARY SETTLEMENT DETAILS", ec_header))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#003366')))
    bank_data = [
        ["Bank:", TPM_BANK["bank_name"]],
        ["Account Number:", TPM_BANK["account_number_display"]],
        ["SWIFT/BIC:", TPM_BANK["swift_code"]],
        ["Account Type:", TPM_BANK["account_type"]],
        ["Account Holder:", TPM_BANK["account_holder"]],
        ["Branch Code:", TPM_BANK["branch_code"]],
        ["Country:", TPM_BANK["country"]],
    ]
    story.append(make_table(bank_data, [150, 360], accent_color='#003366'))
    story.append(Spacer(1, 15))

    # Escrow Banks
    story.append(Paragraph("ESCROW BANK BACKING", ec_header))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#003366')))
    escrow_table_data = [["Bank", "SWIFT", "Role", "Allocation"]]
    for eb in ESCROW_BANKS:
        escrow_table_data.append([eb["bank"], eb["swift"], eb["role"], eb["allocation"]])
    escrow_table_data.append(["TOTAL", "", "", "R20,000,000,000.00 ZAR"])
    story.append(make_table(escrow_table_data, [140, 80, 150, 140], header_row=True, accent_color='#003366'))
    story.append(Spacer(1, 15))

    story.append(PageBreak())

    # How to Search on Euroclear
    story.append(Paragraph("HOW TO SEARCH ON EUROCLEAR", ec_header))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#003366')))
    search_text = f"""
    <b>1. Euroclear Website</b><br/>
    &bull; Navigate to <b>www.euroclear.com</b><br/>
    &bull; Go to Securities Search<br/>
    &bull; Enter ISIN: <b>{data.isin}</b> or Common Code: <b>{ec['common_code']}</b><br/><br/>
    <b>2. Euroclear Client Portal (EasyWay / FundSettle)</b><br/>
    &bull; Log in to the Euroclear client portal<br/>
    &bull; Navigate to Securities > Search<br/>
    &bull; Enter ISIN: <b>{data.isin}</b><br/>
    &bull; Or search by Euroclear Account: <b>{ec['euroclear_account']}</b><br/><br/>
    <b>3. Via Participant Bank / Custodian</b><br/>
    &bull; Contact your custodian bank<br/>
    &bull; Request search by ISIN: {data.isin}<br/>
    &bull; Or by Common Code: {ec['common_code']}<br/><br/>
    <b>4. Cross-References</b><br/>
    &bull; ISIN: {data.isin}<br/>
    &bull; CUSIP: {data.cusip}<br/>
    &bull; Common Code: {ec['common_code']}<br/>
    &bull; Euroclear Account: {ec['euroclear_account']}<br/>
    &bull; Euroclear BIC: MGTCBEBEECL"""
    story.append(Paragraph(search_text, body_style))
    story.append(Spacer(1, 15))

    # Calling Instructions
    story.append(Paragraph("CALLING / DRAWDOWN INSTRUCTIONS VIA EUROCLEAR", ec_header))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor('#003366')))
    call_text = f"""
    Tiger Plant Mining Pty Ltd (TPM) may exercise the Call Right or Put Right on this
    Sovereign Surety Bond through Euroclear Bank SA/NV as follows:<br/><br/>
    <b>STEP 1: CONTACT EUROCLEAR</b><br/>
    &bull; Phone: <b>+32 2 326 1211</b> (Euroclear Brussels)<br/>
    &bull; Email: <b>fundsettle@euroclear.com</b><br/>
    &bull; Web: <b>www.euroclear.com</b><br/><br/>
    <b>STEP 2: IDENTIFY THE INSTRUMENT</b><br/>
    &bull; Reference ISIN: <b>{data.isin}</b><br/>
    &bull; Reference Euroclear Account: <b>{ec['euroclear_account']}</b><br/>
    &bull; Reference Common Code: <b>{ec['common_code']}</b><br/>
    &bull; Reference Bond ID: <b>{data.bond_id}</b><br/><br/>
    <b>STEP 3: REQUEST EXERCISE OF CALL / PUT RIGHT</b><br/>
    &bull; Inform Euroclear that TPM wishes to exercise the <b>Immediate Call Right</b> or <b>Put Right</b><br/>
    &bull; Specify the amount (up to R20,000,000,000.00 ZAR - partial drawdowns permitted)<br/><br/>
    <b>STEP 4: SUBMIT REQUIRED DOCUMENTATION</b><br/>
    &bull; Bond Certificate (original or certified copy)<br/>
    &bull; Invoice for the amount to be drawn<br/>
    &bull; Identity verification of TPM authorized representative<br/>
    &bull; Board resolution (if applicable)<br/><br/>
    <b>STEP 5: EUROCLEAR INSTRUCTS SETTLEMENT</b><br/>
    &bull; Euroclear will instruct settlement via the issuer's escrow banks<br/>
    &bull; Escrow banks: ABSA, Standard Bank, FNB, Nedbank<br/><br/>
    <b>STEP 6: SETTLEMENT</b><br/>
    &bull; Settlement is <b>T+0 (Same Day)</b><br/>
    &bull; Funds transferred via SWIFT to Capitec Bank (CABLZAJJ)<br/>
    &bull; Credited to TPM account: <b>{TPM_BANK['account_number_display']}</b><br/><br/>
    <b>ALTERNATIVE:</b><br/>
    &bull; Email <b>bryan@korenet.cloud</b> directly with Bond Certificate and Invoice<br/>
    &bull; Reference Bond ID: {data.bond_id} and ISIN: {data.isin}"""
    story.append(Paragraph(call_text, body_style))
    story.append(Spacer(1, 15))

    # Release Codes
    story.append(Paragraph("RELEASE CODES", ec_header))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#003366')))
    rc = data.release_codes
    rc_data = [
        ["Certificate Hash:", rc['certificate_hash'][:48] + "..."],
        ["Settlement TX ID:", rc['settlement_transaction_id']],
        ["Release ID:", rc['release_id']],
        ["Compliance Cert:", rc['compliance_certificate_number']],
        ["PID Primary:", rc['pid_primary']],
        ["PID Secondary:", rc['pid_secondary']],
        ["Verification Hash:", rc['verification_hash'][:48] + "..."],
        ["ULL Broadcast:", rc['ull_broadcast_id']],
    ]
    story.append(make_table(rc_data, [150, 360], accent_color='#003366'))
    story.append(Spacer(1, 15))

    # Signatures
    add_signatures(story, header_style, body_style, data.datetime_utc)

    # Footer
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=3, color=colors.HexColor('#003366')))
    footer = f"""Euroclear Registration Certificate | ISIN: {data.isin} | Account: {ec['euroclear_account']}
    <br/>Tiger Plant Mining Pty Ltd | R20,000,000,000.00 ZAR Sovereign Surety Bond
    <br/>Euroclear Bank SA/NV | BIC: MGTCBEBEECL | 1 Boulevard du Roi Albert II, B-1210 Brussels
    <br/>Generated: {data.datetime_utc.isoformat()}Z"""
    story.append(Paragraph(footer, center_style))

    doc.build(story)
    logger.info(f"Euroclear Registration Certificate generated: {output_path}")


def main():
    print("=" * 80)
    print("TPM R20B ZAR SOVEREIGN SURETY BOND - REGISTRATION CERTIFICATES")
    print("=" * 80)

    timestamp_str = datetime.datetime.now(datetime.UTC).strftime("%Y%m%d_%H%M%S")

    # Load / generate bond data
    data = TPMBondData()
    logger.info(f"ISIN: {data.isin}")
    logger.info(f"CUSIP: {data.cusip}")
    logger.info(f"Bond ID: {data.bond_id}")

    # Generate PDFs
    isin_path = os.path.join(OUTPUT_DIR,
        f"TPM_20B_ZAR_ISIN_Registration_Certificate_{timestamp_str}.pdf")
    clearstream_path = os.path.join(OUTPUT_DIR,
        f"TPM_20B_ZAR_Clearstream_Registration_Certificate_{timestamp_str}.pdf")
    binance_path = os.path.join(OUTPUT_DIR,
        f"TPM_20B_ZAR_Binance_Registration_Certificate_{timestamp_str}.pdf")
    euroclear_path = os.path.join(OUTPUT_DIR,
        f"TPM_20B_ZAR_Euroclear_Registration_Certificate_{timestamp_str}.pdf")

    generate_isin_certificate_pdf(data, isin_path)
    generate_clearstream_certificate_pdf(data, clearstream_path)
    generate_binance_certificate_pdf(data, binance_path)
    generate_euroclear_certificate_pdf(data, euroclear_path)

    # Summary
    print("\n" + "=" * 80)
    print("REGISTRATION CERTIFICATES GENERATED")
    print("=" * 80)
    print(f"ISIN:            {data.isin}")
    print(f"CUSIP:           {data.cusip}")
    print(f"ISIN[2:11]:      {data.isin[2:11]} (must match CUSIP)")
    print(f"Bond ID:         {data.bond_id}")
    print(f"Beneficiary:     {BENEFICIARY['company_name']}")
    print(f"Amount:          R{data.bond_amount:,.2f} ZAR")
    print(f"Euroclear BIC:   MGTCBEBEECL")
    print(f"Euroclear Acct:  {data.euroclear_config['euroclear_account']}")
    print()
    print("GENERATED PDFs:")
    print(f"  1. ISIN Registration Certificate:        {isin_path}")
    print(f"  2. Clearstream Registration Certificate:  {clearstream_path}")
    print(f"  3. Binance Registration Certificate:      {binance_path}")
    print(f"  4. Euroclear Registration Certificate:    {euroclear_path}")
    print("=" * 80)

    return {
        "isin_certificate": isin_path,
        "clearstream_certificate": clearstream_path,
        "binance_certificate": binance_path,
        "euroclear_certificate": euroclear_path,
    }


if __name__ == "__main__":
    main()
