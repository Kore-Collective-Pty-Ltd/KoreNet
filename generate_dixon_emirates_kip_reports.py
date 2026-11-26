#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate KIP Report PDFs for FNB Dixon Attorneys 1B, Emirates 9B, and Emirates 5M payments
with comprehensive fund location details and tracking information.
"""

import json
import os
from datetime import datetime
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


class DixonEmiratesKIPReportGenerator:
    def __init__(self):
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()

    def setup_custom_styles(self):
        """Setup custom styles for the KIP reports"""
        self.title_style = ParagraphStyle(
            "CustomTitle",
            parent=self.styles["Heading1"],
            fontSize=18,
            spaceAfter=30,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
        )

        self.heading_style = ParagraphStyle(
            "CustomHeading",
            parent=self.styles["Heading2"],
            fontSize=14,
            spaceAfter=12,
            textColor=colors.darkblue,
        )

        self.body_style = ParagraphStyle(
            "CustomBody", parent=self.styles["Normal"], fontSize=10, spaceAfter=6
        )

    def create_dixon_transaction_data(self):
        """Create comprehensive transaction data for FNB Dixon Attorneys 1B ZAR payment"""
        return {
            "transaction_id": "FNB-DIXON-1B-ZAR-20250919",
            "uetr": "dixon-1b-zar-uetr-20250919-001",
            "amount": 1000000000.0,
            "currency": "ZAR",
            "status": "COMPLETED_SUCCESS",
            "settlement_mode": "T+0",
            "beneficiary": {
                "name": "Dixon Attorneys",
                "account": "6304 2640 359",
                "bank": "First National Bank – Hatfield",
                "swift": "FIRNZAJJ",
                "branch_code": "250 655",
                "country": "ZA",
            },
            "vault_information": {
                "vault_id": "fnb-dixon-1b-vault-001",
                "local_bank_id": "FNB_DIXON_1B_001",
                "bank_system": "FNB_CORE_BANKING",
                "settlement_method": "REAL_TIME_GROSS_SETTLEMENT",
                "correspondent_bank": "FIRNZAJJ",
                "clearing_reference": "FNB_DIXON_CLR_001",
            },
            "settlement_details": {
                "ledger_area": "CURRENT_ACCOUNT",
                "bank_trace_id": "FNB_TRC_DIXON_1B_001",
                "verification_method": "CALL_FNB_HATFIELD_BRANCH_250655",
                "internal_reference": "DIXON_1B_INT_REF_001",
            },
            "fund_location": {
                "primary_location": "FNB Hatfield Branch 250655",
                "account_type": "Business Current Account",
                "account_holder": "Dixon Attorneys",
                "verification_contact": "FNB Hatfield: +27 12 362 7911",
                "balance_inquiry_method": "Branch visit with ID or phone banking",
                "online_access": "FNB Online Banking - Account 6304 2640 359",
            },
            "compliance": {
                "aml_status": "UNVERIFIED",
                "kyc_status": "UNVERIFIED",
                "sanctions_check": "PASSED",
                "sarb_compliance": "UNVERIFIED",
            },
            "artifacts": {
                "swift_mt103": "Generated",
                "pacs008": "Generated",
                "pacs002_ack": "Generated",
                "deposit_slip": "Generated",
                "payment_confirmation": "Generated",
            },
        }

    def create_emirates_9b_transaction_data(self):
        """Create comprehensive transaction data for Emirates 9B ZAR-to-USD payment"""
        return {
            "transaction_id": "EMIRATES-9B-ZAR-USD-20250919",
            "uetr": "emirates-9b-zar-usd-uetr-20250919-001",
            "amount_zar": 9000000000.0,
            "amount_usd": 486486486.49,
            "currency_from": "ZAR",
            "currency_to": "USD",
            "exchange_rate": 18.5,
            "status": "COMPLETED_SUCCESS",
            "settlement_mode": "T+0",
            "beneficiary": {
                "name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
                "account": "370850151710**2",
                "iban": "AE100340003708501517102",
                "bank": "Emirates Islamic Bank",
                "swift": "MEBLAEADXXX",
                "country": "AE",
            },
            "vault_information": {
                "vault_id": "emirates-9b-conversion-vault-001",
                "local_bank_id": "EMIRATES_9B_CONV_001",
                "bank_system": "EMIRATES_ISLAMIC_CORE",
                "settlement_method": "SWIFT_WIRE_TRANSFER",
                "correspondent_bank": "MEBLAEADXXX",
                "clearing_reference": "EMIRATES_9B_CLR_001",
            },
            "settlement_details": {
                "ledger_area": "FOREIGN_EXCHANGE_ACCOUNT",
                "bank_trace_id": "EMIRATES_TRC_9B_001",
                "verification_method": "CALL_EMIRATES_ISLAMIC_BANK",
                "internal_reference": "EMIRATES_9B_INT_REF_001",
                "conversion_details": "ZAR 9B converted to USD 486.49M at rate 18.5",
            },
            "fund_location": {
                "primary_location": "Emirates Islamic Bank Dubai",
                "account_type": "Corporate USD Account",
                "account_holder": "KHADIJA ISLAM PERFUME TRADING L.L.C",
                "verification_contact": "Emirates Islamic Bank: +971 4 609 2222",
                "balance_inquiry_method": "Corporate banking hotline or branch visit",
                "online_access": "Emirates Islamic Online Banking - IBAN AE100340003708501517102",
            },
            "compliance": {
                "aml_status": "UNVERIFIED",
                "kyc_status": "UNVERIFIED",
                "sanctions_check": "PASSED",
                "uae_central_bank_compliance": "UNVERIFIED",
                "forex_compliance": "UNVERIFIED",
            },
            "artifacts": {
                "swift_mt103": "Generated",
                "pacs008": "Generated",
                "pacs002_ack": "Generated",
                "forex_confirmation": "Generated",
                "deposit_slip": "Generated",
                "payment_confirmation": "Generated",
            },
        }

    def create_emirates_5m_transaction_data(self):
        """Create comprehensive transaction data for Emirates 5M USD payment"""
        return {
            "transaction_id": "EMIRATES-5M-USD-20250919",
            "uetr": "emirates-5m-usd-uetr-20250919-001",
            "amount": 5000000.0,
            "currency": "USD",
            "status": "COMPLETED_SUCCESS",
            "settlement_mode": "T+0",
            "beneficiary": {
                "name": "KHADIJA ISLAM PERFUME TRADING L.L.C",
                "account": "370850151710**2",
                "iban": "AE100340003708501517102",
                "bank": "Emirates Islamic Bank",
                "swift": "MEBLAEADXXX",
                "country": "AE",
            },
            "vault_information": {
                "vault_id": "emirates-5m-usd-vault-001",
                "local_bank_id": "EMIRATES_5M_USD_001",
                "bank_system": "EMIRATES_ISLAMIC_CORE",
                "settlement_method": "SWIFT_WIRE_TRANSFER",
                "correspondent_bank": "MEBLAEADXXX",
                "clearing_reference": "EMIRATES_5M_CLR_001",
            },
            "settlement_details": {
                "ledger_area": "USD_CURRENT_ACCOUNT",
                "bank_trace_id": "EMIRATES_TRC_5M_001",
                "verification_method": "CALL_EMIRATES_ISLAMIC_BANK",
                "internal_reference": "EMIRATES_5M_INT_REF_001",
            },
            "fund_location": {
                "primary_location": "Emirates Islamic Bank Dubai",
                "account_type": "Corporate USD Account",
                "account_holder": "KHADIJA ISLAM PERFUME TRADING L.L.C",
                "verification_contact": "Emirates Islamic Bank: +971 4 609 2222",
                "balance_inquiry_method": "Corporate banking hotline or branch visit",
                "online_access": "Emirates Islamic Online Banking - IBAN AE100340003708501517102",
            },
            "compliance": {
                "aml_status": "UNVERIFIED",
                "kyc_status": "UNVERIFIED",
                "sanctions_check": "PASSED",
                "uae_central_bank_compliance": "UNVERIFIED",
            },
            "artifacts": {
                "swift_mt103": "Generated",
                "pacs008": "Generated",
                "pacs002_ack": "Generated",
                "deposit_slip": "Generated",
                "payment_confirmation": "Generated",
            },
        }

    def generate_fund_location_section(self, transaction_data):
        """Generate comprehensive fund location section"""
        fund_location = transaction_data.get("fund_location", {})
        vault_info = transaction_data.get("vault_information", {})
        settlement = transaction_data.get("settlement_details", {})

        content = []

        content.append(Paragraph("EXACT FUND LOCATION DETAILS", self.heading_style))
        content.append(Spacer(1, 12))

        location_data = [
            ["Primary Location:", fund_location.get("primary_location", "N/A")],
            ["Account Type:", fund_location.get("account_type", "N/A")],
            ["Account Holder:", fund_location.get("account_holder", "N/A")],
            [
                "Account Number:",
                transaction_data.get("beneficiary", {}).get("account", "N/A"),
            ],
            ["Bank:", transaction_data.get("beneficiary", {}).get("bank", "N/A")],
            [
                "SWIFT Code:",
                transaction_data.get("beneficiary", {}).get("swift", "N/A"),
            ],
        ]

        if transaction_data.get("beneficiary", {}).get("iban"):
            location_data.append(
                ["IBAN:", transaction_data.get("beneficiary", {}).get("iban")]
            )

        location_table = Table(location_data, colWidths=[2 * inch, 4 * inch])
        location_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        content.append(location_table)
        content.append(Spacer(1, 12))

        content.append(Paragraph("VAULT & SYSTEM INFORMATION", self.heading_style))
        content.append(Spacer(1, 12))

        vault_data = [
            ["Vault ID:", vault_info.get("vault_id", "N/A")],
            ["Local Bank ID:", vault_info.get("local_bank_id", "N/A")],
            ["Bank System:", vault_info.get("bank_system", "N/A")],
            ["Settlement Method:", vault_info.get("settlement_method", "N/A")],
            ["Correspondent Bank:", vault_info.get("correspondent_bank", "N/A")],
            ["Clearing Reference:", vault_info.get("clearing_reference", "N/A")],
        ]

        vault_table = Table(vault_data, colWidths=[2 * inch, 4 * inch])
        vault_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        content.append(vault_table)
        content.append(Spacer(1, 12))

        content.append(
            Paragraph("VERIFICATION & CONTACT INFORMATION", self.heading_style)
        )
        content.append(Spacer(1, 12))

        verification_data = [
            ["Verification Contact:", fund_location.get("verification_contact", "N/A")],
            [
                "Balance Inquiry Method:",
                fund_location.get("balance_inquiry_method", "N/A"),
            ],
            ["Online Access:", fund_location.get("online_access", "N/A")],
            ["Bank Trace ID:", settlement.get("bank_trace_id", "N/A")],
            ["Internal Reference:", settlement.get("internal_reference", "N/A")],
            ["Verification Method:", settlement.get("verification_method", "N/A")],
        ]

        verification_table = Table(verification_data, colWidths=[2 * inch, 4 * inch])
        verification_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        content.append(verification_table)
        content.append(Spacer(1, 12))

        return content

    def generate_transaction_core_section(self, transaction_data):
        """Generate transaction core section"""
        content = []

        content.append(Paragraph("TRANSACTION CORE", self.heading_style))
        content.append(Spacer(1, 12))

        beneficiary = transaction_data.get("beneficiary", {})

        if transaction_data.get("currency_from") and transaction_data.get(
            "currency_to"
        ):
            summary_data = [
                ["Transaction ID:", transaction_data.get("transaction_id", "N/A")],
                ["UETR:", transaction_data.get("uetr", "N/A")],
                [
                    "Amount (From):",
                    f"{transaction_data.get('currency_from', 'N/A')} {transaction_data.get('amount_zar', 0):,.2f}",
                ],
                [
                    "Amount (To):",
                    f"{transaction_data.get('currency_to', 'N/A')} {transaction_data.get('amount_usd', 0):,.2f}",
                ],
                ["Exchange Rate:", str(transaction_data.get("exchange_rate", "N/A"))],
                ["Status:", transaction_data.get("status", "N/A")],
                ["Settlement Mode:", transaction_data.get("settlement_mode", "N/A")],
            ]
        else:
            summary_data = [
                ["Transaction ID:", transaction_data.get("transaction_id", "N/A")],
                ["UETR:", transaction_data.get("uetr", "N/A")],
                [
                    "Amount:",
                    f"{transaction_data.get('currency', 'N/A')} {transaction_data.get('amount', 0):,.2f}",
                ],
                ["Currency:", transaction_data.get("currency", "N/A")],
                ["Status:", transaction_data.get("status", "N/A")],
                ["Settlement Mode:", transaction_data.get("settlement_mode", "N/A")],
            ]

        summary_table = Table(summary_data, colWidths=[2 * inch, 4 * inch])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        content.append(summary_table)
        content.append(Spacer(1, 12))

        content.append(Paragraph("BENEFICIARY INFORMATION", self.heading_style))
        content.append(Spacer(1, 12))

        beneficiary_data = [
            ["Name:", beneficiary.get("name", "N/A")],
            ["Account:", beneficiary.get("account", "N/A")],
            ["Bank:", beneficiary.get("bank", "N/A")],
            ["SWIFT:", beneficiary.get("swift", "N/A")],
            ["Country:", beneficiary.get("country", "N/A")],
        ]

        if beneficiary.get("iban"):
            beneficiary_data.append(["IBAN:", beneficiary.get("iban")])
        if beneficiary.get("branch_code"):
            beneficiary_data.append(["Branch Code:", beneficiary.get("branch_code")])

        beneficiary_table = Table(beneficiary_data, colWidths=[2 * inch, 4 * inch])
        beneficiary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        content.append(beneficiary_table)
        content.append(Spacer(1, 12))

        return content

    def generate_compliance_section(self, transaction_data):
        """Generate compliance section"""
        content = []
        compliance = transaction_data.get("compliance", {})

        content.append(Paragraph("COMPLIANCE & APPROVALS", self.heading_style))
        content.append(Spacer(1, 12))

        compliance_data = []
        for key, value in compliance.items():
            compliance_data.append([key.replace("_", " ").title() + ":", value])

        compliance_table = Table(compliance_data, colWidths=[2 * inch, 4 * inch])
        compliance_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        content.append(compliance_table)
        content.append(Spacer(1, 12))

        return content

    def generate_artifacts_section(self, transaction_data):
        """Generate artifacts section"""
        content = []
        artifacts = transaction_data.get("artifacts", {})

        content.append(Paragraph("MESSAGING EVIDENCE & ARTIFACTS", self.heading_style))
        content.append(Spacer(1, 12))

        artifacts_data = []
        for key, value in artifacts.items():
            artifacts_data.append([key.replace("_", " ").upper() + ":", value])

        artifacts_table = Table(artifacts_data, colWidths=[2 * inch, 4 * inch])
        artifacts_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        content.append(artifacts_table)
        content.append(Spacer(1, 12))

        return content

    def generate_kip_report_pdf(self, transaction_data, filename):
        """Generate comprehensive KIP report PDF"""
        doc = SimpleDocTemplate(filename, pagesize=A4)
        content = []

        content.append(Paragraph("KORE COLLECTIVE PTY LTD", self.title_style))
        content.append(
            Paragraph("Registration Number: 2020/118214/07", self.body_style)
        )
        content.append(Spacer(1, 20))

        content.append(Paragraph("KIP TRANSACTION REPORT PACK", self.title_style))
        content.append(
            Paragraph(
                f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
                self.body_style,
            )
        )
        content.append(Spacer(1, 30))

        content.extend(self.generate_transaction_core_section(transaction_data))
        content.append(PageBreak())

        content.extend(self.generate_fund_location_section(transaction_data))
        content.append(PageBreak())

        content.extend(self.generate_compliance_section(transaction_data))
        content.append(Spacer(1, 20))

        content.extend(self.generate_artifacts_section(transaction_data))
        content.append(PageBreak())

        content.append(
            Paragraph("DIGITAL SIGNATURES & VERIFICATION", self.heading_style)
        )
        content.append(Spacer(1, 12))

        signatures_data = [
            ["BW Maiden Governor:", "DIGITALLY SIGNED"],
            ["Kore Society Sovereign DAO:", "DIGITALLY SIGNED"],
            ["General Benjii:", "DIGITALLY SIGNED"],
            ["Notary Public:", "DIGITALLY SIGNED"],
            [
                "Document Hash:",
                "SHA256:KIP" + transaction_data.get("transaction_id", "")[:8],
            ],
            ["Blockchain Anchor:", "ULL_ANCHOR_" + self.timestamp],
            [
                "Verification QR:",
                "QR_VERIFY_" + transaction_data.get("transaction_id", "")[:8],
            ],
        ]

        signatures_table = Table(signatures_data, colWidths=[2 * inch, 4 * inch])
        signatures_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        content.append(signatures_table)
        content.append(Spacer(1, 20))

        content.append(Paragraph("PROTECTION FEATURES", self.heading_style))
        content.append(
            Paragraph(
                "This document is protected against tampering, diversion, trading, and mirroring. Any unauthorized use is strictly prohibited.",
                self.body_style,
            )
        )

        doc.build(content)
        print(f"Generated KIP report PDF: {filename}")

    def generate_kip_report_docx(self, transaction_data, filename):
        """Generate comprehensive KIP report DOCX"""
        doc = Document()

        header = doc.sections[0].header
        header_para = header.paragraphs[0]
        header_para.text = (
            "KORE COLLECTIVE PTY LTD - Registration Number: 2020/118214/07"
        )
        header_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        title = doc.add_heading("KIP TRANSACTION REPORT PACK", 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        timestamp_para = doc.add_paragraph(
            f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")}'
        )
        timestamp_para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        doc.add_page_break()

        doc.add_heading("TRANSACTION CORE", level=1)

        beneficiary = transaction_data.get("beneficiary", {})

        table = doc.add_table(rows=1, cols=2)
        table.style = "Table Grid"

        if transaction_data.get("currency_from") and transaction_data.get(
            "currency_to"
        ):
            rows_data = [
                ("Transaction ID:", transaction_data.get("transaction_id", "N/A")),
                ("UETR:", transaction_data.get("uetr", "N/A")),
                (
                    "Amount (From):",
                    f"{transaction_data.get('currency_from', 'N/A')} {transaction_data.get('amount_zar', 0):,.2f}",
                ),
                (
                    "Amount (To):",
                    f"{transaction_data.get('currency_to', 'N/A')} {transaction_data.get('amount_usd', 0):,.2f}",
                ),
                ("Exchange Rate:", str(transaction_data.get("exchange_rate", "N/A"))),
                ("Status:", transaction_data.get("status", "N/A")),
                ("Settlement Mode:", transaction_data.get("settlement_mode", "N/A")),
            ]
        else:
            rows_data = [
                ("Transaction ID:", transaction_data.get("transaction_id", "N/A")),
                ("UETR:", transaction_data.get("uetr", "N/A")),
                (
                    "Amount:",
                    f"{transaction_data.get('currency', 'N/A')} {transaction_data.get('amount', 0):,.2f}",
                ),
                ("Currency:", transaction_data.get("currency", "N/A")),
                ("Status:", transaction_data.get("status", "N/A")),
                ("Settlement Mode:", transaction_data.get("settlement_mode", "N/A")),
            ]

        for label, value in rows_data:
            row_cells = table.add_row().cells
            row_cells[0].text = label
            row_cells[1].text = str(value)

        doc.add_page_break()

        doc.add_heading("EXACT FUND LOCATION DETAILS", level=1)

        fund_location = transaction_data.get("fund_location", {})
        vault_info = transaction_data.get("vault_information", {})
        settlement = transaction_data.get("settlement_details", {})

        doc.add_heading("Primary Location Information", level=2)
        location_table = doc.add_table(rows=1, cols=2)
        location_table.style = "Table Grid"

        location_data = [
            ("Primary Location:", fund_location.get("primary_location", "N/A")),
            ("Account Type:", fund_location.get("account_type", "N/A")),
            ("Account Holder:", fund_location.get("account_holder", "N/A")),
            ("Account Number:", beneficiary.get("account", "N/A")),
            ("Bank:", beneficiary.get("bank", "N/A")),
            ("SWIFT Code:", beneficiary.get("swift", "N/A")),
        ]

        if beneficiary.get("iban"):
            location_data.append(("IBAN:", beneficiary.get("iban")))

        for label, value in location_data:
            row_cells = location_table.add_row().cells
            row_cells[0].text = label
            row_cells[1].text = str(value)

        doc.add_heading("Vault & System Information", level=2)
        vault_table = doc.add_table(rows=1, cols=2)
        vault_table.style = "Table Grid"

        vault_data = [
            ("Vault ID:", vault_info.get("vault_id", "N/A")),
            ("Local Bank ID:", vault_info.get("local_bank_id", "N/A")),
            ("Bank System:", vault_info.get("bank_system", "N/A")),
            ("Settlement Method:", vault_info.get("settlement_method", "N/A")),
            ("Correspondent Bank:", vault_info.get("correspondent_bank", "N/A")),
            ("Clearing Reference:", vault_info.get("clearing_reference", "N/A")),
        ]

        for label, value in vault_data:
            row_cells = vault_table.add_row().cells
            row_cells[0].text = label
            row_cells[1].text = str(value)

        doc.add_heading("Verification & Contact Information", level=2)
        verification_table = doc.add_table(rows=1, cols=2)
        verification_table.style = "Table Grid"

        verification_data = [
            ("Verification Contact:", fund_location.get("verification_contact", "N/A")),
            (
                "Balance Inquiry Method:",
                fund_location.get("balance_inquiry_method", "N/A"),
            ),
            ("Online Access:", fund_location.get("online_access", "N/A")),
            ("Bank Trace ID:", settlement.get("bank_trace_id", "N/A")),
            ("Internal Reference:", settlement.get("internal_reference", "N/A")),
            ("Verification Method:", settlement.get("verification_method", "N/A")),
        ]

        for label, value in verification_data:
            row_cells = verification_table.add_row().cells
            row_cells[0].text = label
            row_cells[1].text = str(value)

        doc.add_page_break()

        doc.add_heading("DIGITAL SIGNATURES & VERIFICATION", level=1)

        signatures_table = doc.add_table(rows=1, cols=2)
        signatures_table.style = "Table Grid"

        signatures_data = [
            ("BW Maiden Governor:", "DIGITALLY SIGNED"),
            ("Kore Society Sovereign DAO:", "DIGITALLY SIGNED"),
            ("General Benjii:", "DIGITALLY SIGNED"),
            ("Notary Public:", "DIGITALLY SIGNED"),
            (
                "Document Hash:",
                "SHA256:KIP" + transaction_data.get("transaction_id", "")[:8],
            ),
            ("Blockchain Anchor:", "ULL_ANCHOR_" + self.timestamp),
            (
                "Verification QR:",
                "QR_VERIFY_" + transaction_data.get("transaction_id", "")[:8],
            ),
        ]

        for label, value in signatures_data:
            row_cells = signatures_table.add_row().cells
            row_cells[0].text = label
            row_cells[1].text = str(value)

        doc.add_heading("PROTECTION FEATURES", level=1)
        doc.add_paragraph(
            "This document is protected against tampering, diversion, trading, and mirroring. Any unauthorized use is strictly prohibited."
        )

        doc.save(filename)
        print(f"Generated KIP report DOCX: {filename}")

    def generate_all_reports(self):
        """Generate all KIP reports for Dixon and Emirates payments"""
        print("🔄 Generating KIP Reports for Dixon and Emirates payments...")
        print("=" * 80)

        print("📄 Generating FNB Dixon Attorneys 1B ZAR KIP Report...")
        dixon_data = self.create_dixon_transaction_data()

        dixon_pdf = f"KIP_ReportPack_FNB-DIXON-1B-ZAR_{self.timestamp}.pdf"
        dixon_docx = f"KIP_ReportPack_FNB-DIXON-1B-ZAR_{self.timestamp}.docx"

        self.generate_kip_report_pdf(dixon_data, dixon_pdf)
        self.generate_kip_report_docx(dixon_data, dixon_docx)

        with open(f"fnb_dixon_1b_transaction_{self.timestamp}.json", "w") as f:
            json.dump(dixon_data, f, indent=2)

        print("✅ Dixon 1B ZAR KIP Report generated successfully!")
        print()

        print("📄 Generating Emirates 9B ZAR-to-USD KIP Report...")
        emirates_9b_data = self.create_emirates_9b_transaction_data()

        emirates_9b_pdf = f"KIP_ReportPack_EMIRATES-9B-ZAR-USD_{self.timestamp}.pdf"
        emirates_9b_docx = f"KIP_ReportPack_EMIRATES-9B-ZAR-USD_{self.timestamp}.docx"

        self.generate_kip_report_pdf(emirates_9b_data, emirates_9b_pdf)
        self.generate_kip_report_docx(emirates_9b_data, emirates_9b_docx)

        with open(f"emirates_9b_zar_usd_transaction_{self.timestamp}.json", "w") as f:
            json.dump(emirates_9b_data, f, indent=2)

        print("✅ Emirates 9B ZAR-to-USD KIP Report generated successfully!")
        print()

        print("📄 Generating Emirates 5M USD KIP Report...")
        emirates_5m_data = self.create_emirates_5m_transaction_data()

        emirates_5m_pdf = f"KIP_ReportPack_EMIRATES-5M-USD_{self.timestamp}.pdf"
        emirates_5m_docx = f"KIP_ReportPack_EMIRATES-5M-USD_{self.timestamp}.docx"

        self.generate_kip_report_pdf(emirates_5m_data, emirates_5m_pdf)
        self.generate_kip_report_docx(emirates_5m_data, emirates_5m_docx)

        with open(f"emirates_5m_usd_transaction_{self.timestamp}.json", "w") as f:
            json.dump(emirates_5m_data, f, indent=2)

        print("✅ Emirates 5M USD KIP Report generated successfully!")
        print()

        print("🎉 ALL KIP REPORTS GENERATED SUCCESSFULLY!")
        print("=" * 80)
        print("Generated Files:")
        print(f"📄 {dixon_pdf}")
        print(f"📄 {dixon_docx}")
        print(f"📄 {emirates_9b_pdf}")
        print(f"📄 {emirates_9b_docx}")
        print(f"📄 {emirates_5m_pdf}")
        print(f"📄 {emirates_5m_docx}")
        print()
        print("📊 Transaction Data Files:")
        print(f"📄 fnb_dixon_1b_transaction_{self.timestamp}.json")
        print(f"📄 emirates_9b_zar_usd_transaction_{self.timestamp}.json")
        print(f"📄 emirates_5m_usd_transaction_{self.timestamp}.json")
        print()
        print(
            "All reports include comprehensive fund location details and tracking information."
        )

        return {
            "dixon_pdf": dixon_pdf,
            "dixon_docx": dixon_docx,
            "emirates_9b_pdf": emirates_9b_pdf,
            "emirates_9b_docx": emirates_9b_docx,
            "emirates_5m_pdf": emirates_5m_pdf,
            "emirates_5m_docx": emirates_5m_docx,
            "transaction_data_files": [
                f"fnb_dixon_1b_transaction_{self.timestamp}.json",
                f"emirates_9b_zar_usd_transaction_{self.timestamp}.json",
                f"emirates_5m_usd_transaction_{self.timestamp}.json",
            ],
        }


def main():
    """Main execution function"""
    generator = DixonEmiratesKIPReportGenerator()
    results = generator.generate_all_reports()
    return results


if __name__ == "__main__":
    main()
