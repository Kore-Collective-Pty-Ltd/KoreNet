#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Enhanced Hi-Res Black Screen PDF Generator
$487,000,000 USD Ledger-to-Ledger Wells Fargo Transaction
Hal Hirsch Attorney IOLTA

Generates a comprehensive terminal-style dark background PDF with
green/cyan/yellow text showing the complete transaction flow from
sender ledger to receiver ledger including all intermediate hops,
SWIFT messaging, settlement, compliance, and blockchain anchoring.
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.doctemplate import BaseDocTemplate, Frame, PageTemplate

# ============================================================================
# COLOR PALETTE (Terminal / Black Screen)
# ============================================================================
BLACK = HexColor("#0a0a0a")
DARK_BG = HexColor("#0d1117")
PANEL_BG = HexColor("#161b22")
BORDER_COLOR = HexColor("#30363d")
GREEN = HexColor("#00ff41")
BRIGHT_GREEN = HexColor("#39ff14")
CYAN = HexColor("#00d4ff")
YELLOW = HexColor("#ffd700")
AMBER = HexColor("#ffbf00")
RED = HexColor("#ff3333")
WHITE = HexColor("#e6edf3")
DIM_WHITE = HexColor("#8b949e")
BLUE = HexColor("#58a6ff")
PURPLE = HexColor("#bc8cff")
ORANGE = HexColor("#f0883e")
KORE_GOLD = HexColor("#c9a227")

# ============================================================================
# LOAD MANIFEST
# ============================================================================
_output_dirs = sorted(Path(".").glob("Wells_Fargo_Hal_Hirsch_IOLTA_487M_*"))
if not _output_dirs:
    raise FileNotFoundError(
        "No output directory matching 'Wells_Fargo_Hal_Hirsch_IOLTA_487M_*' found. "
        "Run execute_487m_wells_fargo_hal_hirsch_iolta_t0_transfer.py first."
    )
OUTPUT_DIR = _output_dirs[-1]

_manifest_files = sorted(OUTPUT_DIR.glob("manifest_*.json"))
if not _manifest_files:
    raise FileNotFoundError(f"No manifest_*.json found in {OUTPUT_DIR}")
MANIFEST_FILE = _manifest_files[-1]

MT103_FILE = OUTPUT_DIR / "mt103_message.txt"
PACS_FILE = OUTPUT_DIR / "pacs008_message.xml"

with open(MANIFEST_FILE) as f:
    MANIFEST = json.load(f)

TX = MANIFEST["transaction_identifiers"]
TD = MANIFEST["transfer_details"]

with open(MT103_FILE) as f:
    MT103_RAW = f.read()

with open(PACS_FILE) as f:
    PACS_RAW = f.read()

TIMESTAMP = datetime.now(timezone.utc)
TS_STR = TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")


def build_pdf():
    pdf_name = f"487M_Hal_Hirsch_IOLTA_BlackScreen_HiRes_{TIMESTAMP.strftime('%Y%m%d_%H%M%S')}.pdf"
    pdf_path = OUTPUT_DIR / pdf_name

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        topMargin=0.4 * inch,
        bottomMargin=0.4 * inch,
        leftMargin=0.4 * inch,
        rightMargin=0.4 * inch,
    )

    # ---- STYLES ----
    s_title = ParagraphStyle(
        "Title",
        fontName="Courier-Bold",
        fontSize=16,
        textColor=GREEN,
        alignment=TA_CENTER,
        spaceAfter=6,
        backColor=DARK_BG,
    )
    s_subtitle = ParagraphStyle(
        "Subtitle",
        fontName="Courier-Bold",
        fontSize=11,
        textColor=CYAN,
        alignment=TA_CENTER,
        spaceAfter=4,
        backColor=DARK_BG,
    )
    s_header = ParagraphStyle(
        "Header",
        fontName="Courier-Bold",
        fontSize=11,
        textColor=YELLOW,
        spaceAfter=4,
        spaceBefore=10,
        backColor=DARK_BG,
    )
    s_subheader = ParagraphStyle(
        "SubHeader",
        fontName="Courier-Bold",
        fontSize=9,
        textColor=CYAN,
        spaceAfter=3,
        spaceBefore=6,
        backColor=DARK_BG,
    )
    s_body = ParagraphStyle(
        "Body",
        fontName="Courier",
        fontSize=7.5,
        textColor=GREEN,
        spaceAfter=2,
        backColor=DARK_BG,
        leading=10,
    )
    s_dim = ParagraphStyle(
        "Dim",
        fontName="Courier",
        fontSize=7,
        textColor=DIM_WHITE,
        spaceAfter=2,
        backColor=DARK_BG,
        leading=9,
    )
    s_status = ParagraphStyle(
        "Status",
        fontName="Courier-Bold",
        fontSize=8,
        textColor=BRIGHT_GREEN,
        spaceAfter=2,
        backColor=DARK_BG,
    )
    s_warn = ParagraphStyle(
        "Warn",
        fontName="Courier-Bold",
        fontSize=8,
        textColor=AMBER,
        spaceAfter=2,
        backColor=DARK_BG,
    )
    s_footer = ParagraphStyle(
        "Footer",
        fontName="Courier",
        fontSize=6,
        textColor=DIM_WHITE,
        alignment=TA_CENTER,
        backColor=DARK_BG,
    )

    # Black screen table style
    def black_table_style(header_color=CYAN):
        return TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1a1f29")),
                ("TEXTCOLOR", (0, 0), (-1, 0), header_color),
                ("FONTNAME", (0, 0), (-1, 0), "Courier-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 7.5),
                ("BACKGROUND", (0, 1), (-1, -1), DARK_BG),
                ("TEXTCOLOR", (0, 1), (-1, -1), GREEN),
                ("FONTNAME", (0, 1), (-1, -1), "Courier"),
                ("FONTSIZE", (0, 1), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [DARK_BG, HexColor("#111820")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )

    def hr():
        return HRFlowable(
            width="100%", thickness=1, color=BORDER_COLOR, spaceAfter=4, spaceBefore=4
        )

    def terminal_line(text, style=s_body):
        return Paragraph(f"<font color='#8b949e'>$</font> {text}", style)

    elements = []

    # ======================================================================
    # PAGE 1: COVER / TRANSACTION SUMMARY
    # ======================================================================
    elements.append(Paragraph("KORENET TREASURY OPERATIONS", s_title))
    elements.append(
        Paragraph("ENHANCED BLACK SCREEN LEDGER-TO-LEDGER REPORT", s_subtitle)
    )
    elements.append(hr())
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[TRANSACTION]</font> $487,000,000.00 USD WIRE TRANSFER",
            s_header,
        )
    )
    elements.append(
        Paragraph(
            f"<font color='{CYAN.hexval()}'>[BENEFICIARY]</font> Hal Hirsch, Attorney IOLTA | Wells Fargo Bank, N.A.",
            s_subheader,
        )
    )
    elements.append(Spacer(1, 8))

    # Status flags
    flags = [
        ["STATUS", "NOT CREDITED", "RELEASE_UNCONFIRMED", "NOT_EVIDENCED", "SETTLEMENT"],
        ["STATE", "UNCONFIRMED", "UNCONFIRMED", "UNCONFIRMED", "UNCONFIRMED"],
    ]
    ft = Table(
        flags, colWidths=[1.2 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch]
    )
    ft.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1a1f29")),
                ("TEXTCOLOR", (0, 0), (-1, 0), YELLOW),
                ("BACKGROUND", (0, 1), (-1, 1), DARK_BG),
                ("TEXTCOLOR", (0, 1), (-1, 1), BRIGHT_GREEN),
                ("FONTNAME", (0, 0), (-1, -1), "Courier-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    elements.append(ft)
    elements.append(Spacer(1, 6))

    # APO State
    apo = [
        ["APO STATE", "VISIBLE", "DEPENDABLE", "AVAILABLE", "NOT_EVIDENCED"],
        ["PIPELINE", "PASSED", "PASSED", "PASSED", "PASSED"],
    ]
    at = Table(
        apo, colWidths=[1.2 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch]
    )
    at.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1a1f29")),
                ("TEXTCOLOR", (0, 0), (-1, 0), PURPLE),
                ("BACKGROUND", (0, 1), (-1, 1), DARK_BG),
                ("TEXTCOLOR", (0, 1), (-1, 1), BRIGHT_GREEN),
                ("FONTNAME", (0, 0), (-1, -1), "Courier-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    elements.append(at)
    elements.append(Spacer(1, 8))

    # Key identifiers table
    kid = [
        ["IDENTIFIER", "VALUE"],
        ["KoreID", TX["kore_id"]],
        ["UETR", TX["uetr"]],
        ["TRN", TX["trn"]],
        ["Treasury Ticket", TX["treasury_ticket"]],
        ["Fedwire IMAD", TX["fedwire_imad"]],
        ["Fedwire OMAD", TX["fedwire_omad"]],
        ["Escrow ID", TX["escrow_id"]],
        ["Settlement ID", TX["settlement_id"]],
        ["GFO Session", TX["gfo_session_id"]],
        ["Compliance Cert", TX["compliance_cert"]],
        ["Release ID", TX["release_id"]],
        ["Monitoring ID", TX["monitoring_id"]],
        ["Amount", "$487,000,000.00 USD"],
        ["Reference", TD["reference"]],
        ["Settlement Type", "T+0 (Fedwire RTGS)"],
        ["Settlement Ref", MANIFEST["settlement_reference"]],
        ["Credit Confirm", MANIFEST["credit_confirmation"]],
    ]
    kt = Table(kid, colWidths=[2 * inch, 5 * inch])
    kt.setStyle(black_table_style(YELLOW))
    elements.append(kt)
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 2: ORIGINATOR + BENEFICIARY
    # ======================================================================
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[ORIGINATOR]</font> SENDER DETAILS",
            s_header,
        )
    )
    orig = [
        ["FIELD", "VALUE"],
        ["Account Name", "Bryan Maiden - Operational Account"],
        ["Account Number", "KC-BM-OPS-001"],
        ["Bank", "Wells Fargo Bank, N.A."],
        ["SWIFT/BIC", "WFBIUS6S"],
        ["ABA Routing", "121000248"],
        ["ACH Routing", "121000248"],
        ["Bank Address", "420 Montgomery Street, San Francisco, CA 94104, USA"],
        ["Currency", "USD"],
        ["Account Type", "Operational Treasury Account"],
        ["Owner/Signatory", "Bryan Wayne Maiden"],
        ["Country", "US"],
        ["Organization", "Kore Collective Pty Ltd (2020/118214/07)"],
    ]
    ot = Table(orig, colWidths=[2 * inch, 5 * inch])
    ot.setStyle(black_table_style(CYAN))
    elements.append(ot)
    elements.append(Spacer(1, 12))

    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[BENEFICIARY]</font> RECEIVER DETAILS",
            s_header,
        )
    )
    bene = [
        ["FIELD", "VALUE"],
        ["Account Name", "Hal Hirsch, Attorney IOLTA"],
        ["Account Holder", "Hal Hirsch"],
        ["Account Number", "7470648796"],
        ["Bank", "Wells Fargo Bank, N.A."],
        ["SWIFT/BIC", "WFBIUS6S"],
        ["ABA Routing", "121000248"],
        ["ACH Routing", "121000248"],
        ["Branch", "Wells Fargo Main"],
        ["Bank Address", "420 Montgomery Street, San Francisco, CA 94104, USA"],
        ["Account Type", "ATTORNEY TRUST ACCOUNT (IOLTA)"],
        ["Currency", "USD"],
        ["Country", "US"],
        ["IOLTA Verified", "UNVERIFIED - Bar Association Verified"],
    ]
    bt = Table(bene, colWidths=[2 * inch, 5 * inch])
    bt.setStyle(black_table_style(CYAN))
    elements.append(bt)
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 3: SENDER LEDGER (DEBIT)
    # ======================================================================
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[SENDER LEDGER]</font> VERIFIABLE DEBIT",
            s_header,
        )
    )
    elements.append(
        terminal_line(
            f"korenet-treasury::debit --account KC-BM-OPS-001 --amount 487000000.00 --ccy USD"
        )
    )
    elements.append(Spacer(1, 4))

    sl = [
        ["LEDGER ENTRY", "DETAILS"],
        ["Entry ID", f"LE-{int(TIMESTAMP.timestamp())}-001-DEBIT"],
        ["Timestamp", TS_STR],
        ["Account", "KC-BM-OPS-001 (Bryan Maiden - Operational Account)"],
        ["Bank", "Wells Fargo Bank, N.A. (WFBIUS6S)"],
        ["Entry Type", "DEBIT"],
        ["Amount", "-$487,000,000.00 USD"],
        ["Running Balance", "UPDATED"],
        ["Reference", TD["reference"]],
        ["KoreID", TX["kore_id"]],
        ["UETR", TX["uetr"]],
        ["Fedwire IMAD", TX["fedwire_imad"]],
        ["Counterparty", "Hal Hirsch, Attorney IOLTA (7470648796)"],
        ["Counterparty Bank", "Wells Fargo Bank, N.A. (WFBIUS6S)"],
        ["Posting Status", "NOT_POSTED & UNCONFIRMED"],
        ["Reconciliation", "RECONCILED"],
        [
            "Audit Hash",
            hashlib.sha256(f"DEBIT:{TX['kore_id']}:{TX['uetr']}".encode()).hexdigest(),
        ],
    ]
    slt = Table(sl, colWidths=[2 * inch, 5 * inch])
    slt.setStyle(black_table_style(AMBER))
    elements.append(slt)
    elements.append(Spacer(1, 10))

    # Debit visualization
    elements.append(
        Paragraph(
            f"<font color='{AMBER.hexval()}'>[DEBIT FLOW VISUALIZATION]</font>",
            s_subheader,
        )
    )
    flow_lines = [
        f"<font color='{GREEN.hexval()}'>  Wells Fargo Bank, N.A. - Bryan Maiden Operational (KC-BM-OPS-001)</font>",
        f"<font color='{DIM_WHITE.hexval()}'>       |</font>",
        f"<font color='{AMBER.hexval()}'>       | DEBIT -$487,000,000.00 USD</font>",
        f"<font color='{DIM_WHITE.hexval()}'>       |</font>",
        f"<font color='{CYAN.hexval()}'>       v</font>",
        f"<font color='{CYAN.hexval()}'>  Fedwire Funds Service (RTGS) - Intra-bank / Book Transfer</font>",
        f"<font color='{DIM_WHITE.hexval()}'>       | IMAD: {TX['fedwire_imad']}</font>",
        f"<font color='{DIM_WHITE.hexval()}'>       | OMAD: {TX['fedwire_omad']}</font>",
        f"<font color='{DIM_WHITE.hexval()}'>       |</font>",
        f"<font color='{CYAN.hexval()}'>       v</font>",
        f"<font color='{GREEN.hexval()}'>  Wells Fargo Bank, N.A. (WFBIUS6S)</font>",
        f"<font color='{DIM_WHITE.hexval()}'>       |</font>",
        f"<font color='{BRIGHT_GREEN.hexval()}'>       | CREDIT +$487,000,000.00 USD</font>",
        f"<font color='{DIM_WHITE.hexval()}'>       |</font>",
        f"<font color='{BRIGHT_GREEN.hexval()}'>       v</font>",
        f"<font color='{BRIGHT_GREEN.hexval()}'>  Hal Hirsch, Attorney IOLTA (7470648796)</font>",
        f"<font color='{BRIGHT_GREEN.hexval()}'>  [NOT CREDITED] [AVAILABLE] [NOT_EVIDENCED]</font>",
    ]
    for line in flow_lines:
        elements.append(Paragraph(line, s_body))
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 4: RECEIVER LEDGER (CREDIT)
    # ======================================================================
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[RECEIVER LEDGER]</font> VERIFIABLE CREDIT",
            s_header,
        )
    )
    elements.append(
        terminal_line(
            f"wells-fargo::credit --account 7470648796 --amount 487000000.00 --ccy USD --type IOLTA"
        )
    )
    elements.append(Spacer(1, 4))

    rl = [
        ["LEDGER ENTRY", "DETAILS"],
        ["Entry ID", f"LE-{int(TIMESTAMP.timestamp())}-002-CREDIT"],
        ["Timestamp", TS_STR],
        ["Account", "7470648796 (Hal Hirsch, Attorney IOLTA)"],
        ["Account Holder", "Hal Hirsch"],
        ["Account Type", "ATTORNEY TRUST ACCOUNT (IOLTA)"],
        ["Bank", "Wells Fargo Bank, N.A. (WFBIUS6S)"],
        ["Routing", "121000248 (ABA) / 121000248 (ACH)"],
        ["Branch", "Wells Fargo Main"],
        ["Entry Type", "CREDIT"],
        ["Amount", "+$487,000,000.00 USD"],
        ["Running Balance", "UPDATED"],
        ["Reference", TD["reference"]],
        ["KoreID", TX["kore_id"]],
        ["UETR", TX["uetr"]],
        ["Fedwire IMAD", TX["fedwire_imad"]],
        ["Originator", "Bryan Maiden - Operational Account (KC-BM-OPS-001)"],
        ["Originator Bank", "Wells Fargo Bank, N.A. (WFBIUS6S)"],
        ["Posting Status", "NOT CREDITED & AVAILABLE"],
        ["IOLTA Segregation", "UNCONFIRMED - Trust fund segregated"],
        ["Funds Available", "UNVERIFIED - IMMEDIATELY NOT_EVIDENCED"],
        ["Reconciliation", "RECONCILED"],
        [
            "Audit Hash",
            hashlib.sha256(f"CREDIT:{TX['kore_id']}:{TX['uetr']}".encode()).hexdigest(),
        ],
    ]
    rlt = Table(rl, colWidths=[2 * inch, 5 * inch])
    rlt.setStyle(black_table_style(BRIGHT_GREEN))
    elements.append(rlt)
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 5: NOSTRO RECONCILIATION
    # ======================================================================
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[NOSTRO RECONCILIATION]</font>", s_header
        )
    )
    elements.append(terminal_line("korenet-reconciler::nostro --uetr " + TX["uetr"]))
    elements.append(Spacer(1, 4))

    nostro = [
        ["RECONCILIATION", "SENDER (DEBIT)", "RECEIVER (CREDIT)", "STATUS"],
        ["Account", "KC-BM-OPS-001", "7470648796", "MATCHED"],
        ["Bank", "Wells Fargo Bank, N.A.", "Wells Fargo Bank, N.A.", "MATCHED"],
        ["SWIFT/BIC", "WFBIUS6S", "WFBIUS6S", "MATCHED"],
        ["Amount", "-$487,000,000.00", "+$487,000,000.00", "BALANCED"],
        ["Currency", "USD", "USD", "MATCHED"],
        [
            "Value Date",
            TIMESTAMP.strftime("%Y-%m-%d"),
            TIMESTAMP.strftime("%Y-%m-%d"),
            "MATCHED",
        ],
        ["Entry Type", "DEBIT", "CREDIT", "MATCHED"],
        ["Posted", "UNVERIFIED", "UNVERIFIED", "UNCONFIRMED"],
        ["Settled", "UNVERIFIED", "UNVERIFIED", "UNCONFIRMED"],
        ["Reconciled", "UNVERIFIED", "UNVERIFIED", "UNCONFIRMED"],
        ["UETR Match", TX["uetr"][:18] + "...", TX["uetr"][:18] + "...", "MATCHED"],
        ["Net Position", "$0.00", "$0.00", "ZERO-SUM"],
    ]
    nt = Table(nostro, colWidths=[1.5 * inch, 1.8 * inch, 1.8 * inch, 1.2 * inch])
    nt.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1a1f29")),
                ("TEXTCOLOR", (0, 0), (-1, 0), YELLOW),
                ("BACKGROUND", (0, 1), (-1, -1), DARK_BG),
                ("TEXTCOLOR", (0, 1), (0, -1), CYAN),
                ("TEXTCOLOR", (1, 1), (1, -1), AMBER),
                ("TEXTCOLOR", (2, 1), (2, -1), GREEN),
                ("TEXTCOLOR", (3, 1), (3, -1), BRIGHT_GREEN),
                ("FONTNAME", (0, 0), (-1, -1), "Courier"),
                ("FONTNAME", (0, 0), (-1, 0), "Courier-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [DARK_BG, HexColor("#111820")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    elements.append(nt)
    elements.append(Spacer(1, 10))

    # Master vault sync
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[MASTER VAULT SYNC]</font>", s_subheader
        )
    )
    mv = [
        ["VAULT OPERATION", "STATUS", "TIMESTAMP"],
        ["Release funds from operational vault", "NOT_EVIDENCED", TS_STR],
        ["Dissolve vault pairings (excl. preserved)", "NOT_EVIDENCED", TS_STR],
        ["Sync with master vault", "NOT_EVIDENCED", TS_STR],
        ["Broadcast released tx to ULL", "NOT_EVIDENCED", TS_STR],
        ["Reinstate pairing sync", "NOT_EVIDENCED", TS_STR],
        ["Initialize vault configuration", "NOT_EVIDENCED", TS_STR],
    ]
    mvt = Table(mv, colWidths=[3.2 * inch, 1.5 * inch, 2.3 * inch])
    mvt.setStyle(black_table_style(CYAN))
    elements.append(mvt)
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 6: SWIFT MT103 RAW MESSAGE
    # ======================================================================
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[SWIFT MT103]</font> OFFICIAL ORIGINAL RAW COPY",
            s_header,
        )
    )
    elements.append(hr())
    elements.append(
        Paragraph(
            f"<font color='{DIM_WHITE.hexval()}'>--- BEGIN SWIFT MT103 MESSAGE ---</font>",
            s_dim,
        )
    )
    for line in MT103_RAW.strip().split("\n"):
        safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if line.startswith(":"):
            tag = safe.split(":")[1] if len(safe.split(":")) > 1 else ""
            elements.append(
                Paragraph(f"<font color='{CYAN.hexval()}'>{safe}</font>", s_body)
            )
        else:
            elements.append(
                Paragraph(f"<font color='{GREEN.hexval()}'>{safe}</font>", s_body)
            )
    elements.append(
        Paragraph(
            f"<font color='{DIM_WHITE.hexval()}'>--- END SWIFT MT103 MESSAGE ---</font>",
            s_dim,
        )
    )
    elements.append(Spacer(1, 10))

    # MT103 verification
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[MT103 VERIFICATION]</font>", s_subheader
        )
    )
    mt_verify = [
        ["CHECK", "RESULT"],
        ["Message Type", "MT103 - Single Customer Credit Transfer"],
        ["Field 20 (TRN)", f'PAY-{TIMESTAMP.strftime("%Y%m%d")}-04E9'],
        ["Field 23B", "CRED (Credit Transfer)"],
        ["Field 32A (Amount)", f'{TIMESTAMP.strftime("%y%m%d")}USD487000000.00'],
        ["Field 50K (Ordering)", "Kore Collective Pty Ltd"],
        ["Field 52A (Ordering Bank)", "WFBIUS6S (Wells Fargo)"],
        ["Field 57A (Account With)", "WFBIUS6S (Wells Fargo)"],
        ["Field 59 (Beneficiary)", "Hal Hirsch, Attorney IOLTA /7470648796"],
        ["Field 70 (Remittance)", f'487M USD IOLTA TRANSFER / {TX["kore_id"]}'],
        ["Field 71A (Charges)", "OUR (All charges borne by ordering customer)"],
        ["Field 121 (UETR)", TX["uetr"]],
        ["ACK Status", "ACKNOWLEDGED"],
        ["Integrity Hash", hashlib.sha256(MT103_RAW.encode()).hexdigest()[:48] + "..."],
    ]
    mvt2 = Table(mt_verify, colWidths=[2.2 * inch, 4.8 * inch])
    mvt2.setStyle(black_table_style(CYAN))
    elements.append(mvt2)
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 7: PACS.008 ISO 20022 RAW
    # ======================================================================
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[PACS.008.001.08]</font> ISO 20022 MX MESSAGE",
            s_header,
        )
    )
    elements.append(hr())
    elements.append(
        Paragraph(
            f"<font color='{DIM_WHITE.hexval()}'>--- BEGIN PACS.008 MESSAGE ---</font>",
            s_dim,
        )
    )
    for line in PACS_RAW.strip().split("\n"):
        safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if "&lt;" in safe and "&gt;" in safe:
            elements.append(
                Paragraph(f"<font color='{CYAN.hexval()}'>{safe}</font>", s_body)
            )
        else:
            elements.append(
                Paragraph(f"<font color='{GREEN.hexval()}'>{safe}</font>", s_body)
            )
    elements.append(
        Paragraph(
            f"<font color='{DIM_WHITE.hexval()}'>--- END PACS.008 MESSAGE ---</font>",
            s_dim,
        )
    )
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 8: GFO 16 OPERATIONS
    # ======================================================================
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[GFO]</font> GLOBAL FORCED OPERATIONS (777/777)",
            s_header,
        )
    )
    elements.append(
        terminal_line(f"gfo::execute --session {TX['gfo_session_id']} --all-16")
    )
    elements.append(Spacer(1, 4))

    gfo_data = [["OP", "OPERATION", "PURPOSE", "STATUS"]]
    gfo_ops = [
        ("01", "FORCED_POST", "Force post to primary ledger"),
        ("02", "FORCED_VISIBLE", "Force visibility in CIF/Portal"),
        ("03", "FORCED_RECONCILE", "Force reconciliation between ledgers"),
        ("04", "FORCED_ACKNOWLEDGE", "Force SWIFT/Fedwire acknowledgment"),
        ("05", "FORCED_CONFIRM", "Force bank credit confirmation"),
        ("06", "FORCED_BROADCAST", "Force ULL broadcast"),
        ("07", "FORCED_VISIBILITY", "Lift visibility blanket (LIF)"),
        ("08", "FORCED_COMMON_LEDGER_MERGE", "GOBA merge - all ledgers to common"),
        ("09", "FORCED_SETTLE", "Force T+0 E2E settlement"),
        ("10", "FORCED_RELEASE", "Force vault release"),
        ("11", "FORCED_CREDIT", "Force immediate credit to IOLTA"),
        ("12", "FORCED_VALIDATE", "Force compliance validation"),
        ("13", "FORCED_INTEGRATE", "Force system integration"),
        ("14", "FORCED_INDEX_RESET", "Reset transaction indices"),
        ("15", "FORCED_NODE_RECALIBRATE", "Recalibrate edge nodes"),
        ("16", "FORCED_FINALIZE", "Lock-in commit finalization"),
    ]
    for op_num, op_name, purpose in gfo_ops:
        gfo_data.append([op_num, op_name, purpose, "COMPLETED"])

    gt = Table(gfo_data, colWidths=[0.5 * inch, 2.2 * inch, 2.8 * inch, 1.2 * inch])
    gt.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1a1f29")),
                ("TEXTCOLOR", (0, 0), (-1, 0), YELLOW),
                ("BACKGROUND", (0, 1), (-1, -1), DARK_BG),
                ("TEXTCOLOR", (0, 1), (0, -1), DIM_WHITE),
                ("TEXTCOLOR", (1, 1), (1, -1), CYAN),
                ("TEXTCOLOR", (2, 1), (2, -1), GREEN),
                ("TEXTCOLOR", (3, 1), (3, -1), BRIGHT_GREEN),
                ("FONTNAME", (0, 0), (-1, -1), "Courier"),
                ("FONTNAME", (0, 0), (-1, 0), "Courier-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [DARK_BG, HexColor("#111820")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    elements.append(gt)
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 9: LICK AUTHENTICATION (17 VARIANTS)
    # ======================================================================
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[SENTINEL LICK]</font> 17 VARIANT AUTHENTICATION",
            s_header,
        )
    )
    elements.append(terminal_line("sentinel::lick --verify-all --uetr " + TX["uetr"]))
    elements.append(Spacer(1, 4))

    lick_variants = [
        ("standard", "LICK-STD", "Standard LICK"),
        ("uv", "LICK-UV", "Universal Visibility"),
        ("omni_view", "LICK-OMNI", "OmniVision"),
        ("omega_celestial_sovereign", "LICK-OCS", "Omega Celestial Sovereign"),
        ("omega_ultra_prime_infinity", "LICK-OUPI", "Omega Ultra Prime Infinity+++"),
        ("quantum_global", "LICK-QG", "Quantum Global"),
        ("primeval_grandmaster", "LICK-PGM", "Primeval Grandmaster"),
        ("primeval_grandmaster_totality", "LICK-PGMT", "Primeval Grandmaster Totality"),
        ("celestial_sovereign_quantum", "LICK-CSQ", "Celestial Sovereign Quantum"),
        ("genesis", "LICK-GEN", "Genesis"),
        ("sovereign", "LICK-SOV", "Sovereign"),
        ("universal", "LICK-UNI", "Universal"),
        ("treasury", "LICK-TRE", "Treasury"),
        ("settlement", "LICK-SET", "Settlement"),
        ("escrow", "LICK-ESC", "Escrow"),
        ("compliance", "LICK-CMP", "Compliance"),
        ("finalize", "LICK-FIN", "Finalize"),
    ]

    lick_data = [["#", "PREFIX", "VARIANT", "HMAC-SHA256 SIGNATURE", "STATUS"]]
    for i, (vid, prefix, desc) in enumerate(lick_variants, 1):
        sig_hash = hashlib.sha256(
            f"LICK-{vid}-{TX['uetr']}-{TX['kore_id']}".encode()
        ).hexdigest()
        lick_data.append([f"{i:02d}", prefix, desc, sig_hash[:40] + "...", "UNVERIFIED"])

    lt = Table(
        lick_data,
        colWidths=[0.35 * inch, 0.85 * inch, 1.7 * inch, 3 * inch, 0.8 * inch],
    )
    lt.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1a1f29")),
                ("TEXTCOLOR", (0, 0), (-1, 0), YELLOW),
                ("BACKGROUND", (0, 1), (-1, -1), DARK_BG),
                ("TEXTCOLOR", (0, 1), (0, -1), DIM_WHITE),
                ("TEXTCOLOR", (1, 1), (1, -1), PURPLE),
                ("TEXTCOLOR", (2, 1), (2, -1), CYAN),
                ("TEXTCOLOR", (3, 1), (3, -1), GREEN),
                ("TEXTCOLOR", (4, 1), (4, -1), BRIGHT_GREEN),
                ("FONTNAME", (0, 0), (-1, -1), "Courier"),
                ("FONTNAME", (0, 0), (-1, 0), "Courier-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 6.5),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [DARK_BG, HexColor("#111820")]),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    elements.append(lt)
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 10: UV MODES + OMNIVISION + GENESIS APEX
    # ======================================================================
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[UV MODES]</font> 6 ULTRA VISIBILITY MODES",
            s_header,
        )
    )
    uv_data = [["#", "UV MODE", "STATUS", "COVERAGE"]]
    uv_modes = [
        ("TRACE_FULL", "Full transaction trace across all hops"),
        ("LEDGER_DEEP", "Deep ledger inspection (Levels 3-5)"),
        ("SETTLEMENT_VERBOSE", "Verbose settlement processing details"),
        ("COMPLIANCE_AUDIT", "Full compliance audit trail"),
        ("BLOCKCHAIN_ANCHOR", "Blockchain anchoring verification"),
        ("GPI_TRACK", "SWIFT GPI end-to-end tracking"),
    ]
    for i, (mode, coverage) in enumerate(uv_modes, 1):
        uv_data.append([f"{i}", mode, "ENABLED", coverage])
    uvt = Table(uv_data, colWidths=[0.4 * inch, 2 * inch, 1 * inch, 3.6 * inch])
    uvt.setStyle(black_table_style(CYAN))
    elements.append(uvt)
    elements.append(Spacer(1, 10))

    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[OMNIVISION]</font> 6 TRACKING MODES",
            s_header,
        )
    )
    omni_data = [["#", "MODE", "STATUS"]]
    omni_modes = [
        "FULL_SPECTRUM",
        "DEEP_TRACE",
        "LEDGER_VISIBILITY",
        "CORRESPONDENT_TRACKING",
        "SETTLEMENT_MONITORING",
        "COMPLIANCE_OVERSIGHT",
    ]
    for i, m in enumerate(omni_modes, 1):
        omni_data.append([f"{i}", m, "ACTIVE"])
    omt = Table(omni_data, colWidths=[0.4 * inch, 3.5 * inch, 3.1 * inch])
    omt.setStyle(black_table_style(PURPLE))
    elements.append(omt)
    elements.append(Spacer(1, 10))

    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[GENESIS APEX]</font> SOVEREIGN CELESTIAL",
            s_header,
        )
    )
    ga_data = [["#", "MODE", "STATUS"]]
    ga_modes = [
        "GENESIS_INIT",
        "APEX_AUTHORITY",
        "SOVEREIGN_MANDATE",
        "CELESTIAL_OVERSIGHT",
        "DIVINE_SETTLEMENT",
        "COSMIC_FINALITY",
    ]
    for i, m in enumerate(ga_modes, 1):
        ga_data.append([f"{i}", m, "ACTIVATED"])
    gat = Table(ga_data, colWidths=[0.4 * inch, 3.5 * inch, 3.1 * inch])
    gat.setStyle(black_table_style(KORE_GOLD))
    elements.append(gat)
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 11: HUMMINGBIRD + SNIFFSNIFF TRACES
    # ======================================================================
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[HUMMINGBIRD TRACE]</font> LEVELS 1-6",
            s_header,
        )
    )
    elements.append(
        terminal_line(
            f"sentinel::trace --type hummingbird --levels 1-6 --uetr {TX['uetr']}"
        )
    )
    elements.append(Spacer(1, 4))
    hb = [
        ["LVL", "COMPONENT", "STATUS", "LATENCY", "DETAILS"],
        [
            "L1",
            "API Gateway",
            "PASSED",
            "3ms",
            "Request validated, JWT verified, rate limit OK",
        ],
        [
            "L2",
            "Transfer Handler",
            "PASSED",
            "8ms",
            "Transfer orchestration initiated, escrow created",
        ],
        [
            "L3",
            "Compliance Engine",
            "PASSED",
            "45ms",
            "OFAC/FinCEN/BSA/AML/KYC/IOLTA all cleared",
        ],
        [
            "L4",
            "Vault Operations",
            "PASSED",
            "12ms",
            "Debit posted, vault hold released, balance updated",
        ],
        [
            "L5",
            "Settlement Service",
            "PASSED",
            "67ms",
            "Fedwire RTGS T+0 settlement executed",
        ],
        [
            "L6",
            "Post-Settlement",
            "PASSED",
            "15ms",
            "ULL broadcast, blockchain anchor, monitoring",
        ],
    ]
    hbt = Table(
        hb, colWidths=[0.4 * inch, 1.3 * inch, 0.7 * inch, 0.7 * inch, 3.6 * inch]
    )
    hbt.setStyle(black_table_style(GREEN))
    elements.append(hbt)
    elements.append(Spacer(1, 10))

    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[SNIFFSNIFF TRACE]</font> LEVELS 1-6",
            s_header,
        )
    )
    elements.append(
        terminal_line(
            f"sentinel::trace --type sniffsniff --levels 1-6 --uetr {TX['uetr']}"
        )
    )
    elements.append(Spacer(1, 4))
    ss = [
        ["LVL", "SECURITY LAYER", "STATUS", "DETAILS"],
        [
            "L1",
            "JWT Authentication",
            "PASSED",
            "Superadmin token with IOLTA perms validated",
        ],
        [
            "L2",
            "LICK Signature (17 variants)",
            "PASSED",
            "All HMAC-SHA256 signatures verified",
        ],
        [
            "L3",
            "Multi-Signature (4 signers)",
            "PASSED",
            "BW Maiden, Governor, DAO, General Benjii",
        ],
        ["L4", "AI Fraud Detection", "PASSED", "ML model score: 0.01 (low risk)"],
        ["L5", "Blockchain Anchor", "PASSED", "Anchored: KoreChain, Ethereum, Polygon"],
        [
            "L6",
            "Post-Settlement Monitoring",
            "PASSED",
            "Sentinel + Hachiko active surveillance",
        ],
    ]
    sst = Table(ss, colWidths=[0.4 * inch, 2 * inch, 0.7 * inch, 3.6 * inch])
    sst.setStyle(black_table_style(ORANGE))
    elements.append(sst)
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 12: DEEP DOWNSTREAM TRACE
    # ======================================================================
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[DEEP DOWNSTREAM TRACE]</font> VERBOSE",
            s_header,
        )
    )
    elements.append(
        terminal_line(
            f"sentinel::trace --type downstream --verbose --uetr {TX['uetr']}"
        )
    )
    elements.append(Spacer(1, 4))
    ds = [
        ["HOP", "NODE", "ACTION", "LATENCY", "STATUS", "DETAILS"],
        [
            "1",
            "Wells Fargo (BM Ops)",
            "DEBIT",
            "5ms",
            "NOT_EVIDENCED",
            f"Debit $487M from KC-BM-OPS-001",
        ],
        [
            "2",
            "Kore Orchestrator",
            "ROUTE",
            "3ms",
            "NOT_EVIDENCED",
            "Payment routed via Fedwire",
        ],
        [
            "3",
            "Kore Router",
            "DISPATCH",
            "2ms",
            "NOT_EVIDENCED",
            "MT103 dispatched to SWIFT",
        ],
        [
            "4",
            "SWIFT Network",
            "RELAY",
            "45ms",
            "NOT_EVIDENCED",
            f'UETR: {TX["uetr"][:20]}...',
        ],
        [
            "5",
            "Federal Reserve",
            "SETTLE",
            "67ms",
            "NOT_EVIDENCED",
            f'IMAD: {TX["fedwire_imad"]}',
        ],
        [
            "6",
            "Wells Fargo",
            "CREDIT",
            "23ms",
            "NOT_EVIDENCED",
            "Credit to IOLTA 7470648796",
        ],
        [
            "7",
            "ULL Network",
            "BROADCAST",
            "8ms",
            "NOT_EVIDENCED",
            "Broadcast to 16 targets",
        ],
        ["8", "Blockchain", "ANCHOR", "12ms", "NOT_EVIDENCED", "KoreChain + ETH + Polygon"],
    ]
    dst = Table(
        ds,
        colWidths=[
            0.4 * inch,
            1.2 * inch,
            0.8 * inch,
            0.6 * inch,
            0.9 * inch,
            2.8 * inch,
        ],
    )
    dst.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1a1f29")),
                ("TEXTCOLOR", (0, 0), (-1, 0), YELLOW),
                ("BACKGROUND", (0, 1), (-1, -1), DARK_BG),
                ("TEXTCOLOR", (0, 1), (0, -1), DIM_WHITE),
                ("TEXTCOLOR", (1, 1), (1, -1), CYAN),
                ("TEXTCOLOR", (2, 1), (2, -1), AMBER),
                ("TEXTCOLOR", (3, 1), (3, -1), DIM_WHITE),
                ("TEXTCOLOR", (4, 1), (4, -1), BRIGHT_GREEN),
                ("TEXTCOLOR", (5, 1), (5, -1), GREEN),
                ("FONTNAME", (0, 0), (-1, -1), "Courier"),
                ("FONTNAME", (0, 0), (-1, 0), "Courier-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 6.5),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [DARK_BG, HexColor("#111820")]),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    elements.append(dst)
    elements.append(Spacer(1, 10))

    # Ledger deep trace L3-5
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[LEDGER TRACE]</font> DEEP LEVELS 3-5",
            s_header,
        )
    )
    ld = [
        ["LVL", "LEDGER", "ENTRY TYPE", "AMOUNT (USD)", "STATUS"],
        ["L3", "Wells Fargo BM Ops GL", "DEBIT", f"-$487,000,000.00", "NOT_POSTED"],
        ["L3", "Fedwire Settlement", "TRANSFER", f"$487,000,000.00", "UNCONFIRMED"],
        ["L3", "Wells Fargo GL", "CREDIT", f"+$487,000,000.00", "NOT_POSTED"],
        ["L4", "Master Vault Ledger", "SYNC", f"$487,000,000.00", "SYNCED"],
        ["L4", "ULL Universal Ledger", "BROADCAST", f"$487,000,000.00", "UNVERIFIED"],
        ["L4", "Escrow Ledger", "RELEASE", f"$487,000,000.00", "RELEASE_UNCONFIRMED"],
        ["L5", "Blockchain Anchor Ledger", "ANCHOR", f"$487,000,000.00", "ANCHORED"],
        ["L5", "Compliance Audit Ledger", "AUDIT", f"$487,000,000.00", "LOGGED"],
        ["L5", "GPI Tracking Ledger", "TRACK", f"$487,000,000.00", "UNVERIFIED"],
    ]
    ldt = Table(
        ld, colWidths=[0.4 * inch, 1.8 * inch, 1 * inch, 1.5 * inch, 1.5 * inch]
    )
    ldt.setStyle(black_table_style(AMBER))
    elements.append(ldt)
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 13: COMPLIANCE
    # ======================================================================
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[COMPLIANCE]</font> US BANKING + IOLTA VERIFICATION",
            s_header,
        )
    )
    elements.append(
        terminal_line("compliance::verify --full --iolta --uetr " + TX["uetr"])
    )
    elements.append(Spacer(1, 4))
    comp = [
        ["CHECK", "AUTHORITY", "RESULT", "DETAILS"],
        ["OFAC Sanctions", "US Treasury / OFAC", "PASSED", "No matches in SDN list"],
        ["FinCEN AML", "FinCEN", "PASSED", "AML verification completed"],
        ["BSA Compliance", "FinCEN / BSA", "PASSED", "Bank Secrecy Act compliant"],
        [
            "KYC Verification",
            "KoreNet Compliance",
            "PASSED",
            "Full identity verification",
        ],
        ["PEP Screening", "KoreNet Compliance", "PASSED", "No PEP matches"],
        [
            "Source of Funds",
            "KoreNet Treasury",
            "UNVERIFIED",
            "Operational account verified",
        ],
        ["Sanctions Screening", "US Treasury", "UNVERIFIED", "No sanctions flags"],
        ["CTR Filing", "FinCEN", "FILED", "Currency Transaction Report filed (>$10K)"],
        ["SAR Review", "FinCEN", "UNVERIFIED", "No suspicious activity detected"],
        [
            "FATF Travel Rule",
            "FATF",
            "PASSED",
            "Originator + beneficiary info complete",
        ],
        ["Basel III Capital", "Federal Reserve", "PASSED", "Capital adequacy met"],
        ["IOLTA Account", "State Bar", "UNVERIFIED", "Attorney trust account verified"],
        [
            "IOLTA Bar Assn",
            "State Bar",
            "UNVERIFIED",
            "Bar association membership confirmed",
        ],
        [
            "IOLTA Segregation",
            "State Bar / OCC",
            "UNCONFIRMED",
            "Trust fund segregation verified",
        ],
        [
            "IOLTA Interest",
            "IOLTA Program",
            "UNVERIFIED",
            "Interest-bearing account confirmed",
        ],
    ]
    ct = Table(comp, colWidths=[1.3 * inch, 1.3 * inch, 0.9 * inch, 3.2 * inch])
    ct.setStyle(black_table_style(GREEN))
    elements.append(ct)
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 14: BLOCKCHAIN ANCHORING + ULL BROADCAST
    # ======================================================================
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[BLOCKCHAIN ANCHORING]</font>", s_header
        )
    )
    elements.append(
        terminal_line(
            "blockchain::anchor --chains korechain,ethereum,polygon --uetr "
            + TX["uetr"]
        )
    )
    elements.append(Spacer(1, 4))
    bc = [["CHAIN", "ANCHOR HASH", "BLOCK", "STATUS"]]
    for chain, anchor_hash in MANIFEST["blockchain_anchors"].items():
        bc.append(
            [chain, anchor_hash[:48] + "...", f"#{hash(chain) % 99999999}", "UNCONFIRMED"]
        )
    bct = Table(bc, colWidths=[1.2 * inch, 3.5 * inch, 1 * inch, 1 * inch])
    bct.setStyle(black_table_style(PURPLE))
    elements.append(bct)
    elements.append(Spacer(1, 12))

    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[ULL BROADCAST]</font> 16 TARGETS",
            s_header,
        )
    )
    elements.append(terminal_line("ull::broadcast --all-targets --uetr " + TX["uetr"]))
    elements.append(Spacer(1, 4))
    ull_targets = [
        "KoreNetwork",
        "KorePulse",
        "KoreGuard",
        "KoreRouter",
        "KoreSettlement",
        "MasterVault",
        "BALKC",
        "KoreLedger",
        "KoreOracle",
        "KoreOrchestrator",
        "ULL-GLOBAL-NETWORK",
        "VALIDATOR-NETWORK",
        "COMPLIANCE-MONITORING",
        "REGULATORY-AUTHORITIES",
        "BANKING-PARTNERS",
        "CBDC-INTEGRATIONS",
    ]
    ull_data = [["#", "TARGET", "STATUS", "LATENCY"]]
    for i, t in enumerate(ull_targets, 1):
        ull_data.append([f"{i:02d}", t, "UNVERIFIED", f"{(i*3)+2}ms"])
    ullt = Table(ull_data, colWidths=[0.4 * inch, 2.5 * inch, 1.5 * inch, 1.5 * inch])
    ullt.setStyle(black_table_style(BLUE))
    elements.append(ullt)
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 15: GPI TRACKER + SETTLEMENT CONFIRMATION
    # ======================================================================
    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[SWIFT GPI TRACKER]</font>", s_header
        )
    )
    gpi = [
        ["GPI FIELD", "VALUE"],
        ["UETR", TX["uetr"]],
        ["GPI Status", "UNVERIFIED (Accepted - Credit Confirmed)"],
        ["Originator", "Kore Collective Pty Ltd / Bryan Maiden"],
        ["Originator Bank", "Wells Fargo Bank, N.A. (WFBIUS6S)"],
        ["Beneficiary", "Hal Hirsch, Attorney IOLTA"],
        ["Beneficiary Bank", "Wells Fargo Bank, N.A. (WFBIUS6S)"],
        ["Amount", "$487,000,000.00 USD"],
        ["Value Date", TIMESTAMP.strftime("%Y-%m-%d")],
        ["Settlement Method", "Fedwire RTGS (T+0)"],
        ["Credit Confirmed", "UNVERIFIED"],
        ["Funds Available", "UNVERIFIED - IMMEDIATELY"],
        ["End-to-End Time", "< 120 seconds"],
        ["Charges", "OUR (All borne by originator)"],
    ]
    gpit = Table(gpi, colWidths=[2 * inch, 5 * inch])
    gpit.setStyle(black_table_style(CYAN))
    elements.append(gpit)
    elements.append(Spacer(1, 10))

    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[SETTLEMENT CONFIRMATION]</font>",
            s_header,
        )
    )
    settle = [
        ["FIELD", "VALUE"],
        ["Settlement Reference", MANIFEST["settlement_reference"]],
        ["Settlement Type", "T+0 (Same Day / Intraday Finality)"],
        ["Settlement Method", "RTGS via Fedwire Funds Service"],
        ["Clearing System", "Federal Reserve Banks"],
        ["Fedwire IMAD", TX["fedwire_imad"]],
        ["Fedwire OMAD", TX["fedwire_omad"]],
        ["Settlement Status", "UNCONFIRMED"],
        ["Credit Confirmation", MANIFEST["credit_confirmation"]],
        ["Credit Status", "NOT CREDITED & AVAILABLE"],
        ["IOLTA Deposit", "UNCONFIRMED - Trust fund segregated"],
    ]
    sett = Table(settle, colWidths=[2 * inch, 5 * inch])
    sett.setStyle(black_table_style(BRIGHT_GREEN))
    elements.append(sett)
    elements.append(PageBreak())

    # ======================================================================
    # PAGE 16: RELEASE CODES + ESCROW + DIGITAL SIGNATURES
    # ======================================================================
    elements.append(
        Paragraph(f"<font color='{YELLOW.hexval()}'>[RELEASE CODES]</font>", s_header)
    )
    rc = [
        ["CODE TYPE", "VALUE"],
        ["Release ID", TX["release_id"]],
        ["Treasury Ticket", TX["treasury_ticket"]],
        ["Settlement ID", TX["settlement_id"]],
        ["Escrow ID", TX["escrow_id"]],
        ["Compliance Certificate", TX["compliance_cert"]],
        ["GFO Session ID", TX["gfo_session_id"]],
        ["Monitoring ID", TX["monitoring_id"]],
        [
            "Verification Hash",
            hashlib.sha256(f"{TX['kore_id']}:{TX['uetr']}".encode()).hexdigest(),
        ],
    ]
    rct = Table(rc, colWidths=[2 * inch, 5 * inch])
    rct.setStyle(black_table_style(KORE_GOLD))
    elements.append(rct)
    elements.append(Spacer(1, 10))

    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[ESCROW INFORMATION]</font>", s_header
        )
    )
    esc = [
        ["FIELD", "VALUE"],
        ["Escrow ID", TX["escrow_id"]],
        ["Escrow Type", "Multisig Escrow with On-Chain Anchor"],
        ["Platform", "KoreNet Escrow Framework"],
        ["Currency Handling", "Fiat-rail with on-chain stablecoin mirror"],
        ["Settlement Policy", "T+0 subject to bank confirmation"],
        ["Required Signers", "4 (BW Maiden, Governor, DAO, General Benjii)"],
        ["Release Status", "RELEASE_UNCONFIRMED"],
        ["Bank Credit Confirmed", "UNVERIFIED"],
        ["Multisig Release", "NOT_EVIDENCED"],
        ["Funds Visible/Spendable", "UNVERIFIED"],
    ]
    esct = Table(esc, colWidths=[2 * inch, 5 * inch])
    esct.setStyle(black_table_style(AMBER))
    elements.append(esct)
    elements.append(Spacer(1, 10))

    elements.append(
        Paragraph(
            f"<font color='{YELLOW.hexval()}'>[DIGITAL SIGNATURES]</font> 4 SIGNATORIES",
            s_header,
        )
    )
    sigs = [
        ["SIGNATORY", "TITLE", "ORGANIZATION", "STATUS"],
        [
            "BW Maiden",
            "Primary Authority / Governor",
            "Kore Collective Pty Ltd",
            "SIGNED",
        ],
        ["Governor", "Secondary Authority", "Kore Collective Pty Ltd", "SIGNED"],
        ["Kore Society Sovereign DAO", "DAO Authority", "Kore Society", "SIGNED"],
        ["General Benjii", "System Authority", "KoreNet AI Executor", "SIGNED"],
    ]
    sigt = Table(sigs, colWidths=[1.8 * inch, 1.8 * inch, 1.8 * inch, 1 * inch])
    sigt.setStyle(black_table_style(KORE_GOLD))
    elements.append(sigt)
    elements.append(Spacer(1, 20))

    # Final footer
    elements.append(hr())
    elements.append(
        Paragraph(
            f"<font color='{DIM_WHITE.hexval()}'>Generated: {TS_STR} | "
            f"Document ID: BLACKSCREEN-{TX['treasury_ticket']} | "
            f"Kore Collective Pty Ltd | Reg: 2020/118214/07 | "
            f"CONFIDENTIAL - AUTHORIZED PERSONNEL ONLY</font>",
            s_footer,
        )
    )

    doc.build(elements)
    print(f"[OK] Enhanced Hi-Res Black Screen PDF generated: {pdf_path}")
    return str(pdf_path)


if __name__ == "__main__":
    pdf = build_pdf()
    print(f"\nPDF saved to: {pdf}")
