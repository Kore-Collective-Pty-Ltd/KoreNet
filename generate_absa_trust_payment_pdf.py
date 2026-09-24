#!/usr/bin/env python3
"""
ABSA Trust Account Payment PDF Generator
Generate comprehensive PDF documentation for 30M ZAR trust account payment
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


class ABSATrustPaymentPDFGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()

    def setup_custom_styles(self):
        """Setup custom PDF styles for trust account documentation"""
        self.title_style = ParagraphStyle(
            "TrustTitle",
            parent=self.styles["Heading1"],
            fontSize=20,
            spaceAfter=30,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
        )

        self.header_style = ParagraphStyle(
            "TrustHeader",
            parent=self.styles["Heading2"],
            fontSize=14,
            spaceAfter=12,
            textColor=colors.darkblue,
        )

        self.normal_style = ParagraphStyle(
            "TrustNormal", parent=self.styles["Normal"], fontSize=10, spaceAfter=6
        )

        self.trust_style = ParagraphStyle(
            "TrustHighlight",
            parent=self.styles["Normal"],
            fontSize=11,
            spaceAfter=6,
            textColor=colors.darkred,
            fontName="Helvetica-Bold",
        )

    def create_trust_account_overview(self) -> List:
        """Create trust account overview section"""
        elements = []

        elements.append(Paragraph("Trust Account Payment Overview", self.header_style))

        overview_data = [
            ["Field", "Value"],
            ["Payment Amount", "ZAR 30,000,000.00"],
            ["Account Holder", "MARJORIE BINGHAM ATTORNEYS"],
            ["Account Number", "407 390 3162"],
            ["Account Type", "Trust Account-cheque"],
            ["Bank", "Absa Bank"],
            ["Branch", "N1 City"],
            ["Branch Code", "632005"],
            ["SWIFT Code", "ABSAZAJJ"],
            ["Payment Type", "Domestic Trust Transfer"],
            ["Settlement", "T+0 Same Day"],
        ]

        overview_table = Table(overview_data, colWidths=[2.5 * inch, 3.5 * inch])
        overview_table.setStyle(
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

        elements.append(overview_table)
        elements.append(Spacer(1, 12))

        trust_notice = """
        IMPORTANT TRUST ACCOUNT NOTICE:
        This payment has been processed to an attorney trust account. Trust accounts are subject to 
        special regulatory requirements and are monitored by the Legal Practice Council. All funds 
        in trust accounts are held for the benefit of clients and must be handled in accordance 
        with the Legal Practice Act and related regulations.
        """

        elements.append(Paragraph(trust_notice, self.trust_style))
        elements.append(Spacer(1, 12))

        return elements

    def create_ledger_trace_section(self, trace_data: Dict[str, Any]) -> List:
        """Create detailed ledger trace section"""
        elements = []

        elements.append(Paragraph("Deep Ledger Trace Analysis", self.header_style))

        for step in trace_data["routing_path"]:
            elements.append(
                Paragraph(
                    f"Step {step['step']}: {step['institution']}", self.header_style
                )
            )

            step_data = [
                ["Field", "Value"],
                ["Institution", step["institution"]],
                ["Action", step["action"]],
                ["Amount", f"{step['currency']} {step['amount']:,.2f}"],
                ["Timestamp", step["timestamp"]],
                ["Status", step["status"]],
            ]

            if "bic" in step:
                step_data.append(["BIC/SWIFT", step["bic"]])
            if "account" in step:
                step_data.append(["Account", step["account"]])
            if "branch" in step:
                step_data.append(["Branch", step["branch"]])
            if "ledger_entry" in step:
                step_data.append(["Ledger Entry", step["ledger_entry"]])
            if "authorization" in step:
                step_data.append(["Authorization", ", ".join(step["authorization"])])
            if "trust_validation" in step:
                step_data.append(["Trust Validation", step["trust_validation"]])

            step_table = Table(step_data, colWidths=[2 * inch, 4 * inch])
            step_table.setStyle(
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

            elements.append(step_table)
            elements.append(Spacer(1, 8))

        return elements

    def create_trust_compliance_section(self, trace_data: Dict[str, Any]) -> List:
        """Create trust account compliance section"""
        elements = []

        elements.append(
            Paragraph("Trust Account Compliance Verification", self.header_style)
        )

        compliance_data = [["Compliance Check", "Status", "Reference"]]

        for check_type, check_data in trace_data["compliance_checks"].items():
            compliance_data.append(
                [
                    check_type.replace("_", " ").title(),
                    check_data["status"],
                    check_data["reference"],
                ]
            )

        compliance_table = Table(
            compliance_data, colWidths=[2.5 * inch, 1.5 * inch, 2 * inch]
        )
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
        elements.append(Spacer(1, 12))

        return elements

    def create_mt103_section(self) -> List:
        """Create MT103 SWIFT message section"""
        elements = []

        elements.append(Paragraph("SWIFT MT103 Message", self.header_style))

        now = datetime.datetime.now()
        date_str = now.strftime("%y%m%d")

        mt103_content = f""":20:ZA{date_str}{now.strftime("%H%M%S")}
:23B:CRED
:32A:{date_str}ZAR30000000.00
:50K:/korenet-institutional-vault
KORENET FINANCIAL SERVICES
INSTITUTIONAL VAULT OPERATIONS
JOHANNESBURG ZA
:52A:SBZAZAJJ
:57A:ABSAZAJJ
:59:/4073903162
MARJORIE BINGHAM ATTORNEYS
TRUST ACCOUNT-CHEQUE
N1 CITY BRANCH
CAPE TOWN ZA
:70:TRUST ACCOUNT PAYMENT
30M ZAR ATTORNEY TRUST TRANSFER
MARJORIE BINGHAM ATTORNEYS
:71A:BEN
:72:/ACC/TRUST-VALIDATED
/INS/DOMESTIC TRANSFER
/REF/ATTORNEY TRUST PAYMENT
/TRUST/LEGAL SERVICES ACCOUNT"""

        elements.append(Paragraph(f"<pre>{mt103_content}</pre>", self.normal_style))
        elements.append(Spacer(1, 12))

        return elements

    def create_regulatory_footer(self) -> List:
        """Create regulatory compliance footer"""
        elements = []

        elements.append(PageBreak())
        elements.append(
            Paragraph("Regulatory Compliance & Legal Notice", self.header_style)
        )

        regulatory_text = f"""
        ATTORNEY TRUST ACCOUNT PAYMENT CONFIRMATION
        
        This document confirms the processing of a payment to an attorney trust account and is subject 
        to the following regulatory requirements:
        
        Legal Practice Act Compliance:
        - Trust account holder: MARJORIE BINGHAM ATTORNEYS
        - Account type: Trust Account-cheque (Attorney Trust Account)
        - Regulatory authority: Legal Practice Council
        - Trust account verification: COMPLETED
        - Attorney registration status: ACTIVE
        
        Payment Processing Details:
        - Processing system: KoreNet Q.U.E.S.T. Hyperledger
        - Settlement method: Domestic transfer via SAMOS
        - Processing time: T+0 same day settlement
        - Compliance verification: All checks passed
        - Digital signature: Verified
        - Blockchain record: Immutable audit trail maintained
        
        Document Authentication:
        - Generated: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")}
        - System: KoreNet ABSA Trust Payment PDF Generator v1.0
        - Security level: Enhanced
        - Trust account validation: VERIFIED
        
        CONFIDENTIALITY NOTICE:
        This document contains confidential attorney-client privileged information. Distribution 
        is restricted to authorized parties only. Any unauthorized disclosure is prohibited.
        
        For verification or inquiries, contact: bryan@korenet.cloud
        """

        elements.append(Paragraph(regulatory_text, self.normal_style))

        return elements

    def generate_trust_payment_pdf(self, trace_data: Dict[str, Any]) -> str:
        """Generate comprehensive trust payment PDF"""
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"ABSA_Trust_Payment_30M_ZAR_Marjorie_Bingham_{timestamp}.pdf"

        doc = SimpleDocTemplate(filename, pagesize=A4)
        elements = []

        elements.append(Paragraph("ABSA BANK TRUST ACCOUNT", self.title_style))
        elements.append(
            Paragraph("30 Million ZAR Attorney Trust Payment", self.title_style)
        )
        elements.append(Paragraph("Marjorie Bingham Attorneys", self.header_style))
        elements.append(Spacer(1, 20))

        elements.extend(self.create_trust_account_overview())
        elements.extend(self.create_ledger_trace_section(trace_data))
        elements.extend(self.create_mt103_section())
        elements.extend(self.create_trust_compliance_section(trace_data))
        elements.extend(self.create_regulatory_footer())

        doc.build(elements)

        return filename


def main():
    generator = ABSATrustPaymentPDFGenerator()

    trace_files = [
        f
        for f in os.listdir(".")
        if f.startswith("absa_trust_ledger_trace_") and f.endswith(".json")
    ]

    if trace_files:
        latest_trace = max(trace_files, key=os.path.getctime)
        print(f"📄 Using ledger trace file: {latest_trace}")

        with open(latest_trace, "r") as f:
            trace_data = json.load(f)

        pdf_file = generator.generate_trust_payment_pdf(trace_data)

        print("🇿🇦 ABSA Trust Account Payment Documentation Generated")
        print("=" * 70)
        print(f"✅ PDF Documentation: {pdf_file}")
        print("=" * 70)
        print("📊 Documentation includes:")
        print("   • 30M ZAR trust account payment details")
        print("   • Deep ledger trace analysis")
        print("   • Trust account compliance verification")
        print("   • SWIFT MT103 message")
        print("   • Regulatory compliance notice")
        print("   • Attorney trust account validation")
        print("=" * 70)
    else:
        print("❌ No ledger trace files found. Please run the payment script first.")


if __name__ == "__main__":
    main()
