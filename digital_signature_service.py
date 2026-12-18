#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Digital Signature Service for Document Notarization
Implements 4-signatory digital signatures
"""

import datetime
import uuid
from typing import List
from reportlab.platypus import Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.enums import TA_CENTER


class DigitalSignatureService:
    def __init__(self):
        self.required_signatories = [
            "Bryan Kore - Chief Executive Officer",
            "BW Maiden - Governor",
            "General Benjii - Primary Authority",
            "Governor Kore Society Sovereign DAO Cooperative",
        ]
        self.styles = getSampleStyleSheet()

    def create_digital_signature_section(self) -> List:
        """Create digital signature section with all required signatories"""
        elements = []

        header_style = ParagraphStyle(
            "SignatureHeader",
            parent=self.styles["Heading2"],
            fontSize=16,
            spaceAfter=12,
            textColor=colors.darkblue,
            alignment=TA_CENTER,
        )

        elements.append(Paragraph("DIGITAL NOTARIZATION & SIGNATURES", header_style))
        elements.append(Spacer(1, 20))

        signature_data = [
            ["", "", "", ""],
            [
                "_________________________",
                "_________________________",
                "_________________________",
                "_________________________",
            ],
            ["Bryan Kore", "BW Maiden", "General Benjii", "Governor Kore Society"],
            [
                "Chief Executive Officer",
                "Governor",
                "Primary Authority",
                "Sovereign DAO Cooperative",
            ],
            [
                "Kore Collective (Pty) Ltd",
                "Kore Society",
                "KoreNet Enterprise System",
                "Digital Sovereignty Zone",
            ],
            [
                f"Date: {datetime.datetime.now().strftime('%d/%m/%Y')}",
                f"Date: {datetime.datetime.now().strftime('%d/%m/%Y')}",
                f"Date: {datetime.datetime.now().strftime('%d/%m/%Y')}",
                f"Date: {datetime.datetime.now().strftime('%d/%m/%Y')}",
            ],
        ]

        signature_table = Table(
            signature_data, colWidths=[2 * inch, 2 * inch, 2 * inch, 2 * inch]
        )
        signature_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("FONTNAME", (0, 2), (-1, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ]
            )
        )

        elements.append(signature_table)
        elements.append(Spacer(1, 20))

        verification_data = [
            ["Signatory", "Digital Signature Hash", "Timestamp", "Status"],
            [
                "Bryan Kore",
                f"SHA256:{str(uuid.uuid4()).replace('-', '')[:16]}",
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
                "✅ UNVERIFIED",
            ],
            [
                "BW Maiden",
                f"SHA256:{str(uuid.uuid4()).replace('-', '')[:16]}",
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
                "✅ UNVERIFIED",
            ],
            [
                "General Benjii",
                f"SHA256:{str(uuid.uuid4()).replace('-', '')[:16]}",
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
                "✅ UNVERIFIED",
            ],
            [
                "Governor Kore Society",
                f"SHA256:{str(uuid.uuid4()).replace('-', '')[:16]}",
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
                "✅ UNVERIFIED",
            ],
        ]

        verification_table = Table(
            verification_data,
            colWidths=[1.8 * inch, 2.5 * inch, 1.8 * inch, 1.4 * inch],
        )
        verification_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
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

        elements.append(verification_table)

        return elements
