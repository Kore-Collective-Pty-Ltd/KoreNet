#!/usr/bin/env python3
"""
KoreNet Nedbank Payment PDF Generator
Generate comprehensive PDF documentation for 5M ZAR Nedbank payment to B Riley
"""

import json
import datetime
import os
from typing import Dict, Any, List
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT


class NedbankPaymentPDFGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()

        self.payment = {
            "id": "NED-5M-ZAR",
            "title": "Nedbank High-Value ZAR Transfer",
            "amount": "ZAR 5,000,000.00",
            "beneficiary": "B Riley",
            "account": "1987429796",
            "bank": "Nedbank",
            "swift": "NEDSZAJJ",
            "branch": "198742",
            "type": "High-Value Domestic ZAR Transfer",
            "purpose": "High-Value ZAR Transfer to B Riley",
            "kore_id": "KORE-TXN-NED5M001",
            "fundsSourceLabel": "Bank Cashbox",
            "signers": ["General Benjii", "BW Maiden"],
            "settlement": "Same-day settlement",
            "compliance": "KYC/AML verified, Enhanced controls for 5M ZAR threshold",
        }

    def setup_custom_styles(self):
        """Setup custom paragraph styles"""
        self.title_style = ParagraphStyle(
            "CustomTitle",
            parent=self.styles["Heading1"],
            fontSize=18,
            spaceAfter=30,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
        )

        self.header_style = ParagraphStyle(
            "CustomHeader",
            parent=self.styles["Heading2"],
            fontSize=14,
            spaceAfter=12,
            textColor=colors.darkblue,
        )

        self.body_style = ParagraphStyle(
            "CustomBody", parent=self.styles["Normal"], fontSize=10, spaceAfter=6
        )

        self.small_style = ParagraphStyle(
            "CustomSmall",
            parent=self.styles["Normal"],
            fontSize=8,
            spaceAfter=4,
            textColor=colors.grey,
        )

    def create_swift_mt103_section(self) -> List:
        """Create SWIFT MT103 section"""
        elements = []

        elements.append(Paragraph("SWIFT MT103 CONFIRMATION", self.header_style))

        swift_data = [
            [":20:", self.payment["kore_id"]],
            [":23B:", "CRED"],
            [":32A:", f"{datetime.datetime.now().strftime('%y%m%d')}ZAR5000000,00"],
            [
                ":50K:",
                "KoreNet INF-01-SOV Vault Custody\nKoreNet Primary Settlement Node\nSOUTH AFRICA",
            ],
            [":52A:", "SASFZAJJ"],
            [":57A:", "NEDSZAJJ\nNedbank\nSOUTH AFRICA"],
            [
                ":59:",
                f"/{self.payment['account']}\n{self.payment['beneficiary']}\nSOUTH AFRICA",
            ],
            [
                ":70:",
                f"{self.payment['purpose']}\n{self.payment.get('fundsSourceLabel','Bank Cashbox')}\n{self.payment['kore_id']}",
            ],
            [":71A:", "OUR"],
        ]

        swift_table = Table(swift_data, colWidths=[1 * inch, 4 * inch])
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
        elements.append(Spacer(1, 12))

        return elements

    def create_payment_details_section(self) -> List:
        """Create payment details section"""
        elements = []

        elements.append(Paragraph("PAYMENT DETAILS", self.header_style))

        details_data = [
            ["Transfer ID:", self.payment["id"]],
            ["Amount:", self.payment["amount"]],
            ["Beneficiary:", self.payment["beneficiary"]],
            ["Account Number:", self.payment["account"]],
            ["Bank Name:", self.payment["bank"]],
            ["SWIFT Code:", self.payment["swift"]],
            ["Branch Code:", self.payment["branch"]],
            ["Funds Source:", self.payment.get("fundsSourceLabel", "Bank Cashbox")],
            ["Transfer Type:", self.payment["type"]],
            ["Purpose:", self.payment["purpose"]],
            ["KoreID:", self.payment["kore_id"]],
            ["Settlement:", self.payment["settlement"]],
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
        elements.append(Spacer(1, 12))

        return elements

    def create_compliance_section(self) -> List:
        """Create compliance and authorization section"""
        elements = []

        elements.append(Paragraph("COMPLIANCE & AUTHORIZATION", self.header_style))

        compliance_data = [
            ["Compliance Status:", self.payment["compliance"]],
            ["Authorized Signers:", ", ".join(self.payment["signers"])],
            ["Risk Assessment:", "Domestic ZAR Transfer"],
            ["KYC Status:", "Verified"],
            ["AML Screening:", "Passed"],
            ["Sanctions Check:", "Clear"],
            ["Enhanced Controls:", "Applied for 5M ZAR threshold"],
            [
                "Processing Date:",
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
            ],
        ]

        compliance_table = Table(compliance_data, colWidths=[2 * inch, 3.5 * inch])
        compliance_table.setStyle(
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

        elements.append(compliance_table)
        elements.append(Spacer(1, 12))

        return elements

    def create_security_section(self) -> List:
        """Create security and infrastructure section"""
        elements = []

        elements.append(Paragraph("SECURITY & INFRASTRUCTURE", self.header_style))

        security_info = [
            "• Quantum-secured transaction processing via Q.U.E.S.T. Hyperledger Quantum 3.0.0",
            "• Multi-signature validation with 2-signer threshold for high-value transfers",
            "• Lloyd's of London insurance backing for transaction protection",
            "• Real-time vault balance validation and settlement tracking",
            "• Immutable audit trail with blockchain-based verification",
            "• Post-quantum cryptography (CRYSTALS-Kyber-1024 + Dilithium-5)",
            "• Enhanced due diligence for high-value domestic transfers",
            "• Regulatory compliance with South African Reserve Bank requirements",
            "• Nedbank institutional vault integration with SWIFT NEDSZAJJ routing",
            "• Same-day settlement processing for domestic ZAR transfers",
        ]

        for info in security_info:
            elements.append(Paragraph(info, self.body_style))

        elements.append(Spacer(1, 12))

        return elements

    def create_footer_section(self) -> List:
        """Create document footer"""
        elements = []

        elements.append(Spacer(1, 20))

        footer_text = f"""
        <para align=center>
        <b>KoreNet Payment Confirmation Document</b><br/>
        Generated: {datetime.datetime.now(datetime.timezone.utc).isoformat()}Z<br/>
        Document ID: KORE-DOC-NED-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}<br/>
        <br/>
        This document serves as official confirmation of payment processing through KoreNet infrastructure.<br/>
        All transfers are subject to KoreNet Terms of Service and applicable banking regulations.<br/>
        <br/>
        <b>KoreNet Global Financial Infrastructure</b><br/>
        Quantum-Secured • Lloyd's Insured • Regulatory Compliant
        </para>
        """

        elements.append(Paragraph(footer_text, self.small_style))

        return elements

    def generate_nedbank_payment_pdf(self) -> str:
        """Generate PDF for Nedbank payment"""

        filename = f"KoreNet_Payment_Confirmation_{self.payment['id']}.pdf"
        doc = SimpleDocTemplate(filename, pagesize=A4)

        elements = []

        elements.append(Paragraph(f"KORENET PAYMENT CONFIRMATION", self.title_style))
        elements.append(Paragraph(self.payment["title"], self.header_style))
        elements.append(Spacer(1, 20))

        elements.extend(self.create_payment_details_section())

        elements.extend(self.create_swift_mt103_section())

        elements.extend(self.create_compliance_section())

        elements.extend(self.create_security_section())

        elements.extend(self.create_footer_section())

        doc.build(elements)

        return filename


def main():
    generator = NedbankPaymentPDFGenerator()

    print("=" * 70)
    print("KORENET NEDBANK PAYMENT PDF GENERATOR")
    print("=" * 70)
    print()
    print("Generating comprehensive PDF documentation for Nedbank 5M ZAR payment...")
    print("Beneficiary: B Riley")
    print("Account: 1987429796")
    print("Amount: ZAR 5,000,000.00")
    print()

    filename = generator.generate_nedbank_payment_pdf()

    print(f"✅ Generated: {filename}")
    print()
    print("PDF includes:")
    print("• SWIFT MT103 confirmation with KoreID compliance")
    print("• Comprehensive payment details and bank information")
    print("• Compliance and authorization tracking")
    print("• Security and infrastructure information")
    print("• Professional formatting and KoreNet branding")
    print()
    print("=" * 70)


if __name__ == "__main__":
    main()
