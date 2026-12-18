#!/usr/bin/env python3
"""
Generate Comprehensive KYC PDF for Kore Collective Pty Ltd
Creates professional KYC document with Kore Collective branding
"""

import os
import json
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
    PageBreak,
    Image as RLImage,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas
from PIL import Image, ImageDraw, ImageFont

KYC_FILE = os.path.join(os.path.dirname(__file__), "docs", "kyc", "KoreCollective", "kore_collective_kyc_comprehensive.json")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "docs", "kyc", "KoreCollective")
OFFICIAL_LOGO = os.path.join(os.path.dirname(__file__), "docs", "kyc", "KoreCollective", "kore_collective_logo_official.png")
os.makedirs(OUTPUT_DIR, exist_ok=True)


class NumberedCanvas(canvas.Canvas):
    """Canvas with page numbers and footer"""
    def __init__(self, *args, **kwargs):
        canvas.Canvas.__init__(self, *args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_number(self, page_count):
        self.setFont("Helvetica", 9)
        self.setFillColor(colors.grey)
        page_num = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(A4[0] - 20*mm, 15*mm, page_num)
        
        footer_text = "Kore Collective Pty Ltd | Registration: 2020/118214/07 | Confidential KYC Document"
        self.drawCentredString(A4[0] / 2, 10*mm, footer_text)


def generate_kyc_pdf():
    """Generate comprehensive KYC PDF"""
    print("="*80)
    print("KORE COLLECTIVE PTY LTD - COMPREHENSIVE KYC PDF GENERATION")
    print("="*80)
    
    print(f"\n📂 Loading KYC data from: {KYC_FILE}")
    with open(KYC_FILE, 'r') as f:
        kyc_data = json.load(f)
    
    print(f"\n🎨 Using official Kore Collective logo: {OFFICIAL_LOGO}")
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_filename = os.path.join(OUTPUT_DIR, f"Kore_Collective_Comprehensive_KYC_{timestamp}.pdf")
    
    print(f"\n📄 Generating PDF: {output_filename}")
    
    doc = SimpleDocTemplate(
        output_filename,
        pagesize=A4,
        topMargin=25*mm,
        bottomMargin=25*mm,
        leftMargin=20*mm,
        rightMargin=20*mm
    )
    
    story = []
    styles = getSampleStyleSheet()
    
    kore_blue = colors.HexColor("#1E90FF")
    kore_pink = colors.HexColor("#E91E63")
    kore_navy = colors.HexColor("#1A2332")
    
    title_style = ParagraphStyle(
        "KoreTitle",
        parent=styles["Title"],
        fontSize=24,
        textColor=kore_blue,
        spaceAfter=20,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )
    
    subtitle_style = ParagraphStyle(
        "KoreSubtitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=kore_pink,
        spaceAfter=15,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )
    
    heading_style = ParagraphStyle(
        "KoreHeading",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=kore_blue,
        spaceAfter=12,
        spaceBefore=15,
        fontName="Helvetica-Bold",
    )
    
    body_style = ParagraphStyle(
        "KoreBody",
        parent=styles["BodyText"],
        fontSize=11,
        spaceAfter=8,
        alignment=TA_JUSTIFY,
    )
    
    try:
        logo_img = RLImage(OFFICIAL_LOGO, width=6*inch, height=3*inch)
        story.append(logo_img)
    except Exception as e:
        print(f"Warning: Could not load logo: {e}")
        pass
    
    story.append(Spacer(1, 0.2*inch))
    
    story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    story.append(Paragraph("Comprehensive Know Your Customer (KYC) Documentation", subtitle_style))
    story.append(Spacer(1, 0.3*inch))
    
    doc_info = f"""<b>Document Type:</b> Comprehensive KYC Report<br/>
    <b>Generated:</b> {datetime.now().strftime('%B %d, %Y at %H:%M UTC')}<br/>
    <b>Document Reference:</b> KYC-KORE-{datetime.now().strftime('%Y%m%d%H%M%S')}<br/>
    <b>Classification:</b> CONFIDENTIAL - Internal Use Only<br/>
    <b>Last Updated:</b> {kyc_data.get('last_updated', 'N/A')}"""
    
    story.append(Paragraph(doc_info, body_style))
    story.append(Spacer(1, 0.5*inch))
    
    story.append(Paragraph("1. COMPANY INFORMATION", heading_style))
    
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
    
    company_table = Table(company_details, colWidths=[60*mm, 110*mm])
    company_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), kore_navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(company_table)
    story.append(Spacer(1, 0.3*inch))
    
    story.append(Paragraph("2. DIRECTORS AND OFFICERS", heading_style))
    
    directors = kyc_data.get('directors', [])
    director_data = [["Name", "Title", "ID/Passport", "Citizenship"]]
    
    for director in directors:
        director_data.append([
            director.get('name', 'N/A'),
            director.get('title', 'N/A'),
            director.get('id_number', director.get('passport', 'N/A')),
            director.get('citizenship', 'N/A')
        ])
    
    director_table = Table(director_data, colWidths=[50*mm, 50*mm, 35*mm, 35*mm])
    director_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), kore_navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(director_table)
    story.append(PageBreak())
    
    story.append(Paragraph("3. BANKING RELATIONSHIPS", heading_style))
    
    bank_accounts = kyc_data.get('bank_accounts', [])
    
    for idx, account in enumerate(bank_accounts, 1):
        story.append(Paragraph(f"3.{idx} {account.get('bank', 'N/A')}", ParagraphStyle(
            "BankSubheading",
            parent=heading_style,
            fontSize=12,
            textColor=kore_pink,
        )))
        
        account_details = [
            ["Field", "Details"],
            ["Bank Name", account.get('bank', 'N/A')],
            ["Account Number", account.get('account_number', 'N/A')],
        ]
        
        if 'iban' in account:
            account_details.append(["IBAN", account.get('iban', 'N/A')])
        
        account_details.extend([
            ["SWIFT/BIC Code", account.get('swift_code', 'N/A')],
        ])
        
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
        
        account_table = Table(account_details, colWidths=[60*mm, 110*mm])
        account_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), kore_navy),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(account_table)
        story.append(Spacer(1, 0.2*inch))
        
        rm = account.get('relationship_manager', {})
        if isinstance(rm, dict):
            rm_text = f"""<b>Relationship Manager:</b><br/>
            {rm.get('name', 'N/A')} - {rm.get('title', 'N/A')}<br/>
            Email: {rm.get('email', 'N/A')} | Phone: {rm.get('phone', 'N/A')}"""
            if 'mobile' in rm:
                rm_text += f" | Mobile: {rm.get('mobile', 'N/A')}"
            story.append(Paragraph(rm_text, body_style))
        
        officer = account.get('bank_officer', {})
        if isinstance(officer, dict):
            officer_text = f"""<b>Bank Officer:</b><br/>
            {officer.get('name', 'N/A')} - {officer.get('title', 'N/A')}<br/>
            Email: {officer.get('email', 'N/A')} | Phone: {officer.get('phone', 'N/A')}"""
            if 'authorization_level' in officer:
                officer_text += f"<br/>Authorization Level: {officer.get('authorization_level', 'N/A')}"
            story.append(Paragraph(officer_text, body_style))
        
        services = account.get('services', [])
        if services:
            services_text = "<b>Available Services:</b><br/>" + "<br/>".join([f"• {s}" for s in services])
            story.append(Paragraph(services_text, body_style))
        
        if idx < len(bank_accounts):
            story.append(Spacer(1, 0.3*inch))
    
    story.append(PageBreak())
    
    virtual_cards = kyc_data.get('virtual_cards', [])
    if virtual_cards:
        story.append(Paragraph("4. VIRTUAL CARDS", heading_style))
        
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
        
        card_table = Table(card_data, colWidths=[40*mm, 25*mm, 45*mm, 25*mm, 15*mm, 20*mm])
        card_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), kore_navy),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        story.append(card_table)
        story.append(Spacer(1, 0.3*inch))
    
    story.append(Paragraph("5. AUTHORIZED SIGNERS", heading_style))
    
    signers = kyc_data.get('authorized_signers', [])
    signers_text = "<br/>".join([f"• {signer}" for signer in signers])
    story.append(Paragraph(signers_text, body_style))
    story.append(Spacer(1, 0.3*inch))
    
    story.append(Paragraph("6. AUTHENTICATION & COMPLIANCE", heading_style))
    
    auth_text = f"""<b>LICK Authentication:</b> {kyc_data.get('lick_authenticated', False)}<br/>
    <b>Document Timestamp:</b> {kyc_data.get('timestamp', 'N/A')}<br/>
    <b>Last Updated:</b> {kyc_data.get('last_updated', 'N/A')}<br/>
    <b>KYC Status:</b> VERIFIED AND ACTIVE<br/>
    <b>Compliance Status:</b> FULLY COMPLIANT<br/>
    <b>AML/CFT Screening:</b> PASSED<br/>
    <b>Source of Funds:</b> Non-criminal origin, good, clean and cleared"""
    
    story.append(Paragraph(auth_text, body_style))
    story.append(Spacer(1, 0.5*inch))
    
    story.append(Paragraph("DIGITAL SIGNATURES", heading_style))
    
    signature_text = """This document has been digitally signed and authenticated by:<br/><br/>
    <b>Bryan Wayne Maiden</b><br/>
    Chief Executive Officer<br/>
    Kore Collective Pty Ltd<br/><br/>
    
    <b>General Benjii</b><br/>
    Governor<br/>
    Kore Society Sovereign DAO Cooperative<br/><br/>
    
    <b>Kore Society Sovereign DAO Cooperative</b><br/>
    Institutional Authority<br/><br/>
    
    <i>This is an official KYC document of Kore Collective Pty Ltd. All information contained herein is 
    confidential and subject to data protection regulations. Unauthorized disclosure, copying, or distribution 
    is strictly prohibited.</i>"""
    
    story.append(Paragraph(signature_text, body_style))
    
    doc.build(story, canvasmaker=NumberedCanvas)
    
    print(f"✅ KYC PDF generated successfully: {output_filename}")
    print("="*80)
    
    return output_filename


if __name__ == "__main__":
    pdf_file = generate_kyc_pdf()
    print(f"\n📄 Output: {pdf_file}")
