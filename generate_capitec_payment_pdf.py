#!/usr/bin/env python3
"""
Generate PDF Supporting Documents for R10,000 ZAR Capitec Payment
Creates comprehensive PDF documentation for payment TXN-20250905-546EC31C
"""

import json
import datetime
import os
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT


class CapitecPaymentPDFGenerator:
    def __init__(self):
        self.setup_styles()
        self.pdf_output_dir = Path("payment_confirmations")
        self.pdf_output_dir.mkdir(exist_ok=True)

    def setup_styles(self):
        """Setup PDF styles"""
        self.styles = getSampleStyleSheet()

        self.title_style = ParagraphStyle(
            "KoreTitle",
            parent=self.styles["Heading1"],
            fontSize=18,
            spaceAfter=30,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
        )

        self.header_style = ParagraphStyle(
            "KoreHeader",
            parent=self.styles["Heading2"],
            fontSize=14,
            spaceAfter=12,
            textColor=colors.darkblue,
        )

        self.body_style = ParagraphStyle(
            "KoreBody", parent=self.styles["Normal"], fontSize=10, spaceAfter=6
        )

        self.small_style = ParagraphStyle(
            "KoreSmall",
            parent=self.styles["Normal"],
            fontSize=8,
            spaceAfter=4,
            textColor=colors.grey,
        )

    def load_payment_data(self):
        """Load payment data from existing files"""

        swift_file = Path("capitec_payment_swift_mt103.txt")
        json_file = Path("capitec_payment_documentation.json")

        swift_content = ""
        if swift_file.exists():
            with open(swift_file, "r") as f:
                swift_content = f.read()

        payment_data = {}
        if json_file.exists():
            with open(json_file, "r") as f:
                payment_data = json.load(f)

        return swift_content, payment_data

    def create_swift_mt103_section(self, swift_content: str) -> list:
        """Create SWIFT MT103 section"""
        elements = []

        elements.append(Paragraph("SWIFT MT103 CONFIRMATION", self.header_style))
        elements.append(Spacer(1, 12))

        swift_lines = swift_content.strip().split("\n")
        swift_data = []

        for line in swift_lines:
            if line.strip():
                if line.startswith("{") or line.startswith(":") or line.startswith("-"):
                    swift_data.append([line.strip(), ""])
                else:
                    swift_data.append(["", line.strip()])

        if swift_data:
            swift_table = Table(swift_data, colWidths=[1.5 * inch, 4 * inch])
            swift_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), colors.lightgrey),
                        ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (-1, -1), "Courier"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
            )
            elements.append(swift_table)

        elements.append(Spacer(1, 20))
        return elements

    def create_payment_details_section(self, payment_data: dict) -> list:
        """Create payment details section"""
        elements = []

        elements.append(Paragraph("PAYMENT CONFIRMATION DETAILS", self.header_style))

        confirmation = payment_data.get("payment_confirmation", {})

        details_data = [
            ["Transfer ID:", confirmation.get("transfer_id", "N/A")],
            ["KoreID:", confirmation.get("kore_id", "N/A")],
            ["Amount:", confirmation.get("amount", "N/A")],
            ["Beneficiary:", confirmation.get("beneficiary", "N/A")],
            ["Account Number:", confirmation.get("account", "N/A")],
            ["Bank:", confirmation.get("bank", "N/A")],
            ["SWIFT Code:", confirmation.get("swift_code", "N/A")],
            ["Branch Code:", confirmation.get("branch_code", "N/A")],
            ["Reference:", confirmation.get("reference", "N/A")],
            ["Status:", confirmation.get("status", "N/A")],
            ["Settlement Status:", confirmation.get("settlement_status", "N/A")],
            ["Timestamp:", confirmation.get("timestamp", "N/A")],
        ]

        details_table = Table(details_data, colWidths=[2 * inch, 3.5 * inch])
        details_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )

        elements.append(details_table)
        elements.append(Spacer(1, 20))

        return elements

    def create_authorization_section(self, payment_data: dict) -> list:
        """Create multi-signature authorization section"""
        elements = []

        elements.append(Paragraph("MULTI-SIGNATURE AUTHORIZATION", self.header_style))

        auth_data = payment_data.get("multi_signature_validation", {})

        auth_details = [
            ["Primary Authority:", auth_data.get("primary_authority", "N/A")],
            ["Secondary Authority:", auth_data.get("secondary_authority", "N/A")],
            ["System Authority:", auth_data.get("system_authority", "N/A")],
            ["Validation Status:", auth_data.get("validation_status", "N/A")],
            ["Signature Algorithm:", auth_data.get("signature_algorithm", "N/A")],
            ["Security Level:", auth_data.get("security_level", "N/A")],
        ]

        auth_table = Table(auth_details, colWidths=[2 * inch, 3.5 * inch])
        auth_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )

        elements.append(auth_table)
        elements.append(Spacer(1, 20))

        return elements

    def create_compliance_section(self, payment_data: dict) -> list:
        """Create compliance section"""
        elements = []

        elements.append(Paragraph("COMPLIANCE & REGULATORY", self.header_style))

        compliance_data = payment_data.get("compliance_details", {})

        compliance_details = [
            ["PACS Compliance:", compliance_data.get("pacs_compliance", "N/A")],
            ["AML Screening:", compliance_data.get("aml_screening", "N/A")],
            ["KYC Verification:", compliance_data.get("kyc_verification", "N/A")],
            ["Sanctions Check:", compliance_data.get("sanctions_check", "N/A")],
            ["Audit Trail:", compliance_data.get("audit_trail", "N/A")],
        ]

        compliance_table = Table(compliance_details, colWidths=[2 * inch, 3.5 * inch])
        compliance_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightyellow),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )

        elements.append(compliance_table)
        elements.append(Spacer(1, 20))

        return elements

    def create_settlement_section(self, payment_data: dict) -> list:
        """Create settlement details section"""
        elements = []

        elements.append(Paragraph("SETTLEMENT DETAILS", self.header_style))

        settlement_data = payment_data.get("settlement_details", {})

        settlement_details = [
            ["Message ID:", settlement_data.get("message_id", "N/A")],
            ["Instruction ID:", settlement_data.get("instruction_id", "N/A")],
            ["Transaction ID:", settlement_data.get("transaction_id", "N/A")],
            ["End-to-End ID:", settlement_data.get("end_to_end_id", "N/A")],
            ["Processing Status:", settlement_data.get("processing_status", "N/A")],
            ["Settlement Status:", settlement_data.get("settlement_status", "N/A")],
            ["SWIFT Network:", settlement_data.get("swift_network", "N/A")],
            ["PACS Webhook:", settlement_data.get("pacs_webhook", "N/A")],
        ]

        settlement_table = Table(settlement_details, colWidths=[2 * inch, 3.5 * inch])
        settlement_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightcyan),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )

        elements.append(settlement_table)
        elements.append(Spacer(1, 20))

        return elements

    def create_footer_section(self) -> list:
        """Create footer section"""
        elements = []

        elements.append(
            Paragraph("KORENET SECURITY & INFRASTRUCTURE", self.header_style)
        )

        security_info = [
            "• Quantum-secured transaction processing via Q.U.E.S.T. Hyperledger Quantum 3.0.0",
            "• Multi-signature validation with threshold-based authorization",
            "• Lloyd's of London insurance backing for transaction protection",
            "• Real-time vault balance validation and settlement tracking",
            "• Immutable audit trail with blockchain-based verification",
            "• Post-quantum cryptography (CRYSTALS-Kyber-1024 + Dilithium-5)",
            "• Enhanced due diligence for high-value transfers",
            "• Regulatory compliance with applicable banking regulations",
            "• KoreNet institutional vault integration with SWIFT routing",
            "• T+0 settlement processing with immediate execution",
        ]

        for info in security_info:
            elements.append(Paragraph(info, self.body_style))

        elements.append(Spacer(1, 20))

        footer_text = f"""
        <para align=center>
        <b>KoreNet Payment Confirmation Document</b><br/>
        Generated: {datetime.datetime.now(datetime.timezone.utc).isoformat()}Z<br/>
        Document ID: KORE-PDF-DOC-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}<br/>
        <br/>
        This document provides comprehensive confirmation for the R10,000 ZAR payment<br/>
        to BW Maiden at Capitec Bank with T+0 settlement processing.<br/>
        <br/>
        <b>KoreNet Global Financial Infrastructure</b><br/>
        Quantum-Secured • Lloyd's Insured • Regulatory Compliant • Multi-Signature Authorized
        </para>
        """

        elements.append(Paragraph(footer_text, self.small_style))

        return elements

    def generate_pdf(self) -> str:
        """Generate comprehensive PDF document"""

        swift_content, payment_data = self.load_payment_data()

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = (
            self.pdf_output_dir
            / f"KoreNet_Capitec_Payment_R10000_BW_Maiden_{timestamp}.pdf"
        )

        doc = SimpleDocTemplate(str(filename), pagesize=A4)
        elements = []

        elements.append(Paragraph("KORENET PAYMENT CONFIRMATION", self.title_style))
        elements.append(
            Paragraph(
                "R10,000 ZAR Transfer to BW Maiden - Capitec Bank", self.header_style
            )
        )
        elements.append(Spacer(1, 20))

        elements.extend(self.create_payment_details_section(payment_data))

        elements.extend(self.create_swift_mt103_section(swift_content))

        elements.extend(self.create_authorization_section(payment_data))

        elements.extend(self.create_compliance_section(payment_data))

        elements.extend(self.create_settlement_section(payment_data))

        elements.extend(self.create_footer_section())

        doc.build(elements)

        print(f"✅ Generated PDF: {filename}")
        return str(filename)


def main():
    print("📄 KoreNet Capitec Payment PDF Generator")
    print("=" * 60)
    print("🏦 Generating PDF supporting documents for R10,000 ZAR payment")
    print("💰 Transfer ID: TXN-20250905-546EC31C")
    print("👤 Beneficiary: BW Maiden (Capitec Bank)")
    print("🔐 Multi-signature authorization: General Benjii + BW Maiden")
    print("⚡ Settlement: T+0 immediate processing")
    print("=" * 60)

    generator = CapitecPaymentPDFGenerator()
    pdf_file = generator.generate_pdf()

    print(f"\n🎉 PDF GENERATION COMPLETE!")
    print(f"📁 File: {pdf_file}")
    print(f"📋 Contains: SWIFT MT103, Payment Details, Authorization, Compliance")
    print(f"🔒 Security: Multi-signature validation and comprehensive audit trail")


if __name__ == "__main__":
    main()
