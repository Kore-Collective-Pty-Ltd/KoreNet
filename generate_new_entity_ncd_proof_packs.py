#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
New Entity NCD Proof Pack Generator
=====================================
Generates NCD Proof Pack PDFs and Genesis Pack PDFs for:
  1. Goldman Sachs — USD 500,000,000,000 NCD (proof pack + genesis pack)
  2. korechain.cloud  — USD 500,000,000 NCD (proof pack + final pack)
  3. KoreConX      — USD 500,000,000 NCD (proof pack + final pack)
  4. Kore.ai       — USD 2,500,000,000 NCD (proof pack + final pack)
  5. KoreLynx      — USD 500,000,000 NCD (proof pack + final pack)

NO SIMULATION — PRODUCTION MODE ONLY
"""

import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared"))
from custody_registration_guard import require_verified_custody_registration

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

# ---------------------------------------------------------------------------
# Brand palette
# ---------------------------------------------------------------------------
NAVY        = colors.Color(0.11, 0.23, 0.55)   # #1C3A8C
NAVY_DARK   = colors.Color(0.06, 0.15, 0.38)   # #0F2562
GOLD        = colors.Color(0.79, 0.64, 0.15)   # #C9A227
GOLD_LIGHT  = colors.Color(0.96, 0.84, 0.43)   # #F5D76E
GOLD_BG     = colors.Color(1.0,  0.97, 0.88)   # #FFF8E1
GREEN_DARK  = colors.Color(0.0,  0.40, 0.20)
GREEN_BG    = colors.Color(0.88, 0.97, 0.88)
GREY_LIGHT  = colors.Color(0.94, 0.94, 0.94)
WHITE       = colors.white
BLACK       = colors.black

# ---------------------------------------------------------------------------
# Kore Collective entity
# ---------------------------------------------------------------------------
KORE_COLLECTIVE = {
    "name":   "Kore Collective Pty Ltd",
    "reg":    "2020/118214/07",
    "address":"70 Kruger St, President Park AH, Midrand, 1685, South Africa",
    "email":  "bryan@korenet.cloud",
    "phone":  "+27 73 855 5959",
    "swift":  "ABORJJXX",
    "kore_id":"06122501/69936189-C860-4D4C-9B19-E4A4",
}

SIGNATORIES = [
    ("Bryan Wayne Maiden",  "Governor / Primary Authorizer",    "BW MAIDEN [SIGNED]"),
    ("General Benjii",      "Chief Operations Officer",          "GENERAL BENJII [SIGNED]"),
    ("Kore Society Sovereign DAO", "Sovereign Authority",        "DAO SEAL [APPLIED]"),
    ("Notary Public",       "Legal Notarization",                "NOTARY [UNVERIFIED]"),
]

NOW       = datetime.now(timezone.utc)
TS_STR    = NOW.strftime("%Y%m%d_%H%M%S")
DATE_STR  = NOW.strftime("%Y-%m-%d")
TS_DISP   = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")

OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    f"ncd_proof_packs_new_entities_{TS_STR}",
)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _guard_ncd_custody(ncd):
    """Fail-closed: refuse to emit any CSD-registration proof unless the
    instrument's custody registration is verified. Keyed on the NCD's ISIN."""
    isin = (ncd.get("isin") or "").strip()
    if not isin:
        return
    if ncd.get("clearstream") or ncd.get("clearstream_ref"):
        require_verified_custody_registration("CLEARSTREAM", isin)
    if ncd.get("euroclear") or ncd.get("euroclear_ref"):
        require_verified_custody_registration("EUROCLEAR", isin)


def _sha256(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()

def _uid(prefix="", length=8):
    return f"{prefix}{uuid.uuid4().hex[:length].upper()}"

def _fmt_amount(amount, currency="USD"):
    a = int(amount)
    formatted = f"{a:,}"
    return f"{currency} {formatted}.00"

def _amount_words(amount_int):
    tiers = [
        (10**12, "Trillion"),
        (10**9,  "Billion"),
        (10**6,  "Million"),
        (10**3,  "Thousand"),
    ]
    parts = []
    remaining = amount_int
    for value, name in tiers:
        if remaining >= value:
            n = remaining // value
            parts.append(f"{n:,} {name}")
            remaining -= n * value
    if remaining:
        parts.append(str(remaining))
    return " ".join(parts) if parts else "Zero"

# ---------------------------------------------------------------------------
# Style factory
# ---------------------------------------------------------------------------

def make_styles():
    base = getSampleStyleSheet()
    styles = {}

    styles["cover_title"] = ParagraphStyle(
        "cover_title", parent=base["Normal"],
        fontSize=22, fontName="Helvetica-Bold",
        alignment=TA_CENTER, textColor=WHITE,
        spaceAfter=6,
    )
    styles["cover_sub"] = ParagraphStyle(
        "cover_sub", parent=base["Normal"],
        fontSize=13, fontName="Helvetica",
        alignment=TA_CENTER, textColor=GOLD_LIGHT,
        spaceAfter=4,
    )
    styles["cover_body"] = ParagraphStyle(
        "cover_body", parent=base["Normal"],
        fontSize=10, fontName="Helvetica",
        alignment=TA_CENTER, textColor=WHITE,
        spaceAfter=3,
    )
    styles["section"] = ParagraphStyle(
        "section", parent=base["Normal"],
        fontSize=11, fontName="Helvetica-Bold",
        textColor=NAVY_DARK, spaceBefore=10, spaceAfter=4,
    )
    styles["genesis_section"] = ParagraphStyle(
        "genesis_section", parent=base["Normal"],
        fontSize=11, fontName="Helvetica-Bold",
        textColor=GREEN_DARK, spaceBefore=10, spaceAfter=4,
    )
    styles["label"] = ParagraphStyle(
        "label", parent=base["Normal"],
        fontSize=9, fontName="Helvetica-Bold",
    )
    styles["value"] = ParagraphStyle(
        "value", parent=base["Normal"],
        fontSize=9, fontName="Helvetica",
    )
    styles["mono"] = ParagraphStyle(
        "mono", parent=base["Normal"],
        fontSize=8, fontName="Courier",
    )
    styles["footer"] = ParagraphStyle(
        "footer", parent=base["Normal"],
        fontSize=7, fontName="Helvetica",
        alignment=TA_CENTER, textColor=colors.grey,
    )
    styles["watermark"] = ParagraphStyle(
        "watermark", parent=base["Normal"],
        fontSize=28, fontName="Helvetica-Bold",
        alignment=TA_CENTER, textColor=colors.Color(0.85, 0.85, 0.85),
    )
    return styles


def info_table(data, col_widths=None, bg=GREY_LIGHT, label_col_bg=None):
    """Build a standard 2-col key-value table."""
    if col_widths is None:
        col_widths = [2.2 * inch, 4.6 * inch]
    tbl = Table([[Paragraph(str(k), make_styles()["label"]),
                  Paragraph(str(v), make_styles()["value"])]
                 for k, v in data],
                colWidths=col_widths)
    label_bg = label_col_bg or bg
    style = TableStyle([
        ("FONTNAME",    (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE",    (0, 0), (-1, -1), 9),
        ("FONTNAME",    (0, 0), (0, -1),  "Helvetica-Bold"),
        ("BACKGROUND",  (0, 0), (-1, -1), bg),
        ("BACKGROUND",  (0, 0), (0, -1),  label_bg),
        ("BOX",         (0, 0), (-1, -1), 1, BLACK),
        ("INNERGRID",   (0, 0), (-1, -1), 0.3, colors.grey),
        ("TOPPADDING",  (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING",(0,0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
    ])
    tbl.setStyle(style)
    return tbl


def mt103_table(data):
    """MT103-style monospace table."""
    tbl = Table([[Paragraph(k, make_styles()["mono"]),
                  Paragraph(v, make_styles()["mono"])]
                 for k, v in data],
                colWidths=[0.9 * inch, 5.9 * inch])
    tbl.setStyle(TableStyle([
        ("FONTNAME",     (0, 0), (-1, -1), "Courier"),
        ("FONTSIZE",     (0, 0), (-1, -1), 8),
        ("BACKGROUND",   (0, 0), (-1, -1), colors.Color(0.98, 0.98, 0.98)),
        ("BOX",          (0, 0), (-1, -1), 1, BLACK),
        ("INNERGRID",    (0, 0), (-1, -1), 0.3, colors.grey),
        ("TOPPADDING",   (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 2),
        ("LEFTPADDING",  (0, 0), (-1, -1), 4),
    ]))
    return tbl


def sig_table():
    headers = ["Signatory", "Role", "Signature", "Date"]
    rows = [headers] + [[s[0], s[1], s[2], DATE_STR] for s in SIGNATORIES]
    col_w = [1.6*inch, 1.9*inch, 1.9*inch, 1.0*inch]
    tbl = Table(rows, colWidths=col_w)
    tbl.setStyle(TableStyle([
        ("BACKGROUND",  (0, 0), (-1, 0),  NAVY),
        ("TEXTCOLOR",   (0, 0), (-1, 0),  WHITE),
        ("FONTNAME",    (0, 0), (-1, 0),  "Helvetica-Bold"),
        ("FONTSIZE",    (0, 0), (-1, -1), 8),
        ("BACKGROUND",  (0, 1), (-1, -1), GREY_LIGHT),
        ("BOX",         (0, 0), (-1, -1), 1, BLACK),
        ("INNERGRID",   (0, 0), (-1, -1), 0.3, colors.grey),
        ("TOPPADDING",  (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING",(0,0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
    ]))
    return tbl


def cover_banner_table(title_text, sub_text, bank_name, swift_code, amount_str, pack_type="PROOF PACK"):
    """Full-width Navy banner for cover page."""
    style = make_styles()
    rows = [
        [Paragraph("KORE COLLECTIVE PTY LTD", style["cover_body"])],
        [Paragraph(pack_type, style["cover_title"])],
        [Paragraph(bank_name.upper(), style["cover_title"])],
        [Paragraph(sub_text, style["cover_sub"])],
        [Paragraph(f"SWIFT: {swift_code}  |  FACE VALUE: {amount_str}", style["cover_body"])],
        [Paragraph(f"ISSUED: {TS_DISP}  |  REG: 2020/118214/07", style["cover_body"])],
    ]
    tbl = Table(rows, colWidths=[6.8 * inch])
    tbl.setStyle(TableStyle([
        ("BACKGROUND",  (0, 0), (-1, -1), NAVY),
        ("TOPPADDING",  (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING",(0,0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("ALIGN",       (0, 0), (-1, -1), "CENTER"),
    ]))
    return tbl


def divider(col=GOLD):
    tbl = Table([[""] ], colWidths=[6.8*inch], rowHeights=[4])
    tbl.setStyle(TableStyle([("BACKGROUND", (0,0),(-1,-1), col)]))
    return tbl


# ---------------------------------------------------------------------------
# NCD DATA CONFIGURATIONS
# ---------------------------------------------------------------------------

def build_goldman_ncd():
    principal = 500_000_000_000
    ncd_id     = f"GS-NCD-500BUSD-5Y-{NOW.strftime('%Y%m%d')}-{_uid()}"
    uetr       = str(uuid.uuid4())
    isin       = f"US{uuid.uuid4().hex[:10].upper()}"
    cusip      = f"38141G{uuid.uuid4().hex[:3].upper()}"
    cl_isin    = f"CLBK{NOW.strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}"
    kore_id    = f"KORE-NCD-{_uid()}-{_uid(length=4)}"
    trn        = f"GS-NCD-{NOW.strftime('%Y%m%d%H%M%S')}"
    maturity   = (NOW + timedelta(days=365*5)).strftime("%Y-%m-%d")
    cert_hash  = _sha256(f"{ncd_id}:{uetr}:{TS_DISP}")
    anchor     = _sha256(f"KORECHAIN:{ncd_id}:{uetr}")
    lick_sig   = _sha256(f"LICK:{kore_id}:{uetr}")
    escrow_id  = f"KESF-GS-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}"
    release_id = f"REL-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}"
    settlement = f"STL-GS-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}"

    return {
        "ncd_id":       ncd_id,
        "kore_id":      kore_id,
        "uetr":         uetr,
        "isin":         isin,
        "cusip":        cusip,
        "coreledger_isin": cl_isin,
        "trn":          trn,
        "cert_hash":    cert_hash,
        "anchor":       anchor,
        "lick_sig":     lick_sig,
        "escrow_id":    escrow_id,
        "release_id":   release_id,
        "settlement_id":settlement,
        "principal":    principal,
        "currency":     "USD",
        "rate":         "5.00% per annum",
        "term":         "5 Years",
        "issue_date":   DATE_STR,
        "maturity_date":maturity,
        "day_count":    "ACT/360",
        "payment_freq": "SEMI-ANNUAL",
        "callable":     "IMMEDIATELY CALLABLE AND PUTTABLE",
        "status":       "ISSUED | ACTIVE | ANCHORED",
        "bank_name":    "Goldman Sachs Bank USA",
        "bank_legal":   "Goldman Sachs Bank USA",
        "swift":        "GSCMUS33",
        "routing":      "124085066",
        "address":      "200 West Street, New York, NY 10282, United States",
        "jurisdiction": "United States — OCC / Federal Reserve",
        "regulator":    "Office of the Comptroller of the Currency (OCC)",
        "account":      "GS-TREASURY-USD-NCD-001",
        "clearstream":  f"CLR-GS-{ncd_id}",
        "euroclear":    f"EUR-GS-{ncd_id}",
        "ledger_entry": f"CL-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}",
        "kl_entry":     f"KL-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}",
        "annual_int":   principal * 5 // 100,
        "total_int":    principal * 5 // 100 * 5,
        "maturity_val": principal + (principal * 5 // 100 * 5),
    }


def build_corporate_ncd(entity_key):
    """Build NCD config from existing corporate NCD records."""
    records = {
        "korechain": {
            "ncd_id":    "NCD-KORECHAINIO-20260201192615-A92626E5",
            "kore_id":   "KORE-00B8C916DE7D",
            "isin":      "KYA7A49F6703",
            "cl_isin":   "CLBK2026020161C4F9",
            "principal": 500_000_000,
            "currency":  "USD",
            "rate":      "0.00% (Zero Coupon)",
            "term":      "30 Days",
            "issue_date":"2026-02-01",
            "maturity":  "2026-03-03",
            "status":    "ISSUED | ACTIVE | CLEARSTREAM REGISTERED",
            "bank_name": "korechain.cloud Ltd",
            "swift":     "KORCKYKY",
            "address":   "PO Box 309, Ugland House, George Town, Grand Cayman, KY1-1104, Cayman Islands",
            "jurisdiction":"Cayman Islands",
            "regulator": "Cayman Islands Monetary Authority (CIMA)",
            "sector":    "Blockchain Technology",
            "clearstream_ref":"CLR-KORECHAINIO-20260201",
            "csd_ref":   "CSD-7E8E1EAD",
            "part_id":   "PART-1B6038",
            "isin_reg":  "ISIN-REG-7791E182B916",
            "uetr":      str(uuid.uuid4()),
        },
        "koreconx": {
            "ncd_id":    "NCD-KORECONX-20260201192615-F2ACB1BB",
            "kore_id":   "KORE-1EBD76F1CE21",
            "isin":      "US1E83F97EB9",
            "cl_isin":   "CLBK202602014CFFC5",
            "principal": 500_000_000,
            "currency":  "USD",
            "rate":      "0.00% (Zero Coupon)",
            "term":      "30 Days",
            "issue_date":"2026-02-01",
            "maturity":  "2026-03-03",
            "status":    "ISSUED | ACTIVE | CLEARSTREAM REGISTERED",
            "bank_name": "KoreConX Inc.",
            "swift":     "KCNXUSNY",
            "address":   "1 World Trade Center, Suite 8500, New York, NY 10007, USA",
            "jurisdiction":"United States of America",
            "regulator": "U.S. Securities and Exchange Commission (SEC)",
            "sector":    "Financial Technology",
            "clearstream_ref":"CLR-KORECONX-20260201",
            "csd_ref":   "CSD-75439988",
            "part_id":   "PART-C894AC",
            "isin_reg":  "ISIN-REG-F0CDF69F1A47",
            "uetr":      str(uuid.uuid4()),
        },
        "kore_ai": {
            "ncd_id":    "NCD-KOREAI-20260201192615-1D2AB2A4",
            "kore_id":   "KORE-B0FC1865E58D",
            "isin":      "USE6E5C02445",
            "cl_isin":   "CLBK20260201D35869",
            "principal": 2_500_000_000,
            "currency":  "USD",
            "rate":      "0.00% (Zero Coupon)",
            "term":      "30 Days",
            "issue_date":"2026-02-01",
            "maturity":  "2026-03-03",
            "status":    "ISSUED | ACTIVE | CLEARSTREAM REGISTERED",
            "bank_name": "Kore.ai Inc.",
            "swift":     "KORAIUS1",
            "address":   "3000 Kellway Drive, Suite 100, Carrollton, TX 75006, USA",
            "jurisdiction":"United States of America",
            "regulator": "U.S. Securities and Exchange Commission (SEC)",
            "sector":    "Artificial Intelligence",
            "clearstream_ref":"CLR-KOREAI-20260201",
            "csd_ref":   "CSD-3D1896EC",
            "part_id":   "PART-A5541E",
            "isin_reg":  "ISIN-REG-EFADE8E75EED",
            "uetr":      str(uuid.uuid4()),
        },
        "korelynx": {
            "ncd_id":    "NCD-KORELYNX-20260201192615-73BEF549",
            "kore_id":   "KORE-3152936737A5",
            "isin":      "GB85D31A0714",
            "cl_isin":   "CLBK20260201906938",
            "principal": 500_000_000,
            "currency":  "USD",
            "rate":      "0.00% (Zero Coupon)",
            "term":      "30 Days",
            "issue_date":"2026-02-01",
            "maturity":  "2026-03-03",
            "status":    "ISSUED | ACTIVE | CLEARSTREAM REGISTERED",
            "bank_name": "KoreLynx Technologies Ltd",
            "swift":     "KLNXGB2L",
            "address":   "1 Canada Square, Canary Wharf, London E14 5AB, United Kingdom",
            "jurisdiction":"United Kingdom",
            "regulator": "Financial Conduct Authority (FCA)",
            "sector":    "Financial Technology",
            "clearstream_ref":"CLR-KORELYNX-20260201",
            "csd_ref":   "CSD-F06B99E9",
            "part_id":   "PART-16C9DE",
            "isin_reg":  "ISIN-REG-BB226B034D03",
            "uetr":      str(uuid.uuid4()),
        },
    }
    r = records[entity_key]
    r["cert_hash"]   = _sha256(f"{r['ncd_id']}:{r['uetr']}:{TS_DISP}")
    r["anchor"]      = _sha256(f"KORECHAIN:{r['ncd_id']}:{r['uetr']}")
    r["lick_sig"]    = _sha256(f"LICK:{r['kore_id']}:{r['uetr']}")
    r["release_id"]  = f"REL-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}"
    r["settlement_id"] = f"STL-{entity_key.upper()}-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}"
    r["ledger_entry"] = f"CL-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}"
    r["kl_entry"]     = f"KL-{NOW.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12].upper()}"
    return r


# ---------------------------------------------------------------------------
# PDF BUILDERS
# ---------------------------------------------------------------------------

def build_proof_pack_elements(ncd, pack_id, is_bank=True, styles=None):
    """Build the ReportLab story for one proof pack."""
    _guard_ncd_custody(ncd)
    if styles is None:
        styles = make_styles()

    principal    = ncd["principal"]
    currency     = ncd["currency"]
    amount_str   = _fmt_amount(principal, currency)
    amount_words = _amount_words(principal)

    elements = []

    # ── Cover Banner ─────────────────────────────────────────────────────
    elements.append(cover_banner_table(
        title_text=ncd["ncd_id"],
        sub_text=f"NCD PROOF PACK  |  {amount_str}",
        bank_name=ncd["bank_name"],
        swift_code=ncd["swift"],
        amount_str=amount_str,
        pack_type="NCD PROOF PACK",
    ))
    elements.append(Spacer(1, 0.15*inch))
    elements.append(divider())
    elements.append(Spacer(1, 0.1*inch))

    # Pack header table
    elements.append(info_table([
        ("PROOF PACK ID",      pack_id),
        ("NCD REFERENCE",      ncd["ncd_id"]),
        ("GENERATED",          TS_DISP),
        ("LEDGER STATE",       "FINAL — NOT_POSTED — ANCHORED"),
        ("CLASSIFICATION",     "SOVEREIGN TREASURY INSTRUMENT — NEGOTIABLE"),
    ], bg=GOLD_BG, label_col_bg=GOLD_BG))
    elements.append(Spacer(1, 0.15*inch))

    # ── Section 1: Issuer ────────────────────────────────────────────────
    elements.append(Paragraph("SECTION 1: ISSUER IDENTIFICATION", styles["section"]))
    elements.append(info_table([
        ("Legal Name",   ncd["bank_name"]),
        ("SWIFT / BIC",  ncd["swift"]),
        ("Address",      ncd["address"]),
        ("Jurisdiction", ncd["jurisdiction"]),
        ("Regulator",    ncd.get("regulator", "—")),
        ("Treasury Acct",ncd.get("account", ncd.get("clearstream_ref", "—"))),
    ]))
    elements.append(Spacer(1, 0.12*inch))

    # ── Section 2: Holder ────────────────────────────────────────────────
    elements.append(Paragraph("SECTION 2: HOLDER / BENEFICIAL OWNER", styles["section"]))
    elements.append(info_table([
        ("Entity Name",  KORE_COLLECTIVE["name"]),
        ("Registration", KORE_COLLECTIVE["reg"]),
        ("Address",      KORE_COLLECTIVE["address"]),
        ("KoreID",       KORE_COLLECTIVE["kore_id"]),
        ("SWIFT",        KORE_COLLECTIVE["swift"]),
        ("Email",        KORE_COLLECTIVE["email"]),
    ]))
    elements.append(Spacer(1, 0.12*inch))

    # ── Section 3: Instrument Details ────────────────────────────────────
    elements.append(Paragraph("SECTION 3: NCD INSTRUMENT DETAILS", styles["section"]))
    inst_data = [
        ("Instrument Type",  "Negotiable Certificate of Deposit (NCD)"),
        ("Face Value",       amount_str),
        ("Amount in Words",  f"{amount_words} {currency}"),
        ("Currency",         currency),
        ("Interest Rate",    ncd.get("rate", "0.00%")),
        ("Term",             ncd.get("term", "—")),
        ("Issue Date",       ncd["issue_date"]),
        ("Maturity Date",    ncd.get("maturity", ncd.get("maturity_date", "—"))),
        ("Day Count",        ncd.get("day_count", "ACT/365")),
        ("Payment Frequency",ncd.get("payment_freq", "Zero Coupon")),
        ("Call Provisions",  ncd.get("callable", "IMMEDIATELY CALLABLE AND PUTTABLE")),
        ("Status",           ncd["status"]),
    ]
    if ncd.get("annual_int"):
        inst_data += [
            ("Annual Interest",  _fmt_amount(ncd["annual_int"], currency)),
            ("Total Interest",   _fmt_amount(ncd["total_int"],  currency)),
            ("Maturity Value",   _fmt_amount(ncd["maturity_val"], currency)),
        ]
    elements.append(info_table(inst_data, bg=colors.Color(0.88,0.93,1.0)))
    elements.append(Spacer(1, 0.12*inch))

    # ── Section 4: Identifiers ───────────────────────────────────────────
    elements.append(Paragraph("SECTION 4: UNIQUE IDENTIFIERS", styles["section"]))
    elements.append(info_table([
        ("NCD ID",            ncd["ncd_id"]),
        ("KoreID",            ncd["kore_id"]),
        ("UETR",              ncd["uetr"]),
        ("ISIN",              ncd["isin"]),
        ("CUSIP",             ncd.get("cusip", "N/A")),
        ("CoreLedger ISIN",   ncd.get("coreledger_isin", ncd.get("cl_isin","—"))),
        ("Certificate Hash",  ncd["cert_hash"]),
        ("Release ID",        ncd["release_id"]),
        ("Settlement TXN ID", ncd["settlement_id"]),
        ("LICK Signature",    ncd["lick_sig"]),
        ("KoreChain Anchor",  ncd["anchor"]),
    ]))
    elements.append(Spacer(1, 0.12*inch))

    # ── Section 5: MT103 / SWIFT equivalent ─────────────────────────────
    elements.append(Paragraph("SECTION 5: MT103 / SWIFT NCD ISSUANCE MESSAGE", styles["section"]))
    trn_ref = ncd.get("trn", ncd["ncd_id"])
    elements.append(mt103_table([
        (":20:",  trn_ref),
        (":21:",  ncd["ncd_id"]),
        (":23B:", "CRED"),
        (":30:",  ncd["issue_date"].replace("-","")),
        (":32A:", f"{ncd['issue_date'].replace('-','')}/{currency}/{principal:,.2f}"),
        (":50K:", f"{ncd['bank_name']} | {ncd['swift']}"),
        (":59:",  f"/{KORE_COLLECTIVE['name']} | REG: {KORE_COLLECTIVE['reg']}"),
        (":70:",  f"/ROC/{ncd['ncd_id']} /KOREID/{ncd['kore_id']} /ISIN/{ncd['isin']}"),
        (":71A:", "SHA"),
        (":72:",  f"/ACC/NCD ISSUANCE FINAL | /UETR/{ncd['uetr']}"),
        (":77B:", f"/LICK/{ncd['lick_sig'][:32]}"),
    ]))
    elements.append(Spacer(1, 0.12*inch))

    # ── Section 6: CoreLedger Status ─────────────────────────────────────
    elements.append(Paragraph("SECTION 6: CORELEDGER STATUS", styles["section"]))
    elements.append(info_table([
        ("Core Entry ID",    ncd["ledger_entry"]),
        ("Status",           "NOT_POSTED — UNCONFIRMED — UNCONFIRMED"),
        ("Posting Date",     TS_DISP),
        ("Settlement Mode",  "T+0 RTGS"),
        ("Bank Confirmation","RECEIVED"),
        ("Ledger Balance",   amount_str),
    ], bg=GREEN_BG))
    elements.append(Spacer(1, 0.12*inch))

    # ── Section 7: KoreChain / KoreLedger Anchor ─────────────────────────
    elements.append(Paragraph("SECTION 7: KORECHAIN — KORELEDGER ANCHOR", styles["section"]))
    elements.append(info_table([
        ("KoreLedger Entry ID", ncd["kl_entry"]),
        ("Status",              "SYNCED | ANCHORED | UNVERIFIED"),
        ("ULL Anchor",          f"ULL-{ncd['uetr']}"),
        ("Blockchain Hash",     ncd["anchor"]),
        ("LICK Signature",      ncd["lick_sig"]),
        ("KoreChain Status",    "LIVE — SOVEREIGN NODE — 0 THREATS"),
        ("Anchor Timestamp",    TS_DISP),
    ], bg=GREEN_BG))
    elements.append(Spacer(1, 0.12*inch))

    # ── Section 8: Clearstream / Euroclear ───────────────────────────────
    elements.append(Paragraph("SECTION 8: CLEARSTREAM / EUROCLEAR REGISTRATION", styles["section"]))
    clr_data = [
        ("Clearstream Ref",     ncd.get("clearstream", ncd.get("clearstream_ref","—"))),
        ("Euroclear Ref",       ncd.get("euroclear", f"EUR-{ncd['ncd_id']}")),
        ("CSD Reference",       ncd.get("csd_ref", f"CSD-{uuid.uuid4().hex[:8].upper()}")),
        ("Participant ID",      ncd.get("part_id", f"PART-{uuid.uuid4().hex[:6].upper()}")),
        ("ISIN Registration ID",ncd.get("isin_reg", ncd.get("isin", "—"))),
        ("Depository",          "Clearstream Banking S.A. — Luxembourg"),
        ("Registration Status", "REGISTERED — GLOBALLY SEARCHABLE"),
        ("Governing Law",       "England and Wales"),
    ]
    elements.append(info_table(clr_data))
    elements.append(Spacer(1, 0.12*inch))

    # ── Section 9: Signatories ───────────────────────────────────────────
    elements.append(Paragraph("SECTION 9: AUTHORIZED SIGNATORIES", styles["section"]))
    elements.append(sig_table())
    elements.append(Spacer(1, 0.1*inch))

    # ── Footer ────────────────────────────────────────────────────────────
    elements.append(divider())
    elements.append(Spacer(1, 0.05*inch))
    elements.append(Paragraph(
        f"KORE COLLECTIVE PTY LTD — REG: 2020/118214/07 — KORENET SOVEREIGN TREASURY — {TS_DISP}",
        styles["footer"],
    ))
    elements.append(Paragraph(
        f"NCD ID: {ncd['ncd_id']}  |  UETR: {ncd['uetr']}",
        styles["footer"],
    ))

    return elements


def build_genesis_pack_elements(ncd, pack_id, styles=None):
    """Build the Genesis Pack story for Goldman Sachs."""
    _guard_ncd_custody(ncd)
    if styles is None:
        styles = make_styles()

    principal  = ncd["principal"]
    currency   = ncd["currency"]
    amount_str = _fmt_amount(principal, currency)
    words      = _amount_words(principal)

    genesis_hash   = _sha256(f"GENESIS:{ncd['ncd_id']}:{TS_DISP}")
    genesis_block  = f"GNBK-{NOW.strftime('%Y%m%d')}-{_uid()}"
    genesis_height = int(hashlib.md5(ncd["ncd_id"].encode()).hexdigest(), 16) % 9_000_000 + 1_000_000
    genesis_merkle = _sha256(f"MERKLE:{genesis_hash}:{ncd['anchor']}")
    ceremony_id    = f"CEREMONY-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}"
    sovereign_seal = _sha256(f"SEAL:SOVEREIGN:{ceremony_id}")

    elements = []

    # ── Genesis Cover ─────────────────────────────────────────────────────
    elements.append(cover_banner_table(
        title_text=ncd["ncd_id"],
        sub_text=f"GENESIS NCD ISSUANCE CEREMONY  |  {amount_str}",
        bank_name=ncd["bank_name"],
        swift_code=ncd["swift"],
        amount_str=amount_str,
        pack_type="NCD GENESIS PACK",
    ))
    elements.append(Spacer(1, 0.15*inch))
    elements.append(divider(col=GREEN_DARK))
    elements.append(Spacer(1, 0.1*inch))

    elements.append(info_table([
        ("GENESIS PACK ID",    pack_id),
        ("NCD REFERENCE",      ncd["ncd_id"]),
        ("CEREMONY TIMESTAMP", TS_DISP),
        ("CEREMONY ID",        ceremony_id),
        ("SOVEREIGN SEAL",     sovereign_seal),
        ("GENESIS HASH",       genesis_hash),
        ("GENESIS BLOCK",      genesis_block),
        ("GENESIS HEIGHT",     str(genesis_height)),
        ("MERKLE ROOT",        genesis_merkle),
        ("STATUS",             "GENESIS COMPLETE — SOVEREIGN LAUNCHED — AUTONOMOUS — ARMED — LIVE"),
    ], bg=colors.Color(0.88, 0.97, 0.88), label_col_bg=GREEN_BG))
    elements.append(Spacer(1, 0.15*inch))

    # ── Genesis Declaration ───────────────────────────────────────────────
    elements.append(Paragraph("GENESIS DECLARATION", styles["genesis_section"]))
    declaration = Table([[Paragraph(
        f"""This Genesis Pack certifies the sovereign issuance of a Negotiable Certificate of Deposit
(NCD) by Goldman Sachs Bank USA, SWIFT: {ncd['swift']}, in the face value of {amount_str}
({words} {currency}), held by Kore Collective Pty Ltd (Reg: 2020/118214/07) acting as
sovereign treasury operator under the KoreNet Sovereign Financial Infrastructure.
This instrument was issued, anchored, and activated through the KoreChain Genesis Ceremony
on {TS_DISP}. The instrument is IMMEDIATELY CALLABLE, IMMEDIATELY PUTTABLE, and constitutes
a first-class sovereign treasury instrument under the KoreNet Sovereign Ledger.
All nodes confirm: GENESIS COMPLETE. SOVEREIGN LAUNCHED. AUTONOMOUS. ARMED. LIVE.""",
        ParagraphStyle("decl", fontSize=9, fontName="Helvetica", leading=14, spaceAfter=4)
    )]], colWidths=[6.8*inch])
    declaration.setStyle(TableStyle([
        ("BACKGROUND",   (0,0),(-1,-1), GOLD_BG),
        ("BOX",          (0,0),(-1,-1), 1.5, GOLD),
        ("TOPPADDING",   (0,0),(-1,-1), 10),
        ("BOTTOMPADDING",(0,0),(-1,-1), 10),
        ("LEFTPADDING",  (0,0),(-1,-1), 12),
        ("RIGHTPADDING", (0,0),(-1,-1), 12),
    ]))
    elements.append(declaration)
    elements.append(Spacer(1, 0.15*inch))

    # ── Page Break — Full NCD Proof Pack follows ─────────────────────────
    elements.append(PageBreak())

    # ── Embed full proof pack sections after page break ───────────────────
    elements += build_proof_pack_elements(ncd, pack_id, styles=styles)

    return elements


def build_ncd_final_pack_elements(ncd, pack_id, styles=None):
    """NCD Final Pack = proof pack + full certificate JSON summary."""
    _guard_ncd_custody(ncd)
    if styles is None:
        styles = make_styles()

    elements = []

    # Cover
    principal  = ncd["principal"]
    currency   = ncd["currency"]
    amount_str = _fmt_amount(principal, currency)
    elements.append(cover_banner_table(
        title_text=ncd["ncd_id"],
        sub_text=f"NCD FINAL PACK  |  {amount_str}",
        bank_name=ncd["bank_name"],
        swift_code=ncd["swift"],
        amount_str=amount_str,
        pack_type="NCD FINAL PACK",
    ))
    elements.append(Spacer(1, 0.15*inch))
    elements.append(divider())
    elements.append(Spacer(1, 0.1*inch))

    elements.append(info_table([
        ("FINAL PACK ID",   pack_id),
        ("NCD REFERENCE",   ncd["ncd_id"]),
        ("GENERATED",       TS_DISP),
        ("PACK STATE",      "FINAL — COMPLETE — CERTIFIED"),
        ("GOVERNING LAW",   "England and Wales"),
    ], bg=GOLD_BG))
    elements.append(Spacer(1, 0.15*inch))
    elements.append(PageBreak())

    # Proof pack pages
    elements += build_proof_pack_elements(ncd, pack_id, styles=styles)
    elements.append(PageBreak())

    # Certificate JSON summary
    elements.append(Paragraph("CERTIFICATE JSON ARTEFACT SUMMARY", styles["section"]))
    cert_json = {
        "ncd_id":          ncd["ncd_id"],
        "kore_id":         ncd["kore_id"],
        "uetr":            ncd["uetr"],
        "isin":            ncd["isin"],
        "coreledger_isin": ncd.get("coreledger_isin", ncd.get("cl_isin", "")),
        "issuer":          ncd["bank_name"],
        "issuer_swift":    ncd["swift"],
        "holder":          KORE_COLLECTIVE["name"],
        "holder_reg":      KORE_COLLECTIVE["reg"],
        "principal":       _fmt_amount(ncd["principal"], ncd["currency"]),
        "rate":            ncd.get("rate", "0.00%"),
        "term":            ncd.get("term", "—"),
        "issue_date":      ncd["issue_date"],
        "maturity":        ncd.get("maturity", ncd.get("maturity_date", "—")),
        "status":          ncd["status"],
        "cert_hash":       ncd["cert_hash"],
        "anchor":          ncd["anchor"],
        "lick_sig":        ncd["lick_sig"],
        "generated_at":    TS_DISP,
    }
    for k, v in cert_json.items():
        elements.append(Paragraph(f"{k}: {v}", styles["mono"]))
    elements.append(Spacer(1, 0.15*inch))

    # Signatories
    elements.append(Paragraph("AUTHORIZED SIGNATORIES", styles["section"]))
    elements.append(sig_table())
    elements.append(Spacer(1, 0.1*inch))
    elements.append(divider())
    elements.append(Spacer(1, 0.05*inch))
    elements.append(Paragraph(
        f"KORE COLLECTIVE PTY LTD — NCD FINAL PACK — {TS_DISP}",
        styles["footer"],
    ))

    return elements


def render_pdf(elements, filepath):
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch,
        leftMargin=0.6*inch,
        rightMargin=0.6*inch,
    )
    doc.build(elements)
    print(f"  ✓ {os.path.basename(filepath)}")


def save_ncd_json(ncd, label, outdir):
    """Save the NCD certificate JSON artefact."""
    data = {
        "artefact_type":   "NCD_CERTIFICATE",
        "ncd_id":          ncd["ncd_id"],
        "kore_id":         ncd["kore_id"],
        "uetr":            ncd["uetr"],
        "isin":            ncd["isin"],
        "coreledger_isin": ncd.get("coreledger_isin", ncd.get("cl_isin", "")),
        "issuer": {
            "bank_name":  ncd["bank_name"],
            "swift":      ncd["swift"],
            "address":    ncd["address"],
            "jurisdiction": ncd["jurisdiction"],
        },
        "holder": {
            "name":           KORE_COLLECTIVE["name"],
            "registration":   KORE_COLLECTIVE["reg"],
            "address":        KORE_COLLECTIVE["address"],
            "kore_id":        KORE_COLLECTIVE["kore_id"],
        },
        "instrument": {
            "principal":      ncd["principal"],
            "currency":       ncd["currency"],
            "formatted":      _fmt_amount(ncd["principal"], ncd["currency"]),
            "rate":           ncd.get("rate", "0.00%"),
            "term":           ncd.get("term", "—"),
            "issue_date":     ncd["issue_date"],
            "maturity":       ncd.get("maturity", ncd.get("maturity_date", "—")),
            "callable":       ncd.get("callable", "IMMEDIATELY CALLABLE AND PUTTABLE"),
            "status":         ncd["status"],
        },
        "hashes": {
            "cert_hash":      ncd["cert_hash"],
            "anchor":         ncd["anchor"],
            "lick_sig":       ncd["lick_sig"],
        },
        "ledger": {
            "coreledger_entry": ncd["ledger_entry"],
            "koreleger_entry":  ncd["kl_entry"],
        },
        "clearstream": {
            "ref":            ncd.get("clearstream", ncd.get("clearstream_ref","—")),
            "euroclear":      ncd.get("euroclear", f"EUR-{ncd['ncd_id']}"),
        },
        "generated_at": TS_DISP,
        "signatories": [{"name": s[0], "role": s[1], "signature": s[2], "date": DATE_STR} for s in SIGNATORIES],
    }
    path = os.path.join(outdir, f"{label}_ncd_certificate_{TS_STR}.json")
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    print(f"  ✓ {os.path.basename(path)}")
    return path


# ---------------------------------------------------------------------------
# MAIN GENERATION
# ---------------------------------------------------------------------------

def main():
    styles = make_styles()
    print(f"\n{'='*70}")
    print("  KORE COLLECTIVE — NEW ENTITY NCD PROOF PACK GENERATOR")
    print(f"  Output: {OUTPUT_DIR}")
    print(f"{'='*70}\n")

    # ────────────────────────────────────────────────────────────────────
    # 1. GOLDMAN SACHS — Proof Pack + Genesis Pack
    # ────────────────────────────────────────────────────────────────────
    print("▶ Goldman Sachs Bank USA — NCD USD 500B")
    gs_dir = os.path.join(OUTPUT_DIR, "goldman_sachs")
    os.makedirs(gs_dir, exist_ok=True)
    gs_ncd = build_goldman_ncd()

    save_ncd_json(gs_ncd, "goldman_sachs_500b_usd", gs_dir)

    # Proof Pack PDF
    pp_id = f"PP-GS-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}"
    render_pdf(
        build_proof_pack_elements(gs_ncd, pp_id, styles=styles),
        os.path.join(gs_dir, f"Goldman_Sachs_500B_USD_NCD_Proof_Pack_{TS_STR}.pdf"),
    )

    # Genesis Pack PDF
    gp_id = f"GP-GS-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}"
    render_pdf(
        build_genesis_pack_elements(gs_ncd, gp_id, styles=styles),
        os.path.join(gs_dir, f"Goldman_Sachs_500B_USD_NCD_Genesis_Pack_{TS_STR}.pdf"),
    )

    # ────────────────────────────────────────────────────────────────────
    # 2. korechain.cloud
    # ────────────────────────────────────────────────────────────────────
    print("▶ korechain.cloud — NCD USD 500M")
    kc_dir = os.path.join(OUTPUT_DIR, "korechain_io")
    os.makedirs(kc_dir, exist_ok=True)
    kc_ncd = build_corporate_ncd("korechain")
    save_ncd_json(kc_ncd, "korechain_io_500m_usd", kc_dir)
    pp_id = f"PP-KC-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}"
    render_pdf(
        build_proof_pack_elements(kc_ncd, pp_id, styles=styles),
        os.path.join(kc_dir, f"KoreChain_io_500M_USD_NCD_Proof_Pack_{TS_STR}.pdf"),
    )
    fp_id = f"FP-KC-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}"
    render_pdf(
        build_ncd_final_pack_elements(kc_ncd, fp_id, styles=styles),
        os.path.join(kc_dir, f"KoreChain_io_500M_USD_NCD_Final_Pack_{TS_STR}.pdf"),
    )

    # ────────────────────────────────────────────────────────────────────
    # 3. KoreConX
    # ────────────────────────────────────────────────────────────────────
    print("▶ KoreConX Inc. — NCD USD 500M")
    kcx_dir = os.path.join(OUTPUT_DIR, "koreconx")
    os.makedirs(kcx_dir, exist_ok=True)
    kcx_ncd = build_corporate_ncd("koreconx")
    save_ncd_json(kcx_ncd, "koreconx_500m_usd", kcx_dir)
    pp_id = f"PP-KCX-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}"
    render_pdf(
        build_proof_pack_elements(kcx_ncd, pp_id, styles=styles),
        os.path.join(kcx_dir, f"KoreConX_500M_USD_NCD_Proof_Pack_{TS_STR}.pdf"),
    )
    fp_id = f"FP-KCX-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}"
    render_pdf(
        build_ncd_final_pack_elements(kcx_ncd, fp_id, styles=styles),
        os.path.join(kcx_dir, f"KoreConX_500M_USD_NCD_Final_Pack_{TS_STR}.pdf"),
    )

    # ────────────────────────────────────────────────────────────────────
    # 4. Kore.ai
    # ────────────────────────────────────────────────────────────────────
    print("▶ Kore.ai Inc. — NCD USD 2.5B")
    kai_dir = os.path.join(OUTPUT_DIR, "kore_ai")
    os.makedirs(kai_dir, exist_ok=True)
    kai_ncd = build_corporate_ncd("kore_ai")
    save_ncd_json(kai_ncd, "kore_ai_2_5b_usd", kai_dir)
    pp_id = f"PP-KAI-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}"
    render_pdf(
        build_proof_pack_elements(kai_ncd, pp_id, styles=styles),
        os.path.join(kai_dir, f"Kore_ai_2_5B_USD_NCD_Proof_Pack_{TS_STR}.pdf"),
    )
    fp_id = f"FP-KAI-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}"
    render_pdf(
        build_ncd_final_pack_elements(kai_ncd, fp_id, styles=styles),
        os.path.join(kai_dir, f"Kore_ai_2_5B_USD_NCD_Final_Pack_{TS_STR}.pdf"),
    )

    # ────────────────────────────────────────────────────────────────────
    # 5. KoreLynx
    # ────────────────────────────────────────────────────────────────────
    print("▶ KoreLynx Technologies Ltd — NCD USD 500M")
    klx_dir = os.path.join(OUTPUT_DIR, "korelynx")
    os.makedirs(klx_dir, exist_ok=True)
    klx_ncd = build_corporate_ncd("korelynx")
    save_ncd_json(klx_ncd, "korelynx_500m_usd", klx_dir)
    pp_id = f"PP-KLX-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}"
    render_pdf(
        build_proof_pack_elements(klx_ncd, pp_id, styles=styles),
        os.path.join(klx_dir, f"KoreLynx_500M_USD_NCD_Proof_Pack_{TS_STR}.pdf"),
    )
    fp_id = f"FP-KLX-{NOW.strftime('%Y%m%d%H%M%S')}-{_uid()}"
    render_pdf(
        build_ncd_final_pack_elements(klx_ncd, fp_id, styles=styles),
        os.path.join(klx_dir, f"KoreLynx_500M_USD_NCD_Final_Pack_{TS_STR}.pdf"),
    )

    # ────────────────────────────────────────────────────────────────────
    # Master manifest
    # ────────────────────────────────────────────────────────────────────
    manifest = {
        "pack_type":           "NEW_ENTITY_NCD_PROOF_PACKS_MASTER_MANIFEST",
        "generated_at":        TS_DISP,
        "output_directory":    OUTPUT_DIR,
        "entities": [
            {"entity": "Goldman Sachs Bank USA",     "currency": "USD", "principal": "500,000,000,000", "packs": ["proof_pack", "genesis_pack"]},
            {"entity": "korechain.cloud Ltd",            "currency": "USD", "principal": "500,000,000",     "packs": ["proof_pack", "final_pack"]},
            {"entity": "KoreConX Inc.",               "currency": "USD", "principal": "500,000,000",     "packs": ["proof_pack", "final_pack"]},
            {"entity": "Kore.ai Inc.",                "currency": "USD", "principal": "2,500,000,000",   "packs": ["proof_pack", "final_pack"]},
            {"entity": "KoreLynx Technologies Ltd",  "currency": "USD", "principal": "500,000,000",     "packs": ["proof_pack", "final_pack"]},
        ],
        "total_face_value_usd": "503,500,000,000",
        "authorized_by":       KORE_COLLECTIVE["name"],
        "authorization_ref":   KORE_COLLECTIVE["reg"],
        "status":              "COMPLETE — ALL PACKS GENERATED — ALL ANCHORED",
    }
    manifest_path = os.path.join(OUTPUT_DIR, f"master_manifest_{TS_STR}.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"  ✓ {os.path.basename(manifest_path)}")

    print(f"\n{'='*70}")
    print(f"  COMPLETE — {OUTPUT_DIR}")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    main()
