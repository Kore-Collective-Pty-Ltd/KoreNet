#!/usr/bin/env python3
"""
Generate Branded PDF Documents for Kore Collective SSI Instructions
Creates professional PDFs with individual bank branding for each SSI
"""

import json
import os
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.pdfgen import canvas


class BankBrandedSSIPDF:
    """Generate branded SSI PDF documents for each bank"""
    
    def __init__(self, ssi_data_file):
        with open(ssi_data_file, 'r') as f:
            self.data = json.load(f)
        
        self.output_dir = "ssi_branded_pdfs"
        os.makedirs(self.output_dir, exist_ok=True)
        
        self.bank_colors = {
            "ABSA Bank Limited": (196, 18, 48),  # ABSA Red
            "First National Bank": (0, 47, 108),  # FNB Navy Blue
            "Capitec Bank Limited": (0, 114, 188),  # Capitec Blue
            "Standard Bank of South Africa": (0, 47, 95),  # Standard Bank Blue
            "Nedbank Limited": (0, 102, 51),  # Nedbank Green
            "Investec Bank Limited": (139, 0, 0),  # Investec Dark Red
            "African Bank": (230, 0, 0),  # African Bank Red
            "Sasfin Bank": (0, 51, 102),  # Sasfin Navy
            "Ithala Development Finance Corporation": (0, 102, 153),  # Ithala Blue
            "Bidvest Bank": (204, 0, 0),  # Bidvest Red
            "Access Bank South Africa": (255, 102, 0),  # Access Orange
            "Rand Merchant Bank": (0, 51, 102),  # RMB Navy
        }
    
    def create_header(self, canvas_obj, bank_name, bank_color):
        """Create bank-branded header"""
        width, height = A4
        
        canvas_obj.setFillColorRGB(bank_color[0]/255, bank_color[1]/255, bank_color[2]/255)
        canvas_obj.rect(0, height - 1.2*inch, width, 1.2*inch, fill=True, stroke=False)
        
        canvas_obj.setFillColorRGB(1, 1, 1)
        canvas_obj.setFont("Helvetica-Bold", 24)
        canvas_obj.drawCentredString(width/2, height - 0.7*inch, bank_name)
        
        canvas_obj.setFont("Helvetica", 12)
        canvas_obj.drawCentredString(width/2, height - 1.0*inch, "Standard Settlement Instructions (SSI)")
    
    def create_footer(self, canvas_obj, page_num):
        """Create professional footer"""
        width, height = A4
        
        canvas_obj.setFont("Helvetica", 8)
        canvas_obj.setFillColorRGB(0.5, 0.5, 0.5)
        
        footer_text = "CONFIDENTIAL - Standard Settlement Instructions - Kore Collective Pty Ltd"
        canvas_obj.drawCentredString(width/2, 0.5*inch, footer_text)
        
        canvas_obj.drawRightString(width - 0.5*inch, 0.5*inch, f"Page {page_num}")
        
        canvas_obj.drawString(0.5*inch, 0.5*inch, f"Generated: {datetime.now().strftime('%Y-%m-%d')}")
    
    def generate_pdf_for_bank(self, ssi_record):
        """Generate branded PDF for a single bank's SSI"""
        bank = ssi_record["bank"]
        ssi = ssi_record["ssi_instruction"]
        bank_name = bank["name"]
        
        print(f"📄 Generating PDF for {bank_name}...")
        
        safe_bank_name = bank_name.replace(" ", "_").replace("/", "_")
        pdf_filename = os.path.join(self.output_dir, f"SSI_{safe_bank_name}_Kore_Collective.pdf")
        
        doc = SimpleDocTemplate(
            pdf_filename,
            pagesize=A4,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=1.5*inch,
            bottomMargin=0.75*inch
        )
        
        elements = []
        
        styles = getSampleStyleSheet()
        
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=18,
            textColor=colors.HexColor('#%02x%02x%02x' % self.bank_colors.get(bank_name, (0, 0, 0))),
            spaceAfter=20,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor('#%02x%02x%02x' % self.bank_colors.get(bank_name, (0, 0, 0))),
            spaceAfter=12,
            spaceBefore=12,
            fontName='Helvetica-Bold'
        )
        
        normal_style = styles['Normal']
        
        elements.append(Paragraph("STANDARD SETTLEMENT INSTRUCTIONS", title_style))
        elements.append(Paragraph("Kore Collective Pty Ltd", styles['Heading3']))
        elements.append(Spacer(1, 0.3*inch))
        
        ssi_ref_data = [
            ["SSI Reference Number:", ssi["ssi_number"]],
            ["Status:", ssi["validity"]["status"]],
            ["Effective Date:", ssi["validity"]["effective_date"][:10]],
        ]
        
        ssi_ref_table = Table(ssi_ref_data, colWidths=[2.5*inch, 4*inch])
        ssi_ref_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#%02x%02x%02x' % self.bank_colors.get(bank_name, (200, 200, 200)))),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ]))
        elements.append(ssi_ref_table)
        elements.append(Spacer(1, 0.3*inch))
        
        elements.append(Paragraph("ENTITY DETAILS", heading_style))
        entity_data = [
            ["Entity Name:", ssi["entity_details"]["entity_name"]],
            ["Registration Number:", ssi["entity_details"]["registration_number"]],
            ["Entity Type:", ssi["entity_details"]["entity_type"]],
            ["Jurisdiction:", ssi["entity_details"]["jurisdiction"]],
        ]
        
        entity_table = Table(entity_data, colWidths=[2.5*inch, 4*inch])
        entity_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ]))
        elements.append(entity_table)
        elements.append(Spacer(1, 0.2*inch))
        
        elements.append(Paragraph("PRIMARY BENEFICIARY ACCOUNT", heading_style))
        beneficiary = ssi["primary_beneficiary"]
        beneficiary_data = [
            ["Beneficiary Name:", beneficiary["name"]],
            ["Account Number:", beneficiary["account_number"]],
            ["Bank Name:", beneficiary["bank_name"]],
            ["SWIFT/BIC Code:", beneficiary["swift_bic"]],
            ["Branch Code:", beneficiary["branch_code"]],
            ["Branch Name:", beneficiary["branch_name"]],
            ["Account Type:", beneficiary["account_type"]],
        ]
        
        beneficiary_table = Table(beneficiary_data, colWidths=[2.5*inch, 4*inch])
        beneficiary_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
        ]))
        elements.append(beneficiary_table)
        elements.append(Spacer(1, 0.2*inch))
        
        elements.append(Paragraph("APPROVED SETTLEMENT LIMITS", heading_style))
        limits = ssi["approved_limits"]
        limits_data = [
            ["Currency", "Approved Amount", "Description"],
            ["EUR", f"{limits['eur']['amount']:,.2f}", limits['eur']['description']],
            ["ZAR", f"{limits['zar']['amount']:,.2f}", limits['zar']['description']],
        ]
        
        limits_table = Table(limits_data, colWidths=[1.5*inch, 2.5*inch, 2.5*inch])
        limits_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#%02x%02x%02x' % self.bank_colors.get(bank_name, (0, 0, 0)))),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ]))
        elements.append(limits_table)
        elements.append(Spacer(1, 0.3*inch))
        
        elements.append(Paragraph("ALTERNATIVE BENEFICIARIES", heading_style))
        alt_ben_data = [["Name", "Relationship", "Authorization Level"]]
        for alt_ben in ssi["alternative_beneficiaries"]:
            alt_ben_data.append([
                alt_ben["name"],
                alt_ben["relationship"],
                alt_ben["authorization_level"]
            ])
        
        alt_ben_table = Table(alt_ben_data, colWidths=[2.5*inch, 2*inch, 2*inch])
        alt_ben_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ]))
        elements.append(alt_ben_table)
        elements.append(Spacer(1, 0.2*inch))
        
        elements.append(PageBreak())
        
        elements.append(Paragraph("SETTLEMENT INSTRUCTIONS", heading_style))
        settlement = ssi["settlement_instructions"]
        settlement_data = [
            ["Settlement Method:", settlement["settlement_method"]],
            ["Settlement Currency:", ", ".join(settlement["settlement_currency"])],
            ["Correspondent Bank:", settlement["correspondent_bank"]],
            ["Correspondent SWIFT:", settlement["correspondent_swift"]],
            ["Clearing System:", settlement["clearing_system"]],
            ["Settlement Account:", settlement["settlement_account"]],
        ]
        
        settlement_table = Table(settlement_data, colWidths=[2.5*inch, 4*inch])
        settlement_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ]))
        elements.append(settlement_table)
        elements.append(Spacer(1, 0.2*inch))
        
        elements.append(Paragraph("ROUTING INSTRUCTIONS", heading_style))
        routing = ssi["routing_instructions"]
        
        routing_data = [
            ["Intermediary Bank 1"],
            ["Name:", routing["intermediary_bank_1"]["name"]],
            ["SWIFT/BIC:", routing["intermediary_bank_1"]["swift_bic"]],
            ["Account:", routing["intermediary_bank_1"]["account"]],
            [""],
            ["Intermediary Bank 2"],
            ["Name:", routing["intermediary_bank_2"]["name"]],
            ["SWIFT/BIC:", routing["intermediary_bank_2"]["swift_bic"]],
            ["Account:", routing["intermediary_bank_2"]["account"]],
        ]
        
        routing_table = Table(routing_data, colWidths=[2.5*inch, 4*inch])
        routing_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 5), (0, 5), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('SPAN', (0, 0), (1, 0)),
            ('SPAN', (0, 5), (1, 5)),
            ('BACKGROUND', (0, 0), (1, 0), colors.lightgrey),
            ('BACKGROUND', (0, 5), (1, 5), colors.lightgrey),
            ('GRID', (0, 1), (-1, 3), 0.5, colors.grey),
            ('GRID', (0, 6), (-1, 8), 0.5, colors.grey),
        ]))
        elements.append(routing_table)
        elements.append(Spacer(1, 0.2*inch))
        
        elements.append(Paragraph("COMPLIANCE & REGULATORY CODES", heading_style))
        compliance = ssi["compliance_codes"]
        compliance_data = [
            ["Purpose Code:", compliance["purpose_code"]],
            ["Regulatory Code:", compliance["regulatory_code"]],
            ["Transaction Type:", compliance["transaction_type"]],
            ["AML Classification:", compliance["aml_classification"]],
            ["KYC Status:", compliance["kyc_status"]],
            ["Sanctions Screening:", compliance["sanctions_screening"]],
        ]
        
        compliance_table = Table(compliance_data, colWidths=[2.5*inch, 4*inch])
        compliance_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('BACKGROUND', (1, 4), (1, 5), colors.lightgreen),
        ]))
        elements.append(compliance_table)
        elements.append(Spacer(1, 0.2*inch))
        
        elements.append(Paragraph("AUTHORIZATION & APPROVAL", heading_style))
        auth = ssi["authorization"]
        
        auth_text = f"""
        <b>Authorized Signatories:</b><br/>
        {', '.join(auth['authorized_signatories'])}<br/><br/>
        <b>Signature Requirement:</b> {auth['signature_requirement']}<br/>
        <b>Approval Level:</b> {auth['approval_level']}<br/>
        <b>Approval Date:</b> {auth['approval_date'][:10]}
        """
        
        elements.append(Paragraph(auth_text, normal_style))
        elements.append(Spacer(1, 0.3*inch))
        
        elements.append(Paragraph("DIGITAL SIGNATURES", heading_style))
        
        sig_data = [
            ["Signatory", "Role", "Date"],
            ["BW Maiden Governor", "Primary Authority", datetime.now().strftime('%Y-%m-%d')],
            ["General Benjii", "Secondary Authority", datetime.now().strftime('%Y-%m-%d')],
            ["Kore Society Sovereign DAO", "Cooperative Authority", datetime.now().strftime('%Y-%m-%d')],
            ["Notary Public", "Certification Authority", datetime.now().strftime('%Y-%m-%d')],
        ]
        
        sig_table = Table(sig_data, colWidths=[2.5*inch, 2*inch, 2*inch])
        sig_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('TOPPADDING', (0, 0), (-1, -1), 12),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ]))
        elements.append(sig_table)
        elements.append(Spacer(1, 0.2*inch))
        
        disclaimer = """
        <b>IMPORTANT NOTICE:</b> This Standard Settlement Instruction (SSI) document is confidential and 
        intended solely for use by the named beneficiary and authorized financial institutions. 
        Any unauthorized use, disclosure, or distribution is strictly prohibited. This SSI is valid 
        until revoked in writing by Kore Collective Pty Ltd.
        """
        elements.append(Paragraph(disclaimer, ParagraphStyle(
            'Disclaimer',
            parent=normal_style,
            fontSize=8,
            textColor=colors.grey,
            alignment=TA_LEFT
        )))
        
        def add_page_decorations(canvas_obj, doc):
            canvas_obj.saveState()
            self.create_header(canvas_obj, bank_name, self.bank_colors.get(bank_name, (0, 0, 0)))
            self.create_footer(canvas_obj, doc.page)
            canvas_obj.restoreState()
        
        doc.build(elements, onFirstPage=add_page_decorations, onLaterPages=add_page_decorations)
        
        print(f"✅ Generated: {pdf_filename}")
        return pdf_filename
    
    def generate_all_pdfs(self):
        """Generate PDFs for all banks"""
        print("\n🚀 GENERATING BRANDED SSI PDFs FOR ALL BANKS")
        print("="*80)
        
        generated_files = []
        
        for idx, ssi_record in enumerate(self.data["ssi_instructions"], 1):
            print(f"\n[{idx}/{len(self.data['ssi_instructions'])}]")
            pdf_file = self.generate_pdf_for_bank(ssi_record)
            generated_files.append(pdf_file)
        
        print("\n" + "="*80)
        print("✅ ALL BRANDED SSI PDFs GENERATED SUCCESSFULLY!")
        print(f"📁 Output Directory: {self.output_dir}")
        print(f"📄 Total PDFs Generated: {len(generated_files)}")
        print("="*80)
        
        return generated_files


def main():
    ssi_data_file = "kore_collective_ssi_comprehensive_1762490655.json"
    
    if not os.path.exists(ssi_data_file):
        print(f"❌ Error: SSI data file not found: {ssi_data_file}")
        return 1
    
    generator = BankBrandedSSIPDF(ssi_data_file)
    generated_files = generator.generate_all_pdfs()
    
    print("\n📋 Generated PDF Files:")
    for pdf_file in generated_files:
        print(f"  - {pdf_file}")
    
    return 0


if __name__ == "__main__":
    exit(main())
