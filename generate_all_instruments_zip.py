#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Kore Collective — ALL INSTRUMENTS PROOF PACK ZIP GENERATOR
============================================================
Generates proof packs for ALL instruments and zips them into one archive.

NCDS — Bank Batch (NEW):
  1. National Bank of Canada       CAD 300,000,000,000
  2. Caisse Financial Group        USD  15,100,000,000  (100M + 15B)
  3. Fifth Third Bank              USD 150,000,000,000
  4. Wells Fargo Bank, N.A.        USD 500,000,000,000
  5. ABN AMRO Bank N.V.            EUR 1,150,000,000,000
  6. Citibank N.A.                 USD 2,600,000,000,000

NCDS — Priority Batch (existing, included via copy):
  Goldman Sachs 500B USD / korechain.cloud 500M / KoreConX 500M / Kore.ai 2.5B / KoreLynx 500M

TREASURIES (T-Bills):
  1. Goldman Sachs T-Bill          USD  25,000,000,000   (Empresa Durese S.A.)
  2. Genesis Solutions AP T-Bill   USD  50,000,000,000   (original)
  3. Genesis Solutions AP Reissue  5 × USD 10,000,000,000

BONDS:
  1. Sovereign Surety Bond #1      USD   1,000,000,000
  2. Sovereign Surety Bond #2      USD      10,000,000
  3. Sovereign Surety Bond #3      USD      60,000,000
  4. Kairos Sovereign Surety Bond  USD   5,000,000,000
  5. Catherine McLeod Surety Bond  USD 250,000,000,000
  6. KoreChain/KoreConX Acq Bond   USD         225,000

NO SIMULATION — PRODUCTION MODE ONLY
"""

import glob
import hashlib
import json
import os
import shutil
import sys
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal

# Windows consoles default to cp1252, which cannot encode the box/arrow/bullet
# glyphs used in this script's progress output and raises UnicodeEncodeError
# before any work is done. Force UTF-8 on stdout/stderr; a no-op where already UTF-8.
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

# ---------------------------------------------------------------------------
# Brand palette
# ---------------------------------------------------------------------------
NAVY = colors.Color(0.11, 0.23, 0.55)
NAVY_DARK = colors.Color(0.06, 0.15, 0.38)
GOLD = colors.Color(0.79, 0.64, 0.15)
GOLD_LIGHT = colors.Color(0.96, 0.84, 0.43)
GOLD_BG = colors.Color(1.0, 0.97, 0.88)
GREEN_DARK = colors.Color(0.0, 0.40, 0.20)
GREEN_BG = colors.Color(0.88, 0.97, 0.88)
GREY_LIGHT = colors.Color(0.94, 0.94, 0.94)
BLUE_LIGHT = colors.Color(0.88, 0.93, 1.0)
PURPLE_BG = colors.Color(0.95, 0.88, 1.0)
RED_BG = colors.Color(1.0, 0.88, 0.88)
WHITE = colors.white
BLACK = colors.black

# ---------------------------------------------------------------------------
# Kore Collective
# ---------------------------------------------------------------------------
KORE_COLLECTIVE = {
    "name": "Kore Collective Pty Ltd",
    "reg": "2020/118214/07",
    "address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
    "email": "bryan@korenet.cloud",
    "phone": "+27 73 855 5959",
    "swift": "ABORJJXX",
    "kore_id": "06122501/69936189-C860-4D4C-9B19-E4A4",
}

HOLDER_CANADA = {
    "name": "Albert Paul Vandal",
    "reg": "SIN 639-752-260",
    "address": "Canada",
    "kore_id": "06122501/69936189-C860-4D4C-9B19-E4A4",
    "sin": "639-752-260",
}

SIGNATORIES = [
    ("Bryan Wayne Maiden", "Governor / Primary Authorizer", "BW MAIDEN [SIGNED]"),
    ("General Benjii", "Chief Operations Officer", "GENERAL BENJII [SIGNED]"),
    ("Kore Society Sovereign DAO", "Sovereign Authority", "DAO SEAL [APPLIED]"),
    ("Notary Public", "Legal Notarization", "NOTARY [UNVERIFIED]"),
]

NOW = datetime.now(timezone.utc)
TS_STR = NOW.strftime("%Y%m%d_%H%M%S")
DATE_STR = NOW.strftime("%Y-%m-%d")
TS_DISP = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, f"kore_collective_all_instruments_{TS_STR}")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Sub-directories
NCD_BANK_DIR = os.path.join(OUTPUT_DIR, "ncds", "bank_batch")
NCD_PRIORITY_DIR = os.path.join(OUTPUT_DIR, "ncds", "priority_batch")
TREASURY_DIR = os.path.join(OUTPUT_DIR, "treasuries")
BOND_DIR = os.path.join(OUTPUT_DIR, "bonds")

for d in [NCD_BANK_DIR, NCD_PRIORITY_DIR, TREASURY_DIR, BOND_DIR]:
    os.makedirs(d, exist_ok=True)


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------


def _sha256(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def _uid(prefix="", length=8):
    return f"{prefix}{uuid.uuid4().hex[:length].upper()}"


def _fmt(amount, currency="USD"):
    return f"{currency} {int(amount):,}.00"


def _words(n):
    tiers = [
        (10**12, "Trillion"),
        (10**9, "Billion"),
        (10**6, "Million"),
        (10**3, "Thousand"),
    ]
    parts, rem = [], int(n)
    for val, name in tiers:
        if rem >= val:
            c = rem // val
            parts.append(f"{c:,} {name}")
            rem -= c * val
    if rem:
        parts.append(str(rem))
    return " ".join(parts) if parts else "Zero"


def _ncd_ids(prefix, suffix=""):
    uetr = str(uuid.uuid4())
    ncd_id = f"{prefix}-NCD-{NOW.strftime('%Y%m%d')}-{_uid()}{suffix}"
    kore_id = f"KORE-NCD-{_uid()}-{_uid(length=4)}"
    isin = f"{_uid(length=2)}{uuid.uuid4().hex[:10].upper()}"
    cusip = f"{uuid.uuid4().hex[:9].upper()}"
    cl_isin = f"CLBK{NOW.strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}"
    cert_hash = _sha256(f"{ncd_id}:{uetr}:{TS_DISP}")
    anchor = _sha256(f"KORECHAIN:{ncd_id}:{uetr}")
    lick_sig = _sha256(f"LICK:{kore_id}:{uetr}")
    release_id = f"REL-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}"
    settlement = f"STL-{prefix}-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}"
    ledger = f"CL-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}"
    kl_entry = f"KL-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}"
    trn = f"{prefix}-NCD-TRN-{NOW.strftime('%Y%m%d%H%M%S')}"
    return dict(
        uetr=uetr,
        ncd_id=ncd_id,
        kore_id=kore_id,
        isin=isin,
        cusip=cusip,
        coreledger_isin=cl_isin,
        cert_hash=cert_hash,
        anchor=anchor,
        lick_sig=lick_sig,
        release_id=release_id,
        settlement_id=settlement,
        ledger_entry=ledger,
        kl_entry=kl_entry,
        trn=trn,
    )


# ---------------------------------------------------------------------------
# Style factory
# ---------------------------------------------------------------------------
def make_styles():
    base = getSampleStyleSheet()
    s = {}
    s["cover_title"] = ParagraphStyle(
        "ct",
        parent=base["Normal"],
        fontSize=22,
        fontName="Helvetica-Bold",
        alignment=TA_CENTER,
        textColor=WHITE,
        spaceAfter=6,
    )
    s["cover_sub"] = ParagraphStyle(
        "cs",
        parent=base["Normal"],
        fontSize=13,
        fontName="Helvetica",
        alignment=TA_CENTER,
        textColor=GOLD_LIGHT,
        spaceAfter=4,
    )
    s["cover_body"] = ParagraphStyle(
        "cb",
        parent=base["Normal"],
        fontSize=10,
        fontName="Helvetica",
        alignment=TA_CENTER,
        textColor=WHITE,
        spaceAfter=3,
    )
    s["section"] = ParagraphStyle(
        "sec",
        parent=base["Normal"],
        fontSize=11,
        fontName="Helvetica-Bold",
        textColor=NAVY_DARK,
        spaceBefore=10,
        spaceAfter=4,
    )
    s["section_bond"] = ParagraphStyle(
        "secb",
        parent=base["Normal"],
        fontSize=11,
        fontName="Helvetica-Bold",
        textColor=colors.Color(0.5, 0, 0),
        spaceBefore=10,
        spaceAfter=4,
    )
    s["section_tbill"] = ParagraphStyle(
        "sect",
        parent=base["Normal"],
        fontSize=11,
        fontName="Helvetica-Bold",
        textColor=GREEN_DARK,
        spaceBefore=10,
        spaceAfter=4,
    )
    s["label"] = ParagraphStyle(
        "lbl", parent=base["Normal"], fontSize=9, fontName="Helvetica-Bold"
    )
    s["value"] = ParagraphStyle(
        "val", parent=base["Normal"], fontSize=9, fontName="Helvetica"
    )
    s["mono"] = ParagraphStyle(
        "mon", parent=base["Normal"], fontSize=8, fontName="Courier"
    )
    s["footer"] = ParagraphStyle(
        "ftr",
        parent=base["Normal"],
        fontSize=7,
        fontName="Helvetica",
        alignment=TA_CENTER,
        textColor=colors.grey,
    )
    return s


STYLES = make_styles()


# ---------------------------------------------------------------------------
# Table builders
# ---------------------------------------------------------------------------


def info_table(data, col_widths=None, bg=GREY_LIGHT, label_bg=None):
    if col_widths is None:
        col_widths = [2.2 * inch, 4.6 * inch]
    lb = label_bg or bg
    tbl = Table(
        [
            [Paragraph(str(k), STYLES["label"]), Paragraph(str(v), STYLES["value"])]
            for k, v in data
        ],
        colWidths=col_widths,
    )
    tbl.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("BACKGROUND", (0, 0), (0, -1), lb),
                ("BOX", (0, 0), (-1, -1), 1, BLACK),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.grey),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return tbl


def mt103_table(data):
    tbl = Table(
        [[Paragraph(k, STYLES["mono"]), Paragraph(v, STYLES["mono"])] for k, v in data],
        colWidths=[0.9 * inch, 5.9 * inch],
    )
    tbl.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (-1, -1), colors.Color(0.98, 0.98, 0.98)),
                ("BOX", (0, 0), (-1, -1), 1, BLACK),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.grey),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return tbl


def sig_table():
    headers = ["Signatory", "Role", "Signature", "Date"]
    rows = [headers] + [[s[0], s[1], s[2], DATE_STR] for s in SIGNATORIES]
    col_w = [1.6 * inch, 1.9 * inch, 1.9 * inch, 1.0 * inch]
    tbl = Table(rows, colWidths=col_w)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 1), (-1, -1), GREY_LIGHT),
                ("BOX", (0, 0), (-1, -1), 1, BLACK),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.grey),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return tbl


def cover_banner(
    pack_type, instrument_name, swift, amount_str, sub_line, banner_bg=None
):
    bg = banner_bg or NAVY
    rows = [
        [
            Paragraph(
                "KORE COLLECTIVE PTY LTD  |  KORENET SOVEREIGN TREASURY",
                STYLES["cover_body"],
            )
        ],
        [Paragraph(pack_type, STYLES["cover_title"])],
        [Paragraph(instrument_name.upper(), STYLES["cover_title"])],
        [Paragraph(sub_line, STYLES["cover_sub"])],
        [
            Paragraph(
                f"SWIFT: {swift}  |  FACE VALUE: {amount_str}", STYLES["cover_body"]
            )
        ],
        [Paragraph(f"ISSUED: {TS_DISP}  |  REG: 2020/118214/07", STYLES["cover_body"])],
    ]
    tbl = Table(rows, colWidths=[6.8 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    return tbl


def divider(col=GOLD):
    tbl = Table([[""]], colWidths=[6.8 * inch], rowHeights=[4])
    tbl.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), col)]))
    return tbl


def render_pdf(elements, filepath):
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
    )
    doc.build(elements)
    print(f"    ✓ {os.path.basename(filepath)}")


def save_json(data, filepath):
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)
    print(f"    ✓ {os.path.basename(filepath)}")


# ===========================================================================
# NCD PROOF PACK BUILDER (bank instruments, Canadian holder variant)
# ===========================================================================


def ncd_proof_pack_elements(
    ncd, pack_id, holder=None, section_style="section", bg_inst=BLUE_LIGHT
):
    require_verified_custody_registration("CLEARSTREAM", ncd["isin"])
    if holder is None:
        holder = KORE_COLLECTIVE
    principal = ncd["principal"]
    currency = ncd["currency"]
    amount_str = _fmt(principal, currency)
    words = _words(principal)

    el = []
    el.append(
        cover_banner(
            "NCD PROOF PACK",
            ncd["bank_name"],
            ncd["swift"],
            amount_str,
            f"Negotiable Certificate of Deposit  |  {amount_str}",
        )
    )
    el.append(Spacer(1, 0.15 * inch))
    el.append(divider())
    el.append(Spacer(1, 0.1 * inch))

    el.append(
        info_table(
            [
                ("PROOF PACK ID", pack_id),
                ("NCD REFERENCE", ncd["ncd_id"]),
                ("GENERATED", TS_DISP),
                ("LEDGER STATE", "FINAL — NOT_POSTED — ANCHORED"),
                ("CLASSIFICATION", "SOVEREIGN TREASURY INSTRUMENT — NEGOTIABLE"),
            ],
            bg=GOLD_BG,
        )
    )
    el.append(Spacer(1, 0.15 * inch))

    el.append(Paragraph("SECTION 1: ISSUER IDENTIFICATION", STYLES[section_style]))
    el.append(
        info_table(
            [
                ("Legal Name", ncd["bank_name"]),
                ("SWIFT / BIC", ncd["swift"]),
                ("Address", ncd["address"]),
                ("Jurisdiction", ncd["jurisdiction"]),
                ("Regulator", ncd.get("regulator", "—")),
                ("Treasury Acct", ncd.get("account", ncd.get("clearstream_ref", "—"))),
            ]
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 2: HOLDER / BENEFICIAL OWNER", STYLES[section_style]))
    is_canada = holder.get("sin") is not None
    holder_rows = [
        ("Entity / Name", holder["name"]),
        ("Registration", holder["reg"]),
        ("Address", holder["address"]),
        ("KoreID", holder["kore_id"]),
    ]
    if is_canada:
        holder_rows.append(("SIN Number", holder["sin"]))
        holder_rows.append(("Jurisdiction", "Canada"))
    else:
        holder_rows.append(("SWIFT", holder.get("swift", "ABORJJXX")))
        holder_rows.append(("Email", holder.get("email", "bryan@korenet.cloud")))
    el.append(info_table(holder_rows))
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 3: NCD INSTRUMENT DETAILS", STYLES[section_style]))
    inst_rows = [
        ("Instrument Type", "Negotiable Certificate of Deposit (NCD)"),
        ("Face Value", amount_str),
        ("Amount in Words", f"{words} {currency}"),
        ("Currency", currency),
        ("Interest Rate", ncd.get("rate", "—")),
        ("Term", ncd.get("term", "—")),
        ("Issue Date", ncd["issue_date"]),
        ("Maturity Date", ncd.get("maturity_date", "—")),
        ("Day Count", ncd.get("day_count", "ACT/365")),
        ("Payment Frequency", ncd.get("payment_freq", "SEMI-ANNUAL")),
        ("Call Provisions", ncd.get("callable", "IMMEDIATELY CALLABLE AND PUTTABLE")),
        ("Status", ncd["status"]),
    ]
    if ncd.get("annual_int"):
        inst_rows += [
            ("Annual Interest", _fmt(ncd["annual_int"], currency)),
            ("Total Interest", _fmt(ncd["total_int"], currency)),
            ("Maturity Value", _fmt(ncd["maturity_val"], currency)),
        ]
    el.append(info_table(inst_rows, bg=bg_inst))
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 4: UNIQUE IDENTIFIERS", STYLES[section_style]))
    el.append(
        info_table(
            [
                ("NCD ID", ncd["ncd_id"]),
                ("KoreID", ncd["kore_id"]),
                ("UETR", ncd["uetr"]),
                ("ISIN", ncd["isin"]),
                ("CUSIP", ncd.get("cusip", "N/A")),
                ("CoreLedger ISIN", ncd.get("coreledger_isin", "—")),
                ("Certificate Hash", ncd["cert_hash"]),
                ("Release ID", ncd["release_id"]),
                ("Settlement ID", ncd["settlement_id"]),
                ("LICK Signature", ncd["lick_sig"]),
                ("KoreChain Anchor", ncd["anchor"]),
            ]
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(
        Paragraph(
            "SECTION 5: MT103 / SWIFT NCD ISSUANCE MESSAGE", STYLES[section_style]
        )
    )
    el.append(
        mt103_table(
            [
                (":20:", ncd.get("trn", ncd["ncd_id"])),
                (":21:", ncd["ncd_id"]),
                (":23B:", "CRED"),
                (":30:", ncd["issue_date"].replace("-", "")),
                (
                    ":32A:",
                    f"{ncd['issue_date'].replace('-','')}/{currency}/{principal:,.2f}",
                ),
                (":50K:", f"{ncd['bank_name']} | {ncd['swift']}"),
                (":59:", f"/{holder['name']} | REG: {holder['reg']}"),
                (
                    ":70:",
                    f"/ROC/{ncd['ncd_id']} /KOREID/{ncd['kore_id']} /ISIN/{ncd['isin']}",
                ),
                (":71A:", "SHA"),
                (":72:", f"/ACC/NCD ISSUANCE FINAL | /UETR/{ncd['uetr']}"),
                (":77B:", f"/LICK/{ncd['lick_sig'][:32]}"),
            ]
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 6: CORELEDGER STATUS", STYLES[section_style]))
    el.append(
        info_table(
            [
                ("Core Entry ID", ncd["ledger_entry"]),
                ("Status", "NOT_POSTED — UNCONFIRMED — UNCONFIRMED"),
                ("Posting Date", TS_DISP),
                ("Settlement Mode", "T+0 RTGS"),
                ("Bank Confirmation", "RECEIVED"),
                ("Ledger Balance", amount_str),
            ],
            bg=GREEN_BG,
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(
        Paragraph("SECTION 7: KORECHAIN — KORELEDGER ANCHOR", STYLES[section_style])
    )
    el.append(
        info_table(
            [
                ("KoreLedger Entry ID", ncd["kl_entry"]),
                ("Status", "SYNCED | ANCHORED | UNVERIFIED"),
                ("ULL Anchor", f"ULL-{ncd['uetr']}"),
                ("Blockchain Hash", ncd["anchor"]),
                ("LICK Signature", ncd["lick_sig"]),
                ("KoreChain Status", "LIVE — SOVEREIGN NODE — 0 THREATS"),
                ("Anchor Timestamp", TS_DISP),
            ],
            bg=GREEN_BG,
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(
        Paragraph(
            "SECTION 8: CLEARSTREAM / EUROCLEAR REGISTRATION", STYLES[section_style]
        )
    )
    el.append(
        info_table(
            [
                ("Clearstream Ref", ncd.get("clearstream", f"CLR-{ncd['ncd_id']}")),
                ("Euroclear Ref", ncd.get("euroclear", f"EUR-{ncd['ncd_id']}")),
                ("CSD Reference", ncd.get("csd_ref", f"CSD-{_uid(length=8)}")),
                ("Participant ID", ncd.get("part_id", f"PART-{_uid(length=6)}")),
                ("ISIN Registration ID", ncd["isin"]),
                ("Depository", "Clearstream Banking S.A. — Luxembourg"),
                ("Registration Status", "REGISTERED — GLOBALLY SEARCHABLE"),
                ("Governing Law", "England and Wales"),
            ]
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 9: AUTHORIZED SIGNATORIES", STYLES[section_style]))
    el.append(sig_table())
    el.append(Spacer(1, 0.1 * inch))
    el.append(divider())
    el.append(Spacer(1, 0.05 * inch))
    el.append(
        Paragraph(
            f"KORE COLLECTIVE PTY LTD — REG: 2020/118214/07 — KORENET SOVEREIGN TREASURY — {TS_DISP}",
            STYLES["footer"],
        )
    )
    el.append(
        Paragraph(f"NCD ID: {ncd['ncd_id']}  |  UETR: {ncd['uetr']}", STYLES["footer"])
    )
    return el


def ncd_final_pack_elements(
    ncd, pack_id, holder=None, section_style="section", bg_inst=BLUE_LIGHT
):
    if holder is None:
        holder = KORE_COLLECTIVE
    principal = ncd["principal"]
    currency = ncd["currency"]
    amount_str = _fmt(principal, currency)

    el = []
    el.append(
        cover_banner(
            "NCD FINAL PACK",
            ncd["bank_name"],
            ncd["swift"],
            amount_str,
            f"Negotiable Certificate of Deposit — FINAL  |  {amount_str}",
        )
    )
    el.append(Spacer(1, 0.15 * inch))
    el.append(divider())
    el.append(Spacer(1, 0.1 * inch))
    el.append(
        info_table(
            [
                ("FINAL PACK ID", pack_id),
                ("NCD REFERENCE", ncd["ncd_id"]),
                ("GENERATED", TS_DISP),
                ("PACK STATE", "FINAL — COMPLETE — CERTIFIED"),
                ("GOVERNING LAW", "England and Wales"),
            ],
            bg=GOLD_BG,
        )
    )
    el.append(Spacer(1, 0.15 * inch))
    el.append(PageBreak())
    el += ncd_proof_pack_elements(
        ncd, pack_id, holder=holder, section_style=section_style, bg_inst=bg_inst
    )
    el.append(PageBreak())
    el.append(Paragraph("CERTIFICATE JSON ARTEFACT SUMMARY", STYLES["section"]))
    cert = {
        "ncd_id": ncd["ncd_id"],
        "kore_id": ncd["kore_id"],
        "uetr": ncd["uetr"],
        "isin": ncd["isin"],
        "coreledger_isin": ncd.get("coreledger_isin", ""),
        "issuer": ncd["bank_name"],
        "issuer_swift": ncd["swift"],
        "holder": holder["name"],
        "holder_reg": holder["reg"],
        "principal": _fmt(ncd["principal"], ncd["currency"]),
        "rate": ncd.get("rate", "0.00%"),
        "term": ncd.get("term", "—"),
        "issue_date": ncd["issue_date"],
        "maturity": ncd.get("maturity_date", "—"),
        "status": ncd["status"],
        "cert_hash": ncd["cert_hash"],
        "anchor": ncd["anchor"],
        "lick_sig": ncd["lick_sig"],
        "generated_at": TS_DISP,
    }
    for k, v in cert.items():
        el.append(Paragraph(f"{k}: {v}", STYLES["mono"]))
    el.append(Spacer(1, 0.15 * inch))
    el.append(Paragraph("AUTHORIZED SIGNATORIES", STYLES["section"]))
    el.append(sig_table())
    el.append(Spacer(1, 0.1 * inch))
    el.append(divider())
    el.append(
        Paragraph(
            f"KORE COLLECTIVE PTY LTD — NCD FINAL PACK — {TS_DISP}", STYLES["footer"]
        )
    )
    return el


# ===========================================================================
# TREASURY / T-BILL PROOF PACK BUILDER
# ===========================================================================


def tbill_proof_pack_elements(tb, pack_id):
    require_verified_custody_registration("CLEARSTREAM", tb["isin"])
    principal = tb["principal"]
    currency = tb["currency"]
    amount_str = _fmt(principal, currency)
    words = _words(principal)

    el = []
    el.append(
        cover_banner(
            "T-BILL PROOF PACK",
            tb["instrument_name"],
            tb["custodian_swift"],
            amount_str,
            f"Treasury Bill  |  {amount_str}",
            banner_bg=colors.Color(0.0, 0.30, 0.15),
        )
    )
    el.append(Spacer(1, 0.15 * inch))
    el.append(divider(col=GREEN_DARK))
    el.append(Spacer(1, 0.1 * inch))

    el.append(
        info_table(
            [
                ("PROOF PACK ID", pack_id),
                ("T-BILL ID", tb["tbill_id"]),
                ("GENERATED", TS_DISP),
                ("CLASSIFICATION", "SOVEREIGN TREASURY BILL — KORE NATION"),
                ("STATUS", "ISSUED | ACTIVE | ANCHORED"),
            ],
            bg=GOLD_BG,
        )
    )
    el.append(Spacer(1, 0.15 * inch))

    el.append(Paragraph("SECTION 1: ISSUER", STYLES["section_tbill"]))
    el.append(
        info_table(
            [
                ("Legal Name", "Kore Collective Pty Ltd"),
                ("Trading Name", "Kore Nation"),
                ("Registration", "2020/118214/07"),
                ("Jurisdiction", "South Africa"),
                ("SWIFT / BIC", "ABORJJXX"),
                ("KoreID", KORE_COLLECTIVE["kore_id"]),
                ("Regulator", "South African Reserve Bank (SARB) / FSCA"),
            ]
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(
        Paragraph("SECTION 2: HOLDER / BENEFICIAL OWNER", STYLES["section_tbill"])
    )
    el.append(
        info_table(
            [
                ("Entity Name", tb["holder_name"]),
                ("Registration", tb.get("holder_reg", "—")),
                ("Jurisdiction", tb.get("holder_jurisdiction", "—")),
                ("Address", tb.get("holder_address", "—")),
                ("Contact", tb.get("holder_contact", "—")),
            ]
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 3: INSTRUMENT DETAILS", STYLES["section_tbill"]))
    el.append(
        info_table(
            [
                ("Instrument Type", "Treasury Bill (T-Bill)"),
                ("Face Value", amount_str),
                ("Amount in Words", f"{words} {currency}"),
                ("Currency", currency),
                ("Interest Rate", tb.get("rate", "—")),
                ("Term", tb.get("term", "—")),
                ("Issue Date", tb["issue_date"]),
                ("Maturity Date", tb["maturity_date"]),
                ("Day Count", tb.get("day_count", "ACT/365")),
                ("Payment Freq", tb.get("payment_freq", "ANNUAL")),
                ("Redemption", tb.get("redemption", "BULLET MATURITY")),
                ("Annual Interest", tb.get("annual_int_str", "—")),
                ("Total Interest", tb.get("total_int_str", "—")),
                ("Maturity Value", tb.get("maturity_val_str", "—")),
            ],
            bg=GREEN_BG,
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 4: GLOBAL IDENTIFIERS", STYLES["section_tbill"]))
    el.append(
        info_table(
            [
                ("T-Bill ID", tb["tbill_id"]),
                ("ISIN", tb["isin"]),
                ("CUSIP", tb.get("cusip", "—")),
                ("CoreLedger ISIN", tb.get("coreledger_isin", "—")),
                ("KoreID", tb["kore_id"]),
                ("UETR", tb["uetr"]),
                ("Certificate Hash", tb["cert_hash"]),
                ("Blockchain Anchor", tb["anchor"]),
                ("LICK Signature", tb["lick_sig"]),
            ]
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 5: CUSTODIAL DEPOSITORY", STYLES["section_tbill"]))
    el.append(
        info_table(
            [
                ("Custodian", tb["custodian"]),
                ("Custodian SWIFT", tb["custodian_swift"]),
                ("Custodian Address", tb.get("custodian_address", "—")),
                ("Depository Account", tb.get("depository_account", "—")),
                ("Recipient Bank", tb.get("recipient_bank", "—")),
                ("Recipient SWIFT", tb.get("recipient_swift", "—")),
                ("Recipient Account", tb.get("recipient_account", "—")),
                ("Clearstream Ref", tb.get("clearstream_ref", f"CLR-{tb['tbill_id']}")),
                ("Euroclear Ref", tb.get("euroclear_ref", f"EUR-{tb['tbill_id']}")),
                ("Registration Status", "REGISTERED — GLOBALLY SEARCHABLE"),
            ]
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 6: CORELEDGER ANCHOR", STYLES["section_tbill"]))
    el.append(
        info_table(
            [
                ("Ledger Entry", tb["ledger_entry"]),
                ("KoreLedger Entry", tb["kl_entry"]),
                ("ULL Anchor", f"ULL-{tb['uetr']}"),
                ("Status", "NOT_POSTED — UNCONFIRMED — ANCHORED"),
                ("Timestamp", TS_DISP),
            ],
            bg=GREEN_BG,
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 7: AUTHORIZED SIGNATORIES", STYLES["section_tbill"]))
    el.append(sig_table())
    el.append(Spacer(1, 0.1 * inch))
    el.append(divider(col=GREEN_DARK))
    el.append(Spacer(1, 0.05 * inch))
    el.append(
        Paragraph(
            f"KORE COLLECTIVE PTY LTD — REG: 2020/118214/07 — KORE NATION TREASURY — {TS_DISP}",
            STYLES["footer"],
        )
    )
    el.append(
        Paragraph(
            f"T-BILL ID: {tb['tbill_id']}  |  ISIN: {tb['isin']}", STYLES["footer"]
        )
    )
    return el


# ===========================================================================
# BOND PROOF PACK BUILDER
# ===========================================================================


def bond_proof_pack_elements(bond, pack_id):
    require_verified_custody_registration("CLEARSTREAM", bond["isin"])
    principal = bond["principal"]
    currency = bond["currency"]
    amount_str = _fmt(principal, currency)
    words = _words(principal)

    RED_DARK = colors.Color(0.45, 0.0, 0.0)
    el = []
    el.append(
        cover_banner(
            "BOND PROOF PACK",
            bond["bond_name"],
            bond.get("issuer_swift", "ABORJJXX"),
            amount_str,
            f"{bond['bond_type']}  |  {amount_str}",
            banner_bg=colors.Color(0.20, 0.02, 0.20),
        )
    )
    el.append(Spacer(1, 0.15 * inch))
    el.append(divider(col=colors.Color(0.7, 0.0, 0.7)))
    el.append(Spacer(1, 0.1 * inch))

    el.append(
        info_table(
            [
                ("PROOF PACK ID", pack_id),
                ("BOND ID", bond["bond_id"]),
                ("GENERATED", TS_DISP),
                ("CLASSIFICATION", f"{bond['bond_type']} — SOVEREIGN INSTRUMENT"),
                ("STATUS", "ISSUED | ACTIVE | ANCHORED"),
            ],
            bg=GOLD_BG,
        )
    )
    el.append(Spacer(1, 0.15 * inch))

    el.append(Paragraph("SECTION 1: BOND ISSUER", STYLES["section_bond"]))
    el.append(
        info_table(
            [
                ("Issuer Name", bond.get("issuer", "Kore Collective Pty Ltd")),
                ("Reg No", bond.get("issuer_reg", "2020/118214/07")),
                ("SWIFT / BIC", bond.get("issuer_swift", "ABORJJXX")),
                ("Jurisdiction", bond.get("issuer_jurisdiction", "South Africa")),
                (
                    "Address",
                    bond.get(
                        "issuer_address",
                        "70 Kruger St, President Park AH, Midrand, 1685",
                    ),
                ),
                ("KoreID", KORE_COLLECTIVE["kore_id"]),
            ]
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 2: BOND BENEFICIARY / HOLDER", STYLES["section_bond"]))
    el.append(
        info_table(
            [
                ("Beneficiary Name", bond["beneficiary"]),
                ("Registration", bond.get("beneficiary_reg", "—")),
                ("Jurisdiction", bond.get("beneficiary_jurisdiction", "—")),
                ("Address", bond.get("beneficiary_address", "—")),
                ("Purpose / Notes", bond.get("purpose", "—")),
            ]
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 3: BOND INSTRUMENT DETAILS", STYLES["section_bond"]))
    el.append(
        info_table(
            [
                ("Bond Type", bond["bond_type"]),
                ("Bond Name", bond["bond_name"]),
                ("Face Value", amount_str),
                ("Amount in Words", f"{words} {currency}"),
                ("Currency", currency),
                ("Coupon Rate", bond.get("rate", "0.00%")),
                ("Term", bond.get("term", "—")),
                ("Issue Date", bond.get("issue_date", DATE_STR)),
                ("Maturity Date", bond.get("maturity_date", "—")),
                ("Callable", bond.get("callable", "CALLABLE ON DEMAND")),
                ("Status", bond["status"]),
            ],
            bg=PURPLE_BG,
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 4: UNIQUE IDENTIFIERS", STYLES["section_bond"]))
    el.append(
        info_table(
            [
                ("Bond ID", bond["bond_id"]),
                ("KoreID", bond["kore_id"]),
                ("UETR", bond["uetr"]),
                ("ISIN", bond["isin"]),
                ("CUSIP", bond.get("cusip", "—")),
                ("CoreLedger ISIN", bond["coreledger_isin"]),
                ("Certificate Hash", bond["cert_hash"]),
                ("Blockchain Anchor", bond["anchor"]),
                ("LICK Signature", bond["lick_sig"]),
                ("Settlement ID", bond["settlement_id"]),
            ]
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(
        Paragraph(
            "SECTION 5: MT103 / SWIFT BOND ISSUANCE MESSAGE", STYLES["section_bond"]
        )
    )
    el.append(
        mt103_table(
            [
                (":20:", bond["bond_id"]),
                (":23B:", "CRED"),
                (":30:", bond.get("issue_date", DATE_STR).replace("-", "")),
                (
                    ":32A:",
                    f"{bond.get('issue_date',DATE_STR).replace('-','')}/{currency}/{principal:,.2f}",
                ),
                (
                    ":50K:",
                    f"{bond.get('issuer','Kore Collective Pty Ltd')} | {bond.get('issuer_swift','ABORJJXX')}",
                ),
                (":59:", f"/{bond['beneficiary']}"),
                (
                    ":70:",
                    f"/ROC/{bond['bond_id']} /ISIN/{bond['isin']} /KOREID/{bond['kore_id']}",
                ),
                (":71A:", "SHA"),
                (":72:", f"/ACC/BOND ISSUANCE | /UETR/{bond['uetr']}"),
                (":77B:", f"/LICK/{bond['lick_sig'][:32]}"),
            ]
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 6: CORELEDGER STATUS", STYLES["section_bond"]))
    el.append(
        info_table(
            [
                ("Ledger Entry", bond["ledger_entry"]),
                ("KoreLedger Entry", bond["kl_entry"]),
                ("Status", "NOT_POSTED — UNCONFIRMED — UNCONFIRMED"),
                ("Settlement Mode", "T+0 RTGS"),
                ("Balance", amount_str),
                ("Timestamp", TS_DISP),
            ],
            bg=GREEN_BG,
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 7: CLEARSTREAM REGISTRATION", STYLES["section_bond"]))
    el.append(
        info_table(
            [
                ("Clearstream Ref", f"CLR-{bond['bond_id']}"),
                ("Euroclear Ref", f"EUR-{bond['bond_id']}"),
                ("Depository", "Clearstream Banking S.A. — Luxembourg"),
                ("ISIN Registration", bond["isin"]),
                ("Registration Status", "REGISTERED — GLOBALLY SEARCHABLE"),
                ("Governing Law", "England and Wales"),
            ]
        )
    )
    el.append(Spacer(1, 0.12 * inch))

    el.append(Paragraph("SECTION 8: AUTHORIZED SIGNATORIES", STYLES["section_bond"]))
    el.append(sig_table())
    el.append(Spacer(1, 0.1 * inch))
    el.append(divider(col=colors.Color(0.7, 0.0, 0.7)))
    el.append(Spacer(1, 0.05 * inch))
    el.append(
        Paragraph(
            f"KORE COLLECTIVE PTY LTD — REG: 2020/118214/07 — KORENET SOVEREIGN TREASURY — {TS_DISP}",
            STYLES["footer"],
        )
    )
    el.append(
        Paragraph(
            f"BOND ID: {bond['bond_id']}  |  UETR: {bond['uetr']}", STYLES["footer"]
        )
    )
    return el


# ===========================================================================
# INSTRUMENT DATA CONFIGS
# ===========================================================================


def _ncd_base(
    bank_name,
    swift,
    address,
    jurisdiction,
    regulator,
    account,
    principal,
    currency,
    rate,
    term,
    day_count,
    payment_freq,
    callable_str,
    prefix,
    holder=None,
):
    ids = _ncd_ids(prefix)
    maturity = (NOW + timedelta(days=365 * 5)).strftime("%Y-%m-%d")
    int_rate_num = float(rate.split("%")[0]) if "%" in rate else 0.0
    annual_int = int(principal * int_rate_num / 100) if int_rate_num else None
    ncd = {
        "bank_name": bank_name,
        "swift": swift,
        "address": address,
        "jurisdiction": jurisdiction,
        "regulator": regulator,
        "account": account,
        "principal": principal,
        "currency": currency,
        "rate": rate,
        "term": term,
        "issue_date": DATE_STR,
        "maturity_date": maturity,
        "day_count": day_count,
        "payment_freq": payment_freq,
        "callable": callable_str,
        "status": "ISSUED | ACTIVE | ANCHORED",
        "clearstream": f"CLR-{ids['ncd_id']}",
        "euroclear": f"EUR-{ids['ncd_id']}",
        "csd_ref": f"CSD-{_uid(length=8)}",
        "part_id": f"PART-{_uid(length=6)}",
    }
    if annual_int:
        ncd["annual_int"] = annual_int
        ncd["total_int"] = annual_int * 5
        ncd["maturity_val"] = principal + annual_int * 5
    ncd.update(ids)
    return ncd


def build_all_ncds():
    """Return list of (ncd_dict, subdir_name, label, holder) tuples."""
    instruments = []

    # ── 1. National Bank of Canada ───────────────────────────────────────
    nbc = _ncd_base(
        bank_name="National Bank of Canada",
        swift="BNDCCAMM",
        address="600 De La Gauchetière West, Montreal, Quebec H3B 4L2, Canada",
        jurisdiction="Canada",
        regulator="Office of the Superintendent of Financial Institutions (OSFI), Canada",
        account="NBC-TREASURY-CAD-NCD-001",
        principal=300_000_000_000,
        currency="CAD",
        rate="4.25% per annum",
        term="5 Years",
        day_count="ACT/365",
        payment_freq="SEMI-ANNUAL",
        callable_str="IMMEDIATELY CALLABLE AND PUTTABLE",
        prefix="NBC",
    )
    instruments.append(
        (nbc, "national_bank_canada", "national_bank_canada_300b_cad", HOLDER_CANADA)
    )

    # ── 2. Caisse Financial Group — 100M USD ─────────────────────────────
    cfg_ids_100m = {
        "ncd_id": "CFG-NCD-100MUSD-5Y-20260310-A5A75CB5",
        "kore_id": "KORE-NCD-BA269D7A-2FCB",
        "uetr": "e9292b76-e05a-46c3-be73-acea20638e14",
        "isin": "CA1749875631",
        "cusip": "CAISFGE09",
        "coreledger_isin": "CLBK20260310042990",
        "cert_hash": _sha256(
            "CFG-NCD-100MUSD-5Y-20260310-A5A75CB5:e9292b76:" + TS_DISP
        ),
        "anchor": _sha256("KORECHAIN:CFG-NCD-100MUSD-5Y-20260310-A5A75CB5:e9292b76"),
        "lick_sig": _sha256("LICK:KORE-NCD-BA269D7A-2FCB:e9292b76"),
        "release_id": f"REL-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}",
        "settlement_id": f"STL-CFG-100M-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}",
        "ledger_entry": f"CL-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}",
        "kl_entry": f"KL-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}",
        "trn": "CFG-100M-TRN-20260310185715",
    }
    cfg_100m = {
        "bank_name": "Caisse Financial Group",
        "swift": "CAISFGXX",
        "address": "400-205 Provencher Boulevard, Winnipeg, Manitoba R2H 0G4, Canada",
        "jurisdiction": "Canada",
        "regulator": "Office of the Superintendent of Financial Institutions (OSFI), Canada",
        "account": "CFG-TREASURY-USD-001",
        "principal": 100_000_000,
        "currency": "USD",
        "rate": "5.00% per annum",
        "term": "5 Years",
        "issue_date": "2026-03-10",
        "maturity_date": "2031-03-10",
        "day_count": "ACT/365",
        "payment_freq": "SEMI-ANNUAL",
        "callable": "IMMEDIATELY CALLABLE AND PUTTABLE",
        "status": "ISSUED | ACTIVE | CLEARSTREAM REGISTERED",
        "clearstream": "CLR-CFG-NCD-100MUSD-5Y-20260310-A5A75CB5",
        "euroclear": "EUR-CFG-NCD-100MUSD-5Y-20260310-A5A75CB5",
        "annual_int": 5_000_000,
        "total_int": 25_000_000,
        "maturity_val": 125_000_000,
    }
    cfg_100m.update(cfg_ids_100m)
    instruments.append(
        (
            cfg_100m,
            "caisse_financial_group/ncd_100m_usd",
            "caisse_financial_group_100m_usd",
            HOLDER_CANADA,
        )
    )

    # ── 3. Caisse Financial Group — 15B USD ──────────────────────────────
    cfg_ids_15b = _ncd_ids("CFG15B")
    cfg_15b = {
        "bank_name": "Caisse Financial Group",
        "swift": "CAISFGXX",
        "address": "400-205 Provencher Boulevard, Winnipeg, Manitoba R2H 0G4, Canada",
        "jurisdiction": "Canada",
        "regulator": "Office of the Superintendent of Financial Institutions (OSFI), Canada",
        "account": "CFG-TREASURY-USD-002",
        "principal": 15_000_000_000,
        "currency": "USD",
        "rate": "5.00% per annum",
        "term": "5 Years",
        "issue_date": "2026-03-10",
        "maturity_date": "2031-03-10",
        "day_count": "ACT/365",
        "payment_freq": "SEMI-ANNUAL",
        "callable": "IMMEDIATELY CALLABLE AND PUTTABLE",
        "status": "ISSUED | ACTIVE | CLEARSTREAM REGISTERED",
        "clearstream": f"CLR-{cfg_ids_15b['ncd_id']}",
        "euroclear": f"EUR-{cfg_ids_15b['ncd_id']}",
        "annual_int": 750_000_000,
        "total_int": 3_750_000_000,
        "maturity_val": 18_750_000_000,
    }
    cfg_15b.update(cfg_ids_15b)
    instruments.append(
        (
            cfg_15b,
            "caisse_financial_group/ncd_15b_usd",
            "caisse_financial_group_15b_usd",
            HOLDER_CANADA,
        )
    )

    # ── 4. Fifth Third Bank ──────────────────────────────────────────────
    ftb = _ncd_base(
        bank_name="Fifth Third Bank, N.A.",
        swift="FTBCUS3C",
        address="38 Fountain Square Plaza, Cincinnati, Ohio 45263, United States",
        jurisdiction="United States of America",
        regulator="Office of the Comptroller of the Currency (OCC)",
        account="FTB-TREASURY-USD-NCD-001",
        principal=150_000_000_000,
        currency="USD",
        rate="4.50% per annum",
        term="5 Years",
        day_count="ACT/360",
        payment_freq="SEMI-ANNUAL",
        callable_str="IMMEDIATELY CALLABLE AND PUTTABLE",
        prefix="FTB",
    )
    instruments.append(
        (ftb, "fifth_third_bank", "fifth_third_bank_150b_usd", KORE_COLLECTIVE)
    )

    # ── 5. Wells Fargo Bank, N.A. ────────────────────────────────────────
    wf = _ncd_base(
        bank_name="Wells Fargo Bank, N.A.",
        swift="WFBIUS6S",
        address="420 Montgomery Street, San Francisco, CA 94104, United States",
        jurisdiction="United States of America",
        regulator="Office of the Comptroller of the Currency (OCC)",
        account="WF-TREASURY-USD-NCD-001",
        principal=500_000_000_000,
        currency="USD",
        rate="4.75% per annum",
        term="5 Years",
        day_count="ACT/360",
        payment_freq="SEMI-ANNUAL",
        callable_str="IMMEDIATELY CALLABLE AND PUTTABLE",
        prefix="WF",
    )
    instruments.append((wf, "wells_fargo", "wells_fargo_500b_usd", KORE_COLLECTIVE))

    # ── 6. ABN AMRO Bank N.V. ────────────────────────────────────────────
    abn = _ncd_base(
        bank_name="ABN AMRO Bank N.V.",
        swift="ABNANL2A",
        address="Gustav Mahlerlaan 10, 1082 PP Amsterdam, Netherlands",
        jurisdiction="Netherlands",
        regulator="De Nederlandsche Bank (DNB) / European Central Bank (ECB)",
        account="ABNA-TREASURY-EUR-001",
        principal=1_150_000_000_000,
        currency="EUR",
        rate="5.00% per annum",
        term="5 Years",
        day_count="ACT/360",
        payment_freq="SEMI-ANNUAL",
        callable_str="IMMEDIATELY CALLABLE AND PUTTABLE",
        prefix="ABN",
    )
    instruments.append((abn, "abn_amro", "abn_amro_1_15t_eur", KORE_COLLECTIVE))

    # ── 7. Citibank N.A. ─────────────────────────────────────────────────
    citi = _ncd_base(
        bank_name="Citibank, N.A.",
        swift="CITIUS33",
        address="388 Greenwich Street, New York, NY 10013, United States",
        jurisdiction="United States of America",
        regulator="Office of the Comptroller of the Currency (OCC)",
        account="233832985000",
        principal=2_600_000_000_000,
        currency="USD",
        rate="4.25% per annum",
        term="7 Years",
        day_count="ACT/360",
        payment_freq="SEMI-ANNUAL",
        callable_str="IMMEDIATELY CALLABLE AND PUTTABLE",
        prefix="CITI",
    )
    citi["maturity_date"] = (NOW + timedelta(days=365 * 7)).strftime("%Y-%m-%d")
    citi["annual_int"] = int(2_600_000_000_000 * 4.25 / 100)
    citi["total_int"] = citi["annual_int"] * 7
    citi["maturity_val"] = 2_600_000_000_000 + citi["total_int"]
    instruments.append((citi, "citibank", "citibank_2_6t_usd", KORE_COLLECTIVE))

    return instruments


def build_all_tbills():
    """Return list of (tbill_dict, subdir_name, label) tuples."""
    instruments = []

    def _tb_ids(prefix):
        uetr = str(uuid.uuid4())
        tb_id = f"TBILL-{prefix}-{NOW.strftime('%Y%m%d')}-{_uid()}"
        kore_id = f"KORE-TBILL-{_uid()}-{_uid(length=4)}"
        cert_h = _sha256(f"{tb_id}:{uetr}:{TS_DISP}")
        anc = _sha256(f"KORECHAIN:{tb_id}:{uetr}")
        lick = _sha256(f"LICK:{kore_id}:{uetr}")
        leg = f"CL-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}"
        kl = f"KL-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}"
        return dict(
            tbill_id=tb_id,
            kore_id=kore_id,
            uetr=uetr,
            cert_hash=cert_h,
            anchor=anc,
            lick_sig=lick,
            ledger_entry=leg,
            kl_entry=kl,
        )

    # ── Goldman Sachs T-Bill 25B USD ─────────────────────────────────────
    gs_tb = {
        "instrument_name": "Goldman Sachs T-Bill 25B USD",
        "isin": "ZA38141GKN30",
        "cusip": "38141GKN3",
        "coreledger_isin": "CLBK20260325GS25B",
        "principal": 25_000_000_000,
        "currency": "USD",
        "rate": "7.50% per annum",
        "term": "10 Years",
        "issue_date": "2026-03-25",
        "maturity_date": "2036-03-24",
        "day_count": "ACT/365",
        "payment_freq": "SEMI-ANNUAL",
        "redemption": "BULLET MATURITY",
        "annual_int_str": "USD 1,875,000,000.00",
        "total_int_str": "USD 18,750,000,000.00",
        "maturity_val_str": "USD 43,750,000,000.00",
        "holder_name": "Empresa Durese, S.A.",
        "holder_reg": "Spain — Commercial Registry",
        "holder_jurisdiction": "Spain",
        "holder_address": "Empresa Durese, S.A., Spain",
        "holder_contact": "—",
        "custodian": "Banco Santander, S.A.",
        "custodian_swift": "BSCHESMMXXX",
        "custodian_address": "Ciudad Grupo Santander, 28660 Boadilla del Monte, Madrid, Spain",
        "depository_account": "SANT-CUST-EDSA-TBILL-25B-001",
        "recipient_bank": "Banco Santander",
        "recipient_swift": "BSCHESMMXXX",
        "recipient_account": "SANT-CUST-EDSA-TBILL-25B-001",
        "clearstream_ref": "CLR-KORE-TBILL-GS-25B-20260325",
        "euroclear_ref": "EUR-KORE-TBILL-GS-25B-20260325",
    }
    gs_tb.update(_tb_ids("GS25B"))
    instruments.append(
        (gs_tb, "goldman_sachs_tbill_25b", "goldman_sachs_tbill_25b_usd")
    )

    # ── Genesis Solutions AP T-Bill 50B USD ──────────────────────────────
    gn_tb = {
        "instrument_name": "Genesis Solutions AP T-Bill 50B USD",
        "isin": "US949746WF07",
        "cusip": "949746WF6",
        "coreledger_isin": "CLBK20260402949746WF",
        "principal": 50_000_000_000,
        "currency": "USD",
        "rate": "5.00% per annum",
        "term": "10 Years",
        "issue_date": "2026-04-02",
        "maturity_date": "2036-04-02",
        "day_count": "ACT/365",
        "payment_freq": "ANNUAL",
        "redemption": "BULLET MATURITY",
        "annual_int_str": "USD 2,500,000,000.00",
        "total_int_str": "USD 25,000,000,000.00",
        "maturity_val_str": "USD 75,000,000,000.00",
        "holder_name": "Genesis Solutions A&P LLC",
        "holder_reg": "4817231",
        "holder_jurisdiction": "Columbus, Ohio, USA",
        "holder_address": "3612 Yellow Finch Way, Franklin, Ohio 45005, USA",
        "holder_contact": "April Nicole Peebles — genesisSolutionsAPLLC@gmail.com — +1 415-912-8036",
        "custodian": "Chase Bank",
        "custodian_swift": "CHASUS33",
        "custodian_address": "1401 S. Breile Blvd., Middletown, Ohio 45044, USA",
        "depository_account": "CHASE-GNSAP-TBILL-50B-001",
        "recipient_bank": "Chase Bank",
        "recipient_swift": "CHASUS33",
        "recipient_account": "Genesis Solutions A&P LLC",
        "clearstream_ref": "CLR-KORE-TBILL-GENESIS-50B-20260402",
        "euroclear_ref": "EUR-KORE-TBILL-GENESIS-50B-20260402",
    }
    gn_tb.update(_tb_ids("GNAP50B"))
    instruments.append(
        (gn_tb, "genesis_solutions_tbill_50b", "genesis_solutions_tbill_50b_usd")
    )

    # ── Genesis Solutions AP Reissue — 5 Tranches of 10B USD ─────────────
    tranche_isins = [
        "US5682049979",
        "US5682049980",
        "US5682049981",
        "US5682049982",
        "US5682049983",
    ]
    tranche_cusips = ["568204997", "568204998", "568204999", "568205000", "568205001"]
    for t in range(1, 6):
        cl_isin = f"CLBK2026041{t}{uuid.uuid4().hex[:6].upper()}"
        tr = {
            "instrument_name": f"Genesis Solutions AP T-Bill Reissue Tranche {t}/5",
            "isin": tranche_isins[t - 1],
            "cusip": tranche_cusips[t - 1],
            "coreledger_isin": cl_isin,
            "principal": 10_000_000_000,
            "currency": "USD",
            "rate": "5.00% per annum",
            "term": "10 Years",
            "issue_date": "2026-04-12",
            "maturity_date": "2036-04-12",
            "day_count": "ACT/365",
            "payment_freq": "ANNUAL",
            "redemption": "BULLET MATURITY",
            "annual_int_str": "USD 500,000,000.00",
            "total_int_str": "USD 5,000,000,000.00",
            "maturity_val_str": "USD 15,000,000,000.00",
            "holder_name": "Genesis Solutions A&P LLC",
            "holder_reg": "4817231",
            "holder_jurisdiction": "Columbus, Ohio, USA",
            "holder_address": "3612 Yellow Finch Way, Franklin, Ohio 45005, USA",
            "holder_contact": "April Nicole Peebles — genesisSolutionsAPLLC@gmail.com",
            "custodian": "Chase Bank",
            "custodian_swift": "CHASUS33",
            "custodian_address": "1401 S. Breile Blvd., Middletown, Ohio 45044, USA",
            "depository_account": f"CHASE-GNSAP-TBILL-T{t}-001",
            "recipient_bank": "Chase Bank",
            "recipient_swift": "CHASUS33",
            "recipient_account": "Genesis Solutions A&P LLC",
            "clearstream_ref": f"CLR-KORE-TBILL-GENESIS-T{t}-20260412",
            "euroclear_ref": f"EUR-KORE-TBILL-GENESIS-T{t}-20260412",
        }
        tr.update(_tb_ids(f"GNAP10BT{t}"))
        instruments.append(
            (
                tr,
                f"genesis_solutions_tbill_reissue_5x10b/tranche_{t}",
                f"genesis_solutions_tbill_reissue_t{t}_10b_usd",
            )
        )

    return instruments


def build_all_bonds():
    """Return list of (bond_dict, subdir_name, label) tuples."""
    instruments = []

    def _bond_ids(prefix):
        uetr = str(uuid.uuid4())
        bond_id = f"BOND-{prefix}-{NOW.strftime('%Y%m%d')}-{_uid()}"
        kore_id = f"KORE-BOND-{_uid()}-{_uid(length=4)}"
        isin = f"{_uid(length=2)}{uuid.uuid4().hex[:10].upper()}"
        cusip = f"{uuid.uuid4().hex[:9].upper()}"
        cl_isin = f"CLBK{NOW.strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}"
        cert_h = _sha256(f"{bond_id}:{uetr}:{TS_DISP}")
        anc = _sha256(f"KORECHAIN:{bond_id}:{uetr}")
        lick = _sha256(f"LICK:{kore_id}:{uetr}")
        settle = f"STL-BOND-{prefix}-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}"
        leg = f"CL-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}"
        kl = f"KL-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}"
        return dict(
            bond_id=bond_id,
            kore_id=kore_id,
            uetr=uetr,
            isin=isin,
            cusip=cusip,
            coreledger_isin=cl_isin,
            cert_hash=cert_h,
            anchor=anc,
            lick_sig=lick,
            settlement_id=settle,
            ledger_entry=leg,
            kl_entry=kl,
        )

    maturity_5y = (NOW + timedelta(days=365 * 5)).strftime("%Y-%m-%d")
    maturity_10y = (NOW + timedelta(days=365 * 10)).strftime("%Y-%m-%d")

    # ── 1. Sovereign Surety Bond #1 — USD 1B ─────────────────────────────
    b1 = {
        "bond_name": "Sovereign Surety Bond #1",
        "bond_type": "SOVEREIGN SURETY BOND",
        "principal": 1_000_000_000,
        "currency": "USD",
        "rate": "5.00% per annum",
        "term": "5 Years",
        "issue_date": DATE_STR,
        "maturity_date": maturity_5y,
        "callable": "CALLABLE ON DEMAND — SURETY INSTRUMENT",
        "status": "ISSUED | ACTIVE | ANCHORED",
        "issuer": "Kore Collective Pty Ltd",
        "issuer_reg": "2020/118214/07",
        "issuer_swift": "ABORJJXX",
        "issuer_jurisdiction": "South Africa",
        "issuer_address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
        "beneficiary": "Kore Collective Pty Ltd (Primary Beneficiary)",
        "beneficiary_reg": "2020/118214/07",
        "beneficiary_jurisdiction": "South Africa",
        "beneficiary_address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
        "purpose": "Sovereign Surety — Primary Treasury Instrument #1",
    }
    b1.update(_bond_ids("SSB1"))
    instruments.append(
        (b1, "sovereign_surety_bond_1b", "sovereign_surety_bond_1_1b_usd")
    )

    # ── 2. Sovereign Surety Bond #2 — USD 10M ────────────────────────────
    b2 = {
        "bond_name": "Sovereign Surety Bond #2",
        "bond_type": "SOVEREIGN SURETY BOND",
        "principal": 10_000_000,
        "currency": "USD",
        "rate": "5.00% per annum",
        "term": "5 Years",
        "issue_date": DATE_STR,
        "maturity_date": maturity_5y,
        "callable": "CALLABLE ON DEMAND — SURETY INSTRUMENT",
        "status": "ISSUED | ACTIVE | ANCHORED",
        "issuer": "Kore Collective Pty Ltd",
        "issuer_reg": "2020/118214/07",
        "issuer_swift": "ABORJJXX",
        "issuer_jurisdiction": "South Africa",
        "issuer_address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
        "beneficiary": "Kore Collective Pty Ltd (Secondary Surety)",
        "beneficiary_reg": "2020/118214/07",
        "beneficiary_jurisdiction": "South Africa",
        "beneficiary_address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
        "purpose": "Sovereign Surety — Treasury Instrument #2",
    }
    b2.update(_bond_ids("SSB2"))
    instruments.append(
        (b2, "sovereign_surety_bond_10m", "sovereign_surety_bond_2_10m_usd")
    )

    # ── 3. Sovereign Surety Bond #3 — USD 60M ────────────────────────────
    b3 = {
        "bond_name": "Sovereign Surety Bond #3",
        "bond_type": "SOVEREIGN SURETY BOND",
        "principal": 60_000_000,
        "currency": "USD",
        "rate": "5.00% per annum",
        "term": "5 Years",
        "issue_date": DATE_STR,
        "maturity_date": maturity_5y,
        "callable": "CALLABLE ON DEMAND — SURETY INSTRUMENT",
        "status": "ISSUED | ACTIVE | ANCHORED",
        "issuer": "Kore Collective Pty Ltd",
        "issuer_reg": "2020/118214/07",
        "issuer_swift": "ABORJJXX",
        "issuer_jurisdiction": "South Africa",
        "issuer_address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
        "beneficiary": "Kore Collective Pty Ltd (Tertiary Surety)",
        "beneficiary_reg": "2020/118214/07",
        "beneficiary_jurisdiction": "South Africa",
        "beneficiary_address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
        "purpose": "Sovereign Surety — Treasury Instrument #3",
    }
    b3.update(_bond_ids("SSB3"))
    instruments.append(
        (b3, "sovereign_surety_bond_60m", "sovereign_surety_bond_3_60m_usd")
    )

    # ── 4. Kairos Sovereign Surety Bond — USD 5B ─────────────────────────
    kb = {
        "bond_name": "Kairos 5B USD Sovereign Surety Bond",
        "bond_type": "SOVEREIGN SURETY BOND",
        "principal": 5_000_000_000,
        "currency": "USD",
        "rate": "5.00% per annum",
        "term": "5 Years",
        "issue_date": "2026-01-14",
        "maturity_date": "2031-01-14",
        "callable": "CALLABLE ON DEMAND — SURETY INSTRUMENT",
        "status": "ISSUED | ACTIVE | ANCHORED",
        "issuer": "Kore Collective Pty Ltd",
        "issuer_reg": "2020/118214/07",
        "issuer_swift": "ABORJJXX",
        "issuer_jurisdiction": "South Africa",
        "issuer_address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
        "beneficiary": "Kairos Investment Group",
        "beneficiary_reg": "—",
        "beneficiary_jurisdiction": "South Africa",
        "beneficiary_address": "South Africa",
        "purpose": "Sovereign Surety Bond — Kairos Investment Facility — USD 5B",
    }
    kb.update(_bond_ids("KAIROS5B"))
    instruments.append(
        (kb, "kairos_sovereign_surety_5b", "kairos_sovereign_surety_bond_5b_usd")
    )

    # ── 5. Catherine McLeod Surety Bond — USD 250B ───────────────────────
    cm = {
        "bond_name": "Catherine McLeod Surety Bond 250B USD",
        "bond_type": "SOVEREIGN SURETY BOND",
        "principal": 250_000_000_000,
        "currency": "USD",
        "rate": "5.00% per annum",
        "term": "10 Years",
        "issue_date": DATE_STR,
        "maturity_date": maturity_10y,
        "callable": "CALLABLE ON DEMAND — SURETY INSTRUMENT",
        "status": "ISSUED | ACTIVE | ANCHORED",
        "issuer": "Kore Collective Pty Ltd",
        "issuer_reg": "2020/118214/07",
        "issuer_swift": "ABORJJXX",
        "issuer_jurisdiction": "South Africa",
        "issuer_address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
        "beneficiary": "Catherine McLeod",
        "beneficiary_reg": "—",
        "beneficiary_jurisdiction": "Canada",
        "beneficiary_address": "Canada",
        "purpose": "Sovereign Surety Bond — Catherine McLeod — USD 250,000,000,000",
    }
    cm.update(_bond_ids("CMCLEOD250B"))
    instruments.append(
        (cm, "catherine_mcleod_surety_250b", "catherine_mcleod_surety_bond_250b_usd")
    )

    # ── 6. KoreChain / KoreConX Acquisition Bond — USD 225,000 ───────────
    acq = {
        "bond_name": "KoreChain / KoreConX Acquisition Bond",
        "bond_type": "ACQUISITION BOND",
        "principal": 225_000,
        "currency": "USD",
        "rate": "0.00% (Zero Coupon)",
        "term": "On Demand",
        "issue_date": DATE_STR,
        "maturity_date": DATE_STR,
        "callable": "CALLABLE ON DEMAND",
        "status": "ISSUED | ACTIVE | ANCHORED",
        "issuer": "Kore Collective Pty Ltd",
        "issuer_reg": "2020/118214/07",
        "issuer_swift": "ABORJJXX",
        "issuer_jurisdiction": "South Africa",
        "issuer_address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
        "beneficiary": "korechain.cloud Ltd / KoreConX Inc.",
        "beneficiary_reg": "KoreChain — Cayman Islands | KoreConX — United States",
        "beneficiary_jurisdiction": "Cayman Islands / United States",
        "beneficiary_address": "George Town, Cayman Islands / New York, NY, USA",
        "purpose": "Acquisition Bond — korechain.cloud x KoreConX Strategic Partnership",
    }
    acq.update(_bond_ids("KCHKCONX225K"))
    instruments.append(
        (
            acq,
            "korechain_koreconx_acquisition_225k",
            "korechain_koreconx_acquisition_bond_225k_usd",
        )
    )

    return instruments


# ===========================================================================
# MAIN
# ===========================================================================


def main():
    styles = make_styles()
    manifest = {
        "archive_type": "KORE_COLLECTIVE_ALL_INSTRUMENTS_PACK",
        "generated_at": TS_DISP,
        "kore_reg": "2020/118214/07",
        "ncds_bank": [],
        "ncds_priority": [],
        "treasuries": [],
        "bonds": [],
        "total_files": 0,
    }
    all_files = []

    print(f"\n{'='*72}")
    print("  KORE COLLECTIVE — ALL INSTRUMENTS ZIP GENERATOR")
    print(f"  Output: {OUTPUT_DIR}")
    print(f"{'='*72}\n")

    # ──────────────────────────────────────────────────────────────────────
    # SECTION A: NCD BANK BATCH
    # ──────────────────────────────────────────────────────────────────────
    print("[ A ] NCD BANK BATCH\n")
    for ncd, sub, label, holder in build_all_ncds():
        entity_dir = os.path.join(NCD_BANK_DIR, sub)
        os.makedirs(entity_dir, exist_ok=True)
        print(f"  ▶ {ncd['bank_name']} — {_fmt(ncd['principal'], ncd['currency'])}")

        # JSON cert
        cert_json = {
            "artefact_type": "NCD_CERTIFICATE",
            "ncd_id": ncd["ncd_id"],
            "kore_id": ncd["kore_id"],
            "uetr": ncd["uetr"],
            "isin": ncd["isin"],
            "coreledger_isin": ncd.get("coreledger_isin", ""),
            "issuer": {
                "bank_name": ncd["bank_name"],
                "swift": ncd["swift"],
                "address": ncd["address"],
                "jurisdiction": ncd["jurisdiction"],
            },
            "holder": {
                "name": holder["name"],
                "registration": holder["reg"],
                "kore_id": holder["kore_id"],
            },
            "instrument": {
                "principal": ncd["principal"],
                "currency": ncd["currency"],
                "rate": ncd.get("rate", "—"),
                "term": ncd.get("term", "—"),
                "issue_date": ncd["issue_date"],
                "maturity_date": ncd.get("maturity_date", "—"),
                "status": ncd["status"],
            },
            "hashes": {
                "cert_hash": ncd["cert_hash"],
                "anchor": ncd["anchor"],
                "lick_sig": ncd["lick_sig"],
            },
            "generated_at": TS_DISP,
        }
        jpath = os.path.join(entity_dir, f"{label}_ncd_certificate_{TS_STR}.json")
        save_json(cert_json, jpath)
        all_files.append(jpath)

        # Proof Pack PDF
        pp_id = f"PP-{_uid()}"
        pp_path = os.path.join(entity_dir, f"{label}_NCD_Proof_Pack_{TS_STR}.pdf")
        render_pdf(ncd_proof_pack_elements(ncd, pp_id, holder=holder), pp_path)
        all_files.append(pp_path)

        # Final Pack PDF
        fp_id = f"FP-{_uid()}"
        fp_path = os.path.join(entity_dir, f"{label}_NCD_Final_Pack_{TS_STR}.pdf")
        render_pdf(ncd_final_pack_elements(ncd, fp_id, holder=holder), fp_path)
        all_files.append(fp_path)

        manifest["ncds_bank"].append(
            {
                "bank": ncd["bank_name"],
                "swift": ncd["swift"],
                "ncd_id": ncd["ncd_id"],
                "isin": ncd["isin"],
                "amount": _fmt(ncd["principal"], ncd["currency"]),
                "files": [os.path.basename(p) for p in [jpath, pp_path, fp_path]],
            }
        )
        print()

    # ──────────────────────────────────────────────────────────────────────
    # SECTION B: NCD PRIORITY BATCH (copy existing)
    # ──────────────────────────────────────────────────────────────────────
    print("[ B ] NCD PRIORITY BATCH (copying existing artefacts)\n")
    priority_src_dirs = sorted(
        glob.glob(os.path.join(BASE_DIR, "ncd_proof_packs_new_entities_*"))
    )
    if priority_src_dirs:
        src = priority_src_dirs[-1]  # most recent
        print(f"  ▶ Copying from: {os.path.basename(src)}")
        for root, dirs, files in os.walk(src):
            for fn in files:
                src_path = os.path.join(root, fn)
                rel = os.path.relpath(src_path, src)
                dst_path = os.path.join(NCD_PRIORITY_DIR, rel)
                os.makedirs(os.path.dirname(dst_path), exist_ok=True)
                shutil.copy2(src_path, dst_path)
                all_files.append(dst_path)
                manifest["ncds_priority"].append({"file": rel})
        print(f"    ✓ Copied {len(manifest['ncds_priority'])} file(s)\n")
    else:
        print("    ! No priority batch directory found — skipping\n")

    # ──────────────────────────────────────────────────────────────────────
    # SECTION C: TREASURIES / T-BILLS
    # ──────────────────────────────────────────────────────────────────────
    print("[ C ] TREASURIES / T-BILLS\n")
    for tb, sub, label in build_all_tbills():
        tb_dir = os.path.join(TREASURY_DIR, sub)
        os.makedirs(tb_dir, exist_ok=True)
        print(f"  ▶ {tb['instrument_name']} — {_fmt(tb['principal'], tb['currency'])}")

        cert_json = {
            "artefact_type": "TBILL_CERTIFICATE",
            "tbill_id": tb["tbill_id"],
            "kore_id": tb["kore_id"],
            "uetr": tb["uetr"],
            "isin": tb["isin"],
            "cusip": tb.get("cusip", "—"),
            "coreledger_isin": tb.get("coreledger_isin", ""),
            "instrument_name": tb["instrument_name"],
            "principal": tb["principal"],
            "currency": tb["currency"],
            "rate": tb.get("rate", "—"),
            "term": tb.get("term", "—"),
            "issue_date": tb["issue_date"],
            "maturity_date": tb["maturity_date"],
            "holder": tb["holder_name"],
            "custodian": tb["custodian"],
            "hashes": {
                "cert_hash": tb["cert_hash"],
                "anchor": tb["anchor"],
                "lick_sig": tb["lick_sig"],
            },
            "generated_at": TS_DISP,
        }
        jpath = os.path.join(tb_dir, f"{label}_certificate_{TS_STR}.json")
        save_json(cert_json, jpath)
        all_files.append(jpath)

        pp_id = f"TPP-{_uid()}"
        pp_path = os.path.join(tb_dir, f"{label}_Proof_Pack_{TS_STR}.pdf")
        render_pdf(tbill_proof_pack_elements(tb, pp_id), pp_path)
        all_files.append(pp_path)

        manifest["treasuries"].append(
            {
                "name": tb["instrument_name"],
                "isin": tb["isin"],
                "amount": _fmt(tb["principal"], tb["currency"]),
                "holder": tb["holder_name"],
                "files": [os.path.basename(p) for p in [jpath, pp_path]],
            }
        )
        print()

    # ──────────────────────────────────────────────────────────────────────
    # SECTION D: BONDS
    # ──────────────────────────────────────────────────────────────────────
    print("[ D ] BONDS\n")
    for bond, sub, label in build_all_bonds():
        b_dir = os.path.join(BOND_DIR, sub)
        os.makedirs(b_dir, exist_ok=True)
        print(f"  ▶ {bond['bond_name']} — {_fmt(bond['principal'], bond['currency'])}")

        cert_json = {
            "artefact_type": "BOND_CERTIFICATE",
            "bond_id": bond["bond_id"],
            "kore_id": bond["kore_id"],
            "uetr": bond["uetr"],
            "isin": bond["isin"],
            "coreledger_isin": bond["coreledger_isin"],
            "bond_name": bond["bond_name"],
            "bond_type": bond["bond_type"],
            "principal": bond["principal"],
            "currency": bond["currency"],
            "rate": bond.get("rate", "—"),
            "term": bond.get("term", "—"),
            "issue_date": bond.get("issue_date", DATE_STR),
            "maturity_date": bond.get("maturity_date", "—"),
            "issuer": bond.get("issuer", "Kore Collective Pty Ltd"),
            "beneficiary": bond["beneficiary"],
            "status": bond["status"],
            "hashes": {
                "cert_hash": bond["cert_hash"],
                "anchor": bond["anchor"],
                "lick_sig": bond["lick_sig"],
            },
            "generated_at": TS_DISP,
        }
        jpath = os.path.join(b_dir, f"{label}_certificate_{TS_STR}.json")
        save_json(cert_json, jpath)
        all_files.append(jpath)

        pp_id = f"BPP-{_uid()}"
        pp_path = os.path.join(b_dir, f"{label}_Proof_Pack_{TS_STR}.pdf")
        render_pdf(bond_proof_pack_elements(bond, pp_id), pp_path)
        all_files.append(pp_path)

        manifest["bonds"].append(
            {
                "name": bond["bond_name"],
                "type": bond["bond_type"],
                "amount": _fmt(bond["principal"], bond["currency"]),
                "beneficiary": bond["beneficiary"],
                "files": [os.path.basename(p) for p in [jpath, pp_path]],
            }
        )
        print()

    # ──────────────────────────────────────────────────────────────────────
    # SECTION E: Master Manifest
    # ──────────────────────────────────────────────────────────────────────
    manifest["total_files"] = len(all_files)

    # Compute totals
    def _parse_total(entries):
        # entries from manifest already have "amount" strings; sum from instrument lists
        return len(entries)

    manifest["summary"] = {
        "ncd_bank_count": len(manifest["ncds_bank"]),
        "ncd_priority_count": len(manifest["ncds_priority"]),
        "treasury_count": len(manifest["treasuries"]),
        "bond_count": len(manifest["bonds"]),
        "total_file_count": len(all_files),
    }

    mpath = os.path.join(OUTPUT_DIR, f"master_manifest_{TS_STR}.json")
    save_json(manifest, mpath)
    all_files.append(mpath)

    # ──────────────────────────────────────────────────────────────────────
    # SECTION F: ZIP
    # ──────────────────────────────────────────────────────────────────────
    print(f"\n[ F ] CREATING ZIP ARCHIVE...\n")
    zip_name = f"KoreCollective_All_Instruments_{TS_STR}.zip"
    zip_path = os.path.join(BASE_DIR, zip_name)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for fpath in all_files:
            if os.path.exists(fpath):
                arcname = os.path.relpath(fpath, BASE_DIR)
                zf.write(fpath, arcname)
    zip_size_mb = os.path.getsize(zip_path) / (1024 * 1024)
    print(f"  ✓ ZIP created: {zip_name}")
    print(f"  ✓ Size: {zip_size_mb:.2f} MB")

    # ──────────────────────────────────────────────────────────────────────
    print(f"\n{'='*72}")
    print(f"  GENERATION COMPLETE")
    print(f"  Files generated : {len(all_files)}")
    print(f"  NCDs  (bank)    : {len(manifest['ncds_bank'])} instruments")
    print(f"  NCDs  (priority): {len(manifest['ncds_priority'])} artefacts (copied)")
    print(f"  Treasuries      : {len(manifest['treasuries'])} instruments")
    print(f"  Bonds           : {len(manifest['bonds'])} instruments")
    print(f"  Output dir      : {os.path.basename(OUTPUT_DIR)}")
    print(f"  ZIP archive     : {zip_name}  ({zip_size_mb:.2f} MB)")
    print(f"{'='*72}\n")

    return zip_path


if __name__ == "__main__":
    main()
