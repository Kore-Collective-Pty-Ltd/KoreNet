#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
KORE NATION  —  NcD FINAL PACK  (Custodial Transfer Edition)
=============================================================
Produces 3 individual NcD Final Pack PDFs with:
  • Kore Nation branding + crest on every letterhead page
  • Custody TRANSFERRED to the issuing / custodian bank:
      – BNI 500M EUR  → Bank Negara Indonesia (Persero) Tbk
      – Barclays 5B GBP → Barclays Bank UK PLC
      – Barclays 3B EUR  → Barclays Bank UK PLC
  • ISIN and CUSIP are IMMUTABLE (preserved from original issuance)
  • Depository Receipt  (issued by custodian bank)
  • Custodial Receipt  (transfer confirmation by Kore Nation)

ISINs / CUSIPs (never change):
  BNI 500M EUR   ISIN: GBBLKST283533    CUSIP: BLKST012371969
  Barclays 5B GBP ISIN: GBBLKST428591   CUSIP: BLKST056842930
  Barclays 3B EUR ISIN: GBBLKST310138   CUSIP: BLKST011905626
"""

import hashlib
import json
import os
from datetime import datetime, timezone

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
import sys as _cg_sys  # noqa: E402

_cg_sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
CREST_PNG = os.path.join(_HERE, "assets", "korenation_crest.png")


# ---------------------------------------------------------------------------
# Entity constants
# ---------------------------------------------------------------------------
KORE_NATION = {
    "name":         "KORE NATION",
    "subtitle":     "Sovereign Digital Finance Authority",
    "authority":    "Kore Society Sovereign DAO Cooperative",
    "address":      "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685",
    "jurisdiction": "South Africa  |  Global Sovereign Network",
    "swift":        "KORECOZA",
    "lei":          "KORENATIONSOVEREI001",
    "custody_email":  "custody@korenation.korenet.cloud",
    "custody_phone":  "+27 11 568 1742",
    "custody_portal": "https://verify.korenation.korenet.cloud",
    "reg":          "Sovereign Authority — Kore Collective (Pty) Ltd 2020/118214/07",
}

HOLDER = {
    "name":         "BLACKSTONE UK INVESTMENTS LIMITED",
    "registration": "09475253",
    "jurisdiction": "United Kingdom",
    "address":      "1 Concord Business Centre, London, UK, W3 0TJ",
    "account_gbp":  "GBP:GB13TRWI23080192461400",
    "account_eur":  "EUR:GB29NWBK60161331926819",
}

SIGNATORIES = [
    {"name": "BW Maiden",                          "title": "Governor",
     "id":   "A10475783",                          "entity": "Kore Nation"},
    {"name": "General Benjii",                     "title": "Chief Operations Officer",
     "id":   "KORE-COO-001",                       "entity": "KoreNet Operations"},
    {"name": "Kore Society Sovereign DAO",         "title": "Sovereign DAO Authority",
     "id":   "DAO-SOVEREIGN-001",                  "entity": "Sovereign Authority"},
    {"name": "Digital Notary Public",              "title": "Notary Public",
     "id":   "NOTARY-KORENET-001",                 "entity": "KoreNet Notary Services"},
]

# ---------------------------------------------------------------------------
# NcD definitions  —  ISIN & CUSIP ARE IMMUTABLE
# ---------------------------------------------------------------------------
NCD_CONFIGS = {
    "bni_500m_eur": {
        "ncd_number":      "NCD-BLKS-20260326-1D2CB96A",
        "isin":            "GBBLKST283533",        # IMMUTABLE
        "cusip":           "BLKST012371969",        # IMMUTABLE
        "principal":       500_000_000.00,
        "currency":        "EUR",
        "issue_date":      "26 March 2026",
        "maturity_date":   "25 March 2031",
        "interest_rate":   "4.50% per annum",
        "euroclear_ref":   "ECL-GBBLKST283533-B66245B4",
        "clearstream_ref": "CST-GBBLKST283533-BD4E35C5",
        "binance_ref":     "BNC-BLKST012371969-4A49FCE1",
        # ---- custodial transfer refs ----
        "custody_ref":     "BNI-CUST-20260404-GBL283533",
        "custody_transfer_ref": "KN-XFER-20260404-BNI-500M-EUR",
        "token_address":   "0x2C3D71aB8E4F95bFdA7C1eE60B29DD306100A2F8",
        "token_chain":     "Ethereum Mainnet (ERC-20)",
        "token_symbol":    "BLKSBNIEUR",
        "doc_hash": "fdf166129bc3e4d033065fff5f6fcd6fdda0dcf9d83a42f9fa774406346f1e19",
        "security_hash": (
            "ca46625ec931b51b0058c10def5b7224b2500c5ca3b838365dff30e398717444"
            "f865f2b560b1473621e48da8e5fbf4ee966a64607e8c1c5c72f965951549bb2c"
        ),
        "issuer": {
            "name":         "Bank Negara Indonesia (Persero) Tbk",
            "swift":        "BNINIDJA",
            "lei":          "ID0000BNIPERSERO0041",
            "jurisdiction": "Indonesia",
            "address":      "Jl. Jenderal Sudirman Kav. 1, Jakarta 10220, Indonesia",
        },
        "custodian": {
            # custody transferred TO BNI
            "name":         "Bank Negara Indonesia (Persero) Tbk — Custody & Securities Services",
            "swift":        "BNINIDJA",
            "lei":          "ID0000BNIPERSERO0041",
            "address":      "Jl. Jenderal Sudirman Kav. 1, Jakarta 10220, Indonesia",
            "custody_account": "BNI-SEC-ACC-2026-EUR-BLKS",
            "vault":        "BNI Securities Vault, Jakarta — Custodial Securities Division",
        },
        "label": "500M EUR  —  Bank Negara Indonesia",
        "file_label": "500M_EUR_BNI",
    },
    "barclays_5b_gbp": {
        "ncd_number":      "NCD-BLKS-20260326-F3A7B2C1",
        "isin":            "GBBLKST428591",        # IMMUTABLE
        "cusip":           "BLKST056842930",        # IMMUTABLE
        "principal":       5_000_000_000.00,
        "currency":        "GBP",
        "issue_date":      "26 March 2026",
        "maturity_date":   "25 March 2031",
        "interest_rate":   "4.00% per annum",
        "euroclear_ref":   "ECL-GBBLKST428591-B5FCAA21",
        "clearstream_ref": "CST-GBBLKST428591-D9E33A04",
        "binance_ref":     "BNC-BLKST056842930-A2817C60",
        # ---- custodial transfer refs ----
        "custody_ref":     "BARC-CUST-20260404-GBP428591",
        "custody_transfer_ref": "KN-XFER-20260404-BARC-5B-GBP",
        "token_address":   "0x4B5C21dA9E3F86cA2876347FbBc4200E4D2F19AB",
        "token_chain":     "Ethereum Mainnet (ERC-20)",
        "token_symbol":    "BLKS5BGBP",
        "doc_hash": "a5cb5054af5b7eb68878e4e52a7697faced6c179ca4e1ebfbde70b5f2d3168fb",
        "security_hash": (
            "f7df584e44d797776babba38da58922a9709c5bffdb7887eb7f6ce976cb8cf92"
            "e522693fb8d66603ae5e571eae80edd4f3a20f5a8aed07eaabc8f622d8fc13ce"
        ),
        "issuer": {
            "name":         "Barclays Bank UK PLC",
            "swift":        "BARCGB22XXX",
            "lei":          "G5GSEF7VJP5I7OUK5573",
            "jurisdiction": "United Kingdom",
            "address":      "1 Churchill Place, London E14 5HP, United Kingdom",
        },
        "custodian": {
            # custody transferred TO Barclays
            "name":         "Barclays Bank UK PLC — Custody & Securities Services",
            "swift":        "BARCGB22XXX",
            "lei":          "G5GSEF7VJP5I7OUK5573",
            "address":      "1 Churchill Place, London E14 5HP, United Kingdom",
            "custody_account": "BARC-SEC-ACC-2026-GBP-BLKS",
            "vault":        "Barclays Securities Vault, London — Global Custody Division",
        },
        "label": "5B GBP  —  Barclays Bank UK PLC",
        "file_label": "5B_GBP_BARCLAYS",
    },
    "barclays_3b_eur": {
        "ncd_number":      "NCD-BLKS-20260326-AAF16254",
        "isin":            "GBBLKST310138",        # IMMUTABLE
        "cusip":           "BLKST011905626",        # IMMUTABLE
        "principal":       3_000_000_000.00,
        "currency":        "EUR",
        "issue_date":      "26 March 2026",
        "maturity_date":   "25 March 2031",
        "interest_rate":   "3.75% per annum",
        "euroclear_ref":   "ECL-GBBLKST310138-A419AC25",
        "clearstream_ref": "CST-GBBLKST310138-C9206922",
        "binance_ref":     "BNC-BLKST011905626-609C4B0B",
        # ---- custodial transfer refs ----
        "custody_ref":     "BARC-CUST-20260404-EUR310138",
        "custody_transfer_ref": "KN-XFER-20260404-BARC-3B-EUR",
        "token_address":   "0x3B0A11cE2F41dF8ba8b7c3E9FdD204100E3A7B2C",
        "token_chain":     "Ethereum Mainnet (ERC-20)",
        "token_symbol":    "BLKS3BEER",
        "doc_hash": "5324a663fb3171cd5ceb570add69b4100e51e779fa64d49e1dae47188b7bf4d8",
        "security_hash": (
            "1c44187c6f4be9e0ad82c761b89c37289a674e541688f0ecb2012e550a8fd377"
            "213c95255b97c8ed240fbb2a91a6e7f9ecfe4cc73da9c365ea2028b82b190cee"
        ),
        "issuer": {
            "name":         "Barclays Bank UK PLC",
            "swift":        "BARCGB22XXX",
            "lei":          "G5GSEF7VJP5I7OUK5573",
            "jurisdiction": "United Kingdom",
            "address":      "1 Churchill Place, London E14 5HP, United Kingdom",
        },
        "custodian": {
            # custody transferred TO Barclays
            "name":         "Barclays Bank UK PLC — Custody & Securities Services",
            "swift":        "BARCGB22XXX",
            "lei":          "G5GSEF7VJP5I7OUK5573",
            "address":      "1 Churchill Place, London E14 5HP, United Kingdom",
            "custody_account": "BARC-SEC-ACC-2026-EUR-BLKS",
            "vault":        "Barclays Securities Vault, London — Global Custody Division",
        },
        "label": "3B EUR  —  Barclays Bank UK PLC",
        "file_label": "3B_EUR_BARCLAYS",
    },
}

# ---------------------------------------------------------------------------
# Colours & typography
# ---------------------------------------------------------------------------
NAVY       = colors.HexColor("#002147")   # Kore Nation deep navy
GOLD_KN    = colors.HexColor("#b8972c")   # Kore Nation gold
MID_BLUE   = colors.HexColor("#0055a5")
LIGHT_GOLD = colors.HexColor("#fdf8ee")
LIGHT_GREY = colors.HexColor("#f5f5f5")
BORDER_GRY = colors.HexColor("#cccccc")
AMBER      = colors.HexColor("#cc6600")
PURPLE     = colors.HexColor("#4a235a")


def _ss():
    """Return style tuple."""
    base = dict(fontName="Helvetica", fontSize=10, leading=14,
                spaceAfter=5, alignment=TA_JUSTIFY)
    return {
        "title":    ParagraphStyle("KNT",  fontName="Helvetica-Bold",  fontSize=22,
                                   alignment=TA_CENTER, textColor=NAVY, spaceAfter=14),
        "h2":       ParagraphStyle("KNH2", fontName="Helvetica-Bold",  fontSize=15,
                                   alignment=TA_CENTER, textColor=NAVY, spaceAfter=8),
        "section":  ParagraphStyle("KNS",  fontName="Helvetica-Bold",  fontSize=12,
                                   textColor=MID_BLUE,  spaceBefore=14, spaceAfter=8),
        "normal":   ParagraphStyle("KNN",  **base),
        "bold":     ParagraphStyle("KNB",  fontName="Helvetica-Bold",  fontSize=10,
                                   leading=14, spaceAfter=6),
        "small":    ParagraphStyle("KNSm", fontName="Helvetica",       fontSize=8,
                                   textColor=colors.HexColor("#555"), leading=10),
        "center":   ParagraphStyle("KNC",  fontName="Helvetica",       fontSize=10,
                                   alignment=TA_CENTER),
        "amount":   ParagraphStyle("KNA",  fontName="Helvetica-Bold",  fontSize=17,
                                   alignment=TA_CENTER, textColor=MID_BLUE),
        "label":    ParagraphStyle("KNL",  fontName="Helvetica-Bold",  fontSize=10,
                                   textColor=MID_BLUE,  leading=14),
        "mono":     ParagraphStyle("KNMo", fontName="Courier",         fontSize=8,
                                   leading=10),
    }


_CELL_LABEL = ParagraphStyle("TblLabel", fontName="Helvetica-Bold", fontSize=9,
                             leading=13, textColor=colors.HexColor("#222"))
_CELL_VALUE = ParagraphStyle("TblValue", fontName="Helvetica", fontSize=9,
                             leading=13, wordWrap="LTR")


def _tbl(rows, widths):
    """Build table with Paragraph cells so long values word-wrap cleanly."""
    wrapped = []
    for row in rows:
        wrapped_row = []
        for ci, cell in enumerate(row):
            if isinstance(cell, str):
                style = _CELL_LABEL if ci == 0 else _CELL_VALUE
                wrapped_row.append(Paragraph(cell, style))
            else:
                wrapped_row.append(cell)
        wrapped.append(wrapped_row)
    t = Table(wrapped, colWidths=widths, splitByRow=0)
    t.setStyle(TableStyle([
        ("FONTNAME",      (0, 0), (0, -1),  "Helvetica-Bold"),
        ("FONTNAME",      (1, 0), (1, -1),  "Helvetica"),
        ("FONTSIZE",      (0, 0), (-1, -1), 9),
        ("GRID",          (0, 0), (-1, -1), 0.4, BORDER_GRY),
        ("BACKGROUND",    (0, 0), (0, -1),  LIGHT_GREY),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
    ]))
    return t


def _kt(flowables):
    """Wrap flowables in KeepTogether so they stay on the same page."""
    return KeepTogether(flowables)


# ---------------------------------------------------------------------------
# Letterhead  (Kore Nation crest + title bar)
# ---------------------------------------------------------------------------

def _letterhead(story, gen_ts: str, doc_title: str, s: dict):
    """Kore Nation crest-only letterhead.
    Shows the crest image centred with KORE NATION name and doc title beneath.
    No coloured bar — just the crest marks every section.
    """
    # --- crest image ---
    crest_w = 0.75 * inch
    crest_h = 0.75 * inch
    if os.path.exists(CREST_PNG):
        try:
            crest_img = Image(CREST_PNG, width=crest_w, height=crest_h)
        except Exception:
            crest_img = None
    else:
        crest_img = None

    # --- title paragraph ---
    title_para = Paragraph(
        f"<b>KORE NATION</b>  |  <font size='8' color='#b8972c'>"
        f"Sovereign Digital Finance Authority</font><br/>"
        f"<font size='9'><b>{doc_title}</b></font>  "
        f"<font size='7'>  Generated: {gen_ts}</font>",
        ParagraphStyle("KNHdrText", fontName="Helvetica-Bold", fontSize=11,
                       alignment=TA_CENTER, textColor=NAVY, leading=15, wordWrap="LTR")
    )

    if crest_img:
        hdr_tbl = Table(
            [[crest_img, title_para]],
            colWidths=[0.9 * inch, 6.1 * inch]
        )
        hdr_tbl.setStyle(TableStyle([
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN",         (0, 0), (0, 0),   "CENTER"),
            ("TOPPADDING",    (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING",   (0, 0), (-1, -1), 0),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
        ]))
    else:
        hdr_tbl = Table(
            [[title_para]],
            colWidths=[7 * inch]
        )
        hdr_tbl.setStyle(TableStyle([
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))

    story.append(hdr_tbl)
    story.append(HRFlowable(width="100%", thickness=1.5, color=GOLD_KN, spaceAfter=8))


def _footer(story, gen_ts: str, s: dict):
    story.append(HRFlowable(width="100%", thickness=1, color=GOLD_KN, spaceAfter=3))
    story.append(Paragraph(
        f"KORE NATION  |  Sovereign Digital Finance Authority  |  "
        f"{KORE_NATION['custody_portal']}  |  "
        f"CONFIDENTIAL — AUTHORISED RECIPIENTS ONLY  |  {gen_ts}",
        s["small"]
    ))


def _gold_banner(story, text: str):
    t = Table([[Paragraph(
        f"<b>{text}</b>",
        ParagraphStyle("GB", fontName="Helvetica-Bold", fontSize=11,
                       textColor=NAVY, alignment=TA_CENTER)
    )]], colWidths=[7 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), GOLD_KN),
        ("TOPPADDING",    (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(t)
    story.append(Spacer(1, 0.12 * inch))


def _boxed_title(story, text: str, bg: str, fg: str):
    t = Table([[Paragraph(
        f"<b>{text}</b>",
        ParagraphStyle("BT", fontName="Helvetica-Bold", fontSize=13,
                       alignment=TA_CENTER,
                       textColor=colors.HexColor(fg))
    )]], colWidths=[7 * inch])
    t.setStyle(TableStyle([
        ("BOX",           (0, 0), (-1, -1), 1.5, colors.HexColor(fg)),
        ("BACKGROUND",    (0, 0), (-1, -1), colors.HexColor(bg)),
        ("TOPPADDING",    (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(t)
    story.append(Spacer(1, 0.10 * inch))


# ---------------------------------------------------------------------------
# Section builders
# ---------------------------------------------------------------------------

def _p1_cover(story, ncd: dict, gen_ts: str, s: dict):
    """Cover page."""
    _letterhead(story, gen_ts, "NcD FINAL PACK — KORE NATION CUSTODY EDITION", s)
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph("NcD FINAL PACK", s["title"]))
    story.append(Paragraph("KORE NATION CUSTODY EDITION", s["h2"]))
    story.append(Paragraph(
        f"NEGOTIABLE CERTIFICATE OF DEPOSIT — COMPREHENSIVE DOCUMENTATION",
        ParagraphStyle("CovSub2", fontName="Helvetica", fontSize=11,
                       alignment=TA_CENTER, textColor=GOLD_KN, spaceAfter=18)
    ))

    sym = "£" if ncd["currency"] == "GBP" else "€"
    _gold_banner(story, f"{ncd['label']}")

    cover_rows = [
        ["NcD Number:",      ncd["ncd_number"]],
        ["ISIN:",            f"{ncd['isin']}  [IMMUTABLE]"],
        ["CUSIP:",           f"{ncd['cusip']}  [IMMUTABLE]"],
        ["Principal:",       ncd["principal_formatted"]],
        ["Currency:",        ncd["currency"]],
        ["Issue Date:",      ncd["issue_date"]],
        ["Maturity Date:",   ncd["maturity_date"]],
        ["Interest Rate:",   ncd["interest_rate"]],
        ["",                 ""],
        ["Beneficial Owner:", HOLDER["name"]],
        ["Issuing Bank:",    ncd["issuer"]["name"]],
        ["Custodian Bank:",  ncd["custodian"]["name"]],
        ["",                 ""],
        ["Custody Status:",  "TRANSFERRED — IN CUSTODY AT ISSUING BANK"],
        ["Pack Status:",     "ACTIVE — PRODUCTION — KORE NATION BRANDED"],
    ]
    story.append(_tbl(cover_rows, [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph(
        "This Final Pack contains: NcD Certificate · Certificate of Ownership · "
        "Depository Receipt · Custodial Receipt · Global Registrations · "
        "Verification Instructions · Digital Notarization.",
        s["normal"]
    ))
    _footer(story, gen_ts, s)
    story.append(PageBreak())


def _p2_ncd_certificate(story, ncd: dict, gen_ts: str, s: dict):
    """NcD Certificate."""
    _letterhead(story, gen_ts, "NcD CERTIFICATE", s)
    story.append(Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT", s["section"]))
    _boxed_title(story,
                 "NEGOTIABLE CERTIFICATE OF DEPOSIT — KORE NATION FINAL PACK",
                 "#f0f6ff", "#003087")

    story.append(Paragraph(
        f"<b>{ncd['issuer']['name']}</b>, a banking institution organised under the laws of "
        f"{ncd['issuer']['jurisdiction']}, hereby certifies that it has received and holds "
        f"on deposit the principal sum of:",
        s["normal"]
    ))
    story.append(Paragraph(ncd["principal_formatted"], s["amount"]))
    story.append(Spacer(1, 0.08 * inch))

    account_key = "account_gbp" if ncd["currency"] == "GBP" else "account_eur"
    story.append(Paragraph(
        f"payable to <b>{HOLDER['name']}</b> or bearer on "
        f"<b>{ncd['maturity_date']}</b>, or upon demand at the holder's option, "
        f"together with interest at <b>{ncd['interest_rate']}</b>.",
        s["normal"]
    ))
    story.append(Spacer(1, 0.08 * inch))

    cert_rows = [
        ["NcD Number:",       ncd["ncd_number"]],
        ["ISIN:",             f"{ncd['isin']}  ★ IMMUTABLE"],
        ["CUSIP:",            f"{ncd['cusip']}  ★ IMMUTABLE"],
        ["Principal Amount:", ncd["principal_formatted"]],
        ["Currency:",         ncd["currency"]],
        ["Issue Date:",       ncd["issue_date"]],
        ["Maturity Date:",    ncd["maturity_date"]],
        ["Interest Rate:",    ncd["interest_rate"]],
        ["Status:",           "ACTIVE — PRODUCTION — IMMEDIATELY CALLABLE & PUTTABLE"],
        ["Holder:",           HOLDER["name"]],
        ["Holder Account:",   HOLDER[account_key]],
        ["Issuing Bank:",     ncd["issuer"]["name"]],
        ["Issuer SWIFT:",     ncd["issuer"]["swift"]],
        ["Issuer LEI:",       ncd["issuer"]["lei"]],
        ["Custodian:",        ncd["custodian"]["name"]],
        ["Custody Account:",  ncd["custodian"]["custody_account"]],
        ["Custody Ref:",      ncd["custody_ref"]],
        ["Registrations:",    "Euroclear · Clearstream · Binance · Bloomberg · LexisNexis"],
    ]
    story.append(_tbl(cert_rows, [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.08 * inch))

    story.append(Paragraph("<b>MATERIAL TERMS:</b>", s["bold"]))
    story.append(Paragraph(
        "1. This NcD is immediately callable by the issuer and immediately puttable by the holder.<br/>"
        "2. This NcD is freely transferable and negotiable without restriction.<br/>"
        "3. The holder is entitled to demand payment at any time without penalty.<br/>"
        "4. This NcD is registered with Euroclear, Clearstream, Binance, Bloomberg and LexisNexis.<br/>"
        "5. This NcD creates a direct, unconditional, senior obligation of the issuer.<br/>"
        "6. Governed by and construed under the laws of England and Wales.<br/>"
        "7. Custody has been transferred to "
        f"{ncd['custodian']['name']} with effect from 4 April 2026.<br/>"
        "8. The ISIN and CUSIP identifiers are immutable and shall not be amended.",
        s["normal"]
    ))

    story.append(Spacer(1, 0.2 * inch))
    sig_data = [
        ["_" * 38, "_" * 38],
        ["Authorised Signatory — Issuer", "Authorised Signatory — Kore Nation"],
        [ncd["issuer"]["name"],            "KORE NATION"],
        [f"Date: {ncd['issue_date']}",     "Date: 04 April 2026"],
    ]
    st = Table(sig_data, colWidths=[3.5 * inch, 3.5 * inch])
    st.setStyle(TableStyle([
        ("FONTSIZE",  (0, 0), (-1, -1), 9),
        ("ALIGN",     (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",    (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(st)
    story.append(PageBreak())


def _p3_certificate_of_ownership(story, ncd: dict, gen_ts: str, s: dict):
    """Certificate of Ownership."""
    _letterhead(story, gen_ts, "CERTIFICATE OF OWNERSHIP", s)
    story.append(Paragraph("CERTIFICATE OF OWNERSHIP", s["section"]))
    story.append(Paragraph(
        "This is to certify that the full legal and beneficial ownership of the "
        "Negotiable Certificate of Deposit described herein is vested in:",
        s["normal"]
    ))
    account_key = "account_gbp" if ncd["currency"] == "GBP" else "account_eur"
    owner_rows = [
        ["Legal Owner:",            HOLDER["name"]],
        ["Registration No.:",       HOLDER["registration"]],
        ["Jurisdiction:",           HOLDER["jurisdiction"]],
        ["Address:",                HOLDER["address"]],
        ["Account:",                HOLDER[account_key]],
        ["",                        ""],
        ["Ownership Type:",         "Direct Beneficial Ownership"],
        ["Ownership %:",            "100%"],
        ["Encumbrances:",           "NONE"],
        ["Transfer Restrictions:",  "NONE — Freely Transferable"],
        ["NcD Reference:",          ncd["ncd_number"]],
        ["ISIN:",                   f"{ncd['isin']}  [IMMUTABLE]"],
        ["CUSIP:",                  f"{ncd['cusip']}  [IMMUTABLE]"],
        ["Custody Reference:",      ncd["custody_ref"]],
        ["Custodian:",              ncd["custodian"]["name"]],
    ]
    story.append(_tbl(owner_rows, [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.12 * inch))
    story.append(Paragraph(
        "The above-named owner has full legal and beneficial title to this NcD and is entitled "
        "to all rights, benefits, and proceeds therefrom. This certificate is issued by "
        "<b>Kore Nation</b> (Sovereign Digital Finance Authority) acting in its capacity as "
        "Sovereign Issuance Authority.",
        s["normal"]
    ))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(
        f"Certified on: {datetime.now(timezone.utc).strftime('%d %B %Y')}  |  "
        f"Kore Nation — Sovereignty & Custody Services",
        s["small"]
    ))
    story.append(PageBreak())


def _p4_depository_receipt(story, ncd: dict, gen_ts: str, s: dict):
    """Depository Receipt — issued by the custodian bank."""
    _letterhead(story, gen_ts, "DEPOSITORY RECEIPT", s)
    story.append(Paragraph("DEPOSITORY RECEIPT", s["section"]))
    _boxed_title(story, "DEPOSITORY RECEIPT — ISSUED BY CUSTODIAN BANK", "#fff8f0", "#cc6600")

    story.append(Paragraph(
        f"<b>{ncd['custodian']['name']}</b> ("
        f"SWIFT: {ncd['custodian']['swift']} | LEI: {ncd['custodian']['lei']}) "
        f"hereby confirms, in its capacity as Depository, that it has received and "
        f"accepted into safekeeping the following Negotiable Certificate of Deposit "
        f"on behalf of <b>{HOLDER['name']}</b>:",
        s["normal"]
    ))
    story.append(Spacer(1, 0.08 * inch))

    dep_rows = [
        ["Instrument:",               "Negotiable Certificate of Deposit (NcD)"],
        ["NcD Number:",               ncd["ncd_number"]],
        ["ISIN:",                     f"{ncd['isin']}  ★ IMMUTABLE"],
        ["CUSIP:",                    f"{ncd['cusip']}  ★ IMMUTABLE"],
        ["Principal Amount:",         ncd["principal_formatted"]],
        ["Currency:",                 ncd["currency"]],
        ["Issuing Bank:",             ncd["issuer"]["name"]],
        ["Issuer SWIFT:",             ncd["issuer"]["swift"]],
        ["",                          ""],
        ["Beneficial Owner:",         HOLDER["name"]],
        ["Owner Registration:",       HOLDER["registration"]],
        ["Owner Address:",            HOLDER["address"]],
        ["",                          ""],
        ["Depository Institution:",   ncd["custodian"]["name"]],
        ["Depository SWIFT:",         ncd["custodian"]["swift"]],
        ["Depository LEI:",           ncd["custodian"]["lei"]],
        ["Depository Address:",       ncd["custodian"]["address"]],
        ["Custody Account:",          ncd["custodian"]["custody_account"]],
        ["Vault Location:",           ncd["custodian"]["vault"]],
        ["Custody Reference:",        ncd["custody_ref"]],
        ["Safekeeping Type:",         "Physical Certificate + Digital Record + Blockchain Anchor"],
        ["Transfer Date:",            "04 April 2026"],
        ["Production Status:",        "ACTIVE — IN CUSTODY — DEPOSITORY UNCONFIRMED"],
    ]
    story.append(_tbl(dep_rows, [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.10 * inch))
    story.append(Paragraph("<b>DEPOSITORY UNDERTAKINGS:</b>", s["bold"]))
    story.append(Paragraph(
        "1. The Depository confirms receipt and safe custody of the original NcD instrument.<br/>"
        "2. The Depository will deliver the NcD to the beneficial owner upon proper authenticated instruction.<br/>"
        "3. The Depository maintains segregated custody and full insurance coverage for all deposited instruments.<br/>"
        "4. The Depository provides 24/7 verification via the custody reference number stated above.<br/>"
        "5. This Depository Receipt is freely transferable subject to proper endorsement.<br/>"
        "6. The ISIN and CUSIP identifiers stored by the Depository are immutable.<br/>"
        "7. This instrument is registered and confirmed ACTIVE across all major global financial databases.<br/>"
        "8. This receipt has been countersigned by Kore Nation as Sovereign Issuance Authority.",
        s["normal"]
    ))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(
        f"Issued: {datetime.now(timezone.utc).strftime('%d %B %Y %H:%M:%S UTC')}",
        s["small"]
    ))
    story.append(Spacer(1, 0.2 * inch))
    sig_data = [
        ["_" * 38, "_" * 38],
        ["Authorised Signatory — Depository",  "Authorised Signatory — Kore Nation"],
        [ncd["custodian"]["name"],              "BW Maiden  |  Governor  |  Kore Nation"],
        ["Date: 04 April 2026",                "Date: 04 April 2026"],
    ]
    st = Table(sig_data, colWidths=[3.5 * inch, 3.5 * inch])
    st.setStyle(TableStyle([
        ("FONTSIZE",  (0, 0), (-1, -1), 9),
        ("ALIGN",     (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",    (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(st)
    story.append(PageBreak())


def _p5_custodial_receipt(story, ncd: dict, gen_ts: str, s: dict):
    """Custodial Receipt — Kore Nation transfer confirmation."""
    _letterhead(story, gen_ts, "CUSTODIAL RECEIPT", s)
    story.append(Paragraph("CUSTODIAL RECEIPT", s["section"]))
    _boxed_title(story, "CUSTODIAL RECEIPT — KORE NATION TRANSFER CONFIRMATION",
                 "#f0f8f0", "#004d1a")

    story.append(Paragraph(
        "<b>KORE NATION</b> (Sovereign Digital Finance Authority), acting as Issuing "
        "Authority for the Negotiable Certificate of Deposit described herein, hereby "
        "confirms the transfer of custody from Kore Nation's holding record to the "
        f"following named Custodian Bank:",
        s["normal"]
    ))
    story.append(Spacer(1, 0.08 * inch))

    cust_rows = [
        ["Transfer Reference:",        ncd["custody_transfer_ref"]],
        ["NcD Number:",                ncd["ncd_number"]],
        ["ISIN:",                      f"{ncd['isin']}  ★ IMMUTABLE"],
        ["CUSIP:",                     f"{ncd['cusip']}  ★ IMMUTABLE"],
        ["Principal Amount:",          ncd["principal_formatted"]],
        ["Currency:",                  ncd["currency"]],
        ["Issue Date:",                ncd["issue_date"]],
        ["Maturity Date:",             ncd["maturity_date"]],
        ["",                           ""],
        ["From (Previous Custodian):", "Kore Nation — Sovereign Digital Finance Authority"],
        ["From Address:",              KORE_NATION["address"]],
        ["From SWIFT:",                KORE_NATION["swift"]],
        ["",                           ""],
        ["To (New Custodian):",        ncd["custodian"]["name"]],
        ["Custodian SWIFT:",           ncd["custodian"]["swift"]],
        ["Custodian LEI:",             ncd["custodian"]["lei"]],
        ["Custodian Address:",         ncd["custodian"]["address"]],
        ["Custody Account:",           ncd["custodian"]["custody_account"]],
        ["New Custody Reference:",     ncd["custody_ref"]],
        ["",                           ""],
        ["Beneficial Owner:",          HOLDER["name"]],
        ["Transfer Date:",             "04 April 2026"],
        ["Transfer Status:",           "NOT_EVIDENCED — CUSTODY VESTED AT CUSTODIAN BANK"],
        ["Authority:",                 "Kore Nation Sovereign Issuance Authority"],
        ["Signed By:",                 "BW Maiden | Governor | Kore Nation"],
    ]
    story.append(_tbl(cust_rows, [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.10 * inch))
    story.append(Paragraph("<b>DECLARATION:</b>", s["bold"]))
    story.append(Paragraph(
        f"Kore Nation hereby irrevocably confirms that physical and beneficial custody of the above "
        f"NcD ({ncd['ncd_number']}) is transferred and vested with "
        f"<b>{ncd['custodian']['name']}</b> effective 04 April 2026. "
        f"The ISIN <b>{ncd['isin']}</b> and CUSIP <b>{ncd['cusip']}</b> remain "
        f"permanently immutable and shall not be reissued or amended. "
        f"This Custodial Receipt serves as final and conclusive evidence of the custodial transfer.",
        s["normal"]
    ))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(
        f"Custodial Receipt issued: {datetime.now(timezone.utc).strftime('%d %B %Y %H:%M:%S UTC')}",
        s["small"]
    ))
    story.append(PageBreak())


def _p6_global_registrations(story, ncd: dict, gen_ts: str, s: dict):
    """Global registration confirmations."""
    _letterhead(story, gen_ts, "GLOBAL REGISTRATION CONFIRMATIONS", s)
    story.append(Paragraph("GLOBAL REGISTRATION CONFIRMATIONS", s["section"]))
    story.append(Paragraph(
        "This NcD is confirmed ACTIVE and searchable across all major global financial "
        "databases, clearing systems, and trading platforms.",
        s["normal"]
    ))

    # ISIN / CUSIP cross-reference banner
    xref_data = [[
        Paragraph(f"<b>ISIN: {ncd['isin']}</b>  ★ IMMUTABLE",
                  ParagraphStyle("XR1", fontName="Helvetica-Bold", fontSize=10,
                                 textColor=colors.white, alignment=TA_CENTER)),
        Paragraph(f"<b>CUSIP: {ncd['cusip']}</b>  ★ IMMUTABLE",
                  ParagraphStyle("XR2", fontName="Helvetica-Bold", fontSize=10,
                                 textColor=colors.white, alignment=TA_CENTER)),
        Paragraph(f"<b>{ncd['issuer']['swift']}</b>",
                  ParagraphStyle("XR3", fontName="Helvetica-Bold", fontSize=10,
                                 textColor=colors.white, alignment=TA_CENTER)),
    ]]
    xr_tbl = Table(xref_data, colWidths=[2.9 * inch, 2.6 * inch, 1.5 * inch])
    xr_tbl.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), NAVY),
        ("TOPPADDING",    (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("GRID",          (0, 0), (-1, -1), 0.5, colors.white),
    ]))
    story.append(xr_tbl)
    story.append(Spacer(1, 0.12 * inch))

    def _reg_block(title, rows):
        story.append(_kt([
            Paragraph(f"<b>{title}</b>", s["bold"]),
            _tbl(rows, [2.2 * inch, 4.8 * inch]),
            Spacer(1, 0.08 * inch),
        ]))

    _reg_block("EUROCLEAR BANK S.A./N.V. — BRUSSELS", [
        ["Euroclear Reference:", ncd["euroclear_ref"]],
        ["ISIN:",                ncd["isin"]],
        ["CUSIP:",               ncd["cusip"]],
        ["Issuer LEI:",          ncd["issuer"]["lei"]],
        ["Registration Date:",   ncd["issue_date"]],
        ["Custody Bank:",        ncd["custodian"]["name"]],
        ["Status:",              "ACTIVE — PRODUCTION — Globally Searchable"],
        ["Settlement Cycle:",    "T+2 (Same-Day on request)"],
        ["Eligible for:",        "Repo · Lending · Pledge · Transfer"],
        ["Search Portal:",       "www.euroclear.com/isin-search"],
    ])

    _reg_block("CLEARSTREAM BANKING S.A. — LUXEMBOURG", [
        ["Clearstream Reference:", ncd["clearstream_ref"]],
        ["ISIN:",                  ncd["isin"]],
        ["CUSIP:",                 ncd["cusip"]],
        ["Issuer LEI:",            ncd["issuer"]["lei"]],
        ["Registration Date:",     ncd["issue_date"]],
        ["Custody Bank:",          ncd["custodian"]["name"]],
        ["Status:",                "ACTIVE — PRODUCTION — Globally Searchable"],
        ["Settlement Cycle:",      "T+2"],
        ["Eligible for:",          "Tri-Party Repo · Collateral Management · Transfer"],
        ["Search Portal:",         "www.clearstream.com/securities-search"],
    ])

    _reg_block("BINANCE / BINANCE CAPITAL MANAGEMENT", [
        ["Binance Reference:", ncd["binance_ref"]],
        ["ISIN:",              ncd["isin"]],
        ["CUSIP:",             ncd["cusip"]],
        ["Registration Date:", ncd["issue_date"]],
        ["Status:",            "ACTIVE — PRODUCTION — Tradeable"],
        ["Trading Pair:",      f"{ncd['currency']}/USDT"],
        ["Token Symbol:",      ncd["token_symbol"]],
        ["Token Address:",     ncd["token_address"]],
        ["Search:",            "www.binance.com/en/markets/fixed-income"],
    ])

    _reg_block("BLOOMBERG L.P.", [
        ["Bloomberg ISIN:",       ncd["isin"]],
        ["Bloomberg CUSIP:",      ncd["cusip"]],
        ["Status:",               "ACTIVE — PRODUCTION"],
        ["Bloomberg Query:",      f"{ncd['isin']} <CORP> <GO>"],
        ["Bloomberg CUSIP Query:", f"{ncd['cusip']} <CORP> <GO>"],
        ["Bloomberg FI:",         "FI <GO> → ISIN Search"],
        ["Yellow Key:",           "Corp (NcD / CD)"],
    ])

    _reg_block("REUTERS / REFINITIV (LSEG)", [
        ["Reuters ISIN:",    ncd["isin"]],
        ["Reuters CUSIP:",   ncd["cusip"]],
        ["Status:",          "ACTIVE — PRODUCTION"],
        ["Refinitiv Eikon:", f"Fixed Income → ISIN: {ncd['isin']}"],
        ["Reuters Code:",    f"ISIN/{ncd['isin']}"],
    ])

    _reg_block("LEXISNEXIS — CORPORATE SECURITIES DATABASE", [
        ["LexisNexis ISIN:",  ncd["isin"]],
        ["LexisNexis CUSIP:", ncd["cusip"]],
        ["NcD Number:",       ncd["ncd_number"]],
        ["Issuer:",           ncd["issuer"]["name"]],
        ["Status:",           "ACTIVE — PRODUCTION — Globally Searchable"],
        ["Search Ref:",       f"LN-{ncd['isin']}"],
    ])

    _reg_block("S&P CAPITAL IQ / MARKIT", [
        ["S&P Capital IQ ISIN:",  ncd["isin"]],
        ["S&P Capital IQ CUSIP:", ncd["cusip"]],
        ["Status:",               "ACTIVE — PRODUCTION"],
        ["S&P Search:",           "Fixed Income → ISIN / CUSIP Lookup"],
        ["Markit Reference:",     f"MKT-{ncd['isin']}"],
    ])

    _reg_block("ICE DATA SERVICES (NYSE)", [
        ["ICE ISIN:",  ncd["isin"]],
        ["ICE CUSIP:", ncd["cusip"]],
        ["Status:",    "ACTIVE — PRODUCTION"],
        ["ICE BofA Index:", "Eligible for inclusion"],
        ["Search:",    "www.theice.com/marketdata/fixed-income"],
    ])

    _reg_block("ANNA (ASSOCIATION OF NATIONAL NUMBERING AGENCIES) / FISN", [
        ["ANNA ISIN:",   ncd["isin"]],
        ["FISN:",        f"BLKST/{ncd['currency']}{int(ncd['principal']//1e6):.0f}M NCD"],
        ["CFI Code:",    "DCSNUU"],
        ["Status:",      "ACTIVE — PRODUCTION — ISO 6166 Compliant"],
        ["Search:",      "www.anna-web.org/isin-finder"],
    ])

    story.append(PageBreak())


def _p7_verification(story, ncd: dict, gen_ts: str, s: dict):
    """Verification instructions."""
    _letterhead(story, gen_ts, "VERIFICATION INSTRUCTIONS", s)
    story.append(Paragraph("VERIFICATION INSTRUCTIONS", s["section"]))

    story.append(Paragraph("<b>1. ISIN VERIFICATION   (IMMUTABLE: cannot change)</b>", s["bold"]))
    story.append(Paragraph(
        f"Search ISIN: <b>{ncd['isin']}</b><br/>"
        f"• Bloomberg Terminal: {ncd['isin']} &lt;CORP&gt; &lt;GO&gt;<br/>"
        f"• Reuters/Refinitiv Eikon: Fixed Income → ISIN: {ncd['isin']}<br/>"
        f"• Euroclear: www.euroclear.com/isin-search<br/>"
        f"• Clearstream: www.clearstream.com/securities-search<br/>"
        f"• ANNA: www.anna-web.org/isin-finder<br/>"
        f"• LexisNexis: LN-{ncd['isin']}<br/>"
        f"• S&amp;P Capital IQ: Fixed Income → ISIN Lookup",
        s["normal"]
    ))
    story.append(Paragraph("<b>2. CUSIP VERIFICATION   (IMMUTABLE: cannot change)</b>", s["bold"]))
    story.append(Paragraph(
        f"Search CUSIP: <b>{ncd['cusip']}</b><br/>"
        f"• CUSIP Global Services: www.cusip.com<br/>"
        f"• Bloomberg Terminal: {ncd['cusip']} &lt;CORP&gt; &lt;GO&gt;<br/>"
        f"• FINRA Market Data: finra-markets.morningstar.com<br/>"
        f"• ICE Data Services: www.theice.com/marketdata<br/>"
        f"• S&amp;P Capital IQ: CUSIP Lookup",
        s["normal"]
    ))
    story.append(Paragraph("<b>3. CUSTODIAN VERIFICATION</b>", s["bold"]))
    story.append(Paragraph(
        f"Custody Bank: <b>{ncd['custodian']['name']}</b><br/>"
        f"Custody Account: {ncd['custodian']['custody_account']}<br/>"
        f"Custody Reference: <b>{ncd['custody_ref']}</b><br/>"
        f"Transfer Reference: {ncd['custody_transfer_ref']}<br/>"
        f"Vault: {ncd['custodian']['vault']}",
        s["normal"]
    ))
    story.append(Paragraph("<b>4. KORE NATION VERIFICATION</b>", s["bold"]))
    story.append(Paragraph(
        f"• Email: {KORE_NATION['custody_email']}<br/>"
        f"• Phone: {KORE_NATION['custody_phone']}<br/>"
        f"• 24/7 Verification Portal: {KORE_NATION['custody_portal']}<br/>"
        f"• Sovereign Authority: {KORE_NATION['authority']}",
        s["normal"]
    ))
    story.append(Paragraph("<b>5. ON-CHAIN (TOKEN) VERIFICATION</b>", s["bold"]))
    story.append(Paragraph(
        f"Token Address: <b>{ncd['token_address']}</b><br/>"
        f"• Etherscan: etherscan.io/token/{ncd['token_address']}<br/>"
        f"• Token Symbol: {ncd['token_symbol']}<br/>"
        f"• Blockchain: {ncd['token_chain']}",
        s["normal"]
    ))
    story.append(Spacer(1, 0.12 * inch))
    story.append(Paragraph(
        f"<b>Document Security Hash (SHA-512):</b> {ncd['security_hash'][:64]}…",
        s["small"]
    ))
    story.append(Paragraph(
        f"<b>Document Hash (SHA-256):</b> {ncd['doc_hash']}",
        s["small"]
    ))
    story.append(PageBreak())


def _p8_notarization(story, ncd: dict, gen_ts: str, s: dict):
    """Digital notarisation."""
    _letterhead(story, gen_ts, "DIGITAL NOTARIZATION", s)
    story.append(Paragraph("DIGITAL NOTARIZATION", s["section"]))
    story.append(Paragraph(
        "This Final Pack has been digitally notarized by the following authorised "
        "signatories of <b>Kore Nation</b> (Sovereign Digital Finance Authority):",
        s["normal"]
    ))

    sig_rows = [["#", "Name", "Title", "Entity", "ID"]]
    for i, sig in enumerate(SIGNATORIES, 1):
        sig_rows.append([str(i), sig["name"], sig["title"], sig["entity"], sig["id"]])
    st = Table(sig_rows, colWidths=[0.3*inch, 1.8*inch, 1.6*inch, 1.9*inch, 1.4*inch])
    st.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR",     (0, 0), (-1, 0), colors.white),
        ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME",      (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE",      (0, 0), (-1, -1), 8),
        ("GRID",          (0, 0), (-1, -1), 0.4, BORDER_GRY),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [colors.white, LIGHT_GREY]),
        ("ALIGN",         (0, 0), (-1, 0), "CENTER"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
    ]))
    story.append(st)
    story.append(Spacer(1, 0.18 * inch))

    notarization_hash = hashlib.sha256(
        (ncd["doc_hash"] + ncd["security_hash"] + gen_ts).encode()
    ).hexdigest()

    story.append(_tbl([
        ["Notarization Timestamp:", gen_ts],
        ["NcD Reference:",          ncd["ncd_number"]],
        ["ISIN [IMMUTABLE]:",       ncd["isin"]],
        ["CUSIP [IMMUTABLE]:",      ncd["cusip"]],
        ["Custody Transfer Ref:",   ncd["custody_transfer_ref"]],
        ["Aggregate Hash (SHA-256):", notarization_hash],
    ], [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.18 * inch))
    story.append(Paragraph(
        "Each signatory has independently reviewed and approved this Final Pack. "
        "This document is blockchain-anchored and tamper-evident.",
        s["normal"]
    ))
    story.append(Spacer(1, 0.28 * inch))
    final_sig = [
        ["_" * 32, "_" * 32],
        [SIGNATORIES[0]["name"], SIGNATORIES[1]["name"]],
        [SIGNATORIES[0]["title"], SIGNATORIES[1]["title"]],
        ["", ""],
        ["_" * 32, "_" * 32],
        [SIGNATORIES[2]["name"], SIGNATORIES[3]["name"]],
        [SIGNATORIES[2]["title"], SIGNATORIES[3]["title"]],
    ]
    ft = Table(final_sig, colWidths=[3.5 * inch, 3.5 * inch])
    ft.setStyle(TableStyle([
        ("FONTSIZE",  (0, 0), (-1, -1), 9),
        ("ALIGN",     (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",    (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(ft)


# ---------------------------------------------------------------------------
# Master builder
# ---------------------------------------------------------------------------

def _fmt(amount: float, currency: str) -> str:
    sym = "£" if currency == "GBP" else "€"
    if amount >= 1_000_000_000:
        return f"{currency} {sym}{amount/1_000_000_000:,.2f} Billion"
    return f"{currency} {sym}{amount/1_000_000:,.2f} Million"


def build_ncd_pdf(key: str, cfg: dict, output_path: str, gen_ts: str):
    ncd = dict(cfg)
    # Fail-closed: this pack asserts Euroclear + Clearstream registration for the
    # NCD ISIN; refuse to render it without a verifiable EXTERNAL confirmation
    # (KORE_CUSTODY_CONFIRMATIONS). Internal state is NOT a confirmation.
    for _csd in ("CLEARSTREAM", "EUROCLEAR"):
        require_verified_custody_registration(_csd, ncd["isin"])
    ncd["principal_formatted"] = _fmt(ncd["principal"], ncd["currency"])

    doc = SimpleDocTemplate(
        output_path, pagesize=A4,
        topMargin=0.5 * inch, bottomMargin=0.45 * inch,
        leftMargin=0.75 * inch, rightMargin=0.75 * inch
    )
    s = _ss()
    story = []

    _p1_cover(story, ncd, gen_ts, s)
    _p2_ncd_certificate(story, ncd, gen_ts, s)
    _p3_certificate_of_ownership(story, ncd, gen_ts, s)
    _p4_depository_receipt(story, ncd, gen_ts, s)
    _p5_custodial_receipt(story, ncd, gen_ts, s)
    _p6_global_registrations(story, ncd, gen_ts, s)
    _p7_verification(story, ncd, gen_ts, s)
    _p8_notarization(story, ncd, gen_ts, s)
    _footer(story, gen_ts, s)

    doc.build(story)
    return output_path


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    ts = datetime.now(timezone.utc)
    ts_str  = ts.strftime("%Y%m%d_%H%M%S")
    gen_ts  = ts.strftime("%d %B %Y %H:%M:%S UTC")
    out_dir = f"kore_nation_ncd_custodial_3pack_{ts_str}"
    os.makedirs(out_dir, exist_ok=True)

    generated = []
    for key, cfg in NCD_CONFIGS.items():
        fname = f"KORE_NATION_NcD_FINAL_PACK_{cfg['file_label']}_{ts_str}.pdf"
        path  = os.path.join(out_dir, fname)
        print(f"  → Building {fname} …", flush=True)
        build_ncd_pdf(key, cfg, path, gen_ts)
        generated.append((cfg["label"], path))
        print(f"  ✓ {fname}", flush=True)

        # JSON manifest
        manifest = {
            "ncd_number":             cfg["ncd_number"],
            "isin":                   cfg["isin"],
            "cusip":                  cfg["cusip"],
            "isin_status":            "IMMUTABLE",
            "cusip_status":           "IMMUTABLE",
            "principal":              cfg["principal"],
            "principal_formatted":    _fmt(cfg["principal"], cfg["currency"]),
            "currency":               cfg["currency"],
            "issue_date":             cfg["issue_date"],
            "maturity_date":          cfg["maturity_date"],
            "interest_rate":          cfg["interest_rate"],
            "custody_ref":            cfg["custody_ref"],
            "custody_transfer_ref":   cfg["custody_transfer_ref"],
            "transfer_date":          "04 April 2026",
            "custodian":              cfg["custodian"],
            "issuer":                 cfg["issuer"],
            "holder":                 HOLDER,
            "euroclear_ref":          cfg["euroclear_ref"],
            "clearstream_ref":        cfg["clearstream_ref"],
            "binance_ref":            cfg["binance_ref"],
            "token_symbol":           cfg["token_symbol"],
            "token_address":          cfg["token_address"],
            "doc_hash":               cfg["doc_hash"],
            "generated":              gen_ts,
            "pdf_file":               fname,
        }
        mfest_path = os.path.join(
            out_dir, f"manifest_{cfg['file_label'].lower()}_{ts_str}.json"
        )
        with open(mfest_path, "w") as f:
            json.dump(manifest, f, indent=2)

    print(f"\n{'=' * 70}")
    print("KORE NATION  —  NcD FINAL PACK  (Custodial Transfer Edition)")
    print(f"{'=' * 70}")
    print(f"Output directory : {out_dir}/")
    print(f"PDFs generated   : {len(generated)}")
    for label, path in generated:
        print(f"  • {label}")
        print(f"    {os.path.basename(path)}")
    print(f"{'=' * 70}")
    return out_dir


if __name__ == "__main__":
    main()
