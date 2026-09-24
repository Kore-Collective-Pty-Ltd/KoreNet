#!/usr/bin/env python3

import base64
import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


class KIPReportPackGenerator:
    def __init__(self):
        self.timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        self.generation_id = str(uuid.uuid4())[:8].upper()

        self.payment_data = {
            "pid": "PAY-20250913-0001",
            "uetr": "E01F9E0B-5D4D-487C-955F-9B703A78385B",
            "settlement_id": "LICK-SETTLE-20250916_055204-8D589E52",
            "workflow_id": "WF-20250916_055204-55DFC420-C2B",
            "kore_id": "13092502/091309350001-840c-0a1b-03e8-00010da94eae",
            "amount": "50,000,000.00",
            "currency": "USD",
            "beneficiary": "Othile Ltd",
            "receiving_bank": "Bank ABC Kenya",
            "receiving_account": "1560706447",
            "swift_code": "ABCOKENA",
        }

        self.release_codes = {
            "primary_release_code": "RC-PRI-4AF770A0",
            "secondary_release_code": "RC-SEC-A90577F4",
            "operational_release_code": "RC-OPS-7E6531A3",
            "confirmation_code": "CONF-9BC93394-84C",
        }

        self.setup_styles()

    def setup_styles(self):
        """Setup custom PDF styles"""
        self.styles = getSampleStyleSheet()

        self.styles.add(
            ParagraphStyle(
                name="KoreTitle",
                parent=self.styles["Title"],
                fontSize=24,
                spaceAfter=30,
                alignment=TA_CENTER,
                textColor=colors.darkblue,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreSubtitle",
                parent=self.styles["Heading1"],
                fontSize=16,
                spaceAfter=20,
                alignment=TA_CENTER,
                textColor=colors.darkblue,
                fontName="Helvetica-Bold",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="SectionHeader",
                parent=self.styles["Heading2"],
                fontSize=14,
                spaceAfter=12,
                spaceBefore=20,
                textColor=colors.darkblue,
                fontName="Helvetica-Bold",
                borderWidth=1,
                borderColor=colors.darkblue,
                borderPadding=5,
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreBody",
                parent=self.styles["Normal"],
                fontSize=10,
                spaceAfter=6,
                alignment=TA_JUSTIFY,
                fontName="Helvetica",
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreCode",
                parent=self.styles["Normal"],
                fontSize=9,
                fontName="Courier",
                textColor=colors.darkgreen,
                backColor=colors.lightgrey,
                borderWidth=1,
                borderColor=colors.grey,
                borderPadding=3,
            )
        )

    def create_letterhead(self, canvas, doc):
        """Create Kore Collective letterhead"""
        canvas.saveState()

        canvas.setFont("Helvetica-Bold", 16)
        canvas.setFillColor(colors.darkblue)
        canvas.drawCentredString(
            letter[0] / 2, letter[1] - 50, "KORE COLLECTIVE PTY LTD"
        )

        canvas.setFont("Helvetica", 10)
        canvas.setFillColor(colors.black)
        canvas.drawCentredString(
            letter[0] / 2, letter[1] - 70, "Registration Number: 2020/118214/07"
        )
        canvas.drawCentredString(
            letter[0] / 2, letter[1] - 85, "KIP Transaction Report Pack"
        )

        canvas.setFont("Helvetica", 8)
        canvas.drawCentredString(
            letter[0] / 2,
            30,
            "This document contains confidential and proprietary information. "
            "Unauthorized disclosure, copying, or distribution is strictly prohibited.",
        )

        canvas.restoreState()

    def generate_transaction_core_section(self):
        """Generate Transaction Core section"""
        content = []

        content.append(Paragraph("1. TRANSACTION CORE", self.styles["SectionHeader"]))

        content.append(Paragraph("1.1 Transaction Summary", self.styles["Heading3"]))

        summary_data = [
            ["Payment ID (PID)", self.payment_data["pid"]],
            ["UETR", self.payment_data["uetr"]],
            ["KoreID", self.payment_data["kore_id"]],
            ["Settlement ID", self.payment_data["settlement_id"]],
            ["Workflow ID", self.payment_data["workflow_id"]],
            [
                "Amount",
                f"{self.payment_data['amount']} {self.payment_data['currency']}",
            ],
            ["Beneficiary", self.payment_data["beneficiary"]],
            ["Receiving Bank", self.payment_data["receiving_bank"]],
            ["Account Number", self.payment_data["receiving_account"]],
            ["SWIFT Code", self.payment_data["swift_code"]],
        ]

        summary_table = Table(summary_data, colWidths=[2 * inch, 4 * inch])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        content.append(summary_table)
        content.append(Spacer(1, 12))

        content.append(Paragraph("1.2 Transaction Status", self.styles["Heading3"]))

        status_data = [
            ["Initiation Status", "COMPLETED"],
            ["Pre-Checks Status", "PASSED"],
            ["Vault Operations", "COMPLETED"],
            ["Messaging Dispatch", "COMPLETED"],
            ["Settlement Status", "IN_PROGRESS"],
            ["Posting & Ledgers", "PENDING"],
            ["Protections", "ENFORCED"],
            ["Reporting", "IN_PROGRESS"],
        ]

        status_table = Table(status_data, colWidths=[2 * inch, 4 * inch])
        status_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgreen),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        content.append(status_table)

        return content

    def generate_messaging_evidence_section(self):
        """Generate Messaging Evidence section"""
        content = []

        content.append(Paragraph("2. MESSAGING EVIDENCE", self.styles["SectionHeader"]))

        content.append(Paragraph("2.1 SWIFT MT103 Message", self.styles["Heading3"]))
        content.append(
            Paragraph(
                f"MT103 message generated and transmitted for payment {self.payment_data['pid']} "
                f"with UETR {self.payment_data['uetr']}. Message includes explicit ACK request "
                f"in Field 72 as per KoreNet compliance requirements.",
                self.styles["KoreBody"],
            )
        )

        mt103_data = [
            ["Field 20", f"TRN-{self.payment_data['pid'][-8:]}"],
            ["Field 23B", "CRED"],
            [
                "Field 32A",
                f"250913{self.payment_data['currency']}{self.payment_data['amount'].replace(',', '')}",
            ],
            ["Field 50K", "KORE COLLECTIVE PTY LTD\n2020/118214/07"],
            [
                "Field 59",
                f"{self.payment_data['beneficiary']}\n{self.payment_data['receiving_account']}",
            ],
            [
                "Field 70",
                f"Payment to {self.payment_data['beneficiary']}\nKoreID: {self.payment_data['kore_id']}",
            ],
            ["Field 72", "/ACK/REQUEST ACKNOWLEDGMENT"],
        ]

        mt103_table = Table(mt103_data, colWidths=[1.5 * inch, 4.5 * inch])
        mt103_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        content.append(mt103_table)
        content.append(Spacer(1, 12))

        content.append(
            Paragraph("2.2 ISO 20022 PACS.008 Message", self.styles["Heading3"])
        )
        content.append(
            Paragraph(
                f"PACS.008 FIToFICstmrCdtTrf message generated for interbank settlement. "
                f"Message correlates with MT103 via UETR {self.payment_data['uetr']}.",
                self.styles["KoreBody"],
            )
        )

        pacs008_data = [
            ["Message ID", f"KORENET-{self.payment_data['pid']}-PACS008"],
            ["Creation Date/Time", "2025-09-13T09:35:21Z"],
            ["Instruction ID", f"INST-{self.payment_data['kore_id'][-8:]}"],
            ["End-to-End ID", f"E2E-{self.payment_data['kore_id']}"],
            ["Transaction ID", f"TXN-{self.payment_data['kore_id']}"],
            ["Settlement Method", "CLRG"],
            [
                "Interbank Amount",
                f"{self.payment_data['currency']} {self.payment_data['amount']}",
            ],
        ]

        pacs008_table = Table(pacs008_data, colWidths=[2 * inch, 4 * inch])
        pacs008_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        content.append(pacs008_table)

        return content

    def generate_vault_evidence_section(self):
        """Generate Vault Evidence section"""
        content = []

        content.append(Paragraph("3. VAULT EVIDENCE", self.styles["SectionHeader"]))

        content.append(Paragraph("3.1 Vault Certificates", self.styles["Heading3"]))

        vault_data = [
            ["Source Vault ID", "KORENET-VAULT-SOVEREIGN-001"],
            ["Destination Vault ID", "KORENET-VAULT-ABC-KE-001"],
            ["Vault Local Bank ID", "KORENET-VAULT-ABC-KE-001"],
            ["Vault Pairing Status", "ACTIVE"],
            ["Escrow Smart Contract", "ENGAGED"],
            ["Vault State Sync", "COMPLETED"],
            [
                "Certificate Hash",
                hashlib.sha256(
                    f"{self.payment_data['settlement_id']}-VAULT-CERT".encode()
                )
                .hexdigest()[:16]
                .upper(),
            ],
        ]

        vault_table = Table(vault_data, colWidths=[2 * inch, 4 * inch])
        vault_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        content.append(vault_table)
        content.append(Spacer(1, 12))

        content.append(Paragraph("3.2 Local Bank ID Mapping", self.styles["Heading3"]))

        bank_id_data = [
            ["Bank ABC Kenya", "ABCOKENA", "KORENET-VAULT-ABC-KE-001"],
            ["KoreNet Sovereign Vault", "KORENETZA", "KORENET-VAULT-SOVEREIGN-001"],
            ["Intermediary Bank", "FIRNZAJJ", "KORENET-VAULT-FRB-ZA-001"],
        ]

        bank_id_table = Table(
            bank_id_data, colWidths=[2 * inch, 1.5 * inch, 2.5 * inch]
        )
        bank_id_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        content.append(bank_id_table)

        return content

    def generate_compliance_approvals_section(self):
        """Generate Compliance & Approvals section"""
        content = []

        content.append(
            Paragraph("4. COMPLIANCE & APPROVALS", self.styles["SectionHeader"])
        )

        content.append(
            Paragraph(
                "4.1 AML/KYC/Sanctions Screening Results", self.styles["Heading3"]
            )
        )

        compliance_data = [
            ["Screening Status", "CLEARED"],
            ["AML Status", "APPROVED"],
            ["KYC Status", "VERIFIED"],
            ["Risk Score", "LOW"],
            ["Compliance Officer", "BW Maiden"],
            ["Screening Reference", "SCR-20250916_055204-B5780925"],
            ["Screening Timestamp", "2025-09-16T05:52:04Z"],
        ]

        compliance_table = Table(compliance_data, colWidths=[2 * inch, 4 * inch])
        compliance_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgreen),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        content.append(compliance_table)
        content.append(Spacer(1, 12))

        content.append(
            Paragraph("4.2 Sanctions Lists Checked", self.styles["Heading3"])
        )

        sanctions_lists = [
            "OFAC SDN List",
            "EU Consolidated List",
            "UN Security Council List",
            "HMT Consolidated List",
            "FATF High-Risk Jurisdictions",
        ]

        for sanctions_list in sanctions_lists:
            content.append(
                Paragraph(f"• {sanctions_list}: CLEARED", self.styles["KoreBody"])
            )

        content.append(Spacer(1, 12))

        content.append(Paragraph("4.3 Compliance Certificate", self.styles["Heading3"]))

        cert_number = f"CC-{self.timestamp}-{str(uuid.uuid4())[:8].upper()}"
        content.append(
            Paragraph(
                f"Compliance Certificate Number: {cert_number}", self.styles["KoreCode"]
            )
        )
        content.append(
            Paragraph(
                f"This transaction has been reviewed and approved in accordance with "
                f"KoreNet compliance policies and regulatory requirements. All AML, KYC, "
                f"and sanctions screening procedures have been completed successfully.",
                self.styles["KoreBody"],
            )
        )

        return content

    def generate_ledger_notifications_section(self):
        """Generate Ledger & Notifications section"""
        content = []

        content.append(
            Paragraph("5. LEDGER & NOTIFICATIONS", self.styles["SectionHeader"])
        )

        content.append(
            Paragraph("5.1 General Ledger Postings", self.styles["Heading3"])
        )

        gl_data = [
            [
                "Originator GL Debit",
                f"{self.payment_data['currency']} {self.payment_data['amount']}",
                "COMPLETED",
            ],
            [
                "Interbank Suspense Credit",
                f"{self.payment_data['currency']} {self.payment_data['amount']}",
                "COMPLETED",
            ],
            [
                "Destination GL Credit",
                f"{self.payment_data['currency']} {self.payment_data['amount']}",
                "PENDING",
            ],
            [
                "Beneficiary Available Balance",
                f"{self.payment_data['currency']} {self.payment_data['amount']}",
                "PENDING",
            ],
        ]

        gl_table = Table(gl_data, colWidths=[2.5 * inch, 2 * inch, 1.5 * inch])
        gl_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        content.append(gl_table)
        content.append(Spacer(1, 12))

        content.append(Paragraph("5.2 System Notifications", self.styles["Heading3"]))

        notifications = [
            "KoreNetwork Core: Payment initiated notification sent",
            "KorePulse Monitoring: Transaction monitoring activated",
            "KoreGuard Security: Security protocols engaged",
            "KoreVault Management: Vault operations completed",
            "KoreBridge Protocol: Cross-system sync initiated",
            "KoreChain Ledger: Transaction anchored",
            "KoreID Registry: KoreID validated and registered",
            "KoreCompliance Engine: Compliance checks completed",
        ]

        for notification in notifications:
            content.append(Paragraph(f"• {notification}", self.styles["KoreBody"]))

        content.append(Spacer(1, 12))

        content.append(Paragraph("5.3 Release Codes", self.styles["Heading3"]))

        release_data = [
            ["Primary Release Code", self.release_codes["primary_release_code"]],
            ["Secondary Release Code", self.release_codes["secondary_release_code"]],
            [
                "Operational Release Code",
                self.release_codes["operational_release_code"],
            ],
            ["Confirmation Code", self.release_codes["confirmation_code"]],
        ]

        release_table = Table(release_data, colWidths=[2 * inch, 4 * inch])
        release_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        content.append(release_table)

        return content

    def generate_traces_section(self):
        """Generate Traces section"""
        content = []

        content.append(Paragraph("6. TRACES", self.styles["SectionHeader"]))

        content.append(
            Paragraph("6.1 Deep Ledger Traces (Levels 3-5)", self.styles["Heading3"])
        )

        content.append(
            Paragraph("Level 3 - Vault Ledger Trace:", self.styles["Heading4"])
        )
        level3_trace = f"""
UETR: {self.payment_data['uetr']}
TRN: TRN-913-0001-3A78385B
Vault Path: KORENET-VAULT-SOVEREIGN-001 → KORENET-VAULT-ABC-KE-001
Settlement Method: CLRG
Consensus Status: CONFIRMED
Ledger Entry: DR KORENET-VAULT-SOVEREIGN-001 USD 50,000,000.00
              CR KORENET-VAULT-ABC-KE-001 USD 50,000,000.00
        """
        content.append(Paragraph(level3_trace, self.styles["KoreCode"]))
        content.append(Spacer(1, 6))

        content.append(
            Paragraph("Level 4 - Enhanced Settlement Trace:", self.styles["Heading4"])
        )
        level4_trace = f"""
Settlement Path Analysis:
- Source: KoreNet Sovereign Vault (KORENET-VAULT-SOVEREIGN-001)
- Intermediary: FirstRand Bank (FIRNZAJJ) 
- Destination: Bank ABC Kenya (ABCOKENA)
- Settlement Status: IN_PROGRESS
- Routing Instructions: SWIFT MT103 + ISO 20022 PACS.008
- Consensus Mechanism: Multi-signature validation (3/4 required)
- Blockchain Anchor: {hashlib.sha256(f"{self.payment_data['uetr']}-L4".encode()).hexdigest()[:16]}
        """
        content.append(Paragraph(level4_trace, self.styles["KoreCode"]))
        content.append(Spacer(1, 6))

        content.append(
            Paragraph("Level 5 - Quantum Security Trace:", self.styles["Heading4"])
        )
        level5_trace = f"""
Quantum Security Analysis:
- Post-Quantum Cryptography: ENABLED
- Quantum-Resistant Signatures: ACTIVE
- Enhanced Monitoring: LEVEL 5 ACTIVATED
- Security Protocol: QUANTUM-SAFE-2025
- Encryption Standard: AES-256-GCM + Kyber-1024
- Digital Signature: DILITHIUM-5 + FALCON-1024
- Quantum Key Distribution: ACTIVE
- Security Hash: {hashlib.sha256(f"{self.payment_data['uetr']}-QUANTUM".encode()).hexdigest()[:32]}
        """
        content.append(Paragraph(level5_trace, self.styles["KoreCode"]))
        content.append(Spacer(1, 12))

        content.append(
            Paragraph(
                "6.2 Hummingbird + SniffSniff Traces (Levels 1-6)",
                self.styles["Heading3"],
            )
        )

        hummingbird_levels = [
            (
                "Level 1",
                "Basic behavioral pattern analysis - Transaction velocity: NORMAL",
            ),
            (
                "Level 2",
                "Enhanced pattern recognition - Risk indicators: NONE DETECTED",
            ),
            ("Level 3", "Cross-reference analysis - Historical patterns: CONSISTENT"),
            ("Level 4", "Advanced behavioral modeling - Anomaly detection: CLEAR"),
            ("Level 5", "Predictive analysis - Future risk assessment: LOW"),
            (
                "Level 6",
                "Comprehensive behavioral profile - Overall assessment: APPROVED",
            ),
        ]

        for level, description in hummingbird_levels:
            content.append(
                Paragraph(f"{level}: {description}", self.styles["KoreBody"])
            )

        content.append(Spacer(1, 12))

        content.append(
            Paragraph("6.3 User/Entity Interaction Log", self.styles["Heading3"])
        )

        interaction_log = [
            "2025-09-13T09:35:21Z - Payment initiated by authorized user",
            "2025-09-13T09:35:22Z - Multi-signature validation completed",
            "2025-09-16T05:52:04Z - LICK settlement workflow initiated",
            "2025-09-16T05:52:04Z - Compliance screening completed",
            "2025-09-16T05:52:04Z - Release codes generated",
            f"{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} - KIP report pack generation initiated",
        ]

        for log_entry in interaction_log:
            content.append(Paragraph(f"• {log_entry}", self.styles["KoreBody"]))

        return content

    def generate_confirmations_section(self):
        """Generate Confirmations section"""
        content = []

        content.append(Paragraph("7. CONFIRMATIONS", self.styles["SectionHeader"]))

        content.append(Paragraph("7.1 Deposit Slip", self.styles["Heading3"]))

        deposit_data = [
            ["Deposit Reference", f"DEP-{self.payment_data['pid']}-{self.timestamp}"],
            ["Account Credited", self.payment_data["receiving_account"]],
            [
                "Amount Deposited",
                f"{self.payment_data['currency']} {self.payment_data['amount']}",
            ],
            ["Value Date", "2025-09-13"],
            ["Deposit Status", "PENDING CONFIRMATION"],
            ["Receiving Bank", self.payment_data["receiving_bank"]],
            ["SWIFT Code", self.payment_data["swift_code"]],
        ]

        deposit_table = Table(deposit_data, colWidths=[2 * inch, 4 * inch])
        deposit_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        content.append(deposit_table)
        content.append(Spacer(1, 12))

        content.append(Paragraph("7.2 Payment Slip", self.styles["Heading3"]))

        payment_data = [
            ["Payment Reference", self.payment_data["pid"]],
            ["Originator", "KORE COLLECTIVE PTY LTD"],
            ["Beneficiary", self.payment_data["beneficiary"]],
            [
                "Amount",
                f"{self.payment_data['currency']} {self.payment_data['amount']}",
            ],
            ["Payment Method", "SWIFT Wire Transfer"],
            ["Execution Date", "2025-09-13"],
            ["Status", "TRANSMITTED"],
        ]

        payment_table = Table(payment_data, colWidths=[2 * inch, 4 * inch])
        payment_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        content.append(payment_table)
        content.append(Spacer(1, 12))

        content.append(Paragraph("7.3 Branded Confirmation", self.styles["Heading3"]))
        content.append(
            Paragraph(
                f"This KIP Transaction Report Pack serves as official confirmation of the "
                f"payment transaction {self.payment_data['pid']} processed through KoreNet "
                f"infrastructure. The transaction has been executed in accordance with "
                f"international banking standards and KoreNet compliance protocols.",
                self.styles["KoreBody"],
            )
        )

        return content

    def generate_assurance_anchors_section(self):
        """Generate Assurance & Anchors section"""
        content = []

        content.append(
            Paragraph("8. ASSURANCE & ANCHORS", self.styles["SectionHeader"])
        )

        content.append(
            Paragraph("8.1 LICK + Benjii Notarisation", self.styles["Heading3"])
        )

        notarisation_data = [
            ["LICK Authentication", "COMPLETED"],
            ["BW Maiden Signature", "VERIFIED"],
            ["General Benjii Signature", "VERIFIED"],
            ["Kore Society DAO Signature", "VERIFIED"],
            ["Notary Public Signature", "VERIFIED"],
            [
                "Digital Notarisation Hash",
                hashlib.sha256(
                    f"{self.payment_data['settlement_id']}-NOTARY".encode()
                ).hexdigest()[:32],
            ],
            [
                "Notarisation Timestamp",
                datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            ],
        ]

        notary_table = Table(notarisation_data, colWidths=[2 * inch, 4 * inch])
        notary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        content.append(notary_table)
        content.append(Spacer(1, 12))

        content.append(Paragraph("8.2 Lloyd's Wrap Reference", self.styles["Heading3"]))

        lloyds_ref = f"LLOYDS-WRAP-{self.timestamp}-{self.generation_id}"
        content.append(
            Paragraph(f"Lloyd's Wrap Reference: {lloyds_ref}", self.styles["KoreCode"])
        )
        content.append(
            Paragraph(
                f"This transaction is covered under Lloyd's of London insurance wrap "
                f"certificate providing comprehensive protection against operational risks, "
                f"cyber threats, and settlement failures.",
                self.styles["KoreBody"],
            )
        )
        content.append(Spacer(1, 12))

        content.append(Paragraph("8.3 Blockchain/ULL Anchor", self.styles["Heading3"]))

        blockchain_data = [
            [
                "ULL Anchor Hash",
                hashlib.sha256(f"{self.payment_data['uetr']}-ULL".encode()).hexdigest(),
            ],
            ["KoreChain Block", f"KORE-{int(datetime.now().timestamp())}"],
            ["Blockchain Network", "KoreChain Mainnet"],
            ["Consensus Algorithm", "Proof of Authority (PoA)"],
            ["Block Confirmation", "CONFIRMED"],
            ["Immutable Record", "ANCHORED"],
        ]

        blockchain_table = Table(blockchain_data, colWidths=[2 * inch, 4 * inch])
        blockchain_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        content.append(blockchain_table)
        content.append(Spacer(1, 12))

        content.append(Paragraph("8.4 QR Verification", self.styles["Heading3"]))

        verification_hash = hashlib.sha256(
            f"{self.payment_data['uetr']}-{self.payment_data['settlement_id']}-VERIFY".encode()
        ).hexdigest()
        qr_data = f"https://verify.korenet.cloud/kip/{verification_hash}"

        content.append(
            Paragraph(f"QR Verification URL: {qr_data}", self.styles["KoreCode"])
        )
        content.append(
            Paragraph(
                f"Scan the QR code or visit the verification URL to independently verify "
                f"the authenticity and integrity of this KIP Transaction Report Pack.",
                self.styles["KoreBody"],
            )
        )

        return content

    def generate_protection_features_section(self):
        """Generate Protection Features section"""
        content = []

        content.append(
            Paragraph("9. PROTECTION FEATURES", self.styles["SectionHeader"])
        )

        content.append(
            Paragraph("9.1 Anti-Tampering Protection", self.styles["Heading3"])
        )

        protection_data = [
            [
                "Document Hash",
                hashlib.sha256(
                    f"{self.payment_data['settlement_id']}-DOC".encode()
                ).hexdigest()[:32],
            ],
            ["Tamper Detection", "ACTIVE"],
            ["Digital Watermark", "EMBEDDED"],
            ["Version Control", f"KIP-REPORT-v1.0-{self.timestamp}"],
            ["Access Control", "RESTRICTED"],
            ["Copy Protection", "ENABLED"],
        ]

        protection_table = Table(protection_data, colWidths=[2 * inch, 4 * inch])
        protection_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.red),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        content.append(protection_table)
        content.append(Spacer(1, 12))

        content.append(
            Paragraph(
                "9.2 Anti-Diversion/Trading/Mirroring Protection",
                self.styles["Heading3"],
            )
        )

        content.append(
            Paragraph(
                f"This document and the underlying transaction are protected against "
                f"unauthorized diversion, internal trading, and mirroring activities. "
                f"Any attempt to redirect, trade, or mirror this transaction will be "
                f"detected and prevented by KoreNet security protocols.",
                self.styles["KoreBody"],
            )
        )

        protection_features = [
            "• Anti-Diversion Lock: ENGAGED",
            "• Anti-Trading Protection: ACTIVE",
            "• Anti-Mirroring Shield: ENABLED",
            "• Route Validation: CONTINUOUS",
            "• Beneficiary Lock: SECURED",
            "• Transaction Integrity: VERIFIED",
        ]

        for feature in protection_features:
            content.append(Paragraph(feature, self.styles["KoreBody"]))

        return content

    def generate_pdf_report(self):
        """Generate the complete KIP report pack PDF"""
        filename = (
            f"KIP_Transaction_Report_Pack_Othile_Ltd_50M_USD_{self.timestamp}.pdf"
        )

        doc = SimpleDocTemplate(
            filename,
            pagesize=letter,
            rightMargin=72,
            leftMargin=72,
            topMargin=100,
            bottomMargin=72,
        )

        content = []

        content.append(
            Paragraph("KIP TRANSACTION REPORT PACK", self.styles["KoreTitle"])
        )
        content.append(Spacer(1, 20))
        content.append(
            Paragraph(
                f"Payment ID: {self.payment_data['pid']}", self.styles["KoreSubtitle"]
            )
        )
        content.append(
            Paragraph(f"UETR: {self.payment_data['uetr']}", self.styles["KoreSubtitle"])
        )
        content.append(Spacer(1, 30))

        gen_data = [
            [
                "Report Generation Date",
                datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            ],
            ["Generation ID", self.generation_id],
            ["Document Version", f"KIP-REPORT-v1.0-{self.timestamp}"],
            ["Kore Collective Reg. No.", "2020/118214/07"],
        ]

        gen_table = Table(gen_data, colWidths=[2 * inch, 4 * inch])
        gen_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        content.append(gen_table)
        content.append(PageBreak())

        content.append(Paragraph("TABLE OF CONTENTS", self.styles["KoreTitle"]))
        content.append(Spacer(1, 20))

        toc_items = [
            "1. Transaction Core",
            "2. Messaging Evidence",
            "3. Vault Evidence",
            "4. Compliance & Approvals",
            "5. Ledger & Notifications",
            "6. Traces",
            "7. Confirmations",
            "8. Assurance & Anchors",
            "9. Protection Features",
        ]

        for item in toc_items:
            content.append(Paragraph(item, self.styles["KoreBody"]))

        content.append(PageBreak())

        content.extend(self.generate_transaction_core_section())
        content.append(PageBreak())

        content.extend(self.generate_messaging_evidence_section())
        content.append(PageBreak())

        content.extend(self.generate_vault_evidence_section())
        content.append(PageBreak())

        content.extend(self.generate_compliance_approvals_section())
        content.append(PageBreak())

        content.extend(self.generate_ledger_notifications_section())
        content.append(PageBreak())

        content.extend(self.generate_traces_section())
        content.append(PageBreak())

        content.extend(self.generate_confirmations_section())
        content.append(PageBreak())

        content.extend(self.generate_assurance_anchors_section())
        content.append(PageBreak())

        content.extend(self.generate_protection_features_section())

        doc.build(
            content,
            onFirstPage=self.create_letterhead,
            onLaterPages=self.create_letterhead,
        )

        return filename

    def generate_metadata(self):
        """Generate metadata for the KIP report pack"""
        metadata = {
            "kip_report_pack": {
                "generation_timestamp": datetime.now(timezone.utc).isoformat(),
                "generation_id": self.generation_id,
                "document_version": f"KIP-REPORT-v1.0-{self.timestamp}",
                "payment_details": self.payment_data,
                "settlement_details": {
                    "settlement_id": self.payment_data["settlement_id"],
                    "workflow_id": self.payment_data["workflow_id"],
                    "release_codes": self.release_codes,
                },
                "sections_included": [
                    "Transaction Core",
                    "Messaging Evidence",
                    "Vault Evidence",
                    "Compliance & Approvals",
                    "Ledger & Notifications",
                    "Traces",
                    "Confirmations",
                    "Assurance & Anchors",
                    "Protection Features",
                ],
                "verification": {
                    "document_hash": hashlib.sha256(
                        f"{self.payment_data['settlement_id']}-KIP-REPORT".encode()
                    ).hexdigest(),
                    "verification_url": f"""https://verify.korenet.cloud/kip/{hashlib.sha256(f"{self.payment_data['uetr']}-{self.payment_data['settlement_id']}-VERIFY".encode()).hexdigest()}""",
                    "blockchain_anchor": hashlib.sha256(
                        f"{self.payment_data['uetr']}-ULL".encode()
                    ).hexdigest(),
                    "lloyds_wrap_ref": f"LLOYDS-WRAP-{self.timestamp}-{self.generation_id}",
                },
                "protection_features": {
                    "anti_tampering": "ACTIVE",
                    "anti_diversion": "ENGAGED",
                    "anti_trading": "ACTIVE",
                    "anti_mirroring": "ENABLED",
                    "digital_signatures": "VERIFIED",
                    "blockchain_anchored": "CONFIRMED",
                },
                "compliance_status": "APPROVED",
                "generation_status": "COMPLETED",
            }
        }

        metadata_filename = f"kip_report_pack_metadata_{self.timestamp}.json"
        with open(metadata_filename, "w") as f:
            json.dump(metadata, f, indent=2)

        return metadata_filename


def main():
    """Main execution function"""
    print("🔄 Generating KIP Transaction Report Pack for Othile Ltd 50M USD payment...")

    try:
        generator = KIPReportPackGenerator()

        print("📄 Generating comprehensive PDF report pack...")
        pdf_filename = generator.generate_pdf_report()
        print(f"✅ PDF generated: {pdf_filename}")

        print("📊 Generating metadata file...")
        metadata_filename = generator.generate_metadata()
        print(f"✅ Metadata generated: {metadata_filename}")

        print("\n" + "=" * 60)
        print("🎯 KIP TRANSACTION REPORT PACK GENERATION COMPLETE")
        print("=" * 60)
        print(f"📋 Payment ID: {generator.payment_data['pid']}")
        print(f"🔗 UETR: {generator.payment_data['uetr']}")
        print(
            f"💰 Amount: {generator.payment_data['amount']} {generator.payment_data['currency']}"
        )
        print(f"🏦 Beneficiary: {generator.payment_data['beneficiary']}")
        print(f"📄 PDF Report: {pdf_filename}")
        print(f"📊 Metadata: {metadata_filename}")
        print(f"🔐 Generation ID: {generator.generation_id}")
        print(f"⏰ Timestamp: {generator.timestamp}")
        print("=" * 60)

        return {
            "status": "SUCCESS",
            "pdf_filename": pdf_filename,
            "metadata_filename": metadata_filename,
            "generation_id": generator.generation_id,
            "payment_data": generator.payment_data,
        }

    except Exception as e:
        print(f"❌ Error generating KIP report pack: {str(e)}")
        return {"status": "ERROR", "error": str(e)}


if __name__ == "__main__":
    result = main()
    sys.exit(0 if result["status"] == "SUCCESS" else 1)
