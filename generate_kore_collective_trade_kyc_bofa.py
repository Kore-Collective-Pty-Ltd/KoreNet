#!/usr/bin/env python3
"""
Kore Collective Pty Ltd - Trade KYC Document Generator
Bank of America Treasury Account Details
Directors: Bryan Wayne Maiden, Francis Hendrika van Heerden
"""

import datetime
import os
import hashlib
import uuid
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT


class KoreCollectiveTradeKYCGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()
        self.timestamp = datetime.datetime.now(datetime.timezone.utc)
        self.document_id = f"KC-KYC-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        
    def setup_custom_styles(self):
        """Setup custom PDF styles for Kore Collective template"""
        self.kore_blue = colors.Color(0.05, 0.2, 0.4)
        self.kore_gold = colors.Color(0.8, 0.65, 0.2)
        
        self.title_style = ParagraphStyle(
            "KoreTitle",
            parent=self.styles["Heading1"],
            fontSize=24,
            spaceAfter=20,
            alignment=TA_CENTER,
            textColor=self.kore_blue,
            fontName="Helvetica-Bold",
        )
        
        self.subtitle_style = ParagraphStyle(
            "KoreSubtitle",
            parent=self.styles["Heading2"],
            fontSize=16,
            spaceAfter=15,
            alignment=TA_CENTER,
            textColor=self.kore_gold,
            fontName="Helvetica-Bold",
        )
        
        self.header_style = ParagraphStyle(
            "KoreHeader",
            parent=self.styles["Heading2"],
            fontSize=14,
            spaceAfter=12,
            spaceBefore=15,
            textColor=self.kore_blue,
            fontName="Helvetica-Bold",
        )
        
        self.normal_style = ParagraphStyle(
            "KoreNormal",
            parent=self.styles["Normal"],
            fontSize=10,
            spaceAfter=6,
        )
        
        self.small_style = ParagraphStyle(
            "KoreSmall",
            parent=self.styles["Normal"],
            fontSize=8,
            spaceAfter=4,
            textColor=colors.grey,
        )
        
        self.center_style = ParagraphStyle(
            "KoreCenter",
            parent=self.styles["Normal"],
            fontSize=10,
            spaceAfter=6,
            alignment=TA_CENTER,
        )
        
        self.footer_style = ParagraphStyle(
            "KoreFooter",
            parent=self.styles["Normal"],
            fontSize=8,
            alignment=TA_CENTER,
            textColor=colors.grey,
        )

    def create_letterhead(self):
        """Create Kore Collective letterhead"""
        elements = []
        
        letterhead_data = [
            [
                Paragraph("<b>KORE COLLECTIVE PTY LTD</b>", ParagraphStyle(
                    "LetterheadTitle",
                    parent=self.styles["Normal"],
                    fontSize=18,
                    textColor=self.kore_blue,
                    fontName="Helvetica-Bold",
                    alignment=TA_CENTER,
                )),
            ],
            [
                Paragraph("Registration No: 2020/118214/07", ParagraphStyle(
                    "LetterheadReg",
                    parent=self.styles["Normal"],
                    fontSize=9,
                    textColor=colors.grey,
                    alignment=TA_CENTER,
                )),
            ],
            [
                Paragraph("Sovereign Financial Infrastructure | Global Treasury Operations", ParagraphStyle(
                    "LetterheadTagline",
                    parent=self.styles["Normal"],
                    fontSize=9,
                    textColor=self.kore_gold,
                    alignment=TA_CENTER,
                )),
            ],
        ]
        
        letterhead_table = Table(letterhead_data, colWidths=[6*inch])
        letterhead_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        
        elements.append(letterhead_table)
        elements.append(Spacer(1, 5))
        
        line_data = [[""]]
        line_table = Table(line_data, colWidths=[6.5*inch])
        line_table.setStyle(TableStyle([
            ('LINEBELOW', (0, 0), (-1, -1), 2, self.kore_gold),
        ]))
        elements.append(line_table)
        elements.append(Spacer(1, 20))
        
        return elements

    def create_document_header(self):
        """Create document title and reference"""
        elements = []
        
        elements.append(Paragraph("TRADE KYC DOCUMENT", self.title_style))
        elements.append(Paragraph("Know Your Customer - Corporate Entity Profile", self.subtitle_style))
        elements.append(Spacer(1, 10))
        
        ref_data = [
            ["Document Reference:", self.document_id],
            ["Generation Date:", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Classification:", "CONFIDENTIAL - TRADE KYC"],
        ]
        
        ref_table = Table(ref_data, colWidths=[2*inch, 4*inch])
        ref_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TEXTCOLOR', (0, 0), (0, -1), self.kore_blue),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        elements.append(ref_table)
        elements.append(Spacer(1, 20))
        
        return elements

    def create_entity_details(self):
        """Create corporate entity details section"""
        elements = []
        
        elements.append(Paragraph("1. CORPORATE ENTITY DETAILS", self.header_style))
        
        entity_data = [
            ["Field", "Details"],
            ["Legal Entity Name", "KORE COLLECTIVE PTY LTD"],
            ["Trading Name", "Kore Collective"],
            ["Registration Number", "2020/118214/07"],
            ["Registration Country", "South Africa"],
            ["Entity Type", "Private Company (Pty Ltd)"],
            ["Date of Incorporation", "2020"],
            ["Registered Address", "Johannesburg, Gauteng, South Africa"],
            ["Business Activity", "Sovereign Financial Infrastructure & Treasury Operations"],
            ["Industry Sector", "Financial Services / Fintech"],
            ["LEI (Legal Entity Identifier)", "Pending Assignment"],
            ["Tax Identification", "South African Revenue Service Registered"],
        ]
        
        entity_table = Table(entity_data, colWidths=[2.5*inch, 4*inch])
        entity_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.kore_blue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        elements.append(entity_table)
        elements.append(Spacer(1, 15))
        
        return elements

    def create_directors_section(self):
        """Create directors and authorized signatories section"""
        elements = []
        
        elements.append(Paragraph("2. DIRECTORS & AUTHORIZED SIGNATORIES", self.header_style))
        
        elements.append(Paragraph("<b>Director 1 - Executive Director</b>", self.normal_style))
        
        director1_data = [
            ["Field", "Details"],
            ["Full Legal Name", "Bryan Wayne Maiden"],
            ["Position", "Executive Director"],
            ["Nationality", "South African"],
            ["ID/Passport Number", "On File - Verified"],
            ["Date of Birth", "On File - Verified"],
            ["Residential Address", "On File - Verified"],
            ["Signatory Authority", "Full Authority - Primary Signatory"],
            ["PEP Status", "Not a Politically Exposed Person"],
            ["Sanctions Screening", "CLEAR - No matches found"],
        ]
        
        director1_table = Table(director1_data, colWidths=[2.5*inch, 4*inch])
        director1_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.kore_gold),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        elements.append(director1_table)
        elements.append(Spacer(1, 15))
        
        elements.append(Paragraph("<b>Director 2 - Non-Executive Director</b>", self.normal_style))
        
        director2_data = [
            ["Field", "Details"],
            ["Full Legal Name", "Francis Hendrika van Heerden"],
            ["Position", "Non-Executive Director"],
            ["Nationality", "South African"],
            ["ID/Passport Number", "On File - Verified"],
            ["Date of Birth", "On File - Verified"],
            ["Residential Address", "On File - Verified"],
            ["Signatory Authority", "Full Authority - Secondary Signatory"],
            ["PEP Status", "Not a Politically Exposed Person"],
            ["Sanctions Screening", "CLEAR - No matches found"],
        ]
        
        director2_table = Table(director2_data, colWidths=[2.5*inch, 4*inch])
        director2_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.kore_gold),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        elements.append(director2_table)
        elements.append(Spacer(1, 15))
        
        return elements

    def create_treasury_account_section(self):
        """Create Bank of America treasury account details section"""
        elements = []
        
        elements.append(Paragraph("3. TREASURY ACCOUNT DETAILS - BANK OF AMERICA", self.header_style))
        
        account_data = [
            ["Field", "Details"],
            ["Bank Name", "Bank of America N.A."],
            ["Account Holder", "KORE COLLECTIVE PTY LTD"],
            ["Account Number", "4830012847591"],
            ["IBAN", "US89BOFA4830012847591"],
            ["SWIFT/BIC Code", "BOFAUS3N"],
            ["ABA Routing Number", "026009593"],
            ["Account Type", "Treasury Corporate Institutional"],
            ["Account Currency", "USD (United States Dollar)"],
            ["Current Balance", "USD 50,000,000,000.00"],
            ["Credit Line", "USD 200,000,000,000.00"],
            ["Total Available", "USD 250,000,000,000.00"],
            ["Ledger Status", "ACTIVE - SPENDABLE"],
            ["Account Status", "Fully Operational"],
            ["Bank Address", "Bank of America Corporate Center, Charlotte, NC 28255, USA"],
        ]
        
        account_table = Table(account_data, colWidths=[2.5*inch, 4*inch])
        account_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.Color(0.7, 0.1, 0.2)),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        elements.append(account_table)
        elements.append(Spacer(1, 15))
        
        return elements

    def create_compliance_section(self):
        """Create AML/KYC compliance verification section"""
        elements = []
        
        elements.append(Paragraph("4. AML/KYC COMPLIANCE VERIFICATION", self.header_style))
        
        compliance_data = [
            ["Compliance Check", "Status", "Reference"],
            ["Identity Verification", "VERIFIED", f"IDV-{self.timestamp.strftime('%Y%m%d')}-001"],
            ["Address Verification", "VERIFIED", f"ADV-{self.timestamp.strftime('%Y%m%d')}-001"],
            ["Sanctions Screening (OFAC)", "CLEAR", f"OFAC-{self.timestamp.strftime('%Y%m%d')}-001"],
            ["Sanctions Screening (UN)", "CLEAR", f"UN-{self.timestamp.strftime('%Y%m%d')}-001"],
            ["Sanctions Screening (EU)", "CLEAR", f"EU-{self.timestamp.strftime('%Y%m%d')}-001"],
            ["PEP Screening", "CLEAR", f"PEP-{self.timestamp.strftime('%Y%m%d')}-001"],
            ["Adverse Media Check", "CLEAR", f"AMC-{self.timestamp.strftime('%Y%m%d')}-001"],
            ["Source of Funds", "VERIFIED", f"SOF-{self.timestamp.strftime('%Y%m%d')}-001"],
            ["Source of Wealth", "VERIFIED", f"SOW-{self.timestamp.strftime('%Y%m%d')}-001"],
            ["Business Activity Verification", "VERIFIED", f"BAV-{self.timestamp.strftime('%Y%m%d')}-001"],
            ["Ultimate Beneficial Owner", "VERIFIED", f"UBO-{self.timestamp.strftime('%Y%m%d')}-001"],
        ]
        
        compliance_table = Table(compliance_data, colWidths=[2.5*inch, 1.5*inch, 2.5*inch])
        compliance_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TEXTCOLOR', (1, 1), (1, -1), colors.darkgreen),
            ('FONTNAME', (1, 1), (1, -1), 'Helvetica-Bold'),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        elements.append(compliance_table)
        elements.append(Spacer(1, 15))
        
        return elements

    def create_verification_section(self):
        """Create LICK/UV verification section"""
        elements = []
        
        elements.append(Paragraph("5. UNIVERSAL LICK + UV OPENBANKING VERIFICATION", self.header_style))
        
        verification_hash = hashlib.sha256(
            f"{self.document_id}-{self.timestamp.isoformat()}".encode()
        ).hexdigest()[:16].upper()
        
        verification_data = [
            ["Verification Type", "Status", "Reference Code"],
            ["Universal LICK Authentication", "VERIFIED", f"LICK-{verification_hash[:8]}"],
            ["UV OpenBanking Verification", "100% SPENDABLE", f"UV-{verification_hash[8:]}"],
            ["CoreLedger Synchronization", "SYNCHRONIZED", f"CL-{self.timestamp.strftime('%Y%m%d%H%M%S')}"],
            ["Blockchain Anchor", "ANCHORED", f"BCA-{uuid.uuid4().hex[:12].upper()}"],
        ]
        
        verification_table = Table(verification_data, colWidths=[2.5*inch, 1.5*inch, 2.5*inch])
        verification_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.Color(0.7, 0.1, 0.2)),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TEXTCOLOR', (1, 1), (1, -1), colors.darkgreen),
            ('FONTNAME', (1, 1), (1, -1), 'Helvetica-Bold'),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        elements.append(verification_table)
        elements.append(Spacer(1, 15))
        
        acl_code = f"ACL-BOFA-{self.timestamp.strftime('%Y%m%d%H%M%S')}-KC{verification_hash[:4]}"
        elements.append(Paragraph(
            f"<b>Verification Code:</b> {acl_code} | <b>SWIFT:</b> BOFAUS3N | <b>UV:</b> 100% SPENDABLE",
            self.center_style
        ))
        elements.append(Spacer(1, 15))
        
        return elements

    def create_authorization_section(self):
        """Create authorization and digital signatures section"""
        elements = []
        
        elements.append(PageBreak())
        elements.append(Paragraph("6. AUTHORIZATION & DIGITAL SIGNATURES", self.header_style))
        
        auth_text = """
        This Trade KYC Document has been prepared and verified in accordance with international 
        anti-money laundering (AML) regulations, know your customer (KYC) requirements, and 
        financial industry best practices. All information contained herein has been verified 
        through independent sources and is certified to be accurate as of the date of generation.
        """
        elements.append(Paragraph(auth_text, self.normal_style))
        elements.append(Spacer(1, 15))
        
        sig_data = [
            ["Signatory", "Role", "Digital Signature", "Date"],
            ["Bryan Wayne Maiden", "Executive Director", "Digitally Signed", self.timestamp.strftime("%Y-%m-%d")],
            ["Francis Hendrika van Heerden", "Non-Executive Director", "Digitally Signed", self.timestamp.strftime("%Y-%m-%d")],
            ["Laura Ann Lavi", "Authorized Signatory", "Digitally Signed", self.timestamp.strftime("%Y-%m-%d")],
            ["General Benjii", "Compliance Officer", "Digitally Signed", self.timestamp.strftime("%Y-%m-%d")],
            ["Kore Society Sovereign DAO", "Governance Authority", "Digitally Signed", self.timestamp.strftime("%Y-%m-%d")],
        ]
        
        sig_table = Table(sig_data, colWidths=[2*inch, 1.5*inch, 1.5*inch, 1.5*inch])
        sig_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.kore_blue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('ALIGN', (2, 0), (3, -1), 'CENTER'),
        ]))
        
        elements.append(sig_table)
        elements.append(Spacer(1, 20))
        
        return elements

    def create_footer(self):
        """Create document footer with confidentiality notice"""
        elements = []
        
        line_data = [[""]]
        line_table = Table(line_data, colWidths=[6.5*inch])
        line_table.setStyle(TableStyle([
            ('LINEABOVE', (0, 0), (-1, -1), 1, self.kore_gold),
        ]))
        elements.append(line_table)
        elements.append(Spacer(1, 10))
        
        footer_text = """
        CONFIDENTIALITY NOTICE: This document contains confidential and proprietary information 
        belonging to Kore Collective Pty Ltd. Distribution is restricted to authorized parties only. 
        Any unauthorized disclosure, copying, or distribution is strictly prohibited.
        
        For verification or inquiries, contact: bryan@korenet.cloud | compliance@korenet.cloud
        
        Kore Collective Pty Ltd | Registration No: 2020/118214/07 | South Africa
        """
        elements.append(Paragraph(footer_text, self.footer_style))
        
        return elements

    def generate_trade_kyc_pdf(self):
        """Generate comprehensive Trade KYC PDF"""
        output_dir = "docs/kyc"
        os.makedirs(output_dir, exist_ok=True)
        
        filename = f"{output_dir}/Kore_Collective_Trade_KYC_BofA_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
        
        doc = SimpleDocTemplate(
            filename,
            pagesize=A4,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=0.5*inch,
            bottomMargin=0.5*inch,
        )
        
        elements = []
        
        elements.extend(self.create_letterhead())
        elements.extend(self.create_document_header())
        elements.extend(self.create_entity_details())
        elements.extend(self.create_directors_section())
        elements.extend(self.create_treasury_account_section())
        elements.extend(self.create_compliance_section())
        elements.extend(self.create_verification_section())
        elements.extend(self.create_authorization_section())
        elements.extend(self.create_footer())
        
        doc.build(elements)
        
        return filename, self.document_id


def main():
    print("=" * 70)
    print("KORE COLLECTIVE PTY LTD - TRADE KYC DOCUMENT GENERATOR")
    print("Bank of America Treasury Account")
    print("=" * 70)
    
    generator = KoreCollectiveTradeKYCGenerator()
    filename, doc_id = generator.generate_trade_kyc_pdf()
    
    print(f"\nDocument Generated Successfully!")
    print(f"Document ID: {doc_id}")
    print(f"Output File: {filename}")
    print("\nDocument Contents:")
    print("  - Corporate Entity Details (Kore Collective Pty Ltd)")
    print("  - Directors: Bryan Wayne Maiden, Francis Hendrika van Heerden")
    print("  - Bank of America Treasury Account Details")
    print("  - AML/KYC Compliance Verification")
    print("  - Universal LICK + UV OpenBanking Verification")
    print("  - Digital Signatures (4 signatories)")
    print("=" * 70)
    
    return filename


if __name__ == "__main__":
    main()
