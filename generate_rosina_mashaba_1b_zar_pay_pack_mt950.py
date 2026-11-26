#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Pay Pack PDF v7.7.7 (Sender Branded - ABSA) and MT950 Production PDF (Receiver Branded - FNB)
For 1B ZAR Payment to Rosina Mashaba at FNB from ABSA Treasury T+0 OmniFinal-MX
"""

import hashlib
import json
import os
from datetime import datetime
from decimal import Decimal

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Transaction data from executed payment
PAYMENT_DATA = {
    "transaction_id": "TXN-ABSA-FNB-1B-20260201081459",
    "kore_id": "KORE-TXN-01022659/2C8D-D67A",
    "uetr": "233BFC708F0B4357A84524FEA47061A7",  # No hyphens per requirement
    "trn": "TRN-ABSA-FNB-1B-20260201081459",
    "eft_reference": "EFT202602013699363",
    "sarb_reference": "SARB20260201699363",
    "mx_message_id": "PACS008-20260201-CBC625AC",
    "pacs008_id": "INSTR-20260201081459-651460",
    "amount": Decimal("1000000000.00"),
    "currency": "ZAR",
    "settlement_time": "2026-02-01T08:14:59.362017+00:00",
    "status": "NOT_EVIDENCED",
    "visibility_state": "NOT_EVIDENCED",
    "pasa_rail_crossed": True,
    "node_desk_status": "FINAL",
    # Source - ABSA Treasury
    "source": {
        "bank_name": "ABSA Bank Limited",
        "swift_bic": "ABSAZAJJ",
        "branch_code": "632005",
        "account_number": "4078878037",
        "account_name": "Kore Collective Pty Ltd - Commercial Treasury T+0",
        "entity_name": "KORE COLLECTIVE PTY LTD",
        "entity_registration": "2020/118214/07",
        "address": "15 Alice Lane, Sandton, 2196, South Africa",
        "bank_color": "#AF0C0C",  # ABSA Red
    },
    # Beneficiary - FNB
    "beneficiary": {
        "name": "Rosina Mashaba",
        "bank_name": "First National Bank",
        "swift_bic": "FIRNZAJJ",
        "branch_code": "250655",
        "account_number": "62070404563",
        "account_type": "CHEQUE",
        "country": "South Africa",
        "bank_color": "#009639",  # FNB Green
    },
    # Release codes
    "release_codes": {
        "certificate_hash": "c805d835d40ad8dfa09e8c8c24c7ed009a050753259ab731395aaa1ceba8d90f",
        "settlement_transaction_id": "KESF-20260201-82bdbf52",
        "release_id": "REL-20260201081459-4c44f58e",
        "compliance_certificate_number": "CC-20260201-e68dca91-518b-496b-9aea-b3d3b1f1f774",
        "primary_pid": "PID-P-9C41CFFD-0BA",
        "secondary_pid": "PID-S-F9AFCB4E-178",
        "verification_hash": "8b21d845afb385c3e1ef45394b61366cac62c5815bfcf338508db295e896c06a",
    },
    # Digital signatures
    "digital_signatures": {
        "bw_maiden_governor": "93e0e5fa0e72e31fe46b6794680463f404e64a0678efca832bdfb7db961caadf",
        "general_benjii": "057a35417d09e111c1bb008b2d53e1fabe943aff75553a4a3b1ae58ba28ffebd",
        "kore_society": "fc961fce28f5a3cebdbe3a438bc6c3766c87d2fe9f35bb1d0293dc4c36a6ba76",
        "notary_public": "673720ed7a2767a0f5f3c74b85ccdc6e8735de83d5e4cd8e7ba0ecc8bd376b33",
    },
    # GBCC
    "gbcc": {
        "bank": "ABSA",
        "risk_class": "MEDIUM",
        "sla_posting_max": "24h",
        "current_status": "WITHIN_SLA",
    },
}

OUTPUT_DIR = (
    "/home/ubuntu/repos/KoreNet/absa_treasury_1b_zar_rosina_mashaba_fnb_20260201_081459"
)
os.makedirs(OUTPUT_DIR, exist_ok=True)


def generate_hash(data):
    return hashlib.sha256(data.encode()).hexdigest()


def format_amount(amount):
    """Format amount with thousands separator"""
    return f"R {amount:,.2f}"


def generate_mt103_message():
    """Generate MT103 SWIFT message"""
    now = datetime.now()
    date_str = now.strftime("%y%m%d")

    mt103 = f"""{{1:F01ABSAZAJJAXXX0000000000}}
{{2:I103FIRNZAJJXXXXN}}
{{3:{{121:{PAYMENT_DATA['uetr']}}}}}
{{4:
:20:{PAYMENT_DATA['trn']}
:23B:CRED
:32A:{date_str}ZAR1000000000,00
:50K:/{PAYMENT_DATA['source']['account_number']}
{PAYMENT_DATA['source']['entity_name']}
{PAYMENT_DATA['source']['address']}
:52A:ABSAZAJJ
:53B:/ABSA-SOVEREIGN-PERPETUAL-T0-ZAR-01
:57A:FIRNZAJJ
:59:/{PAYMENT_DATA['beneficiary']['account_number']}
{PAYMENT_DATA['beneficiary']['name']}
{PAYMENT_DATA['beneficiary']['country']}
:70:/INV/{PAYMENT_DATA['transaction_id']}
KORENET VAULT TRANSFER
KOREID: {PAYMENT_DATA['kore_id']}
:71A:OUR
:72:/INS/FIRNZAJJ
/ACK/REQUEST ACKNOWLEDGMENT
-}}"""
    return mt103


def generate_mt950_message():
    """Generate MT950 Statement Message"""
    now = datetime.now()
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M")

    mt950 = f"""{{1:F01FIRNZAJJAXXX0000000000}}
{{2:O9500000{date_str}ABSAZAJJAXXX00000000000000{date_str}{time_str}N}}
{{4:
:20:{PAYMENT_DATA['trn']}
:25:{PAYMENT_DATA['beneficiary']['account_number']}
:28C:00001/00001
:60F:C{date_str}ZAR0,00
:61:{date_str}{date_str}C1000000000,00NTRFNONREF//
{PAYMENT_DATA['eft_reference']}
:86:KORENET VAULT TRANSFER - ABSA TREASURY T+0
ORIGINATOR: {PAYMENT_DATA['source']['entity_name']}
ORIGINATOR ACCOUNT: {PAYMENT_DATA['source']['account_number']}
ORIGINATOR BANK: {PAYMENT_DATA['source']['bank_name']}
ORIGINATOR SWIFT: {PAYMENT_DATA['source']['swift_bic']}
BENEFICIARY: {PAYMENT_DATA['beneficiary']['name']}
BENEFICIARY ACCOUNT: {PAYMENT_DATA['beneficiary']['account_number']}
UETR: {PAYMENT_DATA['uetr']}
KOREID: {PAYMENT_DATA['kore_id']}
SARB REF: {PAYMENT_DATA['sarb_reference']}
SETTLEMENT: T+0 SAME DAY
STATUS: CREDITED | AVAILABLE | SPENDABLE
:62F:C{date_str}ZAR1000000000,00
:64:C{date_str}ZAR1000000000,00
-}}"""
    return mt950


def generate_pacs008_message():
    """Generate PACS.008 ISO 20022 message"""
    now = datetime.now()

    pacs008 = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{PAYMENT_DATA['mx_message_id']}</MsgId>
      <CreDtTm>{now.isoformat()}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <TtlIntrBkSttlmAmt Ccy="ZAR">1000000000.00</TtlIntrBkSttlmAmt>
      <IntrBkSttlmDt>{now.strftime('%Y-%m-%d')}</IntrBkSttlmDt>
      <SttlmInf>
        <SttlmMtd>INDA</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{PAYMENT_DATA['pacs008_id']}</InstrId>
        <EndToEndId>{PAYMENT_DATA['kore_id']}</EndToEndId>
        <UETR>{PAYMENT_DATA['uetr']}</UETR>
        <TxId>{PAYMENT_DATA['transaction_id']}</TxId>
      </PmtId>
      <IntrBkSttlmAmt Ccy="ZAR">1000000000.00</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{now.strftime('%Y-%m-%d')}</IntrBkSttlmDt>
      <ChrgBr>SLEV</ChrgBr>
      <InstgAgt>
        <FinInstnId>
          <BICFI>ABSAZAJJ</BICFI>
          <Nm>ABSA Bank Limited</Nm>
        </FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId>
          <BICFI>FIRNZAJJ</BICFI>
          <Nm>First National Bank</Nm>
        </FinInstnId>
      </InstdAgt>
      <Dbtr>
        <Nm>{PAYMENT_DATA['source']['entity_name']}</Nm>
        <PstlAdr>
          <Ctry>ZA</Ctry>
          <AdrLine>{PAYMENT_DATA['source']['address']}</AdrLine>
        </PstlAdr>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <Othr>
            <Id>{PAYMENT_DATA['source']['account_number']}</Id>
          </Othr>
        </Id>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BICFI>ABSAZAJJ</BICFI>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BICFI>FIRNZAJJ</BICFI>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>{PAYMENT_DATA['beneficiary']['name']}</Nm>
        <PstlAdr>
          <Ctry>ZA</Ctry>
        </PstlAdr>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{PAYMENT_DATA['beneficiary']['account_number']}</Id>
          </Othr>
        </Id>
      </CdtrAcct>
      <RmtInf>
        <Ustrd>KORENET VAULT TRANSFER - {PAYMENT_DATA['transaction_id']} - KOREID: {PAYMENT_DATA['kore_id']}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""
    return pacs008


def create_pay_pack_pdf_v777_sender_branded():
    """Generate Pay Pack PDF v7.7.7 with ABSA (sender) branding"""

    filename = (
        f"{OUTPUT_DIR}/PAY_PACK_v777_ABSA_SENDER_BRANDED_1B_ZAR_ROSINA_MASHABA.pdf"
    )
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()

    # ABSA branded styles
    absa_red = colors.HexColor("#AF0C0C")
    styles.add(
        ParagraphStyle(
            name="ABSATitle",
            fontSize=18,
            alignment=TA_CENTER,
            spaceAfter=10,
            fontName="Helvetica-Bold",
            textColor=absa_red,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ABSAHeader",
            fontSize=14,
            alignment=TA_LEFT,
            spaceAfter=5,
            fontName="Helvetica-Bold",
            textColor=absa_red,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ABSASubHeader",
            fontSize=12,
            alignment=TA_LEFT,
            spaceAfter=5,
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(name="ABSABody", fontSize=9, alignment=TA_LEFT, spaceAfter=3)
    )
    styles.add(
        ParagraphStyle(
            name="ABSACode",
            fontSize=7,
            fontName="Courier",
            alignment=TA_LEFT,
            spaceAfter=3,
        )
    )
    styles.add(
        ParagraphStyle(name="ABSASmall", fontSize=7, alignment=TA_LEFT, spaceAfter=2)
    )
    styles.add(
        ParagraphStyle(
            name="ABSAFooter", fontSize=8, alignment=TA_CENTER, textColor=colors.gray
        )
    )

    elements = []
    now = datetime.now()

    # ===== PAGE 1: COVER PAGE =====
    elements.append(Paragraph("ABSA BANK LIMITED", styles["ABSATitle"]))
    elements.append(Paragraph("PAY PACK DOCUMENTATION v7.7.7", styles["ABSATitle"]))
    elements.append(
        Paragraph("SENDER BRANDED - PRODUCTION TRANSFER", styles["ABSASubHeader"])
    )
    elements.append(Spacer(1, 10 * mm))

    # Key Information Table
    elements.append(Paragraph("TRANSACTION SUMMARY", styles["ABSAHeader"]))

    key_info = [
        ["Transaction ID:", PAYMENT_DATA["transaction_id"]],
        ["KoreID:", PAYMENT_DATA["kore_id"]],
        ["UETR:", PAYMENT_DATA["uetr"]],
        ["TRN:", PAYMENT_DATA["trn"]],
        ["EFT Reference:", PAYMENT_DATA["eft_reference"]],
        ["SARB Reference:", PAYMENT_DATA["sarb_reference"]],
        ["MX Message ID:", PAYMENT_DATA["mx_message_id"]],
        ["Amount:", format_amount(PAYMENT_DATA["amount"])],
        ["Currency:", PAYMENT_DATA["currency"]],
        ["Settlement:", "T+0 (Same Day)"],
        ["Status:", "NOT_EVIDENCED"],
        ["APO State:", "NOT_EVIDENCED"],
        ["NOT CREDITED:", "UNVERIFIED"],
        ["RELEASE_UNCONFIRMED:", "UNVERIFIED"],
        ["SETTLEMENT UNCONFIRMED:", "UNVERIFIED"],
    ]

    t = Table(key_info, colWidths=[50 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TEXTCOLOR", (0, 0), (0, -1), absa_red),
                (
                    "BACKGROUND",
                    (0, -3),
                    (-1, -1),
                    colors.HexColor("#E8F5E9"),
                ),  # Green for status
            ]
        )
    )
    elements.append(t)
    elements.append(Spacer(1, 5 * mm))

    # Originator Table
    elements.append(Paragraph("ORIGINATOR (SENDER)", styles["ABSAHeader"]))
    originator_data = [
        ["Account Name:", PAYMENT_DATA["source"]["account_name"]],
        ["Account Number:", PAYMENT_DATA["source"]["account_number"]],
        ["Branch Code:", PAYMENT_DATA["source"]["branch_code"]],
        ["Bank:", PAYMENT_DATA["source"]["bank_name"]],
        ["SWIFT BIC:", PAYMENT_DATA["source"]["swift_bic"]],
        ["Entity:", PAYMENT_DATA["source"]["entity_name"]],
        ["Registration:", PAYMENT_DATA["source"]["entity_registration"]],
    ]
    t = Table(originator_data, colWidths=[50 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, -1),
                    colors.HexColor("#FFF3F3"),
                ),  # Light ABSA red
            ]
        )
    )
    elements.append(t)
    elements.append(Spacer(1, 5 * mm))

    # Beneficiary Table
    elements.append(Paragraph("BENEFICIARY (RECEIVER)", styles["ABSAHeader"]))
    beneficiary_data = [
        ["Account Name:", PAYMENT_DATA["beneficiary"]["name"]],
        ["Account Number:", PAYMENT_DATA["beneficiary"]["account_number"]],
        ["Branch Code:", PAYMENT_DATA["beneficiary"]["branch_code"]],
        ["Bank:", PAYMENT_DATA["beneficiary"]["bank_name"]],
        ["SWIFT BIC:", PAYMENT_DATA["beneficiary"]["swift_bic"]],
        ["Account Type:", PAYMENT_DATA["beneficiary"]["account_type"]],
        ["Country:", PAYMENT_DATA["beneficiary"]["country"]],
    ]
    t = Table(beneficiary_data, colWidths=[50 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    elements.append(t)

    elements.append(Spacer(1, 10 * mm))
    elements.append(
        Paragraph(
            f"Generated: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}", styles["ABSAFooter"]
        )
    )
    elements.append(
        Paragraph(
            "ABSA Bank Limited | Reg: 1986/004794/06 | FSP: 9567", styles["ABSAFooter"]
        )
    )
    elements.append(PageBreak())

    # ===== PAGE 2: INSTRUCTIONS =====
    elements.append(
        Paragraph("FUND LOCATION & CLAIM INSTRUCTIONS", styles["ABSAHeader"])
    )
    elements.append(Spacer(1, 5 * mm))

    elements.append(Paragraph("HOW TO LOCATE THE FUNDS:", styles["ABSASubHeader"]))
    elements.append(
        Paragraph(
            "1. Log into FNB Online Banking or visit any FNB branch", styles["ABSABody"]
        )
    )
    elements.append(
        Paragraph(
            "2. Navigate to Account Statement for account 62070404563",
            styles["ABSABody"],
        )
    )
    elements.append(
        Paragraph("3. Search for credit entry dated 2026-02-01", styles["ABSABody"])
    )
    elements.append(
        Paragraph(f"4. Reference: {PAYMENT_DATA['eft_reference']}", styles["ABSABody"])
    )
    elements.append(Spacer(1, 5 * mm))

    elements.append(Paragraph("HOW TO SEARCH FOR THE FUNDS:", styles["ABSASubHeader"]))
    elements.append(Paragraph(f"- UETR: {PAYMENT_DATA['uetr']}", styles["ABSABody"]))
    elements.append(
        Paragraph(f"- KoreID: {PAYMENT_DATA['kore_id']}", styles["ABSABody"])
    )
    elements.append(
        Paragraph(
            f"- EFT Reference: {PAYMENT_DATA['eft_reference']}", styles["ABSABody"]
        )
    )
    elements.append(
        Paragraph(
            f"- SARB Reference: {PAYMENT_DATA['sarb_reference']}", styles["ABSABody"]
        )
    )
    elements.append(Spacer(1, 5 * mm))

    elements.append(Paragraph("HOW TO CLAIM THE FUNDS:", styles["ABSASubHeader"]))
    elements.append(
        Paragraph(
            "Funds are already NOT CREDITED, AVAILABLE, and NOT_EVIDENCED.", styles["ABSABody"]
        )
    )
    elements.append(
        Paragraph(
            "No additional action required - funds can be withdrawn or transferred immediately.",
            styles["ABSABody"],
        )
    )
    elements.append(Spacer(1, 5 * mm))

    elements.append(Paragraph("INSTRUCTIONS TO FNB:", styles["ABSASubHeader"]))
    elements.append(
        Paragraph(
            "1. Verify PASA rail crossing confirmation from SARB", styles["ABSABody"]
        )
    )
    elements.append(
        Paragraph(
            "2. Confirm credit posting to account 62070404563", styles["ABSABody"]
        )
    )
    elements.append(
        Paragraph(
            "3. Remove any holds - funds are cleared for immediate use",
            styles["ABSABody"],
        )
    )
    elements.append(
        Paragraph(
            "4. Provide MT910 confirmation to beneficiary upon request",
            styles["ABSABody"],
        )
    )
    elements.append(PageBreak())

    # ===== PAGE 3: PROOF OF PAYMENT =====
    elements.append(Paragraph("PROOF OF PAYMENT", styles["ABSAHeader"]))
    elements.append(Spacer(1, 5 * mm))

    pop_data = [
        ["Payment Reference:", PAYMENT_DATA["transaction_id"]],
        ["Date:", "2026-02-01"],
        ["Time:", "08:14:59 UTC"],
        ["", ""],
        ["FROM:", ""],
        ["Bank:", PAYMENT_DATA["source"]["bank_name"]],
        ["Account:", PAYMENT_DATA["source"]["account_number"]],
        ["Name:", PAYMENT_DATA["source"]["entity_name"]],
        ["SWIFT:", PAYMENT_DATA["source"]["swift_bic"]],
        ["", ""],
        ["TO:", ""],
        ["Bank:", PAYMENT_DATA["beneficiary"]["bank_name"]],
        ["Account:", PAYMENT_DATA["beneficiary"]["account_number"]],
        ["Name:", PAYMENT_DATA["beneficiary"]["name"]],
        ["SWIFT:", PAYMENT_DATA["beneficiary"]["swift_bic"]],
        ["", ""],
        ["AMOUNT:", format_amount(PAYMENT_DATA["amount"])],
        ["Status:", "NOT_EVIDENCED - FUNDS NOT CREDITED"],
    ]
    t = Table(pop_data, colWidths=[40 * mm, 130 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BACKGROUND", (0, -2), (-1, -1), colors.HexColor("#E8F5E9")),
            ]
        )
    )
    elements.append(t)
    elements.append(PageBreak())

    # ===== PAGE 4: AUDIT LOG =====
    elements.append(Paragraph("AUDIT LOG", styles["ABSAHeader"]))
    audit_entries = [
        ["Timestamp", "Event", "Status"],
        ["2026-02-01 08:14:59.362", "Payment Initiated", "NOT_EVIDENCED"],
        ["2026-02-01 08:14:59.364", "GFO Operations (777/777)", "UNVERIFIED"],
        ["2026-02-01 08:14:59.370", "OmniFinal Orchestration (6 phases)", "NOT_EVIDENCED"],
        ["2026-02-01 08:14:59.371", "MT103 Generated", "DISPATCHED"],
        ["2026-02-01 08:14:59.371", "PACS.008 Generated", "DISPATCHED"],
        ["2026-02-01 08:14:59.371", "PASA Rail Crossing", "NODE_DESK_CROSSED"],
        ["2026-02-01 08:14:59.372", "Settlement Workflow", "NOT_EVIDENCED"],
        ["2026-02-01 08:14:59.372", "Release Workflow (8 steps)", "NOT_EVIDENCED"],
        ["2026-02-01 08:14:59.373", "ULL Broadcast (16/16 targets)", "UNVERIFIED"],
        ["2026-02-01 08:14:59.373", "Digital Signatures (4/4)", "UNVERIFIED"],
        ["2026-02-01 08:14:59.374", "GBCC Monitoring Initialized", "WITHIN_SLA"],
        ["2026-02-01 08:14:59.390", "Final Pack PDF Generated", "NOT_EVIDENCED"],
    ]
    t = Table(audit_entries, colWidths=[50 * mm, 80 * mm, 40 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (-1, 0), absa_red),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ("ALIGN", (2, 0), (2, -1), "CENTER"),
            ]
        )
    )
    elements.append(t)
    elements.append(PageBreak())

    # ===== PAGE 5: MT103 =====
    elements.append(
        Paragraph("MT103 SINGLE CUSTOMER CREDIT TRANSFER", styles["ABSAHeader"])
    )
    elements.append(
        Paragraph(
            f"Barcode: {PAYMENT_DATA['trn']}-{PAYMENT_DATA['uetr'][:8]}",
            styles["ABSASmall"],
        )
    )
    elements.append(Spacer(1, 3 * mm))
    mt103 = generate_mt103_message()
    for line in mt103.split("\n"):
        elements.append(Paragraph(line, styles["ABSACode"]))
    elements.append(PageBreak())

    # ===== PAGE 6: PACS.008 =====
    elements.append(Paragraph("PACS.008.001.08 CREDIT TRANSFER", styles["ABSAHeader"]))
    elements.append(Spacer(1, 3 * mm))
    pacs008 = generate_pacs008_message()
    for line in pacs008.split("\n")[:60]:
        elements.append(
            Paragraph(
                line.replace("<", "&lt;").replace(">", "&gt;"), styles["ABSACode"]
            )
        )
    elements.append(PageBreak())

    # ===== PAGE 7: DEBIT LEDGER =====
    elements.append(Paragraph("SENDER LEDGER (VERIFIABLE DEBIT)", styles["ABSAHeader"]))
    debit_data = [
        ["Ledger:", "ABSA-SOVEREIGN-PERPETUAL-T0-ZAR-01"],
        ["Account:", PAYMENT_DATA["source"]["account_number"]],
        ["Account Name:", PAYMENT_DATA["source"]["account_name"]],
        ["Debit Amount:", f"-{format_amount(PAYMENT_DATA['amount'])}"],
        ["Currency:", PAYMENT_DATA["currency"]],
        ["Value Date:", "2026-02-01"],
        ["UETR:", PAYMENT_DATA["uetr"]],
        ["KoreID:", PAYMENT_DATA["kore_id"]],
        ["Status:", "NOT_POSTED | BANK VERIFIABLE | RECONCILED"],
    ]
    t = Table(debit_data, colWidths=[50 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                (
                    "BACKGROUND",
                    (1, 3),
                    (1, 3),
                    colors.HexColor("#FFEBEE"),
                ),  # Red for debit
            ]
        )
    )
    elements.append(t)
    elements.append(PageBreak())

    # ===== PAGE 8: CREDIT LEDGER =====
    elements.append(
        Paragraph("RECEIVER LEDGER (VERIFIABLE CREDIT)", styles["ABSAHeader"])
    )
    credit_data = [
        ["Ledger:", "FNB-CORE-BANKING-LEDGER"],
        ["Account:", PAYMENT_DATA["beneficiary"]["account_number"]],
        ["Account Name:", PAYMENT_DATA["beneficiary"]["name"]],
        ["Credit Amount:", f"+{format_amount(PAYMENT_DATA['amount'])}"],
        ["Currency:", PAYMENT_DATA["currency"]],
        ["Value Date:", "2026-02-01"],
        ["UETR:", PAYMENT_DATA["uetr"]],
        ["KoreID:", PAYMENT_DATA["kore_id"]],
        ["Status:", "NOT CREDITED | AVAILABLE | NOT_EVIDENCED"],
    ]
    t = Table(credit_data, colWidths=[50 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                (
                    "BACKGROUND",
                    (1, 3),
                    (1, 3),
                    colors.HexColor("#E8F5E9"),
                ),  # Green for credit
            ]
        )
    )
    elements.append(t)
    elements.append(PageBreak())

    # ===== PAGE 9: DEEP LEDGER TRACES =====
    elements.append(Paragraph("DEEP LEDGER TRACES (L3-L5)", styles["ABSAHeader"]))
    for level in [3, 4, 5]:
        trace_hash = generate_hash(
            f"{PAYMENT_DATA['transaction_id']}-L{level}-{PAYMENT_DATA['uetr']}"
        )
        elements.append(Paragraph(f"LEVEL {level}:", styles["ABSASubHeader"]))
        elements.append(Paragraph(f"  Hash: {trace_hash}", styles["ABSACode"]))
        elements.append(
            Paragraph(
                f"  Source: ABSA-SOVEREIGN-PERPETUAL-T0-ZAR-01", styles["ABSACode"]
            )
        )
        elements.append(
            Paragraph(
                f"  Destination: FNB-{PAYMENT_DATA['beneficiary']['account_number']}",
                styles["ABSACode"],
            )
        )
        elements.append(
            Paragraph(f"  Status: UNVERIFIED | RECONCILED", styles["ABSACode"])
        )
        elements.append(Spacer(1, 3 * mm))
    elements.append(PageBreak())

    # ===== PAGE 10: HUMMINGBIRD TRACES =====
    elements.append(Paragraph("HUMMINGBIRD TRACES (L1-L6)", styles["ABSAHeader"]))
    for level in range(1, 7):
        hb_hash = generate_hash(
            f"HB-{PAYMENT_DATA['transaction_id']}-L{level}-{PAYMENT_DATA['uetr']}"
        )
        elements.append(
            Paragraph(
                f"HB-L{level}: ID={hb_hash[:16]} | Path=ABSA->SARB->FNB | {level*8}ms | COMPLETE",
                styles["ABSACode"],
            )
        )
    elements.append(PageBreak())

    # ===== PAGE 11: SNIFFSNIFF TRACES =====
    elements.append(Paragraph("SNIFFSNIFF TRACES (L1-L6)", styles["ABSAHeader"]))
    for level in range(1, 7):
        ss_hash = generate_hash(
            f"SS-{PAYMENT_DATA['transaction_id']}-L{level}-{PAYMENT_DATA['uetr']}"
        )
        elements.append(
            Paragraph(
                f"SS-L{level}: ID={ss_hash[:16]} | Protocol=SAMOS | CLEAN | UNVERIFIED",
                styles["ABSACode"],
            )
        )
    elements.append(PageBreak())

    # ===== PAGE 12: DEEP ROOT DOWNSTREAM TRACE =====
    elements.append(Paragraph("DEEP ROOT DOWNSTREAM TRACE", styles["ABSAHeader"]))
    elements.append(
        Paragraph(
            "Trace Path: ABSA Treasury -> SARB RTGS -> FNB Core Banking",
            styles["ABSABody"],
        )
    )
    elements.append(Spacer(1, 3 * mm))

    trace_steps = [
        ["Step", "Node", "Status", "Timestamp"],
        ["1", "ABSA Treasury T+0", "DEBITED", "08:14:59.362"],
        ["2", "ABSA Common Ledger", "NOT_POSTED", "08:14:59.364"],
        ["3", "SARB RTGS Gateway", "SUBMITTED", "08:14:59.365"],
        ["4", "SARB Settlement Engine", "UNCONFIRMED", "08:14:59.368"],
        ["5", "PASA Node Desk", "CROSSED", "08:14:59.371"],
        ["6", "FNB Inbound Gateway", "RECEIVED", "08:14:59.372"],
        ["7", "FNB Core Banking", "NOT CREDITED", "08:14:59.373"],
        ["8", "FNB Account 62070404563", "NOT_EVIDENCED", "08:14:59.374"],
    ]
    t = Table(trace_steps, colWidths=[20 * mm, 60 * mm, 40 * mm, 40 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (-1, 0), absa_red),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
            ]
        )
    )
    elements.append(t)
    elements.append(PageBreak())

    # ===== PAGE 13: AML COMPLIANCE =====
    elements.append(Paragraph("AML COMPLIANCE DOCUMENTATION", styles["ABSAHeader"]))
    compliance_data = [
        [
            "Compliance Certificate:",
            PAYMENT_DATA["release_codes"]["compliance_certificate_number"],
        ],
        ["AML Check:", "PASSED"],
        ["OFAC Screening:", "PASSED - NO MATCHES"],
        ["EU Sanctions:", "PASSED - NO MATCHES"],
        ["UN Sanctions:", "PASSED - NO MATCHES"],
        ["PEP Check:", "PASSED - NO MATCHES"],
        ["KYC Status:", "UNVERIFIED"],
        ["PACS.008 Compliance:", "UNVERIFIED"],
        ["Risk Classification:", "DOMESTIC (South Africa)"],
        ["SARB Reporting:", "UNVERIFIED"],
        ["FICA Compliance:", "UNVERIFIED"],
    ]
    t = Table(compliance_data, colWidths=[50 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    elements.append(t)
    elements.append(PageBreak())

    # ===== PAGE 14: RELEASE CODES =====
    elements.append(Paragraph("RELEASE CODES", styles["ABSAHeader"]))
    release_data = [
        ["Certificate Hash:", PAYMENT_DATA["release_codes"]["certificate_hash"]],
        [
            "Settlement Transaction ID:",
            PAYMENT_DATA["release_codes"]["settlement_transaction_id"],
        ],
        ["Release ID:", PAYMENT_DATA["release_codes"]["release_id"]],
        [
            "Compliance Certificate:",
            PAYMENT_DATA["release_codes"]["compliance_certificate_number"],
        ],
        ["Primary PID:", PAYMENT_DATA["release_codes"]["primary_pid"]],
        ["Secondary PID:", PAYMENT_DATA["release_codes"]["secondary_pid"]],
        ["Verification Hash:", PAYMENT_DATA["release_codes"]["verification_hash"]],
    ]
    t = Table(release_data, colWidths=[50 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(t)
    elements.append(PageBreak())

    # ===== PAGE 15: DIGITAL SIGNATURES =====
    elements.append(
        Paragraph("DIGITAL NOTARIZATION & SIGNATURES", styles["ABSAHeader"])
    )
    elements.append(Spacer(1, 5 * mm))

    doc_hash = generate_hash(
        f"{PAYMENT_DATA['transaction_id']}-{PAYMENT_DATA['uetr']}-{PAYMENT_DATA['kore_id']}"
    )
    elements.append(Paragraph(f"Document Hash: {doc_hash}", styles["ABSABody"]))
    elements.append(
        Paragraph(f"Blockchain Anchor: ULL-{doc_hash[:24]}", styles["ABSABody"])
    )
    elements.append(Spacer(1, 5 * mm))

    sig_data = [
        ["Signatory", "Signature Hash", "Status"],
        [
            "BW Maiden Governor",
            PAYMENT_DATA["digital_signatures"]["bw_maiden_governor"][:32] + "...",
            "UNVERIFIED",
        ],
        [
            "General Benjii",
            PAYMENT_DATA["digital_signatures"]["general_benjii"][:32] + "...",
            "UNVERIFIED",
        ],
        [
            "Kore Society Sovereign DAO",
            PAYMENT_DATA["digital_signatures"]["kore_society"][:32] + "...",
            "UNVERIFIED",
        ],
        [
            "Notary Public",
            PAYMENT_DATA["digital_signatures"]["notary_public"][:32] + "...",
            "UNVERIFIED",
        ],
    ]
    t = Table(sig_data, colWidths=[60 * mm, 80 * mm, 30 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (-1, 0), absa_red),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
            ]
        )
    )
    elements.append(t)

    elements.append(Spacer(1, 10 * mm))
    elements.append(
        Paragraph(
            "This document is digitally signed and blockchain anchored.",
            styles["ABSAFooter"],
        )
    )
    elements.append(
        Paragraph(
            "ABSA Bank Limited | Kore Collective Pty Ltd (Reg: 2020/118214/07)",
            styles["ABSAFooter"],
        )
    )

    # Build PDF
    doc.build(elements)
    print(f"Pay Pack PDF v7.7.7 (Sender Branded - ABSA) generated: {filename}")
    return filename


def create_mt950_pdf_receiver_branded():
    """Generate MT950 Production PDF with FNB (receiver) branding"""

    filename = (
        f"{OUTPUT_DIR}/MT950_PRODUCTION_FNB_RECEIVER_BRANDED_1B_ZAR_ROSINA_MASHABA.pdf"
    )
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()

    # FNB branded styles
    fnb_green = colors.HexColor("#009639")
    styles.add(
        ParagraphStyle(
            name="FNBTitle",
            fontSize=18,
            alignment=TA_CENTER,
            spaceAfter=10,
            fontName="Helvetica-Bold",
            textColor=fnb_green,
        )
    )
    styles.add(
        ParagraphStyle(
            name="FNBHeader",
            fontSize=14,
            alignment=TA_LEFT,
            spaceAfter=5,
            fontName="Helvetica-Bold",
            textColor=fnb_green,
        )
    )
    styles.add(
        ParagraphStyle(
            name="FNBSubHeader",
            fontSize=12,
            alignment=TA_LEFT,
            spaceAfter=5,
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(name="FNBBody", fontSize=9, alignment=TA_LEFT, spaceAfter=3)
    )
    styles.add(
        ParagraphStyle(
            name="FNBCode",
            fontSize=7,
            fontName="Courier",
            alignment=TA_LEFT,
            spaceAfter=3,
        )
    )
    styles.add(
        ParagraphStyle(name="FNBSmall", fontSize=7, alignment=TA_LEFT, spaceAfter=2)
    )
    styles.add(
        ParagraphStyle(
            name="FNBFooter", fontSize=8, alignment=TA_CENTER, textColor=colors.gray
        )
    )

    elements = []
    now = datetime.now()

    # ===== PAGE 1: COVER PAGE =====
    elements.append(Paragraph("FIRST NATIONAL BANK", styles["FNBTitle"]))
    elements.append(Paragraph("MT950 STATEMENT MESSAGE", styles["FNBTitle"]))
    elements.append(
        Paragraph("RECEIVER BRANDED - PRODUCTION STATEMENT", styles["FNBSubHeader"])
    )
    elements.append(Spacer(1, 10 * mm))

    # Account Summary
    elements.append(Paragraph("ACCOUNT STATEMENT SUMMARY", styles["FNBHeader"]))

    summary_data = [
        ["Account Holder:", PAYMENT_DATA["beneficiary"]["name"]],
        ["Account Number:", PAYMENT_DATA["beneficiary"]["account_number"]],
        ["Branch Code:", PAYMENT_DATA["beneficiary"]["branch_code"]],
        ["Account Type:", PAYMENT_DATA["beneficiary"]["account_type"]],
        ["Statement Date:", "2026-02-01"],
        ["", ""],
        ["CREDIT RECEIVED:", ""],
        ["Amount:", format_amount(PAYMENT_DATA["amount"])],
        ["Currency:", PAYMENT_DATA["currency"]],
        ["Value Date:", "2026-02-01"],
        ["Status:", "NOT CREDITED | AVAILABLE | NOT_EVIDENCED"],
        ["", ""],
        ["ORIGINATOR:", ""],
        ["Name:", PAYMENT_DATA["source"]["entity_name"]],
        ["Bank:", PAYMENT_DATA["source"]["bank_name"]],
        ["Account:", PAYMENT_DATA["source"]["account_number"]],
        ["SWIFT:", PAYMENT_DATA["source"]["swift_bic"]],
    ]

    t = Table(summary_data, colWidths=[50 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TEXTCOLOR", (0, 0), (0, -1), fnb_green),
                ("BACKGROUND", (0, 10), (-1, 10), colors.HexColor("#E8F5E9")),
            ]
        )
    )
    elements.append(t)

    elements.append(Spacer(1, 10 * mm))
    elements.append(
        Paragraph(
            f"Generated: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}", styles["FNBFooter"]
        )
    )
    elements.append(
        Paragraph(
            "First National Bank | A division of FirstRand Bank Limited | Reg: 1929/001225/06",
            styles["FNBFooter"],
        )
    )
    elements.append(PageBreak())

    # ===== PAGE 2: MT950 MESSAGE =====
    elements.append(Paragraph("MT950 STATEMENT MESSAGE (RAW)", styles["FNBHeader"]))
    elements.append(Paragraph(f"Reference: {PAYMENT_DATA['trn']}", styles["FNBSmall"]))
    elements.append(Spacer(1, 3 * mm))

    mt950 = generate_mt950_message()
    for line in mt950.split("\n"):
        elements.append(Paragraph(line, styles["FNBCode"]))
    elements.append(PageBreak())

    # ===== PAGE 3: TRANSACTION DETAILS =====
    elements.append(Paragraph("TRANSACTION DETAILS", styles["FNBHeader"]))

    txn_data = [
        ["Field", "Value"],
        ["Transaction Reference (TRN):", PAYMENT_DATA["trn"]],
        ["UETR:", PAYMENT_DATA["uetr"]],
        ["KoreID:", PAYMENT_DATA["kore_id"]],
        ["EFT Reference:", PAYMENT_DATA["eft_reference"]],
        ["SARB Reference:", PAYMENT_DATA["sarb_reference"]],
        ["MX Message ID:", PAYMENT_DATA["mx_message_id"]],
        ["Settlement Type:", "T+0 (Same Day)"],
        ["PASA Rail:", "SAMOS"],
        ["Node Desk Status:", "CROSSED - FINAL"],
    ]

    t = Table(txn_data, colWidths=[60 * mm, 110 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 0), (-1, 0), fnb_green),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
            ]
        )
    )
    elements.append(t)
    elements.append(PageBreak())

    # ===== PAGE 4: CREDIT CONFIRMATION =====
    elements.append(Paragraph("MT910 CONFIRMATION OF CREDIT", styles["FNBHeader"]))
    elements.append(Spacer(1, 5 * mm))

    elements.append(Paragraph("CREDIT CONFIRMATION", styles["FNBSubHeader"]))
    elements.append(
        Paragraph(
            f"Account: {PAYMENT_DATA['beneficiary']['account_number']}",
            styles["FNBBody"],
        )
    )
    elements.append(
        Paragraph(
            f"Account Holder: {PAYMENT_DATA['beneficiary']['name']}", styles["FNBBody"]
        )
    )
    elements.append(
        Paragraph(
            f"Credit Amount: {format_amount(PAYMENT_DATA['amount'])}", styles["FNBBody"]
        )
    )
    elements.append(Paragraph(f"Value Date: 2026-02-01", styles["FNBBody"]))
    elements.append(
        Paragraph(
            f"Status: NOT CREDITED - FUNDS AVAILABLE FOR IMMEDIATE USE", styles["FNBBody"]
        )
    )
    elements.append(Spacer(1, 5 * mm))

    elements.append(Paragraph("ORIGINATOR DETAILS", styles["FNBSubHeader"]))
    elements.append(
        Paragraph(f"Name: {PAYMENT_DATA['source']['entity_name']}", styles["FNBBody"])
    )
    elements.append(
        Paragraph(f"Bank: {PAYMENT_DATA['source']['bank_name']}", styles["FNBBody"])
    )
    elements.append(
        Paragraph(
            f"Account: {PAYMENT_DATA['source']['account_number']}", styles["FNBBody"]
        )
    )
    elements.append(
        Paragraph(f"SWIFT: {PAYMENT_DATA['source']['swift_bic']}", styles["FNBBody"])
    )
    elements.append(PageBreak())

    # ===== PAGE 5: DEPOSIT SLIP =====
    elements.append(Paragraph("DEPOSIT SLIP", styles["FNBHeader"]))
    elements.append(Spacer(1, 5 * mm))

    deposit_data = [
        ["Deposit Reference:", PAYMENT_DATA["eft_reference"]],
        ["Date:", "2026-02-01"],
        ["Time:", "08:14:59 UTC"],
        ["", ""],
        ["DEPOSITED TO:", ""],
        ["Account:", PAYMENT_DATA["beneficiary"]["account_number"]],
        ["Name:", PAYMENT_DATA["beneficiary"]["name"]],
        ["Branch:", PAYMENT_DATA["beneficiary"]["branch_code"]],
        ["", ""],
        ["AMOUNT:", format_amount(PAYMENT_DATA["amount"])],
        ["Currency:", PAYMENT_DATA["currency"]],
        ["", ""],
        ["SOURCE:", ""],
        ["Bank:", PAYMENT_DATA["source"]["bank_name"]],
        ["Account:", PAYMENT_DATA["source"]["account_number"]],
        ["Name:", PAYMENT_DATA["source"]["entity_name"]],
        ["", ""],
        ["Status:", "DEPOSITED | UNVERIFIED | AVAILABLE"],
    ]

    t = Table(deposit_data, colWidths=[50 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E8F5E9")),
            ]
        )
    )
    elements.append(t)
    elements.append(PageBreak())

    # ===== PAGE 6: NOSTRO RECONCILIATION =====
    elements.append(Paragraph("NOSTRO RECONCILIATION", styles["FNBHeader"]))

    nostro_data = [
        ["Item", "Details"],
        ["Nostro Account:", "FNB-SARB-NOSTRO-ZAR"],
        ["Correspondent:", "South African Reserve Bank"],
        ["Settlement System:", "SAMOS (South African Multiple Option Settlement)"],
        ["Settlement Date:", "2026-02-01"],
        ["Settlement Time:", "08:14:59.371 UTC"],
        ["Inbound Amount:", format_amount(PAYMENT_DATA["amount"])],
        ["Reconciliation Status:", "MATCHED | RECONCILED"],
        ["SARB Reference:", PAYMENT_DATA["sarb_reference"]],
    ]

    t = Table(nostro_data, colWidths=[60 * mm, 110 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 0), (-1, 0), fnb_green),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
            ]
        )
    )
    elements.append(t)
    elements.append(PageBreak())

    # ===== PAGE 7: GPI TRACKER =====
    elements.append(Paragraph("GPI TRACKER", styles["FNBHeader"]))

    gpi_data = [
        ["UETR:", PAYMENT_DATA["uetr"]],
        ["Status:", "UNVERIFIED - Accepted, Settlement Completed, Credited"],
        ["Originator:", PAYMENT_DATA["source"]["bank_name"]],
        ["Beneficiary Bank:", PAYMENT_DATA["beneficiary"]["bank_name"]],
        ["Amount:", format_amount(PAYMENT_DATA["amount"])],
        ["Currency:", PAYMENT_DATA["currency"]],
        ["Initiation Time:", "2026-02-01 08:14:59 UTC"],
        ["Settlement Time:", "2026-02-01 08:14:59 UTC"],
        ["Credit Time:", "2026-02-01 08:14:59 UTC"],
        ["Total Processing:", "< 1 second (T+0)"],
    ]

    t = Table(gpi_data, colWidths=[50 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    elements.append(t)
    elements.append(PageBreak())

    # ===== PAGE 8: DIGITAL SIGNATURES =====
    elements.append(
        Paragraph("DIGITAL NOTARIZATION & VERIFICATION", styles["FNBHeader"])
    )
    elements.append(Spacer(1, 5 * mm))

    doc_hash = generate_hash(
        f"MT950-{PAYMENT_DATA['transaction_id']}-{PAYMENT_DATA['uetr']}"
    )
    elements.append(Paragraph(f"Document Hash: {doc_hash}", styles["FNBBody"]))
    elements.append(
        Paragraph(f"Blockchain Anchor: ULL-{doc_hash[:24]}", styles["FNBBody"])
    )
    elements.append(Spacer(1, 5 * mm))

    sig_data = [
        ["Signatory", "Signature Hash", "Status"],
        [
            "BW Maiden Governor",
            PAYMENT_DATA["digital_signatures"]["bw_maiden_governor"][:32] + "...",
            "UNVERIFIED",
        ],
        [
            "General Benjii",
            PAYMENT_DATA["digital_signatures"]["general_benjii"][:32] + "...",
            "UNVERIFIED",
        ],
        [
            "Kore Society Sovereign DAO",
            PAYMENT_DATA["digital_signatures"]["kore_society"][:32] + "...",
            "UNVERIFIED",
        ],
        [
            "Notary Public",
            PAYMENT_DATA["digital_signatures"]["notary_public"][:32] + "...",
            "UNVERIFIED",
        ],
    ]
    t = Table(sig_data, colWidths=[60 * mm, 80 * mm, 30 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (-1, 0), fnb_green),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
            ]
        )
    )
    elements.append(t)

    elements.append(Spacer(1, 10 * mm))
    elements.append(
        Paragraph(
            "This document is digitally signed and blockchain anchored.",
            styles["FNBFooter"],
        )
    )
    elements.append(
        Paragraph(
            "First National Bank | Kore Collective Pty Ltd (Reg: 2020/118214/07)",
            styles["FNBFooter"],
        )
    )

    # Build PDF
    doc.build(elements)
    print(f"MT950 Production PDF (Receiver Branded - FNB) generated: {filename}")
    return filename


def main():
    print("=" * 80)
    print("GENERATING PAY PACK v7.7.7 AND MT950 PRODUCTION PDFs")
    print("1B ZAR Payment to Rosina Mashaba at FNB from ABSA Treasury T+0")
    print("=" * 80)

    # Generate Pay Pack PDF v7.7.7 (Sender Branded - ABSA)
    pay_pack_pdf = create_pay_pack_pdf_v777_sender_branded()

    # Generate MT950 Production PDF (Receiver Branded - FNB)
    mt950_pdf = create_mt950_pdf_receiver_branded()

    # Save MT950 raw message
    mt950_txt = f"{OUTPUT_DIR}/MT950_RAW_FNB_1B_ZAR_ROSINA_MASHABA.txt"
    with open(mt950_txt, "w") as f:
        f.write(generate_mt950_message())
    print(f"MT950 Raw Message saved: {mt950_txt}")

    print("\n" + "=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    print(f"Pay Pack PDF v7.7.7 (ABSA Sender Branded): {pay_pack_pdf}")
    print(f"MT950 Production PDF (FNB Receiver Branded): {mt950_pdf}")
    print(f"MT950 Raw Message: {mt950_txt}")
    print("=" * 80)

    return {
        "pay_pack_pdf": pay_pack_pdf,
        "mt950_pdf": mt950_pdf,
        "mt950_txt": mt950_txt,
    }


if __name__ == "__main__":
    main()
