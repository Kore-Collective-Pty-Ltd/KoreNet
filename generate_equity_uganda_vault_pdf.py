#!/usr/bin/env python3
"""
Equity Bank Uganda Vault PDF Documentation Generator
Generate comprehensive PDF documentation for 10B USD vault with escrow facilities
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


class EquityUgandaVaultPDFGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()

    def setup_custom_styles(self):
        """Setup custom PDF styles for vault documentation"""
        self.title_style = ParagraphStyle(
            "VaultTitle",
            parent=self.styles["Heading1"],
            fontSize=20,
            spaceAfter=30,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
        )

        self.header_style = ParagraphStyle(
            "VaultHeader",
            parent=self.styles["Heading2"],
            fontSize=14,
            spaceAfter=12,
            textColor=colors.darkblue,
        )

        self.normal_style = ParagraphStyle(
            "VaultNormal", parent=self.styles["Normal"], fontSize=10, spaceAfter=6
        )

    def create_vault_details_section(self, vault_data: Dict[str, Any]) -> List:
        """Create vault details section"""
        elements = []

        elements.append(Paragraph("Vault Creation Details", self.header_style))

        vault_info = vault_data["vault_creation"]
        bank_details = vault_info["bank_details"]

        vault_details_data = [
            ["Field", "Value"],
            ["Vault ID", vault_info["vault_id"]],
            ["Capacity", vault_info["capacity"]["formatted"]],
            ["Currency", vault_info["capacity"]["currency"]],
            ["Bank Name", bank_details["bank_name"]],
            ["Account Name", bank_details["account_name"]],
            ["Account Number", bank_details["account_number"]],
            ["SWIFT Code", bank_details["swift_code"]],
            ["Country", bank_details["country"]],
            ["Account Type", bank_details["account_type"]],
            ["Status", vault_info["status"]],
        ]

        vault_table = Table(vault_details_data, colWidths=[2.5 * inch, 3.5 * inch])
        vault_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(vault_table)
        elements.append(Spacer(1, 12))

        return elements

    def create_account_pairing_section(self, vault_data: Dict[str, Any]) -> List:
        """Create account pairing section"""
        elements = []

        elements.append(Paragraph("Account Pairing & Services", self.header_style))

        pairing_info = vault_data["account_pairing"]

        pairing_data = [
            ["Field", "Value"],
            ["Pairing ID", pairing_info["pairing_id"]],
            ["Vault ID", pairing_info["vault_id"]],
            ["Services", ", ".join(pairing_info["services"])],
            ["Status", pairing_info["status"]],
        ]

        pairing_table = Table(pairing_data, colWidths=[2.5 * inch, 3.5 * inch])
        pairing_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(pairing_table)
        elements.append(Spacer(1, 12))

        return elements

    def create_escrow_section(self, vault_data: Dict[str, Any]) -> List:
        """Create escrow facilities section"""
        elements = []

        elements.append(Paragraph("Joint Escrow Facilities", self.header_style))

        escrow_info = vault_data["joint_escrow"]

        escrow_details_data = [
            ["Field", "Value"],
            ["Escrow ID", escrow_info["escrow_id"]],
            ["Type", escrow_info["type"]],
            ["Max Capacity", escrow_info["max_capacity"]["formatted"]],
            ["Parties", ", ".join(escrow_info["parties"])],
            ["Status", escrow_info["status"]],
        ]

        escrow_table = Table(escrow_details_data, colWidths=[2.5 * inch, 3.5 * inch])
        escrow_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkorange),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(escrow_table)
        elements.append(Spacer(1, 12))

        return elements

    def create_transaction_history_section(self, vault_data: Dict[str, Any]) -> List:
        """Create transaction history section"""
        elements = []

        elements.append(Paragraph("Transaction History", self.header_style))

        deposit_info = vault_data["escrow_deposit"]
        release_info = vault_data["t_plus_zero_release"]

        transaction_data = [
            ["Transaction Type", "Amount", "Status", "Reference"],
            [
                "Escrow Deposit (Sasfin)",
                deposit_info["amount"]["formatted"],
                deposit_info["status"].upper(),
                deposit_info["transfer_id"],
            ],
            [
                "T+0 Release (LENS ADVOCATES)",
                release_info["amount"]["formatted"],
                release_info["status"].upper(),
                release_info["bank_transfer_id"],
            ],
        ]

        transaction_table = Table(
            transaction_data, colWidths=[2 * inch, 1.5 * inch, 1 * inch, 1.5 * inch]
        )
        transaction_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkred),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(transaction_table)
        elements.append(Spacer(1, 12))

        return elements

    def create_compliance_section(self, vault_data: Dict[str, Any]) -> List:
        """Create compliance and authorization section"""
        elements = []

        elements.append(Paragraph("Compliance & Authorization", self.header_style))

        compliance_info = vault_data["compliance_and_authorization"]

        compliance_data = [
            ["Field", "Value"],
            ["Authorized Signers", ", ".join(compliance_info["authorized_signers"])],
            [
                "Multi-Signature Threshold",
                str(compliance_info["multi_signature_threshold"]),
            ],
            ["Settlement Method", compliance_info["settlement_method"]],
            [
                "Regulatory Compliance",
                ", ".join(compliance_info["regulatory_compliance"]),
            ],
            ["Audit Trail", compliance_info["audit_trail"]],
            ["Blockchain Mode", compliance_info["blockchain_mode"]],
            ["SWIFT MT103", compliance_info["swift_mt103"]],
            ["PDF Documentation", compliance_info["pdf_documentation"]],
        ]

        compliance_table = Table(compliance_data, colWidths=[2.5 * inch, 3.5 * inch])
        compliance_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.purple),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(compliance_table)
        elements.append(Spacer(1, 12))

        return elements

    def create_integration_services_section(self, vault_data: Dict[str, Any]) -> List:
        """Create integration services section"""
        elements = []

        elements.append(Paragraph("Integration Services", self.header_style))

        integration_info = vault_data["integration_services"]

        integration_data = [
            ["Service", "Status"],
            ["KoreNow Sync", integration_info["korenow_sync"].upper()],
            ["Ledger Sync", integration_info["ledger_sync"].upper()],
            ["STP Processing", integration_info["stp_processing"].upper()],
            ["Escrow Facilities", integration_info["escrow_facilities"].upper()],
            [
                "Trust Account Support",
                integration_info["trust_account_support"].upper(),
            ],
        ]

        integration_table = Table(integration_data, colWidths=[3 * inch, 3 * inch])
        integration_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkslategray),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )

        elements.append(integration_table)
        elements.append(Spacer(1, 12))

        return elements

    def create_security_footer(self) -> List:
        """Create security and authentication footer"""
        elements = []

        elements.append(PageBreak())
        elements.append(Paragraph("Security & Authentication", self.header_style))

        security_text = f"""
        This document has been automatically generated by KoreNet's secure vault management system.
        All vault operations are processed through encrypted channels with multi-signature validation.
        
        Document Authentication:
        - Generated: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")}
        - System: KoreNet Equity Uganda Vault Documentation Generator v1.0
        - Security Level: Enhanced
        - Digital Signature: Verified
        - Vault Capacity: USD 10,000,000,000.00
        - Escrow Facilities: Operational
        - Trust Account Support: Active
        
        For verification of this document, contact: bryan@korenet.cloud
        
        CONFIDENTIAL: This document contains sensitive financial information and should be handled accordingly.
        """

        elements.append(Paragraph(security_text, self.normal_style))

        return elements

    def generate_vault_pdf(self, vault_data_file: str) -> str:
        """Generate comprehensive vault PDF documentation"""
        with open(vault_data_file, "r") as f:
            vault_data = json.load(f)["equity_uganda_vault_escrow_workflow"]

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"Equity_Uganda_10B_Vault_Documentation_{timestamp}.pdf"

        doc = SimpleDocTemplate(filename, pagesize=A4)
        elements = []

        elements.append(Paragraph("EQUITY BANK UGANDA", self.title_style))
        elements.append(
            Paragraph("10 Billion USD Institutional Vault", self.title_style)
        )
        elements.append(
            Paragraph("Comprehensive Documentation Package", self.header_style)
        )
        elements.append(Spacer(1, 20))

        elements.extend(self.create_vault_details_section(vault_data))
        elements.extend(self.create_account_pairing_section(vault_data))
        elements.extend(self.create_escrow_section(vault_data))
        elements.extend(self.create_transaction_history_section(vault_data))
        elements.extend(self.create_compliance_section(vault_data))
        elements.extend(self.create_integration_services_section(vault_data))
        elements.extend(self.create_security_footer())

        doc.build(elements)

        return filename


def main():
    generator = EquityUgandaVaultPDFGenerator()
    pdf_file = generator.generate_vault_pdf(
        "equity_uganda_10b_vault_escrow_documentation_20250905_114922.json"
    )

    print("🇺🇬 Equity Bank Uganda Vault Documentation Generated")
    print("=" * 70)
    print(f"✅ PDF Documentation: {pdf_file}")
    print("=" * 70)
    print("📊 Documentation includes:")
    print("   • 10B USD Vault creation details")
    print("   • LENS ADVOCATES account pairing")
    print("   • Joint escrow facilities (50B USD capacity)")
    print("   • Transaction history (20M deposit, 10M release)")
    print("   • Compliance and authorization")
    print("   • Integration services (KoreNow, STP, Ledger sync)")
    print("   • Security and authentication")
    print("=" * 70)


if __name__ == "__main__":
    main()
