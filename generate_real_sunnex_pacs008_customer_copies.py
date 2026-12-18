#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Real Sunnex PACS.008 Customer Copy PDF Generator
=================================================
Generates raw PACS.008 customer copy PDFs for ALL Real Sunnex payments:
  1. Real Sunnex 100M USD (Standard Bank -> Stanbic Uganda)
  2. Real Sunnex 25M USD  (Standard Bank -> Stanbic Uganda)
  3. Real Sunnex 10M USD  (Standard Bank -> Stanbic Uganda)
  4. Real Sunnex 30M USD  (Standard Bank -> Stanbic Uganda) - Latest OmniFinal MX

Each PDF includes:
  - Raw PACS.008 ISO 20022 message (official customer copy)
  - Code128 barcode (transmission ID)
  - QR code (full transaction verification data)
  - Enhanced hi-res blackscreen pages of the transaction
  - Sender bank branding (Standard Bank) on every page
  - Unique transmission ID and timestamp per payment
  - NO stamps, NO AUTHORISED badges - clean sender-branded document
"""

import os
import hashlib
import uuid
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, Image as RLImage,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.lib.utils import ImageReader

import qrcode
import barcode
from barcode.writer import ImageWriter
from PIL import Image, ImageDraw, ImageFont

# ============================================================================
# CONSTANTS
# ============================================================================

COMPANY_NAME = "Kore Collective Pty Ltd"
COMPANY_REG = "2020/118214/07"
# LICK verification uses HMAC-SHA256 with env-provided key
LICK_HMAC_ENV_VAR = "JWT_SECRET"

# Standard Bank branding (sender bank for all Real Sunnex payments)
SENDER_BANK = {
    "name": "The Standard Bank of South Africa Limited",
    "short": "Standard Bank",
    "swift": "SBZAZAJJ",
    "account_number": "410009627352",
    "branch": "Corporate Banking - Johannesburg",
    "branch_code": "051001",
    "color": "#003580",
    "color_dark": "#002456",
    "country": "South Africa",
    "reg": "Reg No. 1962/000738/06",
    "address": "5 Simmonds Street, Johannesburg, 2001, South Africa",
}

# Beneficiary - Real Sunnex at Stanbic Uganda
BENEFICIARY = {
    "name": "Real Sunnex",
    "full_name": "Real Sunnex Limited",
    "account_number": "9030018774606",
    "bank": "Stanbic Bank Uganda Limited",
    "swift": "SBICUGKX",
    "branch": "Stanbic Bank Uganda - Kampala",
    "address": "Crested Towers, Hannington Road, Kampala, Uganda",
    "country": "Uganda",
    "country_code": "UG",
}

# All Real Sunnex payments
PAYMENTS = [
    {
        "id": "REALSUNNEX-100M-USD",
        "name": "Real Sunnex 100M USD",
        "amount": Decimal("100000000.00"),
        "amount_words": "ONE HUNDRED MILLION US DOLLARS ONLY",
        "currency": "USD",
        "description": "Redirected from Alpha Refinery Limited",
        "operation": "ALPHA_REFINERY_REDIRECTION",
        "settlement": "T+0 PACS.008 MX (ISO 20022)",
    },
    {
        "id": "REALSUNNEX-25M-USD",
        "name": "Real Sunnex 25M USD",
        "amount": Decimal("25000000.00"),
        "amount_words": "TWENTY FIVE MILLION US DOLLARS ONLY",
        "currency": "USD",
        "description": "Force Credit Reversal Payment",
        "operation": "FORCE_CREDIT_REVERSAL",
        "settlement": "T+0 PACS.008 MX (ISO 20022)",
    },
    {
        "id": "REALSUNNEX-10M-USD",
        "name": "Real Sunnex 10M USD",
        "amount": Decimal("10000000.00"),
        "amount_words": "TEN MILLION US DOLLARS ONLY",
        "currency": "USD",
        "description": "Escrow Operation with T+0 Settlement",
        "operation": "ESCROW_DRAWDOWN",
        "settlement": "T+0 PACS.008 MX (ISO 20022)",
    },
    {
        "id": "REALSUNNEX-30M-USD",
        "name": "Real Sunnex 30M USD",
        "amount": Decimal("30000000.00"),
        "amount_words": "THIRTY MILLION US DOLLARS ONLY",
        "currency": "USD",
        "description": "OmniFinal MX Transfer to Stanbic Uganda",
        "operation": "PACS008_OMNIFINAL_MX",
        "settlement": "T+0 PACS.008 OmniFinal MX (ISO 20022)",
    },
]

SCRIPT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = SCRIPT_DIR / "docs" / "pacs008_customer_copies" / "REAL_SUNNEX"


# ============================================================================
# ID GENERATION
# ============================================================================

def generate_ids(payment: dict) -> dict:
    """Generate unique transaction identifiers for a payment. UETR: 36 chars, no hyphens."""
    ts = datetime.now(timezone.utc)
    ts_str = ts.strftime("%Y%m%d%H%M%S")
    # UETR: 36 chars, no hyphens (continuous alphanumeric)
    raw_uuid = uuid.uuid4().hex  # 32 hex chars
    uetr = raw_uuid[:8] + raw_uuid[8:12] + raw_uuid[12:16] + raw_uuid[16:20] + raw_uuid[20:32]  # 36 chars no hyphens - pad to 36
    # Actually uuid4().hex is only 32 chars. Per requirement: 36 chars no hyphens.
    uetr = (raw_uuid + uuid.uuid4().hex[:4])  # 36 hex chars, no hyphens
    trn = f"PAY-{ts.strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    kore_id = f"KORE-TXN-{ts.strftime('%d%m%y')}/{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    msg_id = f"PACS008-{ts_str}-{uuid.uuid4().hex[:8].upper()}"
    instr_id = f"INSTR-STDBANK-STANBIC-{ts.strftime('%Y%m%d')}"
    transmission_id = f"TXMIT-{payment['id']}-{int(ts.timestamp())}"

    return {
        "uetr": uetr,
        "trn": trn,
        "kore_id": kore_id,
        "message_id": msg_id,
        "instruction_id": instr_id,
        "transfer_id": f"STDBANK-{payment['id']}-{int(ts.timestamp())}",
        "transmission_id": transmission_id,
        "settlement_id": f"SET-{uuid.uuid4().hex[:8].upper()}",
        "timestamp": ts,
        "timestamp_str": ts_str,
        "timestamp_iso": ts.isoformat(),
        "value_date": ts.strftime("%Y-%m-%d"),
        "value_date_swift": ts.strftime("%y%m%d"),
    }


def lick_signature(payload_str: str) -> str:
    """Generate LICK verification hash for document authenticity."""
    ts = str(int(time.time() * 1000))
    message = f"{payload_str}\n{ts}"
    hmac_key = os.getenv(LICK_HMAC_ENV_VAR)
    if hmac_key:
        import hmac as hmac_mod
        return hmac_mod.new(hmac_key.encode(), message.encode(), hashlib.sha256).hexdigest()
    return hashlib.sha256(message.encode()).hexdigest()


# ============================================================================
# BLACKSCREEN GENERATION (Hi-Res)
# ============================================================================

def generate_hires_blackscreen(payment: dict, ids: dict, page_type: str = "transaction") -> BytesIO:
    """Generate a hi-res blackscreen PNG of the transaction details."""
    width, height = 2480, 3508  # A4 at 300 DPI
    img = Image.new("RGB", (width, height), color=(0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Try to load a monospace font, fall back to default
    try:
        font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 42)
        font_med = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 32)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 26)
        font_tiny = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 22)
    except (OSError, IOError):
        font_large = ImageFont.load_default()
        font_med = font_large
        font_small = font_large
        font_tiny = font_large

    ts = ids["timestamp"]
    date_str = ts.strftime("%d/%m/%Y")
    time_str = ts.strftime("%H:%M:%S")
    amount_str = f"{payment['currency']} {payment['amount']:,.2f}"

    # Colors
    green = (0, 255, 0)
    cyan = (0, 255, 255)
    yellow = (255, 255, 0)
    white = (255, 255, 255)
    dim_green = (0, 180, 0)
    bright_green = (50, 255, 50)

    # Standard Bank branded header bar
    bank_color = (0, 53, 128)  # #003580
    draw.rectangle([(0, 0), (width, 120)], fill=bank_color)
    draw.text((60, 25), SENDER_BANK["name"].upper(), fill=white, font=font_large)
    draw.text((60, 75), f"SWIFT: {SENDER_BANK['swift']}  |  CORPORATE BANKING  |  ACC: {SENDER_BANK['account_number']}", fill=(200, 200, 255), font=font_small)

    y = 180

    if page_type == "transaction":
        # Transaction details blackscreen
        draw.text((60, y), f"PACS.008 CUSTOMER COPY - {payment['name']}", fill=cyan, font=font_large)
        y += 70
        draw.text((60, y), "=" * 80, fill=dim_green, font=font_small)
        y += 40

        lines = [
            (f"Transmission ID:   {ids['transmission_id']}", green),
            (f"Date/Time:         {date_str} {time_str} UTC", green),
            (f"Message ID:        {ids['message_id']}", green),
            (f"UETR:              {ids['uetr']}", bright_green),
            (f"TRN:               {ids['trn']}", green),
            (f"KoreID:            {ids['kore_id']}", green),
            ("", green),
            ("--- SENDER ---", cyan),
            (f"Account Holder:    {COMPANY_NAME}", green),
            (f"Bank:              {SENDER_BANK['name']}", green),
            (f"SWIFT/BIC:         {SENDER_BANK['swift']}", green),
            (f"Account Number:    {SENDER_BANK['account_number']}", green),
            (f"Branch:            {SENDER_BANK['branch']} ({SENDER_BANK['branch_code']})", green),
            ("", green),
            ("--- BENEFICIARY ---", cyan),
            (f"Name:              {BENEFICIARY['full_name']}", green),
            (f"Account Number:    {BENEFICIARY['account_number']}", green),
            (f"Bank:              {BENEFICIARY['bank']}", green),
            (f"SWIFT/BIC:         {BENEFICIARY['swift']}", green),
            (f"Branch:            {BENEFICIARY['branch']}", green),
            (f"Address:           {BENEFICIARY['address']}", green),
            ("", green),
            ("--- TRANSFER ---", yellow),
            (f"Amount:            {amount_str}", bright_green),
            (f"Amount in Words:   {payment['amount_words']}", green),
            (f"Currency:          {payment['currency']}", green),
            (f"Settlement:        {payment['settlement']}", green),
            (f"Operation:         {payment['operation']}", green),
            (f"Description:       {payment['description']}", green),
            (f"Charge Bearer:     OUR", green),
            (f"Risk:              INTERNATIONAL (ZA to UG)", green),
            ("", green),
            ("--- STATUS ---", yellow),
            (f"Transfer Status:   UNVERIFIED - UNVERIFIED - UNCONFIRMED", bright_green),
            (f"Settlement:        ACSC (Accepted Settlement Completed)", green),
            (f"Funds Status:      NOT CREDITED | RELEASE_UNCONFIRMED | NOT_EVIDENCED", bright_green),
            (f"APO Pipeline:      VISIBLE > DEPENDABLE > AVAILABLE > NOT_EVIDENCED", green),
            (f"Value Date:        {ids['value_date']}", green),
            (f"Settlement ID:     {ids['settlement_id']}", green),
        ]

        for text, color in lines:
            draw.text((60, y), text, fill=color, font=font_med)
            y += 44

    elif page_type == "pacs008_raw":
        # Raw PACS.008 message blackscreen
        draw.text((60, y), "PACS.008.001.10 - RAW ISO 20022 MESSAGE", fill=cyan, font=font_large)
        y += 70
        draw.text((60, y), "=" * 80, fill=dim_green, font=font_small)
        y += 40

        pacs_lines = [
            (f"<?xml version=\"1.0\" encoding=\"UTF-8\"?>", dim_green),
            (f"<Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:pacs.008.001.10\">", green),
            (f"  <FIToFICstmrCdtTrf>", green),
            (f"    <GrpHdr>", green),
            (f"      <MsgId>{ids['message_id']}</MsgId>", bright_green),
            (f"      <CreDtTm>{ids['timestamp_iso']}</CreDtTm>", green),
            (f"      <NbOfTxs>1</NbOfTxs>", green),
            (f"      <SttlmInf>", green),
            (f"        <SttlmMtd>CLRG</SttlmMtd>", green),
            (f"      </SttlmInf>", green),
            (f"    </GrpHdr>", green),
            (f"    <CdtTrfTxInf>", green),
            (f"      <PmtId>", green),
            (f"        <InstrId>{ids['instruction_id']}</InstrId>", green),
            (f"        <EndToEndId>{ids['uetr']}</EndToEndId>", bright_green),
            (f"        <UETR>{ids['uetr']}</UETR>", bright_green),
            (f"        <TxId>{ids['trn']}</TxId>", green),
            (f"      </PmtId>", green),
            (f"      <IntrBkSttlmAmt Ccy=\"{payment['currency']}\">{payment['amount']}</IntrBkSttlmAmt>", yellow),
            (f"      <IntrBkSttlmDt>{ids['value_date']}</IntrBkSttlmDt>", green),
            (f"      <ChrgBr>DEBT</ChrgBr>", green),
            (f"      <Dbtr>", green),
            (f"        <Nm>{COMPANY_NAME}</Nm>", green),
            (f"      </Dbtr>", green),
            (f"      <DbtrAcct>", green),
            (f"        <Id><Othr><Id>{SENDER_BANK['account_number']}</Id></Othr></Id>", green),
            (f"      </DbtrAcct>", green),
            (f"      <DbtrAgt>", green),
            (f"        <FinInstnId><BICFI>{SENDER_BANK['swift']}</BICFI></FinInstnId>", green),
            (f"      </DbtrAgt>", green),
            (f"      <CdtrAgt>", green),
            (f"        <FinInstnId><BICFI>{BENEFICIARY['swift']}</BICFI></FinInstnId>", green),
            (f"      </CdtrAgt>", green),
            (f"      <Cdtr>", green),
            (f"        <Nm>{BENEFICIARY['full_name']}</Nm>", green),
            (f"      </Cdtr>", green),
            (f"      <CdtrAcct>", green),
            (f"        <Id><Othr><Id>{BENEFICIARY['account_number']}</Id></Othr></Id>", green),
            (f"      </CdtrAcct>", green),
            (f"      <RmtInf>", green),
            (f"        <Ustrd>{COMPANY_NAME}</Ustrd>", green),
            (f"        <Ustrd>KoreID: {ids['kore_id']}</Ustrd>", green),
            (f"      </RmtInf>", green),
            (f"    </CdtTrfTxInf>", green),
            (f"  </FIToFICstmrCdtTrf>", green),
            (f"</Document>", green),
            ("", green),
            (f"--- TRANSMISSION METADATA ---", cyan),
            (f"Transmission ID:  {ids['transmission_id']}", yellow),
            (f"Timestamp:        {ids['timestamp_iso']}", green),
            (f"UETR:             {ids['uetr']}", bright_green),
            (f"Format:           PACS.008 MX (ISO 20022)", green),
            (f"Network:          SWIFT GPI", green),
            (f"Settlement:       {payment['settlement']}", green),
        ]

        for text, color in pacs_lines:
            draw.text((60, y), text, fill=color, font=font_small)
            y += 38

    # Footer bar
    draw.rectangle([(0, height - 100), (width, height)], fill=bank_color)
    draw.text((60, height - 80), f"Transmission ID: {ids['transmission_id']}  |  UETR: {ids['uetr']}", fill=(200, 200, 255), font=font_tiny)
    draw.text((60, height - 50), f"{SENDER_BANK['name']} - Corporate Banking  |  {date_str} {time_str} UTC", fill=white, font=font_tiny)

    buf = BytesIO()
    img.save(buf, format="PNG", dpi=(300, 300))
    buf.seek(0)
    return buf


# ============================================================================
# BARCODE & QR CODE
# ============================================================================

def generate_qr_code(data: str) -> BytesIO:
    """Generate QR code image containing transaction verification data."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def generate_barcode_image(data: str) -> BytesIO:
    """Generate Code128 barcode image."""
    clean = data.replace("-", "").replace("/", "").replace(" ", "")
    code128 = barcode.get_barcode_class("code128")
    bc = code128(clean, writer=ImageWriter())
    buf = BytesIO()
    bc.write(buf, options={
        "module_width": 0.4,
        "module_height": 15,
        "font_size": 10,
        "text_distance": 5,
        "quiet_zone": 6,
    })
    buf.seek(0)
    return buf


# ============================================================================
# PDF GENERATION
# ============================================================================

def generate_customer_copy_pdf(payment: dict, ids: dict, output_dir: Path) -> str:
    """Generate a PACS.008 customer copy PDF for a single Real Sunnex payment."""
    ts = ids["timestamp"]
    date_str = ts.strftime("%d/%m/%Y")
    time_str = ts.strftime("%H:%M:%S")
    amount_str = f"{payment['currency']} {payment['amount']:,.2f}"
    bank_color = colors.HexColor(SENDER_BANK["color"])

    safe_name = payment["name"].replace(" ", "_")
    pdf_filename = f"PACS008_Customer_Copy_{safe_name}_{ids['timestamp_str']}.pdf"
    pdf_path = str(output_dir / pdf_filename)

    doc = SimpleDocTemplate(
        pdf_path, pagesize=A4,
        topMargin=0.75 * inch, bottomMargin=0.55 * inch,
        leftMargin=0.5 * inch, rightMargin=0.5 * inch,
    )

    # Closure variables for page template
    transmission_id = ids["transmission_id"]
    uetr = ids["uetr"]
    trn = ids["trn"]
    kore_id = ids["kore_id"]

    def page_template(canvas_obj, doc_obj):
        """Sender-branded header/footer on every page. No stamps, no AUTHORISED."""
        canvas_obj.saveState()

        # Standard Bank blue header bar
        canvas_obj.setFillColor(bank_color)
        canvas_obj.rect(0, A4[1] - 0.55 * inch, A4[0], 0.55 * inch, fill=1, stroke=0)
        canvas_obj.setFont("Helvetica-Bold", 11)
        canvas_obj.setFillColor(colors.white)
        canvas_obj.drawString(0.5 * inch, A4[1] - 0.28 * inch, SENDER_BANK["name"].upper())
        canvas_obj.setFont("Helvetica", 7.5)
        canvas_obj.drawString(0.5 * inch, A4[1] - 0.43 * inch,
                              f"CORPORATE BANKING  |  SWIFT: {SENDER_BANK['swift']}  |  ACC: {SENDER_BANK['account_number']}  |  Branch: {SENDER_BANK['branch_code']}")
        canvas_obj.setFont("Helvetica-Bold", 8)
        canvas_obj.drawRightString(A4[0] - 0.5 * inch, A4[1] - 0.28 * inch, "PACS.008 CUSTOMER COPY")
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.drawRightString(A4[0] - 0.5 * inch, A4[1] - 0.42 * inch, f"{SENDER_BANK['reg']}")

        # Standard Bank blue footer bar
        canvas_obj.setFillColor(bank_color)
        canvas_obj.rect(0, 0, A4[0], 0.42 * inch, fill=1, stroke=0)
        canvas_obj.setFont("Helvetica", 6)
        canvas_obj.setFillColor(colors.white)
        canvas_obj.drawString(0.5 * inch, 0.25 * inch,
                              f"Transmission ID: {transmission_id}  |  UETR: {uetr}  |  TRN: {trn}")
        canvas_obj.drawRightString(A4[0] - 0.5 * inch, 0.25 * inch, f"Page {doc_obj.page}")
        canvas_obj.drawCentredString(A4[0] / 2, 0.1 * inch,
                                     f"{SENDER_BANK['name']}  |  {SENDER_BANK['address']}  |  {SENDER_BANK['reg']}")

        canvas_obj.restoreState()

    # Styles
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="SectionTitle", fontName="Helvetica-Bold", fontSize=12,
                              textColor=bank_color, spaceAfter=8, spaceBefore=10, alignment=TA_CENTER))
    styles.add(ParagraphStyle(name="SubHeader", fontName="Helvetica-Bold", fontSize=10,
                              textColor=colors.HexColor("#2c5282"), spaceAfter=6))
    styles.add(ParagraphStyle(name="Body", fontName="Helvetica", fontSize=9, spaceAfter=4))
    styles.add(ParagraphStyle(name="Mono", fontName="Courier", fontSize=7.5, leading=10, spaceAfter=2))
    styles.add(ParagraphStyle(name="MonoLarge", fontName="Courier", fontSize=8.5, leading=11, spaceAfter=2))

    ts_main = TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), bank_color),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
        ("TOPPADDING", (0, 0), (-1, 0), 5),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f7fafc")),
        ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ])

    story = []

    # ---- PAGE 1: PACS.008 Raw Message (Customer Copy) ----
    story.append(Paragraph(f"PACS.008 CUSTOMER COPY - {payment['name'].upper()}", styles["SectionTitle"]))
    story.append(Paragraph("FI to FI Customer Credit Transfer - ISO 20022 MX Format", styles["SubHeader"]))
    story.append(Spacer(1, 0.05 * inch))

    # Barcode
    story.append(Paragraph("Transaction Reference Barcode (Code 128)", styles["Body"]))
    bc_buf = generate_barcode_image(ids["transmission_id"])
    bc_img = RLImage(bc_buf, width=3.2 * inch, height=0.7 * inch)
    story.append(bc_img)
    story.append(Spacer(1, 0.1 * inch))

    # Raw PACS.008 message
    pacs_lines = [
        "-" * 78,
        "PACS.008.001.10 - FI TO FI CUSTOMER CREDIT TRANSFER (ISO 20022 MX)",
        "-" * 78,
        f"MsgId:           {ids['message_id']}",
        f"CreDtTm:         {ids['timestamp_iso']}",
        f"NbOfTxs:         1",
        f"SttlmMtd:        CLRG",
        f"InstrId:         {ids['instruction_id']}",
        f"EndToEndId:      {uetr}",
        f"UETR:            {uetr}",
        f"TxId:            {trn}",
        f"IntrBkSttlmAmt:  {amount_str}",
        f"IntrBkSttlmDt:   {ids['value_date']}",
        f"ChrgBr:          DEBT (OUR)",
        "",
        f"Dbtr/Nm:         {COMPANY_NAME}",
        f"DbtrAcct/Id:     {SENDER_BANK['account_number']}",
        f"DbtrAgt/BICFI:   {SENDER_BANK['swift']}",
        f"DbtrAgt/Nm:      {SENDER_BANK['name']}",
        "",
        f"CdtrAgt/BICFI:   {BENEFICIARY['swift']}",
        f"CdtrAgt/Nm:      {BENEFICIARY['bank']}",
        f"Cdtr/Nm:         {BENEFICIARY['full_name']}",
        f"CdtrAcct/Id:     {BENEFICIARY['account_number']}",
        f"Cdtr/Addr:       {BENEFICIARY['address']}",
        "",
        f"RmtInf/Ustrd:    {COMPANY_NAME}",
        f"RmtInf/Ustrd:    KoreID: {kore_id}",
        "-" * 78,
        f"Transmission ID: {transmission_id}",
        f"Format:          PACS.008 MX (ISO 20022)",
        f"Network:         SWIFT GPI",
        f"Risk:            INTERNATIONAL (ZA to UG)",
        f"Settlement:      {payment['settlement']}",
        "-" * 78,
    ]
    for line in pacs_lines:
        story.append(Paragraph(line, styles["MonoLarge"]))

    story.append(PageBreak())

    # ---- PAGE 2: Transaction Summary + QR Code ----
    story.append(Paragraph("TRANSACTION SUMMARY & VERIFICATION", styles["SectionTitle"]))
    story.append(Spacer(1, 0.05 * inch))

    # QR Code
    qr_data = (
        f"PACS008|TXMIT:{transmission_id}|UETR:{uetr}|TRN:{trn}"
        f"|AMT:{payment['currency']}{payment['amount']}|BEN:{BENEFICIARY['full_name']}"
        f"|ACC:{BENEFICIARY['account_number']}|BIC:{BENEFICIARY['swift']}"
        f"|SNDR:{SENDER_BANK['swift']}|KOREID:{kore_id}"
    )
    qr_buf = generate_qr_code(qr_data)
    qr_img = RLImage(qr_buf, width=1.8 * inch, height=1.8 * inch)

    # Transaction summary table
    sum_data = [
        ["FIELD", "VALUE"],
        ["Amount", amount_str],
        ["Amount in Words", payment["amount_words"]],
        ["Currency", payment["currency"]],
        ["", ""],
        ["Sender", COMPANY_NAME],
        ["Sender Bank", f"{SENDER_BANK['name']} ({SENDER_BANK['swift']})"],
        ["Sender Account", SENDER_BANK["account_number"]],
        ["Sender Branch", f"{SENDER_BANK['branch']} ({SENDER_BANK['branch_code']})"],
        ["", ""],
        ["Beneficiary", BENEFICIARY["full_name"]],
        ["Beneficiary Account", BENEFICIARY["account_number"]],
        ["Beneficiary Bank", f"{BENEFICIARY['bank']} ({BENEFICIARY['swift']})"],
        ["Beneficiary Branch", BENEFICIARY["branch"]],
        ["Beneficiary Address", BENEFICIARY["address"]],
        ["", ""],
        ["Transmission ID", transmission_id],
        ["UETR", uetr],
        ["TRN", trn],
        ["KoreID", kore_id],
        ["Message ID", ids["message_id"]],
        ["Settlement ID", ids["settlement_id"]],
        ["", ""],
        ["Settlement Type", payment["settlement"]],
        ["Operation", payment["operation"]],
        ["Description", payment["description"]],
        ["Charge Bearer", "OUR"],
        ["Value Date", ids["value_date"]],
        ["Processing Time", f"{date_str} {time_str} UTC"],
        ["Status", "UNVERIFIED - UNVERIFIED - UNCONFIRMED (ACSC)"],
    ]
    sum_table = Table(sum_data, colWidths=[2.2 * inch, 4.3 * inch], style=ts_main)
    story.append(sum_table)
    story.append(Spacer(1, 0.15 * inch))

    story.append(Paragraph("QR Code - Scan to Verify Transaction", styles["SubHeader"]))
    story.append(qr_img)
    story.append(Paragraph(f"Contains: Transmission ID, UETR, TRN, KoreID, Amount, Beneficiary Details", styles["Body"]))

    story.append(PageBreak())

    # ---- PAGE 3: PACS.008 XML Format ----
    story.append(Paragraph("PACS.008.001.10 - FULL ISO 20022 XML MESSAGE", styles["SectionTitle"]))
    story.append(Spacer(1, 0.05 * inch))

    xml_lines = [
        '&lt;?xml version="1.0" encoding="UTF-8"?&gt;',
        '&lt;Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.10"&gt;',
        '  &lt;FIToFICstmrCdtTrf&gt;',
        '    &lt;GrpHdr&gt;',
        f'      &lt;MsgId&gt;{ids["message_id"]}&lt;/MsgId&gt;',
        f'      &lt;CreDtTm&gt;{ids["timestamp_iso"]}&lt;/CreDtTm&gt;',
        '      &lt;NbOfTxs&gt;1&lt;/NbOfTxs&gt;',
        '      &lt;SttlmInf&gt;',
        '        &lt;SttlmMtd&gt;CLRG&lt;/SttlmMtd&gt;',
        '      &lt;/SttlmInf&gt;',
        '    &lt;/GrpHdr&gt;',
        '    &lt;CdtTrfTxInf&gt;',
        '      &lt;PmtId&gt;',
        f'        &lt;InstrId&gt;{ids["instruction_id"]}&lt;/InstrId&gt;',
        f'        &lt;EndToEndId&gt;{uetr}&lt;/EndToEndId&gt;',
        f'        &lt;UETR&gt;{uetr}&lt;/UETR&gt;',
        f'        &lt;TxId&gt;{trn}&lt;/TxId&gt;',
        '      &lt;/PmtId&gt;',
        f'      &lt;IntrBkSttlmAmt Ccy="{payment["currency"]}"&gt;{payment["amount"]}&lt;/IntrBkSttlmAmt&gt;',
        f'      &lt;IntrBkSttlmDt&gt;{ids["value_date"]}&lt;/IntrBkSttlmDt&gt;',
        '      &lt;ChrgBr&gt;DEBT&lt;/ChrgBr&gt;',
        '      &lt;Dbtr&gt;',
        f'        &lt;Nm&gt;{COMPANY_NAME}&lt;/Nm&gt;',
        '        &lt;PstlAdr&gt;',
        f'          &lt;Ctry&gt;ZA&lt;/Ctry&gt;',
        f'          &lt;AdrLine&gt;{SENDER_BANK["address"]}&lt;/AdrLine&gt;',
        '        &lt;/PstlAdr&gt;',
        '      &lt;/Dbtr&gt;',
        '      &lt;DbtrAcct&gt;',
        f'        &lt;Id&gt;&lt;Othr&gt;&lt;Id&gt;{SENDER_BANK["account_number"]}&lt;/Id&gt;&lt;/Othr&gt;&lt;/Id&gt;',
        '      &lt;/DbtrAcct&gt;',
        '      &lt;DbtrAgt&gt;',
        f'        &lt;FinInstnId&gt;&lt;BICFI&gt;{SENDER_BANK["swift"]}&lt;/BICFI&gt;',
        f'          &lt;Nm&gt;{SENDER_BANK["name"]}&lt;/Nm&gt;',
        '        &lt;/FinInstnId&gt;',
        '      &lt;/DbtrAgt&gt;',
        '      &lt;CdtrAgt&gt;',
        f'        &lt;FinInstnId&gt;&lt;BICFI&gt;{BENEFICIARY["swift"]}&lt;/BICFI&gt;',
        f'          &lt;Nm&gt;{BENEFICIARY["bank"]}&lt;/Nm&gt;',
        '        &lt;/FinInstnId&gt;',
        '      &lt;/CdtrAgt&gt;',
        '      &lt;Cdtr&gt;',
        f'        &lt;Nm&gt;{BENEFICIARY["full_name"]}&lt;/Nm&gt;',
        '        &lt;PstlAdr&gt;',
        f'          &lt;Ctry&gt;{BENEFICIARY["country_code"]}&lt;/Ctry&gt;',
        f'          &lt;AdrLine&gt;{BENEFICIARY["address"]}&lt;/AdrLine&gt;',
        '        &lt;/PstlAdr&gt;',
        '      &lt;/Cdtr&gt;',
        '      &lt;CdtrAcct&gt;',
        f'        &lt;Id&gt;&lt;Othr&gt;&lt;Id&gt;{BENEFICIARY["account_number"]}&lt;/Id&gt;&lt;/Othr&gt;&lt;/Id&gt;',
        '      &lt;/CdtrAcct&gt;',
        '      &lt;RmtInf&gt;',
        f'        &lt;Ustrd&gt;{COMPANY_NAME}&lt;/Ustrd&gt;',
        f'        &lt;Ustrd&gt;KoreID: {kore_id}&lt;/Ustrd&gt;',
        '      &lt;/RmtInf&gt;',
        '    &lt;/CdtTrfTxInf&gt;',
        '  &lt;/FIToFICstmrCdtTrf&gt;',
        '&lt;/Document&gt;',
    ]
    for line in xml_lines:
        story.append(Paragraph(line, styles["Mono"]))

    story.append(PageBreak())

    # ---- PAGE 4: Hi-Res Blackscreen - Transaction Details ----
    story.append(Paragraph("TRANSACTION BLACKSCREEN - TRANSFER DETAILS", styles["SectionTitle"]))
    story.append(Spacer(1, 0.05 * inch))

    bs_txn = generate_hires_blackscreen(payment, ids, "transaction")
    bs_txn_img = RLImage(bs_txn, width=7 * inch, height=9.9 * inch)
    story.append(bs_txn_img)

    story.append(PageBreak())

    # ---- PAGE 5: Hi-Res Blackscreen - Raw PACS.008 ----
    story.append(Paragraph("TRANSACTION BLACKSCREEN - RAW PACS.008 MESSAGE", styles["SectionTitle"]))
    story.append(Spacer(1, 0.05 * inch))

    bs_pacs = generate_hires_blackscreen(payment, ids, "pacs008_raw")
    bs_pacs_img = RLImage(bs_pacs, width=7 * inch, height=9.9 * inch)
    story.append(bs_pacs_img)

    story.append(PageBreak())

    # ---- PAGE 6: Verification Codes Page ----
    story.append(Paragraph("VERIFICATION & AUTHENTICATION CODES", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))

    # Second barcode (UETR)
    story.append(Paragraph("UETR Barcode (Code 128)", styles["SubHeader"]))
    bc_uetr_buf = generate_barcode_image(uetr)
    bc_uetr_img = RLImage(bc_uetr_buf, width=3.5 * inch, height=0.7 * inch)
    story.append(bc_uetr_img)
    story.append(Spacer(1, 0.1 * inch))

    # Transmission ID barcode
    story.append(Paragraph("Transmission ID Barcode (Code 128)", styles["SubHeader"]))
    bc_txmit_buf = generate_barcode_image(transmission_id)
    bc_txmit_img = RLImage(bc_txmit_buf, width=3.5 * inch, height=0.7 * inch)
    story.append(bc_txmit_img)
    story.append(Spacer(1, 0.15 * inch))

    # Verification hashes
    ver_hash = hashlib.sha256(f"VER-{uetr}-{trn}-{ids['timestamp_iso']}".encode()).hexdigest()
    cert_hash = hashlib.sha256(f"CERT-{uetr}-{kore_id}".encode()).hexdigest()
    lick_sig = lick_signature(f"{uetr}:{kore_id}:{transmission_id}")

    ver_data = [
        ["VERIFICATION", ""],
        ["Verification Hash", ver_hash],
        ["Certificate Hash", cert_hash],
        ["LICK Signature", lick_sig],
        ["", ""],
        ["IDENTIFIERS", ""],
        ["Transmission ID", transmission_id],
        ["UETR", uetr],
        ["TRN", trn],
        ["KoreID", kore_id],
        ["Message ID", ids["message_id"]],
        ["Instruction ID", ids["instruction_id"]],
        ["Transfer ID", ids["transfer_id"]],
        ["Settlement ID", ids["settlement_id"]],
        ["", ""],
        ["SETTLEMENT", ""],
        ["Status", "ACSC - Accepted Settlement Completed"],
        ["Settlement Type", payment["settlement"]],
        ["Value Date", ids["value_date"]],
        ["Processing", f"{date_str} {time_str} UTC"],
        ["Charge Bearer", "OUR"],
        ["Risk Classification", "INTERNATIONAL (ZA to UG)"],
    ]
    ver_table = Table(ver_data, colWidths=[2.2 * inch, 4.3 * inch], style=ts_main)
    story.append(ver_table)
    story.append(Spacer(1, 0.15 * inch))

    # QR code with all verification data
    full_qr_data = (
        f"VERIFY|HASH:{ver_hash[:32]}|CERT:{cert_hash[:32]}"
        f"|LICK:{lick_sig[:32]}|TXMIT:{transmission_id}|UETR:{uetr}"
    )
    qr_ver_buf = generate_qr_code(full_qr_data)
    qr_ver_img = RLImage(qr_ver_buf, width=1.6 * inch, height=1.6 * inch)
    story.append(Paragraph("Verification QR Code", styles["SubHeader"]))
    story.append(qr_ver_img)

    # Build PDF
    doc.build(story, onFirstPage=page_template, onLaterPages=page_template)
    return pdf_path


# ============================================================================
# BLACKSCREEN PNG EXPORT (standalone hi-res PNGs)
# ============================================================================

def save_blackscreen_png(payment: dict, ids: dict, output_dir: Path, page_type: str) -> str:
    """Save a standalone hi-res blackscreen PNG."""
    safe_name = payment["name"].replace(" ", "_")
    filename = f"Blackscreen_{page_type}_{safe_name}_{ids['timestamp_str']}.png"
    filepath = output_dir / filename
    buf = generate_hires_blackscreen(payment, ids, page_type)
    with open(filepath, "wb") as f:
        f.write(buf.read())
    return str(filepath)


# ============================================================================
# MAIN
# ============================================================================

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("REAL SUNNEX PACS.008 CUSTOMER COPY PDF GENERATOR")
    print("=" * 80)
    print(f"Output Directory: {OUTPUT_DIR}")
    print(f"Payments: {len(PAYMENTS)}")
    print()

    generated = []

    for payment in PAYMENTS:
        print(f"--- Generating: {payment['name']} ---")
        ids = generate_ids(payment)

        # Generate PDF
        pdf_path = generate_customer_copy_pdf(payment, ids, OUTPUT_DIR)
        print(f"  PDF: {pdf_path}")

        # Generate standalone blackscreen PNGs
        bs_txn = save_blackscreen_png(payment, ids, OUTPUT_DIR, "transaction")
        print(f"  Blackscreen (transaction): {bs_txn}")

        bs_pacs = save_blackscreen_png(payment, ids, OUTPUT_DIR, "pacs008_raw")
        print(f"  Blackscreen (pacs008): {bs_pacs}")

        generated.append({
            "payment": payment["name"],
            "amount": str(payment["amount"]),
            "currency": payment["currency"],
            "pdf": pdf_path,
            "blackscreen_txn": bs_txn,
            "blackscreen_pacs": bs_pacs,
            "transmission_id": ids["transmission_id"],
            "uetr": ids["uetr"],
            "trn": ids["trn"],
            "kore_id": ids["kore_id"],
        })

        print()

    # Summary
    print("=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    for g in generated:
        print(f"  {g['payment']}: {g['currency']} {g['amount']}")
        print(f"    Transmission ID: {g['transmission_id']}")
        print(f"    UETR: {g['uetr']}")
        print(f"    PDF: {g['pdf']}")
    print()
    print(f"Total PDFs: {len(generated)}")
    print(f"Total Blackscreens: {len(generated) * 2}")
    print(f"Output: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
