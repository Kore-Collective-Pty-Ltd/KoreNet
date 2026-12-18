#!/usr/bin/env python3
"""Generate a fail-closed Banco Reservo NCD evidence-status pack."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


REPO_ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATH = (
    REPO_ROOT
    / "docs"
    / "multi_bank_treasury_ncd"
    / "all_ncds_20251228_000021.json"
)
WORKLIST_PATH = REPO_ROOT / "_instrument_identifier_worklist.csv"
OUTPUT_DIR = REPO_ROOT / "docs" / "multi_bank_treasury_ncd"
EXPECTED_PRINCIPAL = Decimal("130000000000")
EXPECTED_CURRENCY = "USD"
EXPECTED_TERM_YEARS = 5
EXPECTED_RATE = Decimal("5.0")


def load_source_record() -> dict:
    records = json.loads(SOURCE_PATH.read_text(encoding="utf-8"))
    matches = [record for record in records if record.get("bank", {}).get("bank_name") == "Banco Reservo"]
    if len(matches) != 1:
        raise ValueError(f"Expected one Banco Reservo source record, found {len(matches)}")

    record = matches[0]
    terms = record.get("terms", {})
    if Decimal(str(terms.get("principal"))) != EXPECTED_PRINCIPAL:
        raise ValueError("Banco Reservo principal does not match USD 130B")
    if terms.get("currency") != EXPECTED_CURRENCY:
        raise ValueError("Banco Reservo currency does not match USD")
    if terms.get("term_years") != EXPECTED_TERM_YEARS:
        raise ValueError("Banco Reservo term does not match five years")
    if Decimal(str(terms.get("interest_rate_percent"))) != EXPECTED_RATE:
        raise ValueError("Banco Reservo coupon does not match 5%")
    return record


def load_identifier_finding() -> dict:
    with WORKLIST_PATH.open(encoding="utf-8", newline="") as handle:
        matches = [
            row
            for row in csv.DictReader(handle)
            if row.get("instrument_id") == "NCD-BANCO-RESERVO-20251228"
        ]
    if len(matches) != 1:
        raise ValueError(f"Expected one Banco Reservo identifier finding, found {len(matches)}")
    finding = matches[0]
    if finding.get("error_type") != "invalid_cins":
        raise ValueError("Banco Reservo identifier finding is not invalid_cins")
    return finding


def money(value: Decimal) -> str:
    return f"{value:,.2f}"


def build_pack(record: dict, finding: dict, generated_at: datetime) -> Path:
    output_path = OUTPUT_DIR / (
        f"Banco_Reservo_130B_USD_NCD_Evidence_Status_Refresh_"
        f"{generated_at.strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="TitleCentered",
            parent=styles["Title"],
            alignment=TA_CENTER,
            textColor=colors.HexColor("#17365D"),
            spaceAfter=8 * mm,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Warning",
            parent=styles["BodyText"],
            borderColor=colors.HexColor("#B91C1C"),
            borderWidth=1,
            borderPadding=8,
            backColor=colors.HexColor("#FEF2F2"),
            textColor=colors.HexColor("#7F1D1D"),
            leading=15,
            spaceAfter=6 * mm,
        )
    )

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="Banco Reservo USD 130B NCD Evidence Status Refresh",
        author="KoreNet evidence pack generator",
    )
    terms = record["terms"]
    finding_note = finding.get("remediation") or "Reissue via the authorized numbering agency."
    story = [
        Paragraph("BANCO RESERVO NCD PACK REFRESH", styles["TitleCentered"]),
        Paragraph(
            "EVIDENCE-STATUS DOCUMENT ONLY. This document does not issue, fund, settle, "
            "register, list, custody, transfer, or authenticate an NCD. It is not a bank "
            "receipt, securities-depository confirmation, or proof of funds.",
            styles["Warning"],
        ),
        Paragraph("Supported Instrument Terms", styles["Heading2"]),
    ]
    rows = [
        ["Field", "Source value"],
        ["Issuer label", record["bank"]["bank_name"]],
        ["Principal", f"USD {money(EXPECTED_PRINCIPAL)}"],
        ["Term", f"{terms['term_years']} years"],
        ["Coupon", f"{Decimal(str(terms['interest_rate_percent'])):.2f}% fixed per annum"],
        ["Annual interest (calculated)", f"USD {money(EXPECTED_PRINCIPAL * EXPECTED_RATE / Decimal('100'))}"],
        ["Five-year interest (calculated)", f"USD {money(EXPECTED_PRINCIPAL * EXPECTED_RATE / Decimal('100') * EXPECTED_TERM_YEARS)}"],
        ["Maturity value (calculated)", f"USD {money(EXPECTED_PRINCIPAL * (Decimal('1') + EXPECTED_RATE / Decimal('100') * EXPECTED_TERM_YEARS))}"],
    ]
    table = Table(rows, colWidths=[62 * mm, 92 * mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17365D")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#94A3B8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.extend(
        [
            table,
            Spacer(1, 7 * mm),
            Paragraph("Identifier And Registration Status", styles["Heading2"]),
            Paragraph(
                f"The legacy source record references identifier <b>{record.get('isin', 'MISSING')}</b>. "
                f"The repository remediation worklist classifies the Banco Reservo record as "
                f"<b>{finding['error_type']}</b>. Required action: {finding_note}",
                styles["BodyText"],
            ),
            Spacer(1, 4 * mm),
            Paragraph("Unresolved Evidence Required", styles["Heading2"]),
            Paragraph(
                "Before any instrument may be represented as issued, active, registered, listed, "
                "custodied, settled, or transferable, obtain: (1) issuer-authorized issuance record; "
                "(2) valid identifier issued by the applicable numbering agency; (3) authenticated "
                "bank acknowledgement; (4) depository/custodian confirmation; (5) ledger and settlement "
                "receipts; and (6) legal and compliance approval tied to the same instrument identity.",
                styles["BodyText"],
            ),
            Spacer(1, 7 * mm),
            Paragraph("Provenance", styles["Heading2"]),
            Paragraph(
                f"Generated UTC: {generated_at.isoformat()}<br/>"
                f"Terms source: {SOURCE_PATH.relative_to(REPO_ROOT).as_posix()}<br/>"
                f"Identifier finding: {WORKLIST_PATH.relative_to(REPO_ROOT).as_posix()}<br/>"
                "Confidence: High for the values transcribed from repository records; no independent "
                "bank, numbering-agency, custodian, or depository verification was available.",
                styles["BodyText"],
            ),
        ]
    )
    doc.build(story)
    return output_path


def main() -> int:
    generated_at = datetime.now(timezone.utc)
    record = load_source_record()
    finding = load_identifier_finding()
    output_path = build_pack(record, finding, generated_at)
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())