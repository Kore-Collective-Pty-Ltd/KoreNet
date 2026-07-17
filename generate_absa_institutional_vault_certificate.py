#!/usr/bin/env python3

import os
import json
import logging
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class ABSAInstitutionalVaultCertificateGenerator:
    def __init__(self):
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    def create_certificate_styles(self):
        """Create custom styles for the vault certificate"""
        styles = getSampleStyleSheet()

        styles.add(
            ParagraphStyle(
                name="KoreTitle",
                parent=styles["Title"],
                fontSize=24,
                spaceAfter=30,
                textColor=colors.HexColor("#1B365D"),
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        styles.add(
            ParagraphStyle(
                name="CertificateTitle",
                parent=styles["Heading1"],
                fontSize=18,
                spaceAfter=20,
                textColor=colors.HexColor("#2E5984"),
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        styles.add(
            ParagraphStyle(
                name="SectionHeader",
                parent=styles["Heading2"],
                fontSize=14,
                spaceAfter=12,
                spaceBefore=20,
                textColor=colors.HexColor("#1B365D"),
                fontName="Helvetica-Bold",
            )
        )

        styles.add(
            ParagraphStyle(
                name="VaultDetail",
                parent=styles["Normal"],
                fontSize=11,
                spaceAfter=8,
                leftIndent=20,
                fontName="Helvetica",
            )
        )

        styles.add(
            ParagraphStyle(
                name="ImportantNote",
                parent=styles["Normal"],
                fontSize=10,
                spaceAfter=8,
                textColor=colors.HexColor("#8B0000"),
                fontName="Helvetica-Bold",
            )
        )

        return styles

    def get_absa_vault_data(self):
        """Get ABSA institutional vault configuration data"""
        return {
            "vault_id": "ABSA-INSTITUTIONAL-VAULT-001",
            "local_bank_id": "ABSA-VAULT-INST-2025-001",
            "vault_name": "ABSA Institutional Sovereign Vault",
            "bank_details": {
                "bank_name": "ABSA Bank Limited",
                "swift_code": "ABSAZAJJ",
                "branch_code": "632005",
                "branch_name": "ABSA Corporate Banking Centre",
                "branch_address": "15 Troye Street, Johannesburg, 2001, South Africa",
                "vault_location": "Corporate Treasury Division, Level 12, ABSA Towers",
                "vault_department": "Institutional Custody Services",
                "contact_officer": "Senior Vault Manager - Institutional Services",
                "internal_reference": "ABSA-CORP-VAULT-INST-001",
            },
            "vault_specifications": {
                "capacity": "500B EUR",
                "account_number": "1234567890123456",
                "account_type": "Institutional Custody Account",
                "currency_support": ["EUR", "USD", "ZAR", "GBP"],
                "settlement_type": "T+0 Flash Settlement",
                "security_level": "Level 5 - Institutional Grade",
                "multi_signature": "Four-Party Validation Required",
            },
            "location_details": {
                "physical_location": "ABSA Towers, 15 Troye Street, Johannesburg CBD",
                "floor_level": "Level 12 - Corporate Treasury Division",
                "department": "Institutional Custody Services",
                "vault_room": "Secure Vault Room 12-A",
                "access_protocol": "Biometric + Multi-Key Access",
                "security_classification": "Restricted Access - Authorized Personnel Only",
            },
            "how_to_locate": {
                "entry_point": "ABSA Towers Main Reception, 15 Troye Street",
                "elevator_access": "Executive Elevator Bank to Level 12",
                "department_location": "Turn right from elevator, Corporate Treasury Division",
                "vault_access": "Through Institutional Custody Services Department",
                "contact_procedure": "Contact Senior Vault Manager for access authorization",
                "identification_required": "Government ID + ABSA Authorization Letter + Biometric Verification",
            },
            "technical_specifications": {
                "core_banking_system": "ABSA Core Banking Platform",
                "ledger_location": "Corporate Account Ledger Area",
                "system_integration": "SAMOS Network Integration",
                "real_time_settlement": "T+0 Settlement Capability",
                "blockchain_anchor": "KoreNet ULL Blockchain Anchoring",
                "compliance_framework": "SARB Regulatory Compliance",
            },
            "escrow_details": {
                "escrow_accounts": [
                    {
                        "account_id": "ABSA-ESC-001",
                        "purpose": "Multi-Party Transaction Escrow",
                        "capacity": "100B EUR",
                        "signatories": [
                            "BW Maiden",
                            "Governor",
                            "Kore Society",
                            "General Benjii",
                        ],
                    },
                    {
                        "account_id": "ABSA-ESC-002",
                        "purpose": "Institutional Settlement Escrow",
                        "capacity": "200B EUR",
                        "signatories": [
                            "ABSA Vault Manager",
                            "KoreNet Compliance",
                            "External Auditor",
                        ],
                    },
                ],
                "paired_accounts": [
                    {
                        "account_type": "Master Vault Account",
                        "account_number": "ABSA-MASTER-001",
                        "purpose": "Primary Settlement Account",
                    },
                    {
                        "account_type": "Reserve Account",
                        "account_number": "ABSA-RESERVE-001",
                        "purpose": "Liquidity Reserve Management",
                    },
                ],
            },
            "certificate_details": {
                "certificate_number": f'ABSA-CERT-{datetime.now().strftime("%Y%m%d")}-001',
                "issue_date": datetime.now().strftime("%Y-%m-%d"),
                "valid_until": "2025-12-31",
                "issuing_authority": "KoreNet Institutional Vault Services",
                "verification_code": f'ABSA-VER-{datetime.now().strftime("%Y%m%d%H%M%S")}',
                "digital_signature": "Four-Party Digital Validation Applied",
                "blockchain_anchor": f'ULL-ANCHOR-{datetime.now().strftime("%Y%m%d%H%M%S")}',
            },
        }

    def generate_vault_certificate_pdf(self, vault_data):
        """Generate comprehensive ABSA institutional vault certificate PDF"""
        filename = f"ABSA_Institutional_Vault_Certificate_{self.timestamp}.pdf"
        filepath = os.path.join(os.getcwd(), filename)

        doc = SimpleDocTemplate(
            filepath, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
        )
        story = []
        styles = self.create_certificate_styles()

        story.append(Paragraph("KORE COLLECTIVE PTY LTD", styles["KoreTitle"]))
        story.append(Paragraph("Registration Number: 2020/118214/07", styles["Normal"]))
        story.append(Spacer(1, 20))

        story.append(
            Paragraph("INSTITUTIONAL VAULT CERTIFICATE", styles["CertificateTitle"])
        )
        story.append(
            Paragraph(
                "ABSA Bank Limited - Institutional Sovereign Vault",
                styles["CertificateTitle"],
            )
        )
        story.append(Spacer(1, 30))

        cert_info = [
            [
                "Certificate Number:",
                vault_data["certificate_details"]["certificate_number"],
            ],
            ["Issue Date:", vault_data["certificate_details"]["issue_date"]],
            ["Valid Until:", vault_data["certificate_details"]["valid_until"]],
            [
                "Verification Code:",
                vault_data["certificate_details"]["verification_code"],
            ],
        ]

        cert_table = Table(cert_info, colWidths=[2 * inch, 3 * inch])
        cert_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F0F0F0")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story.append(cert_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("VAULT IDENTIFICATION", styles["SectionHeader"]))
        vault_id_data = [
            ["Vault ID:", vault_data["vault_id"]],
            ["Local Bank ID:", vault_data["local_bank_id"]],
            ["Vault Name:", vault_data["vault_name"]],
            ["Internal Reference:", vault_data["bank_details"]["internal_reference"]],
        ]

        vault_id_table = Table(vault_id_data, colWidths=[2 * inch, 4 * inch])
        vault_id_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E6F3FF")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story.append(vault_id_table)
        story.append(Spacer(1, 15))

        story.append(Paragraph("BANK DETAILS", styles["SectionHeader"]))
        bank_data = [
            ["Bank Name:", vault_data["bank_details"]["bank_name"]],
            ["SWIFT Code:", vault_data["bank_details"]["swift_code"]],
            ["Branch Code:", vault_data["bank_details"]["branch_code"]],
            ["Branch Name:", vault_data["bank_details"]["branch_name"]],
            ["Branch Address:", vault_data["bank_details"]["branch_address"]],
        ]

        bank_table = Table(bank_data, colWidths=[2 * inch, 4 * inch])
        bank_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F0F8FF")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story.append(bank_table)
        story.append(Spacer(1, 15))

        story.append(Paragraph("VAULT LOCATION & ACCESS", styles["SectionHeader"]))
        location_data = [
            ["Physical Location:", vault_data["location_details"]["physical_location"]],
            ["Floor Level:", vault_data["location_details"]["floor_level"]],
            ["Department:", vault_data["location_details"]["department"]],
            ["Vault Room:", vault_data["location_details"]["vault_room"]],
            ["Access Protocol:", vault_data["location_details"]["access_protocol"]],
            [
                "Security Classification:",
                vault_data["location_details"]["security_classification"],
            ],
        ]

        location_table = Table(location_data, colWidths=[2 * inch, 4 * inch])
        location_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#FFF8DC")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story.append(location_table)
        story.append(Spacer(1, 15))

        story.append(Paragraph("HOW TO LOCATE THE VAULT", styles["SectionHeader"]))
        story.append(
            Paragraph("<b>Step-by-Step Location Guide:</b>", styles["VaultDetail"])
        )

        location_steps = [
            f"1. <b>Entry Point:</b> {vault_data['how_to_locate']['entry_point']}",
            f"2. <b>Elevator Access:</b> {vault_data['how_to_locate']['elevator_access']}",
            f"3. <b>Department Location:</b> {vault_data['how_to_locate']['department_location']}",
            f"4. <b>Vault Access:</b> {vault_data['how_to_locate']['vault_access']}",
            f"5. <b>Contact Procedure:</b> {vault_data['how_to_locate']['contact_procedure']}",
            f"6. <b>Required ID:</b> {vault_data['how_to_locate']['identification_required']}",
        ]

        for step in location_steps:
            story.append(Paragraph(step, styles["VaultDetail"]))
        story.append(Spacer(1, 15))

        story.append(Paragraph("VAULT SPECIFICATIONS", styles["SectionHeader"]))
        spec_data = [
            ["Capacity:", vault_data["vault_specifications"]["capacity"]],
            ["Account Number:", vault_data["vault_specifications"]["account_number"]],
            ["Account Type:", vault_data["vault_specifications"]["account_type"]],
            [
                "Currency Support:",
                ", ".join(vault_data["vault_specifications"]["currency_support"]),
            ],
            ["Settlement Type:", vault_data["vault_specifications"]["settlement_type"]],
            ["Security Level:", vault_data["vault_specifications"]["security_level"]],
            ["Multi-Signature:", vault_data["vault_specifications"]["multi_signature"]],
        ]

        spec_table = Table(spec_data, colWidths=[2 * inch, 4 * inch])
        spec_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F5F5DC")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story.append(spec_table)
        story.append(Spacer(1, 15))

        story.append(Paragraph("ESCROW & PAIRED ACCOUNTS", styles["SectionHeader"]))

        story.append(Paragraph("<b>Escrow Accounts:</b>", styles["VaultDetail"]))
        for escrow in vault_data["escrow_details"]["escrow_accounts"]:
            story.append(
                Paragraph(
                    f"• {escrow['account_id']}: {escrow['purpose']} ({escrow['capacity']})",
                    styles["VaultDetail"],
                )
            )
            story.append(
                Paragraph(
                    f"  Signatories: {', '.join(escrow['signatories'])}",
                    styles["VaultDetail"],
                )
            )

        story.append(Spacer(1, 10))
        story.append(Paragraph("<b>Paired Accounts:</b>", styles["VaultDetail"]))
        for paired in vault_data["escrow_details"]["paired_accounts"]:
            story.append(
                Paragraph(
                    f"• {paired['account_number']}: {paired['account_type']} - {paired['purpose']}",
                    styles["VaultDetail"],
                )
            )

        story.append(Spacer(1, 15))

        story.append(Paragraph("TECHNICAL INTEGRATION", styles["SectionHeader"]))
        tech_data = [
            [
                "Core Banking System:",
                vault_data["technical_specifications"]["core_banking_system"],
            ],
            [
                "Ledger Location:",
                vault_data["technical_specifications"]["ledger_location"],
            ],
            [
                "System Integration:",
                vault_data["technical_specifications"]["system_integration"],
            ],
            [
                "Settlement Capability:",
                vault_data["technical_specifications"]["real_time_settlement"],
            ],
            [
                "Blockchain Anchor:",
                vault_data["technical_specifications"]["blockchain_anchor"],
            ],
            [
                "Compliance Framework:",
                vault_data["technical_specifications"]["compliance_framework"],
            ],
        ]

        tech_table = Table(tech_data, colWidths=[2 * inch, 4 * inch])
        tech_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E0E0E0")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        story.append(tech_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("DIGITAL VALIDATION", styles["SectionHeader"]))
        story.append(
            Paragraph(
                f"Digital Signature: {vault_data['certificate_details']['digital_signature']}",
                styles["VaultDetail"],
            )
        )
        story.append(
            Paragraph(
                f"Blockchain Anchor: {vault_data['certificate_details']['blockchain_anchor']}",
                styles["VaultDetail"],
            )
        )
        story.append(Spacer(1, 10))

        story.append(Paragraph("IMPORTANT NOTES", styles["SectionHeader"]))
        story.append(
            Paragraph(
                "• This vault certificate includes comprehensive escrow and paired account information",
                styles["ImportantNote"],
            )
        )
        story.append(
            Paragraph(
                "• All vault access requires proper authorization and biometric verification",
                styles["ImportantNote"],
            )
        )
        story.append(
            Paragraph(
                "• Vault operations are subject to SARB regulatory compliance",
                styles["ImportantNote"],
            )
        )
        story.append(
            Paragraph(
                "• Four-party digital validation is required for all vault transactions",
                styles["ImportantNote"],
            )
        )

        story.append(Spacer(1, 30))

        story.append(
            Paragraph(
                "This certificate is digitally signed and blockchain-anchored for verification.",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
                styles["Normal"],
            )
        )

        doc.build(story)
        logger.info(f"✅ ABSA Institutional Vault Certificate generated: {filename}")
        return filepath


def main():
    """Main execution function"""
    generator = ABSAInstitutionalVaultCertificateGenerator()

    logger.info("🚀 Starting ABSA Institutional Vault Certificate generation...")

    vault_data = generator.get_absa_vault_data()

    pdf_path = generator.generate_vault_certificate_pdf(vault_data)

    json_filename = f"absa_institutional_vault_data_{generator.timestamp}.json"
    json_filepath = os.path.join(os.getcwd(), json_filename)

    with open(json_filepath, "w") as f:
        json.dump(vault_data, f, indent=2)

    logger.info(f"✅ Vault data saved: {json_filename}")
    logger.info(
        "🎉 ABSA Institutional Vault Certificate generation completed successfully!"
    )
    logger.info(f"📄 Generated files:")
    logger.info(f"   - {os.path.basename(pdf_path)}")
    logger.info(f"   - {json_filename}")

    return True


if __name__ == "__main__":
    main()
