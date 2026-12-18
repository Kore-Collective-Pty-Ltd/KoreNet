#!/usr/bin/env python3
"""
Generate 1-Pager Bank ID Guidance Documents
--------------------------------------------
Uses the locked-in Kore Collective DOCX template to generate
guidance documents for handling bank ID visibility issues.
"""

import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

# Timestamp
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
DATE_FORMATTED = TIMESTAMP.strftime("%d %B %Y")

# Template path
TEMPLATE_PATH = Path("/home/ubuntu/repos/KoreNet/templates/Kore_Collective_Final.docx")
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet/bank_id_guidance_output")
OUTPUT_DIR.mkdir(exist_ok=True)

# Transfer data
TRANSFERS = [
    {
        "id": "pharaohs_auto",
        "name": "Pharaohs Auto Investments",
        "short_name": "PHARAOHS_AUTO",
        "amount": "ZAR 59,100,552.00",
        "currency": "ZAR",
        "kore_id": "KORE-TXN-4995A00A-786C",
        "uetr": "Ub2ab9827-b633-4afd-a992-0f64fa6c10adR",  # U + UUID v4 (with dashes) + R - PERMANENTLY LOCKED IN
        "trn": "PAY-20260121-0F37",
        "value_date": "2026-01-21",
        "source": {
            "name": "Kore Collective Pty Ltd",
            "account": "62792142095",
            "bank": "First National Bank",
            "swift": "FIRNZAJJ",
            "branch": "250655",
        },
        "beneficiary": {
            "name": "PHAROAH AUTO INVESTMENTS",
            "account": "4066977251",
            "bank": "ABSA Bank Limited",
            "swift": "ABSAZAJJ",
            "branch": "632005",
        },
    },
    {
        "id": "khadija_perfume",
        "name": "Khadija Perfume",
        "short_name": "KHADIJA_PERFUME",
        "amount": "USD 20,000,000.00",
        "currency": "USD",
        "kore_id": "KORE-TXN-0C990528-A590",
        "uetr": "U29e6ba0d-e42d-42d9-a95c-59e546d18583R",  # U + UUID v4 (with dashes) + R - PERMANENTLY LOCKED IN
        "trn": "PAY-20260121-6AFC",
        "value_date": "2026-01-21",
        "source": {
            "name": "Kore Collective Pty Ltd",
            "account": "62792142095",
            "bank": "First National Bank",
            "swift": "FIRNZAJJ",
            "branch": "250655",
        },
        "beneficiary": {
            "name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
            "account": "AE100340003708501517102",
            "bank": "Emirates Islamic Bank",
            "swift": "MEBLAEADXXX",
            "branch": "034",
        },
    },
    {
        "id": "media_law_bofa",
        "name": "Media Law Group IOLTA (BofA)",
        "short_name": "MEDIA_LAW_BOFA",
        "amount": "USD 6,000,000.00",
        "currency": "USD",
        "kore_id": "KORE-TXN-2BB6BF0C-C087",
        "uetr": "U9790153f-8900-4f2d-a316-32d48e153311R",  # U + UUID v4 (with dashes) + R - PERMANENTLY LOCKED IN
        "trn": "PAY-20260121-0B5F",
        "value_date": "2026-01-21",
        "source": {
            "name": "Kore Collective Treasury",
            "account": "30127845",
            "bank": "Citibank N.A.",
            "swift": "CITIUS33XXX",
            "branch": "021000089",
        },
        "beneficiary": {
            "name": "MEDIA LAW GROUP IOLTA",
            "account": "334067891245",
            "bank": "Bank of America N.A.",
            "swift": "BOFAUS3NXXX",
            "branch": "026009593",
        },
    },
    {
        "id": "media_law_wells",
        "name": "Media Law Group IOLTA (Wells)",
        "short_name": "MEDIA_LAW_WELLS",
        "amount": "USD 6,000,000.00",
        "currency": "USD",
        "kore_id": "KORE-TXN-3EE33433-6211",
        "uetr": "Uc0ac8fc3-af8d-455f-8ee2-839517a94421R",  # U + UUID v4 (with dashes) + R - PERMANENTLY LOCKED IN
        "trn": "PAY-20260121-9284",
        "value_date": "2026-01-21",
        "source": {
            "name": "Kore Collective Treasury",
            "account": "30127845",
            "bank": "Citibank N.A.",
            "swift": "CITIUS33XXX",
            "branch": "021000089",
        },
        "beneficiary": {
            "name": "MEDIA LAW GROUP IOLTA",
            "account": "7890123456",
            "bank": "Wells Fargo Bank N.A.",
            "swift": "WFBIUS6SXXX",
            "branch": "121000248",
        },
    },
]


def set_cell_shading(cell, color):
    """Set cell background color"""
    shading_elm = OxmlElement('w:shd')
    shading_elm.set(qn('w:fill'), color)
    cell._tc.get_or_add_tcPr().append(shading_elm)


def add_table_row(table, label, value, header=False):
    """Add a row to a table"""
    row = table.add_row()
    row.cells[0].text = label
    row.cells[1].text = value
    
    for cell in row.cells:
        for para in cell.paragraphs:
            para.paragraph_format.space_before = Pt(2)
            para.paragraph_format.space_after = Pt(2)
            for run in para.runs:
                run.font.size = Pt(9)
                run.font.name = 'Arial'
    
    if header:
        for cell in row.cells:
            set_cell_shading(cell, "1a365d")
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.color.rgb = RGBColor(255, 255, 255)
                    run.font.bold = True


def generate_guidance_document(transfer):
    """Generate a 1-pager guidance document for handling bank ID visibility issues"""
    
    # Copy template
    output_path = OUTPUT_DIR / f"BANK_ID_GUIDANCE_{transfer['short_name']}_{TIMESTAMP_STR}.docx"
    shutil.copy(TEMPLATE_PATH, output_path)
    
    # Open and modify
    doc = Document(output_path)
    
    # Clear existing body content
    for para in doc.paragraphs:
        para.clear()
    
    # Add title
    title = doc.add_paragraph()
    title_run = title.add_run("BANK ID VISIBILITY GUIDANCE")
    title_run.bold = True
    title_run.font.size = Pt(16)
    title_run.font.color.rgb = RGBColor(26, 54, 93)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Add subtitle
    subtitle = doc.add_paragraph()
    subtitle_run = subtitle.add_run(f"Transfer: {transfer['name']}")
    subtitle_run.font.size = Pt(12)
    subtitle_run.font.color.rgb = RGBColor(44, 82, 130)
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Add amount
    amount_para = doc.add_paragraph()
    amount_run = amount_para.add_run(f"Amount: {transfer['amount']}")
    amount_run.bold = True
    amount_run.font.size = Pt(14)
    amount_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_paragraph()  # Spacer
    
    # Transaction Reference Section
    ref_heading = doc.add_paragraph()
    ref_run = ref_heading.add_run("TRANSACTION REFERENCES")
    ref_run.bold = True
    ref_run.font.size = Pt(11)
    ref_run.font.color.rgb = RGBColor(26, 54, 93)
    
    ref_table = doc.add_table(rows=0, cols=2)
    ref_table.style = 'Table Grid'
    add_table_row(ref_table, "Reference", "Value", header=True)
    add_table_row(ref_table, "UETR", transfer['uetr'])
    add_table_row(ref_table, "KoreID", transfer['kore_id'])
    add_table_row(ref_table, "TRN", transfer['trn'])
    add_table_row(ref_table, "Value Date", transfer['value_date'])
    
    doc.add_paragraph()  # Spacer
    
    # Beneficiary Bank Details
    ben_heading = doc.add_paragraph()
    ben_run = ben_heading.add_run("BENEFICIARY BANK DETAILS")
    ben_run.bold = True
    ben_run.font.size = Pt(11)
    ben_run.font.color.rgb = RGBColor(26, 54, 93)
    
    ben_table = doc.add_table(rows=0, cols=2)
    ben_table.style = 'Table Grid'
    add_table_row(ben_table, "Field", "Value", header=True)
    add_table_row(ben_table, "Bank Name", transfer['beneficiary']['bank'])
    add_table_row(ben_table, "SWIFT BIC", transfer['beneficiary']['swift'])
    add_table_row(ben_table, "Branch/Routing", transfer['beneficiary']['branch'])
    add_table_row(ben_table, "Account Number", transfer['beneficiary']['account'])
    add_table_row(ben_table, "Account Name", transfer['beneficiary']['name'])
    
    doc.add_paragraph()  # Spacer
    
    # Guidance Section
    guide_heading = doc.add_paragraph()
    guide_run = guide_heading.add_run("IF BANK ID IS NOT SHOWING")
    guide_run.bold = True
    guide_run.font.size = Pt(11)
    guide_run.font.color.rgb = RGBColor(26, 54, 93)
    
    # Step 1
    step1 = doc.add_paragraph()
    step1_run = step1.add_run("Step 1: Quote the UETR to Your Bank")
    step1_run.bold = True
    step1_run.font.size = Pt(10)
    
    step1_detail = doc.add_paragraph()
    step1_detail_run = step1_detail.add_run(
        f"Contact {transfer['beneficiary']['bank']} and provide the UETR: {transfer['uetr']}. "
        "This is the universal end-to-end transaction reference that all SWIFT gpi banks can trace."
    )
    step1_detail_run.font.size = Pt(9)
    
    # Step 2
    step2 = doc.add_paragraph()
    step2_run = step2.add_run("Step 2: Provide Alternative References")
    step2_run.bold = True
    step2_run.font.size = Pt(10)
    
    step2_detail = doc.add_paragraph()
    step2_detail_run = step2_detail.add_run(
        f"If UETR lookup fails, provide: KoreID ({transfer['kore_id']}), "
        f"TRN ({transfer['trn']}), or the sender's SWIFT BIC ({transfer['source']['swift']})."
    )
    step2_detail_run.font.size = Pt(9)
    
    # Step 3
    step3 = doc.add_paragraph()
    step3_run = step3.add_run("Step 3: Request MT199 Trace")
    step3_run.bold = True
    step3_run.font.size = Pt(10)
    
    step3_detail = doc.add_paragraph()
    step3_detail_run = step3_detail.add_run(
        "If the transfer is not visible after 24 hours, request your bank to initiate an MT199 "
        "trace request to the correspondent bank. This formal SWIFT message will trace the payment path."
    )
    step3_detail_run.font.size = Pt(9)
    
    # Step 4
    step4 = doc.add_paragraph()
    step4_run = step4.add_run("Step 4: Check Suspense Accounts")
    step4_run.bold = True
    step4_run.font.size = Pt(10)
    
    step4_detail = doc.add_paragraph()
    step4_detail_run = step4_detail.add_run(
        "Funds may be held in the bank's suspense account pending verification. Ask the bank to check "
        "their suspense/holding accounts for the amount and reference. Common reasons: name mismatch, "
        "compliance review, or missing intermediary details."
    )
    step4_detail_run.font.size = Pt(9)
    
    # Contact Section
    doc.add_paragraph()  # Spacer
    contact_heading = doc.add_paragraph()
    contact_run = contact_heading.add_run("KORE COLLECTIVE SUPPORT")
    contact_run.bold = True
    contact_run.font.size = Pt(11)
    contact_run.font.color.rgb = RGBColor(26, 54, 93)
    
    contact_detail = doc.add_paragraph()
    contact_detail_run = contact_detail.add_run(
        "For escalation or additional documentation, contact Kore Collective Treasury Operations. "
        "We can provide: MT103 official copy, PACS.008 message, GPI tracker status, and initiate "
        "formal trace requests through our correspondent banking network."
    )
    contact_detail_run.font.size = Pt(9)
    
    # Footer note
    doc.add_paragraph()  # Spacer
    footer = doc.add_paragraph()
    footer_run = footer.add_run(f"Document Generated: {TIMESTAMP.isoformat()} | Kore Collective (Pty) Ltd | Reg: 2020/118214/07")
    footer_run.font.size = Pt(7)
    footer_run.font.color.rgb = RGBColor(128, 128, 128)
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Save
    doc.save(output_path)
    
    # Convert to PDF
    pdf_path = output_path.with_suffix('.pdf')
    os.system(f'libreoffice --headless --convert-to pdf --outdir "{OUTPUT_DIR}" "{output_path}" 2>/dev/null')
    
    print(f"  Generated: {output_path}")
    if pdf_path.exists():
        print(f"  PDF: {pdf_path}")
    
    return output_path, pdf_path


def main():
    print("=" * 80)
    print("GENERATING BANK ID GUIDANCE 1-PAGERS")
    print("=" * 80)
    print(f"Template: {TEMPLATE_PATH}")
    print(f"Output: {OUTPUT_DIR}")
    print(f"Transfers: {len(TRANSFERS)}")
    print("=" * 80)
    
    generated_files = []
    for transfer in TRANSFERS:
        print(f"\nProcessing: {transfer['name']}")
        docx_path, pdf_path = generate_guidance_document(transfer)
        generated_files.append((docx_path, pdf_path))
    
    print("\n" + "=" * 80)
    print("GENERATION COMPLETE")
    print("=" * 80)
    for docx, pdf in generated_files:
        print(f"  DOCX: {docx}")
        if pdf.exists():
            print(f"  PDF:  {pdf}")
    print("=" * 80)
    
    return generated_files


if __name__ == "__main__":
    main()
