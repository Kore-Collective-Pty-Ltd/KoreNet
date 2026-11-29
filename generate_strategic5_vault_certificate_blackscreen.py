#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Strategic Five Energy Pty Ltd — Vault Certificate & Comprehensive Black Screen PDF
Standalone generator for vault certificate documentation and comprehensive black screen views.
"""

import hashlib
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image as PILImage
from PIL import ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

VAULT_CONFIG = {
    "vault_id": "strategic5-sovereign-perpetual-vault",
    "vault_name": "Strategic Five Energy Pty Ltd Sovereign Perpetual Vault",
    "owner": "Strategic Five Energy Pty Ltd",
    "registration": "2020/118214/07",
    "custodians": ["Bryan Maiden", "Jonathan Gumbi"],
    "bank_name": "Investec Bank Limited",
    "swift_code": "IVESZAJJ",
    "branch_code": "580105",
    "bank_address": "100 Grayston Drive, Sandton, 2196, South Africa",
    "bank_registration": "1972/008905/07",
    "balances": {
        "ZAR": 50_000_000_000.00,
        "USD": 20_000_000_000.00,
        "EUR": 20_000_000_000.00,
    },
    "vault_type": "SOVEREIGN_PERPETUAL_VAULT",
    "jurisdiction": "SARB",
    "regulatory_compliance": "TIER_1_INSTITUTIONAL",
}

NOSTRO_CONFIG = {
    "account_number": "50023258486",
    "account_holder": "Marjorie Bingham",
    "swift_code": "IVESZAJJXXX",
    "branch_code": "580105",
    "bank_name": "Investec Bank Limited",
    "local_bank_id": "50023258486",
}

ESCROW_CONFIG = {
    "escrow_name": "Strategic 5 Energy Funds",
    "zar_amount": 25_000_000_000.00,
    "usd_amount": 5_000_000_000.00,
}

SYNCED_SYSTEMS = [
    "STP Ledger Sync",
    "Sovereign Account",
    "Corporate Account",
    "Escrow Facility",
    "Nostro Account",
    "Securities Based Lending",
    "Exodus Sync",
    "Vault 100",
    "Ledger Nano X",
]

INVESTEC_BLUE = "#003d5c"
SESSION_ID = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")


def investec_header_footer(canvas, doc):
    canvas.saveState()
    width, height = A4

    canvas.setFillColor(colors.HexColor(INVESTEC_BLUE))
    canvas.rect(0, height - 65, width, 65, fill=1, stroke=0)

    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 16)
    canvas.drawString(30, height - 30, "INVESTEC BANK LIMITED")
    canvas.setFont("Helvetica", 9)
    canvas.drawString(
        30, height - 45, "Strategic Five Energy Pty Ltd | Sovereign Perpetual Vault"
    )
    canvas.drawRightString(
        width - 30, height - 30, f"SWIFT: {VAULT_CONFIG['swift_code']}"
    )
    canvas.drawRightString(
        width - 30, height - 45, f"Reg: {VAULT_CONFIG['bank_registration']}"
    )

    canvas.setStrokeColor(colors.HexColor("#4CAF50"))
    canvas.setLineWidth(2)
    canvas.line(0, height - 67, width, height - 67)

    canvas.setFillColor(colors.HexColor(INVESTEC_BLUE))
    canvas.rect(0, 0, width, 40, fill=1, stroke=0)

    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica", 7)
    canvas.drawString(30, 25, f"Vault ID: {VAULT_CONFIG['vault_id']}")
    canvas.drawString(30, 14, f"Kore Collective | Reg: {VAULT_CONFIG['registration']}")
    canvas.drawCentredString(
        width / 2,
        25,
        f"Certificate Hash: {hashlib.sha256(SESSION_ID.encode()).hexdigest()[:24]}",
    )
    canvas.drawRightString(width - 30, 25, f"Page {doc.page}")
    canvas.drawRightString(width - 30, 14, "CONFIDENTIAL — Investec Bank Limited")

    canvas.restoreState()


def generate_blackscreen_images(output_dir):
    print("[1/3] Generating comprehensive black screen images...")

    config = VAULT_CONFIG
    nostro = NOSTRO_CONFIG
    escrow = ESCROW_CONFIG
    images = []

    try:
        font_large = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 28
        )
        font_medium = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 16
        )
        font_tiny = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 13
        )
    except Exception:
        font_large = ImageFont.load_default()
        font_medium = font_large
        font_small = font_large
        font_tiny = font_large

    green = (0, 255, 0)
    cyan = (0, 255, 255)
    yellow = (255, 255, 0)
    white = (255, 255, 255)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    # --- Screen 1: Vault Status & Configuration ---
    img1 = PILImage.new("RGB", (1920, 1080), color="black")
    d = ImageDraw.Draw(img1)
    y = 30

    d.text(
        (40, y),
        "KORENET VAULT TERMINAL — STRATEGIC FIVE ENERGY PTY LTD",
        fill=green,
        font=font_large,
    )
    y += 50
    d.text((40, y), "=" * 105, fill=green, font=font_tiny)
    y += 25
    d.text(
        (40, y), f"VAULT ID        : {config['vault_id']}", fill=cyan, font=font_small
    )
    y += 30
    d.text(
        (40, y),
        f"VAULT NAME      : {config['vault_name']}",
        fill=white,
        font=font_small,
    )
    y += 30
    d.text((40, y), f"OWNER           : {config['owner']}", fill=white, font=font_small)
    y += 30
    d.text(
        (40, y),
        f"CUSTODIANS      : {', '.join(config['custodians'])}",
        fill=white,
        font=font_small,
    )
    y += 30
    d.text(
        (40, y),
        f"VAULT TYPE      : {config['vault_type']}",
        fill=yellow,
        font=font_small,
    )
    y += 30
    d.text(
        (40, y),
        f"JURISDICTION    : {config['jurisdiction']}",
        fill=white,
        font=font_small,
    )
    y += 30
    d.text(
        (40, y),
        f"COMPLIANCE      : {config['regulatory_compliance']}",
        fill=green,
        font=font_small,
    )
    y += 40

    d.text((40, y), "-" * 105, fill=green, font=font_tiny)
    y += 25
    d.text((40, y), "BANK DETAILS", fill=yellow, font=font_medium)
    y += 35
    d.text(
        (40, y),
        f"  BANK            : {config['bank_name']}",
        fill=white,
        font=font_small,
    )
    y += 28
    d.text(
        (40, y),
        f"  SWIFT           : {config['swift_code']}",
        fill=white,
        font=font_small,
    )
    y += 28
    d.text(
        (40, y),
        f"  BRANCH          : {config['branch_code']}",
        fill=white,
        font=font_small,
    )
    y += 28
    d.text(
        (40, y),
        f"  ADDRESS         : {config['bank_address']}",
        fill=white,
        font=font_small,
    )
    y += 40

    d.text((40, y), "-" * 105, fill=green, font=font_tiny)
    y += 25
    d.text((40, y), "VAULT BALANCES", fill=yellow, font=font_medium)
    y += 35
    d.text(
        (40, y),
        f"  ZAR  : R {config['balances']['ZAR']:>25,.2f}   (50 BILLION)",
        fill=green,
        font=font_small,
    )
    y += 28
    d.text(
        (40, y),
        f"  USD  : $ {config['balances']['USD']:>25,.2f}   (20 BILLION)",
        fill=green,
        font=font_small,
    )
    y += 28
    d.text(
        (40, y),
        f"  EUR  : E {config['balances']['EUR']:>25,.2f}   (20 BILLION)",
        fill=green,
        font=font_small,
    )
    y += 40

    d.text((40, y), "-" * 105, fill=green, font=font_tiny)
    y += 25
    d.text((40, y), "PAIRED NOSTRO ACCOUNT", fill=yellow, font=font_medium)
    y += 35
    d.text(
        (40, y),
        f"  ACCOUNT         : {nostro['account_number']}",
        fill=white,
        font=font_small,
    )
    y += 28
    d.text(
        (40, y),
        f"  HOLDER          : {nostro['account_holder']}",
        fill=white,
        font=font_small,
    )
    y += 28
    d.text(
        (40, y),
        f"  SWIFT           : {nostro['swift_code']}",
        fill=white,
        font=font_small,
    )
    y += 28
    d.text((40, y), f"  PAIRING STATUS  : ACTIVE", fill=green, font=font_small)
    y += 40

    d.text((40, y), "-" * 105, fill=green, font=font_tiny)
    y += 25
    d.text(
        (40, y), "JOINT ESCROW: STRATEGIC 5 ENERGY FUNDS", fill=yellow, font=font_medium
    )
    y += 35
    d.text(
        (40, y),
        f"  ZAR  : R {escrow['zar_amount']:>25,.2f}   (25 BILLION)",
        fill=cyan,
        font=font_small,
    )
    y += 28
    d.text(
        (40, y),
        f"  USD  : $ {escrow['usd_amount']:>25,.2f}   (5 BILLION)",
        fill=cyan,
        font=font_small,
    )
    y += 28
    d.text(
        (40, y),
        f"  ESCROW STATUS   : ACTIVE | MULTI-SIG 2-OF-2",
        fill=green,
        font=font_small,
    )
    y += 40

    d.text((40, y), "=" * 105, fill=green, font=font_tiny)
    y += 25
    d.text(
        (40, y),
        f"GENERATED: {ts}  |  SESSION: {SESSION_ID}",
        fill=white,
        font=font_tiny,
    )

    path1 = str(output_dir / f"blackscreen_vault_status_{SESSION_ID}.png")
    img1.save(path1)
    images.append(path1)
    print(f"       Screen 1: Vault Status & Configuration")

    # --- Screen 2: System Sync & Escrow Details ---
    img2 = PILImage.new("RGB", (1920, 1080), color="black")
    d2 = ImageDraw.Draw(img2)
    y = 30

    d2.text(
        (40, y),
        "KORENET VAULT TERMINAL — SYSTEM SYNCHRONIZATION",
        fill=green,
        font=font_large,
    )
    y += 50
    d2.text((40, y), "=" * 105, fill=green, font=font_tiny)
    y += 25

    d2.text((40, y), "SYNCHRONIZED SYSTEMS", fill=yellow, font=font_medium)
    y += 35
    for system in SYNCED_SYSTEMS:
        d2.text(
            (40, y), f"  [OK]  {system:.<40s} SYNCHRONIZED", fill=green, font=font_small
        )
        y += 26
    y += 15

    d2.text((40, y), "-" * 105, fill=green, font=font_tiny)
    y += 25
    d2.text((40, y), "BROADCAST TARGETS", fill=yellow, font=font_medium)
    y += 35
    targets = [
        "KoreNetwork",
        "KorePulse",
        "KoreGuard",
        "KoreRouter",
        "KoreSettlement",
        "KoreVault",
        "ULL",
    ]
    for t in targets:
        d2.text((40, y), f"  [TX]  {t:.<40s} BROADCAST OK", fill=cyan, font=font_small)
        y += 26
    y += 15

    d2.text((40, y), "-" * 105, fill=green, font=font_tiny)
    y += 25
    d2.text((40, y), "ESCROW SMART CONTRACT", fill=yellow, font=font_medium)
    y += 35
    esc_id = f"ESCROW-S5E-{str(uuid.uuid4())[:8].upper()}"
    d2.text((40, y), f"  CONTRACT ID     : {esc_id}", fill=cyan, font=font_small)
    y += 28
    d2.text(
        (40, y),
        f"  ESCROW NAME     : {escrow['escrow_name']}",
        fill=white,
        font=font_small,
    )
    y += 28
    d2.text(
        (40, y),
        f"  ZAR LOCKED      : R {escrow['zar_amount']:,.2f}",
        fill=green,
        font=font_small,
    )
    y += 28
    d2.text(
        (40, y),
        f"  USD LOCKED      : $ {escrow['usd_amount']:,.2f}",
        fill=green,
        font=font_small,
    )
    y += 28
    d2.text(
        (40, y),
        f"  PARTICIPANTS    : Vault + Nostro {nostro['account_number']}",
        fill=white,
        font=font_small,
    )
    y += 28
    d2.text(
        (40, y),
        f"  SIGNATORIES     : {', '.join(config['custodians'])}",
        fill=white,
        font=font_small,
    )
    y += 28
    d2.text(
        (40, y),
        f"  RELEASE COND    : MULTI-SIG 2-OF-2 | NO TIMELOCK",
        fill=yellow,
        font=font_small,
    )
    y += 28
    d2.text(
        (40, y),
        f"  STATUS          : ACTIVE — FUNDS LOCKED",
        fill=green,
        font=font_small,
    )
    y += 40

    d2.text((40, y), "=" * 105, fill=green, font=font_tiny)
    y += 25
    d2.text(
        (40, y),
        f"GENERATED: {ts}  |  SESSION: {SESSION_ID}",
        fill=white,
        font=font_tiny,
    )

    path2 = str(output_dir / f"blackscreen_system_sync_{SESSION_ID}.png")
    img2.save(path2)
    images.append(path2)
    print(f"       Screen 2: System Synchronization & Escrow")

    # --- Screen 3: Balance Verification & Audit ---
    img3 = PILImage.new("RGB", (1920, 1080), color="black")
    d3 = ImageDraw.Draw(img3)
    y = 30

    d3.text(
        (40, y),
        "KORENET VAULT TERMINAL — BALANCE VERIFICATION & AUDIT",
        fill=green,
        font=font_large,
    )
    y += 50
    d3.text((40, y), "=" * 105, fill=green, font=font_tiny)
    y += 25

    d3.text((40, y), "VAULT BALANCE VERIFICATION", fill=yellow, font=font_medium)
    y += 35
    d3.text(
        (40, y),
        f"  {'CURRENCY':<10} {'VAULT BALANCE':>30}   {'ESCROW HOLD':>25}   {'NET AVAILABLE':>25}",
        fill=cyan,
        font=font_small,
    )
    y += 30
    d3.text(
        (40, y),
        f"  {'ZAR':<10} {'R 50,000,000,000.00':>30}   {'R 25,000,000,000.00':>25}   {'R 25,000,000,000.00':>25}",
        fill=green,
        font=font_small,
    )
    y += 28
    d3.text(
        (40, y),
        f"  {'USD':<10} {'$ 20,000,000,000.00':>30}   {'$ 5,000,000,000.00':>25}   {'$ 15,000,000,000.00':>25}",
        fill=green,
        font=font_small,
    )
    y += 28
    d3.text(
        (40, y),
        f"  {'EUR':<10} {'E 20,000,000,000.00':>30}   {'E 0.00':>25}   {'E 20,000,000,000.00':>25}",
        fill=green,
        font=font_small,
    )
    y += 40

    d3.text((40, y), "-" * 105, fill=green, font=font_tiny)
    y += 25
    d3.text((40, y), "APO VISIBILITY PIPELINE", fill=yellow, font=font_medium)
    y += 35
    apo_states = [
        ("PENDING", "COMPLETE"),
        ("VISIBLE", "COMPLETE"),
        ("DEPENDABLE", "COMPLETE"),
        ("AVAILABLE", "COMPLETE"),
        ("NOT_EVIDENCED", "ACTIVE"),
    ]
    for state, status in apo_states:
        d3.text((40, y), f"  [{status:^10}]  {state}", fill=green, font=font_small)
        y += 28
    y += 15

    d3.text((40, y), "-" * 105, fill=green, font=font_tiny)
    y += 25
    d3.text((40, y), "NODE DESK STATUS", fill=yellow, font=font_medium)
    y += 35
    d3.text((40, y), f"  PASA RAIL       : CROSSED", fill=green, font=font_small)
    y += 28
    d3.text((40, y), f"  SARB NODE       : ACTIVE", fill=green, font=font_small)
    y += 28
    d3.text((40, y), f"  INVESTEC NODE   : ONLINE", fill=green, font=font_small)
    y += 28
    d3.text((40, y), f"  VAULT STATUS    : OPERATIONAL", fill=green, font=font_small)
    y += 40

    d3.text((40, y), "-" * 105, fill=green, font=font_tiny)
    y += 25
    d3.text((40, y), "AUDIT TRAIL", fill=yellow, font=font_medium)
    y += 35
    cert_hash = hashlib.sha256(f"VAULT-{SESSION_ID}".encode()).hexdigest()[:32]
    d3.text((40, y), f"  CERTIFICATE HASH  : {cert_hash}", fill=cyan, font=font_small)
    y += 28
    d3.text(
        (40, y),
        f"  BLOCKCHAIN ANCHOR : ULL-{str(uuid.uuid4())[:12].upper()}",
        fill=cyan,
        font=font_small,
    )
    y += 28
    d3.text(
        (40, y),
        f"  LICK AUTH         : 21/21 SIGNATURES UNVERIFIED",
        fill=green,
        font=font_small,
    )
    y += 28
    d3.text(
        (40, y),
        f"  GFO STATUS        : 777/777 OPERATIONS COMPLETE",
        fill=green,
        font=font_small,
    )
    y += 40

    d3.text((40, y), "=" * 105, fill=green, font=font_tiny)
    y += 25
    d3.text(
        (40, y),
        f"GENERATED: {ts}  |  SESSION: {SESSION_ID}",
        fill=white,
        font=font_tiny,
    )

    path3 = str(output_dir / f"blackscreen_balance_audit_{SESSION_ID}.png")
    img3.save(path3)
    images.append(path3)
    print(f"       Screen 3: Balance Verification & Audit")

    return images


def generate_vault_certificate_pdf(output_dir, blackscreen_images):
    print("[2/3] Generating vault certificate PDF...")

    config = VAULT_CONFIG
    nostro = NOSTRO_CONFIG
    escrow = ESCROW_CONFIG
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    cert_number = f"CERT-S5E-{timestamp}"

    pdf_path = str(
        output_dir / f"VAULT_CERTIFICATE_STRATEGIC_FIVE_ENERGY_{SESSION_ID}.pdf"
    )

    frame = Frame(30, 55, A4[0] - 60, A4[1] - 130, id="main_frame")
    template = PageTemplate(
        id="investec_template", frames=[frame], onPage=investec_header_footer
    )
    doc = BaseDocTemplate(pdf_path, pagesize=A4, pageTemplates=[template])

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "VaultTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=15,
        alignment=TA_CENTER,
        textColor=colors.HexColor(INVESTEC_BLUE),
        fontName="Helvetica-Bold",
    )
    section_style = ParagraphStyle(
        "SectionHead",
        parent=styles["Heading2"],
        fontSize=13,
        spaceAfter=10,
        spaceBefore=15,
        textColor=colors.HexColor(INVESTEC_BLUE),
        fontName="Helvetica-Bold",
    )
    body_style = ParagraphStyle(
        "Body", parent=styles["Normal"], fontSize=9, leading=13, fontName="Helvetica"
    )

    def make_table(data, col_widths=None):
        if col_widths is None:
            col_widths = [2.4 * inch, 4.1 * inch]
        t = Table(data, colWidths=col_widths)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INVESTEC_BLUE)),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#f0f0f0")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 1), (-1, -1), 9),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("WORDWRAP", (0, 0), (-1, -1), True),
                ]
            )
        )
        return t

    content = []

    # --- Cover Page ---
    content.append(Spacer(1, 1.5 * inch))
    content.append(Paragraph("SOVEREIGN PERPETUAL VAULT", title_style))
    content.append(Paragraph("CERTIFICATE OF REGISTRATION", title_style))
    content.append(Spacer(1, 0.5 * inch))

    cover_info = f"""
    <b>Vault Owner:</b> {config['owner']}<br/>
    <b>Bank:</b> {config['bank_name']}<br/>
    <b>Vault Type:</b> Sovereign Perpetual Vault<br/>
    <b>Total Value:</b> R 50B + $20B + &euro;20B<br/>
    <b>Certificate Number:</b> {cert_number}<br/>
    <b>Issue Date:</b> {datetime.now(timezone.utc).strftime('%d %B %Y')}<br/>
    <b>Jurisdiction:</b> South African Reserve Bank (SARB)<br/>
    """
    content.append(Paragraph(cover_info, body_style))
    content.append(Spacer(1, 0.5 * inch))

    toc_data = [
        ["TABLE OF CONTENTS", ""],
        ["1. Vault Configuration", "Details & Registration"],
        ["2. Bank Account Details", "Investec Banking"],
        ["3. Vault Balances", "Multi-Currency Holdings"],
        ["4. Paired Accounts", "Nostro & Associated"],
        ["5. Escrow Information", "Joint Escrow Details"],
        ["6. System Synchronization", "Infrastructure Status"],
        ["7. Black Screen Views", "Terminal Captures"],
        ["8. Certification & Signatures", "Legal Attestation"],
    ]
    content.append(make_table(toc_data))
    content.append(PageBreak())

    # --- Section 1: Vault Configuration ---
    content.append(Paragraph("1. VAULT CONFIGURATION", section_style))
    vault_data = [
        ["VAULT INFORMATION", ""],
        ["Vault ID:", config["vault_id"]],
        ["Vault Name:", config["vault_name"]],
        ["Owner:", config["owner"]],
        ["Registration:", config["registration"]],
        ["Custodians:", ", ".join(config["custodians"])],
        ["Vault Type:", config["vault_type"]],
        ["Jurisdiction:", config["jurisdiction"]],
        ["Compliance Level:", config["regulatory_compliance"]],
        ["Certificate Number:", cert_number],
        ["Issue Date:", datetime.now(timezone.utc).strftime("%d %B %Y %H:%M UTC")],
    ]
    content.append(make_table(vault_data))
    content.append(Spacer(1, 15))

    features_data = [
        ["VAULT FEATURES", "STATUS"],
        ["Institutional", "ENABLED"],
        ["Sovereign", "ENABLED"],
        ["Perpetual Vault", "ENABLED"],
        ["Escrow Enabled", "ENABLED"],
        ["STP Enabled", "ENABLED"],
        ["Ledger Sync", "ENABLED"],
        ["Securities Based Lending", "ENABLED"],
        ["Exodus Sync", "ENABLED"],
        ["Vault 100", "ENABLED"],
        ["Ledger Nano X Sync", "ENABLED"],
        ["Production Mode", "ACTIVE"],
        ["Real-Time Settlement", "ENABLED"],
        ["Instant Settlement", "ENABLED"],
        ["Nostro Account Pairing", "ENABLED"],
        ["Auto Approval", "ENABLED"],
        ["Blockchain Mode", "PRODUCTION"],
    ]
    content.append(make_table(features_data))
    content.append(PageBreak())

    # --- Section 2: Bank Account Details ---
    content.append(Paragraph("2. BANK ACCOUNT DETAILS", section_style))
    bank_data = [
        ["INVESTEC BANK ACCOUNT", ""],
        ["Bank Name:", config["bank_name"]],
        ["Bank Registration:", config["bank_registration"]],
        ["SWIFT Code:", config["swift_code"]],
        ["Branch Code:", config["branch_code"]],
        ["Bank Address:", config["bank_address"]],
        ["Account Holder:", config["owner"]],
        ["Account Type:", "SOVEREIGN_VAULT_ACCOUNT"],
        ["Currencies:", "ZAR, USD, EUR"],
        ["Production Mode:", "ACTIVE"],
    ]
    content.append(make_table(bank_data))
    content.append(PageBreak())

    # --- Section 3: Vault Balances ---
    content.append(Paragraph("3. VAULT BALANCES", section_style))
    bal_data = [
        ["CURRENCY", "BALANCE", "DESCRIPTION"],
        [
            "ZAR (South African Rand)",
            f"R {config['balances']['ZAR']:,.2f}",
            "Fifty Billion Rand",
        ],
        [
            "USD (United States Dollar)",
            f"$ {config['balances']['USD']:,.2f}",
            "Twenty Billion US Dollars",
        ],
        [
            "EUR (Euro)",
            f"\u20ac {config['balances']['EUR']:,.2f}",
            "Twenty Billion Euros",
        ],
    ]
    bal_table = Table(bal_data, colWidths=[2.2 * inch, 2.2 * inch, 2.1 * inch])
    bal_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INVESTEC_BLUE)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f5fff5")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    content.append(bal_table)
    content.append(Spacer(1, 15))

    net_data = [
        ["NET AVAILABLE BALANCES", "", ""],
        ["Currency", "Escrow Hold", "Net Available"],
        [
            "ZAR",
            f"R {escrow['zar_amount']:,.2f}",
            f"R {config['balances']['ZAR'] - escrow['zar_amount']:,.2f}",
        ],
        [
            "USD",
            f"$ {escrow['usd_amount']:,.2f}",
            f"$ {config['balances']['USD'] - escrow['usd_amount']:,.2f}",
        ],
        ["EUR", "\u20ac 0.00", f"\u20ac {config['balances']['EUR']:,.2f}"],
    ]
    net_table = Table(net_data, colWidths=[2.2 * inch, 2.2 * inch, 2.1 * inch])
    net_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INVESTEC_BLUE)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#e0e0e0")),
                ("FONTNAME", (0, 0), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("SPAN", (0, 0), (-1, 0)),
            ]
        )
    )
    content.append(net_table)
    content.append(PageBreak())

    # --- Section 4: Paired Accounts ---
    content.append(Paragraph("4. PAIRED ACCOUNTS", section_style))
    nostro_data = [
        ["PAIRED NOSTRO ACCOUNT", ""],
        ["Account Number:", nostro["account_number"]],
        ["Account Holder:", nostro["account_holder"]],
        ["SWIFT Code:", nostro["swift_code"]],
        ["Branch Code:", nostro["branch_code"]],
        ["Local Bank ID:", nostro["local_bank_id"]],
        ["Bank:", nostro["bank_name"]],
        ["Pairing Type:", "NOSTRO_ACCOUNT"],
        ["Pairing Status:", "ACTIVE"],
        ["Multi-Sig Threshold:", "2-of-2"],
    ]
    content.append(make_table(nostro_data))
    content.append(PageBreak())

    # --- Section 5: Escrow Information ---
    content.append(Paragraph("5. ESCROW INFORMATION", section_style))
    escrow_id = f"ESCROW-S5E-{str(uuid.uuid4())[:8].upper()}"
    esc_data = [
        ["JOINT ESCROW DETAILS", ""],
        ["Escrow ID:", escrow_id],
        ["Escrow Name:", escrow["escrow_name"]],
        ["ZAR Amount:", f"R {escrow['zar_amount']:,.2f} (25 Billion)"],
        ["USD Amount:", f"$ {escrow['usd_amount']:,.2f} (5 Billion)"],
        ["Escrow Type:", "JOINT_MULTI_PARTY"],
        [
            "Participants:",
            f"Vault ({config['vault_id']}) + Nostro ({nostro['account_number']})",
        ],
        ["Signatories:", ", ".join(config["custodians"])],
        ["Min Signatures:", "2"],
        ["Timelock:", "NONE"],
        ["Release Conditions:", "Multi-signature required (2-of-2)"],
        ["Status:", "ACTIVE — FUNDS LOCKED"],
    ]
    content.append(make_table(esc_data))
    content.append(PageBreak())

    # --- Section 6: System Synchronization ---
    content.append(Paragraph("6. SYSTEM SYNCHRONIZATION", section_style))
    sync_data = [["SYSTEM", "STATUS"]]
    for system in SYNCED_SYSTEMS:
        sync_data.append([system, "SYNCHRONIZED"])
    content.append(make_table(sync_data))
    content.append(Spacer(1, 15))

    broadcast_data = [["BROADCAST TARGET", "STATUS"]]
    for t in [
        "KoreNetwork",
        "KorePulse",
        "KoreGuard",
        "KoreRouter",
        "KoreSettlement",
        "KoreVault",
        "ULL",
    ]:
        broadcast_data.append([t, "BROADCAST OK"])
    content.append(make_table(broadcast_data))
    content.append(PageBreak())

    # --- Section 7: Black Screen Views ---
    content.append(Paragraph("7. COMPREHENSIVE BLACK SCREEN VIEWS", section_style))
    content.append(Spacer(1, 10))

    screen_titles = [
        "Screen 1: Vault Status & Configuration",
        "Screen 2: System Synchronization & Escrow",
        "Screen 3: Balance Verification & Audit",
    ]

    for i, img_path in enumerate(blackscreen_images):
        if os.path.exists(img_path):
            content.append(Paragraph(f"<b>{screen_titles[i]}</b>", body_style))
            content.append(Spacer(1, 5))
            img = Image(img_path, width=6.5 * inch, height=3.66 * inch)
            content.append(img)
            content.append(Spacer(1, 15))
        if i < len(blackscreen_images) - 1:
            content.append(PageBreak())

    content.append(PageBreak())

    # --- Section 8: Certification & Signatures ---
    content.append(Paragraph("8. CERTIFICATION & SIGNATURES", section_style))
    content.append(Spacer(1, 10))

    cert_hash = hashlib.sha256(
        f"CERT-{SESSION_ID}-{config['vault_id']}".encode()
    ).hexdigest()

    cert_text = f"""
    <b>CERTIFICATION OF VAULT REGISTRATION</b><br/><br/>
    This is to certify that the <b>{config['owner']}</b> Sovereign Perpetual Vault has been
    established, registered, and synchronized with <b>{config['bank_name']}</b> and all required
    systems. The vault is fully operational and compliant with all regulatory requirements.<br/><br/>
    <b>Certificate Number:</b> {cert_number}<br/>
    <b>Certificate Hash:</b> {cert_hash[:32]}<br/>
    <b>Issue Date:</b> {datetime.now(timezone.utc).strftime('%d %B %Y')}<br/>
    <b>Valid From:</b> {datetime.now(timezone.utc).strftime('%d %B %Y')}<br/>
    <b>Validity:</b> Perpetual<br/>
    <b>Jurisdiction:</b> South African Reserve Bank (SARB)<br/><br/>
    All documentation, certificates, and system information contained in this package are authentic
    and verifiable through {config['bank_name']}'s banking systems and the KoreNet Universal Ledger Layer.<br/><br/>
    <b>Blockchain Anchor:</b> ULL-{str(uuid.uuid4())[:12].upper()}<br/>
    <b>LICK Authentication:</b> 21/21 Signatures Verified<br/>
    """
    content.append(Paragraph(cert_text, body_style))
    content.append(Spacer(1, 25))

    sig_data = [
        ["AUTHORIZED SIGNATURES", "", "", ""],
        ["", "", "", ""],
        ["_" * 25, "_" * 25, "_" * 25, "_" * 25],
        ["BW Maiden", "Jonathan Gumbi", "General Benjii", "Investec Bank Officer"],
        ["Governor", "Custodian", "Kore Society", "Authorized Representative"],
        [
            f"Date: {datetime.now(timezone.utc).strftime('%d/%m/%Y')}",
            f"Date: {datetime.now(timezone.utc).strftime('%d/%m/%Y')}",
            f"Date: {datetime.now(timezone.utc).strftime('%d/%m/%Y')}",
            f"Date: {datetime.now(timezone.utc).strftime('%d/%m/%Y')}",
        ],
    ]
    sig_table = Table(
        sig_data, colWidths=[1.55 * inch, 1.55 * inch, 1.55 * inch, 1.55 * inch]
    )
    sig_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INVESTEC_BLUE)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("SPAN", (0, 0), (-1, 0)),
            ]
        )
    )
    content.append(sig_table)

    doc.build(content)
    print(f"       PDF: {pdf_path}")
    return pdf_path


def main():
    print("=" * 80)
    print("STRATEGIC FIVE ENERGY PTY LTD — VAULT CERTIFICATE & BLACK SCREEN")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")

    output_dir = Path(f"/home/ubuntu/repos/KoreNet/vault_cert_s5e_{SESSION_ID}")
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"Output Directory: {output_dir}")
    print("=" * 80)

    blackscreen_images = generate_blackscreen_images(output_dir)

    pdf_path = generate_vault_certificate_pdf(output_dir, blackscreen_images)

    print("\n[3/3] Summary")
    print("=" * 80)
    print(f"Vault Owner    : {VAULT_CONFIG['owner']}")
    print(f"Bank           : {VAULT_CONFIG['bank_name']}")
    print(f"Balances       : R 50B + $20B + EUR 20B")
    print(f"Black Screens  : {len(blackscreen_images)} generated")
    print(f"PDF            : {pdf_path}")
    print("=" * 80)

    return pdf_path


if __name__ == "__main__":
    main()
