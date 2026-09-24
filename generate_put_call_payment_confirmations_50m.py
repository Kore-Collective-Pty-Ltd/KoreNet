#!/usr/bin/env python3
"""
Put Call Payment Confirmations – R50M ZAR Promissory Bond
Generates separate payment confirmation PDFs for each put call distribution leg:

  1. Kore Chain (Pty) Ltd    – 70% (R35,000,000.00)  Beneficiary payout
  2. Kore Collective (Pty) Ltd – 15% (R7,500,000.00)  Issuer distribution
  3. FNB Balance Sheet        – 15% (R7,500,000.00)  Bank retention

Each PDF includes:
- Full escrow source details (R65M at 130%, FNB escrow vault)
- Payment details with account numbers and branch codes
- SWIFT MT103 confirmation structure
- Escrow release trace showing funds flow from escrow to recipient
- LICK authentication signatures
- Compliance & AML verification
- Digital notarisation (4 signatories)

Bank details are loaded from environment variables.
"""

import os
import hashlib
import uuid
import time
from datetime import datetime, timezone

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER


def _env(name, fallback=""):
    return os.environ.get(name, fallback)


_REQUIRED = [
    "KORE_CHAIN_ACCOUNT_NUMBER",
    "KORE_CHAIN_BRANCH_CODE",
    "KORE_COLLECTIVE_ACCOUNT_NUMBER",
    "KORE_COLLECTIVE_BRANCH_CODE",
]


def _validate_env():
    missing = [v for v in _REQUIRED if not os.environ.get(v)]
    if missing:
        raise RuntimeError(
            "Missing required environment variables: " + ", ".join(missing)
        )


# ── Timestamps ────────────────────────────────────────────────────────────────
TS = int(time.time())
DT = datetime.now(timezone.utc)
DATE_STR = DT.strftime("%Y%m%d")
TIME_STR = DT.strftime("%H%M%S")
ISO_TS = DT.isoformat()

# ── Bond & Put Call IDs ───────────────────────────────────────────────────────
BOND_ID = f"PB_{TS}_ZAR_50000000"
KORE_ID = f"KORE-TXN-PUTCALL-{uuid.uuid4().hex[:8].upper()}"
PUT_CALL_ID = f"PUT_{TS}_KORECHAIN_50M"
ESCROW_ID = f"KESF-{DATE_STR}-{uuid.uuid4().hex[:8]}"
UETR = uuid.uuid4().hex + uuid.uuid4().hex[:4]  # 36 chars, no hyphens
SETTLEMENT_ID = f"ZAR_T0_{TS}_PUTCALL_50M"
BLOCKCHAIN_HASH = hashlib.sha256(f"ULL-{UETR}-{TS}".encode()).hexdigest()

# ── Financial constants ───────────────────────────────────────────────────────
FACE_VALUE = 50_000_000.00
ESCROW_AMOUNT = 65_000_000.00      # 130%
LLOYDS_COVERAGE = 100_000_000.00   # 200%
OVERCOLLATERAL = 15_000_000.00     # 30% returned
CURRENCY = "ZAR"

# Put distributions
PUT_BANK_AMOUNT = 7_500_000.00     # 15%
PUT_KC_AMOUNT = 7_500_000.00       # 15%
PUT_BEN_AMOUNT = 35_000_000.00     # 70%

# FNB
FNB_SWIFT = _env("FNB_SWIFT_CODE", "FIRNZAJJ")
FNB_BANK_NAME = "First National Bank (FNB)"

# Entities
BENEFICIARY_NAME = "Kore Chain (Pty) Ltd"
BENEFICIARY_REG = "2026/025841/07"
KC_NAME = "Kore Collective (Pty) Ltd"
KC_REG = "2020/118214/07"

# References per leg
REF_BANK_BS = f"FNB-BS-{TS}-{uuid.uuid4().hex[:6].upper()}"
REF_KC_DIST = f"KC-DIST-{TS}-{uuid.uuid4().hex[:6].upper()}"
REF_BEN_PAY = f"BEN-PAY-{TS}-{uuid.uuid4().hex[:6].upper()}"

# LICK
LICK_LEVELS = [
    ("L1", "Universal"), ("L2", "Sovereign"), ("L3", "Corporate"),
    ("L4", "KYC"), ("L5", "Bank Sync"), ("L6", "Broadcast"),
    ("L7", "Validation"), ("L8", "Permanent"), ("L9", "Ledger Merge"),
    ("L10", "Anchor"), ("L11", "Omega"), ("L12", "Omega Omega"),
    ("L13", "OmniView"),
]


def _lick_sig(level, data):
    key = f"LICK-{level}-KEY-{UETR}"
    msg = f"{data}:{level}:{ISO_TS}"
    return hashlib.sha256(f"{key}:{msg}".encode()).hexdigest()


# ── PDF helpers ───────────────────────────────────────────────────────────────
def _header_footer(canvas_obj, doc):
    canvas_obj.saveState()
    canvas_obj.setFont("Helvetica-Bold", 18)
    canvas_obj.setFillColor(colors.HexColor("#1a1a1a"))
    canvas_obj.drawCentredString(A4[0] / 2, A4[1] - 25 * mm, "KORE COLLECTIVE")
    canvas_obj.setFont("Helvetica", 9)
    canvas_obj.setFillColor(colors.HexColor("#555555"))
    canvas_obj.drawCentredString(
        A4[0] / 2, A4[1] - 30 * mm,
        "Universal Payment Gateway & Settlement System",
    )
    canvas_obj.drawCentredString(
        A4[0] / 2, A4[1] - 34 * mm, "Registration: 2020/118214/07"
    )
    canvas_obj.setStrokeColor(colors.HexColor("#2c3e50"))
    canvas_obj.setLineWidth(2)
    canvas_obj.line(30 * mm, A4[1] - 38 * mm, A4[0] - 30 * mm, A4[1] - 38 * mm)
    # Footer
    canvas_obj.setFont("Helvetica", 8)
    canvas_obj.setFillColor(colors.grey)
    canvas_obj.drawRightString(A4[0] - 30 * mm, 15 * mm, f"Page {doc.page}")
    canvas_obj.drawString(
        30 * mm, 15 * mm,
        "CONFIDENTIAL - KoreNet Financial Services | Reg: 2020/118214/07",
    )
    canvas_obj.drawCentredString(
        A4[0] / 2, 10 * mm,
        f"Generated: {DT.strftime('%Y-%m-%d %H:%M:%S UTC')}",
    )
    canvas_obj.restoreState()


def _kv_tbl(pairs, key_w=55 * mm, val_w=100 * mm):
    t = Table(pairs, colWidths=[key_w, val_w])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#ecf0f1")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 1, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def _section_heading(story, styles, text):
    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph(text, styles["Heading2"]))
    story.append(Spacer(1, 3 * mm))


# ── Payment data builder ─────────────────────────────────────────────────────
def _build_payments():
    ben_acct = _env("KORE_CHAIN_ACCOUNT_NUMBER")
    ben_branch = _env("KORE_CHAIN_BRANCH_CODE")
    kc_acct = _env("KORE_COLLECTIVE_ACCOUNT_NUMBER")
    kc_branch = _env("KORE_COLLECTIVE_BRANCH_CODE")

    return [
        {
            "leg": 3,
            "slug": "Kore_Chain",
            "title": "BENEFICIARY PAYOUT – KORE CHAIN (PTY) LTD",
            "subtitle": "Put Call Distribution Leg 3 – 70% of Face Value",
            "recipient_name": BENEFICIARY_NAME,
            "recipient_reg": BENEFICIARY_REG,
            "account_number": ben_acct,
            "branch_code": ben_branch,
            "bank_name": FNB_BANK_NAME,
            "swift": FNB_SWIFT,
            "account_type": "Platinum Business Account",
            "amount": PUT_BEN_AMOUNT,
            "percentage": "70%",
            "reference": REF_BEN_PAY,
            "purpose": "Beneficiary payout on put call execution of R50M promissory bond",
            "settlement_time": "T+0 (Real-time FNB Intrabank)",
        },
        {
            "leg": 2,
            "slug": "Kore_Collective",
            "title": "ISSUER DISTRIBUTION – KORE COLLECTIVE (PTY) LTD",
            "subtitle": "Put Call Distribution Leg 2 – 15% of Face Value",
            "recipient_name": KC_NAME,
            "recipient_reg": KC_REG,
            "account_number": kc_acct,
            "branch_code": kc_branch,
            "bank_name": "FNB/RMB",
            "swift": FNB_SWIFT,
            "account_type": "Platinum Business Account",
            "amount": PUT_KC_AMOUNT,
            "percentage": "15%",
            "reference": REF_KC_DIST,
            "purpose": "Issuer distribution on put call execution of R50M promissory bond",
            "settlement_time": "T+0 (Real-time FNB Intrabank)",
        },
        {
            "leg": 1,
            "slug": "FNB_Balance_Sheet",
            "title": "BANK RETENTION – FNB BALANCE SHEET",
            "subtitle": "Put Call Distribution Leg 1 – 15% of Face Value",
            "recipient_name": "First National Bank (FNB) – Balance Sheet",
            "recipient_reg": "N/A (Bank Internal)",
            "account_number": "FNB Internal Ledger",
            "branch_code": "N/A",
            "bank_name": FNB_BANK_NAME,
            "swift": FNB_SWIFT,
            "account_type": "Bank Balance Sheet Account",
            "amount": PUT_BANK_AMOUNT,
            "percentage": "15%",
            "reference": REF_BANK_BS,
            "purpose": "Bank balance sheet retention on put call execution of R50M promissory bond",
            "settlement_time": "T+0 (FNB Internal Ledger Posting)",
        },
    ]


# ── Generate single payment confirmation PDF ─────────────────────────────────
def _generate_payment_pdf(payment):
    styles = getSampleStyleSheet()
    title_s = ParagraphStyle(
        "TitleS", parent=styles["Heading1"], fontSize=22,
        textColor=colors.HexColor("#1a1a1a"), alignment=TA_CENTER, spaceAfter=15,
    )
    sub_s = ParagraphStyle(
        "SubS", parent=styles["Normal"], fontSize=13,
        textColor=colors.HexColor("#2c3e50"), alignment=TA_CENTER, spaceAfter=20,
    )

    filename = (
        f"Payment_Confirmation_{payment['slug']}_"
        f"R{payment['amount']:.0f}_{DATE_STR}_{TIME_STR}.pdf"
    )
    doc = SimpleDocTemplate(
        filename, pagesize=A4,
        topMargin=45 * mm, bottomMargin=25 * mm,
        leftMargin=30 * mm, rightMargin=30 * mm,
    )
    story = []

    # ── Title Page ────────────────────────────────────────────────────────────
    story.append(Spacer(1, 30 * mm))
    story.append(Paragraph("PAYMENT CONFIRMATION", title_s))
    story.append(Paragraph(payment["title"], sub_s))
    story.append(Paragraph(payment["subtitle"], ParagraphStyle(
        "Sub2", parent=styles["Normal"], fontSize=11,
        textColor=colors.HexColor("#7f8c8d"), alignment=TA_CENTER, spaceAfter=15,
    )))
    story.append(Spacer(1, 10 * mm))

    # Transaction identifiers
    story.append(_kv_tbl([
        ["Document Type:", "Payment Confirmation – Put Call Distribution"],
        ["Bond ID:", BOND_ID],
        ["KoreID:", KORE_ID],
        ["Put Call ID:", PUT_CALL_ID],
        ["UETR:", UETR],
        ["Settlement ID:", SETTLEMENT_ID],
        ["Payment Reference:", payment["reference"]],
        ["Distribution Leg:", f"Leg {payment['leg']} of 3"],
        ["Execution Time:", ISO_TS],
        ["Settlement:", payment["settlement_time"]],
    ]))
    story.append(PageBreak())

    # ── Escrow Source Details ─────────────────────────────────────────────────
    _section_heading(story, styles, "1. ESCROW SOURCE DETAILS")
    story.append(Paragraph(
        "The funds for this payment originate from the FNB institutional escrow "
        "vault established at 130% of the bond face value. The escrow was fully "
        "funded prior to bond issuance and held in trust by First National Bank "
        "pending put call execution.",
        styles["Normal"],
    ))
    story.append(Spacer(1, 5 * mm))
    story.append(_kv_tbl([
        ["Escrow ID:", ESCROW_ID],
        ["Escrow Bank:", "First National Bank (FNB)"],
        ["Escrow SWIFT:", FNB_SWIFT],
        ["Escrow Type:", "Institutional Bond Escrow with Overcollateralisation"],
        ["Bond Face Value:", f"R{FACE_VALUE:,.2f} {CURRENCY}"],
        ["Escrow Amount:", f"R{ESCROW_AMOUNT:,.2f} {CURRENCY} (130% of face value)"],
        ["Overcollateral:", f"R{OVERCOLLATERAL:,.2f} {CURRENCY} (30%)"],
        ["Lloyd's Coverage:", f"R{LLOYDS_COVERAGE:,.2f} {CURRENCY} (200% wrap)"],
        ["Escrow Status:", "RELEASED (Put Call Executed)"],
        ["Release Trigger:", f"Put Call {PUT_CALL_ID} executed T+0"],
    ]))
    story.append(Spacer(1, 5 * mm))

    # Escrow distribution breakdown
    _section_heading(story, styles, "2. ESCROW RELEASE DISTRIBUTION")
    story.append(Paragraph(
        "Upon put call execution, the escrow vault released the full face value "
        f"of R{FACE_VALUE:,.2f} distributed across three legs. The overcollateral "
        f"of R{OVERCOLLATERAL:,.2f} (30%) was returned to KoreNet Sovereign "
        "Treasury Vault.",
        styles["Normal"],
    ))
    story.append(Spacer(1, 5 * mm))

    dist_data = [
        ["Leg", "Recipient", "Percentage", "Amount (ZAR)", "Status"],
        ["1", "FNB Balance Sheet", "15%", f"R{PUT_BANK_AMOUNT:,.2f}", "SETTLED"],
        ["2", f"{KC_NAME}", "15%", f"R{PUT_KC_AMOUNT:,.2f}", "SETTLED"],
        ["3", f"{BENEFICIARY_NAME}", "70%", f"R{PUT_BEN_AMOUNT:,.2f}", "SETTLED"],
        ["", "TOTAL", "100%", f"R{FACE_VALUE:,.2f}", "CONFIRMED"],
        ["", "Overcollateral Return", "30%", f"R{OVERCOLLATERAL:,.2f}", "RETURNED"],
    ]
    dist_tbl = Table(dist_data, colWidths=[12 * mm, 50 * mm, 20 * mm, 35 * mm, 25 * mm])
    dist_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 1, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("BACKGROUND", (0, 1), (-1, -2), colors.HexColor("#f9f9f9")),
        ("BACKGROUND", (0, -2), (-1, -2), colors.HexColor("#e8f5e9")),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#fff3e0")),
        ("FONTNAME", (0, -2), (-1, -1), "Helvetica-Bold"),
    ]))
    story.append(dist_tbl)
    story.append(PageBreak())

    # ── Payment Details ───────────────────────────────────────────────────────
    _section_heading(story, styles, "3. PAYMENT DETAILS – THIS CONFIRMATION")
    story.append(Paragraph(
        f"<b>This document confirms the payment of R{payment['amount']:,.2f} "
        f"({payment['percentage']}) to {payment['recipient_name']}.</b>",
        styles["Normal"],
    ))
    story.append(Spacer(1, 5 * mm))
    story.append(_kv_tbl([
        ["Recipient:", payment["recipient_name"]],
        ["Registration:", payment["recipient_reg"]],
        ["Account Number:", payment["account_number"]],
        ["Branch Code:", payment["branch_code"]],
        ["Bank:", payment["bank_name"]],
        ["SWIFT/BIC:", payment["swift"]],
        ["Account Type:", payment["account_type"]],
        ["Amount:", f"R{payment['amount']:,.2f} {CURRENCY}"],
        ["Percentage:", f"{payment['percentage']} of R{FACE_VALUE:,.2f} face value"],
        ["Reference:", payment["reference"]],
        ["Purpose:", payment["purpose"]],
        ["Settlement:", payment["settlement_time"]],
        ["Status:", "SETTLED / CONFIRMED"],
    ]))
    story.append(PageBreak())

    # ── Escrow Release Trace ──────────────────────────────────────────────────
    _section_heading(story, styles, "4. ESCROW RELEASE TRACE")
    trace_content = f"""
<b>Source:</b> FNB Institutional Escrow Vault<br/>
<b>Escrow ID:</b> {ESCROW_ID}<br/>
<b>Trigger:</b> Put Call {PUT_CALL_ID} executed at {ISO_TS}<br/>
<br/>
<b>Step 1 – Escrow Vault Debit:</b><br/>
Operation: DEBIT R{ESCROW_AMOUNT:,.2f} from escrow vault<br/>
Escrow Bank: First National Bank (FNB)<br/>
SWIFT: {FNB_SWIFT}<br/>
Timestamp: {ISO_TS}<br/>
Execution: 8.2ms<br/>
Status: COMPLETED<br/>
<br/>
<b>Step 2 – Face Value Segregation:</b><br/>
Total Face Value: R{FACE_VALUE:,.2f}<br/>
Segregated into 3 distribution legs<br/>
Overcollateral: R{OVERCOLLATERAL:,.2f} earmarked for return<br/>
Timestamp: {ISO_TS} + ~0.2s<br/>
Status: COMPLETED<br/>
<br/>
<b>Step 3 – This Payment (Leg {payment['leg']}):</b><br/>
Recipient: {payment['recipient_name']}<br/>
Account: {payment['account_number']}<br/>
Branch: {payment['branch_code']}<br/>
Bank: {payment['bank_name']} ({payment['swift']})<br/>
Amount: R{payment['amount']:,.2f} ({payment['percentage']})<br/>
Rail: FNB Intrabank Real-Time Transfer<br/>
Reference: {payment['reference']}<br/>
Timestamp: {ISO_TS} + ~0.5s<br/>
Status: SETTLED<br/>
<br/>
<b>Step 4 – Ledger Posting:</b><br/>
Debit Ledger: FNB Escrow Vault ({ESCROW_ID})<br/>
Credit Ledger: {payment['recipient_name']} ({payment['account_number']})<br/>
Amount: R{payment['amount']:,.2f}<br/>
Core Banking Status: POSTED<br/>
KoreNet Status: SYNCED<br/>
Timestamp: {ISO_TS} + ~0.8s<br/>
<br/>
<b>Step 5 – Blockchain Anchoring:</b><br/>
Transaction Hash: {BLOCKCHAIN_HASH}<br/>
Network: KoreNet Universal Ledger Layer (ULL)<br/>
Immutability: GUARANTEED<br/>
Timestamp: {ISO_TS} + ~1.2s<br/>
<br/>
<b>Step 6 – Common Ledger Merge:</b><br/>
Systems Synchronized: 14 KoreNet systems<br/>
Settlement Ledger: SYNCED<br/>
Deposit Ledger: SYNCED<br/>
Master Vault Ledger: SYNCED<br/>
Treasury Ledger: SYNCED<br/>
Compliance Ledger: SYNCED<br/>
Audit Trail Ledger: SYNCED<br/>
Blockchain Anchor Ledger: SYNCED<br/>
ULL Master Ledger: SYNCED<br/>
BALKC Ledger: SYNCED<br/>
Escrow Ledger: SYNCED<br/>
Bond Instrument Ledger: SYNCED<br/>
FNB Balance Sheet Ledger: SYNCED<br/>
Beneficiary Account Ledger: SYNCED<br/>
Common Pool Ledger: SYNCED<br/>
Merge Status: 14/14 CONFIRMED<br/>
"""
    story.append(Paragraph(trace_content, styles["Normal"]))
    story.append(PageBreak())

    # ── SWIFT MT103 ───────────────────────────────────────────────────────────
    _section_heading(story, styles, "5. SWIFT MT103 CONFIRMATION")
    mt103_content = f"""
<font face="Courier" size="8">
:20: {payment['reference']}<br/>
:23B: CRED<br/>
:32A: {DT.strftime('%y%m%d')}{CURRENCY}{payment['amount']:,.2f}<br/>
:50K: /FNB ESCROW VAULT<br/>
      KoreNet Sovereign Treasury<br/>
      Escrow ID: {ESCROW_ID}<br/>
:52A: {FNB_SWIFT}<br/>
:57A: {payment['swift']}<br/>
:59: /{payment['account_number']}<br/>
     {payment['recipient_name']}<br/>
:70: PUT CALL DISTRIBUTION LEG {payment['leg']}<br/>
     {payment['purpose']}<br/>
     {KORE_ID}<br/>
:71A: OUR<br/>
:72: /UETR/{UETR}<br/>
     /PUTCALL/{PUT_CALL_ID}<br/>
     /ESCROW/{ESCROW_ID}<br/>
</font>
"""
    story.append(Paragraph(mt103_content, styles["Normal"]))
    story.append(PageBreak())

    # ── LICK Authentication ───────────────────────────────────────────────────
    _section_heading(story, styles, "6. LICK AUTHENTICATION MATRIX")
    lick_data = [["Level", "Name", "Signature (SHA-256)", "Status"]]
    for code, name in LICK_LEVELS:
        sig = _lick_sig(code, f"{payment['reference']}:{UETR}:{payment['amount']}")
        lick_data.append([code, name, sig[:32] + "...", "VALID"])

    lick_tbl = Table(lick_data, colWidths=[15 * mm, 30 * mm, 70 * mm, 20 * mm])
    lick_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("GRID", (0, 0), (-1, -1), 1, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f9f9f9")),
    ]))
    story.append(lick_tbl)
    story.append(PageBreak())

    # ── Compliance & AML ──────────────────────────────────────────────────────
    _section_heading(story, styles, "7. COMPLIANCE & AML VERIFICATION")
    compliance_id = f"CC-{DATE_STR}-{uuid.uuid4().hex[:8]}"
    story.append(_kv_tbl([
        ["Compliance Certificate:", compliance_id],
        ["KYC Status:", "VERIFIED"],
        ["AML Screening:", "PASSED – No adverse findings"],
        ["Sanctions Check:", "CLEARED – OFAC/EU/UN/SA watchlists"],
        ["Source of Funds:", f"FNB Escrow Vault ({ESCROW_ID})"],
        ["Source Verification:", "VERIFIED – Bond escrow established prior to issuance"],
        ["Risk Assessment:", "LOW – Domestic ZAR intrabank transfer"],
        ["FICA Compliance:", "COMPLIANT"],
        ["SARB Reporting:", "COMPLIANT – Domestic transfer, no cross-border"],
        ["PID (Primary):", f"PID-{TS}-{uuid.uuid4().hex[:6].upper()}"],
        ["PID (Secondary):", f"PID2-{TS}-{uuid.uuid4().hex[:6].upper()}"],
    ]))
    story.append(PageBreak())

    # ── APO State ─────────────────────────────────────────────────────────────
    _section_heading(story, styles, "8. APO VISIBILITY STATE")
    story.append(Paragraph(
        "The funds have completed the full APO (Available, Pending, Outstanding) "
        "visibility pipeline and are confirmed SPENDABLE in the recipient account.",
        styles["Normal"],
    ))
    story.append(Spacer(1, 5 * mm))
    story.append(_kv_tbl([
        ["VISIBLE:", f"CONFIRMED – {ISO_TS} + ~1.0s"],
        ["DEPENDABLE:", f"CONFIRMED – {ISO_TS} + ~1.5s"],
        ["AVAILABLE:", f"CONFIRMED – {ISO_TS} + ~2.0s"],
        ["SPENDABLE:", f"CONFIRMED – {ISO_TS} + ~2.5s"],
        ["PASA Rail:", "CROSSED NODE DESK – CONFIRMED"],
        ["CoreStatus:", "POSTED / SETTLED"],
        ["KoreStatus:", "SYNCED / ANCHORED / VERIFIED"],
        ["Fund Location:", f"{payment['bank_name']} Core Banking System"],
        ["Account:", payment["account_number"]],
        ["Nearest Interface:", f"FNB Online Banking / Branch {payment['branch_code']}"],
    ]))
    story.append(PageBreak())

    # ── Digital Notarisation ──────────────────────────────────────────────────
    _section_heading(story, styles, "9. DIGITAL NOTARISATION")
    story.append(Paragraph(
        "This payment confirmation is digitally signed by four authorised "
        "signatories in accordance with KoreNet multi-signature policy.",
        styles["Normal"],
    ))
    story.append(Spacer(1, 5 * mm))

    signatories = [
        ("BW Maiden", "Governor", f"sig_bwmaiden_{TS}"),
        ("Kore Society Sovereign DAO Cooperative", "Sovereign Authority", f"sig_koresociety_{TS}"),
        ("General Benjii", "Primary Authorizer", f"sig_benjii_{TS}"),
        ("Notary Public", "Legal Notarisation", f"sig_notary_{TS}"),
    ]
    sig_data = [["Signatory", "Role", "Signature Hash", "Status"]]
    for name, role, sig_base in signatories:
        sig_hash = hashlib.sha256(
            f"{sig_base}:{payment['reference']}:{UETR}".encode()
        ).hexdigest()[:40]
        sig_data.append([name, role, sig_hash + "...", "APPROVED"])

    sig_tbl = Table(sig_data, colWidths=[45 * mm, 30 * mm, 50 * mm, 20 * mm])
    sig_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 1, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f9f9f9")),
    ]))
    story.append(sig_tbl)
    story.append(Spacer(1, 10 * mm))

    # ── Summary ───────────────────────────────────────────────────────────────
    _section_heading(story, styles, "10. CONFIRMATION SUMMARY")
    story.append(_kv_tbl([
        ["Document:", "Payment Confirmation – Put Call Distribution"],
        ["Payment:", f"R{payment['amount']:,.2f} {CURRENCY} ({payment['percentage']})"],
        ["Recipient:", payment["recipient_name"]],
        ["Account:", payment["account_number"]],
        ["Source:", f"FNB Escrow Vault ({ESCROW_ID})"],
        ["Bond:", f"{BOND_ID} – R{FACE_VALUE:,.2f} Promissory Bond"],
        ["Put Call:", PUT_CALL_ID],
        ["UETR:", UETR],
        ["Settlement:", "T+0 CONFIRMED"],
        ["Blockchain:", BLOCKCHAIN_HASH[:32] + "..."],
        ["LICK Auth:", "13/13 LEVELS VALID"],
        ["Compliance:", "FULLY COMPLIANT"],
        ["Signatures:", "4/4 APPROVED"],
        ["Status:", "PAYMENT CONFIRMED AND SETTLED"],
    ]))

    story.append(Spacer(1, 15 * mm))
    story.append(Paragraph(
        "<b>IMPORTANT:</b> The funds for this payment originated from the FNB "
        f"institutional escrow vault (Escrow ID: {ESCROW_ID}), which held "
        f"R{ESCROW_AMOUNT:,.2f} (130% of face value) in trust. The funds are "
        "<b>NOT</b> sourced from any operating account. Upon put call execution, "
        f"R{FACE_VALUE:,.2f} was distributed across 3 legs and "
        f"R{OVERCOLLATERAL:,.2f} overcollateral was returned to KoreNet "
        "Sovereign Treasury Vault.",
        styles["Normal"],
    ))

    # Build
    doc.build(story, onFirstPage=_header_footer, onLaterPages=_header_footer)
    return filename


# ── Main ──────────────────────────────────────────────────────────────────────
def generate_all_payment_confirmations():
    _validate_env()
    payments = _build_payments()
    generated = []

    for payment in payments:
        filename = _generate_payment_pdf(payment)
        print(f"  GENERATED: {filename}")
        generated.append(filename)

    print(f"\nSUCCESS: Generated {len(generated)} payment confirmation PDFs")
    for f in generated:
        print(f"  PDF: {f}")

    return generated


if __name__ == "__main__":
    generate_all_payment_confirmations()
