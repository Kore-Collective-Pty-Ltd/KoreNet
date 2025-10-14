import argparse
import json
import logging
import os
from datetime import datetime, timezone
from typing import Optional

from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import mm
import pandas as pd
from openpyxl.utils import get_column_letter
from openpyxl.styles import Font
import PyPDF2
from reportlab.platypus import KeepTogether


# ===============================
# 1. Define the Full JSON Payload
# ===============================
kip_workflow = {
    "kip_workflow_full_integration": {
        "metadata": {
            "report_id": "KIP_FULL_" + datetime.now().strftime("%Y%m%d_%H%M%S"),
            "generated_by": "KIP-Workflow-Python-Generator",
            # Replace deprecated utcnow() with timezone-aware now()
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "compliance_status": "Approved"
        },
        "documentation": {
            "1_core_workflow_layers": {
                "data_input_layer": "Accepts raw transaction data (JSON, CSV, API feeds). Normalizes into unified KIP schema. Applies validation rules (amount, date, ISO20022 format).",
                "processing_layer": "Maps validated data into KIP General Ledger. Runs accounting logic (debits/credits). Triggers posting to Core Banking System (CBS).",
                "compliance_and_regulatory_layer": "Runs AML checks, applies KYC validation, ensures FATF, OFAC, SEC, EU-ESMA, MAS, FCA, BIS standards. UCC-1, IBOE, and Smart Contracts Bill of Lading included.",
                "approval_layer": "Multi-signatory workflow (checker/maker/approver). Audit trails logged in immutable blockchain record. Regulatory reporting hooks enabled (SWIFT, SEPA, Fedwire, RTGS).",
                "composite_alliance_layer": "Connects with Central Banks, Private Banks, Forex desks. Integrates with TradeFi, Wise, Revolut, Amex, Visa, Mastercard, UnionPay. Supports Digital Asset Custody (USDT, BNB, ETH, BTC, Sovereign Coins)."
            },
            "2_reporting_layer": {
                "formats": ["PDF", "XLSX", "JSON", "CSV"],
                "table_formatting": "Word-wrapped cells to prevent overflow.",
                "headers": ["ReportID", "GeneratedBy", "Timestamp", "ComplianceStatus"]
            },
            "3_integration_modules": {
                "api_gateway": ["REST", "gRPC"],
                "smart_contracts": ["Ethereum", "BSC", "Solana", "Hyperledger"],
                "master_wallet_system": "Segregated Hot/Cold wallets",
                "settlement_engine": {
                    "fiat_cash_settlement": True,
                    "digital_asset_settlement": True,
                    "hybrid_cross_border_instant_settlement": True
                }
            },
            "4_security_and_audit": {
                "encryption": ["AES-256", "Quantum-Resistant"],
                "signatures": ["SHA-3", "ECC"],
                "identity": "Multi-factor identity via KoreID",
                "logging": "Immutable logging via KoreVault"
            },
            "5_json_generator_integration": {
                "produces": [
                    "ISO20022 messages (pacs.008, pain.001)",
                    "Compliance metadata (AML/KYC flags)",
                    "Approval workflow states (Draft → Pending → Approved → Settled)",
                    "Report schema with word wrapping enabled"
                ]
            },
            "6_compliance_and_approval": {
                "basel_alignment": "Basel III / IV",
                "jurisdictional_scope": ["US", "EU", "APAC", "MENA"],
                "audit_ready": ["SEC", "ESMA", "MAS", "FCA", "BIS"],
                "composite_alliance_coverage": ["Centralized Banks", "DeFi Protocols", "Private Equity", "Trade Finance"]
            }
        },
        "runtime_config": {
            "word_wrap_enabled": True,
            "export_formats": ["pdf", "xlsx", "json", "csv"],
            "approval_flow": ["draft", "pending", "approved", "settled"],
            "regulatory_hooks": ["swift", "sepa", "fedwire", "rtgs"],
            "security": {
                "enable_encryption": True,
                "enable_multisig": True,
                "audit_trail": True
            }
        }
    }
}


# ===============================
# 2. Save JSON to File
# ===============================
def save_json(output_dir, data):
    logger = logging.getLogger(__name__)
    os.makedirs(output_dir, exist_ok=True)
    json_path = os.path.join(output_dir, "kip_workflow_full_integration.json")
    logger.info("Writing JSON to %s", json_path)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    logger.info("JSON written to: %s", json_path)
    return json_path


# ===============================
# 3. Generate PDF with Word-Wrapped Table
# ===============================
def generate_pdf(output_dir, data):
    logger = logging.getLogger(__name__)
    os.makedirs(output_dir, exist_ok=True)
    pdf_path = os.path.join(output_dir, "kip_workflow_report.pdf")
    logger.info("Generating PDF at %s", pdf_path)
    # custom on-page canvas to draw footer page numbers
    from reportlab.pdfgen import canvas

    def _footer(canvas_obj, doc_obj):
        canvas_obj.saveState()
        footer_text = f"Page {doc_obj.page}"
        canvas_obj.setFont('Helvetica', 8)
        canvas_obj.setFillColor(colors.grey)
        width, height = A4
        canvas_obj.drawCentredString(width / 2.0, 12 * mm, footer_text)
        canvas_obj.restoreState()

    doc = SimpleDocTemplate(
        pdf_path, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=20 * mm
    )
    styles = getSampleStyleSheet()
    body_style = styles["Normal"]
    body_style.fontSize = 9
    body_style.leading = 11
    title_style = ParagraphStyle("Title", parent=styles["Heading1"], alignment=1, spaceAfter=6)
    meta_style = ParagraphStyle("Meta", parent=styles["Normal"], fontSize=8, textColor=colors.darkgrey)

    elements = []
    # Title
    elements.append(Paragraph("KIP Workflow Full Integration Report", title_style))
    elements.append(Spacer(1, 4))

    # Metadata block
    meta = data.get("kip_workflow_full_integration", {}).get("metadata", {})
    meta_lines = [
        f"Report ID: {meta.get('report_id','')}",
        f"Generated By: {meta.get('generated_by','')}",
        f"Timestamp: {meta.get('timestamp','')}",
        f"Compliance: {meta.get('compliance_status','')}",
    ]
    elements.append(Paragraph("<br/>".join(meta_lines), meta_style))
    elements.append(Spacer(1, 6))

    # Build per-section content and add bookmarks
    documentation = data["kip_workflow_full_integration"]["documentation"]
    # Create a simple TOC (no page numbers) at the top
    elements.append(Paragraph("<b>Contents</b>", styles["Heading2"]))
    for section in documentation.keys():
        elements.append(Paragraph(str(section), body_style))
    elements.append(PageBreak())

    # For each top-level section, create a section page with details and bookmark
    # We'll add outline/bookmark entries during build using the canvas available in afterFlowable
    def _after_flowable(flowable):
        try:
            if hasattr(flowable, "getPlainText") and getattr(flowable, "style", None) is not None:
                txt = flowable.getPlainText()
                if flowable.style.name == "Heading2":
                    # create a safe key for the bookmark
                    key = f"bookmark_{abs(hash(txt))}"
                    try:
                        # doc.canv is the current canvas during build; bookmark current page and add outline
                        doc.canv.bookmarkPage(key)
                        doc.canv.addOutlineEntry(txt, key, level=0, closed=False)
                    except Exception:
                        # if canvas operations fail, ignore but continue
                        pass
        except Exception:
            pass

    # Attach the afterFlowable callback to the doc
    doc.afterFlowable = _after_flowable

    for section, details in documentation.items():
        # Section heading
        h = Paragraph(section, styles["Heading2"])
        # Keep section together if small
        section_flowables = [h, Spacer(1, 4)]
        if isinstance(details, dict):
            for key, value in details.items():
                section_flowables.append(Paragraph(f"<b>{key}</b>", styles["Heading4"]))
                section_flowables.append(Paragraph(str(value), body_style))
                section_flowables.append(Spacer(1, 4))
        else:
            section_flowables.append(Paragraph(str(details), body_style))

        elements.append(KeepTogether(section_flowables))
        elements.append(PageBreak())
    doc.build(elements, onFirstPage=_footer, onLaterPages=_footer)
    logger.info("PDF written to: %s", pdf_path)

    # Post-process PDF to ensure bookmarks/outlines exist and point to the correct pages.
    try:
        section_titles = list(documentation.keys())
        _post_process_pdf_add_bookmarks(pdf_path, section_titles)
    except Exception as e:
        logger.warning("PDF post-processing for bookmarks failed: %s", e)

    return pdf_path


def _post_process_pdf_add_bookmarks(pdf_path: str, section_titles):
    """Post-process a PDF to add bookmark entries for each section title.
    This function searches each page for the section title text and adds a bookmark to that page.
    It uses PyPDF2 and attempts to call either modern or legacy API (`add_outline_item` or `addBookmark`)."""
    try:
        reader = PyPDF2.PdfReader(pdf_path)
    except Exception:
        return

    writer = PyPDF2.PdfWriter()
    # copy pages
    for p in reader.pages:
        writer.add_page(p)

    # find page indexes for titles
    page_texts = []
    for p in reader.pages:
        try:
            page_texts.append(p.extract_text() or "")
        except Exception:
            page_texts.append("")

    # Add outlines/bookmarks where we find the title
    for title in section_titles:
        found_index = None
        for i, txt in enumerate(page_texts):
            if title in txt:
                found_index = i
                break
        if found_index is not None:
            try:
                # modern PyPDF2
                writer.add_outline_item(title, found_index)
            except Exception:
                try:
                    # legacy API
                    writer.addBookmark(title, found_index)
                except Exception:
                    # give up for this title
                    pass

    # write back to file (atomic replace)
    import tempfile
    import shutil

    fd, tmpf = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)
    with open(tmpf, "wb") as out_f:
        writer.write(out_f)
    shutil.move(tmpf, pdf_path)


# ===============================
# 4. Generate Excel & CSV
# ===============================
def generate_tabular_outputs(output_dir, data, formats=("xlsx", "csv")):
    logger = logging.getLogger(__name__)
    os.makedirs(output_dir, exist_ok=True)
    paths = {}
    documentation = data["kip_workflow_full_integration"]["documentation"]
    grouped = {}
    flat_rows = []
    for section, details in documentation.items():
        rows = []
        if isinstance(details, dict):
            for key, value in details.items():
                rows.append({"Key": key, "Value": value})
                flat_rows.append({"Section": section, "Key": key, "Value": value})
        else:
            rows.append({"Key": section, "Value": details})
            flat_rows.append({"Section": section, "Key": "", "Value": details})
        grouped[section] = rows

    # For Excel: create one sheet per top-level section
    if "xlsx" in formats:
        excel_path = os.path.join(output_dir, "kip_workflow_report.xlsx")
        logger.info("Writing XLSX to %s", excel_path)
        with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
            for section, rows in grouped.items():
                sheet_name = section if len(section) <= 31 else section[:28] + "..."
                df_sheet = pd.DataFrame(rows)
                df_sheet.to_excel(writer, sheet_name=sheet_name, index=False)

        # post-process with openpyxl to bold headers and auto-fit columns
        try:
            from openpyxl import load_workbook

            wb = load_workbook(excel_path)
            for sheet in wb.sheetnames:
                ws = wb[sheet]
                # bold header
                if ws.max_row >= 1:
                    for cell in ws[1]:
                        cell.font = Font(bold=True)
                # auto column width
                for col in ws.columns:
                    max_length = 0
                    column = col[0].column
                    for cell in col:
                        try:
                            value = str(cell.value) if cell.value is not None else ""
                        except Exception:
                            value = ""
                        if len(value) > max_length:
                            max_length = len(value)
                    adjusted_width = (max_length + 2)
                    ws.column_dimensions[get_column_letter(column)].width = adjusted_width
            wb.save(excel_path)
        except Exception as e:
            logger.warning("Failed to post-process XLSX formatting: %s", e)

        paths["xlsx"] = excel_path
        logger.info("XLSX written to: %s", excel_path)

    # For CSV: produce a flattened CSV with section/key/value rows
    if "csv" in formats:
        csv_path = os.path.join(output_dir, "kip_workflow_report.csv")
        logger.info("Writing CSV to %s", csv_path)
        pd.DataFrame(flat_rows).to_csv(csv_path, index=False)
        paths["csv"] = csv_path
        logger.info("CSV written to: %s", csv_path)

    return paths


def parse_args():
    parser = argparse.ArgumentParser(description="Generate KIP workflow reports (JSON, PDF, XLSX, CSV)")
    parser.add_argument(
        "--output-dir", "-o", default=os.path.join(os.path.dirname(__file__), "..", "kip_reports"), help="Output directory for reports"
    )
    parser.add_argument("--formats", "-f", default="pdf,xlsx,csv,json", help="Comma-separated list of formats to generate: pdf,xlsx,csv,json")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing outputs if present")
    parser.add_argument("--data-file", type=str, help="Path to a JSON file to load data from instead of built-in sample")
    parser.add_argument("--sections", type=str, help="Comma-separated list of top-level documentation sections to include (by key)")
    return parser.parse_args()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logger = logging.getLogger(__name__)
    args = parse_args()
    output_dir = os.path.abspath(args.output_dir)
    formats = [s.strip().lower() for s in args.formats.split(",") if s.strip()]
    overwrite = args.overwrite
    data_file = args.data_file

    logger.info("Output dir: %s", output_dir)
    logger.info("Formats: %s", formats)

    if data_file:
        logger.info("Loading data from %s", data_file)
        with open(data_file, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = kip_workflow

    # Filter sections if requested
    if args.sections:
        requested = [s.strip() for s in args.sections.split(",") if s.strip()]
        logger.info("Filtering to sections: %s", requested)
        new_docs = {}
        all_docs = data["kip_workflow_full_integration"]["documentation"]
        for sec in requested:
            if sec in all_docs:
                new_docs[sec] = all_docs[sec]
            else:
                logger.warning("Requested section '%s' not found in documentation", sec)
        data = {"kip_workflow_full_integration": {**data["kip_workflow_full_integration"], "documentation": new_docs}}

    written = {}
    # JSON
    if "json" in formats:
        json_path = os.path.join(output_dir, "kip_workflow_full_integration.json")
        if overwrite or not os.path.exists(json_path):
            written["json"] = save_json(output_dir, data)
        else:
            logger.info("JSON exists at %s and --overwrite not set; skipping JSON write", json_path)

    # PDF
    if "pdf" in formats:
        pdf_path = os.path.join(output_dir, "kip_workflow_report.pdf")
        if overwrite or not os.path.exists(pdf_path):
            written["pdf"] = generate_pdf(output_dir, data)
        else:
            logger.info("PDF exists at %s and --overwrite not set; skipping PDF generation", pdf_path)

    # xlsx/csv
    tab_formats = [f for f in ("xlsx", "csv") if f in formats]
    if tab_formats:
        tab_paths = generate_tabular_outputs(output_dir, data, formats=tab_formats)
        written.update(tab_paths)

    logger.info("[COMPLETE] Generated files:")
    for k, v in written.items():
        logger.info("- %s : %s", k, v)


if __name__ == '__main__':
    main()


def generate_reports(output_dir, formats=("pdf", "xlsx", "csv", "json")):
    """Programmatic entrypoint for generating reports. Returns dict of generated file paths."""
    output_dir = os.path.abspath(output_dir)
    # allow formats as list or comma-separated
    if isinstance(formats, str):
        formats = [s.strip().lower() for s in formats.split(",") if s.strip()]

    # default data
    data = kip_workflow

    written = {}

    # JSON
    if "json" in formats:
        written["json"] = save_json(output_dir, data)

    # PDF
    if "pdf" in formats:
        written["pdf"] = generate_pdf(output_dir, data)

    # xlsx/csv
    tab_formats = [f for f in ("xlsx", "csv") if f in formats]
    if tab_formats:
        tab_paths = generate_tabular_outputs(output_dir, data, formats=tab_formats)
        written.update(tab_paths)

    return written
