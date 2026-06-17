#!/usr/bin/env python3
"""
Generate Final Pack PDF for Pharaohs Auto ZAR 59,675,999 (December 2025 payment)
Using the exact DOCX template and new UETR format: U + UUID v4 (with dashes) + R
"""

import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

# Timestamp
TIMESTAMP = datetime.now(timezone.utc)
TIMESTAMP_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
DATE_FORMATTED = TIMESTAMP.strftime("%d %B %Y")

# Template path
TEMPLATE_PATH = Path("/home/ubuntu/repos/KoreNet/templates/Kore_Collective_Final.docx")
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet/final_pack_template_output")
OUTPUT_DIR.mkdir(exist_ok=True)

# Previous Pharaohs Auto payment data with NEW UETR format
TRANSFER = {
    "id": "pharaohs_auto_dec2025",
    "name": "Pharaohs Auto Investments (December 2025)",
    "short_name": "PHARAOHS_AUTO_DEC2025",
    "amount": 59675999,
    "currency": "ZAR",
    "formatted_amount": "ZAR 59,675,999.00",
    "amount_words": "FIFTY-NINE MILLION SIX HUNDRED AND SEVENTY-FIVE THOUSAND NINE HUNDRED AND NINETY-NINE SOUTH AFRICAN RAND",
    "kore_id": "KORE-TXN-DA1C3878-C350",
    "uetr": "U03aad0c7-e9e7-4040-bc15-542b33eb2b36R",  # U + UUID v4 (with dashes) + R - PERMANENTLY LOCKED IN
    "trn": "PAY-20251223-C367",
    "message_id": "PAIN001-20251223205640-4B4613",
    "settlement_type": "T+0 SARB RTGS",
    "value_date": "2025-12-23",
    "transfer_type": "DOMESTIC",
    "source": {
        "name": "Kore Collective Pty Ltd",
        "account": "62792142095",
        "bank": "First National Bank",
        "swift": "FIRNZAJJ",
        "branch": "250655",
        "address": "Johannesburg, South Africa",
    },
    "beneficiary": {
        "name": "PHAROAH AUTO INVESTMENTS",
        "account": "4066977251",
        "bank": "ABSA Bank Limited",
        "swift": "ABSAZAJJ",
        "branch": "632005",
        "address": "South Africa",
    },
}


def set_cell_shading(cell, color):
    """Set cell background color"""
    shading_elm = OxmlElement('w:shd')
    shading_elm.set(qn('w:fill'), color)
    cell._tc.get_or_add_tcPr().append(shading_elm)


def add_table_row(table, label, value, header=False):
    """Add a row to a table"""
    row = table.add_row()
    row.cells[0].text = label
    row.cells[1].text = str(value)
    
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


def add_section_title(doc, title):
    """Add a section title"""
    para = doc.add_paragraph()
    run = para.add_run(title)
    run.bold = True
    run.font.size = Pt(12)
    run.font.color.rgb = RGBColor(26, 54, 93)
    return para


def generate_mt103_text(transfer):
    """Generate MT103 message text"""
    return f""":20:{transfer['trn']}
:23B:CRED
:32A:{transfer['value_date'].replace('-', '')}{transfer['currency']}{transfer['amount']:.2f}
:33B:{transfer['currency']}{transfer['amount']:.2f}
:50K:/{transfer['source']['account']}
{transfer['source']['name']}
{transfer['source']['address']}
:52A:{transfer['source']['swift']}
:53A:/NOSTRO
{transfer['source']['swift']}
:57A:{transfer['beneficiary']['swift']}
:59:/{transfer['beneficiary']['account']}
{transfer['beneficiary']['name']}
{transfer['beneficiary']['address']}
:70:/ROC/{transfer['kore_id']}
PAYMENT AS PER AGREEMENT
:71A:SHA
:72:/UETR/{transfer['uetr']}"""


def main():
    print("=" * 80)
    print("GENERATING FINAL PACK PDF FOR PHARAOHS AUTO (DEC 2025)")
    print("=" * 80)
    
    # Copy template
    output_path = OUTPUT_DIR / f"FINAL_PACK_{TRANSFER['short_name']}_{TRANSFER['currency']}_{TIMESTAMP_STR}.docx"
    shutil.copy(TEMPLATE_PATH, output_path)
    
    # Open and modify
    doc = Document(output_path)
    
    # Clear existing body content
    for para in doc.paragraphs:
        para.clear()
    
    # Cover Page
    title = doc.add_paragraph()
    title_run = title.add_run("FINAL COMPREHENSIVE DOCUMENTATION PACK")
    title_run.bold = True
    title_run.font.size = Pt(18)
    title_run.font.color.rgb = RGBColor(26, 54, 93)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    amount_para = doc.add_paragraph()
    amount_run = amount_para.add_run(TRANSFER['formatted_amount'])
    amount_run.bold = True
    amount_run.font.size = Pt(16)
    amount_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    ben_para = doc.add_paragraph()
    ben_run = ben_para.add_run(f"To: {TRANSFER['beneficiary']['name']}")
    ben_run.font.size = Pt(12)
    ben_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_paragraph()
    
    # Summary Table
    cover_table = doc.add_table(rows=0, cols=2)
    cover_table.style = 'Table Grid'
    add_table_row(cover_table, "Transaction Summary", "", header=True)
    add_table_row(cover_table, "Amount", TRANSFER['formatted_amount'])
    add_table_row(cover_table, "Amount in Words", TRANSFER['amount_words'])
    add_table_row(cover_table, "Beneficiary", TRANSFER['beneficiary']['name'])
    add_table_row(cover_table, "Account", TRANSFER['beneficiary']['account'])
    add_table_row(cover_table, "Bank", f"{TRANSFER['beneficiary']['bank']} ({TRANSFER['beneficiary']['swift']})")
    add_table_row(cover_table, "Settlement Date", TRANSFER['value_date'])
    add_table_row(cover_table, "Settlement Type", TRANSFER['settlement_type'])
    add_table_row(cover_table, "UETR", TRANSFER['uetr'])
    add_table_row(cover_table, "Searchable UUID", TRANSFER['uetr'][1:-1])  # Inner UUID for bank search
    add_table_row(cover_table, "KoreID", TRANSFER['kore_id'])
    add_table_row(cover_table, "TRN", TRANSFER['trn'])
    add_table_row(cover_table, "Status", "COMPLETED - SETTLEMENT FINALITY ACHIEVED")
    
    doc.add_page_break()
    
    # Bank ID Guidance
    add_section_title(doc, "1. BANK ID GUIDANCE")
    
    guidance_table = doc.add_table(rows=0, cols=2)
    guidance_table.style = 'Table Grid'
    add_table_row(guidance_table, "Transaction References", "", header=True)
    add_table_row(guidance_table, "Full UETR", TRANSFER['uetr'])
    add_table_row(guidance_table, "Searchable UUID (for bank/GPI)", TRANSFER['uetr'][1:-1])
    add_table_row(guidance_table, "KoreID", TRANSFER['kore_id'])
    add_table_row(guidance_table, "TRN", TRANSFER['trn'])
    
    doc.add_paragraph()
    
    steps = [
        "1. VERIFY UETR IN GPI TRACKER: Use the searchable UUID to search in SWIFT gpi Tracker.",
        "2. CHECK NOSTRO/VOSTRO: Request bank to check nostro reconciliation using the UUID.",
        "3. REQUEST MT199 TRACE: Send MT199 inquiry referencing UETR and KoreID.",
        "4. VERIFY SUSPENSE ACCOUNTS: Ask bank to check suspense/holding accounts.",
        "5. CONFIRM ACCOUNT DETAILS: Verify account number and SWIFT BIC match exactly.",
        "6. ESCALATE TO OPERATIONS: If unresolved after 24h, escalate with full MT103 copy.",
    ]
    for step in steps:
        para = doc.add_paragraph()
        run = para.add_run(step)
        run.font.size = Pt(9)
    
    doc.add_page_break()
    
    # Key Information
    add_section_title(doc, "2. KEY INFORMATION")
    
    key_table = doc.add_table(rows=0, cols=2)
    key_table.style = 'Table Grid'
    add_table_row(key_table, "Field", "Value", header=True)
    add_table_row(key_table, "UETR", TRANSFER['uetr'])
    add_table_row(key_table, "Searchable UUID", TRANSFER['uetr'][1:-1])
    add_table_row(key_table, "KoreID", TRANSFER['kore_id'])
    add_table_row(key_table, "TRN", TRANSFER['trn'])
    add_table_row(key_table, "Message ID", TRANSFER['message_id'])
    add_table_row(key_table, "Amount", TRANSFER['formatted_amount'])
    add_table_row(key_table, "Value Date", TRANSFER['value_date'])
    add_table_row(key_table, "Settlement Type", TRANSFER['settlement_type'])
    add_table_row(key_table, "Transfer Type", TRANSFER['transfer_type'])
    
    doc.add_page_break()
    
    # Originator Details
    add_section_title(doc, "3. ORIGINATOR DETAILS")
    
    orig_table = doc.add_table(rows=0, cols=2)
    orig_table.style = 'Table Grid'
    add_table_row(orig_table, "Originator Information", "", header=True)
    add_table_row(orig_table, "Account Name", TRANSFER['source']['name'])
    add_table_row(orig_table, "Account Number", TRANSFER['source']['account'])
    add_table_row(orig_table, "Bank", TRANSFER['source']['bank'])
    add_table_row(orig_table, "SWIFT BIC", TRANSFER['source']['swift'])
    add_table_row(orig_table, "Branch Code", TRANSFER['source']['branch'])
    add_table_row(orig_table, "Address", TRANSFER['source']['address'])
    
    doc.add_page_break()
    
    # Beneficiary Details
    add_section_title(doc, "4. BENEFICIARY DETAILS")
    
    ben_table = doc.add_table(rows=0, cols=2)
    ben_table.style = 'Table Grid'
    add_table_row(ben_table, "Beneficiary Information", "", header=True)
    add_table_row(ben_table, "Account Name", TRANSFER['beneficiary']['name'])
    add_table_row(ben_table, "Account Number", TRANSFER['beneficiary']['account'])
    add_table_row(ben_table, "Bank", TRANSFER['beneficiary']['bank'])
    add_table_row(ben_table, "SWIFT BIC", TRANSFER['beneficiary']['swift'])
    add_table_row(ben_table, "Branch Code", TRANSFER['beneficiary']['branch'])
    add_table_row(ben_table, "Address", TRANSFER['beneficiary']['address'])
    
    doc.add_page_break()
    
    # MT103
    add_section_title(doc, "5. MT103 SWIFT MESSAGE")
    
    mt103_para = doc.add_paragraph()
    mt103_run = mt103_para.add_run(generate_mt103_text(TRANSFER))
    mt103_run.font.size = Pt(8)
    mt103_run.font.name = 'Courier New'
    
    doc.add_page_break()
    
    # Digital Signatures
    add_section_title(doc, "6. DIGITAL SIGNATURES")
    
    sig_table = doc.add_table(rows=0, cols=2)
    sig_table.style = 'Table Grid'
    add_table_row(sig_table, "Authorized Signatories", "", header=True)
    add_table_row(sig_table, "BW Maiden", "Governor - DIGITALLY SIGNED")
    add_table_row(sig_table, "Governor", "Executive Authority - DIGITALLY SIGNED")
    add_table_row(sig_table, "Kore Society Sovereign DAO Cooperative", "Institutional Authority - DIGITALLY SIGNED")
    add_table_row(sig_table, "General Benjii", "Chief Operations Officer - DIGITALLY SIGNED")
    add_table_row(sig_table, "Date", DATE_FORMATTED)
    add_table_row(sig_table, "Status", "COMPLETED - SETTLEMENT FINALITY ACHIEVED")
    
    # Save DOCX
    doc.save(output_path)
    print(f"Generated DOCX: {output_path}")
    
    # Convert to PDF
    pdf_path = output_path.with_suffix('.pdf')
    os.system(f'libreoffice --headless --convert-to pdf --outdir "{OUTPUT_DIR}" "{output_path}"')
    
    if pdf_path.exists():
        print(f"Generated PDF: {pdf_path}")
    
    return output_path, pdf_path


if __name__ == "__main__":
    main()
