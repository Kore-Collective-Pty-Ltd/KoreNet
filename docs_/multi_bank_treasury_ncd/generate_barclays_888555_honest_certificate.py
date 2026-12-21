#!/usr/bin/env python3
"""Generate an HONEST corrected certificate for NCD-BARCLAYS-PLC-20251228-888555.

Reads the repaired instrument record from
``docs/multi_bank_treasury_ncd/all_ncds_20251228_000021.json`` and renders a
truthful certificate. It does NOT assert any status that has not really
occurred:

  * NO "LISTED" / "VERIFIED" / "SETTLED" / "COMPLETED" claims.
  * Securities identifiers render exactly as the record states them:
      - ISIN: valid (Luhn check digit recomputed and confirmed)
      - CUSIP: NOT APPLICABLE (UK issuer uses a CINS)
      - CINS: PENDING CGS allocation (value withheld until allocated)
      - Common Code: PENDING Euroclear/Clearstream allocation
  * Custody status: Clearstream + Euroclear shown as PENDING (admission not done).

Accuracy-first: the script fabricates no identifier and no status. Run:
    python docs/multi_bank_treasury_ncd/generate_barclays_888555_honest_certificate.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NCD_ID = "NCD-BARCLAYS-PLC-20251228-888555"
HERE = Path(__file__).resolve().parent
RECORD_FILE = HERE / "all_ncds_20251228_000021.json"
OUT_FILE = HERE / "Barclays_Plc_NCD_5Y_5PCT_20251228_888555_CORRECTED.pdf"

PRIMARY = colors.HexColor("#003366")
WARN = colors.HexColor("#9A6700")
MUTED = colors.HexColor("#555555")


def load_record() -> dict:
    with RECORD_FILE.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    for node in data:
        if isinstance(node, dict) and node.get("ncd_id") == NCD_ID:
            return node
    raise SystemExit(f"[FATAL] record not found: {NCD_ID}")


def money(value: float, currency: str) -> str:
    return f"{currency} {value:,.2f}"


def build(record: dict) -> None:
    ir = record["isin_record"]
    sec = ir["securities_identifiers"]
    euro = ir["euroclear"]
    terms = record.get("terms", {})
    bank = record.get("bank", {})

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], textColor=PRIMARY, fontSize=18)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=PRIMARY, fontSize=12)
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=9, leading=13)
    small = ParagraphStyle("small", parent=styles["Normal"], fontSize=7.5,
                           leading=10, textColor=MUTED)
    banner = ParagraphStyle("banner", parent=styles["Normal"], fontSize=11,
                            leading=15, textColor=WARN, spaceBefore=4, spaceAfter=4)

    doc = SimpleDocTemplate(
        str(OUT_FILE),
        pagesize=A4,
        title="Barclays Plc NCD — Corrected Certificate",
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    story = []

    story.append(Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT — CORRECTED RECORD", h1))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        "<b>STATUS: NOT LISTED · NOT SETTLED · PENDING IDENTIFIER ALLOCATION &amp; "
        "CSD ADMISSION.</b> This certificate reflects the true state of the record. "
        "It supersedes any earlier certificate that asserted a Clearstream/Euroclear "
        "listing, which was not substantiated.", banner))
    story.append(Spacer(1, 3 * mm))

    # Instrument block
    story.append(Paragraph("Instrument", h2))
    instrument_rows = [
        ["NCD ID", record["ncd_id"]],
        ["Issuer", bank.get("bank_name", ir.get("issuer", ""))],
        ["Issuer SWIFT / LEI", f"{bank.get('swift_code','')} / {bank.get('lei','')}"],
        ["Holder", ir.get("holder", "")],
        ["Principal", money(float(terms.get("principal", ir.get("principal", 0))),
                            terms.get("currency", ir.get("currency", "")))],
        ["Interest rate", f"{terms.get('interest_rate_percent', '')}% ({terms.get('day_count','')} , {terms.get('payment_frequency','')})"],
        ["Term", f"{terms.get('term_years','')} years"],
        ["Issue date", str(terms.get("issue_date", ir.get("issue_date", "")))],
        ["Maturity date", str(terms.get("maturity_date", ir.get("maturity_date", "")))],
    ]
    story.append(_kv_table(instrument_rows))
    story.append(Spacer(1, 4 * mm))

    # Securities identifiers — truthful
    story.append(Paragraph("Securities identifiers", h2))
    isin_status = (
        f"VALID (check digit {ir['validation'].get('isin_check_digit_recomputed','?')} "
        f"recomputed & confirmed). NSIN {ir['validation'].get('nsin','')} "
        f"— {ir['validation'].get('nsin_source','')}."
    )
    id_rows = [
        ["Identifier", "Value", "Status"],
        ["ISIN", ir["isin"], isin_status],
        ["CUSIP", "—", sec["cusip"]["status"] + " (UK issuer uses a CINS)"],
        ["CINS", sec["cins"].get("value") or "(withheld)",
         f"{sec['cins']['status']} (group {sec['cins'].get('prefix_group','G')})"],
        ["Common Code", sec["common_code"].get("value") or "(withheld)",
         sec["common_code"]["status"]],
    ]
    story.append(_grid_table(id_rows, [30 * mm, 45 * mm, 99 * mm]))
    story.append(Spacer(1, 4 * mm))

    # Custody / CSD status — truthful
    story.append(Paragraph("Custody &amp; CSD admission status", h2))
    story.append(Paragraph(
        f"<b>Euroclear:</b> eligible = {euro['eligible']} · status = "
        f"<b>{euro['status']}</b>.<br/>{euro['reason_not_visible']}", body))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph("Requirements for genuine Euroclear visibility:", body))
    req_rows = [["#", "Requirement"]]
    for i, r in enumerate(euro["requirements_for_visibility"], 1):
        req_rows.append([str(i), r])
    story.append(_grid_table(req_rows, [12 * mm, 162 * mm]))
    story.append(Spacer(1, 6 * mm))

    story.append(Paragraph(
        "This corrected certificate was produced from the KoreNet instrument record and "
        "asserts only what is verifiable. CUSIP/CINS values are allocated by CUSIP Global "
        "Services; the Common Code is allocated by Euroclear/Clearstream; CSD admission is "
        "performed by the depository. None can be self-issued. No listing, settlement, or "
        "verification is claimed until those external allocations and admission are complete.",
        small))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        f"Generated (UTC): {datetime.now(timezone.utc).isoformat()} · "
        f"Source: docs/multi_bank_treasury_ncd/all_ncds_20251228_000021.json", small))

    doc.build(story)


def _kv_table(rows: list[list[str]]) -> Table:
    t = Table(rows, colWidths=[45 * mm, 129 * mm])
    t.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (0, -1), PRIMARY),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#DDDDDD")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def _grid_table(rows: list[list[str]], widths: list[float]) -> Table:
    t = Table(rows, colWidths=widths)
    t.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CCCCCC")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def main() -> int:
    record = load_record()
    build(record)
    print(f"[OK] honest corrected certificate written: {OUT_FILE}")
    print(f"     size: {OUT_FILE.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
