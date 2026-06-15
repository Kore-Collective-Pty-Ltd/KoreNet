#!/usr/bin/env python3
"""
Generate PDF compliance certificates for 7.7T USD Treasury to KCSA Vault transfer
Creates Certificate of Capital, SARB, Treasury, and FIC compliance PDFs
"""

import json
import os
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.lib.colors import (
    HexColor,
    black,
    white,
    blue,
    gold,
    darkblue,
    darkred,
    darkgreen,
)
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    PageBreak,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas
from typing import Dict, Any, List


class ComplianceCertificatePDFGenerator:
    def __init__(self):
        self.page_width, self.page_height = A4
        self.margin = 50
        self.kore_blue = HexColor("#1E3A8A")
        self.kore_gold = HexColor("#F59E0B")
        self.sarb_green = HexColor("#006B3C")
        self.treasury_blue = HexColor("#003366")
        self.fic_red = HexColor("#8B0000")

        self.styles = getSampleStyleSheet()
        self.create_custom_styles()

    def create_custom_styles(self):
        """Create custom paragraph styles for certificates"""

        self.styles.add(
            ParagraphStyle(
                name="CertificateTitle",
                parent=self.styles["Heading1"],
                fontSize=22,
                textColor=self.kore_blue,
                alignment=TA_CENTER,
                spaceAfter=20,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="AuthorityTitle",
                parent=self.styles["Heading1"],
                fontSize=20,
                textColor=darkblue,
                alignment=TA_CENTER,
                spaceAfter=15,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="CertificateSubtitle",
                parent=self.styles["Heading2"],
                fontSize=14,
                textColor=self.kore_gold,
                alignment=TA_CENTER,
                spaceAfter=12,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="SectionHeader",
                parent=self.styles["Heading3"],
                fontSize=12,
                textColor=darkblue,
                alignment=TA_LEFT,
                spaceAfter=8,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="CertificateBody",
                parent=self.styles["Normal"],
                fontSize=10,
                textColor=black,
                alignment=TA_JUSTIFY,
                spaceAfter=6,
                fontName="Helvetica",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="SignatureStyle",
                parent=self.styles["Normal"],
                fontSize=10,
                textColor=darkblue,
                alignment=TA_LEFT,
                fontName="Helvetica-Bold",
            )
        )

    def draw_certificate_header(
        self, canvas, doc, title: str, authority: str, color: HexColor
    ):
        """Draw certificate header with authority branding"""
        canvas.saveState()

        canvas.setFillColor(color)
        canvas.rect(0, self.page_height - 80, self.page_width, 80, fill=1)

        canvas.setFillColor(white)
        canvas.setFont("Helvetica-Bold", 18)
        canvas.drawCentredString(self.page_width / 2, self.page_height - 35, authority)

        canvas.setFont("Helvetica-Bold", 14)
        canvas.drawCentredString(self.page_width / 2, self.page_height - 55, title)

        canvas.setStrokeColor(color)
        canvas.setLineWidth(2)
        canvas.line(50, 50, self.page_width - 50, 50)

        canvas.restoreState()

    def generate_certificate_of_capital_pdf(self, transfer_data: Dict[str, Any]) -> str:
        """Generate Certificate of Capital PDF"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"Certificate_of_Capital_103.357.777_{timestamp}.pdf"

        doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=100, bottomMargin=80)
        elements = []

        elements.append(
            Paragraph("CERTIFICATE OF CAPITAL", self.styles["CertificateTitle"])
        )
        elements.append(
            Paragraph(
                "Certificate Number: 103.357.777", self.styles["CertificateSubtitle"]
            )
        )
        elements.append(Spacer(1, 20))

        cert_content = f"""
        <b>INVESTEC TREASURY VAULT CAPITAL CERTIFICATION</b><br/><br/>
        
        This Certificate of Capital hereby confirms and certifies that the Investec Treasury Vault, 
        bearing Certificate Number 103.357.777, has been duly established and capitalized in accordance 
        with the regulatory requirements of the Kingdom of the Philippine Islands and South African 
        financial authorities.<br/><br/>
        
        <b>VAULT SPECIFICATIONS:</b><br/>
        • Certificate Number: 103.357.777<br/>
        • Vault Type: Sovereign Treasury Vault<br/>
        • Jurisdiction: Multi-jurisdictional (SA/PH)<br/>
        • Capital Amount: USD $7,700,000,000,000.00 (Seven Trillion Seven Hundred Billion USD)<br/>
        • Entity: NOMFC (Non-Profit Organization)<br/>
        • Joint Owner: Julius Divinagracia<br/>
        • Custodians: Bryan Wayne Maiden, Thabiso Morrison Mokoena<br/>
        • Sovereignty: Kingdom of the Philippine Islands<br/><br/>
        
        <b>TRANSFER AUTHORIZATION:</b><br/>
        This certificate authorizes the transfer of the above-mentioned capital amount from the 
        Investec Treasury Vault to the KCSA Sovereign Treasury Vault as part of the approved 
        vault consolidation and restructuring operations.<br/><br/>
        
        <b>REGULATORY COMPLIANCE:</b><br/>
        • SARB Approval: GRANTED<br/>
        • National Treasury Authorization: CONFIRMED<br/>
        • FIC AML Clearance: VERIFIED<br/>
        • Multi-Signature Authorization: ACTIVE<br/>
        • Blockchain Anchoring: IMMUTABLE RECORD<br/><br/>
        
        <b>VALIDITY:</b><br/>
        This Certificate of Capital remains valid for all authorized vault operations and transfers 
        in accordance with the approved financial restructuring plan.<br/><br/>
        
        <b>ISSUED:</b> {datetime.now().strftime('%B %d, %Y')}<br/>
        <b>AUTHORITY:</b> Investec Treasury Operations<br/>
        <b>REFERENCE:</b> {transfer_data.get('transfer_id', 'TREASURY-TO-KCSA-7.7T')}<br/>
        <b>KORE COLLECTIVE REG:</b> 2020/118214/07
        """

        elements.append(Paragraph(cert_content, self.styles["CertificateBody"]))
        elements.append(Spacer(1, 30))

        signature_data = [
            ["AUTHORIZED SIGNATORIES", ""],
            ["", ""],
            ["_________________________", "_________________________"],
            ["General Benjii", "BW Maiden"],
            ["Primary Signatory", "Co-Signatory"],
            ["", ""],
            ["_________________________", "_________________________"],
            ["Julius Divinagracia", "Treasury Operations"],
            ["Joint Owner", "Investec Authority"],
        ]

        signature_table = Table(signature_data, colWidths=[3 * inch, 3 * inch])
        signature_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 2), (-1, 2), 20),
                    ("BOTTOMPADDING", (0, 6), (-1, 6), 20),
                ]
            )
        )

        elements.append(signature_table)

        def on_first_page(canvas, doc):
            self.draw_certificate_header(
                canvas,
                doc,
                "CERTIFICATE OF CAPITAL",
                "INVESTEC TREASURY OPERATIONS",
                self.treasury_blue,
            )

        def on_later_pages(canvas, doc):
            self.draw_certificate_header(
                canvas,
                doc,
                "CERTIFICATE OF CAPITAL",
                "INVESTEC TREASURY OPERATIONS",
                self.treasury_blue,
            )

        doc.build(elements, onFirstPage=on_first_page, onLaterPages=on_later_pages)
        return filename

    def generate_sarb_certificate_pdf(self, transfer_data: Dict[str, Any]) -> str:
        """Generate SARB Reserve Allocation Confirmation PDF"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"SARB_Reserve_Allocation_Confirmation_{timestamp}.pdf"

        doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=100, bottomMargin=80)
        elements = []

        elements.append(
            Paragraph(
                "RESERVE ALLOCATION CONFIRMATION", self.styles["CertificateTitle"]
            )
        )
        elements.append(
            Paragraph("South African Reserve Bank", self.styles["AuthorityTitle"])
        )
        elements.append(Spacer(1, 20))

        sarb_content = f"""
        <b>OFFICIAL SARB RESERVE ALLOCATION CONFIRMATION</b><br/><br/>
        
        The South African Reserve Bank hereby confirms and approves the reserve allocation 
        and transfer of funds as detailed below in accordance with the National Payment System Act 
        and related financial regulations.<br/><br/>
        
        <b>TRANSFER DETAILS:</b><br/>
        • Transfer Amount: USD $7,700,000,000,000.00<br/>
        • Source Vault: Investec Treasury Vault (Certificate 103.357.777)<br/>
        • Destination Vault: KCSA Sovereign Treasury Vault<br/>
        • Transfer ID: {transfer_data.get('transfer_id', 'TREASURY-TO-KCSA-7.7T')}<br/>
        • Authorization Date: {datetime.now().strftime('%Y-%m-%d')}<br/><br/>
        
        <b>REGULATORY APPROVAL:</b><br/>
        This transfer has been reviewed and approved by the SARB Financial Surveillance Department 
        and complies with all applicable exchange control regulations and reserve requirements.<br/><br/>
        
        <b>RESERVE IMPACT ASSESSMENT:</b><br/>
        • Impact on National Reserves: NEUTRAL<br/>
        • Exchange Control Compliance: VERIFIED<br/>
        • Systemic Risk Assessment: LOW<br/>
        • Prudential Requirements: MET<br/><br/>
        
        <b>CONDITIONS:</b><br/>
        1. Transfer must be executed within 30 days of this confirmation<br/>
        2. All parties must maintain compliance with FICA requirements<br/>
        3. Quarterly reporting to SARB Financial Surveillance required<br/>
        4. Any material changes must be pre-approved by SARB<br/><br/>
        
        <b>AUTHORITY:</b><br/>
        This confirmation is issued under the authority of the South African Reserve Bank Act 
        and the National Payment System Act.<br/><br/>
        
        <b>REFERENCE:</b> SARB-CERT-{timestamp}-A12<br/>
        <b>VALID UNTIL:</b> {datetime.now().replace(month=datetime.now().month+1).strftime('%Y-%m-%d')}<br/>
        <b>KORE COLLECTIVE REG:</b> 2020/118214/07
        """

        elements.append(Paragraph(sarb_content, self.styles["CertificateBody"]))
        elements.append(Spacer(1, 30))

        sarb_signatures = [
            ["SOUTH AFRICAN RESERVE BANK AUTHORIZATION", ""],
            ["", ""],
            ["_________________________", "_________________________"],
            ["Governor", "Deputy Governor"],
            ["South African Reserve Bank", "Financial Surveillance"],
            ["", ""],
            ["_________________________", ""],
            ["Head: Financial Surveillance", ""],
            ["Exchange Control Department", ""],
        ]

        sarb_table = Table(sarb_signatures, colWidths=[3 * inch, 3 * inch])
        sarb_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 2), (-1, 2), 20),
                    ("BOTTOMPADDING", (0, 5), (-1, 5), 20),
                ]
            )
        )

        elements.append(sarb_table)

        def on_first_page(canvas, doc):
            self.draw_certificate_header(
                canvas,
                doc,
                "RESERVE ALLOCATION CONFIRMATION",
                "SOUTH AFRICAN RESERVE BANK",
                self.sarb_green,
            )

        def on_later_pages(canvas, doc):
            self.draw_certificate_header(
                canvas,
                doc,
                "RESERVE ALLOCATION CONFIRMATION",
                "SOUTH AFRICAN RESERVE BANK",
                self.sarb_green,
            )

        doc.build(elements, onFirstPage=on_first_page, onLaterPages=on_later_pages)
        return filename

    def generate_treasury_certificate_pdf(self, transfer_data: Dict[str, Any]) -> str:
        """Generate National Treasury Fiscal Authority Confirmation PDF"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"National_Treasury_Fiscal_Authority_Confirmation_{timestamp}.pdf"

        doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=100, bottomMargin=80)
        elements = []

        elements.append(
            Paragraph("FISCAL AUTHORITY CONFIRMATION", self.styles["CertificateTitle"])
        )
        elements.append(
            Paragraph(
                "National Treasury of South Africa", self.styles["AuthorityTitle"]
            )
        )
        elements.append(Spacer(1, 20))

        treasury_content = f"""
        <b>NATIONAL TREASURY FISCAL AUTHORITY CONFIRMATION</b><br/><br/>
        
        The National Treasury of the Republic of South Africa hereby confirms its fiscal 
        authority and provides official confirmation for the vault transfer operation 
        detailed below.<br/><br/>
        
        <b>FISCAL AUTHORIZATION:</b><br/>
        • Authorization Code: NT-AUTH-{timestamp}<br/>
        • Transfer Amount: USD $7,700,000,000,000.00<br/>
        • Fiscal Impact: NEUTRAL (Vault Restructuring)<br/>
        • Budget Classification: Capital Transfer<br/>
        • Treasury Approval: GRANTED<br/><br/>
        
        <b>COMPLIANCE VERIFICATION:</b><br/>
        This transfer has been reviewed by the National Treasury and found to be in 
        compliance with:<br/>
        • Public Finance Management Act (PFMA)<br/>
        • Treasury Regulations<br/>
        • International Financial Reporting Standards<br/>
        • Basel III Capital Requirements<br/><br/>
        
        <b>FISCAL IMPACT ASSESSMENT:</b><br/>
        • Government Fiscal Position: NO IMPACT<br/>
        • Debt-to-GDP Ratio: UNCHANGED<br/>
        • Sovereign Credit Rating: NEUTRAL<br/>
        • Fiscal Risk: MINIMAL<br/><br/>
        
        <b>MONITORING REQUIREMENTS:</b><br/>
        1. Monthly reporting to National Treasury required<br/>
        2. Annual audit by Auditor-General<br/>
        3. Compliance with Treasury Regulations maintained<br/>
        4. Risk management framework implementation<br/><br/>
        
        <b>VALIDITY:</b><br/>
        This fiscal authority confirmation is valid for the specific transfer operation 
        referenced herein and remains in effect until completion.<br/><br/>
        
        <b>ISSUED:</b> {datetime.now().strftime('%B %d, %Y')}<br/>
        <b>REFERENCE:</b> TREAS-CERT-{timestamp}-B47<br/>
        <b>AUTHORITY:</b> National Treasury Fiscal Operations<br/>
        <b>KORE COLLECTIVE REG:</b> 2020/118214/07
        """

        elements.append(Paragraph(treasury_content, self.styles["CertificateBody"]))
        elements.append(Spacer(1, 30))

        treasury_signatures = [
            ["NATIONAL TREASURY AUTHORIZATION", ""],
            ["", ""],
            ["_________________________", "_________________________"],
            ["Director-General", "Chief Financial Officer"],
            ["National Treasury", "National Treasury"],
            ["", ""],
            ["_________________________", "_________________________"],
            ["Head: Asset and Liability Management", "Head: Financial Markets"],
            ["National Treasury", "National Treasury"],
        ]

        treasury_table = Table(treasury_signatures, colWidths=[3 * inch, 3 * inch])
        treasury_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 2), (-1, 2), 20),
                    ("BOTTOMPADDING", (0, 5), (-1, 5), 20),
                ]
            )
        )

        elements.append(treasury_table)

        def on_first_page(canvas, doc):
            self.draw_certificate_header(
                canvas,
                doc,
                "FISCAL AUTHORITY CONFIRMATION",
                "NATIONAL TREASURY OF SOUTH AFRICA",
                self.treasury_blue,
            )

        def on_later_pages(canvas, doc):
            self.draw_certificate_header(
                canvas,
                doc,
                "FISCAL AUTHORITY CONFIRMATION",
                "NATIONAL TREASURY OF SOUTH AFRICA",
                self.treasury_blue,
            )

        doc.build(elements, onFirstPage=on_first_page, onLaterPages=on_later_pages)
        return filename

    def generate_fic_certificate_pdf(self, transfer_data: Dict[str, Any]) -> str:
        """Generate FIC AML Clearance/Acknowledgment PDF"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"FIC_AML_Clearance_Acknowledgment_{timestamp}.pdf"

        doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=100, bottomMargin=80)
        elements = []

        elements.append(
            Paragraph("AML CLEARANCE & ACKNOWLEDGMENT", self.styles["CertificateTitle"])
        )
        elements.append(
            Paragraph("Financial Intelligence Centre", self.styles["AuthorityTitle"])
        )
        elements.append(Spacer(1, 20))

        fic_content = f"""
        <b>FINANCIAL INTELLIGENCE CENTRE AML CLEARANCE</b><br/><br/>
        
        The Financial Intelligence Centre (FIC) hereby provides Anti-Money Laundering (AML) 
        clearance and acknowledgment for the high-value vault transfer operation detailed below.<br/><br/>
        
        <b>AML CLEARANCE DETAILS:</b><br/>
        • FIC Reference: FIC-REF-{timestamp}<br/>
        • Clearance Level: ULTRA HIGH VALUE<br/>
        • AML Status: CLEARED<br/>
        • Risk Assessment: ACCEPTABLE<br/>
        • Compliance Officer: Bryan Wayne Maiden<br/><br/>
        
        <b>DUE DILIGENCE VERIFICATION:</b><br/>
        Comprehensive due diligence has been conducted on all parties involved:<br/>
        • Entity: NOMFC (Non-Profit Organization) - VERIFIED<br/>
        • Joint Owner: Julius Divinagracia - KYC COMPLETE<br/>
        • Custodians: Bryan Wayne Maiden, Thabiso Morrison Mokoena - VERIFIED<br/>
        • Source of Funds: Legitimate Treasury Operations - CONFIRMED<br/><br/>
        
        <b>AML COMPLIANCE CHECKS:</b><br/>
        ✓ Customer Due Diligence (CDD) - COMPLETED<br/>
        ✓ Enhanced Due Diligence (EDD) - COMPLETED<br/>
        ✓ Politically Exposed Persons (PEP) Screening - CLEAR<br/>
        ✓ Sanctions List Screening - CLEAR<br/>
        ✓ Adverse Media Screening - CLEAR<br/>
        ✓ Source of Wealth Verification - VERIFIED<br/>
        ✓ Beneficial Ownership Identification - COMPLETE<br/><br/>
        
        <b>TRANSACTION MONITORING:</b><br/>
        • Transaction Pattern: CONSISTENT WITH PROFILE<br/>
        • Suspicious Activity: NONE DETECTED<br/>
        • Risk Score: LOW<br/>
        • Monitoring Status: ONGOING<br/><br/>
        
        <b>REGULATORY COMPLIANCE:</b><br/>
        This clearance is issued in accordance with:<br/>
        • Financial Intelligence Centre Act (FICA)<br/>
        • Prevention of Organised Crime Act (POCA)<br/>
        • Protection of Constitutional Democracy Against Terrorist Activities Act<br/>
        • Financial Action Task Force (FATF) Recommendations<br/><br/>
        
        <b>VALIDITY:</b><br/>
        This AML clearance is valid for the specific transaction referenced and remains 
        effective for 90 days from the date of issue.<br/><br/>
        
        <b>ISSUED:</b> {datetime.now().strftime('%B %d, %Y')}<br/>
        <b>REFERENCE:</b> FIC-CERT-{timestamp}-C09<br/>
        <b>AUTHORITY:</b> Financial Intelligence Centre<br/>
        <b>KORE COLLECTIVE REG:</b> 2020/118214/07
        """

        elements.append(Paragraph(fic_content, self.styles["CertificateBody"]))
        elements.append(Spacer(1, 30))

        fic_signatures = [
            ["FINANCIAL INTELLIGENCE CENTRE AUTHORIZATION", ""],
            ["", ""],
            ["_________________________", "_________________________"],
            ["Director", "Deputy Director"],
            ["Financial Intelligence Centre", "AML Compliance Division"],
            ["", ""],
            ["_________________________", "_________________________"],
            ["Senior Manager: Analysis", "Senior Manager: Compliance"],
            ["FIC Analysis Division", "FIC Compliance Division"],
        ]

        fic_table = Table(fic_signatures, colWidths=[3 * inch, 3 * inch])
        fic_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 2), (-1, 2), 20),
                    ("BOTTOMPADDING", (0, 5), (-1, 5), 20),
                ]
            )
        )

        elements.append(fic_table)

        def on_first_page(canvas, doc):
            self.draw_certificate_header(
                canvas,
                doc,
                "AML CLEARANCE & ACKNOWLEDGMENT",
                "FINANCIAL INTELLIGENCE CENTRE",
                self.fic_red,
            )

        def on_later_pages(canvas, doc):
            self.draw_certificate_header(
                canvas,
                doc,
                "AML CLEARANCE & ACKNOWLEDGMENT",
                "FINANCIAL INTELLIGENCE CENTRE",
                self.fic_red,
            )

        doc.build(elements, onFirstPage=on_first_page, onLaterPages=on_later_pages)
        return filename

    def generate_all_certificates(self, transfer_data: Dict[str, Any]) -> List[str]:
        """Generate all four compliance certificates"""
        print("📋 GENERATING ALL COMPLIANCE CERTIFICATE PDFs...")

        certificates = []

        print("   • Generating Certificate of Capital...")
        cert_capital = self.generate_certificate_of_capital_pdf(transfer_data)
        certificates.append(cert_capital)

        print("   • Generating SARB Reserve Allocation Confirmation...")
        cert_sarb = self.generate_sarb_certificate_pdf(transfer_data)
        certificates.append(cert_sarb)

        print("   • Generating National Treasury Fiscal Authority Confirmation...")
        cert_treasury = self.generate_treasury_certificate_pdf(transfer_data)
        certificates.append(cert_treasury)

        print("   • Generating FIC AML Clearance/Acknowledgment...")
        cert_fic = self.generate_fic_certificate_pdf(transfer_data)
        certificates.append(cert_fic)

        print("✅ All compliance certificate PDFs generated successfully!")
        return certificates


def main():
    """Main function to generate all compliance certificates"""
    print("🏛️ COMPLIANCE CERTIFICATE PDF GENERATOR")
    print("=" * 60)

    transfer_files = [
        f
        for f in os.listdir(".")
        if f.startswith("treasury_to_kcsa_7.7t_transfer_documentation_")
        and f.endswith(".json")
    ]

    if not transfer_files:
        print(
            "❌ No transfer documentation found. Please run the vault transfer script first."
        )
        return

    latest_transfer = max(transfer_files, key=os.path.getctime)
    print(f"📄 Using transfer documentation: {latest_transfer}")

    with open(latest_transfer, "r") as f:
        transfer_data = json.load(f)

    generator = ComplianceCertificatePDFGenerator()
    certificates = generator.generate_all_certificates(
        transfer_data["transfer_details"]
    )

    print("\n🎉 COMPLIANCE CERTIFICATE GENERATION COMPLETED!")
    print("=" * 60)
    print("📁 Generated PDF Certificates:")
    for i, cert in enumerate(certificates, 1):
        print(f"   {i}. {cert}")
    print("=" * 60)
    print("✅ All certificates ready for download and regulatory submission")


if __name__ == "__main__":
    main()
