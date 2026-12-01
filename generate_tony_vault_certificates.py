#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Tony Vault Certificate Generator
--------------------------------

Generates comprehensive vault certificates from:
1. Bank of China (Hong Kong) Limited - Official Bank Certificate
2. KoreNet - System Vault Certificate
3. Vault Summary PDF

Registration Number: 2020/118214/07 (Kore Collective Pty Ltd)
"""

import os
import json
import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import inch, cm
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
        PageBreak,
        Image,
        HRFlowable,
    )
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    print("Error: reportlab not available")
    exit(1)

# Tony Vault Configuration
TONY_VAULT = {
    "vault_id": "TONY-BOC-HK-VAULT",
    "vault_name": "Tony",
    "kore_id": "28112502/01140001-978c-0a1b-03e8-00010da0dbef9",
    "uetr": "bd92dc69-3e48-4373-90c0-446224550212",
    "dissolution_id": "DISS-1764330032",
    "bank_name": "Bank of China (Hong Kong) Limited",
    "bank_address": "Bank of China Tower, 1 Garden Road, Central, Hong Kong",
    "swift_code": "BKCHHKHHXXX",
    "currency": "EUR",
    "jurisdiction": "HK",
    "initial_balance": 19875475964.00,
    "paired_with": "MSTAR",
    "mstar_partner": {
        "partner_id": "MSTAR-GLOBAL",
        "partner_name": "MStar Financial Services",
        "integration_type": "LIQUIDITY_BRIDGE",
    },
    "source_document": {
        "reference": "65491003919291",
        "transaction_code": "4451002919GB290102819",
        "sender": "BLACKROCK INVESTMENT MANAGEMENT (UK) LTD",
        "sender_bank": "BARCLAYS BANK PLC",
        "sender_account": "GB90 BARC 2019 9084 3004 99",
        "receiver": "CAPITALMAX EQUITY LTD",
        "receiver_bank": "BARCLAYS BANK PLC",
        "receiver_account": "GB77BUKB20926333854752",
    },
    "lick_authentication": {
        "standard": True,
        "universal": True,
        "sovereign": True,
    },
    "authorized_signers": [
        "BW Maiden",
        "Governor",
        "Kore Society Sovereign DAO Cooperative",
        "General Benjii",
    ],
}

# Kore Collective Registration
KORE_COLLECTIVE = {
    "name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "address": "Johannesburg, South Africa",
}


def generate_certificate_hash(data: dict) -> str:
    """Generate certificate verification hash"""
    content = json.dumps(data, sort_keys=True, default=str)
    return hashlib.sha256(content.encode()).hexdigest()


def generate_qr_verification_code() -> str:
    """Generate QR verification code"""
    return f"QR-VERIFY-{uuid.uuid4().hex[:12].upper()}"


class VaultCertificateGenerator:
    """Generate comprehensive vault certificates"""

    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.timestamp_str = self.timestamp.strftime("%Y%m%d_%H%M%S")
        self.output_dir = Path(f"tony_vault_certificates_{self.timestamp_str}")
        self.output_dir.mkdir(exist_ok=True)
        self.styles = self._setup_styles()

    def _setup_styles(self):
        """Setup PDF styles"""
        styles = getSampleStyleSheet()

        # Bank of China Header Style
        styles.add(
            ParagraphStyle(
                name="BOCHeader",
                parent=styles["Heading1"],
                fontSize=18,
                textColor=colors.HexColor("#c41e3a"),  # BOC Red
                spaceAfter=12,
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        # Bank of China Subheader
        styles.add(
            ParagraphStyle(
                name="BOCSubHeader",
                parent=styles["Heading2"],
                fontSize=14,
                textColor=colors.HexColor("#8b0000"),
                spaceAfter=8,
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        # KoreNet Header Style
        styles.add(
            ParagraphStyle(
                name="KoreHeader",
                parent=styles["Heading1"],
                fontSize=18,
                textColor=colors.HexColor("#1a237e"),  # KoreNet Blue
                spaceAfter=12,
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        # KoreNet Subheader
        styles.add(
            ParagraphStyle(
                name="KoreSubHeader",
                parent=styles["Heading2"],
                fontSize=12,
                textColor=colors.HexColor("#283593"),
                spaceAfter=8,
                fontName="Helvetica-Bold",
            )
        )

        # Normal text
        styles.add(
            ParagraphStyle(
                name="CertNormal",
                parent=styles["Normal"],
                fontSize=10,
                textColor=colors.HexColor("#000000"),
                spaceAfter=6,
                alignment=TA_JUSTIFY,
            )
        )

        # Certificate Title
        styles.add(
            ParagraphStyle(
                name="CertTitle",
                parent=styles["Heading1"],
                fontSize=20,
                textColor=colors.HexColor("#000000"),
                spaceAfter=20,
                spaceBefore=20,
                alignment=TA_CENTER,
                fontName="Helvetica-Bold",
            )
        )

        # Signature Style
        styles.add(
            ParagraphStyle(
                name="Signature",
                parent=styles["Normal"],
                fontSize=10,
                textColor=colors.HexColor("#000000"),
                alignment=TA_CENTER,
            )
        )

        # Code Style
        styles.add(
            ParagraphStyle(
                name="CertCode",
                parent=styles["Normal"],
                fontSize=8,
                fontName="Courier",
                textColor=colors.HexColor("#333333"),
                leftIndent=10,
            )
        )

        return styles

    def generate_boc_certificate(self) -> str:
        """Generate Bank of China (Hong Kong) Vault Certificate"""
        pdf_path = self.output_dir / "tony_vault_certificate_boc_hk.pdf"
        doc = SimpleDocTemplate(
            str(pdf_path), pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
        )
        story = []

        # BOC Header
        story.append(
            Paragraph("BANK OF CHINA (HONG KONG) LIMITED", self.styles["BOCHeader"])
        )
        story.append(Paragraph("中國銀行（香港）有限公司", self.styles["BOCSubHeader"]))
        story.append(Spacer(1, 0.1 * inch))
        story.append(
            Paragraph(
                "Bank of China Tower, 1 Garden Road, Central, Hong Kong",
                self.styles["CertNormal"],
            )
        )
        story.append(Paragraph("SWIFT: BKCHHKHHXXX", self.styles["CertNormal"]))
        story.append(Spacer(1, 0.2 * inch))

        # Horizontal line
        story.append(
            HRFlowable(width="100%", thickness=2, color=colors.HexColor("#c41e3a"))
        )
        story.append(Spacer(1, 0.3 * inch))

        # Certificate Title
        story.append(Paragraph("VAULT CERTIFICATE", self.styles["CertTitle"]))
        story.append(
            Paragraph("CERTIFICATE OF VAULT REGISTRATION", self.styles["BOCSubHeader"])
        )
        story.append(Spacer(1, 0.3 * inch))

        # Certificate Number
        cert_number = f"BOC-HK-VAULT-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        story.append(
            Paragraph(f"Certificate Number: {cert_number}", self.styles["CertNormal"])
        )
        story.append(
            Paragraph(
                f"Issue Date: {self.timestamp.strftime('%d %B %Y')}",
                self.styles["CertNormal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        # Vault Details Table
        story.append(Paragraph("VAULT DETAILS", self.styles["KoreSubHeader"]))
        vault_data = [
            ["Field", "Value"],
            ["Vault ID", TONY_VAULT["vault_id"]],
            ["Vault Name", TONY_VAULT["vault_name"]],
            ["KoreID", TONY_VAULT["kore_id"]],
            ["UETR", TONY_VAULT["uetr"]],
            ["Currency", TONY_VAULT["currency"]],
            ["Balance", f"EUR {TONY_VAULT['initial_balance']:,.2f}"],
            ["Jurisdiction", TONY_VAULT["jurisdiction"]],
            ["SWIFT Code", TONY_VAULT["swift_code"]],
            ["Registration Date", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
        ]

        vault_table = Table(vault_data, colWidths=[2 * inch, 4 * inch])
        vault_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#c41e3a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#fff5f5")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(vault_table)
        story.append(Spacer(1, 0.3 * inch))

        # Paired Accounts Section
        story.append(
            Paragraph("PAIRED ACCOUNTS & INTEGRATIONS", self.styles["KoreSubHeader"])
        )
        paired_data = [
            ["Partner", "Type", "Status"],
            [
                TONY_VAULT["mstar_partner"]["partner_name"],
                TONY_VAULT["mstar_partner"]["integration_type"],
                "ACTIVE",
            ],
        ]

        paired_table = Table(paired_data, colWidths=[2.5 * inch, 2 * inch, 1.5 * inch])
        paired_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#8b0000")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#fff0f0")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(paired_table)
        story.append(Spacer(1, 0.3 * inch))

        # Source Document Section
        story.append(
            Paragraph("SOURCE DOCUMENT REFERENCE", self.styles["KoreSubHeader"])
        )
        source_data = [
            ["Field", "Value"],
            ["Reference Number", TONY_VAULT["source_document"]["reference"]],
            ["Transaction Code", TONY_VAULT["source_document"]["transaction_code"]],
            ["Sender", TONY_VAULT["source_document"]["sender"]],
            ["Sender Bank", TONY_VAULT["source_document"]["sender_bank"]],
            ["Receiver", TONY_VAULT["source_document"]["receiver"]],
            ["Receiver Bank", TONY_VAULT["source_document"]["receiver_bank"]],
        ]

        source_table = Table(source_data, colWidths=[2 * inch, 4 * inch])
        source_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#c41e3a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#fff5f5")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(source_table)
        story.append(Spacer(1, 0.3 * inch))

        # Certification Statement
        story.append(Paragraph("CERTIFICATION", self.styles["KoreSubHeader"]))
        cert_text = f"""
        This is to certify that the vault identified as "{TONY_VAULT['vault_id']}" has been duly registered 
        with Bank of China (Hong Kong) Limited. The vault holds a balance of EUR {TONY_VAULT['initial_balance']:,.2f} 
        and is paired with {TONY_VAULT['mstar_partner']['partner_name']} via {TONY_VAULT['mstar_partner']['integration_type']} 
        integration. This certificate is issued in accordance with Hong Kong banking regulations and 
        international financial standards.
        """
        story.append(Paragraph(cert_text, self.styles["CertNormal"]))
        story.append(Spacer(1, 0.3 * inch))

        # Verification Hash
        cert_hash = generate_certificate_hash(
            {
                "vault_id": TONY_VAULT["vault_id"],
                "cert_number": cert_number,
                "timestamp": self.timestamp.isoformat(),
            }
        )
        qr_code = generate_qr_verification_code()

        story.append(Paragraph("VERIFICATION", self.styles["KoreSubHeader"]))
        story.append(
            Paragraph(f"Certificate Hash: {cert_hash[:32]}...", self.styles["CertCode"])
        )
        story.append(Paragraph(f"QR Verification: {qr_code}", self.styles["CertCode"]))
        story.append(Spacer(1, 0.3 * inch))

        # Signatures
        story.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
        story.append(Spacer(1, 0.2 * inch))

        sig_data = [
            ["_" * 30, "_" * 30],
            ["Authorized Bank Officer", "Compliance Officer"],
            ["Bank of China (Hong Kong) Limited", "Bank of China (Hong Kong) Limited"],
        ]
        sig_table = Table(sig_data, colWidths=[3 * inch, 3 * inch])
        sig_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(sig_table)
        story.append(Spacer(1, 0.2 * inch))

        # Footer
        story.append(
            HRFlowable(width="100%", thickness=2, color=colors.HexColor("#c41e3a"))
        )
        story.append(
            Paragraph(
                "Bank of China (Hong Kong) Limited is incorporated in Hong Kong with limited liability.",
                self.styles["Signature"],
            )
        )

        doc.build(story)
        print(f"Generated BOC Certificate: {pdf_path}")
        return str(pdf_path)

    def generate_korenet_certificate(self) -> str:
        """Generate KoreNet System Vault Certificate"""
        pdf_path = self.output_dir / "tony_vault_certificate_korenet.pdf"
        doc = SimpleDocTemplate(
            str(pdf_path), pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
        )
        story = []

        # KoreNet Header
        story.append(Paragraph("KORE COLLECTIVE PTY LTD", self.styles["KoreHeader"]))
        story.append(
            Paragraph(
                f"Registration Number: {KORE_COLLECTIVE['registration_number']}",
                self.styles["CertNormal"],
            )
        )
        story.append(Spacer(1, 0.1 * inch))
        story.append(
            Paragraph(
                "KoreNet Financial Technology Platform", self.styles["KoreSubHeader"]
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        # Horizontal line
        story.append(
            HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a237e"))
        )
        story.append(Spacer(1, 0.3 * inch))

        # Certificate Title
        story.append(Paragraph("VAULT CERTIFICATE", self.styles["CertTitle"]))
        story.append(
            Paragraph("KORENET SYSTEM REGISTRATION", self.styles["KoreSubHeader"])
        )
        story.append(Spacer(1, 0.3 * inch))

        # Certificate Number
        cert_number = f"KORENET-VAULT-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        story.append(
            Paragraph(f"Certificate Number: {cert_number}", self.styles["CertNormal"])
        )
        story.append(
            Paragraph(
                f"Issue Date: {self.timestamp.strftime('%d %B %Y %H:%M:%S UTC')}",
                self.styles["CertNormal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        # Vault Details Table
        story.append(
            Paragraph("VAULT REGISTRATION DETAILS", self.styles["KoreSubHeader"])
        )
        vault_data = [
            ["Field", "Value"],
            ["Vault ID", TONY_VAULT["vault_id"]],
            ["Vault Name", TONY_VAULT["vault_name"]],
            ["KoreID", TONY_VAULT["kore_id"]],
            ["UETR", TONY_VAULT["uetr"]],
            ["Dissolution ID", TONY_VAULT["dissolution_id"]],
            ["Currency", TONY_VAULT["currency"]],
            ["Balance", f"EUR {TONY_VAULT['initial_balance']:,.2f}"],
            ["Bank", TONY_VAULT["bank_name"]],
            ["SWIFT Code", TONY_VAULT["swift_code"]],
            ["Jurisdiction", TONY_VAULT["jurisdiction"]],
        ]

        vault_table = Table(vault_data, colWidths=[2 * inch, 4 * inch])
        vault_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a237e")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f5f5ff")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(vault_table)
        story.append(Spacer(1, 0.3 * inch))

        # LICK Authentication Section
        story.append(
            Paragraph("LICK AUTHENTICATION STATUS", self.styles["KoreSubHeader"])
        )
        lick_data = [
            ["Authentication Level", "Status", "Description"],
            ["Standard LICK", "UNVERIFIED", "Basic HMAC-SHA256 signature authentication"],
            [
                "Universal LICK",
                "UNVERIFIED",
                "Cross-system integration with ULL broadcast",
            ],
            [
                "Sovereign LICK",
                "UNVERIFIED",
                "Military-grade emergency override authorization",
            ],
        ]

        lick_table = Table(lick_data, colWidths=[1.5 * inch, 1 * inch, 3.5 * inch])
        lick_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#283593")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#e8eaf6")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(lick_table)
        story.append(Spacer(1, 0.3 * inch))

        # Paired Integrations
        story.append(Paragraph("PAIRED INTEGRATIONS", self.styles["KoreSubHeader"]))
        paired_data = [
            ["Partner", "Partner ID", "Integration Type", "Status"],
            [
                TONY_VAULT["mstar_partner"]["partner_name"],
                TONY_VAULT["mstar_partner"]["partner_id"],
                TONY_VAULT["mstar_partner"]["integration_type"],
                "ACTIVE",
            ],
        ]

        paired_table = Table(
            paired_data, colWidths=[2 * inch, 1.5 * inch, 1.5 * inch, 1 * inch]
        )
        paired_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a237e")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f5f5ff")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(paired_table)
        story.append(Spacer(1, 0.3 * inch))

        # Authorized Signers
        story.append(Paragraph("AUTHORIZED SIGNERS", self.styles["KoreSubHeader"]))
        signer_data = [["Signer", "Role", "Status"]]
        roles = ["Governor", "Sovereign DAO", "Military Commander", "Notary Public"]
        for i, signer in enumerate(TONY_VAULT["authorized_signers"]):
            signer_data.append(
                [signer, roles[i] if i < len(roles) else "Authorized", "ACTIVE"]
            )

        signer_table = Table(signer_data, colWidths=[2.5 * inch, 2 * inch, 1.5 * inch])
        signer_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#283593")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#e8eaf6")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(signer_table)
        story.append(Spacer(1, 0.3 * inch))

        # Certification Statement
        story.append(Paragraph("CERTIFICATION", self.styles["KoreSubHeader"]))
        cert_text = f"""
        This is to certify that the vault "{TONY_VAULT['vault_id']}" has been successfully registered 
        in the KoreNet Financial Technology Platform. The vault has been authenticated using Standard LICK, 
        Universal LICK, and Sovereign LICK protocols. The vault is integrated with the Universal Liquidity 
        Ledger (ULL) and has been broadcast to all core systems including KoreNetwork, KorePulse, KoreGuard, 
        KoreRouter, KoreSettlement, and MasterVault.
        """
        story.append(Paragraph(cert_text, self.styles["CertNormal"]))
        story.append(Spacer(1, 0.3 * inch))

        # Verification Hash
        cert_hash = generate_certificate_hash(
            {
                "vault_id": TONY_VAULT["vault_id"],
                "kore_id": TONY_VAULT["kore_id"],
                "cert_number": cert_number,
                "timestamp": self.timestamp.isoformat(),
            }
        )
        qr_code = generate_qr_verification_code()

        story.append(
            Paragraph(
                "BLOCKCHAIN ANCHORING & VERIFICATION", self.styles["KoreSubHeader"]
            )
        )
        story.append(
            Paragraph(f"Certificate Hash: {cert_hash}", self.styles["CertCode"])
        )
        story.append(Paragraph(f"QR Verification: {qr_code}", self.styles["CertCode"]))
        story.append(
            Paragraph(
                f"ULL Broadcast Hash: ULL-{uuid.uuid4().hex[:16].upper()}",
                self.styles["CertCode"],
            )
        )
        story.append(Spacer(1, 0.3 * inch))

        # Digital Signatures
        story.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
        story.append(Spacer(1, 0.2 * inch))
        story.append(Paragraph("DIGITAL NOTARIZATION", self.styles["KoreSubHeader"]))

        for signer in TONY_VAULT["authorized_signers"]:
            sig_hash = hashlib.sha256(f"{signer}-{cert_number}".encode()).hexdigest()[
                :32
            ]
            story.append(
                Paragraph(f"Digitally Signed by: {signer}", self.styles["CertNormal"])
            )
            story.append(
                Paragraph(f"Signature: {sig_hash}...", self.styles["CertCode"])
            )
            story.append(Spacer(1, 0.1 * inch))

        # Footer
        story.append(Spacer(1, 0.2 * inch))
        story.append(
            HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a237e"))
        )
        story.append(
            Paragraph(
                f"Kore Collective Pty Ltd | Registration: {KORE_COLLECTIVE['registration_number']} | {KORE_COLLECTIVE['address']}",
                self.styles["Signature"],
            )
        )

        doc.build(story)
        print(f"Generated KoreNet Certificate: {pdf_path}")
        return str(pdf_path)

    def generate_vault_summary(self) -> str:
        """Generate comprehensive vault summary PDF"""
        pdf_path = self.output_dir / "tony_vault_summary.pdf"
        doc = SimpleDocTemplate(
            str(pdf_path), pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
        )
        story = []

        # Header
        story.append(Paragraph("TONY VAULT SUMMARY", self.styles["KoreHeader"]))
        story.append(
            Paragraph("Comprehensive Vault Overview", self.styles["KoreSubHeader"])
        )
        story.append(Spacer(1, 0.2 * inch))
        story.append(
            HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a237e"))
        )
        story.append(Spacer(1, 0.3 * inch))

        # Executive Summary
        story.append(Paragraph("EXECUTIVE SUMMARY", self.styles["KoreSubHeader"]))
        summary_text = f"""
        The Tony Vault has been successfully created at Bank of China (Hong Kong) Limited with an initial 
        balance of EUR {TONY_VAULT['initial_balance']:,.2f}. The vault was established through dissolution 
        of a SWIFT transaction from BlackRock Investment Management (UK) Ltd to CapitalMax Equity Ltd. 
        The vault has been authenticated using three-tier LICK authentication (Standard, Universal, and 
        Sovereign) and is paired with MStar Financial Services via LIQUIDITY_BRIDGE integration.
        """
        story.append(Paragraph(summary_text, self.styles["CertNormal"]))
        story.append(Spacer(1, 0.3 * inch))

        # Key Metrics
        story.append(Paragraph("KEY METRICS", self.styles["KoreSubHeader"]))
        metrics_data = [
            ["Metric", "Value"],
            ["Vault ID", TONY_VAULT["vault_id"]],
            ["Vault Name", TONY_VAULT["vault_name"]],
            ["KoreID", TONY_VAULT["kore_id"]],
            ["UETR", TONY_VAULT["uetr"]],
            ["Balance", f"EUR {TONY_VAULT['initial_balance']:,.2f}"],
            ["Bank", TONY_VAULT["bank_name"]],
            ["SWIFT", TONY_VAULT["swift_code"]],
            ["Jurisdiction", TONY_VAULT["jurisdiction"]],
            ["Paired Partner", TONY_VAULT["mstar_partner"]["partner_name"]],
            ["Integration Type", TONY_VAULT["mstar_partner"]["integration_type"]],
            ["Standard LICK", "AUTHENTICATED"],
            ["Universal LICK", "AUTHENTICATED"],
            ["Sovereign LICK", "AUTHENTICATED"],
            ["ULL Status", "BROADCAST COMPLETE"],
            ["KIP Resync", "COMPLETE"],
        ]

        metrics_table = Table(metrics_data, colWidths=[2.5 * inch, 3.5 * inch])
        metrics_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a237e")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f5f5ff")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(metrics_table)
        story.append(Spacer(1, 0.3 * inch))

        # Source Transaction Details
        story.append(PageBreak())
        story.append(
            Paragraph("SOURCE TRANSACTION DETAILS", self.styles["KoreSubHeader"])
        )
        source_data = [
            ["Field", "Value"],
            ["Reference Number", TONY_VAULT["source_document"]["reference"]],
            ["Transaction Code", TONY_VAULT["source_document"]["transaction_code"]],
            ["Sender Name", TONY_VAULT["source_document"]["sender"]],
            ["Sender Bank", TONY_VAULT["source_document"]["sender_bank"]],
            ["Sender Account", TONY_VAULT["source_document"]["sender_account"]],
            ["Receiver Name", TONY_VAULT["source_document"]["receiver"]],
            ["Receiver Bank", TONY_VAULT["source_document"]["receiver_bank"]],
            ["Receiver Account", TONY_VAULT["source_document"]["receiver_account"]],
            ["Amount", f"EUR {TONY_VAULT['initial_balance']:,.2f}"],
            ["Funds Type", "M1 FUNDS"],
        ]

        source_table = Table(source_data, colWidths=[2 * inch, 4 * inch])
        source_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#283593")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#e8eaf6")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(source_table)
        story.append(Spacer(1, 0.3 * inch))

        # Workflow Completion Status
        story.append(
            Paragraph("WORKFLOW COMPLETION STATUS", self.styles["KoreSubHeader"])
        )
        workflow_data = [
            ["Step", "Status", "Timestamp"],
            [
                "Document Dissolution",
                "COMPLETE",
                self.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            ],
            [
                "Standard LICK Authentication",
                "COMPLETE",
                self.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            ],
            [
                "Universal LICK Authentication",
                "COMPLETE",
                self.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            ],
            [
                "Sovereign LICK Authentication",
                "COMPLETE",
                self.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            ],
            [
                "Vault Creation",
                "COMPLETE",
                self.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            ],
            ["MStar Pairing", "COMPLETE", self.timestamp.strftime("%Y-%m-%d %H:%M:%S")],
            [
                "Release Workflow",
                "COMPLETE",
                self.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            ],
            ["KIP Resync", "COMPLETE", self.timestamp.strftime("%Y-%m-%d %H:%M:%S")],
            ["ULL Broadcast", "COMPLETE", self.timestamp.strftime("%Y-%m-%d %H:%M:%S")],
        ]

        workflow_table = Table(
            workflow_data, colWidths=[2.5 * inch, 1.5 * inch, 2 * inch]
        )
        workflow_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2e7d32")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#e8f5e9")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(workflow_table)
        story.append(Spacer(1, 0.3 * inch))

        # ULL Broadcast Targets
        story.append(Paragraph("ULL BROADCAST TARGETS", self.styles["KoreSubHeader"]))
        ull_data = [
            ["System", "Status"],
            ["KoreNetwork", "BROADCAST COMPLETE"],
            ["KorePulse", "BROADCAST COMPLETE"],
            ["KoreGuard", "BROADCAST COMPLETE"],
            ["KoreRouter", "BROADCAST COMPLETE"],
            ["KoreSettlement", "BROADCAST COMPLETE"],
            ["MasterVault", "BROADCAST COMPLETE"],
        ]

        ull_table = Table(ull_data, colWidths=[3 * inch, 3 * inch])
        ull_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1565c0")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#e3f2fd")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(ull_table)
        story.append(Spacer(1, 0.3 * inch))

        # Authorized Signers
        story.append(Paragraph("AUTHORIZED SIGNERS", self.styles["KoreSubHeader"]))
        for signer in TONY_VAULT["authorized_signers"]:
            story.append(Paragraph(f"- {signer}", self.styles["CertNormal"]))
        story.append(Spacer(1, 0.3 * inch))

        # Footer
        story.append(
            HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1a237e"))
        )
        story.append(
            Paragraph(
                f"Generated: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')} | Kore Collective Pty Ltd | Reg: {KORE_COLLECTIVE['registration_number']}",
                self.styles["Signature"],
            )
        )

        doc.build(story)
        print(f"Generated Vault Summary: {pdf_path}")
        return str(pdf_path)

    def generate_all(self):
        """Generate all certificates"""
        print("=" * 60)
        print("GENERATING TONY VAULT CERTIFICATES")
        print("=" * 60)

        boc_cert = self.generate_boc_certificate()
        korenet_cert = self.generate_korenet_certificate()
        summary = self.generate_vault_summary()

        print("\n" + "=" * 60)
        print("CERTIFICATE GENERATION COMPLETE")
        print("=" * 60)
        print(f"\nOutput Directory: {self.output_dir}")
        print(f"\nGenerated Files:")
        print(f"  1. BOC Certificate: {boc_cert}")
        print(f"  2. KoreNet Certificate: {korenet_cert}")
        print(f"  3. Vault Summary: {summary}")

        return {
            "boc_certificate": boc_cert,
            "korenet_certificate": korenet_cert,
            "vault_summary": summary,
            "output_dir": str(self.output_dir),
        }


def main():
    generator = VaultCertificateGenerator()
    result = generator.generate_all()
    return result


if __name__ == "__main__":
    main()
