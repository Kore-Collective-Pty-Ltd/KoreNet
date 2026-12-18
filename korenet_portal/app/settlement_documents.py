"""Internal settlement reports from supplied records, without bank attestation."""

from __future__ import annotations

import io
import json
from html import escape
from typing import Any

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle

    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

from .forensic_report import _text_pdf

PAY_PACK_VERSION = "7.7.7"

BANK_COLORS: dict[str, str] = {
    "absa": "#DC0037",
    "fnb": "#00857C",
    "standard": "#0033A0",
    "nedbank": "#006341",
    "barclays": "#00AEEF",
    "hsbc": "#DB0011",
    "jpmorgan": "#004785",
    "citibank": "#003B70",
    "wells": "#D71E28",
    "bofa": "#012169",
    "bny": "#004685",
    "lloyds": "#006A4D",
    "ubs": "#E60000",
    "deutsche": "#0018A8",
    "ing": "#FF6200",
    "rabobank": "#FF6600",
    "bnp": "#00915A",
    "revolut": "#0075EB",
    "wise": "#9FE870",
    "default": "#0A1A3A",
}


def _bank_color(bank: str) -> str:
    b = (bank or "").lower()
    for key, color in BANK_COLORS.items():
        if key in b:
            return color
    return BANK_COLORS["default"]


def _display_text(value: str) -> str:
    return "".join(
        f"\\x{ord(character):02x}" if ord(character) < 32 and character != "\n"
        else character.encode("ascii", errors="backslashreplace").decode("ascii")
        for character in value
    )


def _deal_fields(settlement: dict[str, Any]) -> dict[str, str]:
    fields = {
        "koreId": "koreId",
        "reference": "reference",
        "uetr": "uetr",
        "beneficiary": "beneficiary",
        "bank": "bank",
        "amount": "amount",
        "currency": "currency",
        "status": "status",
        "settled": "settlement_time",
        "confirmation": "confirmation_code",
    }
    return {
        label: (
            "NOT SUPPLIED" if key not in settlement else
            "NULL" if settlement[key] is None else
            '""' if settlement[key] == "" else
            _display_text(str(settlement[key]))
        )
        for label, key in fields.items()
    }


def _seal_footer() -> str:
    return (
        "INTERNAL REPORT | Supplied data only; not independently verified. "
        "Not a bank-issued confirmation, stamp, seal, or digital signature. "
        "Non-ASCII source characters are displayed as literal Unicode escapes. "
        "Verified outcomes require authentic source evidence and independent validation."
    )


def _supplied_evidence(settlement: dict[str, Any]) -> str:
    evidence = settlement.get("evidence")
    if evidence is None or evidence == "" or evidence == {} or evidence == []:
        return "UNKNOWN - no evidence supplied."
    if isinstance(evidence, str):
        return _display_text(evidence)
    return json.dumps(evidence, ensure_ascii=True, indent=2)


def _plain_body(title: str, settlement: dict[str, Any], extra: str = "") -> str:
    f = _deal_fields(settlement)
    base = (
        f"{title}\n\n"
        f"{_seal_footer()}\n\n"
        f"KoreId: {f['koreId']}\nReference: {f['reference']}\nUETR: {f['uetr']}\n"
        f"Beneficiary: {f['beneficiary']}\nBank: {f['bank']}\n"
        f"Amount: {f['amount']} {f['currency']}\nReported status: {f['status']}\n"
        f"Reported settlement time: {f['settled']}\nReported confirmation: {f['confirmation']}\n"
        "Verified outcome: UNKNOWN\n\n"
        f"{extra}\n\nSupplied evidence (not independently verified):\n"
        f"{_supplied_evidence(settlement)}\n\n{_seal_footer()}\n"
    )
    return base


def _build_reportlab_pdf(title: str, settlement: dict[str, Any], sections: list[tuple[str, str]]) -> bytes:
    f = _deal_fields(settlement)
    color = colors.HexColor(_bank_color(f["bank"]))
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm)
    styles = getSampleStyleSheet()
    t_style = ParagraphStyle("T", parent=styles["Title"], fontSize=13, textColor=color, alignment=TA_CENTER)
    h_style = ParagraphStyle("H", parent=styles["Heading2"], fontSize=10, textColor=color)
    n_style = ParagraphStyle("N", parent=styles["Normal"], fontSize=8, leading=11)
    seal_style = ParagraphStyle("S", parent=n_style, fontSize=7, alignment=TA_CENTER, textColor=colors.grey)

    story = [
        Paragraph("KoreNet Internal Report", t_style),
        Paragraph(escape(title), t_style),
        Paragraph(escape(_seal_footer()), n_style),
        Spacer(1, 4),
        Paragraph(escape(f"Reported bank: {f['bank']}"), n_style),
        Paragraph(escape(f"KoreId {f['koreId']} | UETR {f['uetr']}"), n_style),
        Spacer(1, 8),
    ]
    summary = [
        ["Field", "Value"],
        ["Amount", f"{f['amount']} {f['currency']}"],
        ["Beneficiary", f["beneficiary"]],
        ["Reported status", f["status"]],
        ["Reported settlement time", f["settled"]],
        ["Reference", f["reference"]],
        ["Reported confirmation", f["confirmation"]],
        ["Verified outcome", "UNKNOWN"],
    ]
    tbl = Table(
        [[Preformatted(value, n_style, maxLineLength=55) for value in row] for row in summary],
        colWidths=[130, 340],
        repeatRows=1,
    )
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), color),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ]
        )
    )
    story.append(tbl)
    story.append(Spacer(1, 10))
    for head, text in sections:
        story.append(Paragraph(escape(head), h_style))
        story.append(Paragraph(escape(text).replace("\n", "<br/>"), n_style))
        story.append(Spacer(1, 6))
    story.append(Paragraph("Supplied evidence (not independently verified)", h_style))
    story.append(Preformatted(_supplied_evidence(settlement), n_style, maxLineLength=85))
    story.append(Paragraph(escape(_seal_footer()), seal_style))
    doc.build(story)
    return buf.getvalue()


def generate_document_pdf(doc_type: str, settlement: dict[str, Any]) -> bytes:
    """Generate an internal report; document type does not establish an outcome."""
    f = _deal_fields(settlement)
    templates: dict[str, tuple[str, list[tuple[str, str]]]] = {
        "payslip": (
            "Internal Settlement Payslip Report",
            [
                ("Payment Summary", f"Reported amount {f['amount']} {f['currency']}; beneficiary {f['beneficiary']}."),
                ("Reported Bank", f["bank"]),
                ("Reference", f"UETR {f['uetr']} | KoreId {f['koreId']}"),
            ],
        ),
        "credit-line-confirmation": (
            "Internal Credit Line Transmission Report",
            [
                ("Attestation", "UNKNOWN - credit line transmission has not been verified."),
                ("Credit Line Type", "UNKNOWN - not inferred from settlement data."),
                ("Delivery", "UNKNOWN - requires source delivery evidence."),
            ],
        ),
        "token-confirmation": (
            "Internal Token Issuance Report",
            [
                ("Token Class", "UNKNOWN - issuance and underlying settlement not verified."),
                ("Reported Settlement Amount", f"{f['amount']} {f['currency']}"),
                ("Anchor", "UNKNOWN - signature and chain anchoring not verified."),
            ],
        ),
        "comprehensive-recon": (
            "Comprehensive Reconciliation Report",
            [
                ("Nostro", "UNKNOWN - position reconciliation not verified."),
                ("Ledger", "UNKNOWN - ledger alignment not verified."),
                ("Credit Line", "UNKNOWN - deed matching not verified."),
                ("Tokens", "UNKNOWN - supply reconciliation not verified."),
                ("Payment", f"Reported amount {f['amount']} {f['currency']}; bank credit not verified."),
            ],
        ),
        "proof-of-payment": (
            "Internal Payment Report - Not Proof of Payment",
            [("Payment", f"Reported {f['amount']} {f['currency']} to {f['beneficiary']}; outcome UNKNOWN.")],
        ),
        "transfer-slip": (
            "Transfer Slip",
            [("Transfer", f"Reported UETR {f['uetr']} | Confirmation {f['confirmation']}")],
        ),
        "ott-remittance": (
            "OTT Remittance Advice",
            [("OTT", "UNKNOWN - remittance and corridor routing not verified.")],
        ),
        "bank-acknowledgement": (
            "Internal Bank Acknowledgement Report",
            [("ACK", "UNKNOWN - bank receipt and booking not verified.")],
        ),
        "settlement-confirmation": (
            "Internal Settlement Report",
            [("Settlement", f"Reported status {f['status']}; settlement outcome UNKNOWN.")],
        ),
        "mt910": (
            "Internal MT910 Evidence Report",
            [
                ("MT910", "UNKNOWN - no SWIFT message is synthesized from settlement fields."),
            ],
        ),
        "mt950": (
            "Internal MT950 Evidence Report",
            [
                ("MT950", "UNKNOWN - statement entries and credit not verified."),
            ],
        ),
        "statement-extract-sender": (
            "Internal Sender Statement Report",
            [("Debit Entry", "UNKNOWN - sender debit not verified.")],
        ),
        "statement-extract-beneficiary": (
            "Internal Beneficiary Statement Report",
            [("Credit Entry", "UNKNOWN - beneficiary credit not verified.")],
        ),
        "deposit-slip": ("Deposit Slip", [("Deposit", f"Amount {f['amount']} {f['currency']}")]),
        "wire-confirmation": ("Internal Wire Report", [("Wire", "UNKNOWN - wire execution not verified.")]),
        "mt103-confirmation": ("Internal MT103 Evidence Report", [("MT103", "UNKNOWN - transfer message not verified.")]),
        "release-notes": ("Release Notes", [("Release", "UNKNOWN - treasury release and underlying settlement not verified.")]),
    }

    if doc_type == "pay-pack-v777":
        return generate_pay_pack_v777(settlement)

    if doc_type not in templates:
        title = f"Internal Report: {doc_type}"
        return _text_pdf([("Supplied Record", _plain_body(title, settlement))], title)

    title, sections = templates[doc_type]
    if HAS_REPORTLAB:
        return _build_reportlab_pdf(title, settlement, sections)
    return _text_pdf(
        [("Supplied Record", _plain_body(title, settlement, "\n".join(t for _, t in sections)))],
        title,
    )


def generate_pay_pack_v777(settlement: dict[str, Any]) -> bytes:
    """Consolidated internal Pay Pack with reported fields and supplied evidence."""
    f = _deal_fields(settlement)
    doc_types = [
        "payslip",
        "credit-line-confirmation",
        "token-confirmation",
        "comprehensive-recon",
        "proof-of-payment",
        "transfer-slip",
        "ott-remittance",
        "bank-acknowledgement",
        "settlement-confirmation",
        "mt910",
        "mt950",
        "statement-extract-sender",
        "statement-extract-beneficiary",
    ]
    if not HAS_REPORTLAB:
        parts = [f"INTERNAL PAY PACK v{PAY_PACK_VERSION}", _seal_footer(), ""]
        for dt in doc_types:
            parts.append(_plain_body(dt.replace("-", " ").title(), settlement))
            parts.append("---")
        return _text_pdf([("Supplied Records", "\n".join(parts))], f"Internal Pay Pack v{PAY_PACK_VERSION}")

    sections: list[tuple[str, str]] = [
        ("Pay Pack Index", f"Consolidated settlement archive v{PAY_PACK_VERSION} for KoreId {f['koreId']}."),
    ]
    for dt in doc_types:
        title = dt.replace("-", " ").title()
        sections.append((title, "Internal report section; verified outcome UNKNOWN. See supplied records and evidence."))
    sections.append(
        (
            "Internal Document Index",
            json.dumps(
                {
                    "version": PAY_PACK_VERSION,
                    "koreId": f["koreId"],
                    "uetr": f["uetr"],
                    "documents": doc_types,
                    "verification": "UNKNOWN",
                    "document_origin": "INTERNAL_REPORT",
                },
                indent=2,
            ),
        )
    )
    return _build_reportlab_pdf(f"INTERNAL PAY PACK v{PAY_PACK_VERSION}", settlement, sections)
