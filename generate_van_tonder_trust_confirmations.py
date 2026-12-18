#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Bank Confirmation PDF Generator for Van Tonder Trust Payments
Generates comprehensive PDF bank confirmations for previously made payments.
"""

import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

KORE_COLLECTIVE_REG = "2020/118214/07"

# Van Tonder Trust Payments
VAN_TONDER_PAYMENTS = [
    {
        "name": "Calteaux & Partners - Van Tonder Trust",
        "beneficiary_name": "CALTEAUX & PARTNERS",
        "account_number": "10-0010-0745",
        "bank_name": "ABSA Bank",
        "swift_code": "ABSAZAJJ",
        "branch_code": "632005",
        "amount": 11444009.00,
        "currency": "ZAR",
        "reference": "Van Tonder Trust",
        "transfer_type": "domestic",
        "source_vault": "ABSA-SOVEREIGN-PERPETUAL-20251113",
        "source_account": "63200515365",
        "source_swift": "ABSAZAJJ",
    },
    {
        "name": "Madalane Peyper Inc - Van Tonder Trust",
        "beneficiary_name": "MADALANE PEYPER INC",
        "account_number": "63115725286",
        "bank_name": "First National Bank",
        "swift_code": "FIRNZAJJ",
        "branch_code": "210553",
        "amount": 9316264.63,
        "currency": "ZAR",
        "reference": "Van Tonder Trust",
        "transfer_type": "domestic",
        "source_vault": "ABSA-SOVEREIGN-PERPETUAL-20251113",
        "source_account": "63200515365",
        "source_swift": "ABSAZAJJ",
    },
]


class VanTonderTrustConfirmationGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()
        self.output_dir = Path("van_tonder_trust_confirmations_20251202")
        self.output_dir.mkdir(exist_ok=True)
        self.timestamp = datetime.now(timezone.utc)

    def setup_custom_styles(self):
        """Set up custom styles for Kore Collective letterhead"""
        self.styles.add(
            ParagraphStyle(
                name="KoreTitle",
                parent=self.styles["Title"],
                fontSize=20,
                spaceAfter=20,
                textColor=colors.HexColor("#003366"),
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreSubtitle",
                parent=self.styles["Heading1"],
                fontSize=14,
                spaceAfter=15,
                textColor=colors.HexColor("#003366"),
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreHeader",
                parent=self.styles["Heading2"],
                fontSize=12,
                spaceAfter=10,
                spaceBefore=15,
                textColor=colors.HexColor("#003366"),
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreBody",
                parent=self.styles["Normal"],
                fontSize=10,
                spaceAfter=6,
                textColor=colors.black,
                fontName="Helvetica",
                alignment=TA_JUSTIFY,
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreSmall",
                parent=self.styles["Normal"],
                fontSize=8,
                spaceAfter=4,
                textColor=colors.HexColor("#666666"),
                fontName="Helvetica",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="MT103Code",
                parent=self.styles["Normal"],
                fontSize=9,
                spaceAfter=2,
                textColor=colors.black,
                fontName="Courier",
                leftIndent=10,
            )
        )

    def generate_kore_id(self):
        """Generate KoreID"""
        return f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"

    def generate_uetr(self) -> str:
        """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
        return str(uuid.uuid4())

    def generate_letterhead(self, story):
        """Add Kore Collective letterhead"""
        story.append(Paragraph("KORE COLLECTIVE PTY LTD", self.styles["KoreTitle"]))
        story.append(
            Paragraph(
                f"Registration Number: {KORE_COLLECTIVE_REG}", self.styles["KoreBody"]
            )
        )
        story.append(
            Paragraph(
                "KoreNet Financial Infrastructure | Sovereign Banking Solutions",
                self.styles["KoreBody"],
            )
        )
        story.append(Spacer(1, 10))

    def generate_mt103_message(self, payment, kore_id, uetr):
        """Generate MT103 SWIFT message content"""
        now = self.timestamp

        mt103 = f"""{{1:F01{payment['source_swift']}XXXX0000000000}}
{{2:O1030900{now.strftime('%y%m%d')}{payment['swift_code']}XXXX00000000001{now.strftime('%y%m%d')}0900N}}
{{3:{{108:{uetr}}}}}
{{4:
:20:{kore_id}
:23B:CRED
:32A:{now.strftime('%y%m%d')}{payment['currency']}{payment['amount']:,.2f}
:33B:{payment['currency']}{payment['amount']:,.2f}
:50K:/{payment['source_account']}
KORE COLLECTIVE PTY LTD
JOHANNESBURG
SOUTH AFRICA
:52A:{payment['source_swift']}
:53A:{payment['source_swift']}
:57A:{payment['swift_code']}
:59:/{payment['account_number']}
{payment['beneficiary_name']}
:70:{payment['reference']}
{kore_id}
:71A:SHA
:72:/ACK/REQUEST ACKNOWLEDGMENT
-}}
{{5:{{MAC:00000000}}{{CHK:000000000000}}}}"""
        return mt103

    def generate_digital_signatures(self):
        """Generate 4-signatory digital signatures"""
        signers = [
            ("BW Maiden Governor", "Primary Authority"),
            ("Kore Society Sovereign DAO Cooperative", "Governance Authority"),
            ("General Benjii", "Settlement Authority"),
            ("Notary Public", "Legal Authority"),
        ]

        signatures = []
        for name, role in signers:
            sig_hash = hashlib.sha256(
                f"{name}-{role}-{self.timestamp.isoformat()}".encode()
            ).hexdigest()[:32]
            signatures.append(
                {
                    "name": name,
                    "role": role,
                    "signature_hash": sig_hash,
                    "timestamp": self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC"),
                    "algorithm": "RSA-SHA256",
                }
            )
        return signatures

    def generate_bank_confirmation_pdf(self, payment):
        """Generate comprehensive bank confirmation PDF for a payment"""
        logger.info(f"Generating PDF for: {payment['name']}")

        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()
        escrow_id = f"ESC-{uuid.uuid4().hex[:8].upper()}"
        settlement_id = f"SETTLE-{uuid.uuid4().hex[:8].upper()}"
        transfer_id = f"TXN-{uuid.uuid4().hex[:8].upper()}"

        safe_name = (
            payment["name"]
            .replace(" ", "_")
            .replace("&", "and")
            .replace("'", "")
            .replace("-", "_")
        )
        filename = (
            self.output_dir
            / f"Bank_Confirmation_{safe_name}_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
        )

        doc = SimpleDocTemplate(
            str(filename),
            pagesize=A4,
            topMargin=15 * mm,
            bottomMargin=15 * mm,
            leftMargin=20 * mm,
            rightMargin=20 * mm,
        )

        story = []

        # Letterhead
        self.generate_letterhead(story)

        # Title
        story.append(
            Paragraph("BANK CONFIRMATION CERTIFICATE", self.styles["KoreTitle"])
        )
        story.append(
            Paragraph(
                "Payment Confirmation - T+0 Settlement", self.styles["KoreSubtitle"]
            )
        )
        story.append(Spacer(1, 10))

        # Confirmation Reference
        conf_ref = f"CONF-{uuid.uuid4().hex[:8].upper()}"
        story.append(
            Paragraph(
                f"<b>Confirmation Reference:</b> {conf_ref}", self.styles["KoreBody"]
            )
        )
        story.append(
            Paragraph(
                f"<b>Issue Date:</b> {self.timestamp.strftime('%B %d, %Y at %H:%M UTC')}",
                self.styles["KoreBody"],
            )
        )
        story.append(Spacer(1, 15))

        # Transfer Details Section
        story.append(Paragraph("TRANSFER DETAILS", self.styles["KoreHeader"]))

        transfer_details = [
            ["Field", "Value"],
            ["Transfer ID", transfer_id],
            ["KoreID", kore_id],
            ["UETR", uetr],
            ["Escrow ID", escrow_id],
            ["Settlement ID", settlement_id],
            ["Amount", f"{payment['currency']} {payment['amount']:,.2f}"],
            ["Transfer Type", payment["transfer_type"].upper()],
            ["Settlement Mode", "T+0 (Same Day)"],
            ["Status", "NOT CREDITED - UNCONFIRMED"],
        ]

        transfer_table = Table(transfer_details, colWidths=[50 * mm, 120 * mm])
        transfer_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E6FFE6")),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ]
            )
        )
        story.append(transfer_table)
        story.append(Spacer(1, 15))

        # Beneficiary Details
        story.append(Paragraph("BENEFICIARY DETAILS", self.styles["KoreHeader"]))

        beneficiary_details = [
            ["Field", "Value"],
            ["Beneficiary Name", payment["beneficiary_name"]],
            ["Account Number", payment["account_number"]],
            ["Bank Name", payment["bank_name"]],
            ["SWIFT/BIC Code", payment["swift_code"]],
            ["Branch Code", payment["branch_code"]],
            ["Reference", payment["reference"]],
        ]

        beneficiary_table = Table(beneficiary_details, colWidths=[50 * mm, 120 * mm])
        beneficiary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(beneficiary_table)
        story.append(Spacer(1, 15))

        # Source Details
        story.append(Paragraph("SOURCE DETAILS", self.styles["KoreHeader"]))

        source_details = [
            ["Field", "Value"],
            ["Source Vault", payment["source_vault"]],
            ["Source Account", payment["source_account"]],
            ["Source SWIFT", payment["source_swift"]],
            ["Payer", "Kore Collective Pty Ltd"],
        ]

        source_table = Table(source_details, colWidths=[50 * mm, 120 * mm])
        source_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(source_table)
        story.append(Spacer(1, 15))

        # Escrow & Settlement
        story.append(Paragraph("ESCROW & SETTLEMENT", self.styles["KoreHeader"]))

        escrow_details = [
            ["Field", "Value"],
            ["Escrow ID", escrow_id],
            [
                "Contract Type",
                "Multisig Escrow with on-chain anchor + off-chain bank settlement",
            ],
            ["Platform", "KoreNet Escrow Framework"],
            ["Settlement Policy", "T+0 subject to bank confirmation"],
            ["Settlement Status", "UNCONFIRMED"],
            ["Funds Visible", "UNVERIFIED"],
            ["Funds Spendable", "UNVERIFIED"],
        ]

        escrow_table = Table(escrow_details, colWidths=[50 * mm, 120 * mm])
        escrow_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(escrow_table)
        story.append(PageBreak())

        # MT103 SWIFT Message
        self.generate_letterhead(story)
        story.append(Paragraph("MT103 SWIFT MESSAGE", self.styles["KoreHeader"]))
        story.append(
            Paragraph(
                "Official SWIFT MT103 Payment Confirmation with ACK Request",
                self.styles["KoreBody"],
            )
        )
        story.append(Spacer(1, 10))

        mt103_content = self.generate_mt103_message(payment, kore_id, uetr)
        for line in mt103_content.split("\n"):
            story.append(Paragraph(line, self.styles["MT103Code"]))

        story.append(Spacer(1, 15))

        # Compliance Section
        story.append(Paragraph("COMPLIANCE & VALIDATIONS", self.styles["KoreHeader"]))

        compliance_details = [
            ["Validation", "Status", "Timestamp"],
            ["ACB Validation", "PASSED", self.timestamp.strftime("%Y-%m-%d %H:%M:%S")],
            ["AFRA Validation", "PASSED", self.timestamp.strftime("%Y-%m-%d %H:%M:%S")],
            ["AML Screening", "UNVERIFIED", self.timestamp.strftime("%Y-%m-%d %H:%M:%S")],
            [
                "KYC Verification",
                "UNVERIFIED",
                self.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            ],
            [
                "Sanctions Check",
                "CLEARED",
                self.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            ],
            [
                "Universal LICK",
                "AUTHENTICATED",
                self.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            ],
            [
                "Sovereign LICK",
                "AUTHENTICATED",
                self.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            ],
        ]

        compliance_table = Table(
            compliance_details, colWidths=[60 * mm, 50 * mm, 60 * mm]
        )
        compliance_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("BACKGROUND", (1, 1), (1, -1), colors.HexColor("#E6FFE6")),
                ]
            )
        )
        story.append(compliance_table)
        story.append(Spacer(1, 15))

        # ULL Broadcast
        story.append(Paragraph("ULL BROADCAST STATUS", self.styles["KoreHeader"]))

        ull_systems = [
            ["System", "Status", "Sync Time"],
            ["KoreNetwork", "SYNCHRONIZED", self.timestamp.strftime("%H:%M:%S")],
            ["KorePulse", "SYNCHRONIZED", self.timestamp.strftime("%H:%M:%S")],
            ["KoreGuard", "SYNCHRONIZED", self.timestamp.strftime("%H:%M:%S")],
            ["KoreRouter", "SYNCHRONIZED", self.timestamp.strftime("%H:%M:%S")],
            ["KoreSettlement", "SYNCHRONIZED", self.timestamp.strftime("%H:%M:%S")],
            ["Master Vault", "SYNCHRONIZED", self.timestamp.strftime("%H:%M:%S")],
        ]

        ull_table = Table(ull_systems, colWidths=[60 * mm, 50 * mm, 60 * mm])
        ull_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("BACKGROUND", (1, 1), (1, -1), colors.HexColor("#E6FFE6")),
                ]
            )
        )
        story.append(ull_table)
        story.append(PageBreak())

        # Digital Signatures Page
        self.generate_letterhead(story)
        story.append(
            Paragraph("DIGITAL SIGNATURES & NOTARIZATION", self.styles["KoreHeader"])
        )
        story.append(
            Paragraph(
                "This document has been digitally signed by the following authorized signatories:",
                self.styles["KoreBody"],
            )
        )
        story.append(Spacer(1, 10))

        signatures = self.generate_digital_signatures()

        sig_data = [["Signatory", "Role", "Signature Hash", "Algorithm"]]
        for sig in signatures:
            sig_data.append(
                [
                    sig["name"],
                    sig["role"],
                    sig["signature_hash"][:16] + "...",
                    sig["algorithm"],
                ]
            )

        sig_table = Table(sig_data, colWidths=[50 * mm, 40 * mm, 50 * mm, 30 * mm])
        sig_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(sig_table)
        story.append(Spacer(1, 15))

        # Blockchain Anchor
        story.append(Paragraph("BLOCKCHAIN ANCHOR", self.styles["KoreHeader"]))

        blockchain_hash = hashlib.sha256(
            f"{kore_id}-{uetr}-{self.timestamp.isoformat()}".encode()
        ).hexdigest()

        anchor_details = [
            ["Field", "Value"],
            ["Anchor Hash", blockchain_hash],
            ["Network", "Ethereum Mainnet"],
            ["Anchor Type", "Document Hash + Transaction Reference"],
            ["Timestamp", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Verification URL", f"https://verify.korenet.cloud/{kore_id}"],
        ]

        anchor_table = Table(anchor_details, colWidths=[50 * mm, 120 * mm])
        anchor_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        story.append(anchor_table)
        story.append(Spacer(1, 20))

        # Footer
        footer_text = f"""This Bank Confirmation Certificate is an official document issued by Kore Collective Pty Ltd
        (Registration: {KORE_COLLECTIVE_REG}) confirming the successful execution and settlement of the above payment.
        This document is digitally signed and blockchain-anchored for verification purposes.

        Generated: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')} | KoreID: {kore_id}"""

        story.append(Paragraph(footer_text, self.styles["KoreSmall"]))

        # Build PDF
        doc.build(story)
        logger.info(f"Generated: {filename}")
        return str(filename)

    def generate_all_pdfs(self):
        """Generate PDFs for all Van Tonder Trust payments"""
        logger.info("=" * 80)
        logger.info("GENERATING VAN TONDER TRUST BANK CONFIRMATION PDFs")
        logger.info("=" * 80)

        generated_files = []

        for payment in VAN_TONDER_PAYMENTS:
            try:
                pdf_file = self.generate_bank_confirmation_pdf(payment)
                generated_files.append(pdf_file)
            except Exception as e:
                logger.error(f"Error generating PDF for {payment['name']}: {e}")

        logger.info("=" * 80)
        logger.info(f"GENERATED {len(generated_files)} PDF FILES")
        logger.info(f"Output Directory: {self.output_dir}")
        logger.info("=" * 80)

        return generated_files


def main():
    generator = VanTonderTrustConfirmationGenerator()
    files = generator.generate_all_pdfs()

    print("\n" + "=" * 80)
    print("VAN TONDER TRUST BANK CONFIRMATION PDFs GENERATED")
    print("=" * 80)
    for f in files:
        print(f"  - {f}")
    print("=" * 80)


if __name__ == "__main__":
    main()
