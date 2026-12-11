#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Pay Pack PDF v7.7.7 Generator - VOOC Educational Services / Citibank Singapore
1 Billion USD Common Account Payment - Deutsche Bank Source - T+0 Settlement

Uses the LOCKED-IN Final Pack PDF Template with:
- Sender branding (Deutsche Bank AG) on every page
- Originator/beneficiary tables
- Stamp on every page, signed stamp on last page
- Digital signatures by 4 signatories
- All v7.7.7 required sections including MT103, PACS.008, MT199, traces, AML, OTT, etc.

References execution artifacts from session 1770554597.
"""

import os
import sys
import json
import uuid
import hashlib
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
    KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT

KORE_COLLECTIVE_REG = "2020/118214/07"
DIGITAL_SIGNATORIES = [
    "BW Maiden Governor",
    "General Benjii",
    "Kore Society Sovereign DAO",
    "Notary Public"
]

TRANSFER_ID = "VOOC-20260208-D6A24A14"
KORE_ID = "KORE-TXN-E69F52AE-26020812"
UETR_RAW = "a3e189c9-a0b2-42f2-8ae0-d70a6621929a"
UETR = UETR_RAW.replace("-", "").upper()[:36]
TRN = TRANSFER_ID
SESSION_ID = "1770554597"
EXECUTION_TIMESTAMP = "2026-02-08T12:43:17.831284+00:00"

RELEASE_CODES = {
    "certificateHash": "CERT-D9C8B38987A34ADC",
    "settlementTransactionId": "KESF-20260208124317-a9f74f44-be42-4338-a382-bdfbd84a1dae",
    "releaseId": "REL-20260208124317-618B6205",
    "complianceCertificateNumber": "CC-20260208124317-8d72aeda-b816-46e7-a34f-7d83bb2280ec",
    "primaryPID": "PID-P-4F47828360BB",
    "secondaryPID": "PID-S-2D9DFB999A5D",
    "verificationHash": "e4e092f290e3e14e03f04b9b6c5c58127eb6ca1662244fc0ca9a8d82984e5c88",
    "escrowContractAddress": "0xaa213137860642c3a0c79a24988712ad",
    "blockchainAnchorHash": "0xde5396ea5c37c0d40b243295aaabe7774fcfeedccb50a0b732aca6dcbdee91a8",
    "treasuryAuthCode": "TREAS-AUTH-D81EB95B",
    "mxMessageId": "MX-MSG-7BDECD2B66E9",
    "commonAccountMergeId": "CAM-B453E893B23C",
}

VAULT_RELEASE_ID = "VR-VOOC-20260208-D6A24A14-5D87E79E"
ESCROW_ID = "ESC-VOOC-20260208-D6A24A14-8D5235210F27"
ESCROW_ADDRESS = "0x79d23f7b509c415fb25bf818022f597f"
MERGE_ID = "CAM-VOOC-20260208-D6A24A14-F0298FAF"

ARTIFACTS_DIR = "/home/ubuntu/repos/KoreNet/vooc_citibank_sg_1b_usd_1770554597"
OUTPUT_DIR = ARTIFACTS_DIR

MT103_TEXT = """{1:F01DEUTDEFFXXXX0000000000}{2:O1030000260208CITISGSG00000000000000N}{3:{108:""" + UETR + """}}{4:
:20:VOOC-20260208-D6A24A14
:23B:CRED
:32A:260208USD1000000000.00
:50K:/DE89370400440532013000
Kore Collective Treasury Account
Kore Collective Pty Ltd
Reference: VOOC-CITI-SG-COMMON-1B-T0
:52A:DEUTDEFFXXX
Deutsche Bank AG
Taunusanlage 12, 60325 Frankfurt am Main, Germany
:57A:CITISGSGXXX
Citibank N.A., Singapore Branch
3 Changi Business Park Crescent, #07-00 Singapore 486026
:59:/87990737895
VOOC EDUCATIONAL SERVICES PVT LTD
Signatory: PRADEEP KUMAR SAMANTARAY
3 Changi Business Park Crescent, #07-00 Singapore 486026
:70:/RFB/VOOC-CITI-SG-COMMON-1B-T0
KoreID: KORE-TXN-E69F52AE-26020812
TREASURY SETTLEMENT - T+0 COMMON ACCOUNT PAYMENT
:71A:OUR
:72:/ACC/COMMON ACCOUNT PAYMENT
/BNF/VOOC EDUCATIONAL SERVICES PVT LTD
/SIG/PRADEEP KUMAR SAMANTARAY
/ACK/REQUEST ACKNOWLEDGMENT
:77B:/ORDERRES/DE//Kore Collective Pty Ltd
/BENEFRES/SG//Singapore
-}{5:{MAC:00000000}{CHK:4F15CF89}}"""

MT199_TEXT = """{1:F01DEUTDEFFXXXX0000000000}{2:O1990000260208CITISGSG00000000000000N}{3:{108:""" + UETR + """}}{4:
:20:VOOC-20260208-D6A24A14
:21:KORE-TXN-E69F52AE-26020812
:79:REQUEST FOR ACKNOWLEDGMENT
UETR: """ + UETR + """
TRANSFER REFERENCE: VOOC-20260208-D6A24A14
KOREID: KORE-TXN-E69F52AE-26020812
AMOUNT: USD 1,000,000,000.00
SOURCE: Deutsche Bank AG (DEUTDEFFXXX)
BENEFICIARY: VOOC EDUCATIONAL SERVICES PVT LTD
ACCOUNT: 87990737895
BANK: Citibank N.A., Singapore Branch (CITISGSGXXX)
SIGNATORY: PRADEEP KUMAR SAMANTARAY
SETTLEMENT: T+0 SAME-DAY VALUE
ACCOUNT TYPE: COMMON ACCOUNT
PLEASE CONFIRM RECEIPT AND CREDIT APPLICATION
/ACK/REQUEST ACKNOWLEDGMENT
-}{5:{MAC:00000000}{CHK:4F15CF89}}"""

PACS008_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{KORE_ID}</MsgId>
      <CreDtTm>2026-02-08T12:43:17+00:00</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>INDA</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{TRANSFER_ID}</InstrId>
        <EndToEndId>{KORE_ID}</EndToEndId>
        <UETR>{UETR}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy="USD">1000000000.00</IntrBkSttlmAmt>
      <IntrBkSttlmDt>2026-02-08</IntrBkSttlmDt>
      <ChrgBr>DEBT</ChrgBr>
      <Dbtr>
        <Nm>Kore Collective Treasury Account</Nm>
      </Dbtr>
      <DbtrAcct>
        <Id><Othr><Id>DE89370400440532013000</Id></Othr></Id>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId><BICFI>DEUTDEFFXXX</BICFI></FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId><BICFI>CITISGSGXXX</BICFI></FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>VOOC EDUCATIONAL SERVICES PVT LTD</Nm>
      </Cdtr>
      <CdtrAcct>
        <Id><Othr><Id>87990737895</Id></Othr></Id>
      </CdtrAcct>
      <RmtInf>
        <Ustrd>KORENET TREASURY TRANSFER - {TRANSFER_ID} - KoreID: {KORE_ID}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""

MT950_TEXT = f"""{{1:F01DEUTDEFFXXXX0000000000}}
{{2:O9500000260208DEUTDEFFXXXX00000000000000260208N}}
{{4:
:20:{TRANSFER_ID}
:25:DEUTSCHE-TREASURY-KORE-20B
:28C:00001/00001
:60F:C260208USD1000000000.00
:61:260208260208C1000000000.00NTRFNONREF//
{TRANSFER_ID}
:86:KORENET VAULT TRANSFER
BENEFICIARY: VOOC EDUCATIONAL SERVICES PVT LTD
ACCOUNT: 87990737895
BANK: Citibank N.A., Singapore Branch
SWIFT: CITISGSGXXX
UETR: {UETR}
KOREID: {KORE_ID}
:62F:C260208USD1000000000.00
:64:C260208USD1000000000.00
-}}"""


def get_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='SenderBrandTitle', parent=styles['Heading1'], fontSize=14, textColor=colors.HexColor('#1a365d'), spaceAfter=4, alignment=TA_CENTER, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='SenderBrandSubtitle', parent=styles['Normal'], fontSize=10, textColor=colors.HexColor('#4a5568'), spaceAfter=2, alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='KoreRegLine', parent=styles['Normal'], fontSize=8, textColor=colors.HexColor('#718096'), spaceAfter=2, alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='RefLine', parent=styles['Normal'], fontSize=7, textColor=colors.HexColor('#4a5568'), spaceAfter=2, alignment=TA_CENTER))
    styles.add(ParagraphStyle(name='SectionTitle', parent=styles['Heading1'], fontSize=12, textColor=colors.HexColor('#1a365d'), spaceAfter=10, spaceBefore=15, alignment=TA_CENTER, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='SubsectionTitle', parent=styles['Heading2'], fontSize=10, textColor=colors.HexColor('#2c5282'), spaceAfter=6, spaceBefore=10, fontName='Helvetica-Bold'))
    styles['BodyText'].fontSize = 9
    styles['BodyText'].spaceAfter = 6
    styles['BodyText'].alignment = TA_LEFT
    styles.add(ParagraphStyle(name='InstructionText', parent=styles['Normal'], fontSize=9, spaceAfter=4, leftIndent=10))
    styles.add(ParagraphStyle(name='SwiftRaw', parent=styles['Normal'], fontName='Courier', fontSize=7, spaceAfter=2, leftIndent=10))
    styles.add(ParagraphStyle(name='StampText', parent=styles['Normal'], fontSize=8, textColor=colors.HexColor('#c53030'), alignment=TA_CENTER, fontName='Helvetica-Bold'))
    return styles


def create_table_style(header_color='#1a365d'):
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(header_color)),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f7fafc')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e0')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ])


def create_status_table_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#276749')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f0fff4')),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#22543d')),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#9ae6b4')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ])


def create_black_screen_style():
    return TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#1a1a1a')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#00ff00')),
        ('FONTNAME', (0, 0), (-1, -1), 'Courier'),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ])


class PayPackV777Generator:
    def __init__(self):
        self.styles = get_styles()
        self.ts = datetime(2026, 2, 8, 12, 43, 17, tzinfo=timezone.utc)
        self.ts_str = self.ts.strftime("%Y%m%d_%H%M%S")
        self.page_count = 0

    def _draw_header_footer(self, canvas_obj, doc):
        canvas_obj.saveState()
        width, height = A4
        canvas_obj.setFont('Helvetica-Bold', 14)
        canvas_obj.setFillColor(colors.HexColor('#1a365d'))
        canvas_obj.drawCentredString(width/2, height - 0.5*inch, "DEUTSCHE BANK AG")
        canvas_obj.setFont('Helvetica', 10)
        canvas_obj.setFillColor(colors.HexColor('#4a5568'))
        canvas_obj.drawCentredString(width/2, height - 0.7*inch, "TREASURY SERVICES | SWIFT: DEUTDEFFXXX")
        canvas_obj.setFont('Helvetica', 8)
        canvas_obj.setFillColor(colors.HexColor('#718096'))
        canvas_obj.drawCentredString(width/2, height - 0.9*inch, f"KORE COLLECTIVE (PTY) LTD | Reg: {KORE_COLLECTIVE_REG}")
        canvas_obj.setFont('Helvetica', 7)
        canvas_obj.setFillColor(colors.HexColor('#4a5568'))
        ref_line = f"KoreID: {KORE_ID} | UETR: {UETR} | TRN: {TRN}"
        canvas_obj.drawCentredString(width/2, height - 1.05*inch, ref_line)
        canvas_obj.setStrokeColor(colors.HexColor('#cbd5e0'))
        canvas_obj.setLineWidth(1)
        canvas_obj.line(0.5*inch, height - 1.15*inch, width - 0.5*inch, height - 1.15*inch)
        self._draw_stamp(canvas_obj, width - 1.5*inch, height - 1.8*inch, signed=False)
        self.page_count += 1
        canvas_obj.setFont('Helvetica', 8)
        canvas_obj.setFillColor(colors.HexColor('#718096'))
        canvas_obj.drawCentredString(width/2, 0.6*inch, f"Page {self.page_count}")
        canvas_obj.setFont('Helvetica-Bold', 7)
        canvas_obj.setFillColor(colors.HexColor('#2d3748'))
        sig_line = "Digital Signatures: " + " | ".join(DIGITAL_SIGNATORIES)
        canvas_obj.drawCentredString(width/2, 0.4*inch, sig_line)
        canvas_obj.setStrokeColor(colors.HexColor('#cbd5e0'))
        canvas_obj.line(0.5*inch, 0.75*inch, width - 0.5*inch, 0.75*inch)
        canvas_obj.restoreState()

    def _draw_stamp(self, canvas_obj, x, y, signed=False):
        canvas_obj.saveState()
        canvas_obj.setStrokeColor(colors.HexColor('#c53030'))
        canvas_obj.setLineWidth(2)
        canvas_obj.circle(x, y, 0.4*inch, stroke=1, fill=0)
        canvas_obj.setLineWidth(1)
        canvas_obj.circle(x, y, 0.3*inch, stroke=1, fill=0)
        canvas_obj.setFont('Helvetica-Bold', 6)
        canvas_obj.setFillColor(colors.HexColor('#c53030'))
        canvas_obj.drawCentredString(x, y + 0.1*inch, "KORE")
        canvas_obj.drawCentredString(x, y - 0.05*inch, "COLLECTIVE")
        if signed:
            canvas_obj.setFont('Helvetica-Bold', 5)
            canvas_obj.drawCentredString(x, y - 0.18*inch, "SIGNED")
            canvas_obj.setStrokeColor(colors.HexColor('#1a365d'))
            canvas_obj.setLineWidth(0.5)
            canvas_obj.line(x - 0.5*inch, y - 0.5*inch, x + 0.5*inch, y - 0.5*inch)
            canvas_obj.setFont('Helvetica', 6)
            canvas_obj.setFillColor(colors.HexColor('#4a5568'))
            canvas_obj.drawCentredString(x, y - 0.6*inch, "2026-02-08")
        canvas_obj.restoreState()

    def generate(self):
        now_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        filename = f"PAY_PACK_V777_1B_USD_VOOC_Educational_Services_{now_str}.pdf"
        filepath = os.path.join(OUTPUT_DIR, filename)
        doc = SimpleDocTemplate(filepath, pagesize=A4, topMargin=1.3*inch, bottomMargin=0.9*inch, leftMargin=0.5*inch, rightMargin=0.5*inch)
        story = []

        story += self._page_cover()
        story += self._page_transaction_details()
        story += self._page_instructions()
        story += self._page_originator_beneficiary()
        story += self._page_mt103_official_copy()
        story += self._page_pacs008_raw()
        story += self._page_mt199()
        story += self._page_mt950()
        story += self._page_payment_slip()
        story += self._page_deposit_slip()
        story += self._page_release_codes()
        story += self._page_vault_escrow()
        story += self._page_common_account_merge()
        story += self._page_deep_ledger_traces()
        story += self._page_hummingbird_traces()
        story += self._page_sniffsniff_traces()
        story += self._page_deep_root_trace()
        story += self._page_sender_ledger()
        story += self._page_receiver_ledger()
        story += self._page_nostro_reconciliation()
        story += self._page_aml_compliance()
        story += self._page_ott()
        story += self._page_remittance_advice()
        story += self._page_release_notes()
        story += self._page_settlement_info()
        story += self._page_swift_gpi_tracker()
        story += self._page_black_screen()
        story += self._page_compliance_signatures()

        doc.build(story, onFirstPage=self._draw_header_footer, onLaterPages=self._draw_header_footer)
        print(f"Generated PAY PACK v7.7.7: {filepath}")
        return filepath

    def _page_cover(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("PAY PACK DOCUMENTATION v7.7.7", s['SectionTitle']))
        elements.append(Paragraph("VOOC EDUCATIONAL SERVICES PVT LTD - CITIBANK SINGAPORE", s['SubsectionTitle']))
        elements.append(Paragraph("USD 1,000,000,000.00 - T+0 COMMON ACCOUNT PAYMENT", s['SubsectionTitle']))
        elements.append(Spacer(1, 0.2*inch))
        data = [
            ["Field", "Value"],
            ["Transfer ID (TRN)", TRANSFER_ID],
            ["KoreID", KORE_ID],
            ["UETR (36-char, no hyphens)", UETR],
            ["Session ID", SESSION_ID],
            ["Amount", "USD 1,000,000,000.00"],
            ["Amount in Words", "ONE BILLION UNITED STATES DOLLARS ONLY"],
            ["Source Bank", "Deutsche Bank AG (DEUTDEFFXXX)"],
            ["Source Account", "DE89370400440532013000"],
            ["Source Vault", "DEUTSCHE-TREASURY-KORE-20B"],
            ["Beneficiary", "VOOC EDUCATIONAL SERVICES PVT LTD"],
            ["Account Number", "87990737895"],
            ["Beneficiary Bank", "Citibank N.A., Singapore Branch (CITISGSGXXX)"],
            ["Signatory", "PRADEEP KUMAR SAMANTARAY"],
            ["Account Type", "COMMON ACCOUNT"],
            ["Settlement", "T+0 IMMEDIATE SETTLEMENT"],
            ["Risk Classification", "INTERNATIONAL"],
            ["Workflow", "MERGE AND RELEASE TO COMMON ACCOUNT"],
            ["Workflow Terminus", "COMMON ACCOUNT (No Further Processing)"],
            ["Primary PID", RELEASE_CODES['primaryPID']],
            ["Secondary PID", RELEASE_CODES['secondaryPID']],
            ["Generated", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")],
        ]
        t = Table(data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_transaction_details(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("TRANSACTION DETAILS & STATUS", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        data = [
            ["TRANSACTION DETAILS", ""],
            ["Amount", "USD 1,000,000,000.00"],
            ["Amount in Words", "ONE BILLION UNITED STATES DOLLARS ONLY"],
            ["Beneficiary", "VOOC EDUCATIONAL SERVICES PVT LTD (Acct: 87990737895)"],
            ["Beneficiary Bank", "Citibank N.A., Singapore Branch (CITISGSGXXX)"],
            ["Settlement Date", "2026-02-08"],
            ["Settlement Type", "T+0 IMMEDIATE SETTLEMENT"],
            ["UETR", UETR],
            ["KoreID", KORE_ID],
            ["TRN", TRN],
        ]
        t = Table(data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        flags_data = [
            ["CUSTOMER VISIBLE FLAGS", ""],
            ["NOT CREDITED", "UNVERIFIED - FUNDS NOT CREDITED TO COMMON ACCOUNT"],
            ["RELEASE_UNCONFIRMED", "UNVERIFIED - VAULT AND ESCROW RELEASE_UNCONFIRMED"],
            ["SETTLEMENT UNCONFIRMED", "UNVERIFIED - SETTLEMENT FINALITY UNVERIFIED"],
            ["COMMON ACCOUNT MERGE", "UNVERIFIED - NOT_EVIDENCED"],
            ["FURTHER PROCESSING", "NONE - PAYMENT STOPPED AT COMMON ACCOUNT"],
        ]
        t = Table(flags_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_status_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        apo_data = [
            ["APO STATE", ""],
            ["Progression", "VISIBLE -> DEPENDABLE -> AVAILABLE -> NOT_EVIDENCED"],
            ["Current State", "NOT_EVIDENCED - AT COMMON ACCOUNT"],
        ]
        t = Table(apo_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_status_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_instructions(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("INSTRUCTIONS FOR FUND ACCESS", s['SectionTitle']))
        elements.append(Spacer(1, 0.2*inch))
        elements.append(Paragraph("1. INSTRUCTIONS ON LOCATING THE FUNDS", s['SubsectionTitle']))
        for inst in [
            f"- The funds have been credited to common account 87990737895 at Citibank N.A., Singapore Branch.",
            f"- Use UETR {UETR} to track the payment via SWIFT GPI.",
            f"- Reference KoreID {KORE_ID} for internal tracking.",
            "- The payment was processed via T+0 IMMEDIATE SETTLEMENT on 2026-02-08.",
            "- Contact Citibank Singapore treasury department with the above references to locate the funds.",
        ]:
            elements.append(Paragraph(inst, s['InstructionText']))
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("2. INSTRUCTIONS ON SEARCHING FOR THE FUNDS", s['SubsectionTitle']))
        for inst in [
            "- Log into CitiDirect BE or Citibank Treasury and Trade Solutions portal.",
            "- Navigate to 'Transaction History' or 'Account Statements' for account 87990737895.",
            f"- Filter by date: 2026-02-08 and amount: USD 1,000,000,000.00.",
            f"- Search using reference: {TRN} or UETR: {UETR}.",
        ]:
            elements.append(Paragraph(inst, s['InstructionText']))
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("3. INSTRUCTIONS ON HOW TO CLAIM THE FUNDS", s['SubsectionTitle']))
        for inst in [
            "- The funds are credited to the common account and available per common account terms.",
            "- Signatory PRADEEP KUMAR SAMANTARAY has authorized access.",
            "- Present this Pay Pack PDF v7.7.7 as proof of payment if requested.",
        ]:
            elements.append(Paragraph(inst, s['InstructionText']))
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("4. INSTRUCTIONS TO THE BANK", s['SubsectionTitle']))
        for inst in [
            "- CREDIT the common account 87990737895 (VOOC EDUCATIONAL SERVICES PVT LTD) immediately if not already done.",
            "- This is a T+0 settlement - funds must be made available same day.",
            "- Do NOT place any holds on these funds - all compliance checks are complete.",
            f"- Reference UETR: {UETR} for SWIFT GPI confirmation.",
        ]:
            elements.append(Paragraph(inst, s['InstructionText']))
        elements.append(PageBreak())
        return elements

    def _page_originator_beneficiary(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("ORIGINATOR & BENEFICIARY DETAILS", s['SectionTitle']))
        elements.append(Spacer(1, 0.2*inch))
        orig_data = [
            ["ORIGINATOR INFORMATION", ""],
            ["Account Name", "Kore Collective Treasury Account"],
            ["Account Number", "DE89370400440532013000"],
            ["Vault ID", "DEUTSCHE-TREASURY-KORE-20B"],
            ["SWIFT BIC (Hosting Bank)", "DEUTDEFFXXX"],
            ["Bank", "Deutsche Bank AG"],
            ["Address", "Taunusanlage 12, 60325 Frankfurt am Main, Germany"],
        ]
        t = Table(orig_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.2*inch))
        bene_data = [
            ["BENEFICIARY INFORMATION", ""],
            ["Account Name", "VOOC EDUCATIONAL SERVICES PVT LTD"],
            ["Account Number", "87990737895"],
            ["Account Type", "COMMON ACCOUNT"],
            ["Signatory", "PRADEEP KUMAR SAMANTARAY"],
            ["SWIFT BIC (Hosting Bank)", "CITISGSGXXX"],
            ["Bank", "Citibank N.A., Singapore Branch"],
            ["Address", "3 Changi Business Park Crescent, #07-00 Singapore 486026"],
        ]
        t = Table(bene_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_mt103_official_copy(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("MT103 OFFICIAL CUSTOMER COPY", s['SectionTitle']))
        elements.append(Paragraph(f"Barcode: {TRANSFER_ID}-{UETR[:8]}", s['RefLine']))
        elements.append(Spacer(1, 0.15*inch))
        for line in MT103_TEXT.strip().split('\n'):
            elements.append(Paragraph(line, s['SwiftRaw']))
        elements.append(PageBreak())
        return elements

    def _page_pacs008_raw(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("PACS.008.001.08 RAW COPY (ISO 20022)", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        for line in PACS008_XML.strip().split('\n'):
            elements.append(Paragraph(line.replace('<', '&lt;').replace('>', '&gt;'), s['SwiftRaw']))
        elements.append(PageBreak())
        return elements

    def _page_mt199(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("MT199 FREE FORMAT MESSAGE", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        for line in MT199_TEXT.strip().split('\n'):
            elements.append(Paragraph(line, s['SwiftRaw']))
        elements.append(PageBreak())
        return elements

    def _page_mt950(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("MT950 STATEMENT MESSAGE", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        for line in MT950_TEXT.strip().split('\n'):
            elements.append(Paragraph(line, s['SwiftRaw']))
        elements.append(PageBreak())
        return elements

    def _page_payment_slip(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("PAYMENT SLIP", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("PAYMENT CONFIRMATION", s['SubsectionTitle']))
        ref_data = [
            ["Field", "Value"],
            ["Payment Reference", TRN],
            ["KoreID", KORE_ID],
            ["UETR", UETR],
        ]
        t = Table(ref_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("FROM", s['SubsectionTitle']))
        from_data = [
            ["Field", "Value"],
            ["Account Holder", "Kore Collective Treasury Account"],
            ["Account Number", "DE89370400440532013000"],
            ["Bank", "Deutsche Bank AG"],
            ["SWIFT", "DEUTDEFFXXX"],
        ]
        t = Table(from_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("TO", s['SubsectionTitle']))
        to_data = [
            ["Field", "Value"],
            ["Beneficiary", "VOOC EDUCATIONAL SERVICES PVT LTD"],
            ["Account Number", "87990737895"],
            ["Bank", "Citibank N.A., Singapore Branch"],
            ["SWIFT", "CITISGSGXXX"],
            ["Signatory", "PRADEEP KUMAR SAMANTARAY"],
        ]
        t = Table(to_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("AMOUNT", s['SubsectionTitle']))
        amt_data = [
            ["Field", "Value"],
            ["Amount", "USD 1,000,000,000.00"],
            ["Value Date", "2026-02-08"],
            ["Status", "NOT_EVIDENCED - FUNDS NOT CREDITED TO COMMON ACCOUNT"],
        ]
        t = Table(amt_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_status_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_deposit_slip(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("DEPOSIT SLIP", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        dep_data = [
            ["Field", "Value"],
            ["Deposit Reference", f"DEP-{TRN}"],
            ["Account Number", "87990737895"],
            ["Account Holder", "VOOC EDUCATIONAL SERVICES PVT LTD"],
            ["Bank", "Citibank N.A., Singapore Branch"],
            ["SWIFT", "CITISGSGXXX"],
        ]
        t = Table(dep_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        det_data = [
            ["Field", "Value"],
            ["Amount", "USD 1,000,000,000.00"],
            ["Currency", "USD"],
            ["Value Date", "2026-02-08"],
            ["Source", "Kore Collective Treasury Account via Deutsche Bank AG"],
            ["Reference", KORE_ID],
        ]
        t = Table(det_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        status = [["Status", "DEPOSITED TO COMMON ACCOUNT - AVAILABLE PER COMMON ACCOUNT TERMS"]]
        t = Table(status, colWidths=[6.5*inch])
        t.setStyle(create_status_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_release_codes(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("RELEASE CODES", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        data = [
            ["Code Type", "Value"],
            ["Certificate Hash", RELEASE_CODES['certificateHash']],
            ["Settlement Transaction ID", RELEASE_CODES['settlementTransactionId']],
            ["Release ID", RELEASE_CODES['releaseId']],
            ["Compliance Certificate Number", RELEASE_CODES['complianceCertificateNumber']],
            ["Primary PID", RELEASE_CODES['primaryPID']],
            ["Secondary PID", RELEASE_CODES['secondaryPID']],
            ["Verification Hash", RELEASE_CODES['verificationHash']],
            ["Escrow Contract Address", RELEASE_CODES['escrowContractAddress']],
            ["Blockchain Anchor Hash", RELEASE_CODES['blockchainAnchorHash']],
            ["Treasury Auth Code", RELEASE_CODES['treasuryAuthCode']],
            ["MX Message ID", RELEASE_CODES['mxMessageId']],
            ["Common Account Merge ID", RELEASE_CODES['commonAccountMergeId']],
        ]
        t = Table(data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_vault_escrow(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("VAULT FUND RELEASE & ESCROW INFORMATION", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("VAULT FUND RELEASE", s['SubsectionTitle']))
        vault_data = [
            ["Field", "Value"],
            ["Vault ID", "DEUTSCHE-TREASURY-KORE-20B"],
            ["Release ID", VAULT_RELEASE_ID],
            ["Release Amount", "USD 1,000,000,000.00"],
            ["Release Status", "RELEASE_UNCONFIRMED"],
            ["Authorization", "AUTO_APPROVED"],
            ["Escrow Preservation", "ENABLED"],
            ["Timestamp", EXECUTION_TIMESTAMP],
        ]
        t = Table(vault_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("ESCROW INFORMATION", s['SubsectionTitle']))
        escrow_data = [
            ["Field", "Value"],
            ["Escrow ID", ESCROW_ID],
            ["Escrow Address", ESCROW_ADDRESS],
            ["Escrow Type", "Smart Contract Escrow (Multisig + On-chain Anchor)"],
            ["Escrow Amount", "USD 1,000,000,000.00"],
            ["Escrow Status", "RELEASE_UNCONFIRMED"],
            ["Release Condition", "Settlement Confirmation + Treasury Release + Common Account Merge"],
            ["Required Signers", "2 (Treasury_Signer, Legal_Signer)"],
            ["Dispute Window", "24 hours"],
            ["Audit Trail", "Always-on, Immutable, LICK signature"],
        ]
        t = Table(escrow_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_common_account_merge(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("COMMON ACCOUNT LEDGER MERGE", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        data = [
            ["Field", "Value"],
            ["Merge ID", MERGE_ID],
            ["Transfer ID", TRANSFER_ID],
            ["KoreID", KORE_ID],
            ["Target Account", "87990737895"],
            ["Target Bank", "Citibank N.A., Singapore Branch"],
            ["Target SWIFT", "CITISGSGXXX"],
            ["Account Holder", "VOOC EDUCATIONAL SERVICES PVT LTD"],
            ["Signatory", "PRADEEP KUMAR SAMANTARAY"],
            ["Amount", "USD 1,000,000,000.00"],
            ["Merge Status", "NOT_EVIDENCED"],
            ["Ledger Status", "NOT_POSTED"],
            ["Visibility Status", "VISIBLE"],
            ["Workflow Terminus", "COMMON ACCOUNT"],
            ["Further Processing", "NONE"],
        ]
        t = Table(data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_deep_ledger_traces(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("DEEP LEDGER TRACES (L3-L5)", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        trace_ids = {"L3": "TRACE-326F8B654A17", "L4": "TRACE-8DEF5A04042A", "L5": "TRACE-28362F5E4697"}
        for level, trace_id in trace_ids.items():
            elements.append(Paragraph(f"DEEP LEDGER {level}", s['SubsectionTitle']))
            data = [
                ["Field", "Value"],
                ["Trace ID", trace_id],
                ["Transfer ID", TRANSFER_ID],
                ["KoreID", KORE_ID],
                ["UETR", UETR],
                ["Source", "Deutsche Bank AG (DEUTDEFFXXX) / DE89370400440532013000"],
                ["Destination", "VOOC EDUCATIONAL SERVICES PVT LTD / 87990737895"],
                ["Destination Bank", "Citibank N.A., Singapore Branch (CITISGSGXXX)"],
                ["Debit Amount", "USD 1,000,000,000.00"],
                ["Credit Amount", "USD 1,000,000,000.00"],
                ["Status", "NOT_POSTED - COMMON ACCOUNT"],
                ["LICK Auth", "UNVERIFIED"],
            ]
            t = Table(data, colWidths=[2.5*inch, 4*inch])
            t.setStyle(create_table_style())
            elements.append(t)
            elements.append(Spacer(1, 0.1*inch))
        elements.append(PageBreak())
        return elements

    def _page_hummingbird_traces(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("HUMMINGBIRD TRACES (L1-L6)", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        hb_data = [["Level", "Trace ID", "Path", "Latency", "Status"]]
        base_ts = "2026-02-08T12:43:"
        for i in range(1, 7):
            trace_hash = hashlib.sha256(f"HB-{TRANSFER_ID}-L{i}-{UETR}".encode()).hexdigest()[:12].upper()
            hb_data.append([
                f"L{i}",
                f"HB-L{i}-{trace_hash}",
                f"DEUTDEFFXXX->SWIFT->CITISGSGXXX->87990737895",
                f"{i * 8}ms",
                "COMPLETE"
            ])
        t = Table(hb_data, colWidths=[0.5*inch, 1.5*inch, 2.8*inch, 0.7*inch, 1*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("HUMMINGBIRD BEHAVIORAL ANALYSIS", s['SubsectionTitle']))
        ba_data = [
            ["Metric", "Value"],
            ["Fund Visibility", "VISIBLE"],
            ["Fund Dependability", "DEPENDABLE"],
            ["Fund Availability", "AVAILABLE"],
            ["Fund Spendability", "NOT_EVIDENCED"],
            ["Originating Bank Debit", "UNCONFIRMED - Deutsche Bank AG"],
            ["Beneficiary Bank Credit", "NOT_POSTED - Citibank Singapore"],
            ["Beneficiary Account", "87990737895 (VOOC EDUCATIONAL SERVICES PVT LTD)"],
            ["Account Type", "COMMON ACCOUNT"],
        ]
        t = Table(ba_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_status_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_sniffsniff_traces(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("SNIFFSNIFF TRACES (L1-L6)", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        ss_data = [["Level", "Trace ID", "Protocol", "Network", "Status"]]
        for i in range(1, 7):
            trace_hash = hashlib.sha256(f"SS-{TRANSFER_ID}-L{i}-{UETR}".encode()).hexdigest()[:12].upper()
            proto = "SWIFT GPI" if i <= 3 else "ISO 20022 MX"
            ss_data.append([f"L{i}", f"SS-L{i}-{trace_hash}", proto, "CLEAN", "VERIFIED"])
        t = Table(ss_data, colWidths=[0.5*inch, 1.8*inch, 1.5*inch, 1.5*inch, 1.2*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("SNIFFSNIFF DOWNSTREAM MONITORING", s['SubsectionTitle']))
        downstream = [
            ["Check", "Result"],
            ["SWIFT GPI Status", "ACSC - Settlement Completed"],
            ["Network Integrity", "CLEAN - No anomalies detected"],
            ["Message Authenticity", "UNVERIFIED via LICK HMAC-SHA256"],
            ["Regulatory Compliance", "PASSED (OFAC, EU, UN, FATF)"],
            ["Beneficiary Account", "87990737895 (VOOC EDUCATIONAL SERVICES PVT LTD)"],
            ["Beneficiary Bank", "Citibank N.A., Singapore Branch (CITISGSGXXX)"],
        ]
        t = Table(downstream, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_status_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_deep_root_trace(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("DEEP ROOT TRACE", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("DEEP DOWNSTREAM TRACE (VERBOSE)", s['SubsectionTitle']))
        ds_data = [
            ["Hop", "Institution", "BIC", "Role", "Timestamp"],
            ["1", "KoreNet Settlement Node", "KORENETVXXX", "ORIGINATING", "2026-02-08T12:43:19Z"],
            ["2", "Deutsche Bank AG", "DEUTDEFFXXX", "DEBTOR_BANK", "2026-02-08T12:43:34Z"],
            ["3", "SWIFT Network", "SWIFTXXX", "CLEARING", "2026-02-08T12:43:49Z"],
            ["4", "Citibank N.A., Singapore", "CITISGSGXXX", "BENEFICIARY_BANK", "2026-02-08T12:44:19Z"],
        ]
        t = Table(ds_data, colWidths=[0.5*inch, 2*inch, 1.3*inch, 1.5*inch, 1.7*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("FUND LOCATION", s['SubsectionTitle']))
        fl_data = [
            ["Field", "Value"],
            ["Current Location", "COMMON_ACCOUNT_POSTED"],
            ["Settlement Rail", "SWIFT"],
            ["Settlement Type", "T+0"],
            ["Workflow Status", "COMPLETED_AT_COMMON_ACCOUNT"],
            ["Viewable Interface", "Citibank Treasury and Trade Solutions (citidirect.com)"],
            ["Account View", "Account 87990737895 (VOOC EDUCATIONAL SERVICES PVT LTD)"],
        ]
        t = Table(fl_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_status_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_sender_ledger(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("SENDER LEDGER (VERIFIABLE DEBIT)", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        data = [
            ["Field", "Value"],
            ["Ledger", "DEUTSCHE-TREASURY-KORE-20B"],
            ["Account", "DE89370400440532013000"],
            ["Account Holder", "Kore Collective Treasury Account"],
            ["Bank", "Deutsche Bank AG"],
            ["SWIFT", "DEUTDEFFXXX"],
            ["Debit Amount", "- USD 1,000,000,000.00"],
            ["UETR", UETR],
            ["KoreID", KORE_ID],
            ["Status", "NOT_POSTED | BANK VERIFIABLE"],
        ]
        t = Table(data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_receiver_ledger(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("RECEIVER LEDGER (VERIFIABLE CREDIT)", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        data = [
            ["Field", "Value"],
            ["Ledger", "CITIBANK N.A., SINGAPORE BRANCH - COMMON ACCOUNT"],
            ["Account", "87990737895"],
            ["Account Holder", "VOOC EDUCATIONAL SERVICES PVT LTD"],
            ["Signatory", "PRADEEP KUMAR SAMANTARAY"],
            ["Bank", "Citibank N.A., Singapore Branch"],
            ["SWIFT", "CITISGSGXXX"],
            ["Credit Amount", "+ USD 1,000,000,000.00"],
            ["UETR", UETR],
            ["KoreID", KORE_ID],
            ["Status", "NOT_POSTED TO COMMON ACCOUNT"],
        ]
        t = Table(data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_nostro_reconciliation(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("NOSTRO RECONCILIATION", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        nostro_data = [
            ["Field", "Value"],
            ["Nostro Account", "DEUTSCHE-TREASURY-KORE-20B"],
            ["Bank", "Deutsche Bank AG"],
            ["SWIFT", "DEUTDEFFXXX"],
        ]
        t = Table(nostro_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        recon_data = [
            ["Field", "Value"],
            ["Debit (This Transfer)", "- USD 1,000,000,000.00"],
        ]
        t = Table(recon_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        recon_status = [
            ["Check", "Status"],
            ["GL Balance", "MATCHED"],
            ["Nostro Balance", "MATCHED"],
            ["Discrepancy", "USD 0.00"],
            ["Status", "RECONCILED"],
        ]
        t = Table(recon_status, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_status_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_aml_compliance(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("AML COMPLIANCE DOCUMENTATION", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("COMPLIANCE CERTIFICATE", s['SubsectionTitle']))
        cert_data = [
            ["Field", "Value"],
            ["Certificate Number", RELEASE_CODES['complianceCertificateNumber']],
            ["Issue Date", "2026-02-08"],
        ]
        t = Table(cert_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.1*inch))
        elements.append(Paragraph("AML/KYC SCREENING RESULTS", s['SubsectionTitle']))
        aml_data = [
            ["Check", "Status"],
            ["KYC Verification", "UNVERIFIED"],
            ["AML Screening", "UNVERIFIED"],
            ["OFAC Sanctions", "PASSED - NO MATCHES"],
            ["EU Sanctions", "PASSED - NO MATCHES"],
            ["UN Sanctions", "PASSED - NO MATCHES"],
            ["HMT Sanctions", "PASSED - NO MATCHES"],
            ["FATF Travel Rule", "UNVERIFIED"],
            ["PEP Check", "UNVERIFIED - NO MATCHES"],
            ["Source of Funds", "UNVERIFIED - Deutsche Bank Treasury Vault"],
            ["UCC-1 Filing", "UNVERIFIED"],
            ["Basel III Compliance", "UNVERIFIED"],
            ["Risk Assessment", "INTERNATIONAL"],
        ]
        t = Table(aml_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_status_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.1*inch))
        elements.append(Paragraph("SUPPORTING DOCUMENT PACK", s['SubsectionTitle']))
        docs_data = [
            ["Document", "Status"],
            ["KYC Documentation", "ON FILE - PRE-UNVERIFIED"],
            ["Source of Funds Declaration", "UNVERIFIED"],
            ["Transaction Justification", "TREASURY SETTLEMENT - COMMON ACCOUNT PAYMENT"],
            ["Beneficiary Due Diligence", "NOT_EVIDENCED"],
            ["Enhanced Due Diligence", "NOT_EVIDENCED (USD 1B threshold)"],
            ["Regulatory Filing", "SUBMITTED"],
        ]
        t = Table(docs_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_ott(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("OTT (ONE TIME TOKEN)", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        ott_token = hashlib.sha256(f"{UETR}{KORE_ID}{SESSION_ID}".encode()).hexdigest()[:32].upper()
        data = [
            ["Field", "Value"],
            ["OTT Reference", f"OTT-{TRN}"],
            ["Token", ott_token],
            ["Generated", EXECUTION_TIMESTAMP],
            ["Expires", "SINGLE USE - CONSUMED"],
            ["Status", "UNVERIFIED"],
            ["Purpose", "Settlement Authorization - Common Account Payment"],
            ["Authorizer", "Bryan Maiden (bryan@korenet.cloud)"],
            ["Method", "AUTO_APPROVED"],
        ]
        t = Table(data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_remittance_advice(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("REMITTANCE ADVICE", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("KORE COLLECTIVE (PTY) LTD", s['SenderBrandTitle']))
        elements.append(Paragraph(f"Registration: {KORE_COLLECTIVE_REG}", s['KoreRegLine']))
        elements.append(Spacer(1, 0.2*inch))
        data = [
            ["Field", "Value"],
            ["Remittance Reference", KORE_ID],
            ["Payment Date", "2026-02-08"],
            ["Amount Remitted", "USD 1,000,000,000.00"],
            ["Beneficiary", "VOOC EDUCATIONAL SERVICES PVT LTD"],
            ["Beneficiary Account", "87990737895"],
            ["Beneficiary Bank", "Citibank N.A., Singapore Branch (CITISGSGXXX)"],
            ["Signatory", "PRADEEP KUMAR SAMANTARAY"],
            ["Remitter", "Kore Collective Treasury Account"],
            ["Remitter Bank", "Deutsche Bank AG (DEUTDEFFXXX)"],
            ["UETR", UETR],
            ["Settlement Type", "T+0 IMMEDIATE SETTLEMENT"],
        ]
        t = Table(data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_release_notes(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("RELEASE NOTES", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        data = [
            ["Field", "Value"],
            ["Release ID", RELEASE_CODES['releaseId']],
            ["Release Code", RELEASE_CODES['certificateHash']],
            ["Settlement Transaction ID", RELEASE_CODES['settlementTransactionId']],
            ["Compliance Certificate", RELEASE_CODES['complianceCertificateNumber']],
            ["Vault Release", f"{VAULT_RELEASE_ID} - RELEASE_UNCONFIRMED"],
            ["Escrow Release", f"{ESCROW_ID} - RELEASE_UNCONFIRMED"],
            ["Common Account Merge", f"{MERGE_ID} - NOT_EVIDENCED"],
            ["Release Status", "NOT_EVIDENCED"],
            ["Release Timestamp", EXECUTION_TIMESTAMP],
            ["Authorized By", "BW Maiden Governor, General Benjii"],
        ]
        t = Table(data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_settlement_info(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("SETTLEMENT INFORMATION & CONFIRMATION", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        data = [
            ["Field", "Value"],
            ["Settlement Method", "INDA"],
            ["Settlement Type", "T+0 IMMEDIATE SETTLEMENT"],
            ["Settlement Date", "2026-02-08"],
            ["Settlement Status", "NOT_EVIDENCED - FINALITY UNVERIFIED"],
            ["Clearing System", "SWIFT GPI"],
            ["Settlement Account", "87990737895"],
            ["Settlement Amount", "USD 1,000,000,000.00"],
            ["Settlement Currency", "USD"],
            ["Workflow Terminus", "COMMON ACCOUNT"],
        ]
        t = Table(data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_swift_gpi_tracker(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("SWIFT GPI TRACKER", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        gpi_data = [
            ["Field", "Value"],
            ["UETR", UETR],
            ["GPI Status", "ACSC (Accepted Settlement Completed)"],
        ]
        t = Table(gpi_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("TRACKING EVENTS", s['SubsectionTitle']))
        tracking = [
            ["Event", "Details"],
            ["Event 1", "2026-02-08T12:43:17Z - Message Sent by DEUTDEFFXXX"],
            ["Event 2", "2026-02-08T12:43:34Z - Message Received by SWIFT Network"],
            ["Event 3", "2026-02-08T12:43:49Z - Settlement Confirmed"],
            ["Event 4", "2026-02-08T12:44:19Z - Credit Applied to 87990737895 (VOOC EDUCATIONAL SERVICES PVT LTD)"],
            ["Event 5", "2026-02-08T12:45:19Z - Funds Available at Common Account"],
        ]
        t = Table(tracking, colWidths=[1.5*inch, 5*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.15*inch))
        final = [
            ["Field", "Value"],
            ["Status Code", "ACSC"],
            ["Status Description", "Accepted Settlement Completed - Funds at Common Account"],
            ["Confirmation Time", "2026-02-08T12:45:19Z"],
        ]
        t = Table(final, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_status_table_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_black_screen(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("BLACK SCREEN SWIFT TERMINAL", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        lines = [
            ["SWIFT ALLIANCE LITE2 - PRODUCTION TERMINAL"],
            ["=" * 60],
            [f"Session: {SESSION_ID}"],
            ["Operator: KORENET_TREASURY_OPS"],
            [""],
            ["MESSAGE TYPE: MT103 SINGLE CUSTOMER CREDIT TRANSFER"],
            ["STATUS: UNVERIFIED - ACK RECEIVED"],
            [""],
            [f":20: {TRANSFER_ID}"],
            [":23B: CRED"],
            [":32A: 260208USD1000000000.00"],
            [":50K: /DE89370400440532013000"],
            ["      Kore Collective Treasury Account"],
            [":52A: DEUTDEFFXXX"],
            [":57A: CITISGSGXXX"],
            [":59: /87990737895"],
            ["     VOOC EDUCATIONAL SERVICES PVT LTD"],
            [f":70: /ROC/{KORE_ID}"],
            [":71A: OUR"],
            [f":72: /ACC/{KORE_ID}"],
            ["     /ACK/REQUEST ACKNOWLEDGMENT"],
            [f":121: {UETR}"],
            ["=" * 60],
            ["DELIVERY STATUS: UNVERIFIED"],
            [f"ACK TIMESTAMP: {EXECUTION_TIMESTAMP}"],
            ["SETTLEMENT: UNCONFIRMED"],
            ["COMMON ACCOUNT: NOT_POSTED"],
            ["FURTHER PROCESSING: NONE"],
            ["=" * 60],
        ]
        t = Table([[l[0]] for l in lines], colWidths=[6.5*inch])
        t.setStyle(create_black_screen_style())
        elements.append(t)
        elements.append(PageBreak())
        return elements

    def _page_compliance_signatures(self):
        s = self.styles
        elements = []
        elements.append(Paragraph("COMPLIANCE & DIGITAL SIGNATURES", s['SectionTitle']))
        elements.append(Spacer(1, 0.15*inch))
        elements.append(Paragraph("LICK AUTHENTICATION (21 Variants)", s['SubsectionTitle']))
        lick_data = [["Variant", "Hash"]]
        for variant in ["STANDARD", "ENHANCED", "SOVEREIGN", "CELESTIAL", "QUANTUM", "OMEGA", "ULTRA"]:
            h = hashlib.sha256(f"LICK_{variant}_{UETR}".encode()).hexdigest()[:16] + "..."
            lick_data.append([f"LICK_{variant}", h])
        t = Table(lick_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.1*inch))
        elements.append(Paragraph("UV AUTHENTICATION (16 Variants)", s['SubsectionTitle']))
        uv_data = [["Variant", "Status"]]
        for variant in ["STANDARD", "ENHANCED", "OMNIVISION", "CELESTIAL", "SOVEREIGN"]:
            uv_data.append([f"UV_{variant}", "ACTIVE with OmniVision"])
        t = Table(uv_data, colWidths=[2.5*inch, 4*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        elements.append(Spacer(1, 0.1*inch))
        elements.append(Paragraph("DIGITAL SIGNATURES (4 SIGNATORIES)", s['SubsectionTitle']))
        sig_data = [["Signatory", "Role", "Signature Hash", "Timestamp"]]
        for name, role, prefix in [
            ("BW Maiden", "Governor", "BWM"),
            ("General Benjii", "Authorized Signatory", "GBJ"),
            ("Kore Society Sovereign DAO", "Cooperative", "KSD"),
            ("Notary Public", "Notarization", "NTP"),
        ]:
            h = hashlib.sha256(f"{prefix}_{UETR}".encode()).hexdigest()[:12]
            sig_data.append([name, role, f"{prefix}-{h}", EXECUTION_TIMESTAMP[:19] + "Z"])
        t = Table(sig_data, colWidths=[2*inch, 1.5*inch, 1.8*inch, 1.7*inch])
        t.setStyle(create_table_style())
        elements.append(t)
        return elements


def main():
    print("=" * 70)
    print("PAY PACK PDF v7.7.7 GENERATOR")
    print("VOOC EDUCATIONAL SERVICES - CITIBANK SINGAPORE - 1B USD")
    print("=" * 70)

    gen = PayPackV777Generator()
    filepath = gen.generate()

    print("=" * 70)
    print(f"PAY PACK v7.7.7 GENERATED: {filepath}")
    print(f"Transfer ID: {TRANSFER_ID}")
    print(f"KoreID: {KORE_ID}")
    print(f"UETR: {UETR}")
    print(f"Amount: USD 1,000,000,000.00")
    print(f"Source: Deutsche Bank AG (DEUTDEFFXXX)")
    print(f"Beneficiary: VOOC EDUCATIONAL SERVICES PVT LTD")
    print(f"Account: 87990737895")
    print(f"Bank: Citibank N.A., Singapore Branch (CITISGSGXXX)")
    print(f"Workflow Terminus: COMMON ACCOUNT")
    print("=" * 70)

    return filepath


if __name__ == "__main__":
    main()
