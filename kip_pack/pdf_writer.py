import io
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

try:
    import qrcode
except ImportError:  # pragma: no cover
    qrcode = None  # type: ignore[assignment]

from .letterhead import LetterheadConfig


def make_qr_image(
    data: str,
    size: float = 90,
) -> "Image | None":
    """Generate a QR code as a ReportLab *Image* flowable.

    Returns ``None`` when the ``qrcode`` library is unavailable so callers
    can degrade gracefully.
    """
    if qrcode is None:
        return None
    qr = qrcode.QRCode(version=1, box_size=10, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return Image(buf, width=size, height=size)


def kv_table(data: Dict[str, Any], col1=160, col2=360, font_size=8):
    rows = [["Field", "Value"]]
    for k, v in data.items():
        rows.append([str(k), str(v)])
    t = Table(rows, colWidths=[col1, col2])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.black),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 0), (-1, -1), font_size),
            ]
        )
    )
    return t


def write_pdf(
    path: str,
    letterhead: LetterheadConfig,
    manifest: Dict[str, Any],
    slip: bool = False,
) -> None:
    styles = getSampleStyleSheet()
    accent = colors.HexColor(letterhead.accent_color or letterhead.theme_color)
    title_style = ParagraphStyle(
        "Title",
        parent=styles["Heading1"],
        alignment=TA_CENTER,
        textColor=accent,
        fontName=letterhead.font_family or "Helvetica-Bold",
        fontSize=letterhead.heading_font_size or 14,
    )
    h2 = ParagraphStyle(
        "H2",
        parent=styles["Heading2"],
        textColor=accent,
        fontName=letterhead.font_family or "Helvetica-Bold",
    )
    h3 = ParagraphStyle(
        "H3",
        parent=styles["Heading3"],
        textColor=accent,
        fontName=letterhead.font_family or "Helvetica-Bold",
    )
    normal = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName=letterhead.font_family or "Helvetica",
        fontSize=letterhead.body_font_size or 9,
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

    doc = SimpleDocTemplate(path, pagesize=A4)
    el: List = []

    if letterhead.logo_path:
        try:
            el.append(Image(letterhead.logo_path, width=80, height=24))
        except Exception:
            pass

    el.append(Paragraph(letterhead.company_name, title_style))
    el.append(Paragraph(f"Registration No: {letterhead.registration_number}", normal))
    el.append(Paragraph(letterhead.header_title, h2))
    el.append(Spacer(1, 10))

    # QR code — standard on every document
    _qr_parts = [
        f"UETR:{manifest['transaction_core'].get('uetr', '')}",
        f"PID:{manifest['transaction_core'].get('pid', '')}",
        f"Amount:{manifest['transaction_core'].get('amount', '')}",
        f"Beneficiary:{manifest['transaction_core'].get('beneficiary', '')}",
        f"Account:{manifest['transaction_core'].get('beneficiary_account', '')}",
    ]
    qr_img = make_qr_image("|".join(_qr_parts))
    if qr_img is not None:
        el.append(qr_img)
        el.append(Spacer(1, 6))

    el.append(
        kv_table(
            {
                "Report ID": manifest["metadata"]["report_id"],
                "Timestamp": manifest["metadata"]["timestamp"],
                "Compliance": manifest["metadata"]["compliance_status"],
            },
            font_size=letterhead.body_font_size or 9,
        )
    )
    el.append(Spacer(1, 10))

    if slip:
        el.append(Paragraph("Payment Slip", h2))
        core = manifest["transaction_core"]
        key_rows = {
            "PID": core.get("pid", ""),
            "UETR": core.get("uetr", "")
            or manifest["transaction_core"].get("uetr", ""),
            "TRN": manifest["transaction_core"].get("trn", ""),
            "Amount": core.get("amount", ""),
            "Beneficiary": core.get("beneficiary", ""),
            "Beneficiary Account": core.get("beneficiary_account", ""),
            "Risk Classification": core.get("risk_classification", ""),
            "Value Date": manifest["metadata"]["timestamp"][:10],
        }
        el.append(kv_table(key_rows, font_size=letterhead.body_font_size or 9))
        el.append(Spacer(1, 8))
        el.append(Paragraph("Messaging Evidence (Summary)", h3))
        mt = manifest["messaging"].get("mt103", "")
        px = manifest["messaging"].get("pacs008", "")
        el.append(
            kv_table(
                {
                    "MT103": (mt[:300] + "...") if mt else "",
                    "PACS.008": (px[:300] + "...") if px else "",
                },
                font_size=letterhead.body_font_size or 9,
            )
        )
        el.append(Spacer(1, 8))
        el.append(Paragraph("Signatories", h3))
        _sign_data = {"Signers": ", ".join(manifest.get("signatures", []))}
        if manifest.get("signature_override_applied"):
            _sign_data["Override"] = "Internal Operation – Signature override applied"
        el.append(kv_table(_sign_data, font_size=letterhead.body_font_size or 9))
        el.append(PageBreak())

    el.append(Paragraph("Transaction Core", h3))
    el.append(
        kv_table(
            manifest["transaction_core"], font_size=letterhead.body_font_size or 9
        )
    )
    el.append(Spacer(1, 10))
    el.append(Paragraph("Messaging Evidence", h3))
    el.append(
        kv_table(
            {
                "MT103": (
                    manifest["messaging"]["mt103"][:200] + "..."
                    if manifest["messaging"]["mt103"]
                    else ""
                ),
                "PACS.008": (
                    manifest["messaging"]["pacs008"][:200] + "..."
                    if manifest["messaging"]["pacs008"]
                    else ""
                ),
            },
            font_size=letterhead.body_font_size or 9,
        )
    )
    el.append(Spacer(1, 10))
    el.append(Paragraph("Vault Evidence", h3))
    el.append(
        kv_table(manifest["vault_evidence"], font_size=letterhead.body_font_size or 9)
    )
    el.append(Spacer(1, 10))
    el.append(Paragraph("Compliance & Approvals", h3))
    el.append(
        kv_table(manifest["compliance"], font_size=letterhead.body_font_size or 9)
    )
    el.append(Spacer(1, 10))
    el.append(Paragraph("Ledger & Notifications", h3))
    el.append(kv_table(manifest["ledgers"], font_size=letterhead.body_font_size or 9))
    el.append(PageBreak())
    el.append(Paragraph("Traces", h3))
    el.append(
        kv_table(
            {"Summary": str(manifest["traces"].get("sections", []))},
            font_size=letterhead.body_font_size or 9,
        )
    )
    el.append(Spacer(1, 10))
    el.append(Paragraph("Confirmations", h3))
    el.append(
        kv_table(manifest["confirmations"], font_size=letterhead.body_font_size or 9)
    )
    el.append(Spacer(1, 10))
    el.append(Paragraph("Assurance & Anchors", h3))
    el.append(
        kv_table(manifest["assurance"], font_size=letterhead.body_font_size or 9)
    )
    el.append(Spacer(1, 10))
    el.append(
        Paragraph(
            letterhead.footer_text,
            ParagraphStyle("I", parent=normal, textColor=colors.grey),
        )
    )
    doc.build(el, onFirstPage=_on_page, onLaterPages=_on_page)
