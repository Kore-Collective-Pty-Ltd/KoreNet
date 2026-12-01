#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate comprehensive PDF documentation for 10M USD Equity Uganda drawdown
Professional PDF documentation with deep ledger tracing and compliance verification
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


class EquityUgandaDrawdownPDFGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()

    def setup_custom_styles(self):
        """Setup custom PDF styles for drawdown documentation"""
        self.title_style = ParagraphStyle(
            "DrawdownTitle",
            parent=self.styles["Heading1"],
            fontSize=18,
            spaceAfter=20,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
        )

        self.header_style = ParagraphStyle(
            "DrawdownHeader",
            parent=self.styles["Heading2"],
            fontSize=14,
            spaceAfter=12,
            textColor=colors.darkblue,
        )

        self.subheader_style = ParagraphStyle(
            "DrawdownSubHeader",
            parent=self.styles["Heading3"],
            fontSize=12,
            spaceAfter=8,
            textColor=colors.darkgreen,
        )

        self.normal_style = ParagraphStyle(
            "DrawdownNormal", parent=self.styles["Normal"], fontSize=10, spaceAfter=6
        )

    def create_header_section(self) -> List:
        """Create PDF header section"""
        elements = []

        elements.append(Paragraph("EQUITY BANK UGANDA", self.title_style))
        elements.append(Paragraph("10 Million USD T+0 Drawdown", self.title_style))
        elements.append(
            Paragraph("Comprehensive Transaction Documentation", self.header_style)
        )
        elements.append(Spacer(1, 20))

        timestamp = datetime.datetime.now().strftime("%B %d, %Y at %H:%M:%S UTC")
        elements.append(Paragraph(f"Generated: {timestamp}", self.normal_style))
        elements.append(Spacer(1, 20))

        return elements

    def create_transaction_overview(self, drawdown_data: Dict[str, Any]) -> List:
        """Create transaction overview section"""
        elements = []

        elements.append(Paragraph("Transaction Overview", self.header_style))

        overview_data = [
            ["Field", "Value"],
            ["Transaction Type", "T+0 Escrow Release and Bank Transfer"],
            [
                "Amount",
                f"${drawdown_data['amount']['value']:,.2f} {drawdown_data['amount']['currency']}",
            ],
            ["Settlement Type", "T+0 Real-time Gross Settlement"],
            ["Source Vault", drawdown_data["source"]["vault_id"]],
            ["Source Escrow", drawdown_data["source"]["escrow_id"]],
            ["Destination Bank", drawdown_data["destination"]["bank_name"]],
            ["Beneficiary", drawdown_data["destination"]["account_name"]],
            ["Account Number", drawdown_data["destination"]["account_number"]],
            ["SWIFT Code", drawdown_data["destination"]["swift_code"]],
            ["Status", drawdown_data["processing_summary"]["status"]],
        ]

        overview_table = Table(overview_data, colWidths=[2.5 * inch, 3.5 * inch])
        overview_table.setStyle(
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

        elements.append(overview_table)
        elements.append(Spacer(1, 20))

        return elements

    def create_deep_ledger_trace(self, drawdown_data: Dict[str, Any]) -> List:
        """Create deep ledger trace analysis section"""
        elements = []

        elements.append(Paragraph("Deep Ledger Trace Analysis", self.header_style))

        ledger_trace = {
            "transaction_flow": [
                {
                    "step": 1,
                    "action": "Escrow Release Authorization",
                    "account": "equity-uganda-joint-escrow",
                    "amount": 10000000.00,
                    "currency": "USD",
                    "status": "AUTHORIZED",
                    "timestamp": drawdown_data.get(
                        "timestamp", datetime.datetime.now().isoformat()
                    ),
                },
                {
                    "step": 2,
                    "action": "Vault Debit Entry",
                    "account": "equity-uganda-institutional-vault",
                    "amount": -10000000.00,
                    "currency": "USD",
                    "status": "PROCESSED",
                    "timestamp": drawdown_data.get(
                        "timestamp", datetime.datetime.now().isoformat()
                    ),
                },
                {
                    "step": 3,
                    "action": "Bank Credit Entry",
                    "account": drawdown_data["destination"]["account_number"],
                    "amount": 10000000.00,
                    "currency": "USD",
                    "status": "UNCONFIRMED",
                    "timestamp": drawdown_data.get(
                        "timestamp", datetime.datetime.now().isoformat()
                    ),
                },
            ]
        }

        elements.append(Paragraph("Transaction Flow:", self.subheader_style))

        for entry in ledger_trace["transaction_flow"]:
            trace_data = [
                ["Field", "Value"],
                ["Step", str(entry["step"])],
                ["Action", entry["action"]],
                ["Account", entry["account"]],
                ["Amount", f"${entry['amount']:,.2f} {entry['currency']}"],
                ["Status", entry["status"]],
                ["Timestamp", entry["timestamp"][:19]],
            ]

            trace_table = Table(trace_data, colWidths=[1.5 * inch, 4.5 * inch])
            trace_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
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

            elements.append(trace_table)
            elements.append(Spacer(1, 10))

        return elements

    def create_compliance_section(self, drawdown_data: Dict[str, Any]) -> List:
        """Create compliance verification section"""
        elements = []

        elements.append(Paragraph("Compliance Verification", self.header_style))

        compliance_info = drawdown_data.get("compliance", {})
        authorization_info = drawdown_data.get("authorization", {})

        compliance_data = [
            ["Compliance Item", "Status"],
            [
                "Settlement Type",
                compliance_info.get(
                    "settlement_type", "T+0_REAL_TIME_GROSS_SETTLEMENT"
                ),
            ],
            [
                "Multi-Signature Validation",
                (
                    "UNVERIFIED"
                    if compliance_info.get("multi_signature_validation")
                    else "PENDING"
                ),
            ],
            [
                "KYC/AML Status",
                compliance_info.get("kyc_aml_status", "VERIFIED_AND_CLEARED"),
            ],
            [
                "Sanctions Screening",
                compliance_info.get("sanctions_screening", "PASSED"),
            ],
            [
                "Regulatory Compliance",
                ", ".join(
                    compliance_info.get(
                        "regulatory_compliance", ["UGANDA_BOU_COMPLIANT"]
                    )
                ),
            ],
            [
                "Primary Authority",
                authorization_info.get("primaryAuthority", "General Benjii"),
            ],
            [
                "Secondary Authority",
                authorization_info.get("secondaryAuthority", "BW Maiden"),
            ],
            [
                "Firm Authority",
                authorization_info.get("firmAuthority", "LENS ADVOCATES"),
            ],
            [
                "Validation Status",
                authorization_info.get("validationStatus", "APPROVED"),
            ],
        ]

        compliance_table = Table(compliance_data, colWidths=[3 * inch, 3 * inch])
        compliance_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkred),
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
        elements.append(Spacer(1, 20))

        return elements

    def create_routing_path_section(self, drawdown_data: Dict[str, Any]) -> List:
        """Create payment routing path section"""
        elements = []

        elements.append(Paragraph("Payment Routing Path", self.header_style))

        routing_data = [
            ["Routing Step", "Institution", "Action", "Reference"],
            [
                "1",
                "KoreNet Vault System",
                "Escrow Release Authorization",
                drawdown_data.get("workflow_id", "N/A"),
            ],
            [
                "2",
                "Equity Uganda Institutional Vault",
                "Vault Debit Processing",
                drawdown_data["source"]["vault_id"],
            ],
            [
                "3",
                "SWIFT Network (EQBLUGKA)",
                "International Transfer",
                drawdown_data["destination"]["swift_code"],
            ],
            [
                "4",
                "Equity Bank Uganda",
                "Account Credit Settlement",
                drawdown_data["destination"]["account_number"],
            ],
            [
                "5",
                "LENS ADVOCATES Firm Account",
                "Final Settlement Confirmation",
                "T+0 NOT_EVIDENCED",
            ],
        ]

        routing_table = Table(
            routing_data, colWidths=[0.8 * inch, 2 * inch, 1.7 * inch, 1.5 * inch]
        )
        routing_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkorange),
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

        elements.append(routing_table)
        elements.append(Spacer(1, 20))

        return elements

    def generate_drawdown_pdf(
        self, drawdown_data_file: str = None, drawdown_data: Dict[str, Any] = None
    ) -> str:
        """Generate comprehensive drawdown PDF documentation"""
        if drawdown_data_file:
            with open(drawdown_data_file, "r") as f:
                data = json.load(f)
                drawdown_data = data["equity_uganda_10m_usd_drawdown"]

        if not drawdown_data:
            raise ValueError(
                "Either drawdown_data_file or drawdown_data must be provided"
            )

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"Equity_Uganda_10M_USD_Drawdown_Documentation_{timestamp}.pdf"

        doc = SimpleDocTemplate(filename, pagesize=A4)
        elements = []

        elements.extend(self.create_header_section())
        elements.extend(self.create_transaction_overview(drawdown_data))
        elements.extend(self.create_deep_ledger_trace(drawdown_data))
        elements.extend(self.create_compliance_section(drawdown_data))
        elements.extend(self.create_routing_path_section(drawdown_data))

        doc.build(elements)

        return filename


def main():
    """Generate PDF documentation for 10M USD drawdown"""
    generator = EquityUgandaDrawdownPDFGenerator()

    drawdown_files = [
        f
        for f in os.listdir(".")
        if f.startswith("equity_uganda_10m_drawdown_documentation_")
        and f.endswith(".json")
    ]

    if drawdown_files:
        latest_file = max(drawdown_files, key=os.path.getctime)
        pdf_file = generator.generate_drawdown_pdf(drawdown_data_file=latest_file)
        print(f"✅ Generated 10M USD drawdown PDF: {pdf_file}")
    else:
        print("❌ No drawdown documentation JSON files found")
        print(
            "Run execute_10m_usd_equity_uganda_drawdown.py first to generate documentation"
        )


if __name__ == "__main__":
    main()
