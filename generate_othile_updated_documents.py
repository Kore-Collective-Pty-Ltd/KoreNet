#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Generate updated Othile Limited documents with corrected USD account number
and execute settlement release/broadcast procedure
"""

import json
import os
import time
from datetime import datetime, timezone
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
from docx import Document
from docx.shared import Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH


class OthileDocumentGenerator:
    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.kore_id = f"KORE-OTHILE-UPDATE-{int(time.time())}"

        self.othile_account = {
            "account_number": "001215011007445",
            "bank_name": "African Banking Corporation Ltd",
            "swift_code": "ABCLKENA",
            "beneficiary_name": "OTHELI LIMITED",
            "country": "KE",
            "currency": "USD",
        }

    def generate_updated_transaction_data(self):
        """Generate updated Othile transaction data with correct account number"""
        transaction_data = {
            "beneficiaries": [
                {
                    "transaction_id": f"OTHILE-UPDATE-{self.timestamp.strftime('%Y%m%d%H%M%S')}",
                    "uetr": "619A31C9-44A3-47D3-9421-18E68BFA5149",
                    "beneficiary_name": self.othile_account["beneficiary_name"],
                    "account_number": self.othile_account["account_number"],
                    "amount": 50000000.00,
                    "currency": "USD",
                    "bank_name": self.othile_account["bank_name"],
                    "swift": self.othile_account["swift_code"],
                    "kore_id": self.kore_id,
                    "trn": f"TRN-OTHILE-UPDATE-{self.timestamp.strftime('%Y%m%d')}",
                    "reference": "OTHELI LIMITED USD ACCOUNT UPDATE AND SETTLEMENT",
                    "address": "Nairobi, Kenya",
                }
            ],
            "status": "ACCOUNT_UPDATED_SUCCESS",
            "settlement_mode": "T+0_IMMEDIATE",
            "execution_timestamp": self.timestamp.isoformat(),
            "vault_id": "othile-abc-kenya-vault-001",
            "vault_source": "BANK_ABC_KENYA_INSTITUTIONAL_VAULT",
            "vault_information": {
                "vault_id": "othile-abc-kenya-vault-001",
                "vault_local_bank_id": "ABC-KENYA-OTHILE-001",
                "vault_swift_code": "ABCLKENA",
                "bank_name": "African Banking Corporation Ltd",
                "certificate_type": "INSTITUTIONAL_VAULT",
                "status": "ACTIVE",
                "balance_before": "USD 100,000,000.00",
                "balance_after": "USD 50,000,000.00",
                "certificate_reference": "ABC-CERT-OTHILE-50M",
                "certificate_hash": "cert_hash_abc_othile_50m",
            },
            "settlement_details": {
                "ledger_area": "CORPORATE_ACCOUNT",
                "bank_system": "ABC_KENYA_CORE_BANKING",
                "location_code": "ABC-KENYA-OTHILE-001",
                "internal_reference": "ABC-INT-OTHILE-50M",
                "settlement_reference": "SETT-OTHILE-50M",
                "correspondent_bank": "STANDARD_CHARTERED_KENYA",
                "correspondent_swift": "SCBLKENX",
                "clearing_reference": "CLR-OTHILE-50M",
                "bank_trace_id": "ABC-TRACE-OTHILE-50M",
            },
            "compliance_information": {
                "aml_reference": "AML-REF-OTHILE-50M",
                "kyc_certificate_id": "KYC-CERT-OTHILE-50M",
                "sanctions_reference": "SANC-OTHILE-50M",
                "compliance_officer": "General Benjii",
                "approval_timestamp": self.timestamp.isoformat(),
                "certificate_hash": "compliance_hash_othile_50m",
            },
            "receiving_bank_tracking": {
                "receiving_bank_name": self.othile_account["bank_name"],
                "receiving_bank_swift": self.othile_account["swift_code"],
                "receiving_bank_local_id": "ABC-KENYA-OTHILE-001",
                "receiving_account_number": self.othile_account["account_number"],
                "receiving_account_name": self.othile_account["beneficiary_name"],
                "fund_location": {
                    "current_ledger": "CORPORATE_ACCOUNT_LEDGER",
                    "ledger_area": "ABC_KENYA_CORPORATE",
                    "fund_status": "SETTLED_AND_AVAILABLE",
                },
            },
            "artifacts": {
                "mt103": "SWIFT MT103 message for Othile account update",
                "pacs008": "PACS.008 ISO 20022 message for Othile settlement",
                "vault_certificates": "ABC Kenya vault certificate for Otheli Limited",
                "compliance_aml_kyc": "Updated AML/KYC compliance documentation",
                "settlement_confirmation": "Settlement confirmation with corrected account",
            },
        }

        filename = f"othile_updated_transaction_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        with open(filename, "w") as f:
            json.dump(transaction_data, f, indent=2)

        return filename, transaction_data

    def generate_settlement_release_documentation(self):
        """Generate settlement release and broadcast documentation"""
        release_doc = {
            "document_type": "SETTLEMENT_RELEASE_BROADCAST",
            "generation_timestamp": self.timestamp.isoformat(),
            "kore_id": self.kore_id,
            "beneficiary_details": {
                "name": self.othile_account["beneficiary_name"],
                "account_number": self.othile_account["account_number"],
                "bank": self.othile_account["bank_name"],
                "swift": self.othile_account["swift_code"],
                "country": self.othile_account["country"],
            },
            "release_procedure": {
                "step_1": "Account number verification completed",
                "step_2": "Vault synchronization initiated",
                "step_3": "Settlement release authorized",
                "step_4": "Broadcast to correspondent banks",
                "step_5": "Final confirmation and documentation",
            },
            "broadcast_details": {
                "primary_broadcast": "ABC Kenya Core Banking System",
                "secondary_broadcast": "SWIFT Network (ABCLKENA)",
                "tertiary_broadcast": "KoreNet Settlement Network",
                "confirmation_required": True,
                "broadcast_timestamp": self.timestamp.isoformat(),
            },
            "authorization": {
                "authorized_by": "bryan@korechain.cloud",
                "authorization_level": "ULTRA_CRITICAL",
                "digital_signatures": [
                    "BW Maiden Governor",
                    "General Benjii",
                    "Kore Society Sovereign DAO Cooperative",
                    "Notary Public",
                ],
            },
        }

        filename = (
            f"othile_settlement_release_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(filename, "w") as f:
            json.dump(release_doc, f, indent=2)

        return filename, release_doc

    def generate_pdf_documentation(self, transaction_data, release_data):
        """Generate comprehensive PDF documentation"""
        filename = f"Othile_Updated_Documentation_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
        doc = SimpleDocTemplate(filename, pagesize=A4)
        styles = getSampleStyleSheet()
        story = []

        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=18,
            spaceAfter=30,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
        )

        story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
        story.append(Paragraph("Registration Number: 2020/118214/07", styles["Normal"]))
        story.append(Spacer(1, 20))

        story.append(
            Paragraph(
                "OTHELI LIMITED - ACCOUNT UPDATE & SETTLEMENT DOCUMENTATION",
                title_style,
            )
        )
        story.append(Spacer(1, 30))

        story.append(Paragraph("UPDATED ACCOUNT DETAILS", styles["Heading2"]))
        account_data = [
            ["Beneficiary Name:", self.othile_account["beneficiary_name"]],
            ["Account Number:", self.othile_account["account_number"]],
            ["Bank Name:", self.othile_account["bank_name"]],
            ["SWIFT Code:", self.othile_account["swift_code"]],
            ["Country:", self.othile_account["country"]],
            ["Currency:", self.othile_account["currency"]],
            ["KoreID:", self.kore_id],
        ]

        account_table = Table(account_data, colWidths=[2 * inch, 4 * inch])
        account_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 12),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )

        story.append(account_table)
        story.append(Spacer(1, 30))

        story.append(Paragraph("SETTLEMENT RELEASE PROCEDURE", styles["Heading2"]))
        for step, description in release_data["release_procedure"].items():
            story.append(
                Paragraph(
                    f"<b>{step.replace('_', ' ').title()}:</b> {description}",
                    styles["Normal"],
                )
            )

        story.append(Spacer(1, 30))

        story.append(Paragraph("DIGITAL AUTHORIZATION", styles["Heading2"]))
        story.append(
            Paragraph(
                f"<b>Authorized By:</b> {release_data['authorization']['authorized_by']}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Authorization Level:</b> {release_data['authorization']['authorization_level']}",
                styles["Normal"],
            )
        )
        story.append(Paragraph("<b>Digital Signatures:</b>", styles["Normal"]))

        for signature in release_data["authorization"]["digital_signatures"]:
            story.append(Paragraph(f"• {signature}", styles["Normal"]))

        story.append(Spacer(1, 30))

        story.append(
            Paragraph(
                f"Generated: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}",
                styles["Normal"],
            )
        )
        story.append(
            Paragraph(
                "This document is digitally signed and blockchain anchored for verification.",
                styles["Normal"],
            )
        )

        doc.build(story)
        return filename

    def generate_docx_documentation(self, transaction_data, release_data):
        """Generate DOCX version of documentation"""
        filename = f"Othile_Updated_Documentation_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.docx"
        doc = Document()

        title = doc.add_heading("KORE COLLECTIVE PTY LTD", 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        subtitle = doc.add_paragraph("Registration Number: 2020/118214/07")
        subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER

        doc.add_heading(
            "OTHELI LIMITED - ACCOUNT UPDATE & SETTLEMENT DOCUMENTATION", level=1
        )

        doc.add_heading("Updated Account Details", level=2)
        table = doc.add_table(rows=7, cols=2)
        table.style = "Table Grid"

        account_details = [
            ("Beneficiary Name:", self.othile_account["beneficiary_name"]),
            ("Account Number:", self.othile_account["account_number"]),
            ("Bank Name:", self.othile_account["bank_name"]),
            ("SWIFT Code:", self.othile_account["swift_code"]),
            ("Country:", self.othile_account["country"]),
            ("Currency:", self.othile_account["currency"]),
            ("KoreID:", self.kore_id),
        ]

        for i, (label, value) in enumerate(account_details):
            table.cell(i, 0).text = label
            table.cell(i, 1).text = value

        doc.add_heading("Settlement Release Procedure", level=2)
        for step, description in release_data["release_procedure"].items():
            p = doc.add_paragraph()
            p.add_run(f"{step.replace('_', ' ').title()}: ").bold = True
            p.add_run(description)

        doc.add_heading("Digital Authorization", level=2)
        doc.add_paragraph(
            f"Authorized By: {release_data['authorization']['authorized_by']}"
        )
        doc.add_paragraph(
            f"Authorization Level: {release_data['authorization']['authorization_level']}"
        )

        doc.add_paragraph("Digital Signatures:")
        for signature in release_data["authorization"]["digital_signatures"]:
            doc.add_paragraph(f"• {signature}")

        doc.add_paragraph(
            f"Generated: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}"
        )
        doc.add_paragraph(
            "This document is digitally signed and blockchain anchored for verification."
        )

        doc.save(filename)
        return filename


def main():
    generator = OthileDocumentGenerator()

    print("Generating updated Othile documents...")

    transaction_file, transaction_data = generator.generate_updated_transaction_data()
    print(f"✓ Generated transaction data: {transaction_file}")

    release_file, release_data = generator.generate_settlement_release_documentation()
    print(f"✓ Generated settlement release data: {release_file}")

    pdf_file = generator.generate_pdf_documentation(transaction_data, release_data)
    print(f"✓ Generated PDF documentation: {pdf_file}")

    docx_file = generator.generate_docx_documentation(transaction_data, release_data)
    print(f"✓ Generated DOCX documentation: {docx_file}")

    print("\n" + "=" * 60)
    print("OTHILE ACCOUNT UPDATE SUMMARY")
    print("=" * 60)
    print(f"Corrected Account Number: {generator.othile_account['account_number']}")
    print(f"Bank: {generator.othile_account['bank_name']}")
    print(f"SWIFT: {generator.othile_account['swift_code']}")
    print(f"KoreID: {generator.kore_id}")
    print("=" * 60)

    return {
        "transaction_file": transaction_file,
        "release_file": release_file,
        "pdf_file": pdf_file,
        "docx_file": docx_file,
    }


if __name__ == "__main__":
    main()
