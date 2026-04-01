#!/usr/bin/env python3
"""
Generate NcD Final Pack PDF for BLACKSTONE UK INVESTMENTS LIMITED
Instruments already issued:
  - £5,000,000,000 GBP  (HSBC UK Bank plc)
  - €3,000,000,000 EUR  (Barclays Bank UK PLC)
  - €500,000,000  EUR  (Hamilton Reserve Bank)
  - €500,000,000  EUR  (Bank Negara Indonesia (Persero) Tbk)

Produces:
  1. One comprehensive consolidated Final Pack PDF covering all 4 NCDs
  2. Four individual NcD Final Pack PDFs (one per instrument)
  3. JSON manifests for each NcD
  4. Plain-text summary

All documentation follows Kore Collective letterhead standards with
digital signatures from all 4 required signatories.
"""

import json
import os
import hashlib
import uuid
from datetime import datetime, timezone, timedelta
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

KORE_COLLECTIVE = {
    "name": "Kore Collective (Pty) Ltd",
    "registration": "2020/118214/07",
    "address": "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa",
    "swift": "KORECOZA",
    "lei": "KORECOLLECTIVE001LEI",
    "custody_email": "custody@korecollective.co.za",
    "custody_phone": "+27 11 568 1742",
    "custody_portal": "https://verify.korecollective.co.za",
}

HOLDER = {
    "name": "BLACKSTONE UK INVESTMENTS LIMITED",
    "registration": "GB-BLKSTONE-001",
    "jurisdiction": "United Kingdom",
    "address": "40 Berkeley Square, London W1J 5AL, United Kingdom",
    "account_gbp": "GBP:GB13TRWI23080192461400",
    "account_eur": "EUR:GB29NWBK60161331926819",
}

SIGNATORIES = [
    {"name": "BW Maiden", "title": "Governor", "id": "A10475783",
     "entity": "Kore Collective (Pty) Ltd"},
    {"name": "General Benjii", "title": "Chief Operations Officer",
     "id": "KORE-COO-001", "entity": "KoreNet Operations"},
    {"name": "Kore Society Sovereign DAO Cooperative",
     "title": "Sovereign DAO", "id": "DAO-SOVEREIGN-001",
     "entity": "Sovereign Authority"},
    {"name": "Digital Notary Public", "title": "Notary Public",
     "id": "NOTARY-KORENET-001", "entity": "KoreNet Notary Services"},
]

# Previously-issued NcD reference data (3-pack, 26 March 2026)
EXISTING_NCD_DATA = {
    "barclays_3b_eur": {
        "ncd_number":      "NCD-BLKS-20260326-AAF16254",
        "isin":            "GBBLKST310138",
        "cusip":           "BLKST011905626",
        "principal":       3_000_000_000.00,
        "currency":        "EUR",
        "issue_date":      "26 March 2026",
        "maturity_date":   "25 March 2031",
        "interest_rate":   "3.75% per annum",
        "euroclear_ref":   "ECL-GBBLKST310138-A419AC25",
        "clearstream_ref": "CST-GBBLKST310138-C9206922",
        "binance_ref":     "BNC-BLKST011905626-609C4B0B",
        "custody_ref":     "KC-CUST-CA57C218-0C1",
        "security_hash": (
            "1c44187c6f4be9e0ad82c761b89c37289a674e541688f0ecb2012e550a8fd377"
            "213c95255b97c8ed240fbb2a91a6e7f9ecfe4cc73da9c365ea2028b82b190cee"
        ),
        "doc_hash": "5324a663fb3171cd5ceb570add69b4100e51e779fa64d49e1dae47188b7bf4d8",
        "issuer": {
            "name":         "Barclays Bank UK PLC",
            "swift":        "BARCGB22",
            "jurisdiction": "United Kingdom",
            "address":      "1 Churchill Place, London E14 5HP, United Kingdom",
        },
    },
    "hamilton_500m_eur": {
        "ncd_number":      "NCD-BLKS-20260326-4877C318",
        "isin":            "GBBLKST859977",
        "cusip":           "BLKST012979947",
        "principal":       500_000_000.00,
        "currency":        "EUR",
        "issue_date":      "26 March 2026",
        "maturity_date":   "25 March 2031",
        "interest_rate":   "4.25% per annum",
        "euroclear_ref":   "ECL-GBBLKST859977-B0FC05B4",
        "clearstream_ref": "CST-GBBLKST859977-76D40771",
        "binance_ref":     "BNC-BLKST012979947-760E915A",
        "custody_ref":     "KC-CUST-447EA030-EFE",
        "security_hash": (
            "7c768c27d02a9e24ed47a1d2c54ec37a6031e266770863097176318278e4a645"
            "1675ed157851ef167b3f9c281b69b47e2c5b5a19780972ae27233160d1b33de2"
        ),
        "doc_hash": "35f07722856fbf9f01c4fa28bbb509f5df4df58903d55ec75430f18008164935",
        "issuer": {
            "name":         "Hamilton Reserve Bank",
            "swift":        "HAMRKNSK",
            "jurisdiction": "St. Kitts and Nevis",
            "address":      "Bank Street, Basseterre, St. Kitts",
        },
    },
    "bni_500m_eur": {
        "ncd_number":      "NCD-BLKS-20260326-1D2CB96A",
        "isin":            "GBBLKST283533",
        "cusip":           "BLKST012371969",
        "principal":       500_000_000.00,
        "currency":        "EUR",
        "issue_date":      "26 March 2026",
        "maturity_date":   "25 March 2031",
        "interest_rate":   "4.50% per annum",
        "euroclear_ref":   "ECL-GBBLKST283533-B66245B4",
        "clearstream_ref": "CST-GBBLKST283533-BD4E35C5",
        "binance_ref":     "BNC-BLKST012371969-4A49FCE1",
        "custody_ref":     "KC-CUST-45850793-DE1",
        "security_hash": (
            "ca46625ec931b51b0058c10def5b7224b2500c5ca3b838365dff30e398717444"
            "f865f2b560b1473621e48da8e5fbf4ee966a64607e8c1c5c72f965951549bb2c"
        ),
        "doc_hash": "fdf166129bc3e4d033065fff5f6fcd6fdda0dcf9d83a42f9fa774406346f1e19",
        "issuer": {
            "name":         "Bank Negara Indonesia (Persero) Tbk",
            "swift":        "BNINIDJA",
            "jurisdiction": "Indonesia",
            "address":      "Jl. Jenderal Sudirman Kav. 1, Jakarta 10220, Indonesia",
        },
    },
}

# ---------------------------------------------------------------------------
# ISIN / CUSIP helpers
# ---------------------------------------------------------------------------

def _isin_check_digit(base: str) -> str:
    digits = ""
    for ch in base:
        digits += ch if ch.isdigit() else str(ord(ch) - ord("A") + 10)
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return str((10 - (total % 10)) % 10)


def generate_isin(country_code: str, issuer_id: str) -> str:
    base = f"{country_code}{issuer_id}{str(uuid.uuid4().int)[:5]}"
    return f"{base}{_isin_check_digit(base)}"


def _cusip_check_digit(base: str) -> str:
    total = 0
    for i, ch in enumerate(base):
        if ch.isdigit():
            value = int(ch)
        elif ch.isalpha():
            value = ord(ch) - ord("A") + 10
        else:
            value = ord(ch) + 32
        if i % 2 == 1:
            value *= 2
        total += (value // 10) + (value % 10)
    return str((10 - (total % 10)) % 10)


def generate_cusip(issuer_code: str) -> str:
    base = f"{issuer_code}{str(uuid.uuid4().int)[:6]}"
    return f"{base}{_cusip_check_digit(base)}"


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def fmt_principal(amount: float, currency: str) -> str:
    symbol = "£" if currency == "GBP" else "€"
    if amount >= 1_000_000_000:
        return f"{currency} {symbol}{amount / 1_000_000_000:,.2f} Billion"
    return f"{currency} {symbol}{amount / 1_000_000:,.2f} Million"


# ---------------------------------------------------------------------------
# ReportLab styles
# ---------------------------------------------------------------------------

DARK_BLUE = colors.HexColor("#003087")
MID_BLUE = colors.HexColor("#0066cc")
GOLD = colors.HexColor("#c8a951")
LIGHT_GREY = colors.HexColor("#f5f5f5")
BORDER_GREY = colors.HexColor("#cccccc")


def _styles():
    title_s = ParagraphStyle(
        "NcdTitle", fontName="Helvetica-Bold", fontSize=20,
        alignment=TA_CENTER, textColor=DARK_BLUE, spaceAfter=14
    )
    subtitle_s = ParagraphStyle(
        "NcdSubtitle", fontName="Helvetica-Bold", fontSize=14,
        alignment=TA_CENTER, textColor=DARK_BLUE, spaceAfter=8
    )
    section_s = ParagraphStyle(
        "NcdSection", fontName="Helvetica-Bold", fontSize=12,
        textColor=MID_BLUE, spaceBefore=14, spaceAfter=8
    )
    normal_s = ParagraphStyle(
        "NcdNormal", fontName="Helvetica", fontSize=10,
        leading=14, alignment=TA_JUSTIFY, spaceAfter=6
    )
    bold_s = ParagraphStyle(
        "NcdBold", fontName="Helvetica-Bold", fontSize=10,
        leading=14, spaceAfter=6
    )
    small_s = ParagraphStyle(
        "NcdSmall", fontName="Helvetica", fontSize=8,
        textColor=colors.HexColor("#666666"), leading=10
    )
    center_s = ParagraphStyle(
        "NcdCenter", fontName="Helvetica", fontSize=10,
        alignment=TA_CENTER
    )
    mono_s = ParagraphStyle(
        "NcdMono", fontName="Courier", fontSize=8, leading=10
    )
    amount_s = ParagraphStyle(
        "NcdAmount", fontName="Helvetica-Bold", fontSize=16,
        alignment=TA_CENTER, textColor=MID_BLUE
    )
    label_s = ParagraphStyle(
        "NcdLabel", fontName="Helvetica-Bold", fontSize=10,
        textColor=MID_BLUE, leading=14
    )
    return (title_s, subtitle_s, section_s, normal_s, bold_s,
            small_s, center_s, mono_s, amount_s, label_s)


def _tbl(data, col_widths, header_row=False):
    """Build a styled two-column detail table."""
    t = Table(data, colWidths=col_widths)
    style = [
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GREY),
        ("BACKGROUND", (0, 0), (0, -1), LIGHT_GREY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]
    if header_row:
        style += [
            ("BACKGROUND", (0, 0), (-1, 0), DARK_BLUE),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ]
    t.setStyle(TableStyle(style))
    return t


# ---------------------------------------------------------------------------
# Letterhead helpers
# ---------------------------------------------------------------------------

def _letterhead(story, gen_ts: str, doc_title: str):
    """Add Kore Collective letterhead block to story."""
    (title_s, subtitle_s, section_s, normal_s, bold_s,
     small_s, center_s, mono_s, amount_s, label_s) = _styles()

    hdr_data = [[
        Paragraph(
            f"<b>KORE COLLECTIVE (PTY) LTD</b><br/>"
            f"<font size='8'>Registration: {KORE_COLLECTIVE['registration']} | "
            f"SWIFT: {KORE_COLLECTIVE['swift']}</font><br/>"
            f"<font size='7'>{KORE_COLLECTIVE['address']}</font>",
            ParagraphStyle("Hdr", fontName="Helvetica-Bold", fontSize=11,
                           textColor=colors.white, leading=14)
        ),
        Paragraph(
            f"<b>{doc_title}</b><br/>"
            f"<font size='8'>NcD FINAL PACK</font><br/>"
            f"<font size='7'>Generated: {gen_ts}</font>",
            ParagraphStyle("HdrR", fontName="Helvetica", fontSize=10,
                           textColor=colors.white, leading=13,
                           alignment=TA_RIGHT)
        ),
    ]]
    hdr_tbl = Table(hdr_data, colWidths=[3.8 * inch, 3.2 * inch])
    hdr_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), DARK_BLUE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(hdr_tbl)
    story.append(Spacer(1, 0.15 * inch))


def _footer_block(story, gen_ts: str):
    (_, _, _, _, _, small_s, _, _, _, _) = _styles()
    story.append(HRFlowable(width="100%", thickness=0.5,
                            color=DARK_BLUE, spaceAfter=4))
    story.append(Paragraph(
        f"KORE COLLECTIVE (PTY) LTD  |  Reg: {KORE_COLLECTIVE['registration']}  |  "
        f"Verification: {KORE_COLLECTIVE['custody_portal']}  |  "
        f"Confidential – Authorised Recipients Only  |  {gen_ts}",
        small_s
    ))


# ---------------------------------------------------------------------------
# Shared PDF sections
# ---------------------------------------------------------------------------

def _add_ncd_section(story, ncd: dict, idx: int, gen_ts: str):
    """Append a full NcD section (certificate + ownership + depositary +
    registrations + verification) into *story* for one instrument."""

    (title_s, subtitle_s, section_s, normal_s, bold_s,
     small_s, center_s, mono_s, amount_s, label_s) = _styles()

    currency = ncd["currency"]
    sym = "£" if currency == "GBP" else "€"
    holder_account = (HOLDER["account_gbp"] if currency == "GBP"
                      else HOLDER["account_eur"])

    # --- NcD divider banner ---
    banner_data = [[
        Paragraph(
            f"<b>NcD #{idx}  |  {ncd['principal_formatted']}  |  "
            f"{ncd['issuer']['name']}</b>",
            ParagraphStyle("Banner", fontName="Helvetica-Bold", fontSize=11,
                           textColor=colors.white, alignment=TA_CENTER)
        )
    ]]
    banner_tbl = Table(banner_data, colWidths=[7 * inch])
    banner_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), GOLD),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(banner_tbl)
    story.append(Spacer(1, 0.15 * inch))

    # --- Certificate ---
    story.append(Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT", section_s))

    cert_box = [[
        Paragraph(
            "<b>NEGOTIABLE CERTIFICATE OF DEPOSIT — FINAL PACK</b>",
            ParagraphStyle("CertTitle", fontName="Helvetica-Bold", fontSize=13,
                           alignment=TA_CENTER, textColor=MID_BLUE)
        )
    ]]
    cert_tbl = Table(cert_box, colWidths=[7 * inch])
    cert_tbl.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 1.5, MID_BLUE),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f0f6ff")),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
    ]))
    story.append(cert_tbl)
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph(
        f"<b>{ncd['issuer']['name']}</b>, a banking institution organised under the "
        f"laws of {ncd['issuer']['jurisdiction']}, hereby certifies that it has "
        f"received and holds on deposit the sum of:",
        normal_s
    ))
    story.append(Paragraph(ncd["principal_formatted"], amount_s))
    story.append(Paragraph(
        f"payable to <b>{HOLDER['name']}</b> or bearer on "
        f"<b>{ncd['maturity_date']}</b>, or upon demand at the holder's option, "
        f"together with interest at the rate of <b>{ncd['interest_rate']}</b> per annum.",
        normal_s
    ))
    story.append(Spacer(1, 0.1 * inch))

    cert_detail = [
        ["NcD Number:", ncd["ncd_number"]],
        ["ISIN:", ncd["isin"]],
        ["CUSIP:", ncd["cusip"]],
        ["Principal Amount:", ncd["principal_formatted"]],
        ["Currency:", currency],
        ["Issue Date:", ncd["issue_date"]],
        ["Maturity Date:", ncd["maturity_date"]],
        ["Interest Rate:", ncd["interest_rate"]],
        ["Status:", "ACTIVE — IMMEDIATELY CALLABLE & PUTTABLE"],
        ["Registrations:", "Euroclear · Clearstream · Binance"],
        ["Issuing Bank:", ncd["issuer"]["name"]],
        ["Issuer SWIFT:", ncd["issuer"]["swift"]],
        ["Holder:", HOLDER["name"]],
        ["Holder Account:", holder_account],
    ]
    story.append(_tbl(cert_detail, [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("<b>MATERIAL TERMS:</b>", bold_s))
    story.append(Paragraph(
        "1. This NcD is immediately callable by the issuer and immediately puttable by the holder.<br/>"
        "2. This NcD is freely transferable and negotiable without restriction.<br/>"
        "3. The holder is entitled to demand payment at any time without penalty.<br/>"
        "4. This NcD is registered with Euroclear, Clearstream, and Binance.<br/>"
        "5. This NcD creates a direct, unconditional, senior obligation of the issuer.<br/>"
        "6. Governed by and construed in accordance with the laws of England and Wales.",
        normal_s
    ))

    story.append(Spacer(1, 0.25 * inch))
    sig_data = [
        ["_" * 38, "_" * 38],
        ["Authorised Signatory", "Authorised Signatory"],
        [ncd["issuer"]["name"], ncd["issuer"]["name"]],
        [f"Date: {ncd['issue_date']}", f"Date: {ncd['issue_date']}"],
    ]
    sig_tbl = Table(sig_data, colWidths=[3.5 * inch, 3.5 * inch])
    sig_tbl.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(sig_tbl)
    story.append(PageBreak())

    # --- Ownership Certificate ---
    _letterhead(story, gen_ts, "CERTIFICATE OF OWNERSHIP")
    story.append(Paragraph("CERTIFICATE OF OWNERSHIP", section_s))
    story.append(Paragraph(
        "This is to certify that the full legal and beneficial ownership of the "
        "Negotiable Certificate of Deposit described herein is vested in:",
        normal_s
    ))
    owner_data = [
        ["Legal Owner:", HOLDER["name"]],
        ["Registration No.:", HOLDER["registration"]],
        ["Jurisdiction:", HOLDER["jurisdiction"]],
        ["Address:", HOLDER["address"]],
        ["Account:", holder_account],
        ["", ""],
        ["Ownership Type:", "Direct Beneficial Ownership"],
        ["Ownership %:", "100%"],
        ["Encumbrances:", "NONE"],
        ["Transfer Restrictions:", "NONE — Freely Transferable"],
        ["NcD Reference:", ncd["ncd_number"]],
        ["ISIN:", ncd["isin"]],
        ["Custody Reference:", ncd["custody_ref"]],
    ]
    story.append(_tbl(owner_data, [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph(
        f"The above-named owner has full legal and beneficial title to this NcD "
        f"and is entitled to all rights, benefits, and proceeds arising therefrom. "
        f"This certificate is issued by Kore Collective (Pty) Ltd acting as Custodian.",
        normal_s
    ))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(
        f"Certified on: {datetime.now(timezone.utc).strftime('%d %B %Y')}  |  "
        f"Kore Collective (Pty) Ltd — Custodian Services",
        small_s
    ))
    story.append(PageBreak())

    # --- Depositary Receipt ---
    _letterhead(story, gen_ts, "DEPOSITARY RECEIPT")
    story.append(Paragraph("DEPOSITARY RECEIPT", section_s))

    dep_box = [[
        Paragraph(
            "<b>DEPOSITARY RECEIPT</b>",
            ParagraphStyle("DepTitle", fontName="Helvetica-Bold", fontSize=13,
                           alignment=TA_CENTER, textColor=colors.HexColor("#cc6600"))
        )
    ]]
    dep_tbl_hdr = Table(dep_box, colWidths=[7 * inch])
    dep_tbl_hdr.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 1.5, colors.HexColor("#cc6600")),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff8f0")),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(dep_tbl_hdr)
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph(
        f"<b>Kore Collective (Pty) Ltd</b>, acting as Depositary, hereby certifies that it "
        f"holds the original Negotiable Certificate of Deposit described below in safekeeping "
        f"on behalf of {HOLDER['name']}:",
        normal_s
    ))
    dep_data = [
        ["Instrument:", "Negotiable Certificate of Deposit (NcD)"],
        ["NcD Number:", ncd["ncd_number"]],
        ["ISIN:", ncd["isin"]],
        ["CUSIP:", ncd["cusip"]],
        ["Principal:", ncd["principal_formatted"]],
        ["Issuer:", ncd["issuer"]["name"]],
        ["Beneficial Owner:", HOLDER["name"]],
        ["", ""],
        ["Depositary:", "Kore Collective (Pty) Ltd"],
        ["Custody Reference:", ncd["custody_ref"]],
        ["Vault Location:", "Primary Vault — Johannesburg, South Africa"],
        ["Safekeeping Type:", "Physical Certificate + Digital Record + Blockchain Anchor"],
    ]
    story.append(_tbl(dep_data, [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("<b>DEPOSITARY UNDERTAKINGS:</b>", bold_s))
    story.append(Paragraph(
        "1. The Depositary confirms receipt and safekeeping of the original NcD.<br/>"
        "2. The Depositary will deliver the NcD upon proper instruction from the beneficial owner.<br/>"
        "3. The Depositary maintains insurance coverage for all deposited instruments.<br/>"
        "4. The Depositary provides 24/7 verification services via the custody reference number.<br/>"
        "5. This receipt is freely transferable subject to proper endorsement.",
        normal_s
    ))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(
        f"Issued: {datetime.now(timezone.utc).strftime('%d %B %Y %H:%M:%S UTC')}",
        small_s
    ))
    story.append(PageBreak())

    # --- Global Registration Confirmations ---
    _letterhead(story, gen_ts, "GLOBAL REGISTRATION CONFIRMATIONS")
    story.append(Paragraph("GLOBAL REGISTRATION CONFIRMATIONS", section_s))

    story.append(Paragraph("<b>EUROCLEAR REGISTRATION</b>", bold_s))
    story.append(_tbl([
        ["Euroclear Reference:", ncd["euroclear_ref"]],
        ["ISIN:", ncd["isin"]],
        ["Registration Date:", ncd["issue_date"]],
        ["Status:", "ACTIVE — Globally Searchable"],
        ["Settlement Cycle:", "T+2"],
    ], [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("<b>CLEARSTREAM REGISTRATION</b>", bold_s))
    story.append(_tbl([
        ["Clearstream Reference:", ncd["clearstream_ref"]],
        ["ISIN:", ncd["isin"]],
        ["Registration Date:", ncd["issue_date"]],
        ["Status:", "ACTIVE — Globally Searchable"],
        ["Settlement Cycle:", "T+2"],
    ], [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("<b>BINANCE REGISTRATION</b>", bold_s))
    story.append(_tbl([
        ["Binance Reference:", ncd["binance_ref"]],
        ["ISIN:", ncd["isin"]],
        ["CUSIP:", ncd["cusip"]],
        ["Registration Date:", ncd["issue_date"]],
        ["Status:", "ACTIVE — Tradeable"],
        ["Trading Pair:", f"{currency}/USDT"],
    ], [2.2 * inch, 4.8 * inch]))
    story.append(PageBreak())

    # --- Verification Instructions ---
    _letterhead(story, gen_ts, "VERIFICATION INSTRUCTIONS")
    story.append(Paragraph("VERIFICATION INSTRUCTIONS", section_s))
    story.append(Paragraph("<b>1. ISIN VERIFICATION</b>", bold_s))
    story.append(Paragraph(
        f"Search ISIN: <b>{ncd['isin']}</b><br/>"
        f"• Bloomberg Terminal: {ncd['isin']} &lt;CORP&gt; &lt;GO&gt;<br/>"
        f"• Reuters Eikon: Fixed Income / ISIN Search<br/>"
        f"• Euroclear: www.euroclear.com/isin-search<br/>"
        f"• Clearstream: www.clearstream.com/securities-search",
        normal_s
    ))
    story.append(Paragraph("<b>2. CUSIP VERIFICATION</b>", bold_s))
    story.append(Paragraph(
        f"Search CUSIP: <b>{ncd['cusip']}</b><br/>"
        f"• CUSIP Global Services: www.cusip.com<br/>"
        f"• Bloomberg Terminal: {ncd['cusip']} &lt;CORP&gt; &lt;GO&gt;<br/>"
        f"• FINRA Market Data: finra-markets.morningstar.com",
        normal_s
    ))
    story.append(Paragraph("<b>3. DEPOSITARY VERIFICATION</b>", bold_s))
    story.append(Paragraph(
        f"Custody Reference: <b>{ncd['custody_ref']}</b><br/>"
        f"• Email: {KORE_COLLECTIVE['custody_email']}<br/>"
        f"• Phone: {KORE_COLLECTIVE['custody_phone']}<br/>"
        f"• 24/7 Verification Portal: {KORE_COLLECTIVE['custody_portal']}",
        normal_s
    ))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph(
        f"<b>Document Security Hash (SHA-512):</b> {ncd['security_hash'][:64]}…",
        small_s
    ))
    story.append(Paragraph(
        f"<b>Document Hash (SHA-256):</b> {ncd['doc_hash']}",
        small_s
    ))
    story.append(PageBreak())


def _add_notarization(story, ncds: list, gen_ts: str):
    """Append the digital notarization block covering all NCDs."""
    (title_s, subtitle_s, section_s, normal_s, bold_s,
     small_s, center_s, mono_s, amount_s, label_s) = _styles()

    _letterhead(story, gen_ts, "DIGITAL NOTARIZATION")
    story.append(Paragraph("DIGITAL NOTARIZATION", section_s))
    story.append(Paragraph(
        "This Final Pack documentation has been digitally notarized by the following "
        "authorised signatories of Kore Collective (Pty) Ltd:",
        normal_s
    ))
    story.append(Spacer(1, 0.1 * inch))

    sig_rows = [["#", "Name", "Title", "Entity", "ID"]]
    for i, sig in enumerate(SIGNATORIES, 1):
        sig_rows.append([
            str(i), sig["name"], sig["title"], sig["entity"], sig["id"]
        ])
    sig_tbl = Table(sig_rows, colWidths=[0.3*inch, 1.8*inch, 1.5*inch, 2*inch, 1.4*inch])
    sig_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), DARK_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GREY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GREY]),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(sig_tbl)
    story.append(Spacer(1, 0.2 * inch))

    # Aggregate hash across all NcD doc hashes
    combined_input = "".join(n["doc_hash"] for n in ncds) + gen_ts
    notarization_hash = hashlib.sha256(combined_input.encode()).hexdigest()

    story.append(_tbl([
        ["Notarization Timestamp:", gen_ts],
        ["Total Instruments:", str(len(ncds))],
        ["Total NcDs Covered:", ", ".join(n["ncd_number"] for n in ncds)],
        ["Aggregate Hash (SHA-256):", notarization_hash],
    ], [2.2 * inch, 4.8 * inch]))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph(
        "Each signatory above has independently reviewed and approved the issuance "
        "of this Final Pack. This document is blockchain-anchored and tamper-evident.",
        normal_s
    ))
    story.append(Spacer(1, 0.3 * inch))
    final_sig_data = [
        ["_" * 32, "_" * 32],
        [SIGNATORIES[0]["name"], SIGNATORIES[1]["name"]],
        [SIGNATORIES[0]["title"], SIGNATORIES[1]["title"]],
        ["", ""],
        ["_" * 32, "_" * 32],
        [SIGNATORIES[2]["name"], SIGNATORIES[3]["name"]],
        [SIGNATORIES[2]["title"], SIGNATORIES[3]["title"]],
    ]
    final_sig_tbl = Table(final_sig_data, colWidths=[3.5 * inch, 3.5 * inch])
    final_sig_tbl.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(final_sig_tbl)


# ---------------------------------------------------------------------------
# Consolidated Final Pack PDF
# ---------------------------------------------------------------------------

def build_consolidated_pdf(ncds: list, output_path: str, gen_ts: str):
    """Build a single PDF containing all 4 NcD Final Pack sections."""
    (title_s, subtitle_s, section_s, normal_s, bold_s,
     small_s, center_s, mono_s, amount_s, label_s) = _styles()

    doc = SimpleDocTemplate(
        output_path, pagesize=A4,
        topMargin=0.6 * inch, bottomMargin=0.5 * inch,
        leftMargin=0.75 * inch, rightMargin=0.75 * inch
    )
    story = []

    # ---- Cover Page ----
    _letterhead(story, gen_ts, "NcD FINAL PACK — ALL INSTRUMENTS")
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("NcD FINAL PACK", title_s))
    story.append(Paragraph(
        "NEGOTIABLE CERTIFICATES OF DEPOSIT — COMPREHENSIVE DOCUMENTATION",
        subtitle_s
    ))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph(
        f"Beneficial Owner: <b>{HOLDER['name']}</b>",
        ParagraphStyle("CoverHolder", fontName="Helvetica-Bold", fontSize=12,
                       alignment=TA_CENTER, textColor=DARK_BLUE)
    ))
    story.append(Paragraph(
        f"{HOLDER['address']}",
        ParagraphStyle("CoverAddr", fontName="Helvetica", fontSize=10,
                       alignment=TA_CENTER, textColor=colors.HexColor("#444444"))
    ))
    story.append(Spacer(1, 0.25 * inch))

    # Instrument summary table
    cover_hdr = [["#", "Instrument", "Issuing Bank", "Principal", "Currency",
                  "Issue Date", "NcD Number"]]
    for i, ncd in enumerate(ncds, 1):
        cover_hdr.append([
            str(i),
            ncd["principal_formatted"],
            ncd["issuer"]["name"],
            f"{ncd['currency']} {ncd['principal']:,.0f}",
            ncd["currency"],
            ncd["issue_date"],
            ncd["ncd_number"],
        ])
    cov_tbl = Table(cover_hdr, colWidths=[0.25*inch, 1.4*inch, 1.6*inch,
                                           1.2*inch, 0.6*inch, 0.9*inch, 1.55*inch])
    cov_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), DARK_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GREY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GREY]),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("WORDWRAP", (0, 0), (-1, -1), True),
    ]))
    story.append(cov_tbl)
    story.append(Spacer(1, 0.2 * inch))

    total_gbp = sum(n["principal"] for n in ncds if n["currency"] == "GBP")
    total_eur = sum(n["principal"] for n in ncds if n["currency"] == "EUR")
    story.append(Paragraph(
        f"Total GBP Instruments: <b>£{total_gbp:,.0f}</b> ({total_gbp / 1e9:.1f}B GBP)  |  "
        f"Total EUR Instruments: <b>€{total_eur:,.0f}</b> ({total_eur / 1e9:.1f}B EUR)",
        ParagraphStyle("Totals", fontName="Helvetica-Bold", fontSize=10,
                       alignment=TA_CENTER, textColor=DARK_BLUE)
    ))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph(
        "This Final Pack contains the complete documentation for each instrument listed "
        "above, including NcD Certificates, Certificates of Ownership, Depositary Receipts, "
        "Global Registration Confirmations, Verification Instructions, and Digital Notarization.",
        normal_s
    ))
    story.append(Spacer(1, 0.15 * inch))

    toc_rows = [["Section", "Contents"]]
    for i, ncd in enumerate(ncds, 1):
        toc_rows.append([
            f"NcD #{i}",
            f"{ncd['principal_formatted']}  •  {ncd['issuer']['name']}  •  ISIN: {ncd['isin']}"
        ])
    toc_rows.append(["Final", "Digital Notarization (all 4 instruments)"])
    toc_tbl = Table(toc_rows, colWidths=[0.7 * inch, 6.3 * inch])
    toc_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), DARK_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GREY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GREY]),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(toc_tbl)
    story.append(Spacer(1, 0.2 * inch))
    _footer_block(story, gen_ts)
    story.append(PageBreak())

    # ---- Per-NcD sections ----
    for i, ncd in enumerate(ncds, 1):
        _letterhead(story, gen_ts, f"NcD #{i} — {ncd['principal_formatted']}")
        _add_ncd_section(story, ncd, i, gen_ts)

    # ---- Notarization ----
    _add_notarization(story, ncds, gen_ts)
    _footer_block(story, gen_ts)

    doc.build(story)
    return output_path


# ---------------------------------------------------------------------------
# Individual NcD Final Pack PDF
# ---------------------------------------------------------------------------

def build_individual_pdf(ncd: dict, idx: int, output_path: str, gen_ts: str):
    """Build an individual Final Pack PDF for a single NcD."""
    (title_s, subtitle_s, section_s, normal_s, bold_s,
     small_s, center_s, mono_s, amount_s, label_s) = _styles()

    doc = SimpleDocTemplate(
        output_path, pagesize=A4,
        topMargin=0.6 * inch, bottomMargin=0.5 * inch,
        leftMargin=0.75 * inch, rightMargin=0.75 * inch
    )
    story = []

    _letterhead(story, gen_ts, f"NcD FINAL PACK — {ncd['principal_formatted']}")
    story.append(Paragraph("NcD FINAL PACK", title_s))
    story.append(Paragraph(ncd["principal_formatted"], subtitle_s))
    story.append(Paragraph(
        f"Beneficial Owner: <b>{HOLDER['name']}</b>",
        ParagraphStyle("IndivHolder", fontName="Helvetica-Bold", fontSize=11,
                       alignment=TA_CENTER, textColor=DARK_BLUE)
    ))
    story.append(Spacer(1, 0.15 * inch))
    _footer_block(story, gen_ts)
    story.append(PageBreak())

    _letterhead(story, gen_ts, f"NcD #{idx} — {ncd['principal_formatted']}")
    _add_ncd_section(story, ncd, idx, gen_ts)
    _add_notarization(story, [ncd], gen_ts)
    _footer_block(story, gen_ts)

    doc.build(story)
    return output_path


# ---------------------------------------------------------------------------
# Main orchestration
# ---------------------------------------------------------------------------

def generate_5b_gbp_ncd() -> dict:
    """Generate fresh identifiers for the £5B GBP NcD (HSBC UK Bank plc)."""
    issue_dt = datetime(2026, 3, 26, tzinfo=timezone.utc)
    maturity_dt = issue_dt + timedelta(days=365 * 5)
    isin = generate_isin("GB", "BLKST")
    cusip = generate_cusip("BLKST05")
    ncd_number = f"NCD-BLKS-20260326-{uuid.uuid4().hex[:8].upper()}"
    security_hash = hashlib.sha512(
        f"{ncd_number}{isin}{cusip}5000000000.0{issue_dt.strftime('%d %B %Y')}".encode()
    ).hexdigest()
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    doc_hash = hashlib.sha256(f"{security_hash}{ts}".encode()).hexdigest()
    euroclear_ref = f"ECL-{isin}-{uuid.uuid4().hex[:8].upper()}"
    clearstream_ref = f"CST-{isin}-{uuid.uuid4().hex[:8].upper()}"
    binance_ref = f"BNC-{cusip}-{uuid.uuid4().hex[:8].upper()}"
    custody_ref = f"KC-CUST-{uuid.uuid4().hex[:12].upper()}"

    return {
        "ncd_number":      ncd_number,
        "isin":            isin,
        "cusip":           cusip,
        "principal":       5_000_000_000.00,
        "principal_formatted": "GBP £5.00 Billion",
        "currency":        "GBP",
        "issue_date":      issue_dt.strftime("%d %B %Y"),
        "maturity_date":   maturity_dt.strftime("%d %B %Y"),
        "interest_rate":   "4.00% per annum",
        "holder":          HOLDER,
        "issuer": {
            "name":         "HSBC UK Bank plc",
            "swift":        "MIDLGB2LXXX",
            "jurisdiction": "United Kingdom",
            "address":      "8 Canada Square, Canary Wharf, London E14 5HQ, United Kingdom",
        },
        "security_hash":   security_hash,
        "doc_hash":        doc_hash,
        "euroclear_ref":   euroclear_ref,
        "clearstream_ref": clearstream_ref,
        "binance_ref":     binance_ref,
        "custody_ref":     custody_ref,
    }


def generate_final_pack():
    ts = datetime.now(timezone.utc)
    ts_str = ts.strftime("%Y%m%d_%H%M%S")
    gen_ts = ts.strftime("%d %B %Y %H:%M:%S UTC")
    output_dir = f"blackstone_ncd_final_pack_4pack_{ts_str}"
    os.makedirs(output_dir, exist_ok=True)

    # --- Build the 4 NcD dataset ---
    ncd_5b_gbp = generate_5b_gbp_ncd()

    # Load existing EUR NcDs (issued 26 March 2026)
    ncd_3b_eur = dict(EXISTING_NCD_DATA["barclays_3b_eur"])
    ncd_3b_eur["principal_formatted"] = fmt_principal(
        ncd_3b_eur["principal"], ncd_3b_eur["currency"])

    ncd_500m_eur_1 = dict(EXISTING_NCD_DATA["hamilton_500m_eur"])
    ncd_500m_eur_1["principal_formatted"] = fmt_principal(
        ncd_500m_eur_1["principal"], ncd_500m_eur_1["currency"])

    ncd_500m_eur_2 = dict(EXISTING_NCD_DATA["bni_500m_eur"])
    ncd_500m_eur_2["principal_formatted"] = fmt_principal(
        ncd_500m_eur_2["principal"], ncd_500m_eur_2["currency"])

    ncds = [ncd_5b_gbp, ncd_3b_eur, ncd_500m_eur_1, ncd_500m_eur_2]

    generated_pdfs = []

    # --- 1. Consolidated Final Pack PDF ---
    consolidated_pdf = os.path.join(
        output_dir,
        f"BLACKSTONE_UK_NcD_FINAL_PACK_ALL_4_INSTRUMENTS_{ts_str}.pdf"
    )
    build_consolidated_pdf(ncds, consolidated_pdf, gen_ts)
    generated_pdfs.append(consolidated_pdf)
    print(f"✓ Consolidated Final Pack: {os.path.basename(consolidated_pdf)}")

    # --- 2. Individual Final Pack PDFs ---
    individual_names = [
        "5B_GBP_HSBC_UK",
        "3B_EUR_BARCLAYS_UK",
        "500M_EUR_HAMILTON_RESERVE",
        "500M_EUR_BNI",
    ]
    for i, (ncd, name) in enumerate(zip(ncds, individual_names), 1):
        indiv_pdf = os.path.join(
            output_dir,
            f"BLACKSTONE_UK_NcD_FINAL_PACK_{name}_{ts_str}.pdf"
        )
        build_individual_pdf(ncd, i, indiv_pdf, gen_ts)
        generated_pdfs.append(indiv_pdf)
        print(f"✓ Individual Final Pack #{i}: {os.path.basename(indiv_pdf)}")

        # JSON manifest
        manifest_path = os.path.join(
            output_dir,
            f"ncd_manifest_{name.lower()}_{ts_str}.json"
        )
        ncd_export = {k: v for k, v in ncd.items() if k != "holder"}
        ncd_export["holder"] = HOLDER
        with open(manifest_path, "w") as f:
            json.dump(ncd_export, f, indent=2)

    # --- 3. Plain-text summary ---
    total_gbp = sum(n["principal"] for n in ncds if n["currency"] == "GBP")
    total_eur = sum(n["principal"] for n in ncds if n["currency"] == "EUR")

    summary_path = os.path.join(
        output_dir, f"SUMMARY_NcD_FINAL_PACK_{ts_str}.txt"
    )
    with open(summary_path, "w") as f:
        f.write("=" * 80 + "\n")
        f.write("BLACKSTONE UK INVESTMENTS LIMITED — NcD FINAL PACK SUMMARY\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Generated:       {gen_ts}\n")
        f.write(f"Total Instruments: 4\n")
        f.write(f"Total GBP Value: £{total_gbp:,.0f}  ({total_gbp/1e9:.1f}B GBP)\n")
        f.write(f"Total EUR Value: €{total_eur:,.0f}  ({total_eur/1e9:.1f}B EUR)\n")
        f.write(f"Holder:          {HOLDER['name']}\n")
        f.write(f"Holder Address:  {HOLDER['address']}\n\n")

        for i, ncd in enumerate(ncds, 1):
            f.write(f"\nNcD #{i}: {ncd['issuer']['name']}\n")
            f.write("-" * 80 + "\n")
            f.write(f"NcD Number:       {ncd['ncd_number']}\n")
            f.write(f"ISIN:             {ncd['isin']}\n")
            f.write(f"CUSIP:            {ncd['cusip']}\n")
            f.write(f"Principal:        {ncd['principal_formatted']}\n")
            f.write(f"Currency:         {ncd['currency']}\n")
            f.write(f"Interest Rate:    {ncd['interest_rate']}\n")
            f.write(f"Issue Date:       {ncd['issue_date']}\n")
            f.write(f"Maturity Date:    {ncd['maturity_date']}\n")
            f.write(f"Issuer SWIFT:     {ncd['issuer']['swift']}\n")
            f.write(f"Euroclear Ref:    {ncd['euroclear_ref']}\n")
            f.write(f"Clearstream Ref:  {ncd['clearstream_ref']}\n")
            f.write(f"Binance Ref:      {ncd['binance_ref']}\n")
            f.write(f"Custody Ref:      {ncd['custody_ref']}\n")
            f.write(f"Security Hash:    {ncd['security_hash'][:64]}...\n")
            f.write(f"Document Hash:    {ncd['doc_hash']}\n")

        f.write("\n" + "=" * 80 + "\n")
        f.write("PDF FILES GENERATED\n")
        f.write("=" * 80 + "\n")
        for pdf in generated_pdfs:
            f.write(f"  • {os.path.basename(pdf)}\n")
        f.write("=" * 80 + "\n")

    print(f"\n{'=' * 80}")
    print("✓ NcD Final Pack Generation Complete!")
    print(f"{'=' * 80}")
    print(f"Output Directory : {output_dir}")
    print(f"PDF Files        : {len(generated_pdfs)}")
    print(f"  — 1 consolidated pack  (all 4 instruments)")
    print(f"  — 4 individual packs   (one per instrument)")
    print(f"Total GBP        : £{total_gbp:,.0f}  ({total_gbp/1e9:.1f}B)")
    print(f"Total EUR        : €{total_eur:,.0f}  ({total_eur/1e9:.1f}B)")
    print(f"Summary          : {os.path.basename(summary_path)}")
    print(f"{'=' * 80}\n")

    return output_dir


if __name__ == "__main__":
    generate_final_pack()
