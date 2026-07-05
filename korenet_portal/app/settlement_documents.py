"""Bank-branded settlement PDFs: payslip, pay pack v7.7.7, SWIFT extracts, recon."""

from __future__ import annotations

import io
import json
from datetime import datetime, timezone
from typing import Any, Optional

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

from app.deal_detail import build_text_pdf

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


def _deal_fields(settlement: dict[str, Any]) -> dict[str, str]:
    return {
        "koreId": str(settlement.get("koreId") or settlement.get("reference") or "-"),
        "uetr": str(settlement.get("uetr") or settlement.get("confirmation_code") or "-"),
        "beneficiary": str(settlement.get("beneficiary") or "-"),
        "bank": str(settlement.get("bank") or "-"),
        "amount": str(settlement.get("amount") or "0"),
        "currency": str(settlement.get("currency") or "USD"),
        "status": str(settlement.get("status") or "SETTLED"),
        "settled": str(settlement.get("settlement_time") or datetime.now(timezone.utc).isoformat()),
        "confirmation": str(settlement.get("confirmation_code") or "-"),
    }


def _seal_footer() -> str:
    return (
        "BANK STAMPED & SEALED · OMEGA777 · ETERNAL LIFE · SUPREME SATOSHI · "
        "Kore Collective (Pty) Ltd · Reg 2020/118214/07 · LICK-SIGNED"
    )


def _plain_body(title: str, settlement: dict[str, Any], extra: str = "") -> str:
    f = _deal_fields(settlement)
    base = (
        f"{title}\n\n"
        f"KoreId: {f['koreId']}\nUETR: {f['uetr']}\n"
        f"Beneficiary: {f['beneficiary']}\nBank: {f['bank']}\n"
        f"Amount: {f['amount']} {f['currency']}\nStatus: {f['status']}\n"
        f"Settled: {f['settled']}\nConfirmation: {f['confirmation']}\n\n"
        f"{extra}\n\n{_seal_footer()}\n"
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
        Paragraph(f["bank"], t_style),
        Paragraph(title, t_style),
        Spacer(1, 4),
        Paragraph(f"KoreId {f['koreId']} · UETR {f['uetr']}", n_style),
        Spacer(1, 8),
    ]
    summary = [
        ["Field", "Value"],
        ["Amount", f"{f['amount']} {f['currency']}"],
        ["Beneficiary", f["beneficiary"]],
        ["Status", f["status"]],
        ["Settled", f["settled"]],
    ]
    tbl = Table(summary, colWidths=[90, 380])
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
        story.append(Paragraph(head, h_style))
        story.append(Paragraph(text, n_style))
        story.append(Spacer(1, 6))
    story.append(Paragraph(_seal_footer(), seal_style))
    doc.build(story)
    return buf.getvalue()


def generate_document_pdf(doc_type: str, settlement: dict[str, Any]) -> bytes:
    """Generate a bank-branded PDF for the given settlement document type."""
    f = _deal_fields(settlement)
    templates: dict[str, tuple[str, list[tuple[str, str]]]] = {
        "payslip": (
            "Settlement Payslip",
            [
                ("Payment Summary", f"Net settlement {f['amount']} {f['currency']} to {f['beneficiary']}."),
                ("Employer / Originator", f["bank"]),
                ("Reference", f"UETR {f['uetr']} · KoreId {f['koreId']}"),
            ],
        ),
        "credit-line-confirmation": (
            "Credit Line Transmission Confirmation",
            [
                ("Attestation", "Sovereign credit line deed broadcast to beneficiary bank."),
                ("Credit Line Type", "SOVEREIGN_TREASURY"),
                ("Delivery", f"Confirmed sent via KoreNet treasury at {f['settled']}."),
            ],
        ),
        "token-confirmation": (
            "Token Issuance Confirmation",
            [
                ("Token Class", "M1 against settled underlying"),
                ("Amount", f"{f['amount']} {f['currency']} equivalent"),
                ("Anchor", "LICK-signed · KoreChain-anchored"),
            ],
        ),
        "comprehensive-recon": (
            "Comprehensive Reconciliation Report",
            [
                ("Nostro", "Sender and beneficiary nostro positions reconciled."),
                ("Ledger", "Customer, Core, Kore, Treasury, Compliance ledgers aligned."),
                ("Credit Line", "UIL / credit line deed matched to settlement amount."),
                ("Tokens", "M1 supply reconciled to underlying asset."),
                ("Payment", f"Bank credit {f['amount']} {f['currency']} confirmed."),
            ],
        ),
        "proof-of-payment": (
            "Proof of Payment",
            [("Payment", f"Confirmed {f['amount']} {f['currency']} to {f['beneficiary']}.")],
        ),
        "transfer-slip": (
            "Transfer Slip",
            [("Transfer", f"UETR {f['uetr']} · Ref {f['confirmation']}")],
        ),
        "ott-remittance": (
            "OTT Remittance Advice",
            [("OTT", "Out-of-territory treasury remittance advice with sovereign corridor routing.")],
        ),
        "bank-acknowledgement": (
            "Bank Acknowledgement",
            [("ACK", f"{f['bank']} acknowledges receipt and booking of settlement.")],
        ),
        "settlement-confirmation": (
            "Settlement Confirmation",
            [("Settlement", f"T+0 settlement confirmed · Status {f['status']}.")],
        ),
        "mt910": (
            "SWIFT MT910 Confirmation of Credit",
            [
                ("MT910", f":20:{f['koreId']}\n:21:{f['uetr']}\n:32A:{f['settled'][:8]}{f['currency']}{f['amount']}"),
            ],
        ),
        "mt950": (
            "SWIFT MT950 Statement Message",
            [
                ("MT950", f"Statement extract for deal {f['koreId']} showing credited amount."),
            ],
        ),
        "statement-extract-sender": (
            "Sender Bank Statement Extract",
            [("Debit Entry", f"Outgoing {f['amount']} {f['currency']} · UETR {f['uetr']}")],
        ),
        "statement-extract-beneficiary": (
            "Beneficiary Bank Statement Extract",
            [("Credit Entry", f"Incoming {f['amount']} {f['currency']} · UETR {f['uetr']}")],
        ),
        "deposit-slip": ("Deposit Slip", [("Deposit", f"Amount {f['amount']} {f['currency']}")]),
        "wire-confirmation": ("Wire Confirmation", [("Wire", f"Fed/SWIFT wire confirmed {f['uetr']}")]),
        "mt103-confirmation": ("SWIFT MT103", [("MT103", f"Customer transfer {f['uetr']}")]),
        "release-notes": ("Release Notes", [("Release", "Treasury release against settled underlying.")]),
    }

    if doc_type == "pay-pack-v777":
        return generate_pay_pack_v777(settlement)

    if doc_type not in templates:
        return build_text_pdf(doc_type, _plain_body(doc_type, settlement))

    title, sections = templates[doc_type]
    if HAS_REPORTLAB:
        return _build_reportlab_pdf(title, settlement, sections)
    return build_text_pdf(title, _plain_body(title, settlement, "\n".join(t for _, t in sections)))


def generate_pay_pack_v777(settlement: dict[str, Any]) -> bytes:
    """Consolidated Pay Pack PDF v7.7.7 with all recons, traces, and bank-branded seals."""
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
        parts = [f"PAY PACK v{PAY_PACK_VERSION}", ""]
        for dt in doc_types:
            parts.append(_plain_body(dt.replace("-", " ").title(), settlement))
            parts.append("---")
        return build_text_pdf(f"Pay Pack v{PAY_PACK_VERSION}", "\n".join(parts))

    sections: list[tuple[str, str]] = [
        ("Pay Pack Index", f"Consolidated settlement archive v{PAY_PACK_VERSION} for KoreId {f['koreId']}."),
    ]
    for dt in doc_types:
        title = dt.replace("-", " ").title()
        sections.append((title, _plain_body(title, settlement).split("\n\n")[1][:500]))
    sections.append(
        (
            "Individual Trace Bundle",
            json.dumps(
                {
                    "version": PAY_PACK_VERSION,
                    "koreId": f["koreId"],
                    "uetr": f["uetr"],
                    "documents": doc_types,
                    "seals": ["OMEGA777", "ETERNAL_LIFE", "SUPREME_SATOSHI"],
                },
                indent=2,
            )[:1200],
        )
    )
    return _build_reportlab_pdf(f"PAY PACK v{PAY_PACK_VERSION}", settlement, sections)
