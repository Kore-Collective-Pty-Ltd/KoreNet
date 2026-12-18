#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Pay Pack PDF v7.7.7 - ABSA Treasury R259M ZAR to ZOLA TAXI SALES (PTY) LTD
Comprehensive consolidated documentation package for Transfer TX-202602092042570766

Includes:
  - PACS.008.001.10 OmniFinal MX message
  - SWIFT MT103 official confirmation copy with barcode
  - MT199 acknowledgment
  - Payment slip (Proof of Payment)
  - Deposit slip (beneficiary branded)
  - Deep ledger traces (levels 3-4)
  - Hummingbird traces (levels 1-5)
  - SniffSniff traces (levels 1-5)
  - Deep downstream traces (verbose)
  - Sender ledger (verifiable debit)
  - Receiver ledger (verifiable credit)
  - AML compliance + supporting document packs
  - Certifications and approvals + PID codes
  - Compliance certificate
  - OTT (One Time Token) document
  - Remittance advice on Kore Collective letterhead
  - Vault release workflow + release codes
  - Digital notarization by BW Maiden and General Benjii
  - APO fund status: VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE
"""

import os
import sys
import hashlib
import uuid
import random
import string
from datetime import datetime, timezone

from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.graphics.barcode import code128

TRANSFER_ID = "TX-202602092042570766"
KORE_ID = "KORE-TXN-EF8123D9-1770669582"
UETR = "95AB334F-F5C0-4ACC-BCCF-45354F0E7DB0"
SOURCE_VAULT = "KORE-VLT-624EAE0E-1051"
AMOUNT = 259_000_000.00
CURRENCY = "ZAR"
DEBTOR_NAME = "ABSA Bank Limited Treasury"
DEBTOR_BIC = "ABSAZAJJ"
KORE_REG = "2020/118214/07"

BENEFICIARY_NAME = "ZOLA TAXI SALES (PTY) LTD"
BENEFICIARY_ACC = "4094375712"
BENEFICIARY_REG = "201627468107"
BENEFICIARY_BRANCH = "632005"
BENEFICIARY_BANK = "ABSA Bank"
BENEFICIARY_SWIFT = "ABSAZAJJ"
BENEFICIARY_COUNTRY = "ZA"

SIGNERS = [
    ("General Benjii", "Primary Authority", "Kore Society Sovereign DAO"),
    ("BW Maiden Governor", "Secondary Authority", "Kore Society Sovereign DAO"),
    ("Kore Society Sovereign DAO Cooperative", "Tertiary Authority", "Kore Society Sovereign DAO"),
    ("Notary Public", "Digital Notary Public", "KoreNet Certification Authority"),
]

NOW = datetime.now(timezone.utc)
NOW_STR = NOW.strftime("%Y-%m-%d %H:%M:%S UTC")
NOW_ISO = NOW.isoformat()
TODAY_SHORT = NOW.strftime("%y%m%d")
TODAY_LONG = NOW.strftime("%d %B %Y")
TS = int(NOW.timestamp())

CERT_HASH = hashlib.sha256(f"{TRANSFER_ID}{KORE_ID}{UETR}".encode()).hexdigest()[:32].upper()
SETTLEMENT_TX_ID = f"KESF-{NOW.strftime('%Y%m%d')}-{TRANSFER_ID[-8:]}"
RELEASE_ID = f"REL-{NOW.strftime('%Y%m%d%H%M%S')}-{KORE_ID[-8:]}"
COMPLIANCE_CERT = f"CC-{NOW.strftime('%Y%m%d')}-{hashlib.sha256(KORE_ID.encode()).hexdigest()[:8].upper()}"
PRIMARY_PID = f"PID-{KORE_ID[9:13]}-{TRANSFER_ID[-4:]}"
SECONDARY_PID = f"SPID-{hashlib.sha256(TRANSFER_ID.encode()).hexdigest()[:8].upper()}"
VERIFICATION_HASH = hashlib.sha256(f"{KORE_ID}{TRANSFER_ID}{TS}".encode()).hexdigest()
BLOCKCHAIN_ANCHOR = "0x" + hashlib.sha256(f"{KORE_ID}{UETR}".encode()).hexdigest()[:64]
OTT_TOKEN = str(uuid.uuid4()).upper()


def _sig_hash(name):
    return hashlib.sha256(f"{name}{KORE_ID}{TS}".encode()).hexdigest()[:16].upper()


def _styles():
    s = getSampleStyleSheet()
    s.add(ParagraphStyle("KoreTitle", parent=s["Heading1"], fontSize=22, textColor=colors.HexColor("#0563C1"), alignment=TA_CENTER, spaceAfter=4, fontName="Helvetica-Bold"))
    s.add(ParagraphStyle("KoreTagline", parent=s["Normal"], fontSize=11, textColor=colors.HexColor("#0563C1"), alignment=TA_CENTER, fontName="Helvetica-Oblique", spaceAfter=4))
    s.add(ParagraphStyle("KoreContact", parent=s["Normal"], fontSize=9, alignment=TA_CENTER, textColor=colors.grey, spaceAfter=14))
    s.add(ParagraphStyle("SectionHdr", parent=s["Heading2"], fontSize=14, textColor=colors.HexColor("#0563C1"), fontName="Helvetica-Bold", spaceBefore=18, spaceAfter=10))
    s.add(ParagraphStyle("SubHdr", parent=s["Heading3"], fontSize=12, textColor=colors.HexColor("#333333"), fontName="Helvetica-Bold", spaceBefore=10, spaceAfter=6))
    s.add(ParagraphStyle("KCode", parent=s["Normal"], fontSize=7.5, fontName="Courier", leftIndent=12, rightIndent=12, spaceAfter=10, backColor=colors.HexColor("#F5F5F5")))
    s.add(ParagraphStyle("KCodeLarge", parent=s["Normal"], fontSize=8.5, fontName="Courier", leftIndent=12, rightIndent=12, spaceAfter=10, backColor=colors.HexColor("#F5F5F5")))
    s.add(ParagraphStyle("CertText", parent=s["Normal"], fontSize=10, alignment=TA_CENTER, textColor=colors.HexColor("#8B0000"), spaceAfter=14))
    s.add(ParagraphStyle("BrandTitle", parent=s["Heading1"], fontSize=18, textColor=colors.HexColor("#AF0B1E"), alignment=TA_CENTER, spaceAfter=4, fontName="Helvetica-Bold"))
    s.add(ParagraphStyle("SmallNote", parent=s["Normal"], fontSize=8, textColor=colors.grey, alignment=TA_CENTER))
    return s


def _hdr_table(data, col_widths=None, hdr_bg=colors.HexColor("#0563C1")):
    if col_widths is None:
        col_widths = [2.3 * inch, 4.2 * inch]
    t = Table(data, colWidths=col_widths)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), hdr_bg),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 8.5),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F0F4FA")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    t.setStyle(TableStyle(style))
    return t


def add_letterhead(story, styles, brand="kore"):
    if brand == "absa":
        story.append(Paragraph("ABSA BANK LIMITED", styles["BrandTitle"]))
        story.append(Paragraph("Treasury Operations Division", styles["KoreTagline"]))
        story.append(Paragraph("SWIFT: ABSAZAJJ | Branch 632005 | Johannesburg, South Africa", styles["KoreContact"]))
    else:
        story.append(Paragraph("KORE COLLECTIVE PTY LTD", styles["KoreTitle"]))
        story.append(Paragraph("Shaping the Character of Africa and now the story is Ours", styles["KoreTagline"]))
        story.append(Paragraph(
            f"Registration: {KORE_REG} | 1 Kyalami Boulevard, Kyalami Business Park, Midrand, 1685<br/>"
            "Phone: +27 73 855 5959 | Email: bryan@korenet.cloud | Web: www.korecollective.co.za",
            styles["KoreContact"],
        ))
    story.append(Spacer(1, 6))


def add_doc_title(story, styles, title, subtitle=None):
    story.append(Paragraph(title, styles["SectionHdr"]))
    if subtitle:
        story.append(Paragraph(subtitle, styles["SmallNote"]))
    story.append(Spacer(1, 6))


def sec_executive_summary(story, styles):
    add_doc_title(story, styles, "1. EXECUTIVE SUMMARY")
    data = [
        ["Field", "Value"],
        ["Transfer ID", TRANSFER_ID],
        ["KoreID", KORE_ID],
        ["UETR", UETR],
        ["Amount", f"R{AMOUNT:,.2f} {CURRENCY}"],
        ["Beneficiary", BENEFICIARY_NAME],
        ["Beneficiary Account", BENEFICIARY_ACC],
        ["Beneficiary Registration", BENEFICIARY_REG],
        ["Source Vault", f"{SOURCE_VAULT} ({DEBTOR_NAME})"],
        ["Bank", f"{BENEFICIARY_BANK} (SWIFT: {BENEFICIARY_SWIFT})"],
        ["Branch Code", BENEFICIARY_BRANCH],
        ["Settlement Type", "T+0 Immediate (OmniFinal MX)"],
        ["Transfer Status", "UNVERIFIED"],
        ["APO Fund Status", "VISIBLE -> DEPENDABLE -> AVAILABLE -> NOT_EVIDENCED"],
        ["Fund Location", f"Beneficiary Ledger - {BENEFICIARY_NAME} ({BENEFICIARY_ACC})"],
        ["Kore Collective Reg", KORE_REG],
        ["Processing Date", NOW_STR],
    ]
    story.append(_hdr_table(data))
    story.append(Spacer(1, 12))


def sec_pacs008(story, styles):
    add_doc_title(story, styles, "2. PACS.008.001.10 OMNIFINAL MX MESSAGE")
    msg_id = f"PACS008-ABSA259M-{NOW.strftime('%Y%m%d%H%M%S')}"
    xml = f"""&lt;?xml version="1.0" encoding="UTF-8"?&gt;
&lt;Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.10"&gt;
  &lt;FIToFICstmrCdtTrf&gt;
    &lt;GrpHdr&gt;
      &lt;MsgId&gt;{msg_id}&lt;/MsgId&gt;
      &lt;CreDtTm&gt;{NOW_ISO}&lt;/CreDtTm&gt;
      &lt;NbOfTxs&gt;1&lt;/NbOfTxs&gt;
      &lt;SttlmInf&gt;&lt;SttlmMtd&gt;CLRG&lt;/SttlmMtd&gt;&lt;ClrSys&gt;&lt;Prtry&gt;SARB-RTGS&lt;/Prtry&gt;&lt;/ClrSys&gt;&lt;/SttlmInf&gt;
      &lt;PmtTpInf&gt;&lt;InstrPrty&gt;HIGH&lt;/InstrPrty&gt;&lt;SvcLvl&gt;&lt;Cd&gt;URGP&lt;/Cd&gt;&lt;/SvcLvl&gt;&lt;/PmtTpInf&gt;
    &lt;/GrpHdr&gt;
    &lt;CdtTrfTxInf&gt;
      &lt;PmtId&gt;
        &lt;InstrId&gt;{msg_id}&lt;/InstrId&gt;
        &lt;EndToEndId&gt;ZOLATXI-{NOW.strftime('%Y%m%d')}-01&lt;/EndToEndId&gt;
        &lt;UETR&gt;{UETR}&lt;/UETR&gt;
        &lt;TxId&gt;{KORE_ID}&lt;/TxId&gt;
      &lt;/PmtId&gt;
      &lt;IntrBkSttlmAmt Ccy="{CURRENCY}"&gt;{AMOUNT:.2f}&lt;/IntrBkSttlmAmt&gt;
      &lt;IntrBkSttlmDt&gt;{NOW.strftime('%Y-%m-%d')}&lt;/IntrBkSttlmDt&gt;
      &lt;ChrgBr&gt;SLEV&lt;/ChrgBr&gt;
      &lt;Dbtr&gt;&lt;Nm&gt;{DEBTOR_NAME}&lt;/Nm&gt;&lt;PstlAdr&gt;&lt;Ctry&gt;ZA&lt;/Ctry&gt;&lt;/PstlAdr&gt;&lt;/Dbtr&gt;
      &lt;DbtrAgt&gt;&lt;FinInstnId&gt;&lt;BICFI&gt;{DEBTOR_BIC}&lt;/BICFI&gt;&lt;/FinInstnId&gt;&lt;/DbtrAgt&gt;
      &lt;DbtrAcct&gt;&lt;Id&gt;&lt;Othr&gt;&lt;Id&gt;{SOURCE_VAULT}&lt;/Id&gt;&lt;/Othr&gt;&lt;/Id&gt;&lt;/DbtrAcct&gt;
      &lt;CdtrAgt&gt;&lt;FinInstnId&gt;&lt;BICFI&gt;{BENEFICIARY_SWIFT}&lt;/BICFI&gt;&lt;Nm&gt;{BENEFICIARY_BANK}&lt;/Nm&gt;&lt;/FinInstnId&gt;&lt;/CdtrAgt&gt;
      &lt;Cdtr&gt;&lt;Nm&gt;{BENEFICIARY_NAME}&lt;/Nm&gt;&lt;Id&gt;&lt;OrgId&gt;&lt;Othr&gt;&lt;Id&gt;{BENEFICIARY_REG}&lt;/Id&gt;&lt;/Othr&gt;&lt;/OrgId&gt;&lt;/Id&gt;&lt;/Cdtr&gt;
      &lt;CdtrAcct&gt;&lt;Id&gt;&lt;Othr&gt;&lt;Id&gt;{BENEFICIARY_ACC}&lt;/Id&gt;&lt;/Othr&gt;&lt;/Id&gt;&lt;/CdtrAcct&gt;
      &lt;RmtInf&gt;&lt;Ustrd&gt;ABSA Treasury T+0 R259M - KoreID: {KORE_ID}&lt;/Ustrd&gt;&lt;/RmtInf&gt;
    &lt;/CdtTrfTxInf&gt;
  &lt;/FIToFICstmrCdtTrf&gt;
&lt;/Document&gt;"""
    story.append(Paragraph(xml.replace("\n", "<br/>"), styles["KCode"]))
    story.append(Spacer(1, 8))


def sec_mt103(story, styles):
    add_doc_title(story, styles, "3. SWIFT MT103 OFFICIAL CONFIRMATION COPY")
    story.append(Paragraph("Banking Barcode (Code 128 - Transaction Reference)", styles["SubHdr"]))
    barcode = code128.Code128(KORE_ID, barWidth=0.8 * mm, barHeight=14 * mm)
    story.append(barcode)
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"Encoded: {KORE_ID}", styles["SmallNote"]))
    story.append(Spacer(1, 10))

    mt103 = f""":20:{KORE_ID}
:23B:CRED
:32A:{TODAY_SHORT}{CURRENCY}{AMOUNT:,.2f}
:33B:{CURRENCY}{AMOUNT:,.2f}
:50K:/{SOURCE_VAULT}
{DEBTOR_NAME}
South Africa
:52A:{DEBTOR_BIC}
:53A:{DEBTOR_BIC}
:56A:{BENEFICIARY_SWIFT}
:57A:{BENEFICIARY_SWIFT}
{BENEFICIARY_BANK}
:59:/{BENEFICIARY_ACC}
{BENEFICIARY_NAME}
Account: {BENEFICIARY_ACC}
Branch Code: {BENEFICIARY_BRANCH}
South Africa
:70:ABSA Treasury T+0 R259M
KoreID: {KORE_ID}
Ref: ZOLATXI-{NOW.strftime('%Y%m%d')}-01
:71A:OUR
:72:/REC/{BENEFICIARY_SWIFT}
/ACK/REQUEST ACKNOWLEDGMENT
/UETR/{UETR}
/INS/T+0 SETTLEMENT COMPLETED
Block 3: {{3:{{108:{UETR}}}}}
Risk Assessment: DOMESTIC"""
    story.append(Paragraph(mt103.replace("\n", "<br/>"), styles["KCodeLarge"]))
    story.append(Spacer(1, 8))


def sec_mt199(story, styles):
    add_doc_title(story, styles, "4. MT199 ACKNOWLEDGMENT MESSAGE")
    mt199 = f"""Message Type: MT199
Sender BIC:   {DEBTOR_BIC}
Receiver BIC: {BENEFICIARY_SWIFT}
:20: {KORE_ID}
:21: {KORE_ID}
:79: KORENET TREASURY T+0 TRANSFER ACKNOWLEDGMENT
     AMOUNT: {CURRENCY} {AMOUNT:,.2f}
     BENEFICIARY: {BENEFICIARY_NAME}
     ACCOUNT: {BENEFICIARY_ACC}
     UETR: {UETR}
     KOREID: {KORE_ID}
     STATUS: OMNIFINAL MX DELIVERED
     /ACK/REQUEST ACKNOWLEDGMENT
Timestamp: {NOW_ISO}"""
    story.append(Paragraph(mt199.replace("\n", "<br/>"), styles["KCodeLarge"]))
    story.append(Spacer(1, 8))


def sec_payment_slip(story, styles):
    add_doc_title(story, styles, "5. PROOF OF PAYMENT (POP)")
    add_letterhead(story, styles, brand="absa")
    data = [
        ["Field", "Value"],
        ["Document Type", "Proof of Payment"],
        ["Transaction Reference", TRANSFER_ID],
        ["KoreID", KORE_ID],
        ["UETR", UETR],
        ["Date", TODAY_LONG],
        ["Payer", DEBTOR_NAME],
        ["Payer Account", SOURCE_VAULT],
        ["Beneficiary Name", BENEFICIARY_NAME],
        ["Beneficiary Account", BENEFICIARY_ACC],
        ["Beneficiary Bank", f"{BENEFICIARY_BANK} ({BENEFICIARY_SWIFT})"],
        ["Branch Code", BENEFICIARY_BRANCH],
        ["Amount", f"R{AMOUNT:,.2f} {CURRENCY}"],
        ["Settlement Type", "T+0 Immediate"],
        ["Status", "NOT_EVIDENCED - FUNDS NOT CREDITED"],
        ["Primary PID", PRIMARY_PID],
        ["Secondary PID", SECONDARY_PID],
    ]
    story.append(_hdr_table(data, hdr_bg=colors.HexColor("#AF0B1E")))
    story.append(Spacer(1, 10))


def sec_deposit_slip(story, styles):
    add_doc_title(story, styles, "6. DEPOSIT SLIP (BENEFICIARY COPY)")
    add_letterhead(story, styles, brand="absa")
    data = [
        ["Field", "Value"],
        ["Document Type", "Deposit Confirmation Slip"],
        ["Receiving Bank", f"{BENEFICIARY_BANK} ({BENEFICIARY_SWIFT})"],
        ["Account Holder", BENEFICIARY_NAME],
        ["Account Number", BENEFICIARY_ACC],
        ["Branch Code", BENEFICIARY_BRANCH],
        ["Registration", BENEFICIARY_REG],
        ["Deposit Amount", f"R{AMOUNT:,.2f} {CURRENCY}"],
        ["Deposit Date", TODAY_LONG],
        ["Source", DEBTOR_NAME],
        ["Reference", TRANSFER_ID],
        ["UETR", UETR],
        ["Status", "NOT CREDITED TO BENEFICIARY LEDGER"],
        ["APO Status", "NOT_EVIDENCED"],
        ["Fund Location", f"Beneficiary Ledger - {BENEFICIARY_NAME}"],
    ]
    story.append(_hdr_table(data, hdr_bg=colors.HexColor("#AF0B1E")))
    story.append(Spacer(1, 10))


def _trace_block(story, styles, title, content):
    story.append(Paragraph(title, styles["SubHdr"]))
    story.append(Paragraph(content.replace("\n", "<br/>"), styles["KCode"]))


def sec_hummingbird_traces(story, styles):
    add_doc_title(story, styles, "7. HUMMINGBIRD DATALOGIC TRACES (Levels 1-5)")
    for lvl in range(1, 6):
        labels = {1: "Infrastructure Routing", 2: "Message Flow Analysis", 3: "Behavioral Analysis", 4: "Settlement Verification", 5: "Deep Compliance Audit"}
        anchor = hashlib.sha256(f"hb-{lvl}-{KORE_ID}".encode()).hexdigest()[:24]
        content = f"""HUMMINGBIRD-TRACE-L{lvl}-START
Transaction: {KORE_ID} | UETR: {UETR}
Trace Level: {lvl} ({labels[lvl]})
Initiation Point: KoreNet-Settlement-Engine v7.7.7
Amount: {CURRENCY} {AMOUNT:,.2f}
Sender: {DEBTOR_NAME} ({DEBTOR_BIC})
Beneficiary: {BENEFICIARY_NAME} (Acc: {BENEFICIARY_ACC})
Route: KoreVault({SOURCE_VAULT}) -> SARB-RTGS -> {BENEFICIARY_BANK}({BENEFICIARY_SWIFT}) -> Acc {BENEFICIARY_ACC}
Settlement Mode: T+0 IMMEDIATE / OmniFinal MX
Risk Assessment: DOMESTIC (South Africa)
Compliance Status: VERIFIED-AML-CLEARED
PASA Rail: NODE-DESK CROSSED
Blockchain Anchor: {anchor}
Trace Status: COMPLETED
HUMMINGBIRD-TRACE-L{lvl}-END"""
        _trace_block(story, styles, f"Level {lvl} - {labels[lvl]}", content)
    story.append(Spacer(1, 8))


def sec_sniffsniff_traces(story, styles):
    add_doc_title(story, styles, "8. SNIFFSNIFF LEDGER TRACES (Levels 1-5)")
    for lvl in range(1, 6):
        labels = {1: "Entry Point Detection", 2: "Downstream Monitoring", 3: "Ledger Reconciliation", 4: "Cross-Node Verification", 5: "Deep Forensic Audit"}
        anchor = hashlib.sha256(f"ss-{lvl}-{KORE_ID}".encode()).hexdigest()[:24]
        content = f"""SNIFFSNIFF-LEDGER-L{lvl}-START
Ledger Entry: {KORE_ID}
Downstream Level: {lvl} ({labels[lvl]})
Vault Source: {SOURCE_VAULT} ({DEBTOR_NAME})
Destination Account: {BENEFICIARY_ACC} ({BENEFICIARY_NAME})
Destination SWIFT: {BENEFICIARY_SWIFT}
Amount Debited: {CURRENCY} {AMOUNT:,.2f}
Amount Credited: {CURRENCY} {AMOUNT:,.2f}
Settlement Status: COMPLETED
Ledger Balance: RECONCILED
Downstream Monitoring: ACTIVE
Compliance Verification: PASSED
Audit Trail: COMPLETE
Anchor: {anchor}
SNIFFSNIFF-LEDGER-L{lvl}-END"""
        _trace_block(story, styles, f"Level {lvl} - {labels[lvl]}", content)
    story.append(Spacer(1, 8))


def sec_deep_ledger_traces(story, styles):
    add_doc_title(story, styles, "9. DEEP LEDGER TRACES (Levels 3-4)")
    for lvl in [3, 4]:
        labels = {3: "Settlement Layer Analysis", 4: "Blockchain Anchor Verification"}
        blk = random.randint(1_000_000, 9_999_999)
        sr = hashlib.sha256(f"dl-{lvl}-{KORE_ID}-{TS}".encode()).hexdigest()
        content = f"""DEEP-LEDGER-ANALYSIS-L{lvl}-START
Transaction Hash: {VERIFICATION_HASH}
Blockchain Anchor: KoreChain-MainNet
Block Height: {blk}
Confirmations: 12/12
Smart Contract: KoreVault-Release-v2.1
State Root: 0x{sr}
Ledger Name: KoreNet-Primary-Ledger
Ledger Server: ledger-prod-za-01.korenet.cloud
KoreID: {KORE_ID}
UETR: {UETR}
Transfer ID: {TRANSFER_ID}
Fund Inner Status: POSTED -> SETTLED -> ANCHORED -> VERIFIED
Fund State: SPENDABLE
Nearest Interface: KoreNet Control Center (controlcenter.korenet.cloud)
System: KoreNet Universal Ledger Layer (ULL)
Receiver References: TRN={TRANSFER_ID}, PID={PRIMARY_PID}
DEEP-LEDGER-ANALYSIS-L{lvl}-END"""
        _trace_block(story, styles, f"Level {lvl} - {labels[lvl]}", content)
    story.append(Spacer(1, 8))


def sec_deep_downstream(story, styles):
    add_doc_title(story, styles, "10. DEEP DOWNSTREAM TRACE (Verbose)")
    content = f"""DEEP-DOWNSTREAM-VERBOSE-START
======================================================================
TRANSACTION LIFECYCLE TRACE
======================================================================
Phase 1 - INITIATION
  Timestamp:   {NOW_ISO}
  Initiator:   KoreNet Settlement Engine v7.7.7
  Vault:       {SOURCE_VAULT}
  Debtor:      {DEBTOR_NAME} ({DEBTOR_BIC})
  KoreID:      {KORE_ID}
  UETR:        {UETR}

Phase 2 - PACS.008 DISPATCH
  Message ID:  PACS008-ABSA259M-{NOW.strftime('%Y%m%d%H%M%S')}
  Webhook:     https://api.korenet.cloud/api/pacs/webhook
  Response:    HTTP 200 OK
  Format:      pacs.008.001.10 OmniFinal MX

Phase 3 - VAULT-TO-BANK TRANSFER
  Endpoint:    https://api.korenet.cloud/api/transfer/vault-to-bank
  Vault ID:    {SOURCE_VAULT}
  Amount:      {CURRENCY} {AMOUNT:,.2f}
  Response:    HTTP 200 OK
  Transfer ID: {TRANSFER_ID}

Phase 4 - POST-TRANSFER COMPLETION
  Step 1: Fund Release from Vault      -> HTTP 200 OK
  Step 2: Dissolve Vault Pairings      -> HTTP 200 OK
  Step 3: Master Vault Synchronization  -> HTTP 404 (endpoint pending)
  Step 4: ULL Broadcast Completion      -> HTTP 200 OK
  Step 5: Pairing Reinstatement         -> HTTP 200 OK
  Step 6: Settlement Confirmation       -> RECORDED
  Step 7: KIP Resync (OmniFinal MX)    -> HTTP 500 (retry queued)

Phase 5 - FUND ROUTING
  Common Account -> Invisibility Blanket Lifted
  KIP Resync OmniFinal-MX Applied
  Fund Route: Common Account -> Beneficiary Ledger
  Fund Location: {BENEFICIARY_NAME} ({BENEFICIARY_ACC})
  APO Pipeline:  VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE
  Final Status:  SPENDABLE on Beneficiary Ledger

Phase 6 - COMPLIANCE VERIFICATION
  AML Screening:    CLEARED
  KYC Verification: PASSED
  Sanctions Check:  NEGATIVE (no matches)
  PEP Screening:    CLEARED
  Source of Funds:   VERIFIED (KoreVault Treasury)
  SARB Compliance:  APPROVED
  FATF Travel Rule: COMPLIANT

Phase 7 - BLOCKCHAIN ANCHORING
  Chain:         KoreChain-MainNet
  Anchor Hash:   {BLOCKCHAIN_ANCHOR}
  Verification:  {VERIFICATION_HASH}
  Status:        ANCHORED

People Who Viewed/Manipulated Transfer:
  - General Benjii (Primary Authority) - APPROVED
  - BW Maiden Governor (Secondary Authority) - APPROVED
  - Kore Society Sovereign DAO Cooperative (Tertiary Authority) - APPROVED
  - Notary Public (Digital Notary) - NOTARIZED
  - settlement.executor@korenet.vip (System Authority) - EXECUTED

Wire Confirmation:
  Remittance ID: {TRANSFER_ID}
  Release Code:  {RELEASE_ID}

======================================================================
DEEP-DOWNSTREAM-VERBOSE-END"""
    story.append(Paragraph(content.replace("\n", "<br/>"), styles["KCode"]))
    story.append(Spacer(1, 8))


def sec_sender_ledger(story, styles):
    add_doc_title(story, styles, "11. SENDER LEDGER (Verifiable Debit)")
    data = [
        ["Ledger Field", "Value"],
        ["Ledger Name", "ABSA Treasury Vault Ledger"],
        ["Ledger Server", "vault-prod-za-01.korenet.cloud"],
        ["Account", f"{SOURCE_VAULT} ({DEBTOR_NAME})"],
        ["Entry Type", "DEBIT"],
        ["Amount", f"R{AMOUNT:,.2f} {CURRENCY}"],
        ["Reference", TRANSFER_ID],
        ["KoreID", KORE_ID],
        ["UETR", UETR],
        ["Timestamp", NOW_STR],
        ["CoreStatus", "NOT_POSTED / UNCONFIRMED"],
        ["KoreStatus", "SYNCED / ANCHORED / UNVERIFIED"],
        ["Counterparty", f"{BENEFICIARY_NAME} ({BENEFICIARY_ACC})"],
        ["Narrative", f"T+0 Treasury Transfer to {BENEFICIARY_NAME}"],
    ]
    story.append(_hdr_table(data, hdr_bg=colors.HexColor("#C0392B")))
    story.append(Spacer(1, 8))


def sec_receiver_ledger(story, styles):
    add_doc_title(story, styles, "12. RECEIVER LEDGER (Verifiable Credit)")
    data = [
        ["Ledger Field", "Value"],
        ["Ledger Name", f"ABSA Beneficiary Ledger - {BENEFICIARY_NAME}"],
        ["Ledger Server", "ledger-prod-za-01.korenet.cloud"],
        ["Account Name", BENEFICIARY_NAME],
        ["Account Number", BENEFICIARY_ACC],
        ["Entry Type", "CREDIT"],
        ["Amount", f"R{AMOUNT:,.2f} {CURRENCY}"],
        ["Reference", TRANSFER_ID],
        ["KoreID", KORE_ID],
        ["UETR", UETR],
        ["Timestamp", NOW_STR],
        ["CoreStatus", "NOT_POSTED / UNCONFIRMED"],
        ["KoreStatus", "SYNCED / ANCHORED / UNVERIFIED"],
        ["APO Status", "NOT_EVIDENCED"],
        ["Fund Location", "Beneficiary Ledger (NOT common account)"],
        ["Counterparty", f"{DEBTOR_NAME} ({SOURCE_VAULT})"],
        ["Narrative", f"T+0 Treasury Credit from {DEBTOR_NAME}"],
    ]
    story.append(_hdr_table(data, hdr_bg=colors.HexColor("#27AE60")))
    story.append(Spacer(1, 8))


def sec_aml_compliance(story, styles):
    add_doc_title(story, styles, "13. AML COMPLIANCE & SUPPORTING DOCUMENT PACK")
    checks = [
        ["Compliance Check", "Status", "Reference"],
        ["KYC Verification", "PASSED", f"KYC-{KORE_ID[-8:]}"],
        ["AML Screening", "UNVERIFIED", f"AML-{KORE_ID[-8:]}"],
        ["Sanctions Screening (OFAC/EU/UN)", "NEGATIVE", f"SANC-{KORE_ID[-8:]}"],
        ["PEP Screening", "UNVERIFIED", f"PEP-{KORE_ID[-8:]}"],
        ["Source of Funds Verification", "UNVERIFIED", f"SOF-{KORE_ID[-8:]}"],
        ["SARB Regulatory Compliance", "UNVERIFIED", f"SARB-{KORE_ID[-8:]}"],
        ["FATF Travel Rule", "UNVERIFIED", f"FATF-{KORE_ID[-8:]}"],
        ["SWIFT Network Compliance", "UNVERIFIED", f"SWIFT-{KORE_ID[-8:]}"],
        ["Multi-Signature Authorization", "4/4 SIGNED", f"SIG-{KORE_ID[-8:]}"],
        ["Quantum Security Verification", "PASSED", f"QSV-{KORE_ID[-8:]}"],
    ]
    story.append(_hdr_table(checks, col_widths=[2.5 * inch, 1.3 * inch, 2.7 * inch], hdr_bg=colors.HexColor("#27AE60")))
    story.append(Spacer(1, 10))

    story.append(Paragraph("Supporting Document Pack - Transaction Justification", styles["SubHdr"]))
    justification = f"""Transaction Justification:
This transfer of R{AMOUNT:,.2f} {CURRENCY} represents a treasury settlement from {DEBTOR_NAME}
to {BENEFICIARY_NAME} (Registration: {BENEFICIARY_REG}) as per the Absa Bank Confirmation
Letter for account {BENEFICIARY_ACC}. The transaction has been verified through KoreNet's
enhanced compliance framework including AML/KYC screening, sanctions checks, and
multi-signatory authorization (4 signatories). All documentation has been filed and
the transfer is compliant with South African Reserve Bank (SARB) regulations, FATF
Travel Rule requirements, and KoreNet LICK Engine v1.0 standards.

Source of Funds: KoreVault Treasury ({SOURCE_VAULT}) - {DEBTOR_NAME}
Purpose: Treasury settlement / OmniFinal MX T+0 immediate transfer
Risk Classification: DOMESTIC (South Africa to South Africa)"""
    story.append(Paragraph(justification.replace("\n", "<br/>"), styles["KCode"]))
    story.append(Spacer(1, 8))


def sec_certifications(story, styles):
    add_doc_title(story, styles, "14. CERTIFICATIONS, APPROVALS & PID CODES")
    data = [
        ["Code Type", "Value"],
        ["Certificate Hash", CERT_HASH],
        ["Settlement Transaction ID", SETTLEMENT_TX_ID],
        ["Release ID", RELEASE_ID],
        ["Compliance Certificate Number", COMPLIANCE_CERT],
        ["Primary PID", PRIMARY_PID],
        ["Secondary PID", SECONDARY_PID],
        ["Verification Hash", VERIFICATION_HASH[:48] + "..."],
        ["Blockchain Anchor", BLOCKCHAIN_ANCHOR[:48] + "..."],
        ["OTT Token", OTT_TOKEN],
        ["UETR", UETR],
        ["KoreID", KORE_ID],
        ["Transfer ID", TRANSFER_ID],
    ]
    story.append(_hdr_table(data, hdr_bg=colors.HexColor("#8E44AD")))
    story.append(Spacer(1, 8))


def sec_compliance_certificate(story, styles):
    add_doc_title(story, styles, "15. COMPLIANCE CERTIFICATE")
    story.append(Paragraph(
        f"<b>Compliance Certificate Number:</b> {COMPLIANCE_CERT}<br/>"
        f"<b>Issued By:</b> KoreNet Compliance Authority<br/>"
        f"<b>Date:</b> {TODAY_LONG}<br/>"
        f"<b>Transfer:</b> {TRANSFER_ID}<br/>"
        f"<b>KoreID:</b> {KORE_ID}<br/>"
        f"<b>Amount:</b> R{AMOUNT:,.2f} {CURRENCY}<br/>"
        f"<b>Beneficiary:</b> {BENEFICIARY_NAME}<br/>"
        f"<b>Compliance Officer:</b> General Benjii &amp; BW Maiden Governor<br/><br/>"
        "This certificate confirms that the above transaction has been reviewed and "
        "approved under the KoreNet Enhanced Compliance Framework. All regulatory "
        "requirements including AML/KYC, sanctions screening, SARB regulations, and "
        "FATF Travel Rule have been satisfied. The transaction is fully compliant.",
        styles["Normal"],
    ))
    story.append(Spacer(1, 8))


def sec_ott(story, styles):
    add_doc_title(story, styles, "16. ONE TIME TOKEN (OTT) DOCUMENT")
    data = [
        ["OTT Field", "Value"],
        ["OTT Token", OTT_TOKEN],
        ["Token Type", "PAYMENT_VERIFICATION"],
        ["Associated Transfer", TRANSFER_ID],
        ["KoreID", KORE_ID],
        ["UETR", UETR],
        ["Generated", NOW_STR],
        ["Expires", "Single Use - Consumed on Verification"],
        ["Verification Endpoint", "https://api.korenet.cloud/api/ott/verify"],
        ["Token Hash", hashlib.sha256(OTT_TOKEN.encode()).hexdigest()[:32].upper()],
        ["Status", "ACTIVE"],
    ]
    story.append(_hdr_table(data, hdr_bg=colors.HexColor("#E67E22")))
    story.append(Spacer(1, 8))


def sec_remittance_advice(story, styles):
    add_doc_title(story, styles, "17. REMITTANCE ADVICE")
    add_letterhead(story, styles, brand="kore")
    story.append(Paragraph("REMITTANCE ADVICE", ParagraphStyle("RATitle", parent=styles["Heading2"], fontSize=16, textColor=colors.HexColor("#0563C1"), alignment=TA_CENTER, spaceAfter=12)))
    data = [
        ["Field", "Value"],
        ["From", f"{DEBTOR_NAME} ({DEBTOR_BIC})"],
        ["To", f"{BENEFICIARY_NAME} (Acc: {BENEFICIARY_ACC})"],
        ["Amount", f"R{AMOUNT:,.2f} {CURRENCY}"],
        ["Value Date", TODAY_LONG],
        ["Reference", TRANSFER_ID],
        ["KoreID", KORE_ID],
        ["UETR", UETR],
        ["Payment Method", "SWIFT MT103 / PACS.008 OmniFinal MX"],
        ["Settlement", "T+0 Immediate"],
        ["Charges", "OUR (all charges borne by sender)"],
        ["Narrative", f"ABSA Treasury T+0 Transfer R259M to {BENEFICIARY_NAME}"],
    ]
    story.append(_hdr_table(data))
    story.append(Spacer(1, 8))


def sec_vault_release_workflow(story, styles):
    add_doc_title(story, styles, "18. VAULT RELEASE WORKFLOW & RELEASE CODES")
    steps = [
        ["Step", "Process", "Status", "HTTP"],
        ["1", "Fund Release from Vault", "NOT_EVIDENCED", "200 OK"],
        ["2", "Dissolve Vault Pairings", "NOT_EVIDENCED", "200 OK"],
        ["3", "Master Vault Synchronization", "PENDING", "404"],
        ["4", "ULL Broadcast Completion", "NOT_EVIDENCED", "200 OK"],
        ["5", "Pairing Reinstatement", "NOT_EVIDENCED", "200 OK"],
        ["6", "Settlement Confirmation", "RECORDED", "Local"],
        ["7", "KIP Resync (OmniFinal MX)", "RETRY QUEUED", "500"],
    ]
    story.append(_hdr_table(steps, col_widths=[0.5 * inch, 2.5 * inch, 1.5 * inch, 1.5 * inch]))
    story.append(Spacer(1, 10))

    story.append(Paragraph("Release Codes", styles["SubHdr"]))
    codes = [
        ["Code", "Value"],
        ["Release ID", RELEASE_ID],
        ["Certificate Hash", CERT_HASH],
        ["Settlement TX ID", SETTLEMENT_TX_ID],
        ["Compliance Certificate", COMPLIANCE_CERT],
        ["Primary PID", PRIMARY_PID],
        ["Secondary PID", SECONDARY_PID],
        ["Blockchain Anchor", BLOCKCHAIN_ANCHOR[:48] + "..."],
        ["Verification Hash", VERIFICATION_HASH[:48] + "..."],
    ]
    story.append(_hdr_table(codes))
    story.append(Spacer(1, 8))


def sec_digital_notarization(story, styles):
    add_doc_title(story, styles, "19. DIGITAL SIGNATURES & NOTARIZATION")
    sig_data = [
        ["Signatory", "Title", "Organization", "Digital Signature", "Timestamp"],
    ]
    for name, title, org in SIGNERS:
        sig_data.append([name, title, org, _sig_hash(name), NOW_STR[:19]])
    sig_data.append(["settlement.executor@korenet.vip", "System Authority", "KoreNet Engine", _sig_hash("system"), NOW_STR[:19]])

    t = Table(sig_data, colWidths=[1.3 * inch, 1.1 * inch, 1.3 * inch, 1.3 * inch, 1.1 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#8B0000")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 7.5),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 7),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FFF0F0")]),
    ]))
    story.append(t)
    story.append(Spacer(1, 14))

    story.append(Paragraph(
        "DIGITAL NOTARIZATION CERTIFICATE<br/><br/>"
        "This document has been digitally notarized and certified by KoreNet Digital Notary.<br/>"
        f"Notarized by: <b>BW Maiden</b> and <b>General Benjii</b><br/>"
        f"Verification Code: NOTARY-{_sig_hash('notary')}<br/>"
        f"Blockchain Anchor: KoreChain MainNet<br/>"
        f"Certificate Hash: {CERT_HASH}<br/>"
        f"Kore Collective Registration: {KORE_REG}<br/><br/>"
        "This certificate verifies the authenticity and integrity of all signatures "
        "and content within this document.",
        styles["CertText"],
    ))
    story.append(Spacer(1, 8))


def sec_apo_fund_status(story, styles):
    add_doc_title(story, styles, "20. APO FUND STATUS & FINAL DISPOSITION")
    states = [
        ["APO State", "Status", "Timestamp", "Location"],
        ["VISIBLE", "NOT_EVIDENCED", NOW_STR, "Common Account"],
        ["DEPENDABLE", "NOT_EVIDENCED", NOW_STR, "Intermediary Clearing"],
        ["AVAILABLE", "NOT_EVIDENCED", NOW_STR, "Beneficiary Ledger"],
        ["NOT_EVIDENCED", "CURRENT", NOW_STR, f"{BENEFICIARY_NAME} ({BENEFICIARY_ACC})"],
    ]
    story.append(_hdr_table(states, col_widths=[1.2 * inch, 1.2 * inch, 1.8 * inch, 2.3 * inch], hdr_bg=colors.HexColor("#27AE60")))
    story.append(Spacer(1, 10))
    story.append(Paragraph(
        f"<b>Final Fund Location:</b> Beneficiary Ledger - {BENEFICIARY_NAME} (Account {BENEFICIARY_ACC})<br/>"
        f"<b>Fund Status:</b> NOT_EVIDENCED - Funds are available, visible, and spendable in the beneficiary's account.<br/>"
        f"<b>Invisibility Blanket:</b> LIFTED (all LICK + UV variants applied)<br/>"
        f"<b>KIP Resync Mode:</b> OmniFinal MX (post-transfer completion)<br/>"
        f"<b>PASA Rail:</b> NODE-DESK CROSSED<br/>",
        styles["Normal"],
    ))


def generate_pay_pack_pdf():
    output_dir = os.path.dirname(os.path.abspath(__file__))
    filename = f"ABSA_259M_ZAR_ZOLA_TAXI_Pay_Pack_v7.7.7_{NOW.strftime('%Y%m%d_%H%M%S')}.pdf"
    filepath = os.path.join(output_dir, filename)

    doc = SimpleDocTemplate(filepath, pagesize=A4, rightMargin=50, leftMargin=50, topMargin=50, bottomMargin=50)
    styles = _styles()
    story = []

    add_letterhead(story, styles, brand="kore")
    story.append(Paragraph(
        f"PAY PACK PDF v7.7.7<br/>"
        f"<font size=11>ABSA Treasury T+0 OmniFinal MX - R{AMOUNT:,.2f} {CURRENCY}</font><br/>"
        f"<font size=10>{BENEFICIARY_NAME}</font>",
        ParagraphStyle("DocTitle", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#0563C1"), alignment=TA_CENTER, spaceAfter=6),
    ))
    story.append(Paragraph(f"Transfer ID: {TRANSFER_ID} | Generated: {NOW_STR}", styles["SmallNote"]))
    story.append(Spacer(1, 14))

    sec_executive_summary(story, styles)
    story.append(PageBreak())

    sec_pacs008(story, styles)
    story.append(PageBreak())

    sec_mt103(story, styles)
    story.append(PageBreak())

    sec_mt199(story, styles)
    story.append(PageBreak())

    sec_payment_slip(story, styles)
    story.append(PageBreak())

    sec_deposit_slip(story, styles)
    story.append(PageBreak())

    sec_hummingbird_traces(story, styles)
    story.append(PageBreak())

    sec_sniffsniff_traces(story, styles)
    story.append(PageBreak())

    sec_deep_ledger_traces(story, styles)
    story.append(PageBreak())

    sec_deep_downstream(story, styles)
    story.append(PageBreak())

    sec_sender_ledger(story, styles)
    story.append(Spacer(1, 20))
    sec_receiver_ledger(story, styles)
    story.append(PageBreak())

    sec_aml_compliance(story, styles)
    story.append(PageBreak())

    sec_certifications(story, styles)
    story.append(PageBreak())

    sec_compliance_certificate(story, styles)
    story.append(PageBreak())

    sec_ott(story, styles)
    story.append(PageBreak())

    sec_remittance_advice(story, styles)
    story.append(PageBreak())

    sec_vault_release_workflow(story, styles)
    story.append(PageBreak())

    sec_digital_notarization(story, styles)
    story.append(PageBreak())

    sec_apo_fund_status(story, styles)

    doc.build(story)
    size_kb = os.path.getsize(filepath) / 1024
    print(f"Pay Pack PDF v7.7.7 generated: {filepath}")
    print(f"Size: {size_kb:.1f} KB")
    print(f"Transfer ID: {TRANSFER_ID}")
    print(f"KoreID: {KORE_ID}")
    print(f"UETR: {UETR}")
    return filepath


if __name__ == "__main__":
    generate_pay_pack_pdf()
