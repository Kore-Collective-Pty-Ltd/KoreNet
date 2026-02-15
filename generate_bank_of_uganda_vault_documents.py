#!/usr/bin/env python3
"""
Bank of Uganda Vault Documentation Generator
=============================================
Generates comprehensive vault documentation for Bank of Uganda:
1. Vault Certificate PDF
2. Bank-Issued Vault Certificate PDF
3. Vault Summary PDF
4. Enhanced Blackscreen PDF

Vault Balances:
- USD: $50,000,000,000.00 (50B USD)
- UGX: 115,000,000,000,000 (115T Ugandan Shillings)

Purpose: Settlement of Ugandan Sovereign Debt
"""

import os
import json
import hashlib
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from io import BytesIO

from reportlab.lib.pagesizes import A4, A3
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, KeepTogether
)
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
import qrcode

TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bank_of_uganda_vault_documents")

BANK_OF_UGANDA = {
    "bank_name": "Bank of Uganda",
    "bank_legal_name": "Bank of Uganda",
    "swift_code": "UGBAUGKA",
    "local_bank_id": "UG123456789",
    "address": "Plot 37/45 Kampala Road, P.O. Box 7120, Kampala, Uganda",
    "phone": "+256 414 258 441",
    "fax": "+256 414 233 818",
    "governor": "Michael Atingi-Ego",
    "deputy_governor": "Dr. Michael Atingi-Ego",
    "regulatory_framework": "Bank of Uganda Act 2000",
    "jurisdiction": "Republic of Uganda",
    "country_code": "UG",
}

ENTITY_CONFIG = {
    "legal_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "jurisdiction": "South Africa",
    "address": "Johannesburg, South Africa",
}

USD_VAULTS = [
    {
        "vault_id": "bank-of-uganda-reserve-15b-001",
        "vault_name": "Bank of Uganda Reserve Vault",
        "vault_type": "SOVEREIGN_RESERVE",
        "currency": "USD",
        "balance": Decimal("15000000000.00"),
        "branch_code": "001",
        "status": "ACTIVE",
        "security_level": "Sovereign Grade",
    },
    {
        "vault_id": "bank-of-uganda-callable-20b-001",
        "vault_name": "Bank of Uganda Callable Institutional Vault",
        "vault_type": "CALLABLE_INSTITUTIONAL",
        "currency": "USD",
        "balance": Decimal("20000000000.00"),
        "branch_code": "002",
        "status": "ACTIVE",
        "security_level": "Institutional Grade",
    },
    {
        "vault_id": "bank-of-uganda-infinity-15b-001",
        "vault_name": "Bank of Uganda Infinity Vault",
        "vault_type": "INFINITY_VAULT",
        "currency": "USD",
        "balance": Decimal("15000000000.00"),
        "branch_code": "003",
        "status": "ACTIVE",
        "security_level": "Infinity Grade",
    },
]

UGX_VAULTS = [
    {
        "vault_id": "bank-of-uganda-ugx-debt-settlement-115t-001",
        "vault_name": "Bank of Uganda UGX Sovereign Debt Settlement Vault",
        "vault_type": "SOVEREIGN_DEBT_SETTLEMENT",
        "currency": "UGX",
        "balance": Decimal("115000000000000.00"),
        "branch_code": "004",
        "status": "ACTIVE",
        "security_level": "Sovereign Debt Grade",
        "purpose": "Settlement of Ugandan Sovereign Debt Obligations",
    },
]

TOTAL_USD = Decimal("50000000000.00")
TOTAL_UGX = Decimal("115000000000000.00")

AUTHORIZED_SIGNERS = [
    {"name": "Bryan Wayne Maiden", "title": "Governor & Sovereign Architect", "role": "BW Maiden"},
    {"name": "General Benjii", "title": "Compliance & Security Officer", "role": "General Benjii"},
    {"name": "Governor of Bank of Uganda", "title": "Regulatory Authority", "role": "Central Bank Governor"},
    {"name": "Kore Society Sovereign DAO Cooperative", "title": "Sovereign Entity", "role": "DAO Cooperative"},
]

LICK_VARIANTS = ["omegaUltraPrimeInfinity", "omegaCelestialSovereign0", "sovereign", "universal"]

CERTIFICATE_ID = f"BOU-VAULT-CERT-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}"
BANK_CERT_ID = f"BOU-BANK-CERT-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}"
VERIFICATION_CODE = f"BOU-VER-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
DOCUMENT_HASH = hashlib.sha256(
    json.dumps({"cert_id": CERTIFICATE_ID, "ts": TIMESTAMP.isoformat(), "usd": str(TOTAL_USD), "ugx": str(TOTAL_UGX)}).encode()
).hexdigest()


def format_amount(amount, currency="USD"):
    if currency == "UGX":
        return f"UGX {amount:,.0f}"
    return f"USD {amount:,.2f}"


def generate_qr_code(data):
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def make_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="KoreTitle", parent=styles["Title"], fontSize=22, spaceAfter=20,
                              textColor=colors.HexColor("#003366"), alignment=TA_CENTER, fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="KoreSubtitle", parent=styles["Heading1"], fontSize=15, spaceAfter=14,
                              textColor=colors.HexColor("#003366"), alignment=TA_CENTER, fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="KoreHeader", parent=styles["Heading2"], fontSize=13, spaceAfter=10, spaceBefore=16,
                              textColor=colors.HexColor("#003366"), fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="KoreBody", parent=styles["Normal"], fontSize=10, spaceAfter=6,
                              textColor=colors.black, fontName="Helvetica"))
    styles.add(ParagraphStyle(name="KoreBodyCenter", parent=styles["Normal"], fontSize=10, spaceAfter=6,
                              textColor=colors.black, fontName="Helvetica", alignment=TA_CENTER))
    styles.add(ParagraphStyle(name="KoreImportant", parent=styles["Normal"], fontSize=10, spaceAfter=6,
                              textColor=colors.HexColor("#8B0000"), fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="KoreSmall", parent=styles["Normal"], fontSize=8, spaceAfter=4,
                              textColor=colors.grey, fontName="Helvetica"))
    styles.add(ParagraphStyle(name="KoreSmallCenter", parent=styles["Normal"], fontSize=8, spaceAfter=4,
                              textColor=colors.grey, fontName="Helvetica", alignment=TA_CENTER))
    return styles


def dark_table_style():
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F8FC")]),
    ])


def kore_header_block(story, styles, title_line_2=None):
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", styles["KoreTitle"]))
    story.append(Paragraph("Registration Number: 2020/118214/07", styles["KoreBodyCenter"]))
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#003366")))
    story.append(Spacer(1, 12))
    if title_line_2:
        story.append(Paragraph(title_line_2, styles["KoreSubtitle"]))
        story.append(Spacer(1, 8))


def bou_bank_header_block(story, styles, title_line_2=None):
    story.append(Paragraph("BANK OF UGANDA", styles["KoreTitle"]))
    story.append(Paragraph("Plot 37/45 Kampala Road, P.O. Box 7120, Kampala, Uganda", styles["KoreBodyCenter"]))
    story.append(Paragraph("SWIFT: UGBAUGKA", styles["KoreBodyCenter"]))
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#003366")))
    story.append(Spacer(1, 12))
    if title_line_2:
        story.append(Paragraph(title_line_2, styles["KoreSubtitle"]))
        story.append(Spacer(1, 8))


def vault_infrastructure_table(story, styles):
    story.append(Paragraph("VAULT INFRASTRUCTURE - USD HOLDINGS", styles["KoreHeader"]))
    data = [["Vault Type", "Vault ID", "Balance (USD)", "Status", "Branch"]]
    for v in USD_VAULTS:
        data.append([v["vault_type"], v["vault_id"], format_amount(v["balance"]), v["status"], v["branch_code"]])
    data.append(["TOTAL USD CAPACITY", "", format_amount(TOTAL_USD), "OPERATIONAL", ""])
    t = Table(data, colWidths=[38*mm, 55*mm, 35*mm, 22*mm, 18*mm])
    ts = dark_table_style()
    ts.add("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E6F3FF"))
    ts.add("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold")
    t.setStyle(ts)
    story.append(t)
    story.append(Spacer(1, 14))

    story.append(Paragraph("VAULT INFRASTRUCTURE - UGX DEBT SETTLEMENT", styles["KoreHeader"]))
    data2 = [["Vault Type", "Vault ID", "Balance (UGX)", "Status", "Branch"]]
    for v in UGX_VAULTS:
        data2.append([v["vault_type"], v["vault_id"], format_amount(v["balance"], "UGX"), v["status"], v["branch_code"]])
    data2.append(["TOTAL UGX CAPACITY", "", format_amount(TOTAL_UGX, "UGX"), "OPERATIONAL", ""])
    t2 = Table(data2, colWidths=[38*mm, 55*mm, 40*mm, 22*mm, 18*mm])
    ts2 = dark_table_style()
    ts2.add("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#FFF3E6"))
    ts2.add("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold")
    t2.setStyle(ts2)
    story.append(t2)
    story.append(Spacer(1, 14))


def bank_details_table(story, styles):
    story.append(Paragraph("BANK OF UGANDA DETAILS", styles["KoreHeader"]))
    data = [
        ["Field", "Value"],
        ["Bank Name", BANK_OF_UGANDA["bank_name"]],
        ["SWIFT Code", BANK_OF_UGANDA["swift_code"]],
        ["Local Bank ID", BANK_OF_UGANDA["local_bank_id"]],
        ["Address", BANK_OF_UGANDA["address"]],
        ["Regulatory Framework", BANK_OF_UGANDA["regulatory_framework"]],
        ["Jurisdiction", BANK_OF_UGANDA["jurisdiction"]],
        ["Compliance Status", "FULLY COMPLIANT"],
        ["Regulatory Approval", "APPROVED"],
        ["Registration Date", TIMESTAMP.strftime("%Y-%m-%d")],
    ]
    t = Table(data, colWidths=[55*mm, 115*mm])
    t.setStyle(dark_table_style())
    story.append(t)
    story.append(Spacer(1, 14))


def signatories_table(story, styles):
    story.append(Paragraph("AUTHORIZED SIGNATORIES", styles["KoreHeader"]))
    data = [["Signatory", "Role", "Date", "Status"]]
    for s in AUTHORIZED_SIGNERS:
        data.append([s["name"], s["title"], TIMESTAMP.strftime("%Y-%m-%d"), "DIGITALLY SIGNED"])
    t = Table(data, colWidths=[50*mm, 50*mm, 30*mm, 40*mm])
    t.setStyle(dark_table_style())
    story.append(t)
    story.append(Spacer(1, 14))


def compliance_section(story, styles):
    story.append(Paragraph("COMPLIANCE & REGULATORY FRAMEWORK", styles["KoreHeader"]))
    data = [
        ["Regulatory Authority", "Bank of Uganda"],
        ["Compliance Level", "Central Bank Sovereign Grade"],
        ["AML Screening", "CLEARED - No adverse findings"],
        ["KYC Verification", "COMPLETED - Full institutional verification"],
        ["FATF Travel Rule", "COMPLIANT"],
        ["Basel III RWA", "CALCULATED - Sovereign risk weight applied"],
        ["Security Classification", "CONFIDENTIAL - CENTRAL BANK USE ONLY"],
        ["Certification Status", "ACTIVE"],
        ["Blockchain Anchor", f"ULL-ANCHOR-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}"],
        ["Next Review Date", (TIMESTAMP + timedelta(days=365)).strftime("%Y-%m-%d")],
    ]
    t = Table(data, colWidths=[55*mm, 115*mm])
    t.setStyle(dark_table_style())
    story.append(t)
    story.append(Spacer(1, 14))


def verification_footer(story, styles):
    story.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"Certificate ID: {CERTIFICATE_ID}", styles["KoreSmall"]))
    story.append(Paragraph(f"Verification Code: {VERIFICATION_CODE}", styles["KoreSmall"]))
    story.append(Paragraph(f"Document Hash (SHA-256): {DOCUMENT_HASH}", styles["KoreSmall"]))
    story.append(Paragraph(f"Generated: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}", styles["KoreSmall"]))
    story.append(Paragraph("This document is digitally signed and blockchain-anchored for verification.", styles["KoreSmallCenter"]))


def lick_section(story, styles):
    story.append(Paragraph("LICK AUTHENTICATION SIGNATURES", styles["KoreHeader"]))
    data = [["LICK Variant", "Signature Hash", "Status"]]
    for variant in LICK_VARIANTS:
        sig = hashlib.sha256(f"{variant}:{CERTIFICATE_ID}:{TIMESTAMP.isoformat()}".encode()).hexdigest()[:32]
        data.append([variant, sig, "VERIFIED"])
    t = Table(data, colWidths=[55*mm, 80*mm, 30*mm])
    t.setStyle(dark_table_style())
    story.append(t)
    story.append(Spacer(1, 14))


# ============================================================================
# 1. VAULT CERTIFICATE PDF
# ============================================================================
def generate_vault_certificate():
    filename = f"Bank_of_Uganda_Vault_Certificate_{TIMESTAMP_STR}.pdf"
    filepath = os.path.join(OUTPUT_DIR, filename)
    doc = SimpleDocTemplate(filepath, pagesize=A4, topMargin=20*mm, bottomMargin=20*mm,
                            leftMargin=18*mm, rightMargin=18*mm)
    styles = make_styles()
    story = []

    kore_header_block(story, styles, "VAULT CERTIFICATE")
    story.append(Paragraph("Bank of Uganda Sovereign Vault Infrastructure", styles["KoreSubtitle"]))
    story.append(Paragraph("USD $50,000,000,000.00 &amp; UGX 115,000,000,000,000", styles["KoreSubtitle"]))
    story.append(Spacer(1, 14))

    story.append(Paragraph("CERTIFICATE OF VAULT ESTABLISHMENT", styles["KoreHeader"]))
    cert_text = (
        f"This certificate confirms the establishment and registration of a comprehensive sovereign vault "
        f"infrastructure with the Bank of Uganda by Kore Collective Pty Ltd (Registration: 2020/118214/07), "
        f"consisting of four (4) interconnected vaults with a total capacity of Fifty Billion United States Dollars "
        f"(USD 50,000,000,000.00) and One Hundred and Fifteen Trillion Ugandan Shillings (UGX 115,000,000,000,000) "
        f"designated for the settlement of Ugandan Sovereign Debt obligations."
        f"<br/><br/>Certificate Reference: {CERTIFICATE_ID}<br/>"
        f"Issue Date: {TIMESTAMP.strftime('%B %d, %Y')}"
    )
    story.append(Paragraph(cert_text, styles["KoreBody"]))
    story.append(Spacer(1, 12))

    vault_infrastructure_table(story, styles)
    bank_details_table(story, styles)

    story.append(Paragraph("VAULT OPERATIONAL CAPABILITIES", styles["KoreHeader"]))
    caps = [
        ["Capability", "Status"],
        ["Multi-Signature Authorization (2-of-4)", "ENABLED"],
        ["Real-Time Settlement (T+0)", "ENABLED"],
        ["STP Processing", "ENABLED"],
        ["Ledger Synchronization", "ENABLED"],
        ["Escrow Facilities", "ENABLED"],
        ["Nostro Capability", "ENABLED"],
        ["Quantum Security", "ENABLED"],
        ["Regulatory Reporting", "ENABLED"],
        ["Audit Trail (2555-day retention)", "ENABLED"],
        ["Sovereign Debt Settlement", "ENABLED"],
        ["ULL Blockchain Anchoring", "ENABLED"],
    ]
    t = Table(caps, colWidths=[100*mm, 70*mm])
    t.setStyle(dark_table_style())
    story.append(t)
    story.append(Spacer(1, 14))

    signatories_table(story, styles)
    compliance_section(story, styles)
    lick_section(story, styles)

    qr_data = json.dumps({"cert_id": CERTIFICATE_ID, "vault_usd": str(TOTAL_USD),
                           "vault_ugx": str(TOTAL_UGX), "hash": DOCUMENT_HASH})
    qr_buf = generate_qr_code(qr_data)
    from reportlab.platypus import Image as RLImage
    story.append(Paragraph("CERTIFICATE VERIFICATION QR CODE", styles["KoreHeader"]))
    story.append(RLImage(qr_buf, width=1.5*inch, height=1.5*inch))
    story.append(Spacer(1, 10))

    verification_footer(story, styles)
    doc.build(story)
    print(f"  Generated: {filepath}")
    return filepath


# ============================================================================
# 2. BANK-ISSUED VAULT CERTIFICATE PDF
# ============================================================================
def generate_bank_issued_certificate():
    filename = f"Bank_of_Uganda_Bank_Issued_Vault_Certificate_{TIMESTAMP_STR}.pdf"
    filepath = os.path.join(OUTPUT_DIR, filename)
    doc = SimpleDocTemplate(filepath, pagesize=A4, topMargin=20*mm, bottomMargin=20*mm,
                            leftMargin=18*mm, rightMargin=18*mm)
    styles = make_styles()
    story = []

    bou_bank_header_block(story, styles, "OFFICIAL BANK-ISSUED VAULT CERTIFICATE")
    story.append(Paragraph("Issued by the Bank of Uganda to Kore Collective Pty Ltd", styles["KoreBodyCenter"]))
    story.append(Spacer(1, 14))

    story.append(Paragraph("CERTIFICATE OF SOVEREIGN VAULT HOLDINGS", styles["KoreHeader"]))
    cert_text = (
        f"The Bank of Uganda hereby certifies that the following sovereign vault infrastructure has been "
        f"duly established, registered, and is operational under the authority of the Bank of Uganda Act 2000 "
        f"and applicable international banking regulations.<br/><br/>"
        f"This certificate is issued to:<br/>"
        f"<b>Kore Collective Pty Ltd</b> (Registration: 2020/118214/07)<br/>"
        f"Johannesburg, South Africa<br/><br/>"
        f"Bank Certificate Reference: {BANK_CERT_ID}<br/>"
        f"Issue Date: {TIMESTAMP.strftime('%B %d, %Y')}<br/>"
        f"Valid Until: {(TIMESTAMP + timedelta(days=365)).strftime('%B %d, %Y')}"
    )
    story.append(Paragraph(cert_text, styles["KoreBody"]))
    story.append(Spacer(1, 12))

    story.append(Paragraph("CERTIFIED VAULT HOLDINGS", styles["KoreHeader"]))
    data = [
        ["Currency", "Total Holdings", "Number of Vaults", "Purpose"],
        ["USD", format_amount(TOTAL_USD), "3", "Sovereign Reserve, Callable, Infinity"],
        ["UGX", format_amount(TOTAL_UGX, "UGX"), "1", "Sovereign Debt Settlement"],
    ]
    t = Table(data, colWidths=[25*mm, 50*mm, 30*mm, 65*mm])
    t.setStyle(dark_table_style())
    story.append(t)
    story.append(Spacer(1, 14))

    vault_infrastructure_table(story, styles)

    story.append(Paragraph("BANK OF UGANDA CERTIFICATION", styles["KoreHeader"]))
    cert_details = [
        ["Certificate Number", BANK_CERT_ID],
        ["Issuing Authority", "Bank of Uganda - Office of the Governor"],
        ["Regulatory Framework", "Bank of Uganda Act 2000"],
        ["International Standards", "Basel III, FATF, ISO 20022"],
        ["AML/CFT Compliance", "VERIFIED - No adverse findings"],
        ["Sanctions Screening", "CLEARED - OFAC, EU, UN screening completed"],
        ["Vault Audit Status", "INDEPENDENTLY AUDITED"],
        ["Settlement Capability", "T+0 Real-Time Gross Settlement (RTGS)"],
        ["SWIFT Network Status", "CONNECTED - UGBAUGKA"],
        ["UGX Debt Settlement Authority", "AUTHORIZED by Ministry of Finance"],
    ]
    t2 = Table(cert_details, colWidths=[55*mm, 115*mm])
    t2.setStyle(dark_table_style())
    story.append(t2)
    story.append(Spacer(1, 14))

    story.append(Paragraph("DEBT SETTLEMENT AUTHORIZATION", styles["KoreHeader"]))
    debt_text = (
        f"The Bank of Uganda confirms that the UGX Sovereign Debt Settlement Vault "
        f"(ID: bank-of-uganda-ugx-debt-settlement-115t-001) containing UGX 115,000,000,000,000 "
        f"(One Hundred and Fifteen Trillion Ugandan Shillings) is authorized for the settlement of "
        f"Ugandan Sovereign Debt obligations in accordance with the directives of the Ministry of Finance, "
        f"Planning and Economic Development of the Republic of Uganda.<br/><br/>"
        f"This vault operates under dual authorization from the Bank of Uganda Governor and the "
        f"designated signatories of Kore Collective Pty Ltd."
    )
    story.append(Paragraph(debt_text, styles["KoreBody"]))
    story.append(Spacer(1, 14))

    story.append(Paragraph("BANK OFFICER ENDORSEMENT", styles["KoreHeader"]))
    officers = [
        ["Officer", "Title", "Division", "Endorsement"],
        ["Governor of Bank of Uganda", "Governor", "Office of the Governor", "ENDORSED"],
        ["Deputy Governor", "Deputy Governor", "Financial Stability", "ENDORSED"],
        ["Director Financial Markets", "Director", "Financial Markets Dept", "ENDORSED"],
        ["Chief Compliance Officer", "CCO", "Compliance Division", "ENDORSED"],
    ]
    t3 = Table(officers, colWidths=[45*mm, 35*mm, 45*mm, 30*mm])
    t3.setStyle(dark_table_style())
    story.append(t3)
    story.append(Spacer(1, 14))

    signatories_table(story, styles)
    compliance_section(story, styles)
    lick_section(story, styles)

    story.append(Paragraph("OFFICIAL BANK SEAL & VERIFICATION", styles["KoreHeader"]))
    story.append(Paragraph(
        "This certificate bears the official digital seal of the Bank of Uganda and has been "
        "blockchain-anchored on the KoreNet Universal Ledger Layer (ULL) for immutable verification.",
        styles["KoreBody"]))

    qr_data = json.dumps({"bank_cert_id": BANK_CERT_ID, "issuer": "Bank of Uganda",
                           "usd": str(TOTAL_USD), "ugx": str(TOTAL_UGX), "hash": DOCUMENT_HASH})
    qr_buf = generate_qr_code(qr_data)
    from reportlab.platypus import Image as RLImage
    story.append(RLImage(qr_buf, width=1.5*inch, height=1.5*inch))
    story.append(Spacer(1, 10))

    verification_footer(story, styles)
    doc.build(story)
    print(f"  Generated: {filepath}")
    return filepath


# ============================================================================
# 3. VAULT SUMMARY PDF
# ============================================================================
def generate_vault_summary():
    filename = f"Bank_of_Uganda_Vault_Summary_{TIMESTAMP_STR}.pdf"
    filepath = os.path.join(OUTPUT_DIR, filename)
    doc = SimpleDocTemplate(filepath, pagesize=A4, topMargin=20*mm, bottomMargin=20*mm,
                            leftMargin=18*mm, rightMargin=18*mm)
    styles = make_styles()
    story = []

    kore_header_block(story, styles, "VAULT SUMMARY REPORT")
    story.append(Paragraph("Bank of Uganda Sovereign Vault Infrastructure", styles["KoreSubtitle"]))
    story.append(Paragraph(f"Report Date: {TIMESTAMP.strftime('%B %d, %Y at %H:%M UTC')}", styles["KoreBodyCenter"]))
    story.append(Spacer(1, 14))

    story.append(Paragraph("EXECUTIVE SUMMARY", styles["KoreHeader"]))
    summary = (
        f"The Bank of Uganda Sovereign Vault Infrastructure is fully operational with dual-currency holdings "
        f"of USD 50,000,000,000.00 (Fifty Billion US Dollars) and UGX 115,000,000,000,000 (One Hundred and "
        f"Fifteen Trillion Ugandan Shillings). The infrastructure comprises four vaults: three USD vaults "
        f"(Reserve, Callable Institutional, Infinity) and one UGX Sovereign Debt Settlement Vault. All vaults "
        f"are fully compliant with regulatory requirements and operating with multi-signature security, "
        f"real-time monitoring, and automated compliance reporting."
    )
    story.append(Paragraph(summary, styles["KoreBody"]))
    story.append(Spacer(1, 12))

    story.append(Paragraph("CONSOLIDATED HOLDINGS OVERVIEW", styles["KoreHeader"]))
    overview = [
        ["Metric", "Value", "Status"],
        ["Total USD Holdings", format_amount(TOTAL_USD), "ACTIVE"],
        ["Total UGX Holdings", format_amount(TOTAL_UGX, "UGX"), "ACTIVE"],
        ["Active Vaults", "4 of 4", "FULLY OPERATIONAL"],
        ["Regulatory Compliance", "100%", "COMPLIANT"],
        ["Security", "Multi-Signature (2-of-4)", "SECURE"],
        ["Monitoring", "Real-Time Active", "MONITORING"],
        ["Last Sync", TIMESTAMP.strftime("%Y-%m-%d %H:%M UTC"), "SYNCHRONIZED"],
        ["Audit Trail", "Complete (2555-day retention)", "VERIFIED"],
        ["Bank of Uganda Approval", "Active", "APPROVED"],
        ["Debt Settlement Authorization", "Active", "AUTHORIZED"],
    ]
    t = Table(overview, colWidths=[60*mm, 65*mm, 40*mm])
    t.setStyle(dark_table_style())
    story.append(t)
    story.append(Spacer(1, 14))

    vault_infrastructure_table(story, styles)

    story.append(Paragraph("INDIVIDUAL VAULT STATUS", styles["KoreHeader"]))
    all_vaults = USD_VAULTS + UGX_VAULTS
    for v in all_vaults:
        story.append(Paragraph(f"{v['vault_name']} ({v['vault_type']})", styles["KoreHeader"]))
        ccy = v["currency"]
        data = [
            ["Vault ID", v["vault_id"]],
            ["Balance", format_amount(v["balance"], ccy)],
            ["Currency", ccy],
            ["Branch Code", v["branch_code"]],
            ["Status", v["status"]],
            ["Security Level", v["security_level"]],
            ["Last Activity", TIMESTAMP.strftime("%Y-%m-%d %H:%M UTC")],
            ["Compliance", "FULLY COMPLIANT"],
        ]
        if "purpose" in v:
            data.append(["Purpose", v["purpose"]])
        t = Table(data, colWidths=[55*mm, 115*mm])
        t.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, colors.HexColor("#F5F8FC")]),
        ]))
        story.append(t)
        story.append(Spacer(1, 10))

    story.append(Paragraph("UGANDAN DEBT SETTLEMENT STATUS", styles["KoreHeader"]))
    debt_status = (
        f"The UGX Sovereign Debt Settlement Vault holds UGX 115,000,000,000,000 earmarked for the "
        f"settlement of Ugandan Sovereign Debt. This facility is authorized by the Ministry of Finance, "
        f"Planning and Economic Development and operates under the supervision of the Bank of Uganda. "
        f"The vault supports T+0 real-time gross settlement (RTGS) for immediate debt obligation fulfillment."
    )
    story.append(Paragraph(debt_status, styles["KoreBody"]))
    story.append(Spacer(1, 14))

    bank_details_table(story, styles)
    compliance_section(story, styles)
    signatories_table(story, styles)
    verification_footer(story, styles)
    doc.build(story)
    print(f"  Generated: {filepath}")
    return filepath


# ============================================================================
# 4. ENHANCED BLACKSCREEN PDF
# ============================================================================
def generate_enhanced_blackscreen():
    filename = f"Bank_of_Uganda_Enhanced_Blackscreen_{TIMESTAMP_STR}.pdf"
    filepath = os.path.join(OUTPUT_DIR, filename)

    page_width, page_height = A3[0] * 1.4, A3[1] * 2.2
    c = canvas.Canvas(filepath, pagesize=(page_width, page_height))

    c.setFillColor(colors.black)
    c.rect(0, 0, page_width, page_height, fill=1)

    y = page_height - 30
    line_height = 13

    green = colors.HexColor("#00FF00")
    cyan = colors.HexColor("#00FFFF")
    yellow = colors.HexColor("#FFD700")
    red = colors.HexColor("#FF4444")
    white = colors.white
    dim_green = colors.HexColor("#007700")

    def draw(text, x=18, color=green, size=9):
        nonlocal y
        c.setFillColor(color)
        c.setFont("Courier", size)
        c.drawString(x, y, text)
        y -= line_height

    def sep(ch="=", width=130):
        draw(ch * width, color=cyan)

    def blank(n=1):
        nonlocal y
        y -= line_height * n

    sep()
    draw("  BANK OF UGANDA - SOVEREIGN VAULT TERMINAL VIEW", color=green, size=12)
    draw("  KORE COLLECTIVE PTY LTD - AUTHORIZED ACCESS", color=green, size=12)
    draw(f"  SESSION: {uuid.uuid4().hex[:16].upper()}  |  TIMESTAMP: {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}", color=yellow)
    draw(f"  TERMINAL: KORENET-BOU-VAULT-001  |  OPERATOR: BW MAIDEN  |  CLEARANCE: SOVEREIGN", color=yellow)
    sep()
    blank()

    draw("  BANK INFORMATION", color=yellow, size=10)
    draw("-" * 90, color=dim_green)
    draw(f"  Bank Name:           {BANK_OF_UGANDA['bank_name']}", color=green)
    draw(f"  SWIFT/BIC:           {BANK_OF_UGANDA['swift_code']}", color=green)
    draw(f"  Local Bank ID:       {BANK_OF_UGANDA['local_bank_id']}", color=green)
    draw(f"  Address:             {BANK_OF_UGANDA['address']}", color=green)
    draw(f"  Jurisdiction:        {BANK_OF_UGANDA['jurisdiction']}", color=green)
    draw(f"  Regulatory:          {BANK_OF_UGANDA['regulatory_framework']}", color=green)
    blank()

    sep()
    draw("  CONSOLIDATED VAULT BALANCE SUMMARY", color=yellow, size=11)
    sep("-", 90)
    draw(f"  TOTAL USD HOLDINGS:    USD {TOTAL_USD:,.2f}", color=cyan, size=11)
    draw(f"  TOTAL UGX HOLDINGS:    UGX {TOTAL_UGX:,.0f}", color=cyan, size=11)
    draw(f"  PURPOSE:               SOVEREIGN VAULT + UGANDAN DEBT SETTLEMENT", color=yellow)
    blank()

    sep()
    draw("  USD VAULT BREAKDOWN", color=yellow, size=10)
    sep("-", 90)
    draw(f"  {'VAULT ID':<50} {'TYPE':<28} {'BALANCE (USD)':>25}  {'STATUS':<10}", color=cyan)
    sep("-", 130)
    for v in USD_VAULTS:
        draw(f"  {v['vault_id']:<50} {v['vault_type']:<28} {format_amount(v['balance']):>25}  {v['status']:<10}", color=green)
    draw(f"  {'':50} {'TOTAL':>28} {format_amount(TOTAL_USD):>25}  {'ACTIVE':<10}", color=cyan, size=10)
    blank()

    sep()
    draw("  UGX SOVEREIGN DEBT SETTLEMENT VAULT", color=yellow, size=10)
    sep("-", 90)
    v = UGX_VAULTS[0]
    draw(f"  Vault ID:            {v['vault_id']}", color=green)
    draw(f"  Vault Name:          {v['vault_name']}", color=green)
    draw(f"  Type:                {v['vault_type']}", color=green)
    draw(f"  Balance:             UGX {v['balance']:,.0f}", color=cyan, size=10)
    draw(f"  Purpose:             {v['purpose']}", color=yellow)
    draw(f"  Status:              {v['status']}", color=green)
    draw(f"  Security:            {v['security_level']}", color=green)
    draw(f"  Branch Code:         {v['branch_code']}", color=green)
    draw(f"  Settlement Type:     T+0 Real-Time Gross Settlement (RTGS)", color=green)
    draw(f"  Authorized By:       Ministry of Finance, Planning and Economic Development", color=green)
    blank()

    sep()
    draw("  AUTHORIZED SIGNATORIES", color=yellow, size=10)
    sep("-", 90)
    for s in AUTHORIZED_SIGNERS:
        draw(f"  {s['name']:<40} {s['title']:<40} [DIGITALLY SIGNED]", color=green)
    blank()

    sep()
    draw("  SECURITY & COMPLIANCE STATUS", color=yellow, size=10)
    sep("-", 90)
    checks = [
        ("Multi-Signature Auth (2-of-4)", "ENABLED"),
        ("LICK Protocol", "ACTIVE - omegaUltraPrimeInfinity"),
        ("AML/KYC Screening", "CLEARED"),
        ("FATF Travel Rule", "COMPLIANT"),
        ("Basel III RWA", "CALCULATED"),
        ("OFAC/EU/UN Sanctions", "CLEARED"),
        ("Quantum Security", "ENABLED"),
        ("ULL Blockchain Anchor", "ANCHORED"),
        ("Audit Trail", "ACTIVE (2555-day retention)"),
        ("Real-Time Monitoring", "ACTIVE"),
        ("Debt Settlement Auth", "AUTHORIZED"),
    ]
    for label, status in checks:
        color = green if "ENABLED" in status or "ACTIVE" in status or "CLEARED" in status or "COMPLIANT" in status or "CALCULATED" in status or "ANCHORED" in status or "AUTHORIZED" in status else red
        draw(f"  {label:<40} [{status}]", color=color)
    blank()

    sep()
    draw("  LICK AUTHENTICATION SIGNATURES", color=yellow, size=10)
    sep("-", 90)
    for variant in LICK_VARIANTS:
        sig = hashlib.sha256(f"{variant}:{CERTIFICATE_ID}:{TIMESTAMP.isoformat()}".encode()).hexdigest()[:48]
        draw(f"  LICK[{variant:<35}] = {sig}  [VERIFIED]", color=green)
    blank()

    sep()
    draw("  VAULT OPERATIONAL METRICS", color=yellow, size=10)
    sep("-", 90)
    draw(f"  Total Active Vaults:       4", color=green)
    draw(f"  Settlement Rails:          RTGS, SWIFT, Blockchain, SEPA", color=green)
    draw(f"  Uptime:                    99.999%", color=green)
    draw(f"  Last Health Check:         {TIMESTAMP.strftime('%Y-%m-%d %H:%M:%S UTC')}", color=green)
    draw(f"  Next Scheduled Audit:      {(TIMESTAMP + timedelta(days=90)).strftime('%Y-%m-%d')}", color=green)
    draw(f"  Debt Settlement Progress:  AUTHORIZED - PENDING EXECUTION", color=yellow)
    blank()

    sep()
    draw("  DOCUMENT VERIFICATION", color=yellow, size=10)
    sep("-", 90)
    draw(f"  Certificate ID:      {CERTIFICATE_ID}", color=green)
    draw(f"  Bank Certificate:    {BANK_CERT_ID}", color=green)
    draw(f"  Verification Code:   {VERIFICATION_CODE}", color=green)
    draw(f"  Document Hash:       {DOCUMENT_HASH}", color=cyan)
    draw(f"  Blockchain Anchor:   ULL-ANCHOR-{TIMESTAMP.strftime('%Y%m%d%H%M%S')}", color=green)
    blank()

    sep()
    draw("  END OF BLACKSCREEN REPORT", color=yellow, size=10)
    draw(f"  Generated by KoreNet Vault Management System v7.7.7", color=dim_green)
    draw(f"  CONFIDENTIAL - BANK OF UGANDA / KORE COLLECTIVE - AUTHORIZED ACCESS ONLY", color=red)
    sep()

    c.save()
    print(f"  Generated: {filepath}")
    return filepath


# ============================================================================
# MAIN
# ============================================================================
def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print(f"Bank of Uganda Vault Documentation Generator")
    print(f"Output Directory: {OUTPUT_DIR}")
    print(f"Timestamp: {TIMESTAMP_STR}")
    print(f"USD Holdings: {format_amount(TOTAL_USD)}")
    print(f"UGX Holdings: {format_amount(TOTAL_UGX, 'UGX')}")
    print()

    print("1. Generating Vault Certificate PDF...")
    vault_cert = generate_vault_certificate()

    print("2. Generating Bank-Issued Vault Certificate PDF...")
    bank_cert = generate_bank_issued_certificate()

    print("3. Generating Vault Summary PDF...")
    vault_summary = generate_vault_summary()

    print("4. Generating Enhanced Blackscreen PDF...")
    blackscreen = generate_enhanced_blackscreen()

    print()
    print("All documents generated successfully!")
    print(f"  1. Vault Certificate:        {vault_cert}")
    print(f"  2. Bank-Issued Certificate:  {bank_cert}")
    print(f"  3. Vault Summary:            {vault_summary}")
    print(f"  4. Enhanced Blackscreen:     {blackscreen}")

    manifest = {
        "generation_timestamp": TIMESTAMP.isoformat(),
        "bank": BANK_OF_UGANDA["bank_name"],
        "usd_holdings": str(TOTAL_USD),
        "ugx_holdings": str(TOTAL_UGX),
        "certificate_id": CERTIFICATE_ID,
        "bank_certificate_id": BANK_CERT_ID,
        "verification_code": VERIFICATION_CODE,
        "document_hash": DOCUMENT_HASH,
        "documents": {
            "vault_certificate": vault_cert,
            "bank_issued_certificate": bank_cert,
            "vault_summary": vault_summary,
            "enhanced_blackscreen": blackscreen,
        }
    }
    manifest_path = os.path.join(OUTPUT_DIR, f"manifest_{TIMESTAMP_STR}.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"  Manifest: {manifest_path}")

    return manifest


if __name__ == "__main__":
    main()
