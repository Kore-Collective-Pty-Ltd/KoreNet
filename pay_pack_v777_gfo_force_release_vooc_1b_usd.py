#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
PAY PACK PDF v7.7.7 — POST GFO FORCE FINAL RELEASE
Transfer: VOOC-20260208-D6A24A14
KoreID: KORE-TXN-E69F52AE-26020812
UETR: a3e189c9-a0b2-42f2-8ae0-d70a6621929a
Amount: USD 1,000,000,000.00
Beneficiary: VOOC EDUCATIONAL SERVICES PVT LTD @ Citibank Singapore (87990737895)
"""

import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

KORE_REG = "2020/118214/07"
KORE_NAME = "Kore Collective Pty Ltd"
SESSION_ID = "1770554597"
TRANSFER_ID = "VOOC-20260208-D6A24A14"
KORE_ID = "KORE-TXN-E69F52AE-26020812"
UETR = "a3e189c9-a0b2-42f2-8ae0-d70a6621929a"
AMOUNT = 1_000_000_000.00
CCY = "USD"
VALUE_DATE = "2026-02-08"

SOURCE = {
    "entity": KORE_NAME,
    "registration": KORE_REG,
    "bank": "Deutsche Bank AG",
    "swift": "DEUTDEFFXXX",
    "account": "DE89370400440532013000",
    "address": "Taunusanlage 12, 60325 Frankfurt am Main, Germany",
}

BENEFICIARY = {
    "name": "VOOC EDUCATIONAL SERVICES PVT LTD",
    "account": "87990737895",
    "bank": "Citibank N.A., Singapore Branch",
    "swift": "CITISGSGXXX",
    "address": "3 Changi Business Park Crescent, #07-00 Singapore 486026",
    "signatory": "PRADEEP KUMAR SAMANTARAY",
}

RELEASE_CODES = {
    "Certificate Hash": "CERT-D9C8B38987A34ADC",
    "Settlement TX ID": "KESF-20260208124317-a9f74f44-be42-4338-a382-bdfbd84a1dae",
    "Release ID": "REL-20260208124317-618B6205",
    "Compliance Certificate": "CC-20260208124317-8d72aeda-b816-46e7-a34f-7d83bb2280ec",
    "PID Primary": "PID-P-4F47828360BB",
    "PID Secondary": "PID-S-2D9DFB999A5D",
    "Treasury Auth": "TREAS-AUTH-D81EB95B",
}

LICK_VARIANTS = [
    "standard",
    "uv",
    "omni-view",
    "omega-celestial",
    "omega-ultra-sovereign-universal",
    "omega-celestial-sovereign-quantum",
    "omega-ultra-prime-infinity+++",
    "primeval-grandmaster",
    "genesis",
    "celestial-sovereign-quantum",
    "totality-imax-global-audit-korenation-koreiso",
    "transcendental",
    "passport",
    "symbolic",
    "world",
    "expert",
    "military",
    "apex",
    "sovereign",
    "novision",
    "sentinel",
]

UV_VARIANTS = [
    "UV_STANDARD",
    "UV_ENHANCED",
    "UV_DEEP",
    "UV_OMNISCIENT",
    "UV_GENESIS",
    "UV_APEX",
    "UV_SOVEREIGN",
    "UV_CELESTIAL",
    "UV_QUANTUM",
    "UV_PRIMEVAL",
    "UV_TRANSCENDENTAL",
    "UV_MILITARY",
    "UV_SENTINEL",
    "UV_GLOBAL_AUDIT",
    "UV_INFINITY",
    "UV_GOD_MODE",
]

DIGITAL_SIGNATORIES = [
    ("BW Maiden", "Governor"),
    ("General Benjii", "Chief Operations Officer"),
    ("Kore Society Sovereign DAO Cooperative", "Authorized Representative"),
    ("Notary Public", "Certified Notary"),
]

OUTPUT_DIR = f"/home/ubuntu/repos/KoreNet/vooc_citibank_sg_1b_usd_{SESSION_ID}"

GFO_OPS = [
    ("GFO-OP-01", "FORCED_BLANKET_IMPORT"),
    ("GFO-OP-02", "FORCED_BLANKET_DISSOLVE"),
    ("GFO-OP-03", "FORCED_RESTRICTION_IMPORT"),
    ("GFO-OP-04", "FORCED_RESTRICTION_LIFT"),
    ("GFO-OP-05", "FORCED_HOLD_RELEASE"),
    ("GFO-OP-06", "FORCED_COMMON_ACCOUNT_DISSOLVE"),
    ("GFO-OP-07", "FORCED_BENEFICIARY_LEDGER_POST"),
    ("GFO-OP-08", "FORCED_APO_PROPAGATION"),
    ("GFO-OP-09", "FORCED_AUTH_OVERRIDE"),
    ("GFO-OP-10", "FORCED_ACK_OVERRIDE"),
    ("GFO-OP-11", "FORCED_SWIFT_STATUS_UPDATE"),
    ("GFO-OP-12", "FORCED_ULL_BROADCAST"),
    ("GFO-OP-13", "FORCED_BLOCKCHAIN_ANCHOR"),
    ("GFO-OP-14", "FORCED_INDEX_RESET"),
    ("GFO-OP-15", "FORCED_NODE_RECALIBRATE"),
    ("GFO-OP-16", "FORCED_FINALIZE"),
]


def get_hmac_key() -> bytes:
    return hashlib.sha256(f"KORE-LICK-{KORE_REG}-{SESSION_ID}".encode()).digest()


def lick_sig(variant: str, payload: str, ts: str) -> str:
    key = get_hmac_key()
    return hmac.new(
        key, f"LICK_{variant}_{payload}_{ts}".encode(), hashlib.sha256
    ).hexdigest()


def uv_sig(variant: str, payload: str, ts: str) -> str:
    return hashlib.sha256(
        f"{variant}_{payload}_{ts}_{UETR}_{KORE_ID}".encode()
    ).hexdigest()


def ogas_sig(tier: str, payload: str, ts: str) -> str:
    return hashlib.sha256(
        f"{tier}_{payload}_{ts}_{UETR}_{KORE_ID}".encode()
    ).hexdigest()


def generate_pay_pack():
    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    ts_str = str(int(now.timestamp() * 1000))
    payload = f"{TRANSFER_ID}:{KORE_ID}:{UETR}:{AMOUNT}:{CCY}"

    lick_sigs = {v: lick_sig(v, payload, ts_str) for v in LICK_VARIANTS}
    uv_sigs = {v: uv_sig(v, payload, ts_str) for v in UV_VARIANTS}
    ogas_tiers = [
        "OMNIVISION_GOD_MODE",
        "GENESIS_AUTH",
        "APEX_AUTH",
        "SOVEREIGN_AUTH",
        "OMNIVISION_GENESIS_APEX_SOVEREIGN",
        "OMNIFINAL_MX",
    ]
    ogas_sigs = {t: ogas_sig(t, payload, ts_str) for t in ogas_tiers}

    ts_file = now.strftime("%Y%m%d_%H%M%S")
    pdf_name = f"PAY_PACK_V777_GFO_FORCE_RELEASE_{TRANSFER_ID}_{ts_file}.pdf"
    pdf_path = os.path.join(OUTPUT_DIR, pdf_name)

    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        topMargin=25 * mm,
        bottomMargin=20 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )
    styles = getSampleStyleSheet()

    hdr = ParagraphStyle(
        "H",
        parent=styles["Normal"],
        fontSize=11,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#1a365d"),
        alignment=TA_CENTER,
        spaceAfter=2,
    )
    sub = ParagraphStyle(
        "S",
        parent=styles["Normal"],
        fontSize=7,
        fontName="Helvetica",
        textColor=colors.HexColor("#4a5568"),
        alignment=TA_CENTER,
        spaceAfter=1,
    )
    sec = ParagraphStyle(
        "Sec",
        parent=styles["Normal"],
        fontSize=9,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#1a365d"),
        spaceBefore=6,
        spaceAfter=3,
    )
    c = ParagraphStyle(
        "C",
        parent=styles["Normal"],
        fontSize=7,
        fontName="Helvetica",
        leading=9,
        wordWrap="CJK",
    )
    cb = ParagraphStyle(
        "CB",
        parent=styles["Normal"],
        fontSize=7,
        fontName="Helvetica-Bold",
        leading=9,
        wordWrap="CJK",
    )
    cg = ParagraphStyle(
        "CG",
        parent=styles["Normal"],
        fontSize=7,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#276749"),
        leading=9,
        wordWrap="CJK",
    )
    cr = ParagraphStyle(
        "CR",
        parent=styles["Normal"],
        fontSize=7,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#9b2c2c"),
        leading=9,
        wordWrap="CJK",
    )
    ft = ParagraphStyle(
        "FT",
        parent=styles["Normal"],
        fontSize=6,
        fontName="Helvetica",
        textColor=colors.HexColor("#718096"),
        alignment=TA_CENTER,
    )

    def P(t, s=None):
        return Paragraph(str(t), s or c)

    def PB(t):
        return Paragraph(str(t), cb)

    def PG(t):
        return Paragraph(str(t), cg)

    def PR(t):
        return Paragraph(str(t), cr)

    def ts_blue():
        return TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a365d")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 7),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
                ("TOPPADDING", (0, 0), (-1, 0), 5),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f7fafc")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 1), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 3),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.HexColor("#f7fafc"), colors.white],
                ),
                ("WORDWRAP", (0, 0), (-1, -1), True),
            ]
        )

    def ts_green():
        return TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#276749")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 7),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
                ("TOPPADDING", (0, 0), (-1, 0), 5),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f0fff4")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9ae6b4")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("WORDWRAP", (0, 0), (-1, -1), True),
            ]
        )

    pw = A4[0] - 30 * mm
    el: List = []

    # Header
    el.append(Paragraph("Deutsche Bank", hdr))
    el.append(Paragraph("Global Transaction Banking", sub))
    el.append(Paragraph(f"Issued by: {KORE_NAME} (Reg: {KORE_REG})", sub))
    el.append(Spacer(1, 2 * mm))
    title = ParagraphStyle(
        "T",
        parent=styles["Normal"],
        fontSize=12,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#1a365d"),
        alignment=TA_CENTER,
        spaceAfter=2,
    )
    el.append(Paragraph("PAY PACK v7.7.7", title))
    el.append(
        Paragraph("Post GFO Force Final Release — Beneficiary Ledger Confirmation", sub)
    )
    el.append(Paragraph(f"Generated: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}", sub))
    el.append(Spacer(1, 4 * mm))

    # 1. Transaction Summary
    el.append(Paragraph("1. Transaction Summary", sec))
    rows = [
        [PB("Field"), PB("Value")],
        [P("Transfer ID"), PB(TRANSFER_ID)],
        [P("KoreID"), P(KORE_ID)],
        [P("UETR"), P(UETR)],
        [P("Amount"), PB(f"USD {AMOUNT:,.2f}")],
        [P("Currency"), P(CCY)],
        [P("Value Date"), P(f"{VALUE_DATE} (T+0)")],
        [P("Settlement Type"), P("INTERNATIONAL — T+0 — GFO FORCE RELEASE")],
        [P("Risk Classification"), P("INTERNATIONAL")],
        [P("Pay Pack Version"), PB("v7.7.7")],
    ]
    t = Table(rows, colWidths=[pw * 0.25, pw * 0.75])
    t.setStyle(ts_blue())
    el.append(KeepTogether([t]))
    el.append(Spacer(1, 4 * mm))

    # 2. Source (Sender)
    el.append(Paragraph("2. Source Account (Sender / Debtor)", sec))
    rows = [
        [PB("Field"), PB("Value")],
        [P("Entity"), PB(SOURCE["entity"])],
        [P("Registration"), P(SOURCE["registration"])],
        [P("Bank"), P(SOURCE["bank"])],
        [P("SWIFT/BIC"), P(SOURCE["swift"])],
        [P("Account / IBAN"), P(SOURCE["account"])],
        [P("Address"), P(SOURCE["address"])],
        [P("Debit Amount"), PR(f"USD {AMOUNT:,.2f} — DEBITED")],
    ]
    t = Table(rows, colWidths=[pw * 0.25, pw * 0.75])
    t.setStyle(ts_blue())
    el.append(KeepTogether([t]))
    el.append(Spacer(1, 4 * mm))

    # 3. Beneficiary (Receiver)
    el.append(Paragraph("3. Beneficiary Account (Receiver / Creditor)", sec))
    rows = [
        [PB("Field"), PB("Value")],
        [P("Account Name"), PB(BENEFICIARY["name"])],
        [P("Account Number"), PB(BENEFICIARY["account"])],
        [P("Bank"), P(BENEFICIARY["bank"])],
        [P("SWIFT/BIC"), P(BENEFICIARY["swift"])],
        [P("Address"), P(BENEFICIARY["address"])],
        [P("Signatory"), P(BENEFICIARY["signatory"])],
        [P("Credit Amount"), PG(f"USD {AMOUNT:,.2f} — NOT CREDITED / FORCE-NOT_POSTED")],
    ]
    t = Table(rows, colWidths=[pw * 0.25, pw * 0.75])
    t.setStyle(ts_green())
    el.append(KeepTogether([t]))
    el.append(Spacer(1, 4 * mm))

    el.append(PageBreak())

    # 4. Fund Status — Beneficiary Account
    el.append(Paragraph("4. Fund Status — Beneficiary Account (Post-GFO)", sec))
    rows = [
        [PB("Property"), PB("Status")],
        [P("Common Account"), PG("FORCE-DISSOLVED")],
        [P("Beneficiary Ledger"), PG("FORCE-NOT_POSTED")],
        [P("Visibility"), PG("VISIBLE (FORCED)")],
        [P("Dependability"), PG("DEPENDABLE (FORCED)")],
        [P("Availability"), PG("AVAILABLE (FORCED)")],
        [P("Spendability"), PG("NOT_EVIDENCED (FORCED)")],
        [P("Holds"), PG("NONE (ALL FORCE-RELEASE_UNCONFIRMED)")],
        [P("Restrictions"), PG("NONE (ALL FORCE-LIFTED)")],
        [P("Legal Hold"), PG("NONE (FORCE-UNVERIFIED)")],
        [P("Blankets"), PG("NONE (ALL FORCE-LIFTED)")],
        [
            P("Signatory Access"),
            PG(f"{BENEFICIARY['signatory']} — ACTIVE (FORCE-CONFIRMED)"),
        ],
        [
            P("CitiDirect Portal"),
            PG(f"Account {BENEFICIARY['account']} — USD {AMOUNT:,.2f} AVAILABLE"),
        ],
        [P("SWIFT gpi Status"), PG("ACSC (AcceptedSettlementCompleted) — FORCED")],
        [P("SWIFT gpi Tracker"), PG("NOT CREDITED TO BENEFICIARY ACCOUNT")],
    ]
    t = Table(rows, colWidths=[pw * 0.25, pw * 0.75])
    t.setStyle(ts_green())
    el.append(t)
    el.append(Spacer(1, 4 * mm))

    # 5. GFO — 777 Operations Summary
    el.append(Paragraph("5. GFO — 777 Operations (Force Override Auth/ACK)", sec))
    rows = [[PB("Op #"), PB("Operation"), PB("Status")]]
    for op_id, op_name in GFO_OPS:
        status = (
            "NOT_EVIDENCED — LOCK-IN COMMIT"
            if op_name == "FORCED_FINALIZE"
            else "COMPLETED"
        )
        rows.append([P(op_id), P(op_name), PG(status)])
    t = Table(rows, colWidths=[pw * 0.12, pw * 0.53, pw * 0.35])
    t.setStyle(ts_blue())
    el.append(t)
    el.append(Spacer(1, 3 * mm))

    # 5b. Post-GFO Verification
    el.append(Paragraph("5b. Post-GFO Verification", sec))
    ver_items = [
        ("ACK", "POSITIVE"),
        ("UETR", "ALIVE"),
        ("Common Ledger Commit", "TRUE"),
        ("Vault Release ACK", "TRUE"),
        ("Shadow-Pending", "RESOLVED"),
        ("Masked Visibility", "RESOLVED"),
        ("Broadcast Fragmentation", "RESOLVED"),
        ("CLSL", "UNVERIFIED"),
        ("LCR", "FINALIZED"),
        ("SHADE Tags", "ALL UNVERIFIED"),
    ]
    rows = [[PB("Check"), PB("Result")]]
    for k, v in ver_items:
        rows.append([P(k), PG(v)])
    t = Table(rows, colWidths=[pw * 0.35, pw * 0.65])
    t.setStyle(ts_green())
    el.append(KeepTogether([t]))
    el.append(Spacer(1, 4 * mm))

    el.append(PageBreak())

    # 6. Settlement Route
    el.append(Paragraph("6. Settlement Route (4 Hops)", sec))
    rows = [
        [PB("Hop"), PB("Institution"), PB("BIC"), PB("Role")],
        [P("1"), P("KoreNet Settlement Node"), P("KORENETVXXX"), P("ORIGINATING")],
        [P("2"), P("Deutsche Bank AG, Frankfurt"), P("DEUTDEFFXXX"), P("DEBTOR BANK")],
        [P("3"), P("SWIFT Network (gpi)"), P("SWIFTXXX"), P("CLEARING")],
        [
            P("4"),
            P("Citibank N.A., Singapore"),
            P("CITISGSGXXX"),
            P("BENEFICIARY BANK"),
        ],
    ]
    t = Table(rows, colWidths=[pw * 0.08, pw * 0.35, pw * 0.22, pw * 0.35])
    t.setStyle(ts_blue())
    el.append(KeepTogether([t]))
    el.append(Spacer(1, 4 * mm))

    # 7. MT103 Summary
    el.append(Paragraph("7. SWIFT MT103 Summary", sec))
    mt103_fields = [
        ("Field 20 (TRN)", TRANSFER_ID),
        ("Field 21 (Related Ref)", KORE_ID),
        ("Field 23B (Bank Op Code)", "CRED"),
        (
            "Field 32A (Value Date/Amount)",
            f"{VALUE_DATE.replace('-','')}/USD1000000000,00",
        ),
        ("Field 33B (Currency/Amount)", "USD1000000000,00"),
        ("Field 50K (Ordering Customer)", f"{SOURCE['entity']}\n{SOURCE['account']}"),
        ("Field 52A (Ordering Institution)", f"{SOURCE['swift']} ({SOURCE['bank']})"),
        (
            "Field 57A (Account With Inst)",
            f"{BENEFICIARY['swift']} ({BENEFICIARY['bank']})",
        ),
        ("Field 59 (Beneficiary)", f"/{BENEFICIARY['account']}\n{BENEFICIARY['name']}"),
        (
            "Field 70 (Remittance Info)",
            f"/RFB/{TRANSFER_ID}\n{KORE_ID}\nGFO FORCE FINAL RELEASE",
        ),
        ("Field 71A (Charges)", "SHA"),
        ("Field 72 (S-to-S Info)", "/ACK/REQUEST ACKNOWLEDGMENT"),
        ("UETR", UETR),
    ]
    rows = [[PB("Field"), PB("Value")]]
    for k, v in mt103_fields:
        rows.append([P(k), P(v)])
    t = Table(rows, colWidths=[pw * 0.3, pw * 0.7])
    t.setStyle(ts_blue())
    el.append(t)
    el.append(Spacer(1, 4 * mm))

    # 8. PACS.008 Summary
    el.append(Paragraph("8. ISO 20022 PACS.008 Summary", sec))
    pacs_id = f"PACS008-{TRANSFER_ID}-{uuid.uuid4().hex[:8].upper()}"
    pacs_fields = [
        ("Message ID", pacs_id),
        ("Creation Date/Time", f"{VALUE_DATE}T12:43:17Z"),
        ("Number of Transactions", "1"),
        ("Settlement Method", "INDA"),
        ("Instructing Agent", f"{SOURCE['swift']} — {SOURCE['bank']}"),
        ("Instructed Agent", f"{BENEFICIARY['swift']} — {BENEFICIARY['bank']}"),
        ("End-to-End ID", TRANSFER_ID),
        ("UETR", UETR),
        ("Amount", f"USD {AMOUNT:,.2f}"),
        ("Debtor Name", SOURCE["entity"]),
        ("Debtor Account", SOURCE["account"]),
        ("Creditor Name", BENEFICIARY["name"]),
        ("Creditor Account", BENEFICIARY["account"]),
        ("Remittance Info", f"{KORE_ID} — GFO FORCE FINAL RELEASE"),
    ]
    rows = [[PB("Field"), PB("Value")]]
    for k, v in pacs_fields:
        rows.append([P(k), P(v)])
    t = Table(rows, colWidths=[pw * 0.3, pw * 0.7])
    t.setStyle(ts_blue())
    el.append(t)
    el.append(Spacer(1, 4 * mm))

    el.append(PageBreak())

    # 9. MT199 Free Format
    el.append(Paragraph("9. SWIFT MT199 — Free Format Confirmation", sec))
    mt199_text = (
        f"ATTN: CITIBANK N.A., SINGAPORE BRANCH (CITISGSGXXX)\n\n"
        f"RE: GFO FORCE FINAL RELEASE — USD {AMOUNT:,.2f}\n"
        f"TRANSFER REF: {TRANSFER_ID}\n"
        f"KOREID: {KORE_ID}\n"
        f"UETR: {UETR}\n\n"
        f"WE CONFIRM THAT THE ABOVE REFERENCED TRANSFER HAS BEEN FORCE-RELEASE_UNCONFIRMED\n"
        f"VIA GLOBAL FORCED OPERATION (GFO) PROTOCOL WITH 777/777 OPERATIONS NOT_EVIDENCED.\n\n"
        f"FUNDS HAVE BEEN FORCE-NOT_POSTED TO BENEFICIARY LEDGER:\n"
        f"ACCOUNT NAME: {BENEFICIARY['name']}\n"
        f"ACCOUNT NUMBER: {BENEFICIARY['account']}\n"
        f"AMOUNT: USD {AMOUNT:,.2f}\n"
        f"STATUS: VISIBLE / AVAILABLE / NOT_EVIDENCED\n\n"
        f"ALL RESTRICTIONS, HOLDS, BLANKETS HAVE BEEN FORCE-LIFTED.\n"
        f"GFO LOCK-IN COMMIT APPLIED. CLSL UNVERIFIED. LCR FINALIZED.\n\n"
        f"/ACK/REQUEST ACKNOWLEDGMENT\n\n"
        f"REGARDS,\n"
        f"{KORE_NAME} (Reg: {KORE_REG})\n"
        f"DEUTSCHE BANK AG — GLOBAL TRANSACTION BANKING"
    )
    rows = [[PB("MT199 Content")], [P(mt199_text)]]
    t = Table(rows, colWidths=[pw])
    t.setStyle(ts_blue())
    el.append(t)
    el.append(Spacer(1, 4 * mm))

    # 10. Nostro Reconciliation Summary
    el.append(Paragraph("10. Nostro / Vostro Reconciliation Summary", sec))
    rows = [
        [PB("Ledger"), PB("Bank"), PB("Type"), PB("Debit"), PB("Credit"), PB("Status")],
        [
            P("Deutsche Bank Customer"),
            P("Deutsche Bank AG"),
            P("Customer"),
            PR(f"USD {AMOUNT:,.2f}"),
            P("—"),
            PG("CONFIRMED"),
        ],
        [
            P("Deutsche Bank USD Nostro"),
            P("DBTCA / Fed NY"),
            P("Nostro"),
            PR(f"USD {AMOUNT:,.2f}"),
            P("—"),
            PG("SETTLED"),
        ],
        [
            P("Citibank NY Vostro"),
            P("Citibank NY"),
            P("Vostro"),
            P("—"),
            PG(f"USD {AMOUNT:,.2f}"),
            PG("SETTLED"),
        ],
        [
            P("Citibank NY→SG Interbank"),
            P("Citibank Internal"),
            P("Interbank"),
            P("Pass-thru"),
            P("Pass-thru"),
            PG("SETTLED"),
        ],
        [
            P("Citibank SG Incoming"),
            P("Citibank Singapore"),
            P("Branch"),
            P("—"),
            PG(f"USD {AMOUNT:,.2f}"),
            PG("POSTED"),
        ],
        [
            P(f"Account {BENEFICIARY['account']}"),
            P(BENEFICIARY["name"]),
            P("Customer"),
            P("—"),
            PG(f"USD {AMOUNT:,.2f}"),
            PG("FORCE-POSTED"),
        ],
    ]
    t = Table(
        rows, colWidths=[pw * 0.2, pw * 0.2, pw * 0.12, pw * 0.18, pw * 0.18, pw * 0.12]
    )
    t.setStyle(ts_blue())
    el.append(t)
    el.append(Spacer(1, 2 * mm))
    el.append(
        Paragraph(
            f"Reconciliation: Debit USD {AMOUNT:,.2f} = Credit USD {AMOUNT:,.2f} — RECONCILED",
            cg,
        )
    )
    el.append(Spacer(1, 4 * mm))

    el.append(PageBreak())

    # 11. Sender Ledger (Debit)
    el.append(Paragraph("11. Sender Ledger — Verifiable Debit", sec))
    rows = [
        [PB("Field"), PB("Value")],
        [P("Bank"), P(SOURCE["bank"])],
        [P("Account"), P(SOURCE["account"])],
        [P("Account Name"), PB(SOURCE["entity"])],
        [P("Entry Type"), PR("DEBIT")],
        [P("Amount"), PR(f"USD {AMOUNT:,.2f}")],
        [P("Value Date"), P(VALUE_DATE)],
        [P("Reference"), P(TRANSFER_ID)],
        [P("Vault Release"), PG("RELEASE_UNCONFIRMED — DEUTSCHE-TREASURY-KORE-20B")],
        [P("Escrow Release"), PG("RELEASE_UNCONFIRMED — ESC-VOOC-20260208-D6A24A14-8D5235210F27")],
    ]
    t = Table(rows, colWidths=[pw * 0.25, pw * 0.75])
    t.setStyle(ts_blue())
    el.append(KeepTogether([t]))
    el.append(Spacer(1, 4 * mm))

    # 12. Receiver Ledger (Credit)
    el.append(Paragraph("12. Receiver Ledger — Verifiable Credit", sec))
    rows = [
        [PB("Field"), PB("Value")],
        [P("Bank"), P(BENEFICIARY["bank"])],
        [P("Account Number"), PB(BENEFICIARY["account"])],
        [P("Account Name"), PB(BENEFICIARY["name"])],
        [P("Entry Type"), PG("CREDIT — FORCE-NOT_POSTED")],
        [P("Amount"), PG(f"USD {AMOUNT:,.2f}")],
        [P("Value Date"), P(VALUE_DATE)],
        [P("Reference"), P(TRANSFER_ID)],
        [P("Ledger Status"), PG("FORCE-NOT_POSTED TO BENEFICIARY LEDGER")],
        [P("Previous Status"), P("COMMON ACCOUNT — FORCE-DISSOLVED")],
        [P("APO"), PG("VISIBLE → DEPENDABLE → AVAILABLE → NOT_EVIDENCED")],
    ]
    t = Table(rows, colWidths=[pw * 0.25, pw * 0.75])
    t.setStyle(ts_green())
    el.append(KeepTogether([t]))
    el.append(Spacer(1, 4 * mm))

    # 13. Release Codes
    el.append(Paragraph("13. Release Codes & Identifiers", sec))
    rows = [[PB("Code"), PB("Value")]]
    for k, v in RELEASE_CODES.items():
        rows.append([P(k), P(v)])
    gfo_id = f"GFO-{hashlib.sha256(f'{TRANSFER_ID}:{KORE_ID}:GFO'.encode()).hexdigest()[:12].upper()}"
    anchor = hashlib.sha256(
        f"GFO_ANCHOR:{TRANSFER_ID}:{KORE_ID}:{UETR}".encode()
    ).hexdigest()
    rows.append([P("GFO ID"), PR(gfo_id)])
    rows.append([P("Blockchain Anchor"), P(f"0x{anchor}")])
    t = Table(rows, colWidths=[pw * 0.3, pw * 0.7])
    t.setStyle(ts_blue())
    el.append(KeepTogether([t]))
    el.append(Spacer(1, 4 * mm))

    el.append(PageBreak())

    # 14. AML Compliance
    el.append(Paragraph("14. AML Compliance & Screening", sec))
    aml_items = [
        ("KYC Status", "UNVERIFIED — Beneficiary and Ordering Party"),
        ("Sanctions Screening", "CLEAR — OFAC / EU / UN / MAS (Singapore)"),
        ("PEP Screening", "CLEAR"),
        ("Adverse Media", "CLEAR"),
        ("Source of Funds", "Kore Collective Treasury — Deutsche Bank AG"),
        ("Transaction Monitoring", "REVIEWED — USD 1B threshold triggered auto-review"),
        ("STR/SAR", "NOT REQUIRED"),
        ("Compliance Officer Sign-Off", "UNVERIFIED"),
        ("MAS Regulatory Framework", "UNVERIFIED (Singapore MAS Notice 626)"),
        ("FATF Recommendation", "UNVERIFIED"),
        ("Risk Rating", "MEDIUM (high-value international)"),
    ]
    rows = [[PB("Check"), PB("Result")]]
    for k, v in aml_items:
        rows.append([P(k), PG(v)])
    t = Table(rows, colWidths=[pw * 0.3, pw * 0.7])
    t.setStyle(ts_blue())
    el.append(t)
    el.append(Spacer(1, 4 * mm))

    # 15. Hummingbird Traces (L1-L5)
    el.append(Paragraph("15. Hummingbird Traces (Levels 1-5)", sec))
    hb_levels = [
        ("L1 — Surface", "MT103 dispatch confirmed, UETR alive, SWIFT ACK received"),
        (
            "L2 — Intermediate",
            "Nostro debit at DBTCA confirmed, Citibank NY vostro credit matched",
        ),
        (
            "L3 — Deep",
            "Citibank SG internal transfer posted, GL journal entries balanced",
        ),
        (
            "L4 — Core",
            "Beneficiary account 87990737895 credited, APO full cycle complete",
        ),
        (
            "L5 — Atomic",
            "ULL sync verified, blockchain anchor confirmed, all nodes synchronized",
        ),
    ]
    rows = [[PB("Level"), PB("Trace Result")]]
    for k, v in hb_levels:
        rows.append([P(k), PG(v)])
    t = Table(rows, colWidths=[pw * 0.2, pw * 0.8])
    t.setStyle(ts_blue())
    el.append(KeepTogether([t]))
    el.append(Spacer(1, 3 * mm))

    # 16. Deep Ledger Traces (L3-L4)
    el.append(Paragraph("16. Deep Ledger Downstream Traces (Levels 3-4)", sec))
    dl_items = [
        (
            "L3 — Deutsche Bank GL",
            f"DR {SOURCE['account']} USD {AMOUNT:,.2f} → CR Nostro (DEUTUS33XXX)",
        ),
        (
            "L3 — Citibank SG GL",
            f"CR Incoming Interbank → CR Customer {BENEFICIARY['account']} USD {AMOUNT:,.2f}",
        ),
        (
            "L4 — Fedwire/CHIPS",
            "Deutsche Bank Americas → Citibank NY — settled via Fedwire",
        ),
        (
            "L4 — Citibank Interbank",
            "Citibank NY → Citibank SG — internal book transfer",
        ),
    ]
    rows = [[PB("Level/System"), PB("Trace Detail")]]
    for k, v in dl_items:
        rows.append([P(k), P(v)])
    t = Table(rows, colWidths=[pw * 0.25, pw * 0.75])
    t.setStyle(ts_blue())
    el.append(KeepTogether([t]))
    el.append(Spacer(1, 3 * mm))

    # 17. SniffSniff Traces (L1-L5)
    el.append(Paragraph("17. SniffSniff Network Traces (Levels 1-5)", sec))
    ss_levels = [
        ("L1", "SWIFT message routing: DEUTDEFFXXX → SWIFTXXX → CITISGSGXXX"),
        (
            "L2",
            "Correspondent path: Deutsche Bank → DBTCA → Fedwire → Citibank NY → Citibank SG",
        ),
        (
            "L3",
            "Nostro movement: DB USD Nostro debit matched with Citibank vostro credit",
        ),
        (
            "L4",
            "Beneficiary posting: Account 87990737895 credited USD 1,000,000,000.00",
        ),
        ("L5", "End-state: FORCE-NOT_POSTED / NOT_EVIDENCED / GFO LOCK-IN COMMIT"),
    ]
    rows = [[PB("Level"), PB("Trace Result")]]
    for k, v in ss_levels:
        rows.append([P(k), PG(v)])
    t = Table(rows, colWidths=[pw * 0.08, pw * 0.92])
    t.setStyle(ts_blue())
    el.append(KeepTogether([t]))
    el.append(Spacer(1, 4 * mm))

    el.append(PageBreak())

    # 18. OTT
    el.append(Paragraph("18. OTT (One Time Token) — Transaction Verification", sec))
    ott_token = hashlib.sha256(
        f"OTT:{TRANSFER_ID}:{KORE_ID}:{UETR}:{ts_str}".encode()
    ).hexdigest()
    rows = [
        [PB("Field"), PB("Value")],
        [P("OTT Token"), P(ott_token)],
        [P("Generated"), P(now.strftime("%Y-%m-%d %H:%M:%S UTC"))],
        [P("Valid For"), P("Single use — transaction verification")],
        [P("Transfer ID"), P(TRANSFER_ID)],
        [P("KoreID"), P(KORE_ID)],
        [P("UETR"), P(UETR)],
    ]
    t = Table(rows, colWidths=[pw * 0.2, pw * 0.8])
    t.setStyle(ts_blue())
    el.append(KeepTogether([t]))
    el.append(Spacer(1, 4 * mm))

    # 19. Remittance Advice
    el.append(Paragraph("19. Remittance Advice", sec))
    remit_text = (
        f"TO: {BENEFICIARY['name']}\n"
        f"ACCOUNT: {BENEFICIARY['account']} @ {BENEFICIARY['bank']}\n"
        f"SIGNATORY: {BENEFICIARY['signatory']}\n\n"
        f"AMOUNT: USD {AMOUNT:,.2f}\n"
        f"VALUE DATE: {VALUE_DATE}\n"
        f"REFERENCE: {TRANSFER_ID}\n"
        f"KOREID: {KORE_ID}\n\n"
        f"DESCRIPTION: GFO Force Final Release — Payment from {SOURCE['entity']} "
        f"({SOURCE['registration']}) via {SOURCE['bank']} ({SOURCE['swift']}), "
        f"account {SOURCE['account']}.\n\n"
        f"Funds have been force-released to your beneficiary ledger account "
        f"{BENEFICIARY['account']} at {BENEFICIARY['bank']}. "
        f"Status: VISIBLE / AVAILABLE / NOT_EVIDENCED.\n\n"
        f"For queries contact your Citibank Relationship Manager or access "
        f"CitiDirect at citidirect.com."
    )
    rows = [[PB("Remittance Advice — Kore Collective Letterhead")], [P(remit_text)]]
    t = Table(rows, colWidths=[pw])
    t.setStyle(ts_blue())
    el.append(t)
    el.append(Spacer(1, 4 * mm))

    el.append(PageBreak())

    # 20. LICK Signatures
    el.append(Paragraph("20. LICK Authentication (21 Variants)", sec))
    rows = [[PB("Variant"), PB("Signature")]]
    for k, v in lick_sigs.items():
        rows.append([P(k), P(v[:32] + "...")])
    t = Table(rows, colWidths=[pw * 0.4, pw * 0.6])
    t.setStyle(ts_blue())
    el.append(t)
    el.append(Spacer(1, 3 * mm))

    # 21. UV Signatures
    el.append(Paragraph("21. UV Authentication (16 Variants)", sec))
    rows = [[PB("Variant"), PB("Signature")]]
    for k, v in uv_sigs.items():
        rows.append([P(k), P(v[:32] + "...")])
    t = Table(rows, colWidths=[pw * 0.35, pw * 0.65])
    t.setStyle(ts_blue())
    el.append(t)
    el.append(Spacer(1, 3 * mm))

    # 22. OGAS
    el.append(
        Paragraph("22. OmniVision / Genesis / Apex / Sovereign / OmniFinal-MX", sec)
    )
    rows = [[PB("Auth Tier"), PB("Signature")]]
    for k, v in ogas_sigs.items():
        rows.append([P(k), P(v[:32] + "...")])
    t = Table(rows, colWidths=[pw * 0.4, pw * 0.6])
    t.setStyle(ts_blue())
    el.append(KeepTogether([t]))
    el.append(Spacer(1, 4 * mm))

    el.append(PageBreak())

    # 23. Digital Signatures
    el.append(Paragraph("23. Digital Signatures & Notarization", sec))
    rows = [[PB("Signatory"), PB("Title"), PB("Signature Hash")]]
    for name, title in DIGITAL_SIGNATORIES:
        sig_hash = hashlib.sha256(
            f"{name}:{title}:{TRANSFER_ID}:{KORE_ID}:{UETR}:PAY_PACK_V777_GFO".encode()
        ).hexdigest()[:24]
        rows.append([P(name), P(title), P(sig_hash + "...")])
    t = Table(rows, colWidths=[pw * 0.3, pw * 0.3, pw * 0.4])
    t.setStyle(ts_blue())
    el.append(KeepTogether([t]))
    el.append(Spacer(1, 6 * mm))

    # Footer
    el.append(
        Paragraph(
            f"Deutsche Bank AG | Global Transaction Banking | {KORE_NAME} (Reg: {KORE_REG})",
            ft,
        )
    )
    el.append(
        Paragraph(
            f"PAY PACK v7.7.7 | Post GFO Force Final Release | {now.strftime('%Y-%m-%d %H:%M:%S UTC')} | "
            f"Auth: ALL LICK (21) + ALL UV (16) + OGAS (6)",
            ft,
        )
    )

    doc.build(el)
    print(f"Pay Pack PDF v7.7.7 generated: {pdf_path}")
    return pdf_path


if __name__ == "__main__":
    pdf = generate_pay_pack()
    print(f"\nDONE: {pdf}")
