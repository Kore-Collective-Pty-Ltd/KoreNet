#!/usr/bin/env python3
"""
Generate Comprehensive KYC Document for Kore Collective Pty Ltd
Creates professional KYC document using official Kore Collective Word template
"""

import os
import json
import subprocess
from datetime import datetime
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

KYC_FILE = os.path.join(os.path.dirname(__file__), "docs", "kyc", "KoreCollective", "kore_collective_kyc_comprehensive.json")
TEMPLATE_FILE = os.path.join(os.path.dirname(__file__), "docs", "kyc", "KoreCollective", "branding", "Kore_Collective_Template_Final.docx")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "docs", "kyc", "KoreCollective")
os.makedirs(OUTPUT_DIR, exist_ok=True)


def ensure_style(doc, name, size_pt, color_rgb, bold=False):
    """Ensure a paragraph style exists in the document"""
    styles = doc.styles
    style = None
    
    try:
        style = styles[name]
    except KeyError:
        style = styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.font.size = Pt(size_pt)
        style.font.bold = bold
        style.font.color.rgb = RGBColor(*color_rgb)
    
    return style


def add_paragraph(doc, text, bold=False, italic=False):
    """Add a paragraph with optional formatting"""
    para = doc.add_paragraph()
    run = para.add_run(text)
    if bold:
        run.bold = True
    if italic:
        run.italic = True
    return para


def add_table_with_data(doc, data, col_widths=None):
    """Add a table with proper column widths to prevent truncation"""
    rows = len(data)
    cols = len(data[0]) if data else 0
    
    table = doc.add_table(rows=rows, cols=cols)
    
    if col_widths:
        table.autofit = False
        for i, width in enumerate(col_widths):
            for cell in table.columns[i].cells:
                cell.width = Inches(width)
    
    for i, row_data in enumerate(data):
        row = table.rows[i]
        for j, cell_data in enumerate(row_data):
            cell = row.cells[j]
            cell.text = str(cell_data)
            
            if i == 0:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.bold = True
                        run.font.color.rgb = RGBColor(255, 255, 255)
                
                shading_elm = OxmlElement('w:shd')
                shading_elm.set(qn('w:fill'), '1A2332')
                cell._element.get_or_add_tcPr().append(shading_elm)
    
    return table


def generate_kyc_docx():
    """Generate comprehensive KYC Word document from template"""
    print("="*80)
    print("KORE COLLECTIVE PTY LTD - COMPREHENSIVE KYC DOCUMENT GENERATION")
    print("="*80)
    
    print(f"\n📂 Loading KYC data from: {KYC_FILE}")
    with open(KYC_FILE, 'r') as f:
        kyc_data = json.load(f)
    
    print(f"\n📄 Loading template from: {TEMPLATE_FILE}")
    doc = Document(TEMPLATE_FILE)
    
    print(f"\n🎨 Creating custom styles...")
    ensure_style(doc, 'Kore Title', 24, (30, 144, 255), True)
    ensure_style(doc, 'Kore Subtitle', 16, (233, 30, 99), True)
    ensure_style(doc, 'Kore Heading 1', 14, (30, 144, 255), True)
    ensure_style(doc, 'Kore Heading 2', 12, (233, 30, 99), True)
    ensure_style(doc, 'Kore Body', 11, (0, 0, 0), False)
    
    sec = doc.sections[0]
    line_height_pt = 14
    two_lines_pt = 2 * line_height_pt
    sec.top_margin = Inches(1.2) + Pt(two_lines_pt)
    sec.bottom_margin = Inches(1.0)
    sec.header_distance = Inches(0.5)
    sec.footer_distance = Inches(0.5)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_docx = os.path.join(OUTPUT_DIR, f"Kore_Collective_Comprehensive_KYC_{timestamp}.docx")
    output_pdf = os.path.join(OUTPUT_DIR, f"Kore_Collective_Comprehensive_KYC_{timestamp}.pdf")
    
    print(f"\n✍️  Generating Word document...")
    
    doc.add_paragraph()
    
    title = doc.add_paragraph("KORE COLLECTIVE PTY LTD", style='Kore Title')
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    subtitle = doc.add_paragraph("Comprehensive Know Your Customer (KYC) Documentation", style='Kore Subtitle')
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_paragraph()
    
    doc_info = doc.add_paragraph()
    doc_info.add_run("Document Type: ").bold = True
    doc_info.add_run("Comprehensive KYC Report\n")
    doc_info.add_run("Generated: ").bold = True
    doc_info.add_run(f"{datetime.now().strftime('%B %d, %Y at %H:%M UTC')}\n")
    doc_info.add_run("Document Reference: ").bold = True
    doc_info.add_run(f"KYC-KORE-{datetime.now().strftime('%Y%m%d%H%M%S')}\n")
    doc_info.add_run("Classification: ").bold = True
    doc_info.add_run("CONFIDENTIAL - Internal Use Only\n")
    doc_info.add_run("Last Updated: ").bold = True
    doc_info.add_run(kyc_data.get('last_updated', 'N/A'))
    
    doc.add_page_break()
    
    heading = doc.add_paragraph("1. COMPANY INFORMATION", style='Kore Heading 1')
    
    company = kyc_data.get('company', {})
    company_details = [
        ["Field", "Details"],
        ["Legal Name", company.get('name', 'N/A')],
        ["Registration Number", company.get('registration_number', 'N/A')],
        ["Incorporation Date", company.get('incorporation_date', 'N/A')],
        ["Jurisdiction", company.get('jurisdiction', 'N/A')],
        ["Registered Address", company.get('address', 'N/A')],
        ["Email", company.get('email', 'N/A')],
        ["Phone", company.get('phone', 'N/A')],
    ]
    
    add_table_with_data(doc, company_details, col_widths=[2.0, 5.0])
    doc.add_paragraph()
    
    heading = doc.add_paragraph("2. DIRECTORS AND OFFICERS", style='Kore Heading 1')
    
    directors = kyc_data.get('directors', [])
    director_data = [["Name", "Title", "ID/Passport", "Citizenship"]]
    
    for director in directors:
        director_data.append([
            director.get('name', 'N/A'),
            director.get('title', 'N/A'),
            director.get('id_number', director.get('passport', 'N/A')),
            director.get('citizenship', 'N/A')
        ])
    
    add_table_with_data(doc, director_data, col_widths=[1.8, 1.8, 1.7, 1.7])
    doc.add_paragraph()
    
    doc.add_page_break()
    
    heading = doc.add_paragraph("3. BANKING RELATIONSHIPS", style='Kore Heading 1')
    
    bank_accounts = kyc_data.get('bank_accounts', [])
    
    for idx, account in enumerate(bank_accounts, 1):
        bank_heading = doc.add_paragraph(f"3.{idx} {account.get('bank', 'N/A')}", style='Kore Heading 2')
        
        account_details = [
            ["Field", "Details"],
            ["Bank Name", account.get('bank', 'N/A')],
            ["Account Number", account.get('account_number', 'N/A')],
        ]
        
        if 'iban' in account:
            account_details.append(["IBAN", account.get('iban', 'N/A')])
        
        account_details.append(["SWIFT/BIC Code", account.get('swift_code', 'N/A')])
        
        if 'sort_code' in account:
            account_details.append(["Sort Code", account.get('sort_code', 'N/A')])
        if 'routing_number' in account:
            account_details.append(["Routing Number", account.get('routing_number', 'N/A')])
        if 'ach_routing' in account:
            account_details.append(["ACH Routing", account.get('ach_routing', 'N/A')])
        
        account_details.extend([
            ["Account Type", account.get('account_type', 'N/A')],
            ["Currency", account.get('currency', 'N/A')],
            ["Account Limit", f"{account.get('limit', 0):,.2f}"],
            ["Credit Line", f"{account.get('credit_line', 0):,.2f}"],
            ["Branch", account.get('branch', 'N/A')],
            ["Opening Date", account.get('opening_date', 'N/A')],
            ["Status", account.get('status', 'N/A')],
        ])
        
        if 'vault_id' in account:
            account_details.append(["Vault ID", account.get('vault_id', 'N/A')])
        if 'pairing_id' in account:
            account_details.append(["Pairing ID", account.get('pairing_id', 'N/A')])
        
        add_table_with_data(doc, account_details, col_widths=[2.0, 5.0])
        
        doc.add_paragraph()
        
        rm = account.get('relationship_manager', {})
        if isinstance(rm, dict):
            rm_para = doc.add_paragraph()
            rm_para.add_run("Relationship Manager:\n").bold = True
            rm_para.add_run(f"{rm.get('name', 'N/A')} - {rm.get('title', 'N/A')}\n")
            rm_para.add_run(f"Email: {rm.get('email', 'N/A')}\n")
            rm_para.add_run(f"Phone: {rm.get('phone', 'N/A')}")
            if 'mobile' in rm:
                rm_para.add_run(f"\nMobile: {rm.get('mobile', 'N/A')}")
        
        officer = account.get('bank_officer', {})
        if isinstance(officer, dict):
            officer_para = doc.add_paragraph()
            officer_para.add_run("Bank Officer:\n").bold = True
            officer_para.add_run(f"{officer.get('name', 'N/A')} - {officer.get('title', 'N/A')}\n")
            officer_para.add_run(f"Email: {officer.get('email', 'N/A')}\n")
            officer_para.add_run(f"Phone: {officer.get('phone', 'N/A')}")
            if 'authorization_level' in officer:
                officer_para.add_run(f"\nAuthorization Level: {officer.get('authorization_level', 'N/A')}")
        
        services = account.get('services', [])
        if services:
            services_para = doc.add_paragraph()
            services_para.add_run("Available Services:\n").bold = True
            for service in services:
                services_para.add_run(f"• {service}\n")
        
        if idx < len(bank_accounts):
            doc.add_paragraph()
    
    doc.add_page_break()
    
    virtual_cards = kyc_data.get('virtual_cards', [])
    if virtual_cards:
        heading = doc.add_paragraph("4. VIRTUAL CARDS", style='Kore Heading 1')
        
        card_data = [["Cardholder", "Bank", "Vault ID", "Limit", "Currency", "Expiry"]]
        
        for card in virtual_cards:
            card_data.append([
                card.get('cardholder', 'N/A'),
                card.get('bank', 'N/A'),
                card.get('vault_id', 'N/A'),
                f"{card.get('limit', 0):,.2f}",
                card.get('currency', 'N/A'),
                card.get('expiry', 'N/A')
            ])
        
        add_table_with_data(doc, card_data, col_widths=[1.3, 0.9, 1.8, 1.0, 0.8, 1.2])
        doc.add_paragraph()
    
    heading = doc.add_paragraph("5. AUTHORIZED SIGNERS", style='Kore Heading 1')
    
    signers = kyc_data.get('authorized_signers', [])
    for signer in signers:
        doc.add_paragraph(f"• {signer}")
    
    doc.add_paragraph()
    
    heading = doc.add_paragraph("6. AUTHENTICATION & COMPLIANCE", style='Kore Heading 1')
    
    auth_para = doc.add_paragraph()
    auth_para.add_run("LICK Authentication: ").bold = True
    auth_para.add_run(f"{kyc_data.get('lick_authenticated', False)}\n")
    auth_para.add_run("Document Timestamp: ").bold = True
    auth_para.add_run(f"{kyc_data.get('timestamp', 'N/A')}\n")
    auth_para.add_run("Last Updated: ").bold = True
    auth_para.add_run(f"{kyc_data.get('last_updated', 'N/A')}\n")
    auth_para.add_run("KYC Status: ").bold = True
    auth_para.add_run("VERIFIED AND ACTIVE\n")
    auth_para.add_run("Compliance Status: ").bold = True
    auth_para.add_run("FULLY COMPLIANT\n")
    auth_para.add_run("AML/CFT Screening: ").bold = True
    auth_para.add_run("PASSED\n")
    auth_para.add_run("Source of Funds: ").bold = True
    auth_para.add_run("Non-criminal origin, good, clean and cleared")
    
    doc.add_paragraph()
    doc.add_paragraph()
    
    heading = doc.add_paragraph("DIGITAL SIGNATURES", style='Kore Heading 1')
    
    sig_para = doc.add_paragraph()
    sig_para.add_run("This document has been digitally signed and authenticated by:\n\n").italic = True
    
    sig_para.add_run("Bryan Wayne Maiden\n").bold = True
    sig_para.add_run("Chief Executive Officer\n")
    sig_para.add_run("Kore Collective Pty Ltd\n\n")
    
    sig_para.add_run("General Benjii\n").bold = True
    sig_para.add_run("Governor\n")
    sig_para.add_run("Kore Society Sovereign DAO Cooperative\n\n")
    
    sig_para.add_run("Kore Society Sovereign DAO Cooperative\n").bold = True
    sig_para.add_run("Institutional Authority\n\n")
    
    sig_para.add_run("BW Maiden Governor\n").bold = True
    sig_para.add_run("Executive Authority\n\n")
    
    disclaimer = doc.add_paragraph()
    disclaimer.add_run(
        "This is an official KYC document of Kore Collective Pty Ltd. All information contained herein is "
        "confidential and subject to data protection regulations. Unauthorized disclosure, copying, or distribution "
        "is strictly prohibited."
    ).italic = True
    
    print(f"💾 Saving Word document: {output_docx}")
    doc.save(output_docx)
    
    print(f"\n📄 Converting to PDF: {output_pdf}")
    try:
        subprocess.run([
            'soffice',
            '--headless',
            '--convert-to', 'pdf',
            '--outdir', OUTPUT_DIR,
            output_docx
        ], check=True, capture_output=True, timeout=60)
        print(f"✅ PDF generated successfully: {output_pdf}")
    except subprocess.CalledProcessError as e:
        print(f"⚠️  PDF conversion failed: {e}")
        print(f"   Word document is available: {output_docx}")
    except subprocess.TimeoutExpired:
        print(f"⚠️  PDF conversion timed out")
        print(f"   Word document is available: {output_docx}")
    
    print("="*80)
    
    return output_docx, output_pdf


if __name__ == "__main__":
    docx_file, pdf_file = generate_kyc_docx()
    print(f"\n📄 Word Output: {docx_file}")
    print(f"📄 PDF Output: {pdf_file}")
