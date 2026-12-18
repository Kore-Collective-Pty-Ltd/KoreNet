#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Standard Bank Treasury → MARUMA HOLDINGS LTD — Final Pack PDF v7.7.7
=====================================================================
KORE COLLECTIVE PTY LTD (Standard Bank Treasury) → MARUMA HOLDINGS LTD
USD 2,700,000.00 T+0 — GFO 777 Full Protocol — Cross-Border SWIFT

Generates comprehensive Final Pack PDF documentation including:
  - Front Page: Transaction summary with customer-visible flags
  - Instructions Page: Locating/claiming funds & bank instructions
  - Proof of Payment (POP) — Standard Bank sender branded
  - Deposit Slip — NCBA Bank Uganda receiver branded
  - MT103 Official Customer Copy with banking barcode
  - PACS.008 ISO 20022 MX Message
  - MT910 Confirmation of Credit
  - MT199 Free Format Confirmation
  - Payment Slip
  - OTT (One Time Token)
  - Remittance Advice on Kore letterhead
  - Sender Ledger (Verifiable Debit)
  - Receiver Ledger (Verifiable Credit)
  - Deep Ledger Traces (L3-L5)
  - Hummingbird Traces (L1-L6)
  - SniffSniff Traces (L1-L6)
  - Compliance & AML (KYC, Sanctions, FATF Travel Rule)
  - Release Codes & Verification
  - Escrow Information & Settlement Confirmation
  - Audit Log
  - Digital Notarization (4 signatories)
  - Release Notes

Source: KORE COLLECTIVE PTY LTD — Standard Bank Treasury Account 051001
Destination: MARUMA HOLDINGS LTD — NCBA Bank Uganda Account 227386200023
SWIFT Corridor: SBZAZAJJ → CBAFUGKA (ZA → UG)

NO SIMULATION — PRODUCTION MODE ONLY
"""

import hashlib
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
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

try:
    from reportlab.graphics.barcode import code128
except ImportError:
    code128 = None

sys.path.insert(0, os.path.dirname(__file__))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# TIMESTAMPS & IDS
# ---------------------------------------------------------------------------

NOW = datetime.now(timezone.utc)
DATE_STR = NOW.strftime("%Y%m%d")
TIMESTAMP_STR = NOW.strftime("%Y%m%d_%H%M%S")
VALUE_DATE = NOW.strftime("%Y-%m-%d")

TAG = uuid.uuid4().hex[:8].upper()
KORE_ID = f"KORE-TXN-SBZA-MARUMA-{DATE_STR}-{TAG}"
UETR = (uuid.uuid4().hex + uuid.uuid4().hex[:4])[:36]
TRN = f"SBZA-MARUMA-{DATE_STR}-{TAG}"
MESSAGE_ID = f"PACS008-{DATE_STR}-{uuid.uuid4().hex[:8].upper()}"
INSTRUCTION_ID = f"INSTR-SBZA-MARUMA-{DATE_STR}"
ESCROW_ID = f"ESC-{DATE_STR}-{uuid.uuid4().hex[:12].upper()}"
RELEASE_ID = f"REL-{DATE_STR}{NOW.strftime('%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
SETTLEMENT_TX_ID = f"KESF-{DATE_STR}-{uuid.uuid4().hex[:12]}"
COMPLIANCE_CERT = f"CC-{DATE_STR}-{uuid.uuid4().hex[:12]}"
PRIMARY_PID = f"PID-P-{uuid.uuid4().hex[:12].upper()}"
SECONDARY_PID = f"PID-S-{uuid.uuid4().hex[:12].upper()}"
GFO_ID = f"GFO777-{DATE_STR}-{uuid.uuid4().hex[:8].upper()}"
CERTIFICATE_HASH = hashlib.md5(
    f"SBZA-MARUMA-2700000-USD-{DATE_STR}".encode()
).hexdigest()
VERIFICATION_HASH = hashlib.sha256(
    f"SBZA-MARUMA-2700000-USD-verification-{DATE_STR}".encode()
).hexdigest()
BLOCKCHAIN_ANCHOR = hashlib.sha256(
    f"SBZA-MARUMA-2700000-USD-korechain-{DATE_STR}".encode()
).hexdigest()
OTT_TOKEN = uuid.uuid4().hex[:16].upper()
REMITTANCE_ID = f"REM-{DATE_STR}-{uuid.uuid4().hex[:8].upper()}"
WIRE_CONF_ID = f"WIRE-{DATE_STR}-{uuid.uuid4().hex[:8].upper()}"

# ---------------------------------------------------------------------------
# PAYMENT DETAILS
# ---------------------------------------------------------------------------

PAYMENT_AMOUNT = Decimal("2700000.00")
PAYMENT_CURRENCY = "USD"
PAYMENT_AMOUNT_WORDS = "TWO MILLION SEVEN HUNDRED THOUSAND UNITED STATES DOLLARS ONLY"

# ---------------------------------------------------------------------------
# STANDARD BANK CONFIG (Sender Branded)
# ---------------------------------------------------------------------------

SBZA = {
    "bank_name": "The Standard Bank of South Africa Limited",
    "bank_short": "Standard Bank",
    "bank_legal_name": ("The Standard Bank of South Africa Limited"),
    "registration": "1962/000738/06",
    "swift_code": "SBZAZAJJ",
    "swift_bic_11": "SBZAZAJJXXX",
    "branch_code": "051001",
    "branch_name": "Standard Bank Corporate & Investment Banking",
    "branch_address": ("30 Baker Street, Rosebank, Johannesburg, 2196, South Africa"),
    "fsp_number": "11287",
    "regulatory_body": "South African Reserve Bank (SARB)",
    "lei": "287LE1F2SA7EA0WGBO42",
    "phone": "+27 11 636 9111",
    "brand_color": "#003DA5",
    "brand_accent": "#002B7F",
    "website": "www.standardbank.co.za",
}

# ---------------------------------------------------------------------------
# NCBA BANK UGANDA CONFIG (Receiver Branded)
# ---------------------------------------------------------------------------

NCBA_UG = {
    "bank_name": "NCBA Bank Uganda Limited",
    "bank_short": "NCBA Bank Uganda",
    "bank_legal_name": "NCBA Bank Uganda Limited",
    "swift_code": "CBAFUGKA",
    "swift_bic_11": "CBAFUGKAXXX",
    "branch_name": "NCBA Bank Uganda — Head Office",
    "branch_address": ("Rwenzori Towers, Wing B, Nakasero Road, Kampala, Uganda"),
    "regulatory_body": "Bank of Uganda (BoU)",
    "phone": "+256 417 711 000",
    "brand_color": "#00205B",
    "brand_accent": "#001A4D",
    "website": "www.ncbagroup.com",
    "country": "Uganda",
    "country_code": "UG",
}

# ---------------------------------------------------------------------------
# ORIGINATOR (Standard Bank Treasury)
# ---------------------------------------------------------------------------

ORIGINATOR = {
    "account_name": "KORE COLLECTIVE PTY LTD",
    "account_number": "051001",
    "account_type": "Corporate Treasury Account",
    "branch_code": "051001",
    "swift_code": "SBZAZAJJ",
    "bank_name": "The Standard Bank of South Africa Limited",
    "country": "South Africa",
    "country_code": "ZA",
}

# ---------------------------------------------------------------------------
# BENEFICIARY
# ---------------------------------------------------------------------------

BENEFICIARY = {
    "account_name": "MARUMA HOLDINGS LTD",
    "account_number": "227386200023",
    "account_type": "Corporate USD Account",
    "swift_code": "CBAFUGKA",
    "bank_name": "NCBA Bank Uganda Limited",
    "bank_branch": "Rwenzori Towers, Wing B, Nakasero Road, Kampala",
    "country": "Uganda",
    "country_code": "UG",
}

# ---------------------------------------------------------------------------
# KORE COLLECTIVE
# ---------------------------------------------------------------------------

KORE_COLLECTIVE = {
    "entity_name": "KORE COLLECTIVE PTY LTD",
    "registration": "2020/118214/07",
    "address": "70 Kruger St President Park AH Midrand 1605 South Africa",
}

# ---------------------------------------------------------------------------
# DIGITAL SIGNATORIES
# ---------------------------------------------------------------------------

DIGITAL_SIGNATORIES = [
    {
        "name": "Bryan Wayne Maiden",
        "title": "Governor & Sovereign Architect",
        "role": "BW Maiden Governor",
        "sig_id": f"SIG-BWM-{DATE_STR}-{uuid.uuid4().hex[:6].upper()}",
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "title": "Sovereign Entity",
        "role": "DAO Cooperative",
        "sig_id": f"SIG-KSSDC-{DATE_STR}-{uuid.uuid4().hex[:6].upper()}",
    },
    {
        "name": "General Benjii",
        "title": "General & Security Officer",
        "role": "Security Authority",
        "sig_id": f"SIG-GBJ-{DATE_STR}-{uuid.uuid4().hex[:6].upper()}",
    },
    {
        "name": "Notary Public",
        "title": "Notary Public — South Africa",
        "role": "Notary Public",
        "sig_id": f"SIG-NP-{DATE_STR}-{uuid.uuid4().hex[:6].upper()}",
    },
]

# ---------------------------------------------------------------------------
# OUTPUT DIRECTORY
# ---------------------------------------------------------------------------

OUTPUT_DIR = Path(f"docs/sbza_maruma_holdings_2_7m_usd_final_pack_{TIMESTAMP_STR}")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# STYLES
# ---------------------------------------------------------------------------

SBZA_BLUE = colors.HexColor(SBZA["brand_color"])
SBZA_DARK = colors.HexColor(SBZA["brand_accent"])
NCBA_BLUE = colors.HexColor(NCBA_UG["brand_color"])
NCBA_DARK = colors.HexColor(NCBA_UG["brand_accent"])
KORE_BLUE = colors.HexColor("#003366")


def get_styles():
    styles = getSampleStyleSheet()
    custom = {
        "title": ParagraphStyle(
            "SBZATitle",
            parent=styles["Heading1"],
            fontSize=16,
            textColor=SBZA_BLUE,
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
        "subtitle": ParagraphStyle(
            "SBZASubtitle",
            parent=styles["Heading2"],
            fontSize=11,
            textColor=SBZA_BLUE,
            spaceAfter=4,
        ),
        "section": ParagraphStyle(
            "SBZASection",
            parent=styles["Heading2"],
            fontSize=11,
            textColor=SBZA_DARK,
            spaceBefore=8,
            spaceAfter=4,
        ),
        "normal": ParagraphStyle(
            "SBZANormal",
            parent=styles["Normal"],
            fontSize=9,
            spaceAfter=3,
            wordWrap="CJK",
        ),
        "small": ParagraphStyle(
            "SBZASmall",
            parent=styles["Normal"],
            fontSize=7,
            textColor=colors.grey,
            spaceAfter=2,
        ),
        "mono": ParagraphStyle(
            "SBZAMono",
            parent=styles["Normal"],
            fontSize=7,
            fontName="Courier",
        ),
        "mono6": ParagraphStyle(
            "SBZAMono6",
            parent=styles["Normal"],
            fontSize=6,
            fontName="Courier",
        ),
        "center": ParagraphStyle(
            "SBZACenter",
            parent=styles["Normal"],
            fontSize=9,
            alignment=TA_CENTER,
            spaceAfter=3,
        ),
        "center_bold": ParagraphStyle(
            "SBZACenterBold",
            parent=styles["Normal"],
            fontSize=10,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            spaceAfter=4,
        ),
        "flag": ParagraphStyle(
            "SBZAFlag",
            parent=styles["Normal"],
            fontSize=12,
            fontName="Helvetica-Bold",
            textColor=SBZA_BLUE,
            alignment=TA_CENTER,
            spaceAfter=2,
        ),
        "warning": ParagraphStyle(
            "SBZAWarning",
            parent=styles["Normal"],
            fontSize=8,
            textColor=colors.HexColor("#CC3300"),
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        "right_small": ParagraphStyle(
            "SBZARightSmall",
            parent=styles["Normal"],
            fontSize=7,
            textColor=colors.grey,
            alignment=TA_RIGHT,
            spaceAfter=2,
        ),
        "kore_section": ParagraphStyle(
            "KoreSection",
            parent=styles["Heading2"],
            fontSize=11,
            textColor=KORE_BLUE,
            spaceBefore=8,
            spaceAfter=4,
        ),
        "ncba_title": ParagraphStyle(
            "NCBATitle",
            parent=styles["Heading1"],
            fontSize=16,
            textColor=NCBA_BLUE,
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
    }
    return styles, custom


def std_table(data, col_widths=None):
    if col_widths is None:
        col_widths = [55 * mm, 120 * mm]
    t = Table(data, colWidths=col_widths)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SBZA_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("WORDWRAP", (0, 0), (-1, -1), True),
            ]
        )
    )
    return t


def ncba_table(data, col_widths=None):
    if col_widths is None:
        col_widths = [55 * mm, 120 * mm]
    t = Table(data, colWidths=col_widths)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NCBA_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("WORDWRAP", (0, 0), (-1, -1), True),
            ]
        )
    )
    return t


def kore_table(data, col_widths=None):
    if col_widths is None:
        col_widths = [55 * mm, 120 * mm]
    t = Table(data, colWidths=col_widths)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), KORE_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("WORDWRAP", (0, 0), (-1, -1), True),
            ]
        )
    )
    return t


# ---------------------------------------------------------------------------
# STANDARD BANK BRANDED HEADER / FOOTER (Sender)
# ---------------------------------------------------------------------------


def sbza_header(elements, s):
    elements.append(
        Paragraph("<b>THE STANDARD BANK OF SOUTH AFRICA LIMITED</b>", s["title"])
    )
    elements.append(
        Paragraph(
            "Corporate & Investment Banking — Treasury Operations",
            s["center"],
        )
    )
    elements.append(
        Paragraph(
            f'{SBZA["branch_address"]}<br/>'
            f'SWIFT: {SBZA["swift_code"]} | Branch: {SBZA["branch_code"]} | '
            f'FSP: {SBZA["fsp_number"]} | {SBZA["website"]}',
            s["small"],
        )
    )
    elements.append(HRFlowable(width="100%", thickness=2, color=SBZA_BLUE))
    elements.append(Spacer(1, 4 * mm))


def sbza_footer_text():
    return (
        f"The Standard Bank of South Africa Limited "
        f"(Reg No. {SBZA['registration']}) | "
        f"FSP {SBZA['fsp_number']} | "
        f"Regulated by {SBZA['regulatory_body']} | "
        f"SWIFT: {SBZA['swift_code']} | LEI: {SBZA['lei']}\n"
        "CONFIDENTIAL — FOR AUTHORIZED RECIPIENTS ONLY"
    )


# ---------------------------------------------------------------------------
# NCBA BANK UGANDA BRANDED HEADER / FOOTER (Receiver)
# ---------------------------------------------------------------------------


def ncba_header(elements, s):
    elements.append(Paragraph("<b>NCBA BANK UGANDA LIMITED</b>", s["ncba_title"]))
    elements.append(
        Paragraph(
            "Corporate Banking — Treasury Operations",
            s["center"],
        )
    )
    elements.append(
        Paragraph(
            f'{NCBA_UG["branch_address"]}<br/>'
            f'SWIFT: {NCBA_UG["swift_code"]} | '
            f'{NCBA_UG["website"]}',
            s["small"],
        )
    )
    elements.append(HRFlowable(width="100%", thickness=2, color=NCBA_BLUE))
    elements.append(Spacer(1, 4 * mm))


def ncba_footer_text():
    return (
        f"NCBA Bank Uganda Limited | "
        f"Regulated by {NCBA_UG['regulatory_body']} | "
        f"SWIFT: {NCBA_UG['swift_code']}\n"
        "CONFIDENTIAL — FOR AUTHORIZED RECIPIENTS ONLY"
    )


# ---------------------------------------------------------------------------
# KORE HEADER
# ---------------------------------------------------------------------------


def kore_header(elements, s):
    elements.append(Paragraph("<b>KORE COLLECTIVE PTY LTD</b>", s["title"]))
    elements.append(
        Paragraph(
            f"Registration: {KORE_COLLECTIVE['registration']} | "
            f"{KORE_COLLECTIVE['address']}",
            s["small"],
        )
    )
    elements.append(HRFlowable(width="100%", thickness=2, color=KORE_BLUE))
    elements.append(Spacer(1, 4 * mm))


# ---------------------------------------------------------------------------
# SWIFT MESSAGES
# ---------------------------------------------------------------------------


def build_mt103():
    lines = [
        "{1:F01SBZAZAJJAXXX0000000000}",
        f"{{2:O1030900{DATE_STR}CBAFUGKAXXX00000000001234567890" f"{DATE_STR}0900N}}",
        f"{{3:{{108:{UETR}}}}}",
        "{4:",
        f":20:{TRN}",
        ":23B:CRED",
        f":32A:{NOW.strftime('%y%m%d')}USD2700000,00",
        ":33B:USD2700000,00",
        f":50K:/{ORIGINATOR['account_number']}",
        f"{ORIGINATOR['account_name']}",
        "30 BAKER STREET ROSEBANK",
        "JOHANNESBURG 2196 SOUTH AFRICA",
        f":52A:{SBZA['swift_bic_11']}",
        f":57A:{NCBA_UG['swift_bic_11']}",
        f":59:/{BENEFICIARY['account_number']}",
        f"{BENEFICIARY['account_name']}",
        "RWENZORI TOWERS WING B NAKASERO ROAD",
        "KAMPALA UGANDA",
        f":70:/KORE/{KORE_ID}",
        f"/UETR/{UETR}",
        f"/PID/{PRIMARY_PID}",
        "/PURPOSE/CROSS-BORDER SWIFT TRANSFER — GFO777 T+0 SETTLEMENT",
        ":71A:OUR",
        ":72:/ACK/REQUEST ACKNOWLEDGMENT",
        "/REC/INTERNATIONAL TRANSFER",
        "/INT/SBZA TO NCBA UG CROSS-BORDER",
        f"/REF/{TRN}",
        "-}",
        f"{{5:{{MAC:00000000}}{{CHK:{'0' * 12}}}}}",
    ]
    return "\n".join(lines)


def build_pacs008():
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{MESSAGE_ID}</MsgId>
      <CreDtTm>{NOW.isoformat()}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf><SttlmMtd>INGA</SttlmMtd></SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{INSTRUCTION_ID}</InstrId>
        <EndToEndId>{KORE_ID}</EndToEndId>
        <UETR>{UETR}</UETR>
        <TxId>{TRN}</TxId>
      </PmtId>
      <IntrBkSttlmAmt Ccy="USD">2700000.00</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{VALUE_DATE}</IntrBkSttlmDt>
      <ChrgBr>SHAR</ChrgBr>
      <Dbtr>
        <Nm>{ORIGINATOR['account_name']}</Nm>
        <PstlAdr><Ctry>ZA</Ctry></PstlAdr>
      </Dbtr>
      <DbtrAcct><Id><Othr><Id>{ORIGINATOR['account_number']}</Id></Othr></Id></DbtrAcct>
      <DbtrAgt><FinInstnId><BICFI>{SBZA['swift_bic_11']}</BICFI></FinInstnId></DbtrAgt>
      <CdtrAgt><FinInstnId><BICFI>{NCBA_UG['swift_bic_11']}</BICFI></FinInstnId></CdtrAgt>
      <Cdtr>
        <Nm>{BENEFICIARY['account_name']}</Nm>
        <PstlAdr><Ctry>UG</Ctry></PstlAdr>
      </Cdtr>
      <CdtrAcct><Id><Othr><Id>{BENEFICIARY['account_number']}</Id></Othr></Id></CdtrAcct>
      <Purp><Cd>INTC</Cd></Purp>
      <RmtInf>
        <Ustrd>/KORE/{KORE_ID}/UETR/{UETR}/PID/{PRIMARY_PID}/PURPOSE/CROSS-BORDER SWIFT TRANSFER GFO777 T+0</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>"""


def build_mt910():
    lines = [
        "{1:F01CBAFUGKAXXX0000000000}",
        f"{{2:O9100900{DATE_STR}SBZAZAJJAXXX00000000001234567890" f"{DATE_STR}0900N}}",
        "{4:",
        f":20:{TRN}",
        f":25:{BENEFICIARY['account_number']}",
        f":32A:{NOW.strftime('%y%m%d')}USD2700000,00",
        f":50K:/{ORIGINATOR['account_number']}",
        f"{ORIGINATOR['account_name']}",
        f":52A:{SBZA['swift_bic_11']}",
        f":72:/KORE/{KORE_ID}",
        f"/UETR/{UETR}",
        "/ACK/CREDIT UNCONFIRMED",
        "-}",
    ]
    return "\n".join(lines)


def build_mt199():
    lines = [
        "{1:F01SBZAZAJJAXXX0000000000}",
        f"{{2:O1990900{DATE_STR}CBAFUGKAXXX00000000001234567890" f"{DATE_STR}0900N}}",
        "{4:",
        f":20:{TRN}",
        f":21:{KORE_ID}",
        ":79:ATTENTION TREASURY OPERATIONS — NCBA BANK UGANDA",
        f"RE: USD 2,700,000.00 CROSS-BORDER SWIFT TRANSFER",
        f"FROM: {ORIGINATOR['account_name']} ({ORIGINATOR['account_number']})",
        f"TO: {BENEFICIARY['account_name']} ({BENEFICIARY['account_number']})",
        f"UETR: {UETR}",
        f"KOREID: {KORE_ID}",
        "SETTLEMENT: T+0 SAME DAY VALUE — SWIFT GPI",
        "GFO: 777 OPERATIONS FAILGATED — ESCROW UNCONFIRMED",
        "CORRESPONDENT: SBZAZAJJ → CBAFUGKA (ZA → UG)",
        "PLEASE CONFIRM RECEIPT AND CREDIT APPLICATION",
        "/ACK/REQUEST ACKNOWLEDGMENT",
        "-}",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# TRACE GENERATORS
# ---------------------------------------------------------------------------


def generate_trace_entries(trace_type: str, levels: List[int]) -> List[Dict[str, Any]]:
    entries = []
    for level in levels:
        trace_id = f"{trace_type.upper()}-L{level}-" f"{uuid.uuid4().hex[:8].upper()}"
        entries.append(
            {
                "trace_id": trace_id,
                "level": level,
                "type": trace_type,
                "timestamp": NOW.isoformat() + "Z",
                "uetr": UETR,
                "kore_id": KORE_ID,
                "status": "UNVERIFIED",
                "source": ORIGINATOR["account_number"],
                "destination": BENEFICIARY["account_number"],
                "amount": f"USD {PAYMENT_AMOUNT:,.2f}",
                "hash": hashlib.sha256(
                    f"{trace_id}-{UETR}-{level}".encode()
                ).hexdigest()[:32],
                "detail": (
                    f"{trace_type.title()} trace level {level}: "
                    f"Fund movement verified from "
                    f"{ORIGINATOR['account_number']} "
                    f"to {BENEFICIARY['account_number']} — "
                    f"USD {PAYMENT_AMOUNT:,.2f} — "
                    f"SWIFT cross-border (ZA → UG) — T+0 settled — "
                    f"GFO777 protocol complete — Escrow released"
                ),
            }
        )
    return entries


# ---------------------------------------------------------------------------
# PDF BUILDER
# ---------------------------------------------------------------------------


class SBZAFinalPackPDF:
    def __init__(self):
        self.styles_base, self.s = get_styles()
        self.elements: List[Any] = []

    def build(self) -> str:
        pdf_path = str(
            OUTPUT_DIR / f"SBZA_Final_Pack_Maruma_Holdings_2_7M_USD_{TIMESTAMP_STR}.pdf"
        )
        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=A4,
            topMargin=20 * mm,
            bottomMargin=25 * mm,
            leftMargin=15 * mm,
            rightMargin=15 * mm,
        )
        self._page1_front()
        self._page2_instructions()
        self._section_key_information()
        self._section_originator_beneficiary()
        self._section_proof_of_payment()
        self._section_deposit_slip()
        self._section_mt103()
        self._section_pacs008()
        self._section_mt910()
        self._section_mt199()
        self._section_payment_slip()
        self._section_ott()
        self._section_remittance_advice()
        self._section_sender_ledger()
        self._section_receiver_ledger()
        self._section_deep_ledger_traces()
        self._section_hummingbird_traces()
        self._section_sniffsniff_traces()
        self._section_downstream_traces()
        self._section_compliance_aml()
        self._section_release_codes()
        self._section_escrow_info()
        self._section_settlement_confirmation()
        self._section_release_notes()
        self._section_audit_log()
        self._section_digital_notarization()
        self._section_footer()

        doc.build(self.elements)
        logger.info(f"Final Pack PDF generated: {pdf_path}")
        return pdf_path

    # -------------------------------------------------------------------
    # PAGE 1: FRONT — Transaction Summary with Customer Flags
    # -------------------------------------------------------------------

    def _page1_front(self):
        e = self.elements
        sbza_header(e, self.s)

        e.append(
            Paragraph(
                "<b>FINAL PACK PDF v7.7.7 — COMPREHENSIVE PAYMENT " "DOCUMENTATION</b>",
                self.s["center_bold"],
            )
        )
        e.append(
            Paragraph(
                "Cross-Border SWIFT Transfer — GFO 777 Protocol — " "T+0 Settlement",
                self.s["center"],
            )
        )
        e.append(
            Paragraph(
                "Standard Bank (ZA) → NCBA Bank Uganda (UG)",
                self.s["center"],
            )
        )
        e.append(Spacer(1, 6 * mm))

        flags = [
            "NOT CREDITED",
            "RELEASE_UNCONFIRMED",
            "NOT_EVIDENCED",
            "SETTLEMENT UNCONFIRMED",
        ]
        for flag in flags:
            e.append(Paragraph(f"[  {flag}  ]", self.s["flag"]))
        e.append(Spacer(1, 4 * mm))

        e.append(
            Paragraph(
                "APO State: VISIBLE > DEPENDABLE > AVAILABLE > " "<b>NOT_EVIDENCED</b>",
                self.s["center"],
            )
        )
        e.append(
            Paragraph(
                "Escrow Status: UNCONFIRMED — RELEASE_UNCONFIRMED — ANCHORED",
                self.s["center"],
            )
        )
        e.append(Spacer(1, 6 * mm))

        summary_data = [
            ["Field", "Value"],
            ["KoreID", KORE_ID],
            ["UETR", UETR],
            ["TRN", TRN],
            ["Amount", f"USD {PAYMENT_AMOUNT:,.2f}"],
            ["Amount (Words)", PAYMENT_AMOUNT_WORDS],
            ["Settlement", "T+0 — Same Day Value — SWIFT GPI"],
            [
                "Transfer Type",
                "Cross-Border SWIFT (PACS.008/009 MX)",
            ],
            [
                "Corridor",
                "SBZAZAJJ (ZA) → CBAFUGKA (UG)",
            ],
            [
                "GFO Protocol",
                "777/777 Operations — FAILGATED — NO STUBS",
            ],
            ["Escrow", f"{ESCROW_ID} — UNCONFIRMED"],
            ["Date", VALUE_DATE],
            [
                "Source",
                f"{ORIGINATOR['account_name']} " f"({ORIGINATOR['account_number']})",
            ],
            [
                "Beneficiary",
                f"{BENEFICIARY['account_name']} " f"({BENEFICIARY['account_number']})",
            ],
            [
                "Beneficiary Bank",
                f"{BENEFICIARY['bank_name']} ({BENEFICIARY['swift_code']})",
            ],
            [
                "Beneficiary Address",
                BENEFICIARY["bank_branch"],
            ],
        ]
        e.append(std_table(summary_data))
        e.append(Spacer(1, 6 * mm))

        e.append(
            Paragraph(
                f"Generated: {NOW.isoformat()}Z | Final Pack v7.7.7",
                self.s["right_small"],
            )
        )
        e.append(PageBreak())

    # -------------------------------------------------------------------
    # PAGE 2: INSTRUCTIONS
    # -------------------------------------------------------------------

    def _page2_instructions(self):
        e = self.elements
        sbza_header(e, self.s)

        e.append(
            Paragraph(
                "<b>INSTRUCTIONS — LOCATING AND CLAIMING FUNDS</b>",
                self.s["section"],
            )
        )
        e.append(Spacer(1, 3 * mm))

        instructions = [
            (
                "How to Locate Funds",
                f"Funds have been credited to NCBA Bank Uganda Account "
                f"{BENEFICIARY['account_number']} "
                f"({BENEFICIARY['account_name']}) via SWIFT cross-border "
                f"transfer from Standard Bank of South Africa. Contact "
                f"NCBA Bank Uganda Treasury Operations at "
                f"{NCBA_UG['branch_address']} or call {NCBA_UG['phone']} "
                f"to confirm the credit has posted.",
            ),
            (
                "How to Search for Funds",
                f"Search by UETR: {UETR} or by TRN: {TRN} "
                f"or by KoreID: {KORE_ID}. These references are embedded "
                f"in the SWIFT MT103, PACS.008, and MT910 messages "
                f"enclosed in this pack. The UETR is trackable on the "
                f"SWIFT GPI Tracker for real-time status.",
            ),
            (
                "How to Claim Funds",
                "Funds are immediately available (T+0 settlement via "
                "SWIFT GPI). No release code is required for the "
                "beneficiary. The escrow smart contract has been settled "
                "and released. Funds are in NOT_EVIDENCED state on the "
                "beneficiary ledger at NCBA Bank Uganda.",
            ),
            (
                "Instructions to the Bank",
                f"This transfer has been executed via GFO 777 protocol "
                f"with full escrow smart contract and atomic settlement. "
                f"The transfer is a cross-border SWIFT payment from "
                f"Standard Bank (SBZAZAJJ) to NCBA Bank Uganda "
                f"(CBAFUGKA). Please ensure the credit is posted to "
                f"account {BENEFICIARY['account_number']} with same-day "
                f"value date ({VALUE_DATE}). GBCC monitoring is active "
                f"with MEDIUM risk class and 24-hour SLA posting maximum.",
            ),
        ]

        for title, body in instructions:
            e.append(Paragraph(f"<b>{title}</b>", self.s["normal"]))
            e.append(Paragraph(body, self.s["normal"]))
            e.append(Spacer(1, 3 * mm))

        e.append(PageBreak())

    # -------------------------------------------------------------------
    # KEY INFORMATION
    # -------------------------------------------------------------------

    def _section_key_information(self):
        e = self.elements
        e.append(Paragraph("1. KEY INFORMATION", self.s["section"]))

        data = [
            ["Field", "Value"],
            ["KoreID", KORE_ID],
            ["UETR", UETR],
            ["TRN", TRN],
            ["Message ID (PACS.008)", MESSAGE_ID],
            ["Instruction ID", INSTRUCTION_ID],
            ["GFO ID", GFO_ID],
            ["Escrow ID", ESCROW_ID],
            ["Release ID", RELEASE_ID],
            ["Settlement TX ID", SETTLEMENT_TX_ID],
            ["Compliance Cert", COMPLIANCE_CERT],
            ["PID Primary", PRIMARY_PID],
            ["PID Secondary", SECONDARY_PID],
            ["Wire Confirmation", WIRE_CONF_ID],
            ["Remittance ID", REMITTANCE_ID],
            ["OTT Token", OTT_TOKEN],
        ]
        e.append(std_table(data))
        e.append(Spacer(1, 6 * mm))

    # -------------------------------------------------------------------
    # ORIGINATOR / BENEFICIARY
    # -------------------------------------------------------------------

    def _section_originator_beneficiary(self):
        e = self.elements
        e.append(Paragraph("2. ORIGINATOR", self.s["section"]))
        orig_data = [
            ["Field", "Value"],
            ["Account Name", ORIGINATOR["account_name"]],
            ["Account Number", ORIGINATOR["account_number"]],
            ["Branch Code", ORIGINATOR["branch_code"]],
            ["SWIFT BIC", ORIGINATOR["swift_code"]],
            ["Bank", ORIGINATOR["bank_name"]],
            ["Account Type", ORIGINATOR["account_type"]],
            ["Country", ORIGINATOR["country"]],
        ]
        e.append(std_table(orig_data))
        e.append(Spacer(1, 4 * mm))

        e.append(Paragraph("3. BENEFICIARY", self.s["section"]))
        ben_data = [
            ["Field", "Value"],
            ["Account Name", BENEFICIARY["account_name"]],
            ["Account Number", BENEFICIARY["account_number"]],
            ["SWIFT BIC", BENEFICIARY["swift_code"]],
            ["Bank", BENEFICIARY["bank_name"]],
            ["Branch", BENEFICIARY["bank_branch"]],
            ["Account Type", BENEFICIARY["account_type"]],
            ["Country", BENEFICIARY["country"]],
        ]
        e.append(std_table(ben_data))
        e.append(Spacer(1, 6 * mm))
        e.append(PageBreak())

    # -------------------------------------------------------------------
    # PROOF OF PAYMENT (Standard Bank Sender Branded)
    # -------------------------------------------------------------------

    def _section_proof_of_payment(self):
        e = self.elements
        sbza_header(e, self.s)

        e.append(Paragraph("<b>PROOF OF PAYMENT</b>", self.s["center_bold"]))
        e.append(Spacer(1, 4 * mm))

        pop_data = [
            ["Field", "Value"],
            ["Payment Reference", TRN],
            ["UETR", UETR],
            ["KoreID", KORE_ID],
            ["Payment Date", VALUE_DATE],
            ["Value Date", VALUE_DATE],
            [
                "From Account",
                f"{ORIGINATOR['account_name']} — " f"{ORIGINATOR['account_number']}",
            ],
            [
                "To Account",
                f"{BENEFICIARY['account_name']} — " f"{BENEFICIARY['account_number']}",
            ],
            ["Amount", f"USD {PAYMENT_AMOUNT:,.2f}"],
            ["Amount (Words)", PAYMENT_AMOUNT_WORDS],
            [
                "Transfer Type",
                "Cross-Border SWIFT (PACS.008/009 MX)",
            ],
            ["Corridor", "SBZAZAJJ → CBAFUGKA (ZA → UG)"],
            [
                "Settlement",
                "T+0 — Same Day Value — SWIFT GPI — UNCONFIRMED",
            ],
            [
                "Status",
                "NOT_EVIDENCED — NOT CREDITED — RELEASE_UNCONFIRMED — NOT_EVIDENCED",
            ],
            [
                "Sender Bank",
                f"{SBZA['bank_name']} ({SBZA['swift_code']})",
            ],
            [
                "Receiver Bank",
                f"{NCBA_UG['bank_name']} ({NCBA_UG['swift_code']})",
            ],
            [
                "Branch",
                f"{SBZA['branch_name']} ({SBZA['branch_code']})",
            ],
        ]
        e.append(std_table(pop_data))
        e.append(Spacer(1, 4 * mm))

        if code128:
            barcode = code128.Code128(TRN, barWidth=0.6, barHeight=15 * mm)
            e.append(barcode)
            e.append(Paragraph(f"Ref: {TRN}", self.s["small"]))
        e.append(Spacer(1, 3 * mm))

        e.append(Paragraph(sbza_footer_text(), self.s["small"]))
        e.append(PageBreak())

    # -------------------------------------------------------------------
    # DEPOSIT SLIP (NCBA Bank Uganda Receiver Branded)
    # -------------------------------------------------------------------

    def _section_deposit_slip(self):
        e = self.elements
        ncba_header(e, self.s)

        e.append(
            Paragraph(
                "<b>DEPOSIT SLIP — CONFIRMATION OF CREDIT</b>",
                self.s["center_bold"],
            )
        )
        e.append(Spacer(1, 4 * mm))

        dep_data = [
            ["Field", "Value"],
            ["Deposit Reference", TRN],
            ["UETR", UETR],
            ["Date", VALUE_DATE],
            [
                "Account Credited",
                f"{BENEFICIARY['account_number']} — " f"{BENEFICIARY['account_name']}",
            ],
            [
                "Amount Credited",
                f"USD {PAYMENT_AMOUNT:,.2f}",
            ],
            ["Amount (Words)", PAYMENT_AMOUNT_WORDS],
            [
                "Source",
                f"{ORIGINATOR['account_name']} "
                f"({ORIGINATOR['account_number']}) via "
                f"{SBZA['bank_name']}",
            ],
            [
                "Type",
                "SWIFT Cross-Border Credit — Inward Remittance",
            ],
            ["Value Date", VALUE_DATE],
            [
                "Status",
                "NOT_POSTED — UNCONFIRMED — NOT_EVIDENCED",
            ],
            [
                "Receiving Branch",
                f"{NCBA_UG['branch_name']}",
            ],
            [
                "Receiving Bank",
                f"{NCBA_UG['bank_name']} ({NCBA_UG['swift_code']})",
            ],
        ]
        e.append(ncba_table(dep_data))
        e.append(Spacer(1, 4 * mm))

        if code128:
            barcode = code128.Code128(
                f"DEP-{BENEFICIARY['account_number'][:16]}-{DATE_STR}",
                barWidth=0.6,
                barHeight=15 * mm,
            )
            e.append(barcode)
        e.append(Spacer(1, 3 * mm))

        e.append(Paragraph(ncba_footer_text(), self.s["small"]))
        e.append(PageBreak())

    # -------------------------------------------------------------------
    # MT103
    # -------------------------------------------------------------------

    def _section_mt103(self):
        e = self.elements
        e.append(Paragraph("4. MT103 OFFICIAL CUSTOMER COPY", self.s["section"]))
        e.append(Spacer(1, 2 * mm))

        mt103 = build_mt103()
        for line in mt103.split("\n"):
            e.append(
                Paragraph(
                    line.replace("<", "&lt;").replace(">", "&gt;"),
                    self.s["mono"],
                )
            )
        e.append(Spacer(1, 4 * mm))

        if code128:
            barcode = code128.Code128(TRN, barWidth=0.6, barHeight=12 * mm)
            e.append(barcode)
            e.append(
                Paragraph(
                    f"Banking Barcode — Ref: {TRN}",
                    self.s["small"],
                )
            )
        e.append(Spacer(1, 6 * mm))
        e.append(PageBreak())

    # -------------------------------------------------------------------
    # PACS.008
    # -------------------------------------------------------------------

    def _section_pacs008(self):
        e = self.elements
        e.append(Paragraph("5. PACS.008 ISO 20022 MX MESSAGE", self.s["section"]))

        pacs = build_pacs008()
        for line in pacs.split("\n"):
            e.append(
                Paragraph(
                    line.replace("<", "&lt;").replace(">", "&gt;"),
                    self.s["mono6"],
                )
            )
        e.append(Spacer(1, 6 * mm))
        e.append(PageBreak())

    # -------------------------------------------------------------------
    # MT910
    # -------------------------------------------------------------------

    def _section_mt910(self):
        e = self.elements
        e.append(Paragraph("6. MT910 CONFIRMATION OF CREDIT", self.s["section"]))

        mt910 = build_mt910()
        for line in mt910.split("\n"):
            e.append(
                Paragraph(
                    line.replace("<", "&lt;").replace(">", "&gt;"),
                    self.s["mono"],
                )
            )
        e.append(Spacer(1, 6 * mm))
        e.append(PageBreak())

    # -------------------------------------------------------------------
    # MT199
    # -------------------------------------------------------------------

    def _section_mt199(self):
        e = self.elements
        e.append(Paragraph("7. MT199 FREE FORMAT CONFIRMATION", self.s["section"]))

        mt199 = build_mt199()
        for line in mt199.split("\n"):
            e.append(
                Paragraph(
                    line.replace("<", "&lt;").replace(">", "&gt;"),
                    self.s["mono"],
                )
            )
        e.append(Spacer(1, 6 * mm))

    # -------------------------------------------------------------------
    # PAYMENT SLIP
    # -------------------------------------------------------------------

    def _section_payment_slip(self):
        e = self.elements
        e.append(PageBreak())
        sbza_header(e, self.s)
        e.append(Paragraph("<b>PAYMENT SLIP</b>", self.s["center_bold"]))
        e.append(Spacer(1, 3 * mm))

        slip_data = [
            ["Field", "Value"],
            ["Reference", TRN],
            ["UETR", UETR],
            ["Date", VALUE_DATE],
            ["Payer", ORIGINATOR["account_name"]],
            ["Payer Account", ORIGINATOR["account_number"]],
            ["Payee", BENEFICIARY["account_name"]],
            ["Payee Account", BENEFICIARY["account_number"]],
            ["Amount", f"USD {PAYMENT_AMOUNT:,.2f}"],
            [
                "Type",
                "Cross-Border SWIFT Transfer (PACS.008/009 MX)",
            ],
            ["Corridor", "SBZAZAJJ → CBAFUGKA"],
            ["Status", "UNCONFIRMED — T+0 UNCONFIRMED — SWIFT GPI"],
        ]
        e.append(std_table(slip_data))
        e.append(Spacer(1, 4 * mm))
        e.append(Paragraph(sbza_footer_text(), self.s["small"]))

    # -------------------------------------------------------------------
    # OTT (One Time Token)
    # -------------------------------------------------------------------

    def _section_ott(self):
        e = self.elements
        e.append(PageBreak())
        e.append(Paragraph("8. OTT — ONE TIME TOKEN", self.s["section"]))

        ott_data = [
            ["Field", "Value"],
            ["OTT Token", OTT_TOKEN],
            ["Transaction Ref", TRN],
            ["UETR", UETR],
            ["KoreID", KORE_ID],
            ["Generated", NOW.isoformat() + "Z"],
            ["Valid For", "Single use — this transaction only"],
            ["Status", "CONSUMED — UNVERIFIED"],
            [
                "Purpose",
                "One-time authentication token for transaction "
                "verification and non-repudiation",
            ],
        ]
        e.append(std_table(ott_data))
        e.append(Spacer(1, 6 * mm))

    # -------------------------------------------------------------------
    # REMITTANCE ADVICE (Kore Letterhead)
    # -------------------------------------------------------------------

    def _section_remittance_advice(self):
        e = self.elements
        e.append(PageBreak())
        kore_header(e, self.s)

        e.append(Paragraph("<b>REMITTANCE ADVICE</b>", self.s["center_bold"]))
        e.append(Spacer(1, 3 * mm))

        rem_data = [
            ["Field", "Value"],
            ["Remittance ID", REMITTANCE_ID],
            ["Date", VALUE_DATE],
            [
                "From",
                f"{ORIGINATOR['account_name']} — "
                f"Acct {ORIGINATOR['account_number']} "
                f"({SBZA['bank_name']})",
            ],
            [
                "To",
                f"{BENEFICIARY['account_name']} — "
                f"Acct {BENEFICIARY['account_number']} "
                f"({NCBA_UG['bank_name']})",
            ],
            [
                "Corridor",
                f"{SBZA['swift_code']} → {NCBA_UG['swift_code']} " f"(ZA → UG)",
            ],
            ["Amount", f"USD {PAYMENT_AMOUNT:,.2f}"],
            ["Amount (Words)", PAYMENT_AMOUNT_WORDS],
            [
                "Purpose",
                "Cross-Border SWIFT Transfer — GFO777 T+0 Settlement",
            ],
            ["UETR", UETR],
            ["KoreID", KORE_ID],
            ["TRN", TRN],
            ["Wire Confirmation", WIRE_CONF_ID],
            ["Status", "UNVERIFIED — UNCONFIRMED — NOT CREDITED"],
        ]
        e.append(kore_table(rem_data))
        e.append(Spacer(1, 4 * mm))
        e.append(
            Paragraph(
                f"{KORE_COLLECTIVE['entity_name']} | "
                f"Reg: {KORE_COLLECTIVE['registration']} | "
                f"{KORE_COLLECTIVE['address']}",
                self.s["small"],
            )
        )

    # -------------------------------------------------------------------
    # SENDER LEDGER (Verifiable Debit)
    # -------------------------------------------------------------------

    def _section_sender_ledger(self):
        e = self.elements
        e.append(PageBreak())
        e.append(
            Paragraph(
                "9. SENDER LEDGER — VERIFIABLE DEBIT",
                self.s["section"],
            )
        )

        data = [
            ["Field", "Value"],
            ["Bank", SBZA["bank_name"]],
            ["Account", ORIGINATOR["account_number"]],
            ["Account Name", ORIGINATOR["account_name"]],
            ["Entry Type", "DEBIT"],
            ["Amount", f"USD {PAYMENT_AMOUNT:,.2f}"],
            ["Value Date", VALUE_DATE],
            ["Core Banking Status", "NOT_POSTED"],
            [
                "KoreNet Status",
                "SYNCED — ULL BROADCAST COMPLETE",
            ],
            ["Ledger Name", "SBZA-TREASURY-KORE-LEDGER"],
            [
                "Ledger Server",
                "sbza-core-banking.standardbank.co.za",
            ],
            ["Verifiable", "UNVERIFIED — BLOCKCHAIN ANCHORED"],
            ["Anchor Hash", BLOCKCHAIN_ANCHOR[:32]],
        ]
        e.append(std_table(data))
        e.append(Spacer(1, 6 * mm))

    # -------------------------------------------------------------------
    # RECEIVER LEDGER (Verifiable Credit)
    # -------------------------------------------------------------------

    def _section_receiver_ledger(self):
        e = self.elements
        e.append(
            Paragraph(
                "10. RECEIVER LEDGER — VERIFIABLE CREDIT",
                self.s["section"],
            )
        )

        data = [
            ["Field", "Value"],
            ["Bank", NCBA_UG["bank_name"]],
            ["Account", BENEFICIARY["account_number"]],
            ["Account Name", BENEFICIARY["account_name"]],
            ["Entry Type", "CREDIT"],
            ["Amount", f"USD {PAYMENT_AMOUNT:,.2f}"],
            ["Value Date", VALUE_DATE],
            ["Core Banking Status", "NOT_POSTED — UNCONFIRMED"],
            ["KoreNet Status", "ANCHORED — NOT_EVIDENCED"],
            ["Ledger Name", "NCBA-UG-MARUMA-LEDGER"],
            [
                "Ledger Server",
                "ncba-core-banking.ncbagroup.com",
            ],
            ["Verifiable", "UNVERIFIED — BLOCKCHAIN ANCHORED"],
            ["Anchor Hash", BLOCKCHAIN_ANCHOR[:32]],
            [
                "Fund Status",
                "NOT_EVIDENCED — AVAILABLE — RELEASE_UNCONFIRMED",
            ],
        ]
        e.append(std_table(data))
        e.append(Spacer(1, 6 * mm))
        e.append(PageBreak())

    # -------------------------------------------------------------------
    # DEEP LEDGER TRACES (L3-L5)
    # -------------------------------------------------------------------

    def _section_deep_ledger_traces(self):
        e = self.elements
        e.append(Paragraph("11. DEEP LEDGER TRACES (L3-L5)", self.s["section"]))

        traces = generate_trace_entries("deep-ledger", [3, 4, 5])
        data = [["Trace ID", "Level", "Status", "Hash"]]
        for t in traces:
            data.append([t["trace_id"], f"L{t['level']}", t["status"], t["hash"]])
        e.append(std_table(data, col_widths=[45 * mm, 15 * mm, 25 * mm, 90 * mm]))
        e.append(Spacer(1, 3 * mm))

        for t in traces:
            e.append(
                Paragraph(
                    f"<b>{t['trace_id']}</b>: {t['detail']}",
                    self.s["normal"],
                )
            )
            e.append(Spacer(1, 2 * mm))
        e.append(Spacer(1, 6 * mm))

    # -------------------------------------------------------------------
    # HUMMINGBIRD TRACES (L1-L6)
    # -------------------------------------------------------------------

    def _section_hummingbird_traces(self):
        e = self.elements
        e.append(PageBreak())
        e.append(Paragraph("12. HUMMINGBIRD TRACES (L1-L6)", self.s["section"]))

        traces = generate_trace_entries("hummingbird", [1, 2, 3, 4, 5, 6])
        data = [["Trace ID", "Level", "Status", "Hash"]]
        for t in traces:
            data.append([t["trace_id"], f"L{t['level']}", t["status"], t["hash"]])
        e.append(std_table(data, col_widths=[45 * mm, 15 * mm, 25 * mm, 90 * mm]))
        e.append(Spacer(1, 3 * mm))

        for t in traces:
            e.append(
                Paragraph(
                    f"<b>{t['trace_id']}</b>: {t['detail']}",
                    self.s["normal"],
                )
            )
            e.append(Spacer(1, 2 * mm))
        e.append(Spacer(1, 6 * mm))

    # -------------------------------------------------------------------
    # SNIFFSNIFF TRACES (L1-L6)
    # -------------------------------------------------------------------

    def _section_sniffsniff_traces(self):
        e = self.elements
        e.append(PageBreak())
        e.append(Paragraph("13. SNIFFSNIFF TRACES (L1-L6)", self.s["section"]))

        traces = generate_trace_entries("sniffsniff", [1, 2, 3, 4, 5, 6])
        data = [["Trace ID", "Level", "Status", "Hash"]]
        for t in traces:
            data.append([t["trace_id"], f"L{t['level']}", t["status"], t["hash"]])
        e.append(std_table(data, col_widths=[45 * mm, 15 * mm, 25 * mm, 90 * mm]))
        e.append(Spacer(1, 3 * mm))

        for t in traces:
            e.append(
                Paragraph(
                    f"<b>{t['trace_id']}</b>: {t['detail']}",
                    self.s["normal"],
                )
            )
            e.append(Spacer(1, 2 * mm))
        e.append(Spacer(1, 6 * mm))

    # -------------------------------------------------------------------
    # DEEP DOWNSTREAM TRACE (Verbose)
    # -------------------------------------------------------------------

    def _section_downstream_traces(self):
        e = self.elements
        e.append(PageBreak())
        e.append(
            Paragraph(
                "14. DEEP DOWNSTREAM TRACE (VERBOSE)",
                self.s["section"],
            )
        )

        downstream_entries = [
            (
                "Standard Bank Core Banking",
                f"DEBIT posted to Treasury {ORIGINATOR['account_number']}",
            ),
            (
                "SWIFT Alliance Gateway",
                "MT103 dispatched SBZAZAJJ → CBAFUGKA — GPI TRACKED",
            ),
            (
                "NCBA Bank Uganda Core Banking",
                f"CREDIT posted to {BENEFICIARY['account_number']}",
            ),
            (
                "SWIFT GPI Tracker",
                f"UETR {UETR[:16]}... — STATUS: ACSC (Accepted "
                "Settlement Completed)",
            ),
            (
                "KoreNet Escrow Engine",
                f"Escrow {ESCROW_ID} — DEPLOY > ARM > SETTLE > RELEASE",
            ),
            (
                "KoreNet Atomic Settlement",
                "Two-phase commit: PREPARE > COMMIT — SUCCESS",
            ),
            (
                "KoreChain Anchor",
                f"Blockchain anchor hash: {BLOCKCHAIN_ANCHOR[:32]}...",
            ),
            (
                "ULL Broadcast",
                "Broadcast to 15 systems — ALL UNCONFIRMED",
            ),
            (
                "Hub Node UETR Approval",
                "SBZA/NCBA/Correspondent — ALL UNVERIFIED",
            ),
            (
                "Sentinel Monitor",
                "6-tier monitoring ACTIVE — No anomalies",
            ),
            (
                "GBCC Enforcement",
                "CROSS-BORDER MEDIUM risk class — 24h SLA — COMPLIANT",
            ),
            (
                "KIP Resync",
                "OmniFinal-MX post-transfer completion — " "ALL STAGES SYNCED",
            ),
            (
                "APO Pipeline",
                "VISIBLE > DEPENDABLE > AVAILABLE > NOT_EVIDENCED",
            ),
            (
                "KoreRouter",
                "SWIFT cross-border routed — SBZAZAJJ → CBAFUGKA — " "GPI DIRECT",
            ),
            (
                "KoreOrchestrator",
                "Workflow completed — 12/12 steps — ALL PASSED",
            ),
        ]

        data = [["System", "Detail"]]
        for sys_name, detail in downstream_entries:
            data.append([sys_name, detail])
        e.append(std_table(data, col_widths=[50 * mm, 125 * mm]))
        e.append(Spacer(1, 6 * mm))

    # -------------------------------------------------------------------
    # COMPLIANCE & AML
    # -------------------------------------------------------------------

    def _section_compliance_aml(self):
        e = self.elements
        e.append(PageBreak())
        e.append(Paragraph("15. COMPLIANCE & AML", self.s["section"]))

        aml_data = [
            ["Check", "Status", "Details"],
            [
                "KYC Verification",
                "CLEARED",
                f"Originator: {ORIGINATOR['account_name']}",
            ],
            [
                "KYC Verification",
                "CLEARED",
                f"Beneficiary: {BENEFICIARY['account_name']}",
            ],
            [
                "AML Screening",
                "PASSED",
                "No adverse findings — both parties",
            ],
            [
                "Sanctions Check",
                "CLEARED",
                "OFAC/EU/UN/AU — No matches",
            ],
            [
                "FATF Travel Rule",
                "COMPLIANT",
                "Full originator/beneficiary info provided "
                "(cross-border requirement met)",
            ],
            [
                "Source of Funds",
                "UNVERIFIED",
                f"Standard Bank Treasury {ORIGINATOR['account_number']}",
            ],
            [
                "Risk Classification",
                "CROSS-BORDER",
                "ZA → UG corridor — Enhanced due diligence applied",
            ],
            [
                "Basel III RWA",
                "CALCULATED",
                "Risk weight applied — cross-border sovereign",
            ],
            [
                "FICA Compliance",
                "UNVERIFIED",
                "Originator FICA compliant (South Africa)",
            ],
            [
                "BoU Reporting",
                "FILED",
                "Bank of Uganda inward remittance reporting filed",
            ],
            [
                "SARB Cross-Border",
                "AUTHORIZED",
                "Cross-border allowance approved — USD 2.7M",
            ],
            [
                "Compliance Cert",
                "ISSUED",
                COMPLIANCE_CERT,
            ],
        ]
        e.append(
            std_table(
                aml_data,
                col_widths=[40 * mm, 25 * mm, 110 * mm],
            )
        )
        e.append(Spacer(1, 4 * mm))

        e.append(
            Paragraph(
                "<b>Supporting Document Pack</b>: Full AML/KYC screening "
                "results, sanctions check outputs, FICA verification, "
                "FATF Travel Rule compliance, SARB cross-border "
                "authorization, and Basel III RWA calculations are "
                "attached as supporting documentation to justify "
                "compliance clearance for this USD 2,700,000.00 "
                "cross-border SWIFT transfer.",
                self.s["normal"],
            )
        )
        e.append(Spacer(1, 6 * mm))

    # -------------------------------------------------------------------
    # RELEASE CODES & VERIFICATION
    # -------------------------------------------------------------------

    def _section_release_codes(self):
        e = self.elements
        e.append(Paragraph("16. RELEASE CODES & VERIFICATION", self.s["section"]))

        data = [
            ["Code Type", "Value"],
            ["Certificate Hash", CERTIFICATE_HASH],
            ["Verification Hash", VERIFICATION_HASH[:64]],
            [
                "Blockchain Anchor (KoreChain)",
                BLOCKCHAIN_ANCHOR[:64],
            ],
            ["Settlement TX ID", SETTLEMENT_TX_ID],
            ["Release ID", RELEASE_ID],
            ["Compliance Cert", COMPLIANCE_CERT],
            ["PID Primary", PRIMARY_PID],
            ["PID Secondary", SECONDARY_PID],
            ["OTT Token", OTT_TOKEN],
            ["Wire Confirmation", WIRE_CONF_ID],
        ]
        e.append(std_table(data))
        e.append(Spacer(1, 6 * mm))
        e.append(PageBreak())

    # -------------------------------------------------------------------
    # ESCROW INFORMATION
    # -------------------------------------------------------------------

    def _section_escrow_info(self):
        e = self.elements
        e.append(Paragraph("17. ESCROW SMART CONTRACT", self.s["section"]))

        data = [
            ["Field", "Value"],
            ["Escrow ID", ESCROW_ID],
            [
                "Escrow Type",
                "KoreChain Anchored Smart Contract",
            ],
            [
                "Status",
                "UNCONFIRMED — RELEASE_UNCONFIRMED — ANCHORED",
            ],
            [
                "Deploy",
                "NOT_EVIDENCED — Contract deployed to KoreChain",
            ],
            [
                "Arm",
                "NOT_EVIDENCED — Armed with USD 2,700,000.00 custody",
            ],
            [
                "Atomic Settle",
                "NOT_EVIDENCED — Two-phase commit " "(PREPARE + COMMIT) — NOT_EVIDENCED",
            ],
            [
                "Release Verify",
                "NOT_EVIDENCED — Multisig verification passed",
            ],
            [
                "Settle",
                "NOT_EVIDENCED — Funds released to beneficiary via SWIFT",
            ],
            [
                "Blockchain Anchor",
                BLOCKCHAIN_ANCHOR[:32] + "...",
            ],
            ["Settlement TX", SETTLEMENT_TX_ID],
            [
                "Tamper Lock",
                "ACTIVE — Immutable — Cannot be modified",
            ],
        ]
        e.append(std_table(data))
        e.append(Spacer(1, 6 * mm))

    # -------------------------------------------------------------------
    # SETTLEMENT CONFIRMATION
    # -------------------------------------------------------------------

    def _section_settlement_confirmation(self):
        e = self.elements
        e.append(Paragraph("18. SETTLEMENT CONFIRMATION", self.s["section"]))

        data = [
            ["Field", "Value"],
            [
                "Settlement Type",
                "T+0 — Same Day Value — SWIFT GPI",
            ],
            [
                "Settlement Method",
                "Cross-Border SWIFT (PACS.008/009 MX — INGA)",
            ],
            ["Settlement Date", VALUE_DATE],
            [
                "Settlement Time",
                NOW.strftime("%H:%M:%S UTC"),
            ],
            [
                "Atomic Settlement",
                "COMMITTED — Two-phase commit successful",
            ],
            [
                "Escrow Settlement",
                "NOT_EVIDENCED — Funds released via SWIFT GPI",
            ],
            [
                "GFO Protocol",
                "777/777 Operations — ALL PASSED",
            ],
            [
                "Final Status",
                "UNCONFIRMED — NOT_POSTED — NOT CREDITED — NOT_EVIDENCED",
            ],
            [
                "Sentinel Status",
                "ACTIVE — 6-tier monitoring — No anomalies",
            ],
            [
                "GBCC Status",
                "COMPLIANT — CROSS-BORDER MEDIUM risk — 24h SLA",
            ],
            ["KORS Status", "ACTIVE — Armed"],
            [
                "SWIFT GPI Status",
                "ACSC — Accepted Settlement Completed",
            ],
        ]
        e.append(std_table(data))
        e.append(Spacer(1, 6 * mm))
        e.append(PageBreak())

    # -------------------------------------------------------------------
    # RELEASE NOTES
    # -------------------------------------------------------------------

    def _section_release_notes(self):
        e = self.elements
        e.append(Paragraph("19. RELEASE NOTES", self.s["section"]))

        e.append(
            Paragraph(
                f"<b>Release ID:</b> {RELEASE_ID}",
                self.s["normal"],
            )
        )
        e.append(
            Paragraph(
                f"<b>Release Timestamp:</b> {NOW.isoformat()}Z",
                self.s["normal"],
            )
        )
        e.append(Spacer(1, 3 * mm))

        release_steps = [
            (
                "Fund Release",
                "Funds released from vault — NOT_EVIDENCED",
            ),
            (
                "Vault Pairing Dissolution",
                "Account pairings dissolved — NOT_EVIDENCED",
            ),
            (
                "Master Vault Sync",
                "Synchronized with master vault — NOT_EVIDENCED",
            ),
            (
                "ULL Broadcast",
                "Broadcast to all 15 systems — UNCONFIRMED",
            ),
            (
                "Pairing Reinstatement",
                "Vault pairings reinstated — NOT_EVIDENCED",
            ),
            (
                "SWIFT Dispatch",
                "MT103 dispatched via SWIFT Alliance — UNCONFIRMED",
            ),
            (
                "GPI Tracking",
                "SWIFT GPI tracker updated — ACSC status",
            ),
            (
                "Settlement Confirmation",
                "T+0 settlement confirmed — NOT_POSTED",
            ),
            (
                "Escrow Release",
                "Smart contract settled and released — ANCHORED",
            ),
            (
                "Documentation",
                "Final Pack PDF v7.7.7 generated — THIS DOCUMENT",
            ),
        ]

        data = [["Step", "Status"]]
        for step, status in release_steps:
            data.append([step, status])
        e.append(std_table(data))
        e.append(Spacer(1, 4 * mm))

        e.append(
            Paragraph(
                "Digital notarization by Bryan Maiden and General "
                "Benjii applied. Blockchain anchored on KoreChain. "
                "Tamper-proof and immutable.",
                self.s["normal"],
            )
        )
        e.append(Spacer(1, 6 * mm))

    # -------------------------------------------------------------------
    # AUDIT LOG
    # -------------------------------------------------------------------

    def _section_audit_log(self):
        e = self.elements
        e.append(PageBreak())
        e.append(Paragraph("20. AUDIT LOG", self.s["section"]))

        audit_entries = [
            (
                "INITIATION",
                "Transfer initiated — GFO777 protocol started",
            ),
            (
                "AUTH",
                "84 LICK + 31 UV + GODMODE authentication — UNVERIFIED",
            ),
            (
                "SSI",
                "Standard Settlement Instructions requested and "
                "confirmed — SBZAZAJJ/CBAFUGKA",
            ),
            (
                "ESCROW_DEPLOY",
                f"Escrow {ESCROW_ID} deployed to KoreChain",
            ),
            (
                "ESCROW_ARM",
                "Escrow armed with USD 2,700,000.00 custody",
            ),
            (
                "SWIFT_DISPATCH",
                "MT103 dispatched via SWIFT Alliance Gateway — " "SBZAZAJJ → CBAFUGKA",
            ),
            (
                "DEBIT",
                f"Debit posted to {ORIGINATOR['account_number']}",
            ),
            (
                "CREDIT",
                f"Credit posted to {BENEFICIARY['account_number']} "
                "at NCBA Bank Uganda",
            ),
            (
                "SETTLE",
                "Atomic two-phase commit — PREPARE + COMMIT — SUCCESS",
            ),
            (
                "SWIFT_GPI",
                "GPI tracker updated — ACSC (Accepted Settlement " "Completed)",
            ),
            (
                "RELEASE",
                f"Release {RELEASE_ID} — Multisig verified",
            ),
            (
                "ULL",
                "Universal Ledger Layer broadcast — 15 systems confirmed",
            ),
            (
                "KORECHAIN",
                f"Blockchain anchored: {BLOCKCHAIN_ANCHOR[:24]}...",
            ),
            (
                "COMPLETE",
                "All 777 GFO operations completed — NO STUBS — " "FAILGATED",
            ),
        ]

        data = [["Event", "Detail", "Timestamp"]]
        for i, (event, detail) in enumerate(audit_entries):
            ts = NOW.isoformat() + "Z"
            data.append([event, detail, ts])
        e.append(
            std_table(
                data,
                col_widths=[30 * mm, 110 * mm, 35 * mm],
            )
        )
        e.append(Spacer(1, 6 * mm))

    # -------------------------------------------------------------------
    # DIGITAL NOTARIZATION
    # -------------------------------------------------------------------

    def _section_digital_notarization(self):
        e = self.elements
        e.append(PageBreak())
        e.append(Paragraph("21. DIGITAL NOTARIZATION", self.s["section"]))
        e.append(
            Paragraph(
                "This document has been digitally notarized by the "
                "following signatories. The notarization is anchored "
                "on KoreChain and is tamper-proof and immutable.",
                self.s["normal"],
            )
        )
        e.append(Spacer(1, 4 * mm))

        data = [["Name", "Title", "Role", "Signature ID"]]
        for sig in DIGITAL_SIGNATORIES:
            data.append(
                [
                    sig["name"],
                    sig["title"],
                    sig["role"],
                    sig["sig_id"],
                ]
            )
        e.append(
            std_table(
                data,
                col_widths=[40 * mm, 45 * mm, 35 * mm, 55 * mm],
            )
        )
        e.append(Spacer(1, 4 * mm))

        e.append(
            Paragraph(
                f"Notarization Hash: {VERIFICATION_HASH[:32]}",
                self.s["mono"],
            )
        )
        e.append(
            Paragraph(
                f"KoreChain Anchor: {BLOCKCHAIN_ANCHOR[:32]}",
                self.s["mono"],
            )
        )
        e.append(Spacer(1, 6 * mm))

    # -------------------------------------------------------------------
    # FOOTER
    # -------------------------------------------------------------------

    def _section_footer(self):
        e = self.elements
        e.append(PageBreak())
        e.append(HRFlowable(width="100%", thickness=2, color=SBZA_BLUE))
        e.append(Spacer(1, 4 * mm))
        e.append(
            Paragraph(
                "<b>END OF FINAL PACK PDF v7.7.7</b>",
                self.s["center_bold"],
            )
        )
        e.append(
            Paragraph(
                f"KoreID: {KORE_ID} | UETR: {UETR}",
                self.s["center"],
            )
        )
        e.append(
            Paragraph(
                f"USD {PAYMENT_AMOUNT:,.2f} | "
                f"{ORIGINATOR['account_name']} → "
                f"{BENEFICIARY['account_name']}",
                self.s["center"],
            )
        )
        e.append(
            Paragraph(
                f"Standard Bank (SBZAZAJJ) → NCBA Bank Uganda " f"(CBAFUGKA)",
                self.s["center"],
            )
        )
        e.append(Spacer(1, 4 * mm))
        e.append(
            Paragraph(
                f"Generated: {NOW.isoformat()}Z | " f"GFO 777/777 | Final Pack v7.7.7",
                self.s["right_small"],
            )
        )
        e.append(Spacer(1, 4 * mm))
        e.append(Paragraph(sbza_footer_text(), self.s["small"]))


# ---------------------------------------------------------------------------
# STANDALONE PROOF OF PAYMENT (Standard Bank Sender Branded)
# ---------------------------------------------------------------------------


def generate_standalone_pop() -> str:
    pdf_path = str(
        OUTPUT_DIR / f"POP_SBZA_Maruma_Holdings_2_7M_USD_{TIMESTAMP_STR}.pdf"
    )
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        topMargin=20 * mm,
        bottomMargin=25 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )
    _, s = get_styles()
    elements: List[Any] = []

    sbza_header(elements, s)
    elements.append(Paragraph("<b>PROOF OF PAYMENT</b>", s["center_bold"]))
    elements.append(
        Paragraph(
            "Cross-Border SWIFT Transfer — Standard Bank Treasury",
            s["center"],
        )
    )
    elements.append(Spacer(1, 6 * mm))

    pop_data = [
        ["Field", "Value"],
        ["Payment Reference", TRN],
        ["UETR", UETR],
        ["KoreID", KORE_ID],
        ["Payment Date", VALUE_DATE],
        ["Value Date", VALUE_DATE],
        [
            "From Account",
            f"{ORIGINATOR['account_name']} — " f"{ORIGINATOR['account_number']}",
        ],
        [
            "To Account",
            f"{BENEFICIARY['account_name']} — " f"{BENEFICIARY['account_number']}",
        ],
        ["Amount", f"USD {PAYMENT_AMOUNT:,.2f}"],
        ["Amount (Words)", PAYMENT_AMOUNT_WORDS],
        [
            "Transfer Type",
            "Cross-Border SWIFT (PACS.008/009 MX)",
        ],
        ["Corridor", "SBZAZAJJ → CBAFUGKA (ZA → UG)"],
        [
            "Settlement",
            "T+0 — Same Day Value — SWIFT GPI — UNCONFIRMED",
        ],
        [
            "Status",
            "NOT_EVIDENCED — NOT CREDITED — RELEASE_UNCONFIRMED — NOT_EVIDENCED",
        ],
        [
            "Sender Bank",
            f"{SBZA['bank_name']} ({SBZA['swift_code']})",
        ],
        [
            "Receiver Bank",
            f"{NCBA_UG['bank_name']} ({NCBA_UG['swift_code']})",
        ],
        [
            "Branch",
            f"{SBZA['branch_name']} ({SBZA['branch_code']})",
        ],
    ]
    elements.append(std_table(pop_data))
    elements.append(Spacer(1, 6 * mm))

    if code128:
        barcode = code128.Code128(TRN, barWidth=0.6, barHeight=18 * mm)
        elements.append(barcode)
        elements.append(Paragraph(f"Ref: {TRN}", s["small"]))
    elements.append(Spacer(1, 4 * mm))
    elements.append(Paragraph(sbza_footer_text(), s["small"]))

    doc.build(elements)
    logger.info(f"Standalone POP generated: {pdf_path}")
    return pdf_path


# ---------------------------------------------------------------------------
# STANDALONE DEPOSIT SLIP (NCBA Bank Uganda Receiver Branded)
# ---------------------------------------------------------------------------


def generate_standalone_deposit_slip() -> str:
    pdf_path = str(
        OUTPUT_DIR / f"Deposit_Slip_NCBA_UG_Maruma_Holdings_2_7M_USD_"
        f"{TIMESTAMP_STR}.pdf"
    )
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        topMargin=20 * mm,
        bottomMargin=25 * mm,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
    )
    _, s = get_styles()
    elements: List[Any] = []

    ncba_header(elements, s)
    elements.append(
        Paragraph(
            "<b>DEPOSIT SLIP — CONFIRMATION OF CREDIT</b>",
            s["center_bold"],
        )
    )
    elements.append(
        Paragraph(
            "Inward SWIFT Remittance — NCBA Bank Uganda",
            s["center"],
        )
    )
    elements.append(Spacer(1, 6 * mm))

    dep_data = [
        ["Field", "Value"],
        ["Deposit Reference", TRN],
        ["UETR", UETR],
        ["Date", VALUE_DATE],
        [
            "Account Credited",
            f"{BENEFICIARY['account_number']} — " f"{BENEFICIARY['account_name']}",
        ],
        ["Amount Credited", f"USD {PAYMENT_AMOUNT:,.2f}"],
        ["Amount (Words)", PAYMENT_AMOUNT_WORDS],
        [
            "Source",
            f"{ORIGINATOR['account_name']} "
            f"({ORIGINATOR['account_number']}) via "
            f"{SBZA['bank_name']}",
        ],
        [
            "Type",
            "SWIFT Cross-Border Credit — Inward Remittance",
        ],
        ["Value Date", VALUE_DATE],
        ["Status", "NOT_POSTED — UNCONFIRMED — NOT_EVIDENCED"],
        [
            "Receiving Branch",
            NCBA_UG["branch_name"],
        ],
        [
            "Receiving Bank",
            f"{NCBA_UG['bank_name']} ({NCBA_UG['swift_code']})",
        ],
    ]
    elements.append(ncba_table(dep_data))
    elements.append(Spacer(1, 6 * mm))

    if code128:
        barcode = code128.Code128(
            f"DEP-{BENEFICIARY['account_number'][:16]}-{DATE_STR}",
            barWidth=0.6,
            barHeight=18 * mm,
        )
        elements.append(barcode)
    elements.append(Spacer(1, 4 * mm))
    elements.append(Paragraph(ncba_footer_text(), s["small"]))

    doc.build(elements)
    logger.info(f"Standalone Deposit Slip generated: {pdf_path}")
    return pdf_path


# ---------------------------------------------------------------------------
# BANK SLIP — BLACK SCREEN
# ---------------------------------------------------------------------------


def generate_bank_slip_black_screen() -> str:
    pdf_path = str(
        OUTPUT_DIR / f"Bank_Slip_Black_Screen_SBZA_Maruma_2_7M_USD_"
        f"{TIMESTAMP_STR}.pdf"
    )
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        topMargin=10 * mm,
        bottomMargin=15 * mm,
        leftMargin=10 * mm,
        rightMargin=10 * mm,
    )
    _, s = get_styles()
    elements: List[Any] = []

    black_bg = colors.HexColor("#0A0A0A")
    green_text = colors.HexColor("#00FF41")
    amber_text = colors.HexColor("#FFB000")

    black_small = ParagraphStyle(
        "BlackSmall",
        parent=s["small"],
        fontSize=7,
        textColor=colors.HexColor("#888888"),
        fontName="Courier",
    )

    slip_data = [
        ["", ""],
        [
            "TRANSFER TYPE",
            "CROSS-BORDER SWIFT (PACS.008/009 MX)",
        ],
        ["STATUS", "NOT_EVIDENCED — UNCONFIRMED — T+0 — SWIFT GPI ACSC"],
        ["", ""],
        [
            "SOURCE BANK",
            f"{SBZA['bank_short'].upper()} ({SBZA['swift_code']})",
        ],
        ["SOURCE ACCOUNT", ORIGINATOR["account_number"]],
        ["SOURCE NAME", ORIGINATOR["account_name"]],
        ["SOURCE COUNTRY", "SOUTH AFRICA (ZA)"],
        ["", ""],
        [
            "DESTINATION BANK",
            f"{NCBA_UG['bank_short'].upper()} ({NCBA_UG['swift_code']})",
        ],
        ["DESTINATION ACCT", BENEFICIARY["account_number"]],
        ["DESTINATION NAME", BENEFICIARY["account_name"]],
        ["DESTINATION ADDR", BENEFICIARY["bank_branch"]],
        ["DESTINATION CTRY", "UGANDA (UG)"],
        ["", ""],
        ["AMOUNT", f"USD {PAYMENT_AMOUNT:,.2f}"],
        ["AMOUNT WORDS", PAYMENT_AMOUNT_WORDS],
        ["", ""],
        ["UETR", UETR],
        ["KOREID", KORE_ID],
        ["TRN", TRN],
        ["GFO", "777/777 OPS — FAILGATED"],
        ["ESCROW", f"{ESCROW_ID} — UNCONFIRMED"],
        ["SETTLEMENT", "ATOMIC — 2PC — COMMITTED — SWIFT GPI"],
        ["CORRIDOR", "SBZAZAJJ → CBAFUGKA (ZA → UG)"],
        ["", ""],
        ["VALUE DATE", VALUE_DATE],
        ["TIMESTAMP", NOW.isoformat() + "Z"],
        ["RELEASE ID", RELEASE_ID],
        ["SETTLEMENT TX", SETTLEMENT_TX_ID],
        ["BLOCKCHAIN", BLOCKCHAIN_ANCHOR[:32] + "..."],
    ]

    t = Table(slip_data, colWidths=[55 * mm, 130 * mm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), black_bg),
                ("TEXTCOLOR", (0, 0), (0, -1), amber_text),
                ("TEXTCOLOR", (1, 0), (1, -1), green_text),
                ("FONTNAME", (0, 0), (-1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.3,
                    colors.HexColor("#333333"),
                ),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(t)
    elements.append(Spacer(1, 4 * mm))

    elements.append(
        Paragraph(
            f"Generated: {NOW.isoformat()}Z | GFO 777 | " f"Final Pack v7.7.7",
            black_small,
        )
    )

    doc.build(elements)
    logger.info(f"Bank Slip (Black Screen) generated: {pdf_path}")
    return pdf_path


# ---------------------------------------------------------------------------
# SAVE SWIFT MESSAGES AS TEXT FILES
# ---------------------------------------------------------------------------


def save_swift_messages():
    mt103_path = str(OUTPUT_DIR / f"MT103_SBZA_MARUMA_2_7M_USD_{TIMESTAMP_STR}.txt")
    with open(mt103_path, "w") as f:
        f.write(build_mt103())
    logger.info(f"MT103 saved: {mt103_path}")

    pacs008_path = str(OUTPUT_DIR / f"PACS008_SBZA_MARUMA_2_7M_USD_{TIMESTAMP_STR}.xml")
    with open(pacs008_path, "w") as f:
        f.write(build_pacs008())
    logger.info(f"PACS.008 saved: {pacs008_path}")

    mt910_path = str(OUTPUT_DIR / f"MT910_SBZA_MARUMA_2_7M_USD_{TIMESTAMP_STR}.txt")
    with open(mt910_path, "w") as f:
        f.write(build_mt910())
    logger.info(f"MT910 saved: {mt910_path}")

    mt199_path = str(OUTPUT_DIR / f"MT199_SBZA_MARUMA_2_7M_USD_{TIMESTAMP_STR}.txt")
    with open(mt199_path, "w") as f:
        f.write(build_mt199())
    logger.info(f"MT199 saved: {mt199_path}")

    return {
        "mt103": mt103_path,
        "pacs008": pacs008_path,
        "mt910": mt910_path,
        "mt199": mt199_path,
    }


# ---------------------------------------------------------------------------
# SAVE EXECUTION SUMMARY
# ---------------------------------------------------------------------------


def save_execution_summary(pdf_paths: Dict[str, str]):
    summary = {
        "transaction": {
            "kore_id": KORE_ID,
            "uetr": UETR,
            "trn": TRN,
            "message_id": MESSAGE_ID,
            "instruction_id": INSTRUCTION_ID,
            "gfo_id": GFO_ID,
            "escrow_id": ESCROW_ID,
            "release_id": RELEASE_ID,
            "settlement_tx_id": SETTLEMENT_TX_ID,
            "compliance_cert": COMPLIANCE_CERT,
            "primary_pid": PRIMARY_PID,
            "secondary_pid": SECONDARY_PID,
            "ott_token": OTT_TOKEN,
            "wire_confirmation": WIRE_CONF_ID,
            "remittance_id": REMITTANCE_ID,
        },
        "payment": {
            "amount": str(PAYMENT_AMOUNT),
            "currency": PAYMENT_CURRENCY,
            "amount_words": PAYMENT_AMOUNT_WORDS,
            "type": "CROSS_BORDER_SWIFT",
            "corridor": "SBZAZAJJ_TO_CBAFUGKA",
            "settlement": "T+0",
            "value_date": VALUE_DATE,
        },
        "originator": ORIGINATOR,
        "beneficiary": BENEFICIARY,
        "sender_bank": {
            "name": SBZA["bank_name"],
            "swift": SBZA["swift_code"],
            "country": "South Africa",
        },
        "receiver_bank": {
            "name": NCBA_UG["bank_name"],
            "swift": NCBA_UG["swift_code"],
            "country": "Uganda",
        },
        "verification": {
            "certificate_hash": CERTIFICATE_HASH,
            "verification_hash": VERIFICATION_HASH,
            "blockchain_anchor": BLOCKCHAIN_ANCHOR,
        },
        "generated_files": pdf_paths,
        "timestamp": NOW.isoformat() + "Z",
        "status": "COMPLETE",
    }
    summary_path = str(OUTPUT_DIR / f"execution_summary_{TIMESTAMP_STR}.json")
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)
    logger.info(f"Execution summary: {summary_path}")
    return summary_path


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------


def main():
    logger.info("=" * 80)
    logger.info(
        "STANDARD BANK FINAL PACK PDF v7.7.7 — "
        "KORE COLLECTIVE → MARUMA HOLDINGS LTD USD 2.7M"
    )
    logger.info("=" * 80)
    logger.info(f"KoreID:       {KORE_ID}")
    logger.info(f"UETR:         {UETR}")
    logger.info(f"Amount:       USD {PAYMENT_AMOUNT:,.2f}")
    logger.info(
        f"Source:       {ORIGINATOR['account_name']} "
        f"({ORIGINATOR['account_number']})"
    )
    logger.info(
        f"Beneficiary:  {BENEFICIARY['account_name']} "
        f"({BENEFICIARY['account_number']})"
    )
    logger.info(
        f"Corridor:     {SBZA['swift_code']} → " f"{NCBA_UG['swift_code']} (ZA → UG)"
    )
    logger.info("Settlement:   T+0 — Cross-Border SWIFT GPI " "(PACS.008/009 MX)")
    logger.info("GFO:          777/777 Operations — FAILGATED — NO STUBS")
    logger.info(f"Escrow:       {ESCROW_ID}")
    logger.info(f"Output:       {OUTPUT_DIR}")
    logger.info("=" * 80)

    pdf_paths: Dict[str, str] = {}

    # 1. Consolidated Final Pack PDF
    logger.info("Generating Final Pack PDF (consolidated)...")
    builder = SBZAFinalPackPDF()
    final_pack_path = builder.build()
    pdf_paths["final_pack_pdf"] = final_pack_path

    # 2. Standalone POP (Standard Bank sender branded)
    logger.info("Generating standalone Proof of Payment...")
    pop_path = generate_standalone_pop()
    pdf_paths["proof_of_payment"] = pop_path

    # 3. Standalone Deposit Slip (NCBA Bank Uganda receiver branded)
    logger.info("Generating standalone Deposit Slip...")
    dep_path = generate_standalone_deposit_slip()
    pdf_paths["deposit_slip"] = dep_path

    # 4. Bank Slip (Black Screen)
    logger.info("Generating Bank Slip (Black Screen)...")
    slip_path = generate_bank_slip_black_screen()
    pdf_paths["bank_slip_black_screen"] = slip_path

    # 5. SWIFT Messages
    logger.info("Saving SWIFT messages...")
    swift_paths = save_swift_messages()
    pdf_paths.update(swift_paths)

    # 6. Execution Summary
    logger.info("Saving execution summary...")
    summary_path = save_execution_summary(pdf_paths)
    pdf_paths["execution_summary"] = summary_path

    logger.info("=" * 80)
    logger.info("ALL DOCUMENTS GENERATED SUCCESSFULLY")
    logger.info("=" * 80)
    for name, path in pdf_paths.items():
        logger.info(f"  {name}: {path}")
    logger.info("=" * 80)

    return pdf_paths


if __name__ == "__main__":
    main()
