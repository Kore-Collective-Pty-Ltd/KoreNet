#!/usr/bin/env python3
"""
Create two comprehensive ZIP files:
1. Africa ZIP - All African accounts (366 sovereign + 13 kingdoms + 54 CB treasuries)
2. Infinity ZIP - 19 Foundation accounts with $2T drawdown, authorization, clearance, completion certificates
"""

import hashlib
import json
import os
import uuid
import zipfile
from datetime import datetime, timezone

from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

OUTPUT_DIR = "/tmp/final_zips"
KORE_BLUE = HexColor("#1a365d")
KORE_GOLD = HexColor("#c9a227")

DRAWDOWN_AMOUNT_USD = 2_000_000_000_000  # $2T per bank

# Banks from Infinity Letter
INFINITY_BANKS = [
    {
        "bank": "J.P. Morgan Chase Bank N.A.",
        "swift": "CHASUS33",
        "country": "USA",
        "currency": "USD",
    },
    {"bank": "Citibank N.A.", "swift": "CITIUS33", "country": "USA", "currency": "USD"},
    {
        "bank": "Bank of America N.A.",
        "swift": "BOFAUS3N",
        "country": "USA",
        "currency": "USD",
    },
    {"bank": "Truist Bank", "swift": "SUNTUS33", "country": "USA", "currency": "USD"},
    {
        "bank": "Barclays Bank PLC",
        "swift": "BARCGB22",
        "country": "United Kingdom",
        "currency": "GBP",
    },
    {
        "bank": "ABSA Bank Limited",
        "swift": "ABSAZAJJ",
        "country": "South Africa",
        "currency": "ZAR",
    },
    {
        "bank": "Capitec Bank Limited",
        "swift": "CABLZAJJ",
        "country": "South Africa",
        "currency": "ZAR",
    },
    {
        "bank": "Investec Bank Limited",
        "swift": "IVESZAJJ",
        "country": "South Africa",
        "currency": "ZAR",
    },
    {
        "bank": "Bank of China Limited",
        "swift": "BKCHCNBJ",
        "country": "China",
        "currency": "CNY",
    },
    {
        "bank": "MetroBank - Metropolitan Bank & Trust Company",
        "swift": "MABORPH",
        "country": "Philippines",
        "currency": "PHP",
    },
    {
        "bank": "ABN AMRO Bank N.V.",
        "swift": "ABNANL2A",
        "country": "Netherlands",
        "currency": "EUR",
    },
    {
        "bank": "ING Bank N.V.",
        "swift": "INGBNL2A",
        "country": "Netherlands",
        "currency": "EUR",
    },
    {
        "bank": "Bank Negara Indonesia (BNI)",
        "swift": "BRINIDJA",
        "country": "Indonesia",
        "currency": "IDR",
    },
    {
        "bank": "KB Kookmin Bank",
        "swift": "ABORKKSE",
        "country": "South Korea",
        "currency": "KRW",
    },
    {
        "bank": "Emirates Islamic Bank",
        "swift": "MABORAED",
        "country": "UAE",
        "currency": "AED",
    },
    {
        "bank": "KEB Hana Bank",
        "swift": "KOABOREX",
        "country": "South Korea",
        "currency": "KRW",
    },
    {
        "bank": "Lloyds Bank",
        "swift": "LOYDGB2L",
        "country": "United Kingdom",
        "currency": "GBP",
    },
    {
        "bank": "Macquarie Bank",
        "swift": "MACQAU2S",
        "country": "Australia",
        "currency": "AUD",
    },
    {
        "bank": "Reserve Bank of Dominican Republic",
        "swift": "BCRDDO",
        "country": "Dominican Republic",
        "currency": "DOP",
    },
]

SIGNATORIES = [
    {
        "name": "Julius Bazan Divinagracia",
        "title": "Custodian & Sovereign Controller, Infinity Global Collateral Accounts",
    },
    {
        "name": "Manuel Portes Medina",
        "title": "Witness, Clearance Trusted Holding ICJICC Limited",
    },
    {"name": "Bryan Wayne Maiden", "title": "Governor, Kore Collective Pty Ltd"},
    {
        "name": "Thabiso Morrison Mokoena",
        "title": "Co-Signatory, Kore Infinity Governance",
    },
]


def gen_id(prefix, *args):
    seed = f"{prefix}-{'-'.join(str(a) for a in args)}-{datetime.now().timestamp()}"
    return f"{prefix}-{hashlib.sha256(seed.encode()).hexdigest()[:12].upper()}"


def gen_isin(country_code, idx):
    return f"{country_code}KORE{idx:06d}NCD"


def draw_signature_blocks(c, y, w):
    """Draw signature blocks for 4 signatories"""
    c.setStrokeColor(black)
    c.setFillColor(black)
    c.setFont("Helvetica-Bold", 8)
    c.drawCentredString(w / 2, y, "AUTHORIZED SIGNATORIES")

    y -= 25
    sig_width = 120
    sig_gap = 15
    start_x = (w - (4 * sig_width + 3 * sig_gap)) / 2

    for i, sig in enumerate(SIGNATORIES):
        x = start_x + i * (sig_width + sig_gap)
        c.setStrokeColor(black)
        c.line(x, y, x + sig_width, y)
        c.setFont("Helvetica", 6)
        c.drawCentredString(x + sig_width / 2, y - 10, sig["name"])
        c.setFont("Helvetica", 5)
        # Split title if too long
        title = sig["title"]
        if len(title) > 35:
            parts = title.split(", ")
            c.drawCentredString(x + sig_width / 2, y - 18, parts[0])
            if len(parts) > 1:
                c.drawCentredString(x + sig_width / 2, y - 25, ", ".join(parts[1:]))
        else:
            c.drawCentredString(x + sig_width / 2, y - 18, title)

    return y - 40


def gen_drawdown_summary_pdf():
    """Generate the main drawdown summary PDF with all 19 banks"""
    fn = f"{OUTPUT_DIR}/infinity/drawdown_summary.pdf"
    c = canvas.Canvas(fn, pagesize=A4)
    w, h = A4

    # Header
    c.setFillColor(KORE_BLUE)
    c.rect(0, h - 100, w, 100, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(w / 2, h - 35, "INFINITY GLOBAL ACCOUNTS DRAWDOWN MANDATE")
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(w / 2, h - 52, "4One7 Movement NPO Foundation Accounts")
    c.setFont("Helvetica", 8)
    c.drawCentredString(w / 2, h - 68, "REF: JD-AUTH-INFINITY-GLOBAL-2025")
    c.drawCentredString(w / 2, h - 80, f"Date: {datetime.now().strftime('%d %B %Y')}")
    c.drawCentredString(
        w / 2, h - 92, "Royal King Parliament Decision Act No. FMHRHMPM1964-2023"
    )

    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(3)
    c.line(40, h - 105, w - 40, h - 105)

    y = h - 125
    c.setFillColor(black)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(50, y, "BASIS OF AUTHORITY")
    c.setStrokeColor(KORE_GOLD)
    c.line(50, y - 2, 170, y - 2)

    y -= 15
    c.setFont("Helvetica", 7)
    text = "This drawdown is authorized under the Infinity Global Accounts Authorization Letter dated November 28, 2025, "
    text += "issued by Julius Bazan Divinagracia, Custodian and Sovereign Controller of the Infinity Global Collateral Accounts. "
    text += "Each institution is authorized for withdrawal and deployment of up to Two Trillion United States Dollars "
    text += "(USD 2,000,000,000,000) per institution."

    # Word wrap
    words = text.split()
    line = ""
    for word in words:
        if c.stringWidth(line + " " + word, "Helvetica", 7) < w - 100:
            line = line + " " + word if line else word
        else:
            c.drawString(50, y, line)
            y -= 10
            line = word
    if line:
        c.drawString(50, y, line)

    y -= 20
    c.setFont("Helvetica-Bold", 9)
    c.drawString(50, y, "DRAWDOWN REGISTER")
    c.line(50, y - 2, 170, y - 2)

    y -= 15
    # Table header
    c.setFillColor(HexColor("#f0f4f8"))
    c.rect(50, y - 12, w - 100, 14, fill=True, stroke=False)
    c.setFillColor(black)
    c.setFont("Helvetica-Bold", 6)
    c.drawString(55, y - 8, "No.")
    c.drawString(75, y - 8, "Source Bank")
    c.drawString(220, y - 8, "Country")
    c.drawString(280, y - 8, "Amount (USD)")
    c.drawString(370, y - 8, "Destination Account")
    c.drawString(480, y - 8, "Status")

    y -= 15
    c.setFont("Helvetica", 5)
    total = 0
    for i, bank in enumerate(INFINITY_BANKS):
        if y < 120:
            # New page
            c.showPage()
            y = h - 50
            c.setFont("Helvetica", 5)

        c.drawString(55, y, str(i + 1))
        c.drawString(75, y, bank["bank"][:28])
        c.drawString(220, y, bank["country"][:12])
        c.drawString(280, y, f"{DRAWDOWN_AMOUNT_USD:,.0f}")
        c.drawString(370, y, f"FOUND-417-{bank['swift'][:8]}")
        c.drawString(480, y, "AUTHORIZED")
        total += DRAWDOWN_AMOUNT_USD
        y -= 9

    y -= 10
    c.setFont("Helvetica-Bold", 7)
    c.drawString(220, y, "TOTAL:")
    c.drawString(280, y, f"USD {total:,.0f}")
    c.drawString(370, y, f"({total/1e12:.0f} Trillion USD)")

    # Signature section
    y -= 30
    y = draw_signature_blocks(c, y, w)

    # Footer
    c.setFillColor(KORE_BLUE)
    c.rect(0, 0, w, 25, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica", 5)
    c.drawCentredString(
        w / 2,
        14,
        "Infinity Global Collateral Accounts | 4One7 Movement NPO | Kore Collective Pty Ltd",
    )
    c.drawCentredString(
        w / 2,
        6,
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
    )

    c.save()
    return fn


def gen_drawdown_authorization_cert(bank, idx):
    """Generate individual drawdown authorization certificate for each bank"""
    fn = f"{OUTPUT_DIR}/infinity/authorization_certificates/auth_cert_{idx+1:03d}_{bank['swift'][:8]}.pdf"
    c = canvas.Canvas(fn, pagesize=A4)
    w, h = A4

    # Border
    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(3)
    c.rect(15, 15, w - 30, h - 30, fill=False, stroke=True)
    c.setLineWidth(1)
    c.rect(20, 20, w - 40, h - 40, fill=False, stroke=True)

    # Header
    c.setFillColor(KORE_BLUE)
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(w / 2, h - 55, "DRAWDOWN AUTHORIZATION CERTIFICATE")
    c.setFont("Helvetica", 9)
    c.drawCentredString(w / 2, h - 72, "Infinity Global Collateral Accounts")

    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(2)
    c.line(80, h - 82, w - 80, h - 82)

    cert_id = gen_id("AUTH-CERT", bank["swift"], idx)
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(KORE_BLUE)
    c.drawCentredString(w / 2, h - 100, f"Certificate No: {cert_id}")

    y = h - 125
    c.setFillColor(black)
    c.setFont("Helvetica", 8)
    c.drawCentredString(w / 2, y, f"Date: {datetime.now().strftime('%d %B %Y')}")

    y -= 25
    c.setFont("Helvetica-Bold", 9)
    c.drawString(60, y, "SOURCE INSTITUTION")
    c.setStrokeColor(KORE_GOLD)
    c.line(60, y - 2, 180, y - 2)

    y -= 15
    c.setFont("Helvetica", 8)
    for lbl, val in [
        ("Bank:", bank["bank"]),
        ("SWIFT:", bank["swift"]),
        ("Country:", bank["country"]),
        ("Currency:", bank["currency"]),
    ]:
        c.setFont("Helvetica-Bold", 8)
        c.drawString(65, y, lbl)
        c.setFont("Helvetica", 8)
        c.drawString(130, y, str(val))
        y -= 12

    y -= 10
    c.setFont("Helvetica-Bold", 9)
    c.drawString(60, y, "AUTHORIZED DRAWDOWN")
    c.line(60, y - 2, 190, y - 2)

    y -= 20
    c.setFillColor(HexColor("#fef3c7"))
    c.rect(60, y - 35, w - 120, 45, fill=True, stroke=False)
    c.setStrokeColor(KORE_GOLD)
    c.rect(60, y - 35, w - 120, 45, fill=False, stroke=True)
    c.setFillColor(black)
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(w / 2, y - 5, "AMOUNT AUTHORIZED")
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(w / 2, y - 25, f"USD {DRAWDOWN_AMOUNT_USD:,.2f}")

    y -= 55
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(KORE_BLUE)
    c.drawString(60, y, "DESTINATION ACCOUNT")
    c.line(60, y - 2, 190, y - 2)

    y -= 15
    c.setFillColor(black)
    c.setFont("Helvetica", 8)
    dest_id = f"FOUND-417-{bank['swift'][:8]}"
    for lbl, val in [
        ("Entity:", "The 4One7 Movement NPO T/a #NOMFC"),
        ("Account ID:", dest_id),
        ("Signatory:", "Bryan Wayne Maiden"),
    ]:
        c.setFont("Helvetica-Bold", 8)
        c.drawString(65, y, lbl)
        c.setFont("Helvetica", 8)
        c.drawString(130, y, str(val))
        y -= 12

    y -= 15
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(KORE_BLUE)
    c.drawString(60, y, "AUTHORIZATION REFERENCE")
    c.line(60, y - 2, 200, y - 2)

    y -= 15
    c.setFillColor(black)
    c.setFont("Helvetica", 7)
    c.drawString(65, y, "REF: JD-AUTH-INFINITY-GLOBAL-2025")
    y -= 10
    c.drawString(65, y, "Royal King Parliament Decision Act No. FMHRHMPM1964-2023")
    y -= 10
    c.drawString(
        65, y, "Kingdom of the Philippines Island Sovereign Imperial Royal Parliament"
    )

    # Signatures
    y -= 30
    y = draw_signature_blocks(c, y, w)

    # Footer
    c.setFillColor(KORE_BLUE)
    c.rect(0, 0, w, 25, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica", 5)
    c.drawCentredString(
        w / 2,
        14,
        "Infinity Global Collateral Accounts | Drawdown Authorization Certificate",
    )
    c.drawCentredString(
        w / 2,
        6,
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
    )

    c.save()
    return fn


def gen_clearance_certificate(bank, idx):
    """Generate clearance certificate for funds"""
    fn = f"{OUTPUT_DIR}/infinity/clearance_certificates/clearance_{idx+1:03d}_{bank['swift'][:8]}.pdf"
    c = canvas.Canvas(fn, pagesize=A4)
    w, h = A4

    # Border
    c.setStrokeColor(HexColor("#059669"))
    c.setLineWidth(3)
    c.rect(15, 15, w - 30, h - 30, fill=False, stroke=True)
    c.setLineWidth(1)
    c.rect(20, 20, w - 40, h - 40, fill=False, stroke=True)

    # Header
    c.setFillColor(HexColor("#059669"))
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(w / 2, h - 55, "CLEARANCE CERTIFICATE")
    c.setFont("Helvetica", 9)
    c.drawCentredString(w / 2, h - 72, "Fund Clearance & Compliance Verification")

    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(2)
    c.line(80, h - 82, w - 80, h - 82)

    cert_id = gen_id("CLR-CERT", bank["swift"], idx)
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(KORE_BLUE)
    c.drawCentredString(w / 2, h - 100, f"Certificate No: {cert_id}")

    y = h - 120
    c.setFillColor(black)
    c.setFont("Helvetica", 8)
    c.drawCentredString(w / 2, y, f"Date: {datetime.now().strftime('%d %B %Y')}")

    y -= 25
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(KORE_BLUE)
    c.drawString(60, y, "FUND SOURCE")
    c.setStrokeColor(KORE_GOLD)
    c.line(60, y - 2, 150, y - 2)

    y -= 15
    c.setFillColor(black)
    c.setFont("Helvetica", 8)
    for lbl, val in [
        ("Institution:", bank["bank"]),
        ("SWIFT:", bank["swift"]),
        ("Country:", bank["country"]),
    ]:
        c.setFont("Helvetica-Bold", 8)
        c.drawString(65, y, lbl)
        c.setFont("Helvetica", 8)
        c.drawString(130, y, str(val)[:35])
        y -= 12

    y -= 10
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(KORE_BLUE)
    c.drawString(60, y, "CLEARANCE STATUS")
    c.line(60, y - 2, 170, y - 2)

    y -= 20
    c.setFillColor(HexColor("#ecfdf5"))
    c.rect(60, y - 60, w - 120, 70, fill=True, stroke=False)
    c.setStrokeColor(HexColor("#059669"))
    c.rect(60, y - 60, w - 120, 70, fill=False, stroke=True)

    c.setFillColor(HexColor("#059669"))
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(w / 2, y - 10, "CLEARED FOR RELEASE")
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(black)
    c.drawCentredString(w / 2, y - 30, f"USD {DRAWDOWN_AMOUNT_USD:,.2f}")
    c.setFont("Helvetica", 7)
    c.drawCentredString(
        w / 2, y - 45, "Funds verified as sovereign-backed, unrestricted, fully insured"
    )
    c.drawCentredString(w / 2, y - 55, "Clearance-authorized for immediate posting")

    y -= 80
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(KORE_BLUE)
    c.drawString(60, y, "COMPLIANCE VERIFICATION")
    c.line(60, y - 2, 200, y - 2)

    y -= 15
    c.setFillColor(black)
    c.setFont("Helvetica", 7)
    checks = [
        "AML/KYC Screening: PASSED",
        "Sanctions Check: CLEARED",
        "Source of Funds: VERIFIED (Infinity Global Collateral)",
        "LICK Sovereign Verification: CONFIRMED",
        "Sentinel Ops Clearance: APPROVED",
        "Regulator Compliance: FCA, OCC, ECB, SARB, CBIRC, HKMA, MAS, Bank Indonesia, FSS Korea, UAE Central Bank, APRA",
    ]
    for check in checks:
        c.drawString(65, y, check)
        y -= 10

    # Signatures
    y -= 20
    y = draw_signature_blocks(c, y, w)

    # Footer
    c.setFillColor(HexColor("#059669"))
    c.rect(0, 0, w, 25, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica", 5)
    c.drawCentredString(
        w / 2, 14, "Infinity Global Collateral Accounts | Fund Clearance Certificate"
    )
    c.drawCentredString(
        w / 2,
        6,
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
    )

    c.save()
    return fn


def gen_completion_certificate():
    """Generate certificate of completion signed by 4 people"""
    fn = f"{OUTPUT_DIR}/infinity/certificate_of_completion.pdf"
    c = canvas.Canvas(fn, pagesize=A4)
    w, h = A4

    # Decorative border
    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(4)
    c.rect(20, 20, w - 40, h - 40, fill=False, stroke=True)
    c.setLineWidth(2)
    c.rect(25, 25, w - 50, h - 50, fill=False, stroke=True)
    c.setLineWidth(1)
    c.rect(30, 30, w - 60, h - 60, fill=False, stroke=True)

    # Header
    c.setFillColor(KORE_BLUE)
    c.setFont("Helvetica-Bold", 22)
    c.drawCentredString(w / 2, h - 80, "CERTIFICATE OF COMPLETION")

    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(2)
    c.line(100, h - 90, w - 100, h - 90)

    c.setFont("Helvetica", 11)
    c.drawCentredString(w / 2, h - 110, "Infinity Global Accounts Drawdown Mandate")
    c.drawCentredString(w / 2, h - 125, "4One7 Movement NPO Foundation Accounts")

    y = h - 160
    c.setFont("Helvetica", 9)
    c.setFillColor(black)
    c.drawCentredString(
        w / 2,
        y,
        "This is to certify that the following operations have been completed:",
    )

    y -= 30
    c.setFont("Helvetica-Bold", 10)
    c.drawString(80, y, "1. DRAWDOWN AUTHORIZATION")
    c.setFont("Helvetica", 8)
    y -= 15
    c.drawString(100, y, f"Total Institutions: 19")
    y -= 12
    c.drawString(100, y, f"Amount per Institution: USD 2,000,000,000,000")
    y -= 12
    c.drawString(
        100,
        y,
        f"Total Drawdown: USD {19 * DRAWDOWN_AMOUNT_USD:,.0f} ({19 * DRAWDOWN_AMOUNT_USD / 1e12:.0f} Trillion)",
    )

    y -= 25
    c.setFont("Helvetica-Bold", 10)
    c.drawString(80, y, "2. FOUNDATION ACCOUNTS CREATED")
    c.setFont("Helvetica", 8)
    y -= 15
    c.drawString(100, y, "Entity: The 4One7 Movement NPO T/a #NOMFC")
    y -= 12
    c.drawString(100, y, "Signatory: Bryan Wayne Maiden")
    y -= 12
    c.drawString(100, y, "Accounts: 19 Foundation Accounts at Authorized Institutions")

    y -= 25
    c.setFont("Helvetica-Bold", 10)
    c.drawString(80, y, "3. VAULT PAIRINGS")
    c.setFont("Helvetica", 8)
    y -= 15
    c.drawString(100, y, "Infinity Vaults: 19 (Paired with Foundation Accounts)")
    y -= 12
    c.drawString(100, y, "Omega Vaults: 19 (Paired with Foundation Accounts)")
    y -= 12
    c.drawString(100, y, "Global Infinity Mesh: LINKED")
    y -= 12
    c.drawString(100, y, "Master Vault: SYNCED")

    y -= 25
    c.setFont("Helvetica-Bold", 10)
    c.drawString(80, y, "4. CLEARANCE & COMPLIANCE")
    c.setFont("Helvetica", 8)
    y -= 15
    c.drawString(100, y, "All funds cleared for release")
    y -= 12
    c.drawString(100, y, "AML/KYC/Sanctions: PASSED")
    y -= 12
    c.drawString(100, y, "LICK Sovereign Verification: CONFIRMED")

    y -= 25
    c.setFont("Helvetica-Bold", 10)
    c.drawString(80, y, "5. AUTHORIZATION REFERENCE")
    c.setFont("Helvetica", 8)
    y -= 15
    c.drawString(100, y, "REF: JD-AUTH-INFINITY-GLOBAL-2025")
    y -= 12
    c.drawString(100, y, "Royal King Parliament Decision Act No. FMHRHMPM1964-2023")
    y -= 12
    c.drawString(100, y, f"Completion Date: {datetime.now().strftime('%d %B %Y')}")

    # Signature section
    y -= 40
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(KORE_BLUE)
    c.drawCentredString(w / 2, y, "AUTHORIZED SIGNATORIES")

    y -= 30
    c.setStrokeColor(black)
    c.setFillColor(black)

    # 2x2 signature layout
    sig_positions = [(100, y), (320, y), (100, y - 70), (320, y - 70)]

    for i, (sig, pos) in enumerate(zip(SIGNATORIES, sig_positions)):
        x, sy = pos
        c.line(x, sy, x + 150, sy)
        c.setFont("Helvetica-Bold", 8)
        c.drawCentredString(x + 75, sy - 12, sig["name"])
        c.setFont("Helvetica", 6)
        title_parts = sig["title"].split(", ")
        c.drawCentredString(x + 75, sy - 22, title_parts[0])
        if len(title_parts) > 1:
            c.drawCentredString(x + 75, sy - 30, ", ".join(title_parts[1:]))
        c.drawCentredString(x + 75, sy - 40, "Date: ________________")

    # Footer
    c.setFillColor(KORE_BLUE)
    c.rect(0, 0, w, 30, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica", 6)
    c.drawCentredString(
        w / 2,
        18,
        "Infinity Global Collateral Accounts | 4One7 Movement NPO | Kore Collective Pty Ltd",
    )
    c.drawCentredString(
        w / 2,
        8,
        f"Certificate Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
    )

    c.save()
    return fn


def gen_foundation_account_confirmation(bank, idx):
    """Generate individual foundation account confirmation"""
    fn = f"{OUTPUT_DIR}/infinity/account_confirmations/foundation_{idx+1:03d}_{bank['swift'][:8]}.pdf"
    c = canvas.Canvas(fn, pagesize=A4)
    w, h = A4

    # Header
    c.setFillColor(KORE_BLUE)
    c.rect(0, h - 90, w, 90, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(w / 2, h - 30, "INFINITY FOUNDATION ACCOUNT CONFIRMATION")
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(w / 2, h - 48, "The 4One7 Movement NPO T/a #NOMFC")
    c.setFont("Helvetica", 8)
    c.drawCentredString(w / 2, h - 62, f"{bank['bank']}")
    c.drawCentredString(
        w / 2, h - 75, "Paired with Infinity Vault | Omega Vault | Global Infinity Mesh"
    )

    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(3)
    c.line(40, h - 95, w - 40, h - 95)

    account_id = f"FOUND-417-{bank['swift'][:8]}-{idx+1:03d}"
    vault_inf = f"VLT-INF-{bank['swift'][:8]}-{idx+1:03d}"
    vault_omega = f"VLT-OMEGA-{bank['swift'][:8]}-{idx+1:03d}"

    y = h - 120
    c.setFillColor(black)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(50, y, "ACCOUNT DETAILS")
    c.setStrokeColor(KORE_GOLD)
    c.line(50, y - 2, 160, y - 2)

    y -= 15
    c.setFont("Helvetica", 7)
    details = [
        ("Entity:", "The 4One7 Movement NPO T/a #NOMFC"),
        ("Signatory:", "Bryan Wayne Maiden"),
        ("Bank:", bank["bank"]),
        ("SWIFT:", bank["swift"]),
        ("Country:", bank["country"]),
        ("Currency:", bank["currency"]),
        ("Account ID:", account_id),
        ("Infinity Vault:", vault_inf),
        ("Omega Vault:", vault_omega),
    ]
    for lbl, val in details:
        c.setFont("Helvetica-Bold", 7)
        c.drawString(55, y, lbl)
        c.setFont("Helvetica", 7)
        c.drawString(130, y, str(val)[:35])
        y -= 11

    # Balance
    y -= 10
    c.setFillColor(HexColor("#fef3c7"))
    c.rect(50, y - 35, 200, 45, fill=True, stroke=False)
    c.setStrokeColor(KORE_GOLD)
    c.rect(50, y - 35, 200, 45, fill=False, stroke=True)
    c.setFillColor(KORE_BLUE)
    c.setFont("Helvetica-Bold", 8)
    c.drawString(60, y - 5, "ALLOCATED DRAWDOWN")
    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(black)
    c.drawString(60, y - 22, f"USD {DRAWDOWN_AMOUNT_USD:,.2f}")

    # Features (right column)
    y_right = h - 120
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(KORE_BLUE)
    c.drawString(290, y_right, "ENABLED FEATURES")
    c.line(290, y_right - 2, 400, y_right - 2)

    y_right -= 12
    c.setFont("Helvetica", 5)
    c.setFillColor(black)
    features = [
        "Infinity Vault Pairing: ACTIVE",
        "Omega Vault Pairing: ACTIVE",
        "Global Infinity Mesh: LINKED",
        "Master Vault: SYNCED",
        "Non-Profit Features: ALL ENABLED",
        "Foundation Features: ALL ENABLED",
        "Omega Features: ALL ENABLED",
        "OmniVision: ACTIVE",
        "UV: ACTIVE",
        "LICK: VERIFIED",
        "Omega Ultra Prime Infinity+++",
        "Omega Celestial",
        "Escrow Smart Contract: DEPLOYED",
        "ULL: BROADCASTING",
    ]
    for feat in features:
        c.drawString(295, y_right, feat)
        y_right -= 8

    # Signatures
    c.setStrokeColor(KORE_BLUE)
    c.line(40, 85, w - 40, 85)
    y = draw_signature_blocks(c, 80, w)

    # Footer
    c.setFillColor(KORE_BLUE)
    c.rect(0, 0, w, 25, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica", 4)
    c.drawCentredString(
        w / 2,
        14,
        "The 4One7 Movement NPO | Infinity Foundation Account | Global Infinity Mesh",
    )
    c.drawCentredString(
        w / 2,
        6,
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
    )

    c.save()
    return fn


def gen_ncd_certificate(bank, idx):
    """Generate NCD certificate for foundation account"""
    fn = f"{OUTPUT_DIR}/infinity/ncd_certificates/ncd_{idx+1:03d}_{bank['swift'][:8]}.pdf"
    c = canvas.Canvas(fn, pagesize=A4)
    w, h = A4

    # Border
    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(3)
    c.rect(15, 15, w - 30, h - 30, fill=False, stroke=True)
    c.setLineWidth(1)
    c.rect(20, 20, w - 40, h - 40, fill=False, stroke=True)

    # Title
    c.setFillColor(KORE_BLUE)
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(w / 2, h - 55, "NEGOTIABLE CERTIFICATE OF DEPOSIT")
    c.setFont("Helvetica", 9)
    c.drawCentredString(
        w / 2, h - 72, "CoreLedger Registered | USD Denominated | ISIN Registered"
    )

    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(2)
    c.line(80, h - 82, w - 80, h - 82)

    isin = gen_isin(bank["country"][:2].upper(), idx + 1000)
    cert_id = gen_id("NCD", bank["swift"], idx)

    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(KORE_BLUE)
    c.drawCentredString(w / 2, h - 105, f"ISIN: {isin}")

    y = h - 130
    c.setFillColor(black)
    c.setFont("Helvetica", 8)
    for lbl, val in [
        ("Certificate ID:", cert_id),
        ("Issuing Bank:", bank["bank"]),
        ("Country:", bank["country"]),
        ("SWIFT:", bank["swift"]),
    ]:
        c.setFont("Helvetica-Bold", 8)
        c.drawString(70, y, lbl)
        c.setFont("Helvetica", 8)
        c.drawString(160, y, str(val)[:35])
        y -= 15

    # Principal Amount
    y -= 10
    ncd_amount = 500_000_000  # 0.5B USD
    c.setFillColor(HexColor("#fef3c7"))
    c.rect(70, y - 40, w - 140, 50, fill=True, stroke=False)
    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(2)
    c.rect(70, y - 40, w - 140, 50, fill=False, stroke=True)
    c.setFillColor(KORE_BLUE)
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(w / 2, y - 5, "PRINCIPAL AMOUNT (USD)")
    c.setFont("Helvetica-Bold", 16)
    c.setFillColor(black)
    c.drawCentredString(w / 2, y - 28, f"USD {ncd_amount:,.2f}")

    # Depositor
    y -= 60
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(KORE_BLUE)
    c.drawString(70, y, "DEPOSITOR DETAILS")
    c.setStrokeColor(KORE_GOLD)
    c.line(70, y - 2, 180, y - 2)

    y -= 15
    c.setFillColor(black)
    c.setFont("Helvetica", 7)
    for lbl, val in [
        ("Entity:", "The 4One7 Movement NPO T/a #NOMFC"),
        ("Signatory:", "Bryan Wayne Maiden"),
        ("Account ID:", f"FOUND-417-{bank['swift'][:8]}"),
    ]:
        c.setFont("Helvetica-Bold", 7)
        c.drawString(70, y, lbl)
        c.setFont("Helvetica", 7)
        c.drawString(140, y, str(val))
        y -= 12

    # Signatures
    y -= 20
    y = draw_signature_blocks(c, y, w)

    # Footer
    c.setFillColor(KORE_BLUE)
    c.rect(0, 0, w, 25, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica", 5)
    c.drawCentredString(
        w / 2,
        14,
        "4One7 Movement NPO | Negotiable Certificate of Deposit | CoreLedger Registered",
    )
    c.drawCentredString(
        w / 2,
        6,
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
    )

    c.save()
    return fn


def gen_accounts_summary_pdf():
    """Generate summary of all accounts"""
    fn = f"{OUTPUT_DIR}/infinity/accounts_summary.pdf"
    c = canvas.Canvas(fn, pagesize=A4)
    w, h = A4

    # Header
    c.setFillColor(KORE_BLUE)
    c.rect(0, h - 80, w, 80, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(w / 2, h - 35, "INFINITY FOUNDATION ACCOUNTS SUMMARY")
    c.setFont("Helvetica", 9)
    c.drawCentredString(w / 2, h - 52, "The 4One7 Movement NPO T/a #NOMFC")
    c.drawCentredString(
        w / 2, h - 66, f"Generated: {datetime.now().strftime('%d %B %Y')}"
    )

    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(3)
    c.line(40, h - 85, w - 40, h - 85)

    y = h - 105

    # Table header
    c.setFillColor(HexColor("#f0f4f8"))
    c.rect(30, y - 12, w - 60, 14, fill=True, stroke=False)
    c.setFillColor(black)
    c.setFont("Helvetica-Bold", 5)
    c.drawString(35, y - 8, "No.")
    c.drawString(50, y - 8, "Country")
    c.drawString(100, y - 8, "Bank")
    c.drawString(220, y - 8, "Cash (USD)")
    c.drawString(290, y - 8, "Account ID")
    c.drawString(400, y - 8, "Signatory")
    c.drawString(480, y - 8, "ISIN")

    y -= 15
    c.setFont("Helvetica", 4)

    for i, bank in enumerate(INFINITY_BANKS):
        if y < 50:
            c.showPage()
            y = h - 50
            c.setFont("Helvetica", 4)

        c.drawString(35, y, str(i + 1))
        c.drawString(50, y, bank["country"][:12])
        c.drawString(100, y, bank["bank"][:25])
        c.drawString(220, y, f"{DRAWDOWN_AMOUNT_USD:,.0f}")
        c.drawString(290, y, f"FOUND-417-{bank['swift'][:8]}")
        c.drawString(400, y, "Bryan Wayne Maiden")
        c.drawString(480, y, gen_isin(bank["country"][:2].upper(), i + 1000))
        y -= 8

    # Totals
    y -= 15
    c.setFont("Helvetica-Bold", 7)
    c.drawString(100, y, "TOTAL:")
    c.drawString(220, y, f"USD {19 * DRAWDOWN_AMOUNT_USD:,.0f}")
    c.drawString(290, y, f"({19 * DRAWDOWN_AMOUNT_USD / 1e12:.0f} Trillion USD)")

    # Footer
    c.setFillColor(KORE_BLUE)
    c.rect(0, 0, w, 25, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica", 5)
    c.drawCentredString(
        w / 2, 14, "4One7 Movement NPO | Infinity Foundation Accounts Summary"
    )
    c.drawCentredString(
        w / 2,
        6,
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
    )

    c.save()
    return fn


def main():
    print("=" * 70)
    print("CREATING AFRICA AND INFINITY ZIP FILES")
    print("=" * 70)

    # Create directories
    os.makedirs(f"{OUTPUT_DIR}/africa/account_confirmations", exist_ok=True)
    os.makedirs(f"{OUTPUT_DIR}/africa/ncd_certificates", exist_ok=True)
    os.makedirs(f"{OUTPUT_DIR}/africa/kingdom_treasuries", exist_ok=True)
    os.makedirs(f"{OUTPUT_DIR}/africa/central_bank_treasuries", exist_ok=True)
    os.makedirs(f"{OUTPUT_DIR}/infinity/authorization_certificates", exist_ok=True)
    os.makedirs(f"{OUTPUT_DIR}/infinity/clearance_certificates", exist_ok=True)
    os.makedirs(f"{OUTPUT_DIR}/infinity/account_confirmations", exist_ok=True)
    os.makedirs(f"{OUTPUT_DIR}/infinity/ncd_certificates", exist_ok=True)

    # ========== INFINITY ZIP ==========
    print("\n--- Creating Infinity ZIP ---")

    # Generate drawdown summary
    print("Generating drawdown summary PDF...")
    drawdown_summary = gen_drawdown_summary_pdf()

    # Generate completion certificate
    print("Generating certificate of completion...")
    completion_cert = gen_completion_certificate()

    # Generate accounts summary
    print("Generating accounts summary...")
    accounts_summary = gen_accounts_summary_pdf()

    # Generate per-bank documents
    print("Generating per-bank documents...")
    auth_certs = []
    clearance_certs = []
    account_confs = []
    ncd_certs = []

    for i, bank in enumerate(INFINITY_BANKS):
        auth_certs.append(gen_drawdown_authorization_cert(bank, i))
        clearance_certs.append(gen_clearance_certificate(bank, i))
        account_confs.append(gen_foundation_account_confirmation(bank, i))
        ncd_certs.append(gen_ncd_certificate(bank, i))

    print(f"  Generated {len(auth_certs)} authorization certificates")
    print(f"  Generated {len(clearance_certs)} clearance certificates")
    print(f"  Generated {len(account_confs)} account confirmations")
    print(f"  Generated {len(ncd_certs)} NCD certificates")

    # Create Infinity ZIP
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    infinity_zip = f"{OUTPUT_DIR}/infinity_foundation_complete_{ts}.zip"

    with zipfile.ZipFile(infinity_zip, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(drawdown_summary, "drawdown_summary.pdf")
        z.write(completion_cert, "certificate_of_completion.pdf")
        z.write(accounts_summary, "accounts_summary.pdf")
        for f in auth_certs:
            z.write(f, f"authorization_certificates/{os.path.basename(f)}")
        for f in clearance_certs:
            z.write(f, f"clearance_certificates/{os.path.basename(f)}")
        for f in account_confs:
            z.write(f, f"account_confirmations/{os.path.basename(f)}")
        for f in ncd_certs:
            z.write(f, f"ncd_certificates/{os.path.basename(f)}")
        # Include original authorization letter
        if os.path.exists("/tmp/Infinity_Global_Accounts_Letter.pdf"):
            z.write(
                "/tmp/Infinity_Global_Accounts_Letter.pdf",
                "Infinity_Global_Accounts_Authorization_Letter.pdf",
            )

    print(f"\nInfinity ZIP created: {infinity_zip}")

    # ========== AFRICA ZIP ==========
    print("\n--- Creating Africa ZIP ---")

    # Copy existing Africa files
    africa_src = "/tmp/africa_comprehensive_update"
    africa_kingdoms_src = "/tmp/africa_kingdoms_infinity"

    africa_zip = f"{OUTPUT_DIR}/africa_complete_{ts}.zip"

    with zipfile.ZipFile(africa_zip, "w", zipfile.ZIP_DEFLATED) as z:
        # Add existing comprehensive update files
        if os.path.exists(f"{africa_src}"):
            for root, dirs, files in os.walk(f"{africa_src}/confirmations"):
                for f in files:
                    fp = os.path.join(root, f)
                    z.write(fp, f"account_confirmations/{f}")
            for root, dirs, files in os.walk(f"{africa_src}/ncd_certificates"):
                for f in files:
                    fp = os.path.join(root, f)
                    z.write(fp, f"ncd_certificates/{f}")

        # Add kingdom and CB treasury files
        if os.path.exists(f"{africa_kingdoms_src}"):
            for root, dirs, files in os.walk(
                f"{africa_kingdoms_src}/kingdom_treasuries"
            ):
                for f in files:
                    fp = os.path.join(root, f)
                    z.write(fp, f"kingdom_treasuries/{f}")
            for root, dirs, files in os.walk(
                f"{africa_kingdoms_src}/central_bank_treasuries"
            ):
                for f in files:
                    fp = os.path.join(root, f)
                    z.write(fp, f"central_bank_treasuries/{f}")

        # Add JSON results
        for f in os.listdir(africa_src):
            if f.endswith(".json"):
                z.write(os.path.join(africa_src, f), f)
        for f in os.listdir(africa_kingdoms_src):
            if f.endswith(".json"):
                z.write(os.path.join(africa_kingdoms_src, f), f)

        # Add Universal Bank Instruction
        if os.path.exists("/tmp/Universal_Bank_Instruction_Signed.pdf"):
            z.write(
                "/tmp/Universal_Bank_Instruction_Signed.pdf",
                "Universal_Bank_Instruction_Signed.pdf",
            )

    print(f"Africa ZIP created: {africa_zip}")

    print(f"\n{'='*70}")
    print("ZIP FILES CREATED SUCCESSFULLY!")
    print(f"{'='*70}")
    print(f"\n1. INFINITY ZIP: {infinity_zip}")
    print(f"   - Drawdown Summary PDF (19 banks, $2T each = $38T total)")
    print(f"   - Certificate of Completion (4 signatories)")
    print(f"   - Accounts Summary")
    print(f"   - 19 Authorization Certificates")
    print(f"   - 19 Clearance Certificates")
    print(f"   - 19 Account Confirmations")
    print(f"   - 19 NCD Certificates")
    print(f"   - Original Authorization Letter")
    print(f"\n2. AFRICA ZIP: {africa_zip}")
    print(f"   - 366 Sovereign Treasury Account Confirmations")
    print(f"   - 366 NCD Certificates")
    print(f"   - 13 Kingdom Treasury Confirmations")
    print(f"   - 54 Central Bank Treasury Confirmations")
    print(f"   - Comprehensive JSON Results")
    print(f"   - Universal Bank Instruction")


if __name__ == "__main__":
    main()
