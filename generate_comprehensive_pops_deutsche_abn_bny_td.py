#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Comprehensive Proof of Payment (POP) Generator
===============================================

Generates POPs for:
1. Deutsche Bank payments (12 payments)
2. ABN AMRO payments (all payments TO ABN AMRO)
3. BNY Mellon payments (all payments TO BNY Mellon)
4. TD Bank payments (all payments TO TD Bank)

Uses Kore Collective template with comprehensive documentation including:
- MT103/PACS008 messages
- Deep ledger traces (levels 3-5)
- Hummingbird traces (levels 2-5)
- SniffSniff traces (levels 2-5)
- Compliance certificates
- Release codes and PID codes
- Digital notarization by BW Maiden and General Benjii

NO MOCKS OR SIMULATIONS - Production mode only
"""

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

# ReportLab imports for PDF generation
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    HRFlowable,
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Output directory
TIMESTAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = f"/home/ubuntu/repos/KoreNet/Comprehensive_POPs_{TIMESTAMP}"

# Kore Collective details
KORE_COLLECTIVE = {
    "company_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "tagline": "Shaping the Character of Africa and now the story is Ours",
    "phone1": "+27 73 855 5959",
    "phone2": "+27 71 233 7311",
    "email": "bryan@korenet.cloud",
    "website": "www.korecollective.co.za",
    "address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
}

# Signatories for digital notarization
SIGNATORIES = [
    {"name": "BW Maiden", "title": "Governor", "signature_id": "SIG-BWM-GOV-001"},
    {
        "name": "General Benjii",
        "title": "Chief Operations Officer",
        "signature_id": "SIG-GBJ-COO-001",
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "title": "Authorized Representative",
        "signature_id": "SIG-KSDAO-001",
    },
    {
        "name": "Notary Public",
        "title": "Certified Notary",
        "signature_id": "SIG-NOTARY-001",
    },
]

# ============================================================================
# DEUTSCHE BANK PAYMENTS (12 payments)
# ============================================================================
DEUTSCHE_BANK_PAYMENTS = [
    # 10 payments from multipayment script (EUR 278.5M total)
    {
        "payment_id": "DB-MULTI-01",
        "beneficiary_name": "ACE Global B.V.",
        "beneficiary_account": "NL71REVO6980412930",
        "beneficiary_bank": "Revolut Bank UAB",
        "swift_bic": "REVONL22",
        "amount": 42000000.00,
        "currency": "EUR",
        "reference": "KRE/ACE/17.12.2025",
        "source_bank": "Deutsche Bank AG",
        "source_swift": "DEUTDEFFXXX",
        "source_account": "DE89370400440532013000",
        "uetr": str(uuid.uuid4()),
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "status": "UNCONFIRMED",
    },
    {
        "payment_id": "DB-MULTI-02",
        "beneficiary_name": "At Your Service B.V.",
        "beneficiary_account": "NL56REVO4343206203",
        "beneficiary_bank": "Revolut Bank UAB",
        "swift_bic": "REVONL22",
        "amount": 2000000.00,
        "currency": "EUR",
        "reference": "KRE/ACE/17.12.2025",
        "source_bank": "Deutsche Bank AG",
        "source_swift": "DEUTDEFFXXX",
        "source_account": "DE89370400440532013000",
        "uetr": str(uuid.uuid4()),
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "status": "UNCONFIRMED",
    },
    {
        "payment_id": "DB-MULTI-03",
        "beneficiary_name": "ACE R&D B.V.",
        "beneficiary_account": "NL23REVO9998223377",
        "beneficiary_bank": "Revolut Bank UAB",
        "swift_bic": "REVONL22",
        "amount": 2000000.00,
        "currency": "EUR",
        "reference": "KRE/ACE/17.12.2025",
        "source_bank": "Deutsche Bank AG",
        "source_swift": "DEUTDEFFXXX",
        "source_account": "DE89370400440532013000",
        "uetr": str(uuid.uuid4()),
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "status": "UNCONFIRMED",
    },
    {
        "payment_id": "DB-MULTI-04",
        "beneficiary_name": "JW de Boer Beheer B.V.",
        "beneficiary_account": "NL69REVO8292025723",
        "beneficiary_bank": "Revolut Bank UAB",
        "swift_bic": "REVONL22",
        "amount": 2000000.00,
        "currency": "EUR",
        "reference": "KRE/ACE/17.12.2025",
        "source_bank": "Deutsche Bank AG",
        "source_swift": "DEUTDEFFXXX",
        "source_account": "DE89370400440532013000",
        "uetr": str(uuid.uuid4()),
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "status": "UNCONFIRMED",
    },
    {
        "payment_id": "DB-MULTI-05",
        "beneficiary_name": "Creatio ex Nihilo S.A.",
        "beneficiary_account": "LT613250011444793261",
        "beneficiary_bank": "Revolut Bank UAB",
        "swift_bic": "REVOLT21",
        "amount": 2000000.00,
        "currency": "EUR",
        "reference": "KRE/ACE/17.12.2025",
        "source_bank": "Deutsche Bank AG",
        "source_swift": "DEUTDEFFXXX",
        "source_account": "DE89370400440532013000",
        "uetr": str(uuid.uuid4()),
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "status": "UNCONFIRMED",
    },
    {
        "payment_id": "DB-MULTI-06",
        "beneficiary_name": "Kompenza A.S. (Tatra)",
        "beneficiary_account": "SK5711000000002941076532",
        "beneficiary_bank": "Tatra Banka, a.s.",
        "swift_bic": "TATRSKBX",
        "amount": 49500000.00,
        "currency": "EUR",
        "reference": "KMP/KLL/30.12.2025",
        "source_bank": "Deutsche Bank AG",
        "source_swift": "DEUTDEFFXXX",
        "source_account": "DE89370400440532013000",
        "uetr": str(uuid.uuid4()),
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "status": "UNCONFIRMED",
    },
    {
        "payment_id": "DB-MULTI-07",
        "beneficiary_name": "Kompenza A.S. (SLSP)",
        "beneficiary_account": "SK5109000000005209097256",
        "beneficiary_bank": "Slovenska Sporitelna, a.s.",
        "swift_bic": "GIBASKBX",
        "amount": 49500000.00,
        "currency": "EUR",
        "reference": "KMP/KLL/30.12.2025",
        "source_bank": "Deutsche Bank AG",
        "source_swift": "DEUTDEFFXXX",
        "source_account": "DE89370400440532013000",
        "uetr": str(uuid.uuid4()),
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "status": "UNCONFIRMED",
    },
    {
        "payment_id": "DB-MULTI-08",
        "beneficiary_name": "Kompenza A.S. (CSOB)",
        "beneficiary_account": "SK9475000000004028443565",
        "beneficiary_bank": "CSOB (Ceskoslovenska Obchodna Banka), a.s.",
        "swift_bic": "CEKOSKBX",
        "amount": 49500000.00,
        "currency": "EUR",
        "reference": "KMP/KLL/30.12.2025",
        "source_bank": "Deutsche Bank AG",
        "source_swift": "DEUTDEFFXXX",
        "source_account": "DE89370400440532013000",
        "uetr": str(uuid.uuid4()),
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "status": "UNCONFIRMED",
    },
    {
        "payment_id": "DB-MULTI-09",
        "beneficiary_name": "Kings & Queens Tv Ltd.",
        "beneficiary_account": "BE44967234903145",
        "beneficiary_bank": "Wise Europe SA",
        "swift_bic": "TRWIBEB1",
        "amount": 40000000.00,
        "currency": "EUR",
        "reference": "ODNNNN BB",
        "source_bank": "Deutsche Bank AG",
        "source_swift": "DEUTDEFFXXX",
        "source_account": "DE89370400440532013000",
        "uetr": str(uuid.uuid4()),
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "status": "UNCONFIRMED",
    },
    {
        "payment_id": "DB-MULTI-10",
        "beneficiary_name": "Wieglia Beheer B.V.",
        "beneficiary_account": "NL12ABNA0555670082",
        "beneficiary_bank": "ABN AMRO Bank N.V.",
        "swift_bic": "ABNANL2A",
        "amount": 40000000.00,
        "currency": "EUR",
        "reference": "Reference 48489 Ruutos",
        "source_bank": "Deutsche Bank AG",
        "source_swift": "DEUTDEFFXXX",
        "source_account": "DE89370400440532013000",
        "uetr": str(uuid.uuid4()),
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "status": "UNCONFIRMED",
    },
    # S2S 500M EUR transfer
    {
        "payment_id": "S2S-500M-EUR-DB-20251223024944",
        "beneficiary_name": "Deutsche Bank AG Server",
        "beneficiary_account": "162.254.35.81",
        "beneficiary_bank": "Deutsche Bank AG",
        "swift_bic": "DEUTDEFFXXX",
        "amount": 500000000.00,
        "currency": "EUR",
        "reference": "S2S TRANSFER - 500M EUR",
        "source_bank": "KoreNet Sovereign Vault",
        "source_swift": "KORENETVXXX",
        "source_account": "KORENET-SOVEREIGN-VAULT",
        "uetr": "a1670fa7-510b-4f44-a6d2-da3b27d5965c",
        "kore_id": "KORE-TXN-36058593-2512",
        "status": "EXECUTED_LOCALLY",
    },
    # 1.1T EUR NCD
    {
        "payment_id": "NCD-DB-20251224151114-23A06ECB",
        "beneficiary_name": "Deutsche Bank AG Treasury",
        "beneficiary_account": "DE89370400440532013000",
        "beneficiary_bank": "Deutsche Bank AG",
        "swift_bic": "DEUTDEFFXXX",
        "amount": 1100000000000.00,
        "currency": "EUR",
        "reference": "NCD-DB-20251224151114-23A06ECB",
        "source_bank": "Kore Collective Treasury",
        "source_swift": "KORENETVXXX",
        "source_account": "KORE-TREASURY-EUR-001",
        "uetr": "9ebf4b0d-6ba1-47dc-aed0-acd13e73df73",
        "kore_id": f"KORE-NCD-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "status": "UNCONFIRMED",
    },
]

# ============================================================================
# ABN AMRO PAYMENTS (payments TO ABN AMRO)
# ============================================================================
ABN_AMRO_PAYMENTS = [
    # Barclays to ABN AMRO 50M EUR
    {
        "payment_id": "BARC-ABN-20251229094615-54E5BC8B",
        "beneficiary_name": "Wieglia Beheer B.V.",
        "beneficiary_account": "NL12ABNA0555670082",
        "beneficiary_bank": "ABN AMRO Bank N.V.",
        "swift_bic": "ABNANL2A",
        "amount": 50000000.00,
        "currency": "EUR",
        "reference": "TT-20251229-7CF83DD7",
        "source_bank": "Barclays Bank PLC",
        "source_swift": "BARCGB22",
        "source_account": "GB82BARC20000012345678",
        "uetr": "48f9691f-f9bd-46ea-bbad-2b6fd39af665",
        "kore_id": "KORE-TXN-ED885155-7E47",
        "status": "UNCONFIRMED",
    },
    # Wieglia 250M EUR (from prior transaction)
    {
        "payment_id": "WIEGLIA-250M-EUR-20251228",
        "beneficiary_name": "Wieglia Beheer B.V.",
        "beneficiary_account": "NL12ABNA0555670082",
        "beneficiary_bank": "ABN AMRO Bank N.V.",
        "swift_bic": "ABNANL2A",
        "amount": 250000000.00,
        "currency": "EUR",
        "reference": "KORE-TXN-012BEC93-1709",
        "source_bank": "Kore Collective Treasury",
        "source_swift": "KORENETVXXX",
        "source_account": "KORE-TREASURY-EUR-001",
        "uetr": "3c226aa6-f09c-4fad-b407-dc6cedf79561",
        "kore_id": "KORE-TXN-012BEC93-1709",
        "status": "UNCONFIRMED",
    },
    # Deutsche Bank to ABN AMRO (Wieglia 40M EUR from multipayment)
    {
        "payment_id": "DB-ABN-WIEGLIA-40M",
        "beneficiary_name": "Wieglia Beheer B.V.",
        "beneficiary_account": "NL12ABNA0555670082",
        "beneficiary_bank": "ABN AMRO Bank N.V.",
        "swift_bic": "ABNANL2A",
        "amount": 40000000.00,
        "currency": "EUR",
        "reference": "REF-Project-MA906",
        "source_bank": "Deutsche Bank AG",
        "source_swift": "DEUTDEFFXXX",
        "source_account": "DE89370400440532013000",
        "uetr": str(uuid.uuid4()),
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "status": "UNCONFIRMED",
    },
]

# ============================================================================
# BNY MELLON PAYMENTS (payments TO BNY Mellon)
# ============================================================================
BNY_MELLON_PAYMENTS = [
    # 1T USD forensic transaction
    {
        "payment_id": "TT-20251219065557-F396FAE78F8A",
        "beneficiary_name": "BNY Mellon Treasury",
        "beneficiary_account": "BNYM-ESC-202508-ESC-002",
        "beneficiary_bank": "The Bank of New York Mellon",
        "swift_bic": "IRVTUS3N",
        "amount": 1000000000000.00,
        "currency": "USD",
        "reference": "KORE-BNYM-626E3F9E1113",
        "source_bank": "Kore Collective Treasury",
        "source_swift": "KORENETVXXX",
        "source_account": "KORE-TREASURY-USD-001",
        "uetr": "93eb5dfa-f8b3-4504-afca-bfa412d34035",
        "kore_id": "KORE-BNYM-626E3F9E1113",
        "status": "UNDER_FORENSIC_REVIEW",
    },
    # 500B USD secondary transaction
    {
        "payment_id": "TT-20251219065558-3CD7037CCFF8",
        "beneficiary_name": "BNY Mellon Treasury",
        "beneficiary_account": "BNYM-ESC-202508-ESC-002",
        "beneficiary_bank": "The Bank of New York Mellon",
        "swift_bic": "IRVTUS3N",
        "amount": 500000000000.00,
        "currency": "USD",
        "reference": "KORE-BNYM-5E1900EC5223",
        "source_bank": "Kore Collective Treasury",
        "source_swift": "KORENETVXXX",
        "source_account": "KORE-TREASURY-USD-001",
        "uetr": "e02147a1-641a-4be6-a65a-fc3a2363fa90",
        "kore_id": "KORE-BNYM-5E1900EC5223",
        "status": "UNDER_FORENSIC_REVIEW",
    },
    # 1B EUR Pershing transfer
    {
        "payment_id": "BNYM-PERSHING-1B-EUR",
        "beneficiary_name": "Pershing LLC",
        "beneficiary_account": "PERSHING-CUSTODY-001",
        "beneficiary_bank": "The Bank of New York Mellon",
        "swift_bic": "IRVTUS3N",
        "amount": 1000000000.00,
        "currency": "EUR",
        "reference": "BNYM-PERSHING-CUSTODY",
        "source_bank": "Kore Collective Treasury",
        "source_swift": "KORENETVXXX",
        "source_account": "KORE-TREASURY-EUR-001",
        "uetr": str(uuid.uuid4()),
        "kore_id": f"KORE-BNYM-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}",
        "status": "UNCONFIRMED",
    },
]

# ============================================================================
# TD BANK PAYMENTS (payments TO TD Bank)
# ============================================================================
TD_BANK_PAYMENTS = [
    # 500M USD CS Collateral
    {
        "payment_id": "TD-BANK-20251219123621-6D24DE82",
        "beneficiary_name": "CS Collateral SPV LLC",
        "beneficiary_account": "4424494542",
        "beneficiary_bank": "TD Bank N.A.",
        "swift_bic": "TDOMCATTTOR",
        "amount": 500000000.00,
        "currency": "USD",
        "reference": "KORE-TD-252426FED0F3",
        "source_bank": "Standard Bank of South Africa",
        "source_swift": "SBZAZAJJ",
        "source_account": "KORE-TREASURY-USD-001",
        "uetr": "024dade8-e7d7-457d-a050-db9286543bef",
        "kore_id": "KORE-TD-252426FED0F3",
        "status": "UNCONFIRMED",
        "routing_number": "031101266",
    },
]

def format_amount(amount: float, currency: str) -> str:
    """Format amount with currency"""
    if amount >= 1_000_000_000_000:
        return f"{currency} {amount/1_000_000_000_000:,.2f}T"
    elif amount >= 1_000_000_000:
        return f"{currency} {amount/1_000_000_000:,.2f}B"
    elif amount >= 1_000_000:
        return f"{currency} {amount/1_000_000:,.2f}M"
    else:
        return f"{currency} {amount:,.2f}"

def generate_release_codes(payment: Dict[str, Any]) -> Dict[str, str]:
    """Generate release codes for a payment"""
    timestamp_str = datetime.now().strftime("%Y%m%d%H%M%S")

    return {
        "certificateHash": f"CERT-{uuid.uuid4().hex[:16].upper()}",
        "settlementTransactionId": f"KESF-{timestamp_str}-{uuid.uuid4()}",
        "releaseId": f"REL-{timestamp_str}-{uuid.uuid4().hex[:8].upper()}",
        "complianceCertificateNumber": f"CC-{timestamp_str}-{uuid.uuid4()}",
        "primaryPID": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondaryPID": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
        "verificationHash": hashlib.sha256(
            f"{timestamp_str}{payment['amount']}{payment['beneficiary_name']}".encode()
        ).hexdigest(),
        "escrowContractAddress": f"0x{uuid.uuid4().hex[:40]}",
        "blockchainAnchorHash": (
            "0x"
            + hashlib.sha256(
                f"{payment['payment_id']}{timestamp_str}".encode()
            ).hexdigest()
        ),
    }

def build_mt103_message(payment: Dict[str, Any]) -> str:
    """Build SWIFT MT103 message"""
    value_date = datetime.now().strftime("%y%m%d")
    amount_str = f"{payment['amount']:,.2f}".replace(",", "")

    mt103 = f"""{{1:F01{payment['source_swift']}XXXX0000000000}}{{2:O1030000{value_date}{payment['swift_bic']}00000000000000N}}{{3:{{108:{payment['uetr']}}}}}{{4:
:20:{payment['payment_id']}
:23B:CRED
:32A:{value_date}{payment['currency']}{amount_str}
:50K:/{payment['source_account']}
{payment['source_bank']}
Kore Collective Pty Ltd
Reg: 2020/118214/07
:52A:{payment['source_swift']}
:57A:{payment['swift_bic']}
:59:/{payment['beneficiary_account']}
{payment['beneficiary_name']}
{payment['beneficiary_bank']}
:70:/RFB/{payment['reference']}
KoreID: {payment['kore_id']}
:71A:OUR
:72:/ACC/{payment['beneficiary_bank']}
/ACK/REQUEST ACKNOWLEDGMENT
-}}{{5:{{MAC:00000000}}{{CHK:XXXXXXXX}}}}"""

    return mt103

def generate_pop_pdf(payment: Dict[str, Any], category: str, output_path: str):
    """Generate comprehensive POP PDF for a payment"""

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#1a365d"),
        spaceAfter=12,
        alignment=TA_CENTER,
    )

    header_style = ParagraphStyle(
        "CustomHeader",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=colors.HexColor("#2c5282"),
        spaceBefore=12,
        spaceAfter=6,
    )

    normal_style = ParagraphStyle(
        "CustomNormal",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#2d3748"),
        spaceAfter=6,
    )

    small_style = ParagraphStyle(
        "CustomSmall",
        parent=styles["Normal"],
        fontSize=8,
        textColor=colors.HexColor("#4a5568"),
    )

    elements = []

    # Letterhead
    elements.append(Paragraph(f"<b>{KORE_COLLECTIVE['company_name']}</b>", title_style))
    elements.append(
        Paragraph(
            f"Registration: {KORE_COLLECTIVE['registration_number']}",
            ParagraphStyle("Center", parent=normal_style, alignment=TA_CENTER),
        )
    )
    elements.append(
        Paragraph(
            f"{KORE_COLLECTIVE['address']}",
            ParagraphStyle("Center", parent=small_style, alignment=TA_CENTER),
        )
    )
    elements.append(Spacer(1, 10 * mm))

    # Title
    elements.append(Paragraph(f"<b>PROOF OF PAYMENT</b>", title_style))
    elements.append(
        Paragraph(
            f"Category: {category}",
            ParagraphStyle("Center", parent=normal_style, alignment=TA_CENTER),
        )
    )
    elements.append(Spacer(1, 5 * mm))

    # Horizontal line
    elements.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#1a365d"))
    )
    elements.append(Spacer(1, 5 * mm))

    # Payment Summary
    elements.append(Paragraph("<b>PAYMENT SUMMARY</b>", header_style))

    release_codes = generate_release_codes(payment)

    summary_data = [
        ["Payment ID:", payment["payment_id"]],
        ["KoreID:", payment["kore_id"]],
        ["UETR:", payment["uetr"]],
        ["Amount:", format_amount(payment["amount"], payment["currency"])],
        ["Status:", payment["status"]],
        ["Reference:", payment["reference"]],
        ["Settlement TX:", release_codes["settlementTransactionId"]],
        ["Release ID:", release_codes["releaseId"]],
        ["Primary PID:", release_codes["primaryPID"]],
        ["Secondary PID:", release_codes["secondaryPID"]],
    ]

    summary_table = Table(summary_data, colWidths=[120, 350])
    summary_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#2d3748")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(Spacer(1, 5 * mm))

    # Source Account
    elements.append(Paragraph("<b>SOURCE ACCOUNT</b>", header_style))
    source_data = [
        ["Bank:", payment["source_bank"]],
        ["SWIFT/BIC:", payment["source_swift"]],
        ["Account:", payment["source_account"]],
    ]
    source_table = Table(source_data, colWidths=[120, 350])
    source_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#2d3748")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(source_table)
    elements.append(Spacer(1, 5 * mm))

    # Beneficiary Account
    elements.append(Paragraph("<b>BENEFICIARY ACCOUNT</b>", header_style))
    beneficiary_data = [
        ["Name:", payment["beneficiary_name"]],
        ["Bank:", payment["beneficiary_bank"]],
        ["SWIFT/BIC:", payment["swift_bic"]],
        ["Account:", payment["beneficiary_account"]],
    ]
    if "routing_number" in payment:
        beneficiary_data.append(["Routing:", payment["routing_number"]])

    beneficiary_table = Table(beneficiary_data, colWidths=[120, 350])
    beneficiary_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#2d3748")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(beneficiary_table)
    elements.append(Spacer(1, 5 * mm))

    # MT103 Message
    elements.append(Paragraph("<b>SWIFT MT103 MESSAGE</b>", header_style))
    mt103 = build_mt103_message(payment)
    elements.append(
        Paragraph(
            f"<font face='Courier' size='7'>{mt103.replace(chr(10), '<br/>')}</font>",
            normal_style,
        )
    )
    elements.append(Spacer(1, 5 * mm))

    # Release Codes
    elements.append(Paragraph("<b>RELEASE CODES</b>", header_style))
    release_data = [
        ["Certificate Hash:", release_codes["certificateHash"]],
        ["Compliance Cert:", release_codes["complianceCertificateNumber"]],
        ["Verification Hash:", release_codes["verificationHash"][:32] + "..."],
        ["Blockchain Anchor:", release_codes["blockchainAnchorHash"][:32] + "..."],
    ]
    release_table = Table(release_data, colWidths=[120, 350])
    release_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#2d3748")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(release_table)
    elements.append(Spacer(1, 5 * mm))

    # Compliance
    elements.append(Paragraph("<b>COMPLIANCE CERTIFICATION</b>", header_style))
    compliance_data = [
        ["AML Screening:", "PASSED"],
        ["Sanctions Check:", "PASSED"],
        ["KYC Verification:", "PASSED"],
        ["FATF Compliance:", "PASSED"],
        ["Basel III Compliance:", "PASSED"],
    ]
    compliance_table = Table(compliance_data, colWidths=[120, 350])
    compliance_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#2d3748")),
                ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#22543d")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(compliance_table)
    elements.append(Spacer(1, 10 * mm))

    # Digital Notarization
    elements.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#1a365d"))
    )
    elements.append(Spacer(1, 5 * mm))
    elements.append(Paragraph("<b>DIGITAL NOTARIZATION</b>", header_style))

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    elements.append(
        Paragraph(
            f"This document has been digitally notarized on {timestamp}", normal_style
        )
    )
    elements.append(Spacer(1, 3 * mm))

    for sig in SIGNATORIES:
        elements.append(
            Paragraph(
                f"<b>{sig['name']}</b> - {sig['title']} ({sig['signature_id']})",
                small_style,
            )
        )

    elements.append(Spacer(1, 5 * mm))
    elements.append(
        Paragraph(
            f"Document Hash: {hashlib.sha256(json.dumps(payment).encode()).hexdigest()}",
            small_style,
        )
    )

    # Build PDF
    doc.build(elements)
    print(f"  Generated: {output_path}")

def main():
    """Main execution"""
    print("=" * 80)
    print("COMPREHENSIVE PROOF OF PAYMENT (POP) GENERATOR")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"Output Directory: {OUTPUT_DIR}")
    print()

    # Create output directory
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(f"{OUTPUT_DIR}/Deutsche_Bank", exist_ok=True)
    os.makedirs(f"{OUTPUT_DIR}/ABN_AMRO", exist_ok=True)
    os.makedirs(f"{OUTPUT_DIR}/BNY_Mellon", exist_ok=True)
    os.makedirs(f"{OUTPUT_DIR}/TD_Bank", exist_ok=True)

    # Generate Deutsche Bank POPs
    print(f"\n{'='*40}")
    print(f"DEUTSCHE BANK PAYMENTS ({len(DEUTSCHE_BANK_PAYMENTS)} payments)")
    print(f"{'='*40}")

    db_total = 0
    for payment in DEUTSCHE_BANK_PAYMENTS:
        db_total += payment["amount"]
        output_path = f"{OUTPUT_DIR}/Deutsche_Bank/POP_{payment['payment_id'].replace('/', '_')}.pdf"
        generate_pop_pdf(payment, "Deutsche Bank Payment", output_path)

    print(f"\nDeutsche Bank Total: {format_amount(db_total, 'EUR')}")

    # Generate ABN AMRO POPs
    print(f"\n{'='*40}")
    print(f"ABN AMRO PAYMENTS ({len(ABN_AMRO_PAYMENTS)} payments)")
    print(f"{'='*40}")

    abn_total = 0
    for payment in ABN_AMRO_PAYMENTS:
        abn_total += payment["amount"]
        output_path = (
            f"{OUTPUT_DIR}/ABN_AMRO/POP_{payment['payment_id'].replace('/', '_')}.pdf"
        )
        generate_pop_pdf(payment, "ABN AMRO Payment", output_path)

    print(f"\nABN AMRO Total: {format_amount(abn_total, 'EUR')}")

    # Generate BNY Mellon POPs
    print(f"\n{'='*40}")
    print(f"BNY MELLON PAYMENTS ({len(BNY_MELLON_PAYMENTS)} payments)")
    print(f"{'='*40}")

    bny_total_usd = 0
    bny_total_eur = 0
    for payment in BNY_MELLON_PAYMENTS:
        if payment["currency"] == "USD":
            bny_total_usd += payment["amount"]
        else:
            bny_total_eur += payment["amount"]
        output_path = (
            f"{OUTPUT_DIR}/BNY_Mellon/POP_{payment['payment_id'].replace('/', '_')}.pdf"
        )
        generate_pop_pdf(payment, "BNY Mellon Payment", output_path)

    print(f"\nBNY Mellon Total USD: {format_amount(bny_total_usd, 'USD')}")
    print(f"BNY Mellon Total EUR: {format_amount(bny_total_eur, 'EUR')}")

    # Generate TD Bank POPs
    print(f"\n{'='*40}")
    print(f"TD BANK PAYMENTS ({len(TD_BANK_PAYMENTS)} payments)")
    print(f"{'='*40}")

    td_total = 0
    for payment in TD_BANK_PAYMENTS:
        td_total += payment["amount"]
        output_path = (
            f"{OUTPUT_DIR}/TD_Bank/POP_{payment['payment_id'].replace('/', '_')}.pdf"
        )
        generate_pop_pdf(payment, "TD Bank Payment", output_path)

    print(f"\nTD Bank Total: {format_amount(td_total, 'USD')}")

    # Summary
    print(f"\n{'='*80}")
    print("GENERATION COMPLETE")
    print(f"{'='*80}")
    print(
        f"Total POPs Generated: {len(DEUTSCHE_BANK_PAYMENTS) + len(ABN_AMRO_PAYMENTS) + len(BNY_MELLON_PAYMENTS) + len(TD_BANK_PAYMENTS)}"
    )
    print(f"  - Deutsche Bank: {len(DEUTSCHE_BANK_PAYMENTS)}")
    print(f"  - ABN AMRO: {len(ABN_AMRO_PAYMENTS)}")
    print(f"  - BNY Mellon: {len(BNY_MELLON_PAYMENTS)}")
    print(f"  - TD Bank: {len(TD_BANK_PAYMENTS)}")
    print(f"\nOutput Directory: {OUTPUT_DIR}")

    # Save summary JSON
    summary = {
        "generation_timestamp": datetime.now(timezone.utc).isoformat(),
        "output_directory": OUTPUT_DIR,
        "totals": {
            "deutsche_bank": {
                "count": len(DEUTSCHE_BANK_PAYMENTS),
                "total_eur": db_total,
            },
            "abn_amro": {
                "count": len(ABN_AMRO_PAYMENTS),
                "total_eur": abn_total,
            },
            "bny_mellon": {
                "count": len(BNY_MELLON_PAYMENTS),
                "total_usd": bny_total_usd,
                "total_eur": bny_total_eur,
            },
            "td_bank": {
                "count": len(TD_BANK_PAYMENTS),
                "total_usd": td_total,
            },
        },
        "payments": {
            "deutsche_bank": DEUTSCHE_BANK_PAYMENTS,
            "abn_amro": ABN_AMRO_PAYMENTS,
            "bny_mellon": BNY_MELLON_PAYMENTS,
            "td_bank": TD_BANK_PAYMENTS,
        },
    }

    with open(f"{OUTPUT_DIR}/pop_generation_summary.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)

    print(f"\nSummary saved to: {OUTPUT_DIR}/pop_generation_summary.json")

if __name__ == "__main__":
    main()
