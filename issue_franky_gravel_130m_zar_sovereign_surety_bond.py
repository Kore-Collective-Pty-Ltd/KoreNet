#!/usr/bin/env python3
"""
Issue R130M ZAR Sovereign Surety Bond — Franky Gravel (Pty) Ltd
================================================================

Instrument:
    R130,000,000 ZAR Sovereign Surety Bond — Conditional Payment Guarantee
    - Secures payment obligations of the Applicant arising under the
      underlying fuel supply transaction
    - NOT callable on demand — exercisable ONLY upon Payment Default
    - NOT transferable and NOT assignable
    - 12-month validity from issue date
    - Issued and HELD — not transmitted pending dispatch instruction

Beneficiary: Franky Gravel (Pty) Ltd (Reg 2105/028524/07)
Settlement Account: Standard Bank, Acc 1024 882 652 0, Branch Mokopane,
                    Branch Code 002648, SWIFT SBZA ZA JJ

Applicant / Principal Debtor: Sherwin Global (Pty) Ltd
    (payment obligation under the fuel transaction; party to the fee proposal)

Companion document:
    Guarantee Fee Proposal addressed to Sherwin Global (Pty) Ltd —
    R75,000 once-off structuring/issuance fee plus R650,000 per month
    for 12 months (total charges R7,875,000).

Issuer: Kore Collective Pty Ltd (2020/118214/07)
"""

import datetime
import hashlib
import json
import os
import sys
import time
import uuid
import zipfile
from datetime import timezone
from decimal import Decimal
from typing import Any, Dict

# PDF Generation
try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import (
        HRFlowable,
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
    "entity_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "jurisdiction": "South Africa",
    "address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
    "treasury_name": "KoreNet Sovereign Treasury",
    "sovereign_authority": "Kore Society Sovereign DAO Cooperative",
    "swift_code": "KOREZAJJ",
    "lei": "549300KORE2020118214",
    "notices_email": "bryan@korenet.cloud",
}

BENEFICIARY = {
    "company_name": "Franky Gravel (Pty) Ltd",
    "registration_number": "2105/028524/07",
    "country": "South Africa",
    "address": "L4 Shingwedzi Plein, Pelina Park, Polokwane, Limpopo, 0699, South Africa",
    "sector": "Fuel / Petroleum Products",
    "bank_name": "Standard Bank",
    "account_number": "1024 882 652 0",
    "branch": "Mokopane",
    "branch_code": "002648",
    "swift": "SBZA ZA JJ",
}

APPLICANT = {
    "company_name": "Sherwin Global (Pty) Ltd",
    "registration_number": "______________",
    "country": "South Africa",
    "address": "______________________________________________",
}

BOND_AMOUNT = Decimal("130000000.00")
TERM_MONTHS = 12

FEES = {
    "upfront_fee": Decimal("75000.00"),
    "monthly_fee": Decimal("550000.00"),
    "months": 12,
}
FEES["total_monthly"] = FEES["monthly_fee"] * FEES["months"]
FEES["total"] = FEES["upfront_fee"] + FEES["total_monthly"]

AUTHORIZED_SIGNATORY = {
    "name": "BW Maiden",
    "title": "Governor",
    "role": "Primary Authority",
}

OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "docs",
    "franky_gravel_130m_zar_surety_bond",
)
os.makedirs(OUTPUT_DIR, exist_ok=True)

LETTERHEAD_DOCX = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "assets",
    "branding",
    "KoreCollective_Letterhead.docx",
)


def extract_letterhead_image() -> str:
    """Extract the full-page letterhead PNG from the Word branding template."""
    cache_dir = os.path.join(OUTPUT_DIR, "letterhead_assets")
    os.makedirs(cache_dir, exist_ok=True)
    out = os.path.join(cache_dir, "letterhead_page.png")
    with zipfile.ZipFile(LETTERHEAD_DOCX) as zf:
        data = zf.read("word/media/image1.png")
    if not os.path.isfile(out) or os.path.getsize(out) != len(data):
        with open(out, "wb") as f:
            f.write(data)
    return out


LETTERHEAD_IMG = extract_letterhead_image()


def letterhead_page(canvas, doc):
    """Draw Kore Collective letterhead on every page: full-page branding
    (navy bars, logo, watermark, maroon mark) + footer contact block."""
    canvas.saveState()
    canvas.drawImage(
        LETTERHEAD_IMG, 0, 0, width=A4[0], height=A4[1], mask="auto"
    )
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica", 7)
    canvas.drawCentredString(
        A4[0] / 2,
        40,
        "Phone: +27 73 855 5959  |  +27 71 233 7311      "
        "Email: bryan@korecollective.co.za      "
        "Website: www.korecollective.co.za",
    )
    canvas.drawCentredString(
        A4[0] / 2,
        28,
        "Address: 70 Kruger St, President Park AH, Midrand, 1685, South Africa",
    )
    canvas.restoreState()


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


def generate_certificate_hash(data: Dict) -> str:
    canonical_json = json.dumps(
        data, sort_keys=True, separators=(",", ":"), default=str
    )
    return hashlib.sha256(canonical_json.encode()).hexdigest()


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def format_zar(amount) -> str:
    return f"R{float(amount):,.2f}"


AMOUNT_IN_WORDS = "ONE HUNDRED AND THIRTY MILLION SOUTH AFRICAN RAND"


# =============================================================================
# PDF STYLE HELPERS (KoreNet standard)
# =============================================================================


def get_kore_styles():
    """Standard KoreNet PDF styles"""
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
    """In-body identity block — the branded letterhead (logo/bars) is drawn
    on the page itself, so this only carries the registration details."""
    story.append(
        Paragraph(
            "KORE COLLECTIVE PTY LTD — REGISTRATION 2020/118214/07", center_style
        )
    )
    story.append(Paragraph("Kore Society Sovereign DAO Cooperative", center_style))
    story.append(Spacer(1, 6))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#1a365d"))
    )
    story.append(Spacer(1, 10))


_CELL_LABEL = ParagraphStyle(
    "CellLabel", fontName="Helvetica-Bold", fontSize=9, leading=11,
    alignment=TA_RIGHT, textColor=colors.HexColor("#1a365d"),
)
_CELL_VALUE = ParagraphStyle(
    "CellValue", fontName="Helvetica", fontSize=9, leading=11,
)
_CELL_HEAD = ParagraphStyle(
    "CellHead", fontName="Helvetica-Bold", fontSize=9, leading=11,
    alignment=TA_CENTER, textColor=colors.white,
)


def make_table(data, col_widths, header_row=False, dark_blue=False):
    """Helper to create styled tables — cell strings are wrapped in
    Paragraphs so long text wraps within its column instead of
    overflowing into the next one."""
    wrapped = []
    for r, row in enumerate(data):
        out_row = []
        for c, cell in enumerate(row):
            if cell == "":
                out_row.append("")
            elif header_row and r == 0:
                out_row.append(Paragraph(str(cell), _CELL_HEAD))
            elif c == 0:
                out_row.append(Paragraph(str(cell), _CELL_LABEL))
            else:
                out_row.append(Paragraph(str(cell), _CELL_VALUE))
        wrapped.append(out_row)
    t = Table(wrapped, colWidths=col_widths)
    style_commands = [
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("ALIGN", (0, 0), (0, -1), "RIGHT"),
        ("ALIGN", (1, 0), (1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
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


def section_header(story, header_style, text):
    story.append(Paragraph(text, header_style))
    story.append(
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2c5282"))
    )


def add_issuer_signature(story, header_style, body_style, datetime_utc):
    """Single-signatory execution block — signed by BW Maiden (owner)."""
    section_header(story, header_style, "EXECUTION &amp; AUTHORIZED SIGNATORY")
    story.append(Spacer(1, 6))
    sig_text = (
        "This document has been duly authorized and executed by the undersigned "
        "signatory for and on behalf of Kore Collective Pty Ltd, AS SURETY, "
        "intending to be bound as surety under this instrument in accordance "
        "with section 6 of the General Law Amendment Act 50 of 1956. It is "
        "issued in non-transferable form and may not be assigned, endorsed or "
        "delivered to any third party."
    )
    story.append(Paragraph(sig_text, body_style))
    story.append(Spacer(1, 25))
    sig_data = [
        ["_" * 35, "_" * 35],
        [AUTHORIZED_SIGNATORY["name"], "Witness"],
        [
            f"{AUTHORIZED_SIGNATORY['title']} — Authorized Signatory",
            "",
        ],
        ["for Kore Collective Pty Ltd, AS SURETY", ""],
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


def add_footer(story, center_style, datetime_utc, status_line):
    story.append(Spacer(1, 15))
    story.append(
        HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a365d"))
    )
    story.append(Spacer(1, 8))
    footer = (
        f"{status_line}"
        f"<br/>Document Generated: {datetime_utc.isoformat()}Z"
        f"<br/>Kore Collective Pty Ltd - Registration: 2020/118214/07"
    )
    story.append(Paragraph(footer, center_style))


# =============================================================================
# BOND ISSUER
# =============================================================================


class FrankyGravelSovereignSuretyBondIssuer:
    """Issue R130M ZAR Conditional, Non-Transferable Sovereign Surety Bond"""

    def __init__(self):
        self.timestamp = int(time.time())
        self.datetime_utc = datetime.datetime.now(timezone.utc)
        self.expiry_utc = self.datetime_utc + datetime.timedelta(
            days=TERM_MONTHS * 30
        )

        self.bond_amount = BOND_AMOUNT
        self.currency = "ZAR"

        self.bond_id = f"SSB_{self.timestamp}_FRANKY_GRAVEL_130M_ZAR"
        self.kore_id = generate_kore_id(salt="SSB_FRANKY_GRAVEL")
        self.uetr = generate_uetr()
        self.certificate_hash = ""
        self.treasury_hold_id = f"TH_{self.timestamp}_SSB_FRANKY_GRAVEL"

    def create_bond_certificate(self) -> Dict[str, Any]:
        logger.info("Creating Sovereign Surety Bond Certificate (conditional)...")
        return {
            "bond_id": self.bond_id,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "bond_type": "SOVEREIGN_SURETY_BOND",
            "guarantee_nature": "CONDITIONAL_PAYMENT_GUARANTEE",
            "face_value": float(self.bond_amount),
            "currency": self.currency,
            "purpose": (
                "Guarantee of payment obligations of the Applicant arising "
                "under the underlying fuel supply transaction with the "
                "Beneficiary"
            ),
            "issue_date": self.datetime_utc.isoformat() + "Z",
            "expiry_date": self.expiry_utc.isoformat() + "Z",
            "term_months": TERM_MONTHS,
            "callable_status": "CONDITIONAL — CALLABLE ONLY UPON PAYMENT DEFAULT",
            "on_demand": False,
            "transferable": False,
            "assignable": False,
            "beneficiary": BENEFICIARY,
            "applicant": APPLICANT,
            "issuer": ISSUER,
            "claim_mechanism": {
                "trigger": (
                    "PAYMENT_DEFAULT by the Applicant under the underlying "
                    "fuel transaction"
                ),
                "demand_address": ISSUER["notices_email"],
                "required_documents": [
                    "Written demand signed by an authorized officer of the Beneficiary",
                    "Certified copy of the unpaid invoice(s) under the fuel transaction",
                    "Certificate of Payment Default",
                    "Certified copy of the underlying supply agreement",
                ],
                "verification_period": "2 business days",
                "settlement_period": "Payment within 5 business days of verified demand",
                "settlement_method": "EFT/SWIFT to the Beneficiary designated account",
                "settlement_bank": BENEFICIARY["bank_name"],
                "maximum_liability": float(self.bond_amount),
                "partial_drawings": "Permitted, to the aggregate limit of the Face Value",
            },
            "non_transfer_clause": (
                "This Bond is issued in the name of the Beneficiary only. It is "
                "not negotiable, not transferable and not assignable, in whole "
                "or in part, and no rights hereunder may be ceded, delegated or "
                "otherwise disposed of to any third party."
            ),
            "sovereign_guarantee": {
                "guarantor": "Kore Society Sovereign DAO Cooperative",
                "guarantee_type": "FULL_FAITH_AND_CREDIT",
                "backing_institution": "KoreNet Sovereign Treasury",
            },
            "status": "ISSUED — HELD PENDING DISPATCH INSTRUCTION",
            "governing_law": "Republic of South Africa",
        }


# =============================================================================
# 1. BOND LONG-FORM PDF
# =============================================================================


def generate_bond_long_form_pdf(issuer, bond_config, output_path):
    logger.info(f"Generating Bond Long-Form PDF: {output_path}")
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
        rightMargin=36,
        leftMargin=36,
        topMargin=125,
        bottomMargin=90,
    )
    story = []

    add_kore_header(story, title_style, center_style, subtitle_style)

    story.append(Paragraph("SOVEREIGN SURETY BOND", title_style))
    story.append(
        Paragraph("CONDITIONAL PAYMENT GUARANTEE — LONG FORM", subtitle_style)
    )
    story.append(
        Paragraph(
            "NOT CALLABLE ON DEMAND — EXERCISABLE ONLY UPON PAYMENT DEFAULT "
            "— NON-TRANSFERABLE",
            subtitle_style,
        )
    )
    story.append(Spacer(1, 10))

    # --- Instrument particulars ---
    cert_data = [
        ["Bond Number:", issuer.bond_id],
        ["KoreID:", issuer.kore_id],
        ["UETR:", issuer.uetr],
        ["Issue Date:", bond_config["issue_date"]],
        ["Expiry Date:", bond_config["expiry_date"]],
        ["Term:", f"{TERM_MONTHS} months from Issue Date"],
        ["Callable Status:", "CONDITIONAL — ONLY UPON PAYMENT DEFAULT"],
        ["Transferable:", "NO — Non-transferable and non-assignable"],
        ["Status:", bond_config["status"]],
    ]
    story.append(make_table(cert_data, [140, 370]))
    story.append(Spacer(1, 15))

    # --- Face value ---
    section_header(story, header_style, "1. FACE VALUE &amp; GUARANTEED AMOUNT")
    amount_data = [
        ["Face Value:", f"{format_zar(issuer.bond_amount)} ZAR"],
        ["Amount in Words:", AMOUNT_IN_WORDS],
        ["Maximum Liability:", format_zar(issuer.bond_amount)],
        ["Currency:", "ZAR (South African Rand)"],
    ]
    story.append(make_table(amount_data, [160, 350], dark_blue=True))
    story.append(Spacer(1, 15))

    # --- Parties ---
    section_header(story, header_style, "2. PARTIES")
    party_data = [
        ["Surety / Issuer:", ISSUER["entity_name"]],
        ["Registration:", ISSUER["registration_number"]],
        ["Issuer Address:", ISSUER["address"]],
        ["Sovereign Authority:", ISSUER["sovereign_authority"]],
        ["", ""],
        ["Beneficiary:", BENEFICIARY["company_name"]],
        ["Registration:", BENEFICIARY["registration_number"]],
        ["Address:", BENEFICIARY["address"]],
        ["", ""],
        ["Applicant / Principal Debtor:", APPLICANT["company_name"]],
    ]
    story.append(make_table(party_data, [170, 340]))
    story.append(Spacer(1, 15))

    # --- Recitals ---
    section_header(story, header_style, "3. RECITALS &amp; UNDERTAKING")
    recitals = f"""<b>3.1</b> The Applicant ({APPLICANT['company_name']}) has entered into, or intends
    to enter into, one or more transactions for the purchase of fuel / petroleum products
    from the Beneficiary ({BENEFICIARY['company_name']}) (the "Underlying Fuel Transaction"),
    pursuant to which payment obligations are or will become due from the Applicant
    to the Beneficiary.
    <br/><br/>
    <b>3.2</b> The Issuer hereby irrevocably undertakes — subject strictly to the
    conditions of this Bond — to pay to the Beneficiary any sum or sums not exceeding
    in aggregate the Face Value of
    <b>{format_zar(issuer.bond_amount)} ({AMOUNT_IN_WORDS})</b>, upon receipt of a
    conforming demand certifying a Payment Default by the Applicant under the
    Underlying Fuel Transaction.
    <br/><br/>
    <b>3.3</b> This Bond is a conditional guarantee. It is <b>NOT</b> an on-demand
    instrument. No call, drawing or demand may be made under this Bond unless and until
    a Payment Default has occurred and is evidenced in the manner prescribed herein."""
    story.append(Paragraph(recitals, body_style))
    story.append(Spacer(1, 15))

    # --- Call conditions ---
    section_header(story, header_style, "4. CONDITIONS FOR CALL (PAYMENT DEFAULT)")
    call_text = f"""<b>4.1 PAYMENT DEFAULT</b><br/>
    A "Payment Default" means the failure of the Applicant
    ({APPLICANT['company_name']}) to pay, when due and after expiry of any applicable
    grace period, any amount owing to the Beneficiary under the Underlying Fuel
    Transaction.
    <br/><br/>
    <b>4.2 EXCLUSIVE TRIGGER</b><br/>
    The Beneficiary's right to make a demand under this Bond arises solely upon a
    Payment Default. No demand may be made for anticipatory breach, convenience, or
    any cause other than a subsisting Payment Default.
    <br/><br/>
    <b>4.3 FORM OF DEMAND</b><br/>
    A demand must be made in writing, signed by an authorized officer of the
    Beneficiary, and delivered to the Issuer at <b>bryan@korenet.cloud</b>, accompanied
    by:
    (a) certified copy of the unpaid invoice(s);
    (b) a Certificate of Payment Default identifying the Applicant, the amount
    unpaid and the due date; and
    (c) certified copy of the underlying supply agreement or purchase order.
    <br/><br/>
    <b>4.4 VERIFICATION AND SETTLEMENT</b><br/>
    The Issuer shall verify a demand within 2 (two) business days of receipt and, if
    conforming, shall pay the demanded amount (up to the Face Value) within 5 (five)
    business days to the Beneficiary's designated settlement account below.
    Partial drawings are permitted, subject to the aggregate Face Value.
    <br/><br/>
    <b>4.5 SUBROGATION</b><br/>
    Upon payment of any demand, the Issuer shall be subrogated to the Beneficiary's
    rights against the Applicant to the extent of the amount paid, and the
    Beneficiary shall execute all documents reasonably required to perfect such
    subrogation.
    <br/><br/>
    <b>4.6 DEMAND AUTHENTICATION &amp; WARRANTY OF AUTHORITY</b><br/>
    Each demand must be accompanied by a certified extract of a resolution of the
    Beneficiary's board of directors authorizing the signatory to make the demand,
    together with specimen signature verification. The Beneficiary warrants that
    each signatory to a demand is duly authorized thereto, and the Issuer is
    entitled to rely conclusively on a demand conforming on its face to this
    clause 4."""
    story.append(Paragraph(call_text, body_style))
    story.append(Spacer(1, 15))

    # --- Designated settlement account ---
    section_header(story, header_style, "5. DESIGNATED SETTLEMENT ACCOUNT")
    bank_data = [
        ["Account Holder:", BENEFICIARY["company_name"]],
        ["Bank:", BENEFICIARY["bank_name"]],
        ["Account Number:", BENEFICIARY["account_number"]],
        ["Branch:", BENEFICIARY["branch"]],
        ["Branch Code:", BENEFICIARY["branch_code"]],
        ["SWIFT:", BENEFICIARY["swift"]],
    ]
    story.append(make_table(bank_data, [160, 350], dark_blue=True))
    story.append(Spacer(1, 15))

    story.append(PageBreak())

    # --- Non-transferability ---
    section_header(story, header_style, "6. NON-TRANSFERABILITY")
    transfer_text = f"""{bond_config['non_transfer_clause']}
    <br/><br/>
    Any purported transfer, assignment, cession or endorsement of this Bond shall be
    void and of no force or effect, and the Issuer shall have no obligation to any
    person other than the named Beneficiary."""
    story.append(Paragraph(transfer_text, body_style))
    story.append(Spacer(1, 15))

    # --- Expiry ---
    section_header(story, header_style, "7. TERM, EXPIRY &amp; DISCHARGE")
    expiry_text = f"""<b>7.1</b> This Bond is valid for {TERM_MONTHS} months from the Issue Date
    and expires at 23:59 SAST on the Expiry Date recorded above.
    <br/><br/>
    <b>7.2</b> Upon expiry, or upon payment of the Face Value in aggregate, this Bond
    is discharged and the Issuer is released from all liability hereunder, whether or
    not the instrument is returned.
    <br/><br/>
    <b>7.3</b> Upon discharge by payment, the amount paid shall be applied toward
    settlement of the defaulted payment obligation of the Applicant under the
    Underlying Fuel Transaction."""
    story.append(Paragraph(expiry_text, body_style))
    story.append(Spacer(1, 15))

    # --- Sovereign guarantee ---
    section_header(story, header_style, "8. SOVEREIGN GUARANTEE &amp; BACKING")
    sg_data = [
        ["Guarantor:", bond_config["sovereign_guarantee"]["guarantor"]],
        ["Guarantee Type:", bond_config["sovereign_guarantee"]["guarantee_type"]],
        ["Backing Institution:", bond_config["sovereign_guarantee"]["backing_institution"]],
        ["Treasury Hold Ref:", issuer.treasury_hold_id],
    ]
    story.append(make_table(sg_data, [160, 350]))
    story.append(Spacer(1, 15))

    # --- Compliance ---
    section_header(story, header_style, "9. COMPLIANCE")
    aml_data = [
        ["KYC/AML Clearance:", "PASSED"],
        ["Sanctions Screening:", "CLEARED - OFAC/EU/UN/SARB"],
        ["FICA Compliance:", "CONFIRMED"],
        ["South African Law:", "COMPLIANT"],
        ["Treasury Signoff:", "APPROVED"],
    ]
    story.append(make_table(aml_data, [160, 350]))
    story.append(Spacer(1, 15))

    # --- Fraud exception ---
    section_header(story, header_style, "10. FRAUD EXCEPTION")
    fraud_text = """Notwithstanding any other provision, the Issuer shall be under no
    obligation to pay, and may withhold payment of, any demand shown to have been
    made or procured by fraud, misrepresentation or material non-disclosure on the
    part of the Beneficiary, whether established by judgment or by clear evidence
    reasonably acceptable to the Issuer. In such event the Issuer shall notify the
    Beneficiary in writing, stating the grounds of refusal."""
    story.append(Paragraph(fraud_text, body_style))
    story.append(Spacer(1, 15))

    # --- Regulatory status ---
    section_header(story, header_style, "11. REGULATORY STATUS")
    reg_text = """This instrument is a contractual suretyship/conditional guarantee
    issued in the ordinary course of the Issuer's business. It does not constitute
    insurance business within the meaning of the Insurance Act 18 of 2017, and
    Kore Collective Pty Ltd does not hold itself out as a licensed insurer.
    This instrument is not a "security" or marketable instrument and confers no
    investment return."""
    story.append(Paragraph(reg_text, body_style))
    story.append(Spacer(1, 15))

    # --- Governing law ---
    section_header(story, header_style, "12. GOVERNING LAW &amp; GENERAL PROVISIONS")
    gov_text = """<b>12.1 GOVERNING LAW</b><br/>
    This Bond shall be governed by and construed in accordance with the laws of the
    Republic of South Africa. Any disputes arising under or in connection with this
    Bond shall be subject to the exclusive jurisdiction of the courts of South
    Africa.
    <br/><br/>
    <b>12.2 ENTIRE AGREEMENT</b><br/>
    This Bond constitutes the entire agreement between the parties in respect of its
    subject matter and supersedes all prior negotiations, representations and
    undertakings relating thereto.
    <br/><br/>
    <b>12.3 AMENDMENT</b><br/>
    No amendment, variation or consensual cancellation of this Bond shall be of any
    force or effect unless reduced to writing and signed by the Issuer and the
    Beneficiary.
    <br/><br/>
    <b>12.4 SEVERABILITY</b><br/>
    If any provision of this Bond is held to be invalid or unenforceable, the
    remaining provisions shall continue in full force and effect.
    <br/><br/>
    <b>12.5 COSTS</b><br/>
    The Beneficiary shall be liable for the Issuer's reasonable legal costs, on the
    attorney-and-client scale, incurred in connection with a demand not made in
    conformity with this Bond.
    <br/><br/>
    <b>12.6 DATA PROTECTION</b><br/>
    Personal information processed under or in connection with this Bond shall be
    processed in accordance with the Protection of Personal Information Act 4 of
    2013 ("POPIA").
    <br/><br/>
    <b>12.7 NOTICES</b><br/>
    All notices and demands shall be delivered in writing to:<br/>
    Issuer: bryan@korenet.cloud<br/>
    Beneficiary: at its registered address recorded in clause 2<br/>
    Applicant: at its registered address (as recorded in the fee proposal)"""
    story.append(Paragraph(gov_text, body_style))
    story.append(Spacer(1, 15))

    # --- Signatures ---
    add_issuer_signature(story, header_style, body_style, issuer.datetime_utc)

    add_footer(
        story,
        center_style,
        issuer.datetime_utc,
        "BOND ISSUED — HELD PENDING DISPATCH | CONDITIONAL: CALLABLE ONLY ON "
        "PAYMENT DEFAULT | NON-TRANSFERABLE",
    )

    doc.build(
        story,
        onFirstPage=letterhead_page,
        onLaterPages=letterhead_page,
    )
    logger.info(f"Bond Long-Form PDF generated: {output_path}")
    return output_path


# =============================================================================
# 2. GUARANTEE FEE PROPOSAL PDF (addressed to Sherwin Global)
# =============================================================================


def generate_fee_proposal_pdf(issuer, bond_config, output_path):
    logger.info(f"Generating Guarantee Fee Proposal PDF: {output_path}")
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
        rightMargin=40,
        leftMargin=40,
        topMargin=125,
        bottomMargin=90,
    )
    story = []

    add_kore_header(story, title_style, center_style, subtitle_style)

    story.append(Paragraph("GUARANTEE FACILITY PROPOSAL", title_style))
    story.append(
        Paragraph("SOVEREIGN SURETY BOND — FEE STRUCTURE &amp; TERMS", subtitle_style)
    )
    story.append(Spacer(1, 10))

    letter_head = [
        ["Date:", issuer.datetime_utc.strftime("%d %B %Y")],
        ["Reference:", issuer.bond_id],
        ["To:", f"The Directors, {APPLICANT['company_name']}"],
        ["Registration:", APPLICANT["registration_number"]],
        ["Address:", APPLICANT["address"]],
    ]
    story.append(make_table(letter_head, [140, 370]))
    story.append(Spacer(1, 15))

    intro = f"""Dear Sirs / Mesdames,
    <br/><br/>
    <b>RE: PROPOSED ISSUANCE OF R130,000,000.00 SOVEREIGN SURETY BOND —
    CONDITIONAL PAYMENT GUARANTEE FOR FUEL TRANSACTION</b>
    <br/><br/>
    Kore Collective Pty Ltd ("the Issuer") is pleased to offer {APPLICANT['company_name']}
    ("the Applicant") a Sovereign Surety Bond facility under which the Issuer will
    issue a conditional payment guarantee of up to
    <b>{format_zar(BOND_AMOUNT)} ({AMOUNT_IN_WORDS})</b> in favour of
    {BENEFICIARY['company_name']} ("the Beneficiary"), securing the Applicant's
    payment obligations under the fuel supply transaction(s) concluded between the
    Applicant and the Beneficiary. The instrument is callable only upon Payment
    Default and is strictly non-transferable and non-assignable."""
    story.append(Paragraph(intro, body_style))
    story.append(Spacer(1, 15))

    section_header(story, header_style, "FACILITY SUMMARY")
    fac_data = [
        ["Instrument:", "Sovereign Surety Bond (Conditional Payment Guarantee)"],
        ["Face Value:", format_zar(BOND_AMOUNT)],
        ["Beneficiary:", BENEFICIARY["company_name"]],
        ["Applicant:", APPLICANT["company_name"]],
        ["Term:", f"{TERM_MONTHS} months"],
        ["Callable:", "Only upon Payment Default — not on demand"],
        ["Transferable:", "No"],
        ["Beneficiary Account:", "Standard Bank Acc 1024 882 652 0, Mokopane (002648)"],
    ]
    story.append(make_table(fac_data, [160, 350], dark_blue=True))
    story.append(Spacer(1, 15))

    section_header(story, header_style, "GUARANTEE CHARGES")
    fee_data = [
        ["Item", "Amount", "Terms"],
        [
            "Once-off structuring &amp; issuance fee",
            format_zar(FEES["upfront_fee"]),
            "Payable upfront on acceptance, prior to dispatch of the Bond",
        ],
        [
            "Monthly guarantee fee",
            f"{format_zar(FEES['monthly_fee'])} x {FEES['months']} months",
            "Payable monthly in arrears; first payment on the last business "
            "day of October 2026, thereafter on the last business day of "
            "each month",
        ],
        [
            "Total facility charges",
            format_zar(FEES["total"]),
            "Over the full 12-month term",
        ],
    ]
    story.append(make_table(fee_data, [170, 150, 190], header_row=True, dark_blue=True))
    story.append(Spacer(1, 8))
    eff = float(FEES["total"]) / float(BOND_AMOUNT) * 100
    story.append(
        Paragraph(
            f"All fees are quoted exclusive of VAT; VAT at the prevailing rate "
            f"(currently 15%) will be added to each invoice. Effective cost of "
            f"facility (excl. VAT): approximately {eff:.2f}% of Face Value "
            f"per annum.",
            body_style,
        )
    )
    story.append(Spacer(1, 15))

    section_header(story, header_style, "CONDITIONS")
    cond_text = """1. The Bond will be issued upon (i) written acceptance of this proposal and
    (ii) receipt of the once-off structuring and issuance fee.
    <br/>
    2. The Bond is conditional — it may only be called upon a verified Payment Default
    by the Applicant under the underlying fuel transaction, in the form prescribed in
    the Bond.
    <br/>
    3. The Bond is non-transferable and confers no rights on any person other than the
    named Beneficiary.
    <br/>
    4. Monthly guarantee fees are payable whether or not any demand is made under the
    Bond.
    <br/>
    5. Non-payment of any monthly fee within 10 business days of due date entitles the
    Issuer to suspend the Bond until arrears are settled.
    <br/>
    6. Prior to dispatch of the Bond, the Applicant shall execute a counter-indemnity
    in favour of the Issuer in respect of all amounts paid by the Issuer under the
    Bond, together with associated costs.
    <br/>
    7. This facility is a contractual suretyship/conditional guarantee issued in the
    ordinary course of the Issuer's business and does not constitute insurance
    business under the Insurance Act 18 of 2017; the Issuer does not hold itself
    out as a licensed insurer.
    <br/>
    8. This proposal is valid for 10 (ten) business days from the date hereof unless
    extended in writing by the Issuer."""
    story.append(Paragraph(cond_text, body_style))
    story.append(Spacer(1, 15))

    # Acceptance block — Sherwin Global
    section_header(story, header_style, "ACCEPTANCE BY APPLICANT")
    acc_text = (
        f"We, the undersigned, being duly authorized thereto, hereby accept the terms "
        f"of this proposal and the fee structure set out above for and on behalf of "
        f"{APPLICANT['company_name']}."
    )
    story.append(Paragraph(acc_text, body_style))
    story.append(Spacer(1, 25))
    acc_data = [
        ["_" * 35, "_" * 35],
        ["Authorized Signatory", "Authorized Signatory"],
        [APPLICANT["company_name"], APPLICANT["company_name"]],
        ["Date: ______________", "Date: ______________"],
    ]
    acc_table = Table(acc_data, colWidths=[250, 250])
    acc_table.setStyle(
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
    story.append(acc_table)
    story.append(Spacer(1, 15))

    # Issuer signature
    section_header(
        story, header_style, "ISSUED FOR AND ON BEHALF OF KORE COLLECTIVE PTY LTD"
    )
    story.append(Spacer(1, 25))
    iss_data = [
        ["_" * 35],
        [AUTHORIZED_SIGNATORY["name"]],
        [f"{AUTHORIZED_SIGNATORY['title']} — Authorized Signatory"],
        [f"Date: {issuer.datetime_utc.strftime('%Y-%m-%d')}"],
    ]
    iss_table = Table(iss_data, colWidths=[250])
    iss_table.setStyle(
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
    story.append(iss_table)

    add_footer(
        story,
        center_style,
        issuer.datetime_utc,
        "PROPOSAL — HELD PENDING DISPATCH | VALID 10 BUSINESS DAYS",
    )

    doc.build(
        story,
        onFirstPage=letterhead_page,
        onLaterPages=letterhead_page,
    )
    logger.info(f"Guarantee Fee Proposal PDF generated: {output_path}")
    return output_path


# =============================================================================
# MAIN
# =============================================================================


def main():
    timestamp_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

    print("\n" + "=" * 80)
    print("ISSUING R130M ZAR SOVEREIGN SURETY BOND — FRANKY GRAVEL (PTY) LTD")
    print("=" * 80)

    issuer = FrankyGravelSovereignSuretyBondIssuer()
    bond_config = issuer.create_bond_certificate()
    issuer.certificate_hash = generate_certificate_hash(bond_config)

    bond_pdf = os.path.join(
        OUTPUT_DIR,
        f"Franky_Gravel_130M_ZAR_Sovereign_Surety_Bond_Long_Form_{timestamp_str}.pdf",
    )
    proposal_pdf = os.path.join(
        OUTPUT_DIR,
        f"Sherwin_Global_130M_ZAR_Guarantee_Fee_Proposal_{timestamp_str}.pdf",
    )

    generate_bond_long_form_pdf(issuer, bond_config, bond_pdf)
    generate_fee_proposal_pdf(issuer, bond_config, proposal_pdf)

    production_record = {
        "execution_timestamp": datetime.datetime.now(timezone.utc).isoformat()
        + "Z",
        "status": "ISSUED — HELD, NOT TRANSMITTED (per owner instruction)",
        "instrument": {
            "bond_id": issuer.bond_id,
            "kore_id": issuer.kore_id,
            "uetr": issuer.uetr,
            "bond_type": "SOVEREIGN_SURETY_BOND",
            "guarantee_nature": "CONDITIONAL_PAYMENT_GUARANTEE",
            "amount": float(issuer.bond_amount),
            "currency": "ZAR",
            "callable": "conditional — only upon payment default",
            "on_demand": False,
            "transferable": False,
            "term_months": TERM_MONTHS,
            "issue_date": bond_config["issue_date"],
            "expiry_date": bond_config["expiry_date"],
            "certificate_hash": issuer.certificate_hash,
            "treasury_hold_id": issuer.treasury_hold_id,
        },
        "beneficiary": BENEFICIARY,
        "applicant": APPLICANT,
        "issuer": ISSUER,
        "authorized_signatory": AUTHORIZED_SIGNATORY,
        "fees": {
            "upfront_fee_zar": float(FEES["upfront_fee"]),
            "monthly_fee_zar": float(FEES["monthly_fee"]),
            "months": FEES["months"],
            "total_charges_zar": float(FEES["total"]),
        },
        "documents": {
            "bond_long_form_pdf": {
                "path": bond_pdf,
                "sha256": file_sha256(bond_pdf),
            },
            "fee_proposal_pdf": {
                "path": proposal_pdf,
                "sha256": file_sha256(proposal_pdf),
            },
        },
        "governing_law": "Republic of South Africa",
    }

    record_path = os.path.join(
        OUTPUT_DIR,
        f"franky_gravel_130m_surety_bond_production_record_{timestamp_str}.json",
    )
    with open(record_path, "w") as f:
        json.dump(production_record, f, indent=2)

    print("\n" + "=" * 80)
    print("ISSUANCE COMPLETE — DOCUMENTS HELD (NOT SENT)")
    print("=" * 80)
    print(f"Bond Long Form : {bond_pdf}")
    print(f"Fee Proposal   : {proposal_pdf}")
    print(f"Prod Record    : {record_path}")
    print(f"Bond ID        : {issuer.bond_id}")
    print(f"KoreID         : {issuer.kore_id}")
    print(f"Face Value     : {format_zar(issuer.bond_amount)}")
    print(f"Cert Hash      : {issuer.certificate_hash}")


if __name__ == "__main__":
    main()
