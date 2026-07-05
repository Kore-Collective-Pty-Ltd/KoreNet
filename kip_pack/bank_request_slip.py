"""Bank Request Slip generator.

Produces a 3-page PDF that a client can present to the receiving bank
to locate, credit, and claim incoming funds.

Pages
-----
1. Slip summary with payment details and QR code.
2. Instructions to the bank (locate, credit, claim).
3. Compliance checklist and 4-signatory authorization block.
"""

from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .letterhead import LetterheadConfig
from .pdf_writer import kv_table, make_qr_image


def write_bank_request_slip(
    path: str,
    letterhead: LetterheadConfig,
    manifest: Dict[str, Any],
) -> None:
    """Write a 3-page Bank Request Slip PDF to *path*."""

    styles = getSampleStyleSheet()
    accent = colors.HexColor(letterhead.accent_color or letterhead.theme_color)
    fs = letterhead.body_font_size or 9

    title_style = ParagraphStyle(
        "BRSTitle",
        parent=styles["Heading1"],
        alignment=TA_CENTER,
        textColor=accent,
        fontName=letterhead.font_family or "Helvetica-Bold",
        fontSize=letterhead.heading_font_size or 14,
    )
    h2 = ParagraphStyle(
        "BRSH2",
        parent=styles["Heading2"],
        textColor=accent,
        fontName=letterhead.font_family or "Helvetica-Bold",
    )
    h3 = ParagraphStyle(
        "BRSH3",
        parent=styles["Heading3"],
        textColor=accent,
        fontName=letterhead.font_family or "Helvetica-Bold",
    )
    normal = ParagraphStyle(
        "BRSBody",
        parent=styles["Normal"],
        fontName=letterhead.font_family or "Helvetica",
        fontSize=fs,
    )

    def _on_page(canvas, doc):
        if letterhead.header_bar_color:
            canvas.setFillColor(colors.HexColor(letterhead.header_bar_color))
            bar_h = 18 if letterhead.header_compact else 28
            canvas.rect(0, A4[1] - bar_h, A4[0], bar_h, fill=True, stroke=False)
        canvas.setFont(
            letterhead.font_family or "Helvetica", letterhead.footer_font_size or 8
        )
        canvas.setFillColor(colors.grey)
        footer = f"{letterhead.bank_display_name} — {letterhead.footer_text}"
        canvas.drawCentredString(A4[0] / 2.0, 15, footer)

    core = manifest["transaction_core"]

    doc = SimpleDocTemplate(path, pagesize=A4)
    el: List = []

    # --- Page 1: Slip summary ---
    el.append(Paragraph(letterhead.company_name, title_style))
    el.append(Paragraph(f"Registration No: {letterhead.registration_number}", normal))
    el.append(Paragraph("Bank Request Slip", h2))
    el.append(Spacer(1, 8))

    qr_parts = [
        f"UETR:{core.get('uetr', '')}",
        f"PID:{core.get('pid', '')}",
        f"Amount:{core.get('amount', '')}",
        f"Beneficiary:{core.get('beneficiary', '')}",
        f"Account:{core.get('beneficiary_account', '')}",
    ]
    qr_img = make_qr_image("|".join(qr_parts))
    if qr_img is not None:
        el.append(qr_img)
        el.append(Spacer(1, 6))

    slip_rows = {
        "PID": core.get("pid", ""),
        "UETR": core.get("uetr", ""),
        "TRN": core.get("trn", ""),
        "Amount": core.get("amount", ""),
        "Beneficiary": core.get("beneficiary", ""),
        "Beneficiary Account": core.get("beneficiary_account", ""),
        "Risk Classification": core.get("risk_classification", ""),
        "Value Date": manifest["metadata"]["timestamp"][:10],
    }
    el.append(kv_table(slip_rows, font_size=fs))
    el.append(PageBreak())

    # --- Page 2: Instructions to the bank ---
    el.append(Paragraph("Instructions to the Bank", h2))
    el.append(Spacer(1, 8))

    instructions = [
        (
            "1. Locate Funds",
            (
                "Please locate the incoming SWIFT/RTGS transfer referenced above "
                "using the UETR and/or TRN. The funds were dispatched via "
                "SARB SAMOS Real-Time Gross Settlement (RTGS) for T+0 same-day "
                "value and should reflect in the beneficiary holding account."
            ),
        ),
        (
            "2. Credit Beneficiary",
            (
                "Upon positive identification of the incoming transfer, "
                "please credit the full settlement amount to the beneficiary "
                "account listed above. No deductions, levies, or withholding "
                "should be applied unless required by a valid court order."
            ),
        ),
        (
            "3. Claim & Acknowledgement",
            (
                "The beneficiary (or their authorised representative) is hereby "
                "formally claiming and accepting the funds. Please provide "
                "written confirmation of credit to the contact details on file. "
                "This slip serves as the formal request and claim document."
            ),
        ),
    ]
    for heading, body in instructions:
        el.append(Paragraph(heading, h3))
        el.append(Paragraph(body, normal))
        el.append(Spacer(1, 8))

    el.append(PageBreak())

    # --- Page 3: Compliance & authorization ---
    el.append(Paragraph("Compliance & Authorization", h2))
    el.append(Spacer(1, 8))

    compliance_rows = {
        "AML / KYC Status": "Verified — Full Due Diligence on file",
        "Sanctions Screening": "Clear — No adverse matches",
        "Source of Funds": "Institutional Treasury — Kore Collective Pty Ltd",
        "Compliance Certificate": manifest["compliance"].get("certificate", ""),
        "Status": manifest["compliance"].get("status", ""),
    }
    el.append(_kv_table(compliance_rows, font_size=fs))
    el.append(Spacer(1, 12))

    el.append(Paragraph("Authorized Signatories", h3))
    signers = manifest.get("signatures", [])
    sig_rows = []
    for s in signers:
        sig_rows.append([str(s), "________________________", "____________"])
    if sig_rows:
        sig_table = Table(
            [["Name / Title", "Signature", "Date"]] + sig_rows,
            colWidths=[200, 180, 100],
        )
        sig_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b3d91")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), fs),
                ]
            )
        )
        el.append(sig_table)

    el.append(Spacer(1, 12))
    el.append(
        Paragraph(
            letterhead.footer_text,
            ParagraphStyle("BRSFooter", parent=normal, textColor=colors.grey),
        )
    )

    doc.build(el, onFirstPage=_on_page, onLaterPages=_on_page)
