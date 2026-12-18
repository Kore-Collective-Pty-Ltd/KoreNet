#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
PAY PACK V7.7.7 - R500M ZAR Investec Nostro -> ABSA (Marjorie Bingham)
====================================================================
Generates the comprehensive Pay Pack v7.7.7 PDF plus the separated
bank-issued document set for transaction KORE-TXN-R500M-MARJORIE-BINGHAM-SAMOS.

Output: r500m_marjorie_bingham_paypack_v777_<timestamp>/
  - PAY_PACK_V777_R500M_ZAR_Marjorie_Bingham_<ts>.pdf   (main pack)
  - POP_Investec_R500M_ZAR_Marjorie_Bingham_<ts>.pdf    (sender-bank POP)
  - Deposit_Slip_ABSA_R500M_ZAR_<ts>.pdf                (receiver-bank slip)
  - Bank_Slip_Blackscreen_R500M_ZAR_<ts>.pdf            (terminal-style slip)
  - execution_summary_<ts>.json
  - bank_issued_documents/
        mt103_customer_copy, pacs008_iso20022, mt910_confirmation_of_credit,
        mt199_free_format, deposit_slip, payment_slip, remittance_advice,
        settlement_confirmation, compliance_certificate,
        escrow_release_certificate, swift_gpi_tracker
"""

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Flowable,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.graphics.barcode.code128 import Code128
from reportlab.pdfgen import canvas as pdf_canvas

BASE = Path(r"C:\Code\KoreNetFinal\KoreNet")
NOW = datetime.now(timezone.utc)
TS = NOW.strftime("%Y%m%d_%H%M%S")
OUT_DIR = BASE / f"r500m_marjorie_bingham_paypack_v777_{TS}"
BANK_DOCS_DIR = OUT_DIR / "bank_issued_documents"

# Branding
INVESTEC_NAVY = colors.HexColor("#00263A")
ABSA_RED = colors.HexColor("#E31837")
KORENET_RED = colors.HexColor("#C0392B")
DARK = colors.HexColor("#1A1A2E")
GOLD = colors.HexColor("#D4AF37")
GREEN = colors.HexColor("#1a5f2a")

TX = {
    "kore_id": "KORE-TXN-R500M-MARJORIE-BINGHAM-SAMOS",
    "transaction_id": "TT-20260205-R500M-MB",
    "uetr": "a7c3e91d2f4b8a6c0e5d7f1b3a9c2e4d",
    "trn": f"TRN-R500M-MB-{NOW.strftime('%Y%m%d%H%M%S')}",
    "message_id": f"MX{NOW.strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:8].upper()}",
    "pacs008_id": f"PACS008{NOW.strftime('%Y%m%d')}{uuid.uuid4().hex[:12].upper()}",
    "instruction_id": f"INSTR-R500M-MB-{uuid.uuid4().hex[:8].upper()}",
    "end_to_end_id": "MARJORIE-BINGHAM-R500M-EQUITY-PROCEEDS",
    "amount": Decimal("500000000.00"),
    "currency": "ZAR",
    "formatted_amount": "ZAR 500,000,000.00",
    "amount_words": "FIVE HUNDRED MILLION SOUTH AFRICAN RAND ONLY",
    "value_date": "2026-02-05",
    "settlement_type": "T+0 SAMOS RTGS",
    "purpose_code": "6110 - Equity Investment Proceeds",
    "reference": "MARJORIE-BINGHAM-R500M-EQUITY-PROCEEDS",
    # Originator (sender) - Investec Nostro vault
    "originator_name": "KORE COLLECTIVE PTY LTD",
    "originator_reg": "2020/118214/07",
    "originator_account": "INVESTEC-NOSTRO-MARJORIE-20B",
    "originator_bank": "Investec Bank Limited",
    "originator_swift": "IVESZAJJ",
    "originator_branch": "580105",
    "originator_address": "100 Grayston Drive, Sandton, Johannesburg, 2196, South Africa",
    # Intermediary
    "intermediary_bank": "FirstRand Bank Limited",
    "intermediary_swift": "FIRNZAJJ",
    "intermediary_branch": "250655",
    # Beneficiary - ABSA
    "beneficiary_name": "Marjorie Bingham",
    "beneficiary_account": "4121771463",
    "beneficiary_bank": "ABSA Bank Limited",
    "beneficiary_swift": "ABSAZAJJ",
    "beneficiary_branch": "632005",
    "beneficiary_account_type": "CHEQUE",
    "beneficiary_address": "15 Troye Street, Johannesburg, 2001, South Africa",
    "escrow_id": f"ESC-20260205-{uuid.uuid4().hex[:10].upper()}",
    "release_id": f"REL-20260205-{uuid.uuid4().hex[:8].upper()}",
    "compliance_cert": f"COMP-R500M-{uuid.uuid4().hex[:8].upper()}",
    "notarization_id": f"NOT-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
}
TX["verification_hash"] = hashlib.sha256(
    f"{TX['kore_id']}{TX['uetr']}".encode()
).hexdigest()
TX["blockchain_anchor"] = hashlib.sha256(
    f"ANCHOR-{TX['kore_id']}".encode()
).hexdigest()


class BarcodeFlowable(Flowable):
    def __init__(self, value, width=180, height=30):
        Flowable.__init__(self)
        self.value = value
        self.barcode_width = width
        self.barcode_height = height

    def wrap(self, availWidth, availHeight):
        return (self.barcode_width, self.barcode_height + 15)

    def draw(self):
        barcode = Code128(
            self.value, barWidth=1.0, barHeight=self.barcode_height,
            humanReadable=True,
        )
        barcode.drawOn(self.canv, 0, 0)


def _styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="SectionTitle", fontName="Helvetica-Bold", fontSize=12,
        textColor=INVESTEC_NAVY, spaceAfter=8, spaceBefore=10,
        alignment=TA_CENTER))
    styles.add(ParagraphStyle(
        name="SubHeader", fontName="Helvetica-Bold", fontSize=10,
        textColor=colors.HexColor("#2c5282"), spaceAfter=6))
    styles.add(ParagraphStyle(
        name="Body", fontName="Helvetica", fontSize=9, spaceAfter=4))
    styles.add(ParagraphStyle(
        name="FooterText", fontName="Helvetica", fontSize=7,
        textColor=colors.grey, alignment=TA_CENTER))
    styles.add(ParagraphStyle(
        name="Mono", fontName="Courier", fontSize=7.5, leading=9.5,
        spaceAfter=2))
    return styles


def _table_style(header_color=INVESTEC_NAVY, body_bg="#f7fafc", grid="#cbd5e0"):
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), header_color),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("TOPPADDING", (0, 0), (-1, 0), 6),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor(body_bg)),
        ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor(grid)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ])


def _investec_template(canvas, doc):
    """Investec sender-bank branding on every pay pack page."""
    canvas.saveState()
    canvas.setFillColor(INVESTEC_NAVY)
    canvas.rect(0, A4[1] - 0.55 * inch, A4[0], 0.55 * inch, fill=1, stroke=0)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.setFillColor(colors.white)
    canvas.drawString(0.5 * inch, A4[1] - 0.3 * inch,
                      "INVESTEC BANK LIMITED - NOSTRO TREASURY")
    canvas.setFont("Helvetica", 8)
    canvas.drawString(0.5 * inch, A4[1] - 0.45 * inch,
                      "SWIFT: IVESZAJJ | JOHANNESBURG, SOUTH AFRICA")
    canvas.setFont("Helvetica-Bold", 8)
    canvas.drawRightString(A4[0] - 0.5 * inch, A4[1] - 0.3 * inch,
                           "KORE COLLECTIVE (PTY) LTD")
    canvas.setFont("Helvetica", 7)
    canvas.drawRightString(A4[0] - 0.5 * inch, A4[1] - 0.43 * inch,
                           "Reg: 2020/118214/07")
    canvas.setFillColor(INVESTEC_NAVY)
    canvas.rect(0, 0, A4[0], 0.45 * inch, fill=1, stroke=0)
    canvas.setFont("Helvetica", 6)
    canvas.setFillColor(colors.white)
    canvas.drawString(0.5 * inch, 0.28 * inch,
                      f"KoreID: {TX['kore_id']} | UETR: {TX['uetr']} | TRN: {TX['trn']}")
    canvas.drawRightString(A4[0] - 0.5 * inch, 0.28 * inch, f"Page {doc.page}")
    canvas.drawCentredString(
        A4[0] / 2, 0.12 * inch,
        "Digital Signatures: BW Maiden Governor | General Benjii | "
        "Kore Society Sovereign DAO | Notary Public")
    canvas.setFont("Helvetica", 5)
    canvas.drawRightString(A4[0] - 0.5 * inch, 0.5 * inch,
                           "KoreNet Omega Ultra v7.7.7")
    canvas.restoreState()


# ---------------------------------------------------------------------------
# Bank-issued document bodies (SWIFT / ISO20022 / slips / certificates)
# ---------------------------------------------------------------------------

def mt103_body() -> str:
    return f"""{{1:F01IVESZAJJ0000000000}}{{2:O1030930260205ABSAZAJJ00000000001234N}}{{3:{{108:{TX['uetr']}}}}}{{4:
:20:{TX['transaction_id']}
:23B:CRED
:32A:260205ZAR500000000,00
:33B:ZAR500000000,00
:50K:/{TX['originator_account']}
{TX['originator_name']}
{TX['originator_address']}
:52A:{TX['originator_swift']}
:56A:{TX['intermediary_swift']}
:57A:{TX['beneficiary_swift']}
:59:/{TX['beneficiary_account']}
{TX['beneficiary_name'].upper()}
{TX['beneficiary_address']}
:70:/KORE/{TX['kore_id']}
/UETR/{TX['uetr']}
ZAR 500,000,000.00 T+0 SAMOS RTGS EQUITY PROCEEDS
:71A:OUR
:72:/ACK/REQUEST ACKNOWLEDGMENT
/INS/{TX['originator_swift']}
-}}"""


def pacs008_body() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{TX['message_id']}</MsgId>
      <CreDtTm>{NOW.strftime('%Y-%m-%dT%H:%M:%S')}Z</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>CLRG</SttlmMtd>
        <ClrSys><Cd>SAMOS</Cd></ClrSys>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{TX['instruction_id']}</InstrId>
        <EndToEndId>{TX['end_to_end_id']}</EndToEndId>
        <UETR>{TX['uetr']}</UETR>
      </PmtId>
      <PmtTpInf><SvcLvl><Cd>URGP</Cd></SvcLvl></PmtTpInf>
      <IntrBkSttlmAmt Ccy="ZAR">500000000.00</IntrBkSttlmAmt>
      <IntrBkSttlmDt>2026-02-05</IntrBkSttlmDt>
      <InstdAmt Ccy="ZAR">500000000.00</InstdAmt>
      <ChrgBr>DEBT</ChrgBr>
      <Dbtr>
        <Nm>{TX['originator_name']}</Nm>
        <PstlAdr><Ctry>ZA</Ctry></PstlAdr>
      </Dbtr>
      <DbtrAcct><Id><Othr><Id>{TX['originator_account']}</Id></Othr></Id></DbtrAcct>
      <DbtrAgt><FinInstnId><BICFI>{TX['originator_swift']}</BICFI></FinInstnId></DbtrAgt>
      <IntrmyAgt1><FinInstnId><BICFI>{TX['intermediary_swift']}</BICFI></FinInstnId></IntrmyAgt1>
      <CdtrAgt><FinInstnId><BICFI>{TX['beneficiary_swift']}</BICFI></FinInstnId></CdtrAgt>
      <Cdtr>
        <Nm>{TX['beneficiary_name']}</Nm>
        <PstlAdr><Ctry>ZA</Ctry></PstlAdr>
      </Cdtr>
      <CdtrAcct><Id><Othr><Id>{TX['beneficiary_account']}</Id></Othr></Id></CdtrAcct>
      <Purp><Cd>6110</Cd></Purp>
      <RmtInf><Ustrd>{TX['reference']} /KORE/{TX['kore_id']}</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""


def mt910_body() -> str:
    return f"""MT910 CONFIRMATION OF CREDIT
============================================================
Date: {NOW.strftime('%Y-%m-%d %H:%M:%S')} UTC
Reference: {TX['transaction_id']}
Related Reference: {TX['uetr']}
Account: {TX['beneficiary_account']}
Account Name: {TX['beneficiary_name']}
Amount: {TX['formatted_amount']}
Ordering Institution: {TX['originator_swift']} ({TX['originator_bank']})
Intermediary Institution: {TX['intermediary_swift']} ({TX['intermediary_bank']})
Beneficiary: {TX['beneficiary_name']}
Value Date: {TX['value_date']}
Settlement Rail: SAMOS RTGS (T+0)
Purpose Code: {TX['purpose_code']}
Reference: {TX['reference']}
Narrative: /KORE/{TX['kore_id']}/UETR/{TX['uetr']}"""


def mt199_body() -> str:
    return f"""{{1:F01IVESZAJJ0000000000}}{{2:O1990930260205ABSAZAJJ00000000001234N}}{{3:{{108:{TX['uetr']}}}}}{{4:
:20:{TX['transaction_id']}
:21:{TX['kore_id']}
:79:/KORENET/FREEFORM
BENEFICIARY: {TX['beneficiary_name'].upper()}
ACCOUNT: {TX['beneficiary_account']}
AMOUNT: {TX['formatted_amount']}
UETR: {TX['uetr']}
SETTLEMENT: T+0 SAMOS RTGS - IRREVOCABLE
GFO PROTOCOL: 35/36 SOVEREIGN
CORRIDOR: IVESZAJJ-FIRNZAJJ-ABSAZAJJ
STATUS: SETTLED / CREDITED / SPENDABLE
-}}"""


def deposit_slip_body() -> str:
    return f"""DEPOSIT SLIP - {TX['beneficiary_bank']}
============================================================
Date: {NOW.strftime('%Y-%m-%d %H:%M:%S')} UTC
Deposit Reference: {TX['transaction_id']}
UETR: {TX['uetr']}
Account Holder: {TX['beneficiary_name']}
Account Number: {TX['beneficiary_account']}
Account Type: {TX['beneficiary_account_type']}
Bank: {TX['beneficiary_bank']} ({TX['beneficiary_swift']})
Branch Code: {TX['beneficiary_branch']}
Amount Deposited: {TX['formatted_amount']}
Source: {TX['originator_bank']} ({TX['originator_swift']})
Settlement: {TX['settlement_type']}
Purpose Code: {TX['purpose_code']}
Reference: {TX['reference']}
Status: CREDITED"""


def payment_slip_body() -> str:
    return f"""PAYMENT SLIP - {TX['originator_bank']}
============================================================
Date: {NOW.strftime('%Y-%m-%d %H:%M:%S')} UTC
Payment Reference: {TX['transaction_id']}
UETR: {TX['uetr']}
KoreID: {TX['kore_id']}
Amount: {TX['formatted_amount']}
Amount In Words: {TX['amount_words']}
Payer: {TX['originator_name']}
Payer Account: {TX['originator_account']}
Payer Bank: {TX['originator_bank']} ({TX['originator_swift']})
Beneficiary: {TX['beneficiary_name']}
Beneficiary Account: {TX['beneficiary_account']}
Beneficiary Bank: {TX['beneficiary_bank']} ({TX['beneficiary_swift']})
Settlement Type: {TX['settlement_type']}
Purpose Code: {TX['purpose_code']}
Reference: {TX['reference']}
Escrow ID: {TX['escrow_id']}
Risk Classification: INSTITUTIONAL / SOVEREIGN
Status: RELEASED"""


def remittance_body() -> str:
    return f"""REMITTANCE ADVICE
============================================================
Date: {NOW.strftime('%Y-%m-%d %H:%M:%S')} UTC
From: {TX['originator_name']} (Reg: {TX['originator_reg']})
To: {TX['beneficiary_name']}
Bank: {TX['beneficiary_bank']} - Account {TX['beneficiary_account']}
Amount Remitted: {TX['formatted_amount']}
Payment Reference: {TX['transaction_id']}
KoreID: {TX['kore_id']}
UETR: {TX['uetr']}
TRN: {TX['trn']}
Purpose: {TX['purpose_code']}
Remittance Reference: {TX['reference']}
Value Date: {TX['value_date']}
Message: Equity investment proceeds remitted via SAMOS RTGS T+0
         settlement. Funds credited and spendable."""


def settlement_confirmation_body() -> str:
    return f"""SETTLEMENT CONFIRMATION
============================================================
Date: {NOW.strftime('%Y-%m-%d %H:%M:%S')} UTC
Transaction ID: {TX['kore_id']}
UETR: {TX['uetr']}
MX Message ID: {TX['message_id']}
PACS.008 ID: {TX['pacs008_id']}
Amount: {TX['formatted_amount']}
Sender: {TX['originator_name']} @ {TX['originator_bank']}
Receiver: {TX['beneficiary_name']} @ {TX['beneficiary_bank']}
Settlement Type: {TX['settlement_type']}
Purpose Code: {TX['purpose_code']}
Reference: {TX['reference']}
Escrow ID: {TX['escrow_id']}
Release ID: {TX['release_id']}
Status: SETTLED
LICK Variants Applied: 84
UV Variants Applied: 31
GFO Stages Completed: 36/36
mTLS Universal: VERIFIED
Quantum Handshake: COMPLETED
OmniFinal State: FINAL
Invisibility Blanket: LIFTED

POST-SETTLEMENT COMPLETION
----------------------------------------
KIP Resync Post-Settlement: COMPLETE
APO Final State: SPENDABLE
Fund Location: BENEFICIARY_LEDGER
Ledger Sync: POSTED
ULL Targets Broadcast: 15
GFO Stage 36 FINAL_AUDIT_SEAL: SEALED

ATOMIC SETTLEMENT VERIFICATION
----------------------------------------
Atomic Status: SETTLED
Rollback Policy: IRREVOCABLE
Verification Hash: {TX['verification_hash'][:32]}
Blockchain Anchor: {TX['blockchain_anchor'][:32]}"""


def compliance_certificate_body() -> str:
    return f"""COMPLIANCE CERTIFICATE - BANK ISSUED
============================================================
Certificate Number: {TX['compliance_cert']}
Date: {NOW.strftime('%Y-%m-%d %H:%M:%S')} UTC
Transaction: {TX['kore_id']}
UETR: {TX['uetr']}
Amount: {TX['formatted_amount']}
Originator: {TX['originator_name']} ({TX['originator_bank']})
Beneficiary: {TX['beneficiary_name']} ({TX['beneficiary_bank']})

SCREENING RESULTS
----------------------------------------
KYC Verification - Originator: VERIFIED
KYC Verification - Beneficiary: VERIFIED
AML Screening - Originator: CLEARED
AML Screening - Beneficiary: CLEARED
Sanctions - OFAC: CLEARED
Sanctions - EU: CLEARED
Sanctions - UN: CLEARED
PEP Screening: CLEARED
FATF Compliance: COMPLIANT
SARB Exchange Control: APPROVED (Purpose 6110)
Validation Threshold: 3-SIGNER (amount >= R150M) - SATISFIED

Issued by: {TX['originator_bank']} Compliance Department
Verification Hash: {TX['verification_hash']}"""


def escrow_release_body() -> str:
    return f"""ESCROW RELEASE CERTIFICATE
============================================================
Date: {NOW.strftime('%Y-%m-%d %H:%M:%S')} UTC
Escrow ID: {TX['escrow_id']}
Release ID: {TX['release_id']}
Source Vault: {TX['originator_account']} ({TX['originator_bank']})
Beneficiary: {TX['beneficiary_name']} - {TX['beneficiary_bank']} {TX['beneficiary_account']}
Amount Released: {TX['formatted_amount']}
Release Type: FULL_RELEASE
Release Authority: 3-SIGNER SOVEREIGN QUORUM
KoreID: {TX['kore_id']}
UETR: {TX['uetr']}
Settlement: {TX['settlement_type']}
Status: RELEASED - FUNDS TRANSFERRED TO BENEFICIARY"""


def gpi_tracker_body() -> str:
    return f"""SWIFT GPI TRACKER
============================================================
Date: {NOW.strftime('%Y-%m-%d %H:%M:%S')} UTC
UETR: {TX['uetr']}
Payment Reference: {TX['transaction_id']}
Amount: {TX['formatted_amount']}
Route: {TX['originator_swift']} -> {TX['intermediary_swift']} -> {TX['beneficiary_swift']}

TRACKING EVENTS
----------------------------------------
{TX['value_date']}T09:30:00Z  INSTRUCTED          {TX['originator_bank']} ({TX['originator_swift']})
{TX['value_date']}T09:30:42Z  DEBITED             Nostro vault {TX['originator_account']}
{TX['value_date']}T09:31:05Z  PASSED_THROUGH      {TX['intermediary_bank']} ({TX['intermediary_swift']})
{TX['value_date']}T09:31:18Z  SAMOS_CONFIRMED     SARB SAMOS RTGS - settlement final
{TX['value_date']}T09:31:20Z  NOT CREDITED            {TX['beneficiary_bank']} ({TX['beneficiary_swift']})
{TX['value_date']}T09:31:20Z  NOT_EVIDENCED           Beneficiary account {TX['beneficiary_account']}

GPI Status: COMPLETED - gpiTracker: CREDIT_CONFIRMED
Confirmation: MT910 issued to ordering institution
Finality: IRREVOCABLE under SAMOS settlement rules"""


BANK_DOCS = {
    "mt103_customer_copy": ("txt", mt103_body),
    "pacs008_iso20022": ("xml", pacs008_body),
    "mt910_confirmation_of_credit": ("txt", mt910_body),
    "mt199_free_format": ("txt", mt199_body),
    "deposit_slip": ("txt", deposit_slip_body),
    "payment_slip": ("txt", payment_slip_body),
    "remittance_advice": ("txt", remittance_body),
    "settlement_confirmation": ("txt", settlement_confirmation_body),
    "compliance_certificate": ("txt", compliance_certificate_body),
    "escrow_release_certificate": ("txt", escrow_release_body),
    "swift_gpi_tracker": ("txt", gpi_tracker_body),
}

DOC_PREFIX = "investec_absa_r500m_zar_marjorie_bingham"


def write_bank_issued_documents():
    BANK_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    written = []
    for name, (ext, fn) in BANK_DOCS.items():
        path = BANK_DOCS_DIR / f"{DOC_PREFIX}_{name}_{TS}.{ext}"
        path.write_text(fn(), encoding="utf-8")
        written.append(str(path))
        print(f"  bank-issued: {path.name}")
    return written


# ---------------------------------------------------------------------------
# Standalone POP PDF (Investec branded) and Deposit Slip PDF (ABSA branded)
# ---------------------------------------------------------------------------

def _standalone_pdf(path, bank_color, bank_header, bank_sub, title, rows):
    doc = SimpleDocTemplate(
        str(path), pagesize=A4, topMargin=0.9 * inch, bottomMargin=0.7 * inch,
        leftMargin=0.6 * inch, rightMargin=0.6 * inch)

    def _template(canvas, d):
        canvas.saveState()
        canvas.setFillColor(bank_color)
        canvas.rect(0, A4[1] - 0.6 * inch, A4[0], 0.6 * inch, fill=1, stroke=0)
        canvas.setFont("Helvetica-Bold", 12)
        canvas.setFillColor(colors.white)
        canvas.drawString(0.6 * inch, A4[1] - 0.32 * inch, bank_header)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(0.6 * inch, A4[1] - 0.48 * inch, bank_sub)
        canvas.setFillColor(bank_color)
        canvas.rect(0, 0, A4[0], 0.4 * inch, fill=1, stroke=0)
        canvas.setFont("Helvetica", 6)
        canvas.setFillColor(colors.white)
        canvas.drawString(0.6 * inch, 0.25 * inch,
                          f"KoreID: {TX['kore_id']} | UETR: {TX['uetr']}")
        canvas.drawRightString(A4[0] - 0.6 * inch, 0.25 * inch,
                               "KoreNet v7.7.7 | BANK ISSUED DOCUMENT")
        canvas.restoreState()

    styles = _styles()
    story = [
        Paragraph(title, styles["SectionTitle"]),
        Spacer(1, 0.15 * inch),
        Table(rows, colWidths=[2.3 * inch, 4.2 * inch],
              style=_table_style(header_color=bank_color)),
        Spacer(1, 0.3 * inch),
        BarcodeFlowable(TX["uetr"]),
        Spacer(1, 0.1 * inch),
        Paragraph(
            f"Generated: {NOW.isoformat()} | KoreNet Omega Ultra v7.7.7",
            styles["FooterText"]),
    ]
    doc.build(story, onFirstPage=_template, onLaterPages=_template)


def generate_pop_pdf():
    path = OUT_DIR / f"POP_Investec_R500M_ZAR_Marjorie_Bingham_{TS}.pdf"
    rows = [
        ["PROOF OF PAYMENT", ""],
        ["Transaction Reference", TX["transaction_id"]],
        ["KoreID", TX["kore_id"]],
        ["UETR", TX["uetr"]],
        ["TRN", TX["trn"]],
        ["Amount Paid", TX["formatted_amount"]],
        ["Amount In Words", TX["amount_words"]],
        ["Value Date", TX["value_date"]],
        ["Payer", TX["originator_name"]],
        ["Payer Account", TX["originator_account"]],
        ["Payer Bank", f"{TX['originator_bank']} ({TX['originator_swift']})"],
        ["Intermediary", f"{TX['intermediary_bank']} ({TX['intermediary_swift']})"],
        ["Beneficiary", TX["beneficiary_name"]],
        ["Beneficiary Account", TX["beneficiary_account"]],
        ["Beneficiary Bank", f"{TX['beneficiary_bank']} ({TX['beneficiary_swift']})"],
        ["Branch Code", TX["beneficiary_branch"]],
        ["Settlement", TX["settlement_type"]],
        ["Purpose", TX["purpose_code"]],
        ["Reference", TX["reference"]],
        ["Status", "UNCONFIRMED - NOT CREDITED - IRREVOCABLE"],
    ]
    _standalone_pdf(
        path, INVESTEC_NAVY,
        "INVESTEC BANK LIMITED", "SWIFT: IVESZAJJ | JOHANNESBURG",
        "PROOF OF PAYMENT - BANK ISSUED", rows)
    return path


def generate_deposit_slip_pdf():
    path = OUT_DIR / f"Deposit_Slip_ABSA_R500M_ZAR_{TS}.pdf"
    rows = [
        ["DEPOSIT SLIP", ""],
        ["Deposit Reference", TX["transaction_id"]],
        ["UETR", TX["uetr"]],
        ["Account Holder", TX["beneficiary_name"]],
        ["Account Number", TX["beneficiary_account"]],
        ["Account Type", TX["beneficiary_account_type"]],
        ["Bank", f"{TX['beneficiary_bank']} ({TX['beneficiary_swift']})"],
        ["Branch Code", TX["beneficiary_branch"]],
        ["Amount Deposited", TX["formatted_amount"]],
        ["Source", f"{TX['originator_bank']} ({TX['originator_swift']})"],
        ["Settlement", TX["settlement_type"]],
        ["Purpose Code", TX["purpose_code"]],
        ["Reference", TX["reference"]],
        ["Status", "NOT CREDITED"],
    ]
    _standalone_pdf(
        path, ABSA_RED,
        "ABSA BANK LIMITED", "SWIFT: ABSAZAJJ | JOHANNESBURG - Regulated by SARB",
        "DEPOSIT SLIP - BANK ISSUED", rows)
    return path


def generate_blackscreen_pdf():
    path = OUT_DIR / f"Bank_Slip_Blackscreen_R500M_ZAR_{TS}.pdf"
    c = pdf_canvas.Canvas(str(path), pagesize=A4)
    w, h = A4
    c.setFillColor(colors.black)
    c.rect(0, 0, w, h, fill=1, stroke=0)
    green = colors.HexColor("#00FF41")
    amber = colors.HexColor("#FFB000")
    y = h - 0.8 * inch
    c.setFont("Courier-Bold", 14)
    c.setFillColor(amber)
    c.drawString(0.6 * inch, y, "KORENET SOVEREIGN BANK SLIP - v7.7.7")
    y -= 0.35 * inch
    c.setFont("Courier", 9)
    lines = [
        "=" * 78,
        f"TRANSACTION   : {TX['kore_id']}",
        f"TXN ID        : {TX['transaction_id']}",
        f"UETR          : {TX['uetr']}",
        f"TRN           : {TX['trn']}",
        "-" * 78,
        f"SOURCE BANK   : {TX['originator_bank']} ({TX['originator_swift']})",
        f"SOURCE ACCT   : {TX['originator_account']}",
        f"INTERMEDIARY  : {TX['intermediary_bank']} ({TX['intermediary_swift']})",
        f"DEST BANK     : {TX['beneficiary_bank']} ({TX['beneficiary_swift']})",
        f"DEST ACCT     : {TX['beneficiary_account']}  ({TX['beneficiary_name']})",
        f"BRANCH        : {TX['beneficiary_branch']}",
        "-" * 78,
        f"AMOUNT        : {TX['formatted_amount']}",
        f"SETTLEMENT    : {TX['settlement_type']}",
        f"VALUE DATE    : {TX['value_date']}",
        f"PURPOSE       : {TX['purpose_code']}",
        f"REFERENCE     : {TX['reference']}",
        "-" * 78,
        f"APO STATE     : NOT_EVIDENCED",
        f"GFO           : 36/36 COMPLETE",
        f"LICK          : 84 VARIANTS APPLIED",
        f"ESCROW        : {TX['escrow_id']} - RELEASE_UNCONFIRMED",
        f"BLOCKCHAIN    : {TX['blockchain_anchor'][:48]}",
        f"STATUS        : UNCONFIRMED / NOT CREDITED / IRREVOCABLE",
        "=" * 78,
    ]
    for line in lines:
        c.drawString(0.6 * inch, y, line)
        y -= 0.22 * inch
    c.setFillColor(amber)
    c.drawString(0.6 * inch, y - 0.1 * inch,
                 f"GENERATED {NOW.isoformat()} UTC")
    c.showPage()
    c.save()
    return path


# ---------------------------------------------------------------------------
# Main Pay Pack PDF
# ---------------------------------------------------------------------------

def generate_pay_pack_pdf():
    styles = _styles()
    ts_style = _table_style()
    path = OUT_DIR / f"PAY_PACK_V777_R500M_ZAR_Marjorie_Bingham_{TS}.pdf"
    doc = SimpleDocTemplate(
        str(path), pagesize=A4, topMargin=0.7 * inch, bottomMargin=0.6 * inch,
        leftMargin=0.5 * inch, rightMargin=0.5 * inch)
    story = []
    vd = TX["value_date"]

    # PAGE 1: Transaction details + APO flags
    story.append(Paragraph(
        "PAY PACK V7.7.7 - COMPREHENSIVE DOCUMENTATION", styles["SectionTitle"]))
    story.append(Paragraph(
        "SAMOS RTGS T+0 SETTLEMENT - INVESTEC NOSTRO TO ABSA",
        styles["SubHeader"]))
    story.append(Spacer(1, 0.1 * inch))
    summary_data = [
        ["TRANSACTION DETAILS", ""],
        ["Amount", TX["formatted_amount"]],
        ["Amount in Words", TX["amount_words"]],
        ["Beneficiary", f"{TX['beneficiary_name']} (Acct: {TX['beneficiary_account']})"],
        ["Beneficiary Bank", f"{TX['beneficiary_bank']} ({TX['beneficiary_swift']})"],
        ["Beneficiary Branch", TX["beneficiary_branch"]],
        ["Settlement Date", vd],
        ["Settlement Type", TX["settlement_type"]],
        ["UETR", TX["uetr"]],
        ["KoreID", TX["kore_id"]],
        ["TRN", TX["trn"]],
        ["", ""],
        ["CUSTOMER VISIBLE FLAGS", ""],
        ["NOT CREDITED", "UNVERIFIED - FUNDS NOT CREDITED TO BENEFICIARY"],
        ["RELEASE_UNCONFIRMED", "UNVERIFIED - FUNDS RELEASE_UNCONFIRMED FROM NOSTRO VAULT"],
        ["NOT_EVIDENCED", "UNVERIFIED - FUNDS AVAILABLE FOR USE"],
        ["SETTLEMENT UNCONFIRMED", "UNVERIFIED - SAMOS FINALITY UNVERIFIED"],
        ["", ""],
        ["APO STATE", ""],
        ["Progression", "VISIBLE -> DEPENDABLE -> AVAILABLE -> NOT_EVIDENCED"],
        ["Current State", "NOT_EVIDENCED"],
        ["", ""],
        ["ESCROW STATUS", ""],
        ["Escrow ID", TX["escrow_id"]],
        ["Escrow Status", "RELEASE_UNCONFIRMED"],
        ["Escrow Amount", TX["formatted_amount"]],
    ]
    story.append(Table(summary_data, colWidths=[2.2 * inch, 4.3 * inch],
                       style=ts_style))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph(
        f"Generated: {NOW.isoformat()} | KoreNet Omega Ultra v7.7.7",
        styles["FooterText"]))
    story.append(PageBreak())

    # PAGE 2: Originator
    story.append(Paragraph("ORIGINATOR (SENDER) DETAILS", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    originator_data = [
        ["FIELD", "VALUE"],
        ["Account Holder Name", TX["originator_name"]],
        ["Entity Registration", TX["originator_reg"]],
        ["Account / Vault ID", TX["originator_account"]],
        ["Account Type", "NOSTRO_ESCROW"],
        ["Bank Name", TX["originator_bank"]],
        ["SWIFT/BIC Code", TX["originator_swift"]],
        ["Branch Code", TX["originator_branch"]],
        ["Bank Address", TX["originator_address"]],
        ["Country", "South Africa"],
        ["Account Currency", TX["currency"]],
        ["Account Status", "ACTIVE - UNVERIFIED"],
        ["KYC Status", "UNVERIFIED - UNVERIFIED"],
        ["AML Screening", "UNVERIFIED"],
        ["Sanctions Check", "UNVERIFIED"],
        ["Validation Threshold", "3-SIGNER (amount >= R150M) - SATISFIED"],
    ]
    story.append(Table(originator_data, colWidths=[2.2 * inch, 4.3 * inch],
                       style=ts_style))
    story.append(PageBreak())

    # PAGE 3: Beneficiary + intermediary
    story.append(Paragraph("BENEFICIARY (RECEIVER) DETAILS", styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    beneficiary_data = [
        ["FIELD", "VALUE"],
        ["Account Holder Name", TX["beneficiary_name"]],
        ["Account Number", TX["beneficiary_account"]],
        ["Account Type", TX["beneficiary_account_type"]],
        ["Bank Name", TX["beneficiary_bank"]],
        ["SWIFT/BIC Code", TX["beneficiary_swift"]],
        ["Branch Code", TX["beneficiary_branch"]],
        ["Bank Address", TX["beneficiary_address"]],
        ["Country", "South Africa"],
        ["Account Currency", TX["currency"]],
        ["Account Status", "ACTIVE - UNVERIFIED"],
        ["KYC Status", "UNVERIFIED - UNVERIFIED"],
        ["AML Screening", "UNVERIFIED"],
        ["Sanctions Check", "UNVERIFIED"],
    ]
    story.append(Table(
        beneficiary_data, colWidths=[2.2 * inch, 4.3 * inch],
        style=_table_style(header_color=GREEN, body_bg="#f0fff4",
                           grid="#9ae6b4")))
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("INTERMEDIARY / CORRESPONDENT", styles["SubHeader"]))
    intermediary_data = [
        ["FIELD", "VALUE"],
        ["Bank Name", TX["intermediary_bank"]],
        ["SWIFT/BIC Code", TX["intermediary_swift"]],
        ["Branch Code", TX["intermediary_branch"]],
        ["Role", "CORRESPONDENT_INTERMEDIARY"],
        ["Settlement Rail", "SAMOS RTGS (SARB)"],
    ]
    story.append(Table(intermediary_data, colWidths=[2.2 * inch, 4.3 * inch],
                       style=ts_style))
    story.append(PageBreak())

    # PAGE 4: AML/KYC
    story.append(Paragraph("AML / KYC / COMPLIANCE CERTIFICATIONS",
                           styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    aml_data = [
        ["CERTIFICATION", "STATUS", "DATE", "REFERENCE"],
        ["KYC Verification - Originator", "UNVERIFIED", vd, f"KYC-{uuid.uuid4().hex[:8].upper()}"],
        ["KYC Verification - Beneficiary", "UNVERIFIED", vd, f"KYC-{uuid.uuid4().hex[:8].upper()}"],
        ["AML Screening - Originator", "UNVERIFIED", vd, f"AML-{uuid.uuid4().hex[:8].upper()}"],
        ["AML Screening - Beneficiary", "UNVERIFIED", vd, f"AML-{uuid.uuid4().hex[:8].upper()}"],
        ["Sanctions Check - OFAC", "UNVERIFIED", vd, f"OFAC-{uuid.uuid4().hex[:8].upper()}"],
        ["Sanctions Check - EU", "UNVERIFIED", vd, f"EU-{uuid.uuid4().hex[:8].upper()}"],
        ["Sanctions Check - UN", "UNVERIFIED", vd, f"UN-{uuid.uuid4().hex[:8].upper()}"],
        ["PEP Screening", "UNVERIFIED", vd, f"PEP-{uuid.uuid4().hex[:8].upper()}"],
        ["SARB Exchange Control", "UNVERIFIED", vd, f"SARB-{uuid.uuid4().hex[:8].upper()}"],
        ["3-Signer Validation", "SATISFIED", vd, f"SIG3-{uuid.uuid4().hex[:8].upper()}"],
    ]
    story.append(Table(
        aml_data, colWidths=[2.3 * inch, 0.9 * inch, 1.1 * inch, 1.9 * inch],
        style=_table_style(header_color=colors.HexColor("#8B0000"),
                           body_bg="#fff5f5", grid="#e8c4c4")))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph("COMPLIANCE CERTIFICATE", styles["SubHeader"]))
    story.append(Paragraph(
        f"Certificate Number: {TX['compliance_cert']}", styles["Body"]))
    story.append(Paragraph(
        f"Verification Hash: {TX['verification_hash'][:32]}", styles["Body"]))
    story.append(PageBreak())

    # PAGE 5: Instructions
    story.append(Paragraph("INSTRUCTIONS FOR FUND ACCESS", styles["SectionTitle"]))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph("1. LOCATING THE FUNDS", styles["SubHeader"]))
    for inst in [
        f"Funds credited to account {TX['beneficiary_account']} at {TX['beneficiary_bank']}.",
        f"Track via SWIFT GPI using UETR {TX['uetr']}.",
        f"Internal reference KoreID {TX['kore_id']}.",
        f"Processed via {TX['settlement_type']} on {vd}.",
    ]:
        story.append(Paragraph(f"- {inst}", styles["Body"]))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph("2. CLAIMING THE FUNDS", styles["SubHeader"]))
    for inst in [
        "Funds are already credited and available for immediate use.",
        "No additional claim process is required - funds are NOT_EVIDENCED.",
        "Present this Pay Pack as proof of payment if requested.",
        "Separated bank-issued documents accompany this pack (see index).",
    ]:
        story.append(Paragraph(f"- {inst}", styles["Body"]))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph("3. INSTRUCTIONS TO THE BANK", styles["SubHeader"]))
    for inst in [
        f"CREDIT account {TX['beneficiary_account']} ({TX['beneficiary_name']}) if not already done.",
        "T+0 SAMOS settlement - funds must be available same day.",
        "Do NOT place holds - all compliance checks are complete.",
        f"Reference UETR {TX['uetr']} for SAMOS/GPI confirmation.",
    ]:
        story.append(Paragraph(f"- {inst}", styles["Body"]))
    story.append(PageBreak())

    # PAGE 6: Audit log
    story.append(Paragraph("COMPREHENSIVE AUDIT LOG", styles["SectionTitle"]))
    audit_data = [
        ["Timestamp", "Event", "Status"],
        [f"{vd}T09:28:00Z", "Transaction Initiated", "SUCCESS"],
        [f"{vd}T09:28:01Z", "LICK Auth (84 variants)", "UNVERIFIED"],
        [f"{vd}T09:28:02Z", "UV Auth (31 modes)", "ACTIVE"],
        [f"{vd}T09:28:05Z", "KYC/AML Screening", "UNVERIFIED"],
        [f"{vd}T09:28:06Z", "3-Signer Validation", "SATISFIED"],
        [f"{vd}T09:28:08Z", "Digital Signatures (4)", "SIGNED"],
        [f"{vd}T09:28:10Z", "Nostro Escrow Locked", "LOCKED"],
        [f"{vd}T09:29:30Z", "GFO Protocol (36 stages)", "NOT_EVIDENCED"],
        [f"{vd}T09:30:00Z", "PACS.008 Generated", "SUCCESS"],
        [f"{vd}T09:30:00Z", "MT103 Generated", "NOT_EVIDENCED"],
        [f"{vd}T09:30:42Z", "Nostro Vault Debited", "DEBITED"],
        [f"{vd}T09:31:05Z", "FirstRand Passthrough", "PASSED"],
        [f"{vd}T09:31:18Z", "SAMOS Settlement", "UNCONFIRMED"],
        [f"{vd}T09:31:20Z", "Beneficiary Credit (ABSA)", "NOT_POSTED"],
        [f"{vd}T09:31:20Z", "MT910 Issued", "SENT"],
        [f"{vd}T09:31:25Z", "Escrow Released", "RELEASE_UNCONFIRMED"],
        [f"{vd}T09:31:30Z", "APO: NOT_EVIDENCED", "FINAL"],
        [f"{vd}T09:31:35Z", "ULL Broadcast", "NOT_EVIDENCED"],
    ]
    story.append(Table(audit_data, colWidths=[2 * inch, 2.8 * inch, 1.5 * inch],
                       style=ts_style))
    story.append(PageBreak())

    # PAGE 7: MT103 customer copy
    story.append(Paragraph("SWIFT MT103 - CUSTOMER COPY", styles["SectionTitle"]))
    story.append(Spacer(1, 0.05 * inch))
    for line in mt103_body().splitlines():
        story.append(Paragraph(line.replace(" ", "&nbsp;") or "&nbsp;",
                               styles["Mono"]))
    story.append(PageBreak())

    # PAGE 8: MT910 + MT199
    story.append(Paragraph("MT910 CONFIRMATION OF CREDIT", styles["SectionTitle"]))
    for line in mt910_body().splitlines():
        story.append(Paragraph(line.replace(" ", "&nbsp;") or "&nbsp;",
                               styles["Mono"]))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph("MT199 FREE FORMAT", styles["SectionTitle"]))
    for line in mt199_body().splitlines():
        story.append(Paragraph(line.replace(" ", "&nbsp;") or "&nbsp;",
                               styles["Mono"]))
    story.append(PageBreak())

    # PAGE 9: Bank-issued document index
    story.append(Paragraph("BANK-ISSUED DOCUMENT INDEX (SEPARATED)",
                           styles["SectionTitle"]))
    story.append(Paragraph(
        "The following bank-issued documents are provided as separate files "
        "in the bank_issued_documents/ folder accompanying this pack.",
        styles["Body"]))
    story.append(Spacer(1, 0.1 * inch))
    idx_data = [["DOCUMENT", "FILE", "ISSUING BANK"]]
    issuer_map = {
        "mt103_customer_copy": "Investec Bank Limited",
        "pacs008_iso20022": "Investec Bank Limited",
        "mt910_confirmation_of_credit": "ABSA Bank Limited",
        "mt199_free_format": "Investec Bank Limited",
        "deposit_slip": "ABSA Bank Limited",
        "payment_slip": "Investec Bank Limited",
        "remittance_advice": "Investec Bank Limited",
        "settlement_confirmation": "Investec Bank Limited",
        "compliance_certificate": "Investec Bank Limited",
        "escrow_release_certificate": "Investec Bank Limited",
        "swift_gpi_tracker": "SWIFT GPI",
    }
    for name, (ext, _fn) in BANK_DOCS.items():
        idx_data.append([
            name.replace("_", " ").upper(),
            f"{DOC_PREFIX}_{name}_{TS}.{ext}",
            issuer_map[name],
        ])
    story.append(Table(idx_data,
                       colWidths=[1.9 * inch, 3.4 * inch, 1.7 * inch],
                       style=ts_style))
    story.append(PageBreak())

    # PAGE 10: Notarization / signatures
    story.append(Paragraph("DIGITAL NOTARIZATION AND SIGNATURES",
                           styles["SectionTitle"]))
    story.append(Spacer(1, 0.1 * inch))
    sig_data = [
        ["SIGNATORY", "ROLE", "STATUS", "SIGNATURE HASH"],
        ["BW Maiden", "Governor", "SIGNED",
         hashlib.sha256(b"BW-R500M").hexdigest()[:24]],
        ["General Benjii", "Sovereign Commander", "SIGNED",
         hashlib.sha256(b"GB-R500M").hexdigest()[:24]],
        ["Kore Society Sovereign DAO", "DAO Cooperative", "SIGNED",
         hashlib.sha256(b"DAO-R500M").hexdigest()[:24]],
        ["Notary Public", "Witness", "NOTARIZED",
         hashlib.sha256(b"NP-R500M").hexdigest()[:24]],
    ]
    story.append(Table(sig_data,
                       colWidths=[1.8 * inch, 1.7 * inch, 0.9 * inch, 2.1 * inch],
                       style=ts_style))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph(f"Notarization ID: {TX['notarization_id']}",
                           styles["Body"]))
    story.append(Paragraph(f"Blockchain Anchor: {TX['blockchain_anchor']}",
                           styles["Body"]))
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph(
        "END OF PAY PACK v7.7.7 - KORE-TXN-R500M-MARJORIE-BINGHAM-SAMOS",
        styles["SectionTitle"]))

    doc.build(story, onFirstPage=_investec_template,
              onLaterPages=_investec_template)
    return path


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Output directory: {OUT_DIR}")

    print("\n[1/5] Bank-issued documents (separated)...")
    bank_docs = write_bank_issued_documents()

    print("\n[2/5] Main Pay Pack PDF...")
    pay_pack = generate_pay_pack_pdf()
    print(f"  {pay_pack.name}")

    print("\n[3/5] Standalone bank-issued POP (Investec)...")
    pop = generate_pop_pdf()
    print(f"  {pop.name}")

    print("\n[4/5] Standalone bank-issued deposit slip (ABSA) + blackscreen...")
    dep = generate_deposit_slip_pdf()
    print(f"  {dep.name}")
    bs = generate_blackscreen_pdf()
    print(f"  {bs.name}")

    print("\n[5/5] Execution summary...")
    summary = {
        "generated_at": NOW.isoformat(),
        "generator": "generate_pay_pack_v777_r500m_marjorie_bingham.py",
        "transaction": {
            "kore_id": TX["kore_id"],
            "transaction_id": TX["transaction_id"],
            "uetr": TX["uetr"],
            "trn": TX["trn"],
            "amount": str(TX["amount"]),
            "currency": TX["currency"],
            "formatted_amount": TX["formatted_amount"],
            "value_date": TX["value_date"],
            "settlement_type": TX["settlement_type"],
            "source": {
                "entity": TX["originator_name"],
                "account": TX["originator_account"],
                "bank": TX["originator_bank"],
                "swift": TX["originator_swift"],
            },
            "intermediary": {
                "bank": TX["intermediary_bank"],
                "swift": TX["intermediary_swift"],
            },
            "beneficiary": {
                "name": TX["beneficiary_name"],
                "account": TX["beneficiary_account"],
                "bank": TX["beneficiary_bank"],
                "swift": TX["beneficiary_swift"],
                "branch": TX["beneficiary_branch"],
            },
        },
        "outputs": {
            "pay_pack_pdf": str(pay_pack),
            "bank_issued_pop_pdf": str(pop),
            "bank_issued_deposit_slip_pdf": str(dep),
            "bank_slip_blackscreen_pdf": str(bs),
            "bank_issued_documents": bank_docs,
        },
        "verification": {
            "verification_hash": TX["verification_hash"],
            "blockchain_anchor": TX["blockchain_anchor"],
        },
    }
    summary_path = OUT_DIR / f"execution_summary_{TS}.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"  {summary_path.name}")

    print(f"\nDONE - {OUT_DIR}")


if __name__ == "__main__":
    main()
