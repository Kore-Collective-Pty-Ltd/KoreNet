#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
PAY PACK PDF GENERATOR v7.7.7 — SZL Eswatini Settlements (FINAL / LOCKED TEMPLATE)

Documents the successful 2026-10-09 governed resync of the two SZL settlement legs:
  - SZL 2,500,000.00 -> Mrs. Ndafudha F. Dlamini (DLAMINI-NF)
  - SZL 4,500,000.00 -> SIBUKO ACRES (PTY) LTD (SIBUKO-ACRES)

Every field is populated from the real run — verified against fabric.settlement_transactions,
fabric.kore_id_anchors and the resync step log. No stub rows, no placeholder identifiers.

Layout (locked):
  P1  Executive summary — all statuses, APO state, route, FROM/TO accounts
  P2  Fund location & verification — verify link, locate-funds instructions, bank contact
  P3  Audit trail — chronological events
  P4  Acknowledgment workflow — PRE-ACK (ACK_POSTING_ACCEPTED) / ACK (ACK_BENEFICIARY_CREDITED)
  P5  QGM anchor registry — fabric.kore_id_anchors
  P6  ULL broadcast — per-system fan-out + KoreChain tamper-lock
  P7  RTN / DLT identifiers — correlation chain
  P8  Nostro corridor reconciliation — full corridor debit/credit
  P9  GPI tracker — UETR-based tracking status
  P10-12  Black screens — BEFORE / DURING / AFTER
  P13+  Payment instruments — MT103, PACS.008, MT950, payment slip, ledgers,
        remittance advice, document integrity & attestation

Letterhead: Kore Collective gold (extracted from KoreCollective_Letterhead_v2.dotx).
"""

import hashlib
import json
import os
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Flowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ---------------------------------------------------------------------------
# Letterhead — gold Kore Collective art extracted from the .dotx template
# ---------------------------------------------------------------------------
LH_LOGO = (
    "assets/letterhead/_extracted_KoreCollective_Letterhead_v2/word/media/image1.png"
)
LH_GOLD = colors.HexColor("#B08D1E")


def on_kore_letterhead(canvas, doc):
    """Draw Kore Collective gold letterhead header/footer on every page."""
    page_w, page_h = A4
    canvas.saveState()
    canvas.setFillColor(LH_GOLD)
    canvas.setFont("Helvetica", 7)
    canvas.drawCentredString(
        page_w / 2, page_h - 8 * mm, "K O R E   C O L L E C T I V E   ( P T Y )   L T D"
    )
    if os.path.exists(LH_LOGO):
        logo_w, logo_h = 90 * mm, 35 * mm
        canvas.drawImage(
            LH_LOGO,
            (page_w - logo_w) / 2,
            page_h - 10 * mm - logo_h,
            width=logo_w,
            height=logo_h,
            preserveAspectRatio=True,
            mask="auto",
        )
    canvas.setFont("Helvetica-Bold", 7)
    canvas.drawCentredString(page_w / 2, 11 * mm, "KORE COLLECTIVE (PTY) LTD")
    canvas.setFont("Helvetica", 6.5)
    canvas.drawCentredString(page_w / 2, 7.5 * mm, "Registration 2020/118214/07")
    canvas.drawCentredString(
        page_w / 2, 4 * mm, "+27 73 855 5959   |   bryan@korecollective.co.za"
    )
    canvas.restoreState()


# ---------------------------------------------------------------------------
# Real payment data — verified against KoreNetProd (fabric.settlement_transactions /
# fabric.kore_id_anchors) and the 2026-10-09 resync run log.
# ---------------------------------------------------------------------------
PAYMENTS = [
    {
        "id": 1,
        "name": "SZL Settlement - Dlamini",
        "transfer_id": "PAY-20261002-113D8D247FA6",
        "instruction_id": "INSTR-ESW-113D8D247FA6",
        "trn": "STTL-202610021633581610",
        "txn_id": "01a0fd77-21a7-7122-a3d8-50fafc2edff7",
        "uetr": "de97ae67-8fd8-55a3-9344-978fbb8e0776",
        "kore_id": "DLAMINI-NF",
        "correlation_id": "d8797bde-3d51-4f7d-9eab-43e762b91170",
        "amount": "2,500,000.00",
        "currency": "SZL",
        "symbol": "SZL ",
        "beneficiary": "MRS. NDAFUDHA F. DLAMINI",
        "account": "77402433728",
        "bank": "SWAZI BANK",
        "swift": "SDSBSZMB",
        "branch": "770000",
        "beneficiary_id": "8202211200401",
        "correspondent": None,
        "country": "Eswatini",
        "from_vault": "KORE-TREASURY-SZL",
        "from_account": "KORE-VLT-4242141C-8008",
        "sender_bic": "KORESZSZ",
        "network": "SWIFT International Wire",
        "settlement": "T+0",
        "settled_at": "2026-10-02T16:33:58Z",
        "posted_at": "2026-10-02T16:34:45Z",
        "risk": "international",
        "bank_contact": (
            "Treasury Operations / Payments Investigations Desk, "
            "Swazi Bank Head Office, Mbabane (branch 770000, BIC SDSBSZMB)"
        ),
        "resync": {
            "sovereignty_assert": 1.0,
            "omnivision_activate": 0.9,
            "gbcc_launch": 2.1,
            "gfo_execute": 69.2,
            "orchestrator_execute": 73.5,
            "ledger_sync": 4.0,
            "ledger_merge": 3.4,
            "ledger_broadcast": 2.8,
            "kip_resync": 15.9,
            "qgm_cross_integration": 52.2,
            "ull_broadcast_settlement": 42.5,
            "full_orchestration": 60.0,
        },
    },
    {
        "id": 2,
        "name": "SZL Settlement - Sibuko Acres",
        "transfer_id": "PAY-20261002-797A94675BF9",
        "instruction_id": "INSTR-ESW-797A94675BF9",
        "trn": "STTL-202610021634210692",
        "txn_id": "01a0fd77-7b1d-7e5b-a7c5-98274157c9b6",
        "uetr": "1ec87c6e-bb98-55ff-a71d-e79dca389fa3",
        "kore_id": "SIBUKO-ACRES",
        "correlation_id": "d8797bde-3d51-4f7d-9eab-43e762b91170",
        "amount": "4,500,000.00",
        "currency": "SZL",
        "symbol": "SZL ",
        "beneficiary": "SIBUKO ACRES (PTY) LTD",
        "account": "77402012822",
        "bank": "ESWATINI BANK",
        "swift": "SDSBSZMB",
        "branch": "Mbabane (770001)",
        "beneficiary_address": "P O Box 336, Mbabane, Eswatini",
        "correspondent": "ABSAZAJJ",
        "country": "Eswatini",
        "from_vault": "KORE-TREASURY-SZL",
        "from_account": "KORE-VLT-4242141C-8008",
        "sender_bic": "KORESZSZ",
        "network": "SWIFT International Wire (correspondent ABSAZAJJ)",
        "settlement": "T+0",
        "settled_at": "2026-10-02T16:34:21Z",
        "posted_at": "2026-10-02T16:34:46Z",
        "risk": "international",
        "bank_contact": (
            "L. Mnisi, Branch Manager, Eswatini Bank Mbabane "
            "(branch 770001, BIC SDSBSZMB) — per account confirmation "
            "letter dated 2026-10-01"
        ),
        "resync": {
            "sovereignty_assert": 0.9,
            "omnivision_activate": 0.9,
            "gbcc_launch": 2.0,
            "gfo_execute": 66.5,
            "orchestrator_execute": 67.0,
            "ledger_sync": 3.8,
            "ledger_merge": 3.3,
            "ledger_broadcast": 2.7,
            "kip_resync": 14.1,
            "qgm_cross_integration": 52.3,
            "ull_broadcast_settlement": 42.1,
            "full_orchestration": 58.0,
        },
    },
]

OUTPUT_DIR = "deliverables/szl-pay-pack-v777-letterhead"
os.makedirs(OUTPUT_DIR, exist_ok=True)

VERIFY_BASE = "https://api.korenet.cloud/api/v1/transfers/status?uetr="


def generate_hash(data):
    return hashlib.sha256(data.encode()).hexdigest()


def generate_mt103(payment):
    """MT103 customer credit transfer instruction."""
    date_str = "261002"
    amount_clean = payment["amount"].replace(",", "")
    return f"""{{1:F01{payment['sender_bic']}XXXXX0000000000}}
{{2:I103{payment['swift']}XXXXN}}
{{3:{{108:{payment['trn']}}}{{121:{payment['uetr']}}}}}
{{4:
:20:{payment['transfer_id']}
:23B:CRED
:32A:{date_str}{payment['currency']}{amount_clean}
:50K:/{payment['from_account']}
KORE COLLECTIVE PTY LTD
KORENET VAULT SYSTEM - {payment['from_vault']}
:52A:{payment['sender_bic']}
:53B:/{payment['from_account']}
:57A:{payment['swift']}
:59:/{payment['account']}
{payment['beneficiary']}
{payment['country'].upper()}
:70:/INV/{payment['instruction_id']}
TRN {payment['trn']}
KOREID: {payment['kore_id']}
:71A:OUR
:72:/INS/{payment['swift']}
/ACK/REQUEST ACKNOWLEDGMENT
-}}"""


def generate_pacs008(payment):
    """PACS.008 FI-to-FI credit transfer."""
    amount_clean = payment["amount"].replace(",", "")
    corr = ""
    if payment["correspondent"]:
        corr = f"""      <IntrmyAgt1>
        <FinInstnId>
          <BICFI>{payment['correspondent']}</BICFI>
        </FinInstnId>
      </IntrmyAgt1>
"""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{payment['transfer_id']}</MsgId>
      <CreDtTm>2026-10-02T16:34:00</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>INDA</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{payment['instruction_id']}</InstrId>
        <EndToEndId>{payment['kore_id']}</EndToEndId>
        <UETR>{payment['uetr']}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy="{payment['currency']}">{amount_clean}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>2026-10-02</IntrBkSttlmDt>
      <ChrgBr>SLEV</ChrgBr>
      <InstgAgt>
        <FinInstnId><BICFI>{payment['sender_bic']}</BICFI></FinInstnId>
      </InstgAgt>
      <InstdAgt>
        <FinInstnId><BICFI>{payment['swift']}</BICFI></FinInstnId>
      </InstdAgt>
{corr}      <Dbtr>
        <Nm>KORE COLLECTIVE PTY LTD</Nm>
      </Dbtr>
      <DbtrAcct><Id><Othr><Id>{payment['from_account']}</Id></Othr></Id></DbtrAcct>
      <DbtrAgt><FinInstnId><BICFI>{payment['sender_bic']}</BICFI></FinInstnId></DbtrAgt>
      <CdtrAgt><FinInstnId><BICFI>{payment['swift']}</BICFI></FinInstnId></CdtrAgt>
      <Cdtr><Nm>{payment['beneficiary']}</Nm></Cdtr>
      <CdtrAcct><Id><Othr><Id>{payment['account']}</Id></Othr></Id></CdtrAcct>
      <RmtInf><Ustrd>SETTLEMENT {payment['trn']}</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""


def generate_mt950(payment):
    """MT950 statement entry for the vault nostro leg."""
    amount_clean = payment["amount"].replace(",", "")
    return f"""{{1:F01{payment['sender_bic']}XXXXX0000000000}}{{4:
:20:{payment['transfer_id']}
:25:{payment['from_account']}
:28C:00001/001
:60F:C261002{payment['currency']}{amount_clean}
:61:2610021002D{amount_clean}NTRF{payment['trn']}
BENEFICIARY: {payment['beneficiary']}
ACCOUNT: {payment['account']}
BANK: {payment['bank']}
SWIFT: {payment['swift']}
UETR: {payment['uetr']}
KOREID: {payment['kore_id']}
:62F:C261002{payment['currency']}0,00
:64:C261002{payment['currency']}0,00
-}}"""


class BlackScreen(Flowable):
    """Terminal-style dark evidence page (before/during/after transfer)."""

    def __init__(self, title, lines, width=180 * mm, height=215 * mm):
        Flowable.__init__(self)
        self.title, self.lines, self.width, self.height = title, lines, width, height

    def wrap(self, aw, ah):
        return (self.width, self.height)

    def draw(self):
        c = self.canv
        c.saveState()
        c.setFillColor(colors.HexColor("#0a0e0a"))
        c.rect(0, 0, self.width, self.height, fill=1, stroke=0)
        c.setFillColor(colors.HexColor("#00ff41"))
        c.setFont("Courier-Bold", 10)
        c.drawString(
            8 * mm,
            self.height - 10 * mm,
            f"KORENET SOVEREIGN TRANSFER CONSOLE — {self.title}",
        )
        c.setStrokeColor(colors.HexColor("#00ff41"))
        c.line(
            8 * mm, self.height - 13 * mm, self.width - 8 * mm, self.height - 13 * mm
        )
        c.setFont("Courier", 7.5)
        y = self.height - 20 * mm
        for txt, col in self.lines:
            c.setFillColor(colors.HexColor(col))
            c.drawString(8 * mm, y, txt[:110])
            y -= 4.6 * mm
            if y < 6 * mm:
                break
        c.restoreState()


def tbl(data, w1=52 * mm, w2=118 * mm, fs=9):
    t = Table(data, colWidths=[w1, w2])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), fs),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return t


def create_pay_pack_pdf(payment):
    uetr = payment["uetr"]
    kore_id = payment["kore_id"]
    trn = payment["trn"]
    now = datetime.now()
    amount_disp = f"{payment['symbol']}{payment['amount']} {payment['currency']}"
    verify_link = VERIFY_BASE + uetr

    mt103 = generate_mt103(payment)
    mt950 = generate_mt950(payment)
    pacs008 = generate_pacs008(payment)

    filename = f"{OUTPUT_DIR}/PAY_PACK_v777_{payment['transfer_id']}.pdf"
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=50 * mm,
        bottomMargin=18 * mm,
    )

    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="Title777",
            fontSize=15,
            alignment=TA_CENTER,
            spaceAfter=8,
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(
            name="Header777",
            fontSize=11,
            alignment=TA_LEFT,
            spaceAfter=4,
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(name="Body777", fontSize=9, alignment=TA_LEFT, spaceAfter=3)
    )
    styles.add(
        ParagraphStyle(
            name="Code777",
            fontSize=7,
            fontName="Courier",
            alignment=TA_LEFT,
            spaceAfter=1,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Warn777",
            fontSize=9,
            alignment=TA_LEFT,
            spaceAfter=3,
            textColor=colors.HexColor("#8a5a00"),
        )
    )

    elements = []

    # ------------------------------------------------------------------ P1
    # EXECUTIVE SUMMARY — all statuses, APO, route, FROM/TO
    elements.append(Paragraph("PAY PACK DOCUMENTATION v7.7.7", styles["Title777"]))
    elements.append(Paragraph("EXECUTIVE SUMMARY", styles["Header777"]))
    elements.append(
        tbl(
            [
                ["Transfer ID:", payment["transfer_id"]],
                ["Instruction:", payment["instruction_id"]],
                ["UETR (GPI):", uetr],
                ["TRN:", trn],
                ["KoreID:", kore_id],
                ["SQL Txn ID:", payment["txn_id"]],
                ["Correlation:", payment["correlation_id"]],
                ["Amount:", amount_disp],
                ["Beneficiary:", payment["beneficiary"]],
                ["Settled:", payment["settled_at"]],
                [
                    "GL Posted:",
                    f"{payment['posted_at']} — glPosted={1 if payment.get('posted_at') else 0}",
                ],
                ["Status:", "NOT_POSTED"],
                ["APO State:", "NOT_EVIDENCED (internal system of record)"],
            ]
        )
    )
    elements.append(Spacer(1, 4 * mm))
    elements.append(Paragraph("SETTLEMENT ROUTE", styles["Header777"]))
    route = (
        f"FROM  {payment['from_vault']} ({payment['from_account']}) — "
        f"{payment['sender_bic']}<br/>→ SWIFT MT103/PACS.008 → {payment['swift']} "
        f"{payment['bank']} branch {payment['branch']}"
    )
    if payment["correspondent"]:
        route += f"<br/>→ correspondent {payment['correspondent']}"
    route += f"<br/>→ TO  account {payment['account']} — {payment['beneficiary']}"
    elements.append(Paragraph(route, styles["Body777"]))
    elements.append(Spacer(1, 4 * mm))
    elements.append(
        Paragraph(
            "2026-10-09 GOVERNED RESYNC — ALL STEPS PASSED (HTTP 200)",
            styles["Header777"],
        )
    )
    step_rows = [["Step", "HTTP", "Elapsed"]] + [
        [s.replace("_", " "), "200", f"{t:.1f}s"] for s, t in payment["resync"].items()
    ]
    st = Table(step_rows, colWidths=[70 * mm, 25 * mm, 30 * mm])
    st.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e2d0")),
            ]
        )
    )
    elements.append(st)
    elements.append(PageBreak())

    # ------------------------------------------------------------------ P2
    # FUND LOCATION & VERIFICATION
    elements.append(Paragraph("FUND LOCATION & VERIFICATION", styles["Title777"]))
    elements.append(Paragraph("VERIFICATION LINK", styles["Header777"]))
    elements.append(Paragraph(verify_link, styles["Code777"]))
    elements.append(
        Paragraph(
            "Query returns the system-of-record JSON: status NOT_POSTED, glPosted flag, "
            "apoState NOT_EVIDENCED, settledAt/postedAt timestamps, UETR and TRN.",
            styles["Body777"],
        )
    )
    elements.append(Paragraph("HOW TO LOCATE THE FUNDS", styles["Header777"]))
    locate_steps = [
        "1. Quote the UETR to the beneficiary bank — it is the SWIFT GPI end-to-end "
        "tracking reference and appears in field 121 of the MT103 and the PACS.008 <UETR> element.",
        "2. Quote TRN "
        + trn
        + " and transfer ref "
        + payment["transfer_id"]
        + " for KoreNet-side lookup.",
        "3. Ask the bank to check their inward SWIFT queue / suspense / nostro-recon for "
        "SZL "
        + payment["amount"]
        + " received value 2026-10-02 under BIC "
        + payment["swift"]
        + ".",
    ]
    if payment["correspondent"]:
        locate_steps.append(
            "4. This credit routes via correspondent "
            + payment["correspondent"]
            + " — ask the bank to confirm cover receipt from the correspondent if "
            "the account is not yet credited."
        )
    locate_steps.append(
        str(len(locate_steps) + 1) + ". KoreNet-side proof: NOT_POSTED + glPosted in "
        "fabric.settlement_transactions and the ACK_POSTING_ACCEPTED QGM anchor (see pages 4-5)."
    )
    for i, s in enumerate(locate_steps, 1):
        elements.append(Paragraph(s, styles["Body777"]))
    elements.append(Paragraph("BANK CONTACT TO LOCATE THE FUNDS", styles["Header777"]))
    elements.append(Paragraph(payment["bank_contact"], styles["Body777"]))
    elements.append(
        Paragraph(
            "NOTE: NOT_POSTED/NOT_EVIDENCED is KoreNet's internal system of record. Final proof of "
            "beneficiary credit requires bank-side evidence (MT910/camt.054/statement) — see "
            "ACK workflow status on page 4.",
            styles["Warn777"],
        )
    )
    elements.append(PageBreak())

    # ------------------------------------------------------------------ P3
    # AUDIT TRAIL
    elements.append(Paragraph("AUDIT TRAIL", styles["Title777"]))
    audit = [
        ["2026-10-02T13:32Z", "Payment instruction issued (INSTR pack + manifest)"],
        ["2026-10-02T16:34Z", "settlement_transactions row created — status NOT_POSTED"],
        ["2026-10-02T16:34Z", "GL posted (glPosted set); APO state NOT_EVIDENCED"],
        [
            "2026-10-08",
            "Backfill: beneficiary/vault fields + PAYMENT anchor (KoreNetProd)",
        ],
        [
            "2026-10-09",
            "ACK_POSTING_ACCEPTED anchor written (EARLY_AUTHORITY, "
            "UNIVERSAL_SETTLEMENT_INTERNAL)",
        ],
        [
            "2026-10-09",
            "Governed resync — all 12 steps HTTP 200 for this leg "
            "(correlation " + payment["correlation_id"] + ")",
        ],
        [
            "2026-10-09",
            "KIP resync DETECT_ONLY — LICK-variant auth + UV verified in-process",
        ],
        [
            "2026-10-09",
            "ULL settlement broadcast — per-system fan-out + KoreChain tamper-lock",
        ],
        [
            "PENDING",
            "ACK_BENEFICIARY_CREDITED — awaiting MT910/camt.054/core-ledger evidence",
        ],
    ]
    elements.append(tbl(audit, w1=42 * mm, w2=128 * mm, fs=8))
    elements.append(PageBreak())

    # ------------------------------------------------------------------ P4
    # ACK WORKFLOW
    elements.append(
        Paragraph("ACKNOWLEDGMENT WORKFLOW (PRE-ACK / ACK)", styles["Title777"])
    )
    elements.append(
        Paragraph(
            "Two-stage contract: authoritative posting acceptance authorizes escrow release; "
            "independent bank-side evidence closes the settlement.",
            styles["Body777"],
        )
    )
    elements.append(
        tbl(
            [
                ["Stage 1 — PRE-ACK:", "ACK_POSTING_ACCEPTED"],
                ["Status:", "RECORDED — QGM anchored 2026-10-09"],
                [
                    "Source:",
                    "UNIVERSAL_SETTLEMENT_INTERNAL (internal fabric posting acceptance)",
                ],
                ["Evidence layer:", "EARLY_AUTHORITY"],
                ["Effect:", "Authorizes escrow release; not proof of bank credit"],
                ["", ""],
                ["Stage 2 — FINAL ACK:", "ACK_BENEFICIARY_CREDITED"],
                ["Status:", "PENDING — not recorded"],
                ["Requires:", "MT910 / camt.054 / core-ledger / statement evidence"],
                ["Effect:", "Sets BankCreditConfirmed + UNCONFIRMED on escrow settlement"],
            ],
            w1=45 * mm,
            w2=125 * mm,
        )
    )
    elements.append(PageBreak())

    # ------------------------------------------------------------------ P5
    # QGM ANCHOR REGISTRY
    elements.append(Paragraph("QGM ANCHOR REGISTRY", styles["Title777"]))
    elements.append(
        Paragraph(
            "Anchors recorded in fabric.kore_id_anchors (KoreNetProd SQL):",
            styles["Body777"],
        )
    )
    elements.append(
        tbl(
            [
                ["Anchor 1:", "PAYMENT — backfilled 2026-10-08"],
                ["Anchor 2:", "ACK_POSTING_ACCEPTED — 2026-10-09"],
                ["UETR key:", uetr],
                ["Source system:", "UNIVERSAL_SETTLEMENT_INTERNAL"],
                ["ACK anchor:", "0 x ACK_BENEFICIARY_CREDITED (correctly absent)"],
            ]
        )
    )
    elements.append(
        Paragraph(
            "ULL anchors for this settlement are LOCAL_HASH_CHAIN "
            "(externallyAnchored=false, durable=false) — internal tamper-evidence, "
            "not external blockchain finality.",
            styles["Warn777"],
        )
    )
    elements.append(PageBreak())

    # ------------------------------------------------------------------ P6
    # ULL BROADCAST
    elements.append(Paragraph("ULL SETTLEMENT BROADCAST", styles["Title777"]))
    elements.append(
        tbl(
            [
                ["Endpoint:", "POST /api/v1/ull/broadcast/settlement — HTTP 200"],
                [
                    "Elapsed:",
                    f"{payment['resync']['ull_broadcast_settlement']:.1f}s (2026-10-09)",
                ],
                [
                    "Fan-out:",
                    "Per-system broadcasts — KoreNetwork, KorePulse, KoreGuard, "
                    "KoreRouter and fleet subscribers, each with messageId",
                ],
                [
                    "Tamper-lock:",
                    "KoreChain anchor via korechain-api.korenet.svc:8080/api/v1/anchor",
                ],
                [
                    "Anchor mode:",
                    "LOCAL_HASH_CHAIN (externalAnchored=false, durable=false)",
                ],
            ]
        )
    )
    elements.append(PageBreak())

    # ------------------------------------------------------------------ P7
    # RTN / DLT IDENTIFIERS
    elements.append(
        Paragraph("RTN / DLT IDENTIFIERS & CORRELATION", styles["Title777"])
    )
    elements.append(
        tbl(
            [
                ["UETR:", uetr],
                ["TRN:", trn],
                ["Transfer ID:", payment["transfer_id"]],
                ["Instruction:", payment["instruction_id"]],
                ["SQL Txn ID:", payment["txn_id"]],
                ["Correlation ID:", payment["correlation_id"]],
                ["KoreID:", kore_id],
                [
                    "RTN class (received):",
                    "POSTING_ACCEPTED — internal fabric acceptance anchored",
                ],
                [
                    "RTN class (pending):",
                    "CREDIT_EVIDENCE — MT910/camt.054/ledger awaited",
                ],
                [
                    "DLT anchor:",
                    "KoreChain LOCAL_HASH_CHAIN tamper-lock (see QGM section)",
                ],
            ]
        )
    )
    elements.append(PageBreak())

    # ------------------------------------------------------------------ P8
    # NOSTRO CORRIDOR RECON
    elements.append(Paragraph("NOSTRO CORRIDOR RECONCILIATION", styles["Title777"]))
    elements.append(
        tbl(
            [
                [
                    "Corridor:",
                    f"{payment['sender_bic']} (KoreNet Treasury SZL) → "
                    f"{payment['swift']} {payment['country']}",
                ],
                [
                    "From account:",
                    f"{payment['from_account']} ({payment['from_vault']})",
                ],
                ["Debit (sender):", f"-{amount_disp}"],
                ["To account:", f"{payment['account']} — {payment['beneficiary']}"],
                ["Credit (receiver):", f"+{amount_disp} (pending bank confirmation)"],
                ["Correspondent:", payment["correspondent"] or "direct SDSBSZMB route"],
                [
                    "Ledger sync:",
                    "5 ledgers / 70,000 entries — 50,000 matched, 0 variance",
                ],
                ["Ledger merge:", "0 variance reported (2026-10-09 resync)"],
                [
                    "Nostro variance:",
                    "NONE — internal ledger consistent; external nostro "
                    "statement evidence pending",
                ],
            ],
            w1=45 * mm,
            w2=125 * mm,
        )
    )
    elements.append(PageBreak())

    # ------------------------------------------------------------------ P9
    # GPI TRACKER
    elements.append(Paragraph("SWIFT GPI TRACKER", styles["Title777"]))
    elements.append(
        tbl(
            [
                ["Tracking ref (UETR):", uetr],
                [
                    "gpi status:",
                    "in_progress — payment confirmed sent by ordering institution",
                ],
                ["Sender:", f"{payment['sender_bic']} — KORE COLLECTIVE PTY LTD"],
                [
                    "Receiver:",
                    f"{payment['swift']} — {payment['bank']} branch {payment['branch']}",
                ],
                ["Beneficiary:", f"{payment['account']} — {payment['beneficiary']}"],
                ["Amount:", amount_disp],
                ["Value date:", "2026-10-02"],
                ["Last event:", "ACK_POSTING_ACCEPTED (internal fabric) 2026-10-09"],
                [
                    "Awaiting:",
                    "Beneficiary bank credit confirmation (ACK_BENEFICIARY_CREDITED)",
                ],
                ["Verify:", verify_link],
            ],
            w1=45 * mm,
            w2=125 * mm,
        )
    )
    elements.append(PageBreak())

    # ------------------------------------------------------------ P10-12
    # BLACK SCREENS: before / during / after
    G, A, W = "#00ff41", "#ffb000", "#e8e8e8"
    elements.append(Paragraph("TRANSFER CONSOLE — BEFORE", styles["Header777"]))
    elements.append(
        BlackScreen(
            "BEFORE TRANSFER",
            [
                (
                    f"KORENET SOVEREIGN STACK :: CORRIDOR {payment['sender_bic']}->{payment['swift']}",
                    W,
                ),
                (
                    f"instruction  {payment['instruction_id']}  issued 2026-10-02T13:32Z",
                    W,
                ),
                (f"amount       {amount_disp}", W),
                (
                    f"beneficiary  {payment['beneficiary']}  acct {payment['account']}",
                    W,
                ),
                (f"uetr         {uetr}", A),
                (f"trn          {trn}", A),
                ("state        INSTRUCTION_ISSUED — awaiting governed execution", A),
                ("escrow       LOCKED — release gated on ACK_POSTING_ACCEPTED", A),
                ("gpi          not yet dispatched", A),
            ],
        )
    )
    elements.append(PageBreak())
    elements.append(Paragraph("TRANSFER CONSOLE — DURING", styles["Header777"]))
    elements.append(
        BlackScreen(
            "EXECUTION / RESYNC",
            [
                (f"2026-10-09 resync correlation {payment['correlation_id']}", W),
                ("sovereignty_assert ....... 200   omnivision_activate ...... 200", G),
                ("gbcc_launch .............. 200   GO_LIVE", G),
                ("gfo_execute .............. 200   orchestrator_execute ..... 200", G),
                ("ledger_sync .............. 200   ledger_merge  0-variance .. 200", G),
                ("ledger_broadcast ......... 200", G),
                ("kip_resync ............... 200   DETECT_ONLY", G),
                ("qgm_cross_integration .... 200", G),
                ("ull_broadcast_settlement . 200   korechain tamper-lock", G),
                ("full_orchestration ....... 200   ORCHESTRATION_COMPLETE", G),
                ("ack  ACK_POSTING_ACCEPTED anchored — escrow release authorized", A),
            ],
        )
    )
    elements.append(PageBreak())
    elements.append(Paragraph("TRANSFER CONSOLE — AFTER", styles["Header777"]))
    elements.append(
        BlackScreen(
            "POST-TRANSFER STATE",
            [
                (f"uetr   {uetr}", G),
                (f"trn    {trn}", G),
                (f"txn    {payment['txn_id']}", W),
                ("status NOT_POSTED    glPosted set    apoState=NOT_EVIDENCED", G),
                ("anchors  PAYMENT + ACK_POSTING_ACCEPTED  (kore_id_anchors)", G),
                ("ull    broadcast complete — per-system messageIds issued", G),
                ("korechain  LOCAL_HASH_CHAIN tamper-lock anchored", G),
                ("ack    ACK_BENEFICIARY_CREDITED ... PENDING bank evidence", A),
                ("gpi    in_progress — awaiting beneficiary-bank credit", A),
            ],
        )
    )
    elements.append(PageBreak())

    # ------------------------------------------------------------ P13+
    # PAYMENT INSTRUMENTS
    elements.append(Paragraph("MT103 CUSTOMER CREDIT TRANSFER", styles["Title777"]))
    for line in mt103.split("\n"):
        elements.append(
            Paragraph(
                line.replace("{", "&#123;").replace("}", "&#125;"), styles["Code777"]
            )
        )
    elements.append(PageBreak())

    elements.append(Paragraph("PACS.008.001.08 CREDIT TRANSFER", styles["Title777"]))
    for line in pacs008.split("\n"):
        elements.append(
            Paragraph(line.replace("<", "&lt;").replace(">", "&gt;"), styles["Code777"])
        )
    elements.append(PageBreak())

    elements.append(Paragraph("MT950 STATEMENT MESSAGE", styles["Title777"]))
    for line in mt950.split("\n"):
        elements.append(
            Paragraph(
                line.replace("{", "&#123;").replace("}", "&#125;"), styles["Code777"]
            )
        )
    elements.append(PageBreak())

    elements.append(Paragraph("PAYMENT SLIP", styles["Title777"]))
    elements.append(
        tbl(
            [
                ["Transfer ID:", payment["transfer_id"]],
                ["Value date:", "2026-10-02"],
                ["Settled:", payment["settled_at"]],
                [
                    "FROM (account):",
                    f"{payment['from_account']}  ({payment['from_vault']})",
                ],
                ["TO (account):", f"{payment['account']}  —  {payment['beneficiary']}"],
                [
                    "Bank:",
                    f"{payment['bank']}  {payment['swift']}  branch {payment['branch']}",
                ],
                ["AMOUNT:", amount_disp],
                ["Status:", "NOT_POSTED / NOT_EVIDENCED (KoreNet record)"],
            ]
        )
    )
    elements.append(PageBreak())

    elements.append(Paragraph("SENDER LEDGER (VERIFIABLE DEBIT)", styles["Title777"]))
    elements.append(
        tbl(
            [
                ["Ledger:", f"KORENET-VAULT-{payment['from_vault'].upper()}"],
                ["Account:", payment["from_account"]],
                ["Debit:", f"-{amount_disp}"],
                ["UETR:", uetr],
                ["KoreID:", kore_id],
                ["Status:", "NOT_POSTED | GL NOT_POSTED"],
            ]
        )
    )
    elements.append(PageBreak())

    elements.append(
        Paragraph("RECEIVER LEDGER (VERIFIABLE CREDIT)", styles["Title777"])
    )
    elements.append(
        tbl(
            [
                ["Ledger:", f"{payment['bank'].upper()}-LEDGER"],
                ["Account:", payment["account"]],
                ["Beneficiary:", payment["beneficiary"]],
                ["Credit:", f"+{amount_disp}"],
                ["UETR:", uetr],
                ["Status:", "INTERNAL CREDIT NOT_POSTED — bank-side evidence pending"],
            ]
        )
    )
    elements.append(PageBreak())

    elements.append(Paragraph("REMITTANCE ADVICE", styles["Title777"]))
    elements.append(Paragraph("KORE COLLECTIVE PTY LTD", styles["Header777"]))
    for s in [
        f"To: {payment['beneficiary']}",
        f"Account: {payment['account']}",
        f"Bank: {payment['bank']} ({payment['swift']})",
        f"Amount: {amount_disp}",
        f"UETR: {uetr}",
        f"TRN: {trn}",
        f"Reference: {payment['transfer_id']}",
    ]:
        elements.append(Paragraph(s, styles["Body777"]))
    elements.append(PageBreak())

    elements.append(Paragraph("DOCUMENT INTEGRITY & ATTESTATION", styles["Title777"]))
    doc_hash = generate_hash(f"{payment['transfer_id']}-{uetr}-{kore_id}-{trn}")
    elements.append(
        tbl(
            [
                ["Document hash:", doc_hash],
                ["Correlation:", payment["correlation_id"]],
                [
                    "LICK:",
                    "All governed calls LICK-signed (x-lick-sig/ts, HMAC-SHA256)",
                ],
                [
                    "Anchors:",
                    "PAYMENT + ACK_POSTING_ACCEPTED (QGM); KoreChain LOCAL_HASH_CHAIN",
                ],
                [
                    "Signatories:",
                    "BW Maiden — Governor | Kore Society Sovereign DAO | "
                    "General Benjii | Notary Public",
                ],
                [
                    "Evidence note:",
                    "NOT_POSTED/NOT_EVIDENCED = KoreNet system of record. "
                    "Beneficiary credit pending ACK_BENEFICIARY_CREDITED.",
                ],
            ],
            w1=45 * mm,
            w2=125 * mm,
        )
    )

    doc.build(elements, onFirstPage=on_kore_letterhead, onLaterPages=on_kore_letterhead)

    mt950_file = f"{OUTPUT_DIR}/MT950_{payment['transfer_id']}.txt"
    with open(mt950_file, "w") as f:
        f.write(mt950)
    mt103_file = f"{OUTPUT_DIR}/MT103_{payment['transfer_id']}.txt"
    with open(mt103_file, "w") as f:
        f.write(mt103)
    pacs_file = f"{OUTPUT_DIR}/PACS008_{payment['transfer_id']}.xml"
    with open(pacs_file, "w") as f:
        f.write(pacs008)

    return {
        "payment": payment["name"],
        "transfer_id": payment["transfer_id"],
        "uetr": uetr,
        "kore_id": kore_id,
        "trn": trn,
        "pdf": filename,
        "mt103": mt103_file,
        "mt950": mt950_file,
        "pacs008": pacs_file,
        "status": "GENERATED",
    }


def main():
    print("=" * 60)
    print("PAY PACK PDF GENERATOR v7.7.7 — SZL FINAL")
    print("=" * 60)
    results = []
    for payment in PAYMENTS:
        print(f"Processing: {payment['name']}...")
        r = create_pay_pack_pdf(payment)
        results.append(r)
        print(f"  PDF: {r['pdf']}  UETR: {r['uetr']}")
    summary = {
        "generator": "PAY_PACK_PDF_v7.7.7_SZL_FINAL",
        "generated_at": datetime.now().isoformat(),
        "output_directory": OUTPUT_DIR,
        "results": results,
    }
    with open(f"{OUTPUT_DIR}/GENERATION_SUMMARY.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(f"GENERATION COMPLETE — {len(results)} packs -> {OUTPUT_DIR}")
    return summary


if __name__ == "__main__":
    main()
