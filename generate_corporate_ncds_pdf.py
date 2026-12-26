#!/usr/bin/env python3
"""
Third-Party Corporate NCDs Proof PDF - Azure SQL financial_ssot only (no fallbacks).
"""

from __future__ import annotations

import hashlib
import json
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).parent
sys.path.insert(0, str(REPO_ROOT / "Tools"))

from financial_ssot import list_records, require_postgres

from generate_ecosystem_proof_of_reserves import _to_usd

KORE_COLLECTIVE_REG = "2020/118214/07"
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
OUTPUT_DIR = REPO_ROOT / f"corporate_ncds_pdf_{TIMESTAMP_STR}"
SOURCE = "sqlserver:crm.financial_ssot"


def _fmt(amount: float, currency: str = "USD") -> str:
    return f"{currency} {amount:,.2f}"


def load_corporate_ncds() -> List[dict]:
    require_postgres()
    rows = list_records(record_types=["CORPORATE_NCD"], exclude_kore_issuer=True)
    if not rows:
        raise SystemExit(
            "No CORPORATE_NCD rows in financial_ssot. Run Scripts/import_financial_ssot_to_postgres.py first."
        )
    ncds = []
    for r in rows:
        principal = float(r.get("face_value") or r.get("amount") or 0)
        currency = (r.get("currency") or "USD").upper()
        ncds.append(
            {
                "isin": r.get("isin") or "",
                "instrument_type": "NCD",
                "issuer": r.get("issuer") or "",
                "sector": r.get("sector") or "",
                "country": r.get("country") or "",
                "holder": r.get("holder") or "",
                "principal": principal,
                "currency": currency,
                "usd_equivalent": _to_usd(principal, currency),
                "issue_date": str(r.get("issue_date") or "")[:10],
                "maturity_date": str(r.get("maturity_date") or "")[:10],
                "status": r.get("status") or "ISSUED",
                "ncd_id": r.get("record_id") or "",
                "ncd_type": (r.get("metadata") or {}).get("ncd_type") or "",
            }
        )
    ncds.sort(key=lambda x: (-x["usd_equivalent"], x["issuer"], x["isin"]))
    return ncds


def _styles():
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="CorpTitle",
            parent=styles["Heading1"],
            fontSize=17,
            textColor=colors.HexColor("#1a365d"),
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(
            name="CorpSection",
            parent=styles["Heading2"],
            fontSize=11,
            textColor=colors.HexColor("#1a365d"),
            fontName="Helvetica-Bold",
            spaceBefore=10,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CorpFooter",
            parent=styles["Normal"],
            fontSize=7,
            textColor=colors.grey,
            alignment=TA_CENTER,
        )
    )
    return styles


def _tbl_style():
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a365d")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 6),
            ("FONTSIZE", (0, 1), (-1, -1), 5),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            (
                "ROWBACKGROUNDS",
                (0, 1),
                (-1, -1),
                [colors.white, colors.HexColor("#edf2f7")],
            ),
        ]
    )


def build_statement(ncds: List[dict]) -> dict:
    doc_id = f"CORP-POR-{uuid.uuid4().hex[:12].upper()}"
    by_currency: Dict[str, float] = defaultdict(float)
    by_issuer: Dict[str, int] = defaultdict(int)
    for n in ncds:
        by_currency[n["currency"]] += n["principal"]
        by_issuer[n["issuer"]] += 1
    total_usd = sum(n["usd_equivalent"] for n in ncds)
    return {
        "document_id": doc_id,
        "generated_at": TIMESTAMP.isoformat(),
        "statement_type": "THIRD_PARTY_CORPORATE_NCD_REGISTER",
        "classification_source": SOURCE,
        "operator": "Kore Collective (Pty) Ltd",
        "registration": KORE_COLLECTIVE_REG,
        "total_instruments": len(ncds),
        "unique_issuers": len(by_issuer),
        "issuers_summary": dict(sorted(by_issuer.items())),
        "total_by_currency": dict(by_currency),
        "total_usd_equivalent": total_usd,
        "instruments": ncds,
        "blockchain_anchor": hashlib.sha256(
            json.dumps(
                {"id": doc_id, "count": len(ncds), "total_usd": total_usd},
                sort_keys=True,
            ).encode()
        ).hexdigest(),
    }


def generate_pdf(statement: dict, path: Path) -> None:
    styles = _styles()
    ncds = statement["instruments"]
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        topMargin=0.45 * inch,
        bottomMargin=0.45 * inch,
        leftMargin=0.35 * inch,
        rightMargin=0.35 * inch,
    )
    story = [
        Paragraph("KORE COLLECTIVE (PTY) LTD", styles["CorpTitle"]),
        Paragraph("THIRD-PARTY CORPORATE NCD REGISTER", styles["CorpTitle"]),
        Paragraph(
            "PROOF OF RESERVES - NON-KORE CORPORATE ISSUERS", styles["CorpTitle"]
        ),
        Spacer(1, 0.08 * inch),
        Paragraph(
            f"Document ID: {statement['document_id']} | Source: {SOURCE}",
            styles["CorpFooter"],
        ),
        Paragraph("SUMMARY", styles["CorpSection"]),
    ]
    summary = [
        ["Metric", "Value"],
        ["Total third-party corporate NCDs", str(statement["total_instruments"])],
        ["Unique corporate issuers", str(statement["unique_issuers"])],
        ["Total USD Equivalent", _fmt(statement["total_usd_equivalent"])],
    ]
    t = Table(summary, colWidths=[2.4 * inch, 4.1 * inch])
    t.setStyle(_tbl_style())
    story.append(t)
    story.append(PageBreak())
    story.append(Paragraph("FULL REGISTER", styles["CorpSection"]))
    rows = [["#", "Company", "ISIN", "Principal", "USD Eq.", "Issue", "Maturity"]]
    for idx, n in enumerate(ncds, 1):
        rows.append(
            [
                str(idx),
                (n["issuer"] or "")[:32],
                n["isin"],
                _fmt(n["principal"], n["currency"]),
                _fmt(n["usd_equivalent"]),
                n["issue_date"],
                n["maturity_date"],
            ]
        )
    lt = Table(
        rows,
        colWidths=[
            0.3 * inch,
            1.6 * inch,
            1.0 * inch,
            1.1 * inch,
            0.9 * inch,
            0.6 * inch,
            0.6 * inch,
        ],
    )
    lt.setStyle(_tbl_style())
    story.append(lt)
    doc.build(story)


def main() -> dict:
    OUTPUT_DIR.mkdir(exist_ok=True)
    ncds = load_corporate_ncds()
    statement = build_statement(ncds)
    json_path = OUTPUT_DIR / f"corporate_ncds_por_annex_{TIMESTAMP_STR}.json"
    pdf_path = OUTPUT_DIR / f"Corporate_NCDs_Proof_of_Reserves_{TIMESTAMP_STR}.pdf"
    json_path.write_text(json.dumps(statement, indent=2), encoding="utf-8")
    generate_pdf(statement, pdf_path)
    print(f"Source: {SOURCE}")
    print(f"Instruments: {statement['total_instruments']}")
    print(f"PDF: {pdf_path}")
    return statement


if __name__ == "__main__":
    main()
