"""Inspector Gadget forensic deep-dive PDF for tenant portal deal pages."""

from __future__ import annotations

import io
import json
from datetime import datetime, timezone
from html import escape
from textwrap import wrap
from typing import Any

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate, Spacer

    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

def _record_value(settlement: dict[str, Any], field: str) -> str:
    if field not in settlement:
        return "Not supplied"
    return json.dumps(settlement[field], ensure_ascii=True, default=str)


def _sections(settlement: dict[str, Any]) -> list[tuple[str, str]]:
    ts = datetime.now(timezone.utc).isoformat()
    return [
        (
            "Executive Summary",
            "Source: caller-supplied settlement record only; independently verified evidence "
            "is unavailable. This report does not certify settlement or authenticate proofs. "
            f"Report generated at {ts} (UTC); this is not a review or settlement timestamp.",
        ),
        (
            "Supplied Record (Self-Reported, Not Verified)",
            "\n".join(
                f"{field}: {_record_value(settlement, field)}"
                for field in (
                    "koreId", "reference", "uetr", "amount", "currency", "status",
                    "settlement_time", "confirmation_code", "correlationId", "causationId",
                )
            ),
        ),
        (
            "Display Encoding",
            "Values use JSON notation: null, empty strings, zero and absent fields remain "
            "distinct. Non-JSON values are displayed as quoted text. Non-ASCII characters "
            "use literal Unicode escapes; control characters and backslashes are escaped. "
            "No text repair, amount rounding or timestamp conversion is performed. "
            "Malformed source text is not reconstructed.",
        ),
        (
            "Chain of Custody",
            "Evidence unavailable: no independent custody trail, rail path or KoreChain "
            "anchor verification is performed by this report.",
        ),
        (
            "Ledger Reconciliation",
            "Independent reconciliation evidence unavailable; no ledger balances or postings "
            "are cross-checked. Supplied reconciliation (self-reported, not verified): "
            + _record_value(settlement, "reconciliation"),
        ),
        (
            "Token & Credit Line Trace",
            "Evidence unavailable: deed issuance, token minting, supply backing and treasury "
            "bookings have not been independently verified by this report.",
        ),
        (
            "Message Forensics (SWIFT / ISO20022)",
            "Evidence unavailable: no SWIFT/ISO20022 message validation or bank "
            "acknowledgement authentication is performed. A supplied UETR or confirmation "
            "code alone does not establish bank acceptance or settlement.",
        ),
        (
            "Threat & Integrity Posture",
            "Evidence unavailable: price feeds, ingress authentication, monitoring and "
            "kill-switch state are not checked by this report.",
        ),
        (
            "Certification & Signatures",
            "Certification: unavailable. Signature verification: not performed. "
            "No LICK signature, evidence seal or independent attestation is issued. "
            "Financial actions performed by this report: none. "
            "Human review of authoritative source records is required before relying on "
            "any self-reported status.",
        ),
    ]


def _text_pdf(
    sections: list[tuple[str, str]], title: str = "Inspector Gadget Forensic Report"
) -> bytes:
    text = title + "\n\n" + "\n\n".join(
        f"{heading}\n{body}" for heading, body in sections
    )
    text = text.encode("ascii", errors="backslashreplace").decode("ascii")
    lines = [
        wrapped
        for line in text.splitlines()
        for wrapped in (
            wrap(
                line, width=85, replace_whitespace=False,
                drop_whitespace=False, break_on_hyphens=False,
            ) or [""]
        )
    ]
    pages = [lines[start:start + 45] for start in range(0, len(lines), 45)]
    page_refs = " ".join(f"{4 + index * 2} 0 R" for index in range(len(pages)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{page_refs}] /Count {len(pages)} >>".encode("ascii"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>",
    ]
    for index, page in enumerate(pages):
        content_id = 5 + index * 2
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
            f"/Resources << /Font << /F1 3 0 R >> >> "
            f"/Contents {content_id} 0 R >>".encode("ascii")
        )
        operations = ["BT", "/F1 9 Tf", "14 TL", "50 790 Td"]
        for line in page:
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            operations.append(f"({escaped}) Tj T*")
        operations.append("ET")
        stream = "\n".join(operations).encode("ascii")
        objects.append(
            f"<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream + b"\nendstream"
        )
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for object_id, payload in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{object_id} 0 obj\n".encode("ascii") + payload + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n".encode("ascii")
    )
    return bytes(pdf)


def generate_forensic_pdf(settlement: dict[str, Any]) -> bytes:
    """Return a supplied-record PDF without asserting independent verification."""
    if not HAS_REPORTLAB:
        return _text_pdf(_sections(settlement))

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm)
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "ForensicTitle",
        parent=styles["Title"],
        fontSize=14,
        textColor=colors.HexColor("#0A1A3A"),
        spaceAfter=8,
    )
    heading = ParagraphStyle(
        "ForensicHeading",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#C9A227"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body = ParagraphStyle("ForensicBody", parent=styles["Normal"], fontSize=9, leading=12)

    story = [
        Paragraph("INSPECTOR GADGET - TECHNICAL FORENSIC DEEP DIVE", title),
        Paragraph("Supplied record summary - no independent verification", body),
        Spacer(1, 6),
    ]
    for heading_text, text in _sections(settlement):
        story.append(Paragraph(escape(heading_text), heading))
        story.append(Preformatted(text, body, maxLineLength=85))

    story.append(Spacer(1, 12))
    story.append(
        Paragraph(
            "SELF-REPORTED RECORD - NOT CERTIFIED - SIGNATURES NOT VERIFIED",
            ParagraphStyle("Seal", parent=body, alignment=1, textColor=colors.grey),
        )
    )
    doc.build(story)
    return buf.getvalue()
