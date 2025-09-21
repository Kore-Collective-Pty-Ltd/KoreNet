import io
from typing import Dict, Any, List
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from .letterhead import LetterheadConfig

def _kv_table(data: Dict[str, Any], col1=160, col2=360):
    rows = [["Field", "Value"]]
    for k, v in data.items():
        rows.append([str(k), str(v)])
    t = Table(rows, colWidths=[col1, col2])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.black),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]))
    return t

def write_pdf(path: str, letterhead: LetterheadConfig, manifest: Dict[str, Any]) -> None:
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("T", parent=styles["Heading1"], alignment=TA_CENTER, textColor=colors.HexColor(letterhead.theme_color))
    doc = SimpleDocTemplate(path, pagesize=A4)
    el: List = []
    el.append(Paragraph(letterhead.company_name, title_style))
    el.append(Paragraph(f"Registration No: {letterhead.registration_number}", styles["Normal"]))
    el.append(Paragraph(letterhead.header_title, styles["Heading2"]))
    el.append(Spacer(1, 12))
    el.append(_kv_table({"Report ID": manifest["metadata"]["report_id"], "Timestamp": manifest["metadata"]["timestamp"], "Compliance": manifest["metadata"]["compliance_status"]}))
    el.append(Spacer(1, 12))
    el.append(Paragraph("Transaction Core", styles["Heading3"]))
    el.append(_kv_table(manifest["transaction_core"]))
    el.append(Spacer(1, 12))
    el.append(Paragraph("Messaging Evidence", styles["Heading3"]))
    el.append(_kv_table({"MT103": manifest["messaging"]["mt103"][:200] + "..." if manifest["messaging"]["mt103"] else "", "PACS.008": manifest["messaging"]["pacs008"][:200] + "..." if manifest["messaging"]["pacs008"] else ""}))
    el.append(Spacer(1, 12))
    el.append(Paragraph("Vault Evidence", styles["Heading3"]))
    el.append(_kv_table(manifest["vault_evidence"]))
    el.append(Spacer(1, 12))
    el.append(Paragraph("Compliance & Approvals", styles["Heading3"]))
    el.append(_kv_table(manifest["compliance"]))
    el.append(Spacer(1, 12))
    el.append(Paragraph("Ledger & Notifications", styles["Heading3"]))
    el.append(_kv_table(manifest["ledgers"]))
    el.append(PageBreak())
    el.append(Paragraph("Traces", styles["Heading3"]))
    el.append(_kv_table({"Summary": str(manifest["traces"].get("sections", []))}))
    el.append(Spacer(1, 12))
    el.append(Paragraph("Confirmations", styles["Heading3"]))
    el.append(_kv_table(manifest["confirmations"]))
    el.append(Spacer(1, 12))
    el.append(Paragraph("Assurance & Anchors", styles["Heading3"]))
    el.append(_kv_table(manifest["assurance"]))
    el.append(Spacer(1, 12))
    el.append(Paragraph(letterhead.footer_text, styles["Italic"]))
    doc.build(el)
