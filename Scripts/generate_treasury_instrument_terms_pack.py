#!/usr/bin/env python3
"""Generate an internal instrument-terms record PDF for KoreNet treasury instruments.

Emits only fields held in the KoreNet instrument registry. It makes no custody,
depository, settlement, or funding assertion, and it is not a proof-of-funds,
proof-of-payment, or CSD registration document.

Usage:
    python Scripts/generate_treasury_instrument_terms_pack.py \
        --records records.json --out deliverables/instrument-terms
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

DARK = colors.HexColor("#0d1117")
ACCENT = colors.HexColor("#8a6d1f")
MUTED = colors.HexColor("#5b6671")
LINE = colors.HexColor("#c9d1d9")
WARN_BG = colors.HexColor("#fff8e1")
WARN_BORDER = colors.HexColor("#c9a227")

# Registry fields whose absence must be shown rather than silently omitted.
EVIDENCE_FIELDS = (
    ("pof_euroclear_ref", "Euroclear registration reference"),
    ("pof_clearstream_ref", "Clearstream registration reference"),
    ("pof_custody_ref", "Custody reference"),
    ("pof_account_ref", "Account reference"),
    ("deposit_ref", "Deposit reference"),
    ("deposit_status", "Deposit status"),
    ("deposit_amount", "Deposit amount"),
)


def _clean(value: Any) -> str:
    text = "" if value is None else str(value).strip()
    return text


def _present(value: Any) -> str:
    return _clean(value) or "Not on file"


def _money(amount: Any, currency: Any) -> str:
    raw = _clean(amount).replace(",", "")
    try:
        return f"{_clean(currency)} {Decimal(raw):,.2f}".strip()
    except (InvalidOperation, ValueError):
        return _present(amount)


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "title",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=17,
            leading=21,
            textColor=DARK,
            alignment=TA_CENTER,
            spaceAfter=2,
        ),
        "subtitle": ParagraphStyle(
            "subtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            textColor=MUTED,
            alignment=TA_CENTER,
        ),
        "section": ParagraphStyle(
            "section",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=ACCENT,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "body",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            textColor=DARK,
        ),
        "notice": ParagraphStyle(
            "notice",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.8,
            leading=12.5,
            textColor=DARK,
        ),
        "cell": ParagraphStyle(
            "cell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=DARK,
        ),
    }


def _kv_table(rows: list[tuple[str, str]], styles: dict[str, ParagraphStyle]) -> Table:
    data = [
        [Paragraph(f"<b>{label}</b>", styles["cell"]), Paragraph(value, styles["cell"])]
        for label, value in rows
    ]
    table = Table(data, colWidths=[62 * mm, 105 * mm], hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("LINEBELOW", (0, 0), (-1, -2), 0.25, LINE),
                ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f6f8fa")),
            ]
        )
    )
    return table


def _notice(text: str, styles: dict[str, ParagraphStyle]) -> Table:
    table = Table(
        [[Paragraph(text, styles["notice"])]], colWidths=[167 * mm], hAlign="LEFT"
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), WARN_BG),
                ("BOX", (0, 0), (-1, -1), 0.8, WARN_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    return table


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(
        20 * mm,
        12 * mm,
        "KoreNet internal instrument record - not a proof of funds, proof of payment, "
        "or depository registration",
    )
    canvas.drawRightString(190 * mm, 12 * mm, f"Page {canvas.getPageNumber()}")
    canvas.restoreState()


def build_pdf(record: dict[str, Any], out_dir: Path) -> Path:
    styles = _styles()
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    ncd_id = _clean(record.get("ncd_id")) or "UNKNOWN"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"Instrument_Terms_Record_{ncd_id}.pdf"

    story: list[Any] = [
        Paragraph("Instrument Terms Record", styles["title"]),
        Paragraph(
            f"KoreNet Instrument Registry &#183; generated {generated}",
            styles["subtitle"],
        ),
        Spacer(1, 10),
        _notice(
            "<b>Scope of this document.</b> This is an internal KoreNet registry extract of "
            "instrument terms only. It does <b>not</b> evidence deposited funds, payment, "
            "settlement, custody, or registration with Euroclear, Clearstream, DTC, or any "
            "other central securities depository. The identifiers below were generated by "
            "KoreNet and have <b>not</b> been allocated by CUSIP Global Services or any "
            "national numbering agency. Do not rely on this document as proof of value.",
            styles,
        ),
        Paragraph("1. Instrument", styles["section"]),
        _kv_table(
            [
                ("Instrument type", _present(record.get("instrument_type"))),
                ("Instrument (NCD) ID", _present(record.get("ncd_id"))),
                ("Instrument KoreID", _present(record.get("kore_id"))),
                ("Transaction KoreID reference", _present(record.get("kore_id_ref"))),
                ("UETR", _present(record.get("uetr"))),
                ("Registry status", _present(record.get("status"))),
                ("Recorded owner", _present(record.get("owner_name"))),
            ],
            styles,
        ),
        Paragraph("2. Named issuing institution", styles["section"]),
        _kv_table(
            [
                ("Institution", _present(record.get("bank_name"))),
                ("SWIFT / BIC", _present(record.get("swift_code"))),
                ("Address", _present(record.get("bank_address"))),
                ("Jurisdiction", _present(record.get("jurisdiction"))),
            ],
            styles,
        ),
        Paragraph(
            "The institution above is the issuer named in the KoreNet registry record. "
            "This document does not evidence any confirmation, acknowledgement, or "
            "instruction from that institution.",
            styles["body"],
        ),
        Paragraph("3. Recorded terms", styles["section"]),
        _kv_table(
            [
                ("Principal", _money(record.get("amount"), record.get("currency"))),
                ("Currency", _present(record.get("currency"))),
                ("Issue date", _present(record.get("issue_date"))),
                ("Maturity date", _present(record.get("maturity_date"))),
                ("Term (years)", _present(record.get("period_years"))),
                ("Coupon rate", f"{_present(record.get('coupon_rate'))}% per annum"),
                ("Recorded delivery method", _present(record.get("delivery_method"))),
                ("Internal escrow reference", _present(record.get("escrow_id"))),
            ],
            styles,
        ),
        PageBreak(),
        Paragraph("4. Identifiers and provenance", styles["section"]),
        _kv_table(
            [
                ("ISIN", _present(record.get("isin"))),
                ("CUSIP", _present(record.get("cusip"))),
                (
                    "CINS",
                    _present(record.get("cins")) + " (not applicable to US securities)",
                ),
                ("Identifier source", "Generated internally by KoreNet"),
                ("Numbering agency allocation", "Not obtained"),
                ("ANNA / national numbering agency record", "Not established"),
                ("Identifiers locked", _present(record.get("identifiers_locked"))),
            ],
            styles,
        ),
        Paragraph(
            "A securities identifier designates an instrument. It does not, by itself, "
            "evidence that funds exist, that an account is funded, or that a position is "
            "held at a depository.",
            styles["body"],
        ),
        Paragraph("5. Custody, registration and funding status", styles["section"]),
        _kv_table(
            [(label, _present(record.get(key))) for key, label in EVIDENCE_FIELDS],
            styles,
        ),
        Spacer(1, 8),
        KeepTogether(
            _notice(
                "<b>No supporting evidence is on file for this instrument.</b> As at the "
                "generation timestamp above, the KoreNet registry holds no depository "
                "registration reference, no custody position reference, no funded account "
                "reference, and no deposit or settlement confirmation for this instrument. "
                "Accordingly, no proof-of-funds letter, proof-of-payment message, account "
                "statement, reconciliation statement, or depository registration certificate "
                "has been issued with this record.",
                styles,
            )
        ),
        Paragraph("6. Verification", styles["section"]),
        Paragraph(
            "The authoritative source for this extract is the KoreNet instrument registry. "
            "Any recipient requiring evidence of registration, custody, or funding must "
            "obtain it directly from the relevant numbering agency, depository, and "
            "account-holding institution.",
            styles["body"],
        ),
    ]

    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=20 * mm,
        title=f"Instrument Terms Record {ncd_id}",
        author="KoreNet",
        subject="Internal instrument registry extract",
    )
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--records", required=True, help="JSON file: list of registry records"
    )
    parser.add_argument("--out", required=True, help="output directory")
    args = parser.parse_args()

    records = json.loads(Path(args.records).read_text(encoding="utf-8"))
    if isinstance(records, dict):
        records = records.get("rows", [records])
    if not isinstance(records, list) or not records:
        raise SystemExit("records file must contain a non-empty list of records")

    out_dir = Path(args.out)
    written = [str(build_pdf(record, out_dir)) for record in records]
    print(json.dumps({"generated": written}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
