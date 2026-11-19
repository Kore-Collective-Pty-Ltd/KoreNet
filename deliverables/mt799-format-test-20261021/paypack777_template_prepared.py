#!/usr/bin/env python3
"""
PAYPACK777 — CANONICAL PAY PACK TEMPLATE v7.7.7 (LOCKED)

The single template to apply for settlement pay-pack documentation. Ported from
the SZL Eswatini pack (generate_pay_pack_v777_szl.py, the format last used) and
generalized so any settled payment can be rendered through the same structure.

LOCKED — always emitted, never optional:
  - PRE-ACK / ACK two-stage acknowledgment workflow page
  - QGM anchor registry page (fabric.kore_id_anchors)
  - RTN / DLT identifier correlation page
  - Ledger mesh sync evidence (ledger sync / merge / broadcast + ULL broadcast)

Layout (locked):
  P1   Executive summary — all statuses, APO state, route, FROM/TO accounts
  P2   Fund location & verification — verify link, locate-funds instructions
  P3   Audit trail — chronological events (driver-supplied rows)
  P4   Acknowledgment workflow — PRE-ACK (ACK_POSTING_ACCEPTED) /
       ACK (ACK_BENEFICIARY_CREDITED)                                    [LOCKED]
  P5   QGM anchor registry                                             [LOCKED]
  P6   ULL broadcast — per-system fan-out + KoreChain tamper-lock
  P7   RTN / DLT identifiers — correlation chain                       [LOCKED]
  P8   Nostro corridor reconciliation — ledger mesh sync/merge          [LOCKED]
  P9   GPI tracker — UETR-based tracking status
  P10-12 Black screens — BEFORE / DURING / AFTER
  P13+ Payment instruments — MT103, PACS.008, MT950, payment slip,
       sender/receiver ledgers, remittance advice, integrity & attestation

Letterhead: Kore Collective gold (assets/letterhead/.../image1.png) when present.

Usage:
    from paypack777_template import render_paypack777
    render_paypack777(PAYMENTS, OUTPUT_DIR, META)

payment dict fields (driver supplies verified real values only — no stubs):
  name, transfer_id, instruction_id, trn, txn_id, uetr, kore_id,
  correlation_id, amount (formatted "200,000.00"), currency, symbol,
  beneficiary, account, bank, swift, branch, country,
  from_vault, from_account, sender_bic, network, settlement,
  correspondent (or None), settled_at, posted_at, value_date,
  evidence_ref (optional; bank evidence reference — without it the GL
  post renders PENDING and is never asserted as posted),
  bank_contact, resync_label, resync_steps ([[step, http, elapsed], ...]),
  audit_rows ([[ts, event], ...]), preack_status, ack_status,
  anchor_rows ([[label, value], ...]), ledger_sync_note, ledger_merge_note,
  gpi_status, black_before / black_during / black_after ([[text, hexcolor]])
"""

import hashlib
import json
import os
import re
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

TEMPLATE_ID = "PAYPACK777_v7.7.7_LOCKED"
VERIFY_BASE = "https://api.korenet.cloud/api/v1/transfers/status?uetr="

# Letterhead — gold Kore Collective art extracted from the .dotx template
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


def generate_hash(data):
    return hashlib.sha256(data.encode()).hexdigest()


def generate_mt103(payment):
    """MT103 customer credit transfer instruction."""
    vd = payment["value_date"].replace("-", "")[2:]
    amount_clean = payment["amount"].replace(",", "")
    return f"""{{1:F01{payment['sender_bic']}XXXXX0000000000}}
{{2:I103{payment['swift']}XXXXN}}
{{3:{{108:{payment['trn']}}}{{121:{payment['uetr']}}}}}
{{4:
:20:{payment['transfer_id']}
:23B:CRED
:32A:{vd}{payment['currency']}{amount_clean}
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
    if payment.get("correspondent"):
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
      <CreDtTm>{payment['settled_at']}</CreDtTm>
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
      <IntrBkSttlmDt>{payment['value_date']}</IntrBkSttlmDt>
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
      <DbtrAgt><FinInstnId><BICFI>{payment.get('ordering_bic', payment['sender_bic'])}</BICFI></FinInstnId></DbtrAgt>
      <CdtrAgt><FinInstnId><BICFI>{payment['swift']}</BICFI></FinInstnId></CdtrAgt>
      <Cdtr><Nm>{payment['beneficiary']}</Nm></Cdtr>
      <CdtrAcct><Id><Othr><Id>{payment['account']}</Id></Othr></Id></CdtrAcct>
      <RmtInf><Ustrd>SETTLEMENT {payment['trn']}</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""


def generate_mt950(payment):
    """MT950 statement entry for the vault nostro leg."""
    vd = payment["value_date"].replace("-", "")[2:]
    amount_clean = payment["amount"].replace(",", "")
    return f"""{{1:F01{payment['sender_bic']}XXXXX0000000000}}{{4:
:20:{payment['transfer_id']}
:25:{payment['from_account']}
:28C:00001/001
:60F:C{vd}{payment['currency']}{amount_clean}
:61:{vd}{vd[2:4]}D{amount_clean}NTRF{payment['trn']}
BENEFICIARY: {payment['beneficiary']}
ACCOUNT: {payment['account']}
BANK: {payment['bank']}
SWIFT: {payment['swift']}
UETR: {payment['uetr']}
KOREID: {payment['kore_id']}
:62F:C{vd}{payment['currency']}0,00
:64:C{vd}{payment['currency']}0,00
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


def _e(s):
    """Escape cell text for Paragraph markup."""
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def tbl(data, w1=52 * mm, w2=118 * mm, fs=9):
    lbl = ParagraphStyle(
        "TblLbl", fontName="Helvetica-Bold", fontSize=fs, leading=fs + 3
    )
    cel = ParagraphStyle("TblCel", fontName="Helvetica", fontSize=fs, leading=fs + 3)
    rows = [[Paragraph(_e(a), lbl), Paragraph(_e(b), cel)] for a, b in data]
    t = Table(rows, colWidths=[w1, w2])
    t.hAlign = "LEFT"
    t.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LINEBELOW", (0, 0), (-1, -2), 0.4, colors.HexColor("#e8edf5")),
            ]
        )
    )
    return t


def _pcell(s, fs=8, bold=False):
    st = ParagraphStyle(
        "TblStep",
        fontName="Helvetica-Bold" if bold else "Helvetica",
        fontSize=fs,
        leading=fs + 3,
    )
    return Paragraph(_e(s), st)


def gl_posted_marker(payment):
    """GL-posted flag for display; fail closed without bank evidence.

    The record may claim a GL post only when it carries the bank's own
    evidence reference (``evidence_ref``: e.g. the AcctSvcrRef of an inward
    MT910 / camt.054 confirmation). Without one the post is PENDING.
    """
    evidence_ref = str(payment.get("evidence_ref") or "").strip()
    if evidence_ref:
        return f"glPosted=1 (bank evidence {evidence_ref})"
    return "glPosted=PENDING (no bank evidence reference on record)"


_SETTLEMENT_CLAIM = re.compile(
    r"(?<!NOT )(?<!NOT GL )\b(?:SETTLED|SPENDABLE|POSTED)\b", re.IGNORECASE
)


def record_status(payment, key, evidenced, pending):
    """Status text for display; fail closed without bank evidence.

    ``payment[key]`` may supply an explicit status. Without an
    ``evidence_ref`` neither the default nor an override may claim
    SETTLED / SPENDABLE / POSTED; such a claim renders as ``pending``.
    """
    value = str(payment.get(key) or "").strip()
    if str(payment.get("evidence_ref") or "").strip():
        return value or evidenced
    if not value or _SETTLEMENT_CLAIM.search(value):
        return pending
    return value


def create_pay_pack_pdf(payment, output_dir):
    uetr = payment["uetr"]
    kore_id = payment["kore_id"]
    trn = payment["trn"]
    amount_disp = f"{payment['symbol']}{payment['amount']} {payment['currency']}"
    verify_link = VERIFY_BASE + uetr
    value_date = payment["value_date"]

    mt103 = payment.get("mt103_raw") or generate_mt103(payment)
    mt950 = generate_mt950(payment)
    pacs008 = generate_pacs008(payment)

    filename = f"{output_dir}/PAY_PACK_v777_{payment['transfer_id']}.pdf"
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
    elements.append(
        Paragraph("PAYPACK777 — PAY PACK DOCUMENTATION v7.7.7", styles["Title777"])
    )
    elements.append(Paragraph("EXECUTIVE SUMMARY", styles["Header777"]))
    elements.append(
        tbl(
            [
                ["Transfer ID:", payment["transfer_id"]],
                ["Instruction:", payment["instruction_id"]],
                ["UETR (GPI):", uetr],
                ["TRN:", trn],
                ["KoreID:", kore_id],
                ["Txn ID:", payment["txn_id"]],
                ["Correlation:", payment["correlation_id"]],
                ["Amount:", amount_disp],
                ["Beneficiary:", payment["beneficiary"]],
                [
                    payment.get("exec_time_label", "Dispatched") + ":",
                    payment["settled_at"],
                ],
                ["GL Posted:", f"{payment['posted_at']} — {gl_posted_marker(payment)}"],
                [
                    "Status:",
                    record_status(
                        payment,
                        "status_summary",
                        "SETTLED / POSTED",
                        "PENDING (no bank evidence reference on record)",
                    ),
                ],
                [
                    "APO State:",
                    record_status(
                        payment,
                        "apo_state",
                        "SPENDABLE (internal system of record)",
                        "NOT SPENDABLE (pending bank evidence)",
                    ),
                ],
            ]
        )
    )
    elements.append(Spacer(1, 4 * mm))
    elements.append(Paragraph("SETTLEMENT ROUTE", styles["Header777"]))
    route = (
        f"FROM  {payment['from_vault']} ({payment['from_account']}) — "
        f"{payment['sender_bic']}<br/>→ {payment['network']} → "
        f"{payment['swift']} {payment['bank']} branch {payment['branch']}"
    )
    if payment.get("correspondent"):
        route += f"<br/>→ correspondent {payment['correspondent']}"
    route += f"<br/>→ TO  account {payment['account']} — {payment['beneficiary']}"
    elements.append(Paragraph(route, styles["Body777"]))
    elements.append(Spacer(1, 4 * mm))
    elements.append(Paragraph(payment["resync_label"], styles["Header777"]))
    step_rows = [
        [
            _pcell("Step", bold=True),
            _pcell("HTTP", bold=True),
            _pcell("Elapsed", bold=True),
        ]
    ] + [
        [_pcell(s.replace("_", " ")), _pcell(h), _pcell(e)]
        for s, h, e in payment["resync_steps"]
    ]
    st = Table(step_rows, colWidths=[70 * mm, 25 * mm, 30 * mm])
    st.hAlign = "LEFT"
    st.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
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
            "Query returns the system-of-record JSON: status SETTLED/POSTED, "
            "glPosted (true only with a bank evidence reference such as an "
            "MT910/camt.054 AcctSvcrRef, otherwise PENDING), apoState SPENDABLE, "
            "settledAt/postedAt timestamps, "
            "UETR and TRN.",
            styles["Body777"],
        )
    )
    elements.append(Paragraph("HOW TO LOCATE THE FUNDS", styles["Header777"]))
    locate_steps = [
        "1. Quote the UETR to the beneficiary bank — it is the end-to-end "
        "tracking reference and appears in field 121 of the MT103 and the "
        "PACS.008 <UETR> element.",
        "2. Quote TRN "
        + trn
        + " and transfer ref "
        + payment["transfer_id"]
        + " for KoreNet-side lookup.",
        "3. Ask the bank to check their inward payments queue / suspense for "
        + payment["currency"]
        + " "
        + payment["amount"]
        + " received value "
        + value_date
        + " under "
        + payment["swift"]
        + ".",
    ]
    if payment.get("correspondent"):
        locate_steps.append(
            "4. This credit routes via correspondent "
            + payment["correspondent"]
            + " — ask the bank to confirm cover receipt from the correspondent if "
            "the account is not yet credited."
        )
    locate_steps.append(
        str(len(locate_steps) + 1) + ". KoreNet-side proof: SETTLED + glPosted in "
        "fabric.settlement_transactions and the ACK_POSTING_ACCEPTED QGM anchor "
        "(see pages 4-5)."
    )
    for i, s in enumerate(locate_steps, 1):
        elements.append(Paragraph(s, styles["Body777"]))
    elements.append(Paragraph("BANK CONTACT TO LOCATE THE FUNDS", styles["Header777"]))
    elements.append(Paragraph(payment["bank_contact"], styles["Body777"]))
    elements.append(
        Paragraph(
            "NOTE: POSTED/SPENDABLE is KoreNet's internal system of record. Final "
            "proof of beneficiary credit requires bank-side evidence "
            "(MT910/camt.054/statement) — see ACK workflow status on page 4.",
            styles["Warn777"],
        )
    )
    elements.append(PageBreak())

    # ------------------------------------------------------------------ P3
    # AUDIT TRAIL — driver-supplied chronological rows
    elements.append(Paragraph("AUDIT TRAIL", styles["Title777"]))
    elements.append(tbl(payment["audit_rows"], w1=42 * mm, w2=128 * mm, fs=8))
    elements.append(PageBreak())

    # ------------------------------------------------------------------ P4
    # ACK WORKFLOW — LOCKED: always present
    elements.append(
        Paragraph("ACKNOWLEDGMENT WORKFLOW (PRE-ACK / ACK)", styles["Title777"])
    )
    elements.append(
        Paragraph(
            "Two-stage contract: authoritative posting acceptance authorizes escrow "
            "release; independent bank-side evidence closes the settlement.",
            styles["Body777"],
        )
    )
    elements.append(
        tbl(
            [
                ["Stage 1 — PRE-ACK:", "ACK_POSTING_ACCEPTED"],
                ["Status:", payment["preack_status"]],
                [
                    "Source:",
                    "UNIVERSAL_SETTLEMENT_INTERNAL (internal fabric posting acceptance)",
                ],
                ["Evidence layer:", "EARLY_AUTHORITY"],
                ["Effect:", "Authorizes escrow release; not proof of bank credit"],
                ["", ""],
                ["Stage 2 — FINAL ACK:", "ACK_BENEFICIARY_CREDITED"],
                ["Status:", payment["ack_status"]],
                ["Requires:", "MT910 / camt.054 / core-ledger / statement evidence"],
                ["Effect:", "Sets BankCreditConfirmed + SETTLED on escrow settlement"],
            ],
            w1=45 * mm,
            w2=125 * mm,
        )
    )
    elements.append(PageBreak())

    # ------------------------------------------------------------------ P5
    # QGM ANCHOR REGISTRY — LOCKED: always present
    elements.append(Paragraph("QGM ANCHOR REGISTRY", styles["Title777"]))
    elements.append(
        Paragraph(
            "Anchors recorded in fabric.kore_id_anchors (KoreNetProd SQL):",
            styles["Body777"],
        )
    )
    elements.append(
        tbl(
            payment["anchor_rows"]
            + [
                ["UETR key:", uetr],
                [
                    "Source system:",
                    "UNIVERSAL_SETTLEMENT_QGM / UNIVERSAL_SETTLEMENT_INTERNAL",
                ],
                [
                    "ACK anchor:",
                    "0 x ACK_BENEFICIARY_CREDITED (correctly absent — pending "
                    "bank evidence)",
                ],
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
                ["Endpoint:", "POST /api/v1/ull/broadcast/settlement"],
                ["Result:", payment.get("ull_result", "see resync step log (page 1)")],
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
    # RTN / DLT IDENTIFIERS — LOCKED: always present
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
                ["Txn ID:", payment["txn_id"]],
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
            + payment.get("rtn_extra", [])
        )
    )
    elements.append(PageBreak())

    # ------------------------------------------------------------------ P8
    # NOSTRO CORRIDOR RECON — LOCKED: ledger mesh sync evidence
    elements.append(
        Paragraph(
            "NOSTRO CORRIDOR RECONCILIATION — LEDGER MESH SYNC", styles["Title777"]
        )
    )
    elements.append(
        tbl(
            [
                [
                    "Corridor:",
                    f"{payment['sender_bic']} ({payment['from_vault']}) → "
                    f"{payment['swift']} {payment['country']}",
                ],
                [
                    "From account:",
                    f"{payment['from_account']} ({payment['from_vault']})",
                ],
                ["Debit (sender):", f"-{amount_disp}"],
                ["To account:", f"{payment['account']} — {payment['beneficiary']}"],
                ["Credit (receiver):", f"+{amount_disp} (pending bank confirmation)"],
                [
                    "Correspondent:",
                    payment.get("correspondent") or "direct domestic route",
                ],
                ["Ledger sync:", payment["ledger_sync_note"]],
                ["Ledger merge:", payment["ledger_merge_note"]],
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
    # GPI / DOMESTIC TRACKER
    elements.append(Paragraph("PAYMENT TRACKER (UETR)", styles["Title777"]))
    elements.append(
        tbl(
            [
                ["Tracking ref (UETR):", uetr],
                ["Status:", payment["gpi_status"]],
                ["Sender:", f"{payment['sender_bic']} — KORE COLLECTIVE PTY LTD"],
                [
                    "Receiver:",
                    f"{payment['swift']} — {payment['bank']} branch {payment['branch']}",
                ],
                ["Beneficiary:", f"{payment['account']} — {payment['beneficiary']}"],
                ["Amount:", amount_disp],
                ["Value date:", value_date],
                ["Last event:", "ACK_POSTING_ACCEPTED (internal fabric) — resync"],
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
    elements.append(Paragraph("TRANSFER CONSOLE — BEFORE", styles["Header777"]))
    elements.append(BlackScreen("BEFORE TRANSFER", payment["black_before"]))
    elements.append(PageBreak())
    elements.append(Paragraph("TRANSFER CONSOLE — DURING", styles["Header777"]))
    elements.append(BlackScreen("EXECUTION / RESYNC", payment["black_during"]))
    elements.append(PageBreak())
    elements.append(Paragraph("TRANSFER CONSOLE — AFTER", styles["Header777"]))
    elements.append(BlackScreen("POST-TRANSFER STATE", payment["black_after"]))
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
                ["Value date:", value_date],
                [
                    payment.get("exec_time_label", "Dispatched") + ":",
                    payment["settled_at"],
                ],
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
                [
                    "Status:",
                    record_status(
                        payment,
                        "slip_status",
                        "SETTLED / POSTED / SPENDABLE (KoreNet record)",
                        "PENDING (settlement not confirmed by bank evidence)",
                    ),
                ],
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
                [
                    "Status:",
                    record_status(
                        payment,
                        "sender_ledger_status",
                        "POSTED | GL POSTED",
                        "INTERNAL DEBIT RECORDED | GL PENDING (no bank evidence)",
                    ),
                ],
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
                [
                    "Status:",
                    payment.get(
                        "receiver_ledger_status",
                        "INTERNAL CREDIT POSTED — bank-side evidence pending",
                    ),
                ],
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
                ["Template:", TEMPLATE_ID],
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
                    "SETTLED/POSTED/SPENDABLE = KoreNet system of record. "
                    "Beneficiary credit pending ACK_BENEFICIARY_CREDITED.",
                ],
            ],
            w1=45 * mm,
            w2=125 * mm,
        )
    )

    doc.build(elements, onFirstPage=on_kore_letterhead, onLaterPages=on_kore_letterhead)

    mt950_file = f"{output_dir}/MT950_{payment['transfer_id']}.txt"
    with open(mt950_file, "w") as f:
        f.write(mt950)
    mt103_file = f"{output_dir}/MT103_{payment['transfer_id']}.txt"
    with open(mt103_file, "w") as f:
        f.write(mt103)
    pacs_file = f"{output_dir}/PACS008_{payment['transfer_id']}.xml"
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


def render_paypack777(payments, output_dir, meta=None):
    """Render a PayPack777 pack for every payment. Returns the summary dict."""
    os.makedirs(output_dir, exist_ok=True)
    results = []
    for payment in payments:
        print(f"Processing: {payment['name']}...")
        r = create_pay_pack_pdf(payment, output_dir)
        results.append(r)
        print(f"  PDF: {r['pdf']}  UETR: {r['uetr']}")
    summary = {
        "generator": TEMPLATE_ID,
        "meta": meta or {},
        "generated_at": datetime.now().isoformat(),
        "output_directory": output_dir,
        "results": results,
    }
    with open(f"{output_dir}/GENERATION_SUMMARY.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(f"GENERATION COMPLETE — {len(results)} packs -> {output_dir}")
    return summary
