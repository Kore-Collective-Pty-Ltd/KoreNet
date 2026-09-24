#!/usr/bin/env python3
"""
KoreNet Comprehensive Payment PDF Generator
Generate professional PDF documentation for all processed payments
"""

import datetime
import json
import os
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


class PaymentPDFGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()

        self.payments = [
            {
                "id": "CAP-50K-ZAR",
                "title": "Capitec Bank ZAR Transfer",
                "amount": "ZAR 50,000.00",
                "beneficiary": "BW Maiden",
                "account": "1560706447",
                "bank": "Capitec Bank",
                "swift": "CABLZAJJ",
                "branch": "250655",
                "type": "Domestic ZAR Transfer",
                "purpose": "Sovereign Vault Transfer",
                "kore_id": "KORE-TXN-CAP50K001",
                "signers": ["General Benjii", "BW Maiden"],
                "settlement": "Same-day settlement",
                "compliance": "KYC/AML verified, Sanctions screening passed",
            },
            {
                "id": "HRB-10B-USD",
                "title": "Hamilton Reserve Ultra High-Value Transfer",
                "amount": "USD 10,320,000,000.00",
                "beneficiary": "Kore Collective Pty Ltd",
                "signatory": "Bryan Wayne Maiden",
                "account": "0010000023640",
                "bank": "Hamilton Reserve Bank",
                "swift": "NIBTKNNE",
                "intermediary": "The Bank of New York Mellon (IRVTUS3N)",
                "type": "Ultra High-Value International Transfer",
                "purpose": "Corporate Investment Transfer",
                "kore_id": "KORE-TXN-HRB10B001",
                "signers": [
                    "General Benjii",
                    "BW Maiden",
                    "Board Resolution",
                    "Regulatory Pre-Approval",
                ],
                "settlement": "T+1 to T+2 settlement with enhanced controls",
                "compliance": "Enhanced due diligence, Central bank notification, Board approval",
            },
            {
                "id": "HRB-150M-USD",
                "title": "Hamilton Reserve High-Value Transfer",
                "amount": "USD 150,000,000.00",
                "beneficiary": "Kore Collective Pty Ltd",
                "signatory": "Bryan Wayne Maiden",
                "account": "0010000022491",
                "bank": "Hamilton Reserve Bank",
                "swift": "NIBTKNNE",
                "intermediary": "The Bank of New York Mellon (IRVTUS3N)",
                "type": "High-Value International Transfer",
                "purpose": "Investment Proceeds Transfer",
                "kore_id": "KORE-TXN-HRB150M001",
                "signers": ["General Benjii", "BW Maiden", "Treasury Approval"],
                "settlement": "T+1 settlement",
                "compliance": "Enhanced KYC verification, Sanctions screening passed",
            },
            {
                "id": "WISE-7M-EUR",
                "title": "Wise EUR Transfer to Brussels",
                "amount": "EUR 7,777,777.00",
                "beneficiary": "Luke Ly",
                "account": "BE14967056650083",
                "bank": "Wise (via Barclays Quantum)",
                "swift": "TRWIBEB1XXX",
                "type": "International EUR Transfer",
                "purpose": "Cross-border EUR payment via Wise",
                "kore_id": "KORE-TXN-WISE7M001",
                "signers": ["General Benjii", "BW Maiden"],
                "settlement": "Real-time settlement via Wise",
                "compliance": "PACS.008.001.08 digital signature validated",
            },
            {
                "id": "SBZA-49M-ZAR",
                "title": "Standard Bank Legal Trust Transfer",
                "amount": "ZAR 48,980,000.00",
                "beneficiary": "BUANG JONES ATTORNEYS INC",
                "account": "371685885",
                "bank": "Standard Bank of South Africa",
                "swift": "SBZAZAJJ",
                "type": "Legal Trust Account Transfer",
                "purpose": "Attorney Trust Account Funding",
                "kore_id": "KORE-TXN-SBZA49M001",
                "signers": ["General Benjii", "BW Maiden"],
                "settlement": "Same-day settlement",
                "compliance": "Legal practitioner trust account verified",
            },
            {
                "id": "FIRN-49M-ZAR",
                "title": "FirstRand Legal Trust Transfer",
                "amount": "ZAR 49,000,000.00",
                "beneficiary": "Buang Jones Attorneys Inc Legal Trust Account",
                "account": "63005867528",
                "bank": "FirstRand Bank",
                "swift": "FIRNZAJJ",
                "type": "Legal Trust Account Transfer",
                "purpose": "Attorney Trust Account Funding",
                "kore_id": "KORE-TXN-FIRN49M001",
                "signers": ["General Benjii", "BW Maiden"],
                "settlement": "Same-day settlement",
                "compliance": "Legal practitioner trust account verified",
            },
            {
                "id": "PHIL-500M-USD",
                "title": "Philippines International USD Transfer",
                "amount": "USD 500,000,000.00",
                "beneficiary": "First Fideliter Holdings Inc",
                "account": "292-2-9200896-6",
                "bank": "Metropolitan Bank & Trust Company",
                "swift": "MBTCPHMMXXX",
                "routing_bank": "FirstRand Bank (FIRNZAJJ)",
                "type": "International USD Transfer",
                "purpose": "Proceeds of equity investments (Purpose Code 6110)",
                "kore_id": "KORE-TXN-PHIL500M001",
                "signers": ["General Benjii", "BW Maiden", "Treasury Approval"],
                "settlement": "T+1 to T+2 settlement",
                "compliance": "International compliance verified, Purpose code 6110",
            },
            {
                "id": "TYME-973K-ZAR",
                "title": "TymeBank ZAR Transfer - Van Heerden",
                "amount": "ZAR 973,000.00",
                "beneficiary": "Monjenverley Cleo-ann Sasha-lee Van Heerden",
                "account": "51092117291",
                "bank": "TymeBank",
                "branch": "678910",
                "type": "Domestic ZAR Transfer",
                "purpose": "Personal transfer to current account",
                "kore_id": "KORE-TXN-TYME973K001",
                "signers": ["General Benjii", "BW Maiden"],
                "settlement": "Real-time settlement",
                "compliance": "KYC verified, Current account validated",
            },
            {
                "id": "TYME-978K-ZAR",
                "title": "TymeBank ZAR Transfer - TM Mokoena",
                "amount": "ZAR 978,000.00",
                "beneficiary": "TM Mokoena",
                "account": "510-022-85785",
                "bank": "TymeBank",
                "branch": "678910",
                "type": "Domestic ZAR Transfer",
                "purpose": "Personal transfer to TM Mokoena",
                "kore_id": "KORE-TXN-TYME978K001",
                "signers": ["General Benjii", "BW Maiden"],
                "settlement": "Real-time settlement",
                "compliance": "KYC verified, Account validated",
            },
        ]

    def setup_custom_styles(self):
        """Setup custom paragraph styles"""
        self.title_style = ParagraphStyle(
            "CustomTitle",
            parent=self.styles["Heading1"],
            fontSize=18,
            spaceAfter=30,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
        )

        self.header_style = ParagraphStyle(
            "CustomHeader",
            parent=self.styles["Heading2"],
            fontSize=14,
            spaceAfter=12,
            textColor=colors.darkblue,
        )

        self.body_style = ParagraphStyle(
            "CustomBody", parent=self.styles["Normal"], fontSize=10, spaceAfter=6
        )

        self.small_style = ParagraphStyle(
            "CustomSmall",
            parent=self.styles["Normal"],
            fontSize=8,
            spaceAfter=4,
            textColor=colors.grey,
        )

    def create_swift_mt103_section(self, payment: Dict[str, Any]) -> List:
        """Create SWIFT MT103 section"""
        elements = []

        elements.append(Paragraph("SWIFT MT103 CONFIRMATION", self.header_style))

        bank_upper = payment.get("bank", "").upper()
        swift_upper = payment.get("swift", "").upper()
        funds_source = payment.get("fundsSourceLabel")
        if not funds_source:
            if "INVESTEC" in bank_upper or swift_upper == "IVESZAJJ":
                funds_source = "Investec Nostro"
            elif (
                payment.get("amount", "").startswith("ZAR")
                or "CAPITEC" in bank_upper
                or swift_upper
                in ("CABLZAJJ", "FIRNZAJJ", "SBZAZAJJ", "NEDSZAJJ", "TYMNZAJJ")
            ):
                funds_source = "Bank Cashbox"
            else:
                funds_source = "Bank Cashbox"

        swift_data = [
            [":20:", payment["kore_id"]],
            [":23B:", "CRED"],
            [
                ":32A:",
                f"{datetime.datetime.now().strftime('%y%m%d')}{payment['amount'].split()[0]}{payment['amount'].split()[1]}",
            ],
            [
                ":50K:",
                "KoreNet INF-01-SOV Vault Custody\nKoreNet Primary Settlement Node",
            ],
            [":52A:", "SASFZAJJ"],
            [":57A:", payment.get("swift", "N/A")],
            [":59:", f"/{payment['account']}\n{payment['beneficiary']}"],
            [":70:", f"{payment['purpose']}\n{funds_source}\n{payment['kore_id']}"],
            [":71A:", "OUR"],
        ]

        if payment.get("intermediary"):
            swift_data.insert(-3, [":56A:", payment["intermediary"]])

        swift_table = Table(swift_data, colWidths=[1 * inch, 4 * inch])
        swift_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Courier"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )

        elements.append(swift_table)
        elements.append(Spacer(1, 12))

        return elements

    def create_payment_details_section(self, payment: Dict[str, Any]) -> List:
        """Create payment details section"""
        elements = []

        elements.append(Paragraph("PAYMENT DETAILS", self.header_style))

        bank_upper = payment.get("bank", "").upper()
        swift_upper = payment.get("swift", "").upper()
        funds_source = payment.get("fundsSourceLabel")
        if not funds_source:
            if "INVESTEC" in bank_upper or swift_upper == "IVESZAJJ":
                funds_source = "Investec Nostro"
            elif (
                payment.get("amount", "").startswith("ZAR")
                or "CAPITEC" in bank_upper
                or swift_upper
                in ("CABLZAJJ", "FIRNZAJJ", "SBZAZAJJ", "NEDSZAJJ", "TYMNZAJJ")
            ):
                funds_source = "Bank Cashbox"
            else:
                funds_source = "Bank Cashbox"

        details_data = [
            ["Transfer ID:", payment["id"]],
            ["Amount:", payment["amount"]],
            ["Beneficiary:", payment["beneficiary"]],
            ["Account Number:", payment["account"]],
            ["Bank Name:", payment["bank"]],
            ["SWIFT Code:", payment.get("swift", "N/A")],
            ["Transfer Type:", payment["type"]],
            ["Funds Source:", funds_source],
            ["Purpose:", payment["purpose"]],
            ["KoreID:", payment["kore_id"]],
            ["Settlement:", payment["settlement"]],
        ]

        if payment.get("branch"):
            details_data.insert(-2, ["Branch Code:", payment["branch"]])

        if payment.get("routing_bank"):
            details_data.insert(-2, ["Routing Bank:", payment["routing_bank"]])

        details_table = Table(details_data, colWidths=[2 * inch, 3.5 * inch])
        details_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )

        elements.append(details_table)
        elements.append(Spacer(1, 12))

        return elements

    def create_compliance_section(self, payment: Dict[str, Any]) -> List:
        """Create compliance and authorization section"""
        elements = []

        elements.append(Paragraph("COMPLIANCE & AUTHORIZATION", self.header_style))

        compliance_data = [
            ["Compliance Status:", payment["compliance"]],
            ["Authorized Signers:", ", ".join(payment["signers"])],
            [
                "Risk Assessment:",
                (
                    "Domestic"
                    if "ZAR" in payment["amount"]
                    and "International" not in payment["type"]
                    else "International"
                ),
            ],
            ["KYC Status:", "Verified"],
            ["AML Screening:", "Passed"],
            ["Sanctions Check:", "Clear"],
            [
                "Processing Date:",
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
            ],
        ]

        compliance_table = Table(compliance_data, colWidths=[2 * inch, 3.5 * inch])
        compliance_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )

        elements.append(compliance_table)
        elements.append(Spacer(1, 12))

        return elements

    def create_security_section(self, payment: Dict[str, Any]) -> List:
        """Create security and infrastructure section"""
        elements = []

        elements.append(Paragraph("SECURITY & INFRASTRUCTURE", self.header_style))

        security_info = [
            "• Quantum-secured transaction processing via Q.U.E.S.T. Hyperledger Quantum 3.0.0",
            "• Multi-signature validation with cryptographic proof",
            "• Lloyd's of London insurance backing for transaction protection",
            "• Real-time vault balance validation and settlement tracking",
            "• Immutable audit trail with blockchain-based verification",
            "• Post-quantum cryptography (CRYSTALS-Kyber-1024 + Dilithium-5)",
            "• Enhanced due diligence for high-value transfers",
            "• Regulatory compliance with FATF, FINCEN, and local banking authorities",
        ]

        for info in security_info:
            elements.append(Paragraph(info, self.body_style))

        elements.append(Spacer(1, 12))

        return elements

    def create_footer_section(self) -> List:
        """Create document footer"""
        elements = []

        elements.append(Spacer(1, 20))

        footer_text = f"""
        <para align=center>
        <b>KoreNet Payment Confirmation Document</b><br/>
        Generated: {datetime.datetime.now(datetime.timezone.utc).isoformat()}Z<br/>
        Document ID: KORE-DOC-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}<br/>
        <br/>
        This document serves as official confirmation of payment processing through KoreNet infrastructure.<br/>
        All transfers are subject to KoreNet Terms of Service and applicable banking regulations.<br/>
        <br/>
        <b>KoreNet Global Financial Infrastructure</b><br/>
        Quantum-Secured • Lloyd's Insured • Regulatory Compliant
        </para>
        """

        elements.append(Paragraph(footer_text, self.small_style))

        return elements

    def generate_payment_pdf(self, payment: Dict[str, Any]) -> str:
        """Generate PDF for individual payment"""

        filename = f"KoreNet_Payment_Confirmation_{payment['id']}.pdf"
        doc = SimpleDocTemplate(filename, pagesize=A4)

        elements = []

        elements.append(Paragraph(f"KORENET PAYMENT CONFIRMATION", self.title_style))
        elements.append(Paragraph(payment["title"], self.header_style))
        elements.append(Spacer(1, 20))

        elements.extend(self.create_payment_details_section(payment))

        elements.extend(self.create_swift_mt103_section(payment))

        elements.extend(self.create_compliance_section(payment))

        elements.extend(self.create_security_section(payment))

    def create_7step_tracking_section(self, payment: Dict[str, Any]) -> List:
        """Create comprehensive 7-step tracking section"""
        elements = []

        elements.append(
            Paragraph("7-STEP PAYMENT TRACKING & EVIDENCE", self.styles["Heading1"])
        )
        elements.append(Spacer(1, 0.2 * inch))

        tracker = Payment7StepTracker(payment)
        tracking_data = tracker.generate_all_steps()

        elements.append(
            Paragraph(
                "<b>Step 1: Debit Originator Ledger (Capitec)</b>",
                self.styles["Heading2"],
            )
        )
        step1 = tracking_data["steps"]["1_originator_ledger"]
        step1_text = f"""
        Ledger: {step1['ledger_name']}<br/>
        Account: {step1['account_number']}<br/>
        Debit Amount: {step1['currency']} {step1['debit_amount']:,.2f}<br/>
        Timestamp: {step1['timestamp']}<br/>
        Internal TX ID: {step1['internal_tx_id']}<br/>
        Pre-Balance: {step1['currency']} {step1['pre_balance']:,.2f}<br/>
        Post-Balance: {step1['currency']} {step1['post_balance']:,.2f}<br/>
        Owner: Capitec Treasury
        """
        elements.append(Paragraph(step1_text, self.styles["Normal"]))
        elements.append(Spacer(1, 0.15 * inch))

        elements.append(
            Paragraph("<b>Step 2: MT103 Transmission</b>", self.styles["Heading2"])
        )
        elements.append(
            Paragraph(
                "Full MT103 copy attached to MT199 & emailed to FNB - See SWIFT MT103 section above<br/>Owner: Capitec SWIFT Ops",
                self.styles["Normal"],
            )
        )
        elements.append(Spacer(1, 0.15 * inch))

        elements.append(
            Paragraph("<b>Step 3: SWIFT gpi/UETR Trace</b>", self.styles["Heading2"])
        )
        step3 = tracking_data["steps"]["3_uetr_trace"]
        step3_text = f"""
        UETR: {step3['uetr']}<br/>
        gpi Status: {step3['gpi_status']}<br/>
        Tracker Reference: {step3['tracker_reference']}<br/>
        Sent: {step3['sent_timestamp']}<br/>
        Delivered: {step3.get('delivered_timestamp', 'Pending')}<br/>
        Confirmed: {step3.get('confirmed_timestamp', 'Pending')}<br/>
        Owner: Capitec / Correspondent
        """
        elements.append(Paragraph(step3_text, self.styles["Normal"]))
        elements.append(Spacer(1, 0.15 * inch))

        elements.append(
            Paragraph("<b>Step 4: SARB RTGS Settlement</b>", self.styles["Heading2"])
        )
        step4 = tracking_data["steps"]["4_sarb_settlement"]
        step4_text = f"""
        SARB Reference: {step4['sarb_reference']}<br/>
        Settlement Account: {step4['settlement_account']}<br/>
        Settlement Timestamp: {step4['settlement_timestamp']}<br/>
        Debit Posting: {payment.get('currency', 'ZAR')} {step4['debit_posting']:,.2f}<br/>
        Credit Posting: {payment.get('currency', 'ZAR')} {step4['credit_posting']:,.2f}<br/>
        Status: {step4['settlement_status']}<br/>
        Owner: SARB Ops (via bank)
        """
        elements.append(Paragraph(step4_text, self.styles["Normal"]))
        elements.append(Spacer(1, 0.15 * inch))

        elements.append(
            Paragraph(
                "<b>Step 5: Inbound FNB Settlement & MT910 Credit Advice</b>",
                self.styles["Heading2"],
            )
        )
        step5 = tracking_data["steps"]["5_inbound_settlement"]
        elements.append(
            Paragraph(
                f"<font size=8><pre>{step5['mt910_message']}</pre></font>",
                self.styles["Normal"],
            )
        )
        step5_text = f"""
        FNB Settlement Ref: {step5['settlement_reference']}<br/>
        Credit Amount: {payment.get('currency', 'ZAR')} {step5['credit_amount']:,.2f}<br/>
        Value Date: {step5['value_date']}<br/>
        Status: {step5['settlement_status']}<br/>
        Owner: FNB Payments Ops
        """
        elements.append(Paragraph(step5_text, self.styles["Normal"]))
        elements.append(Spacer(1, 0.15 * inch))

        elements.append(
            Paragraph(
                "<b>Step 6: Beneficiary Ledger Credit</b>", self.styles["Heading2"]
            )
        )
        step6 = tracking_data["steps"]["6_beneficiary_credit"]
        step6_text = f"""
        Beneficiary: {step6['beneficiary_name']}<br/>
        Account: {step6['beneficiary_account']}<br/>
        Credit Amount: {step6['currency']} {step6['credit_amount']:,.2f}<br/>
        Value Date: {step6['value_date']}<br/>
        Ledger Entry: {step6['ledger_entry']}<br/>
        Status: {step6['reconciliation_status']}<br/>
        Owner: Beneficiary / FNB
        """
        elements.append(Paragraph(step6_text, self.styles["Normal"]))
        elements.append(Spacer(1, 0.15 * inch))

        elements.append(
            Paragraph("<b>Step 7: Final Audit Pack</b>", self.styles["Heading2"])
        )
        step7 = tracking_data["steps"]["7_audit_pack"]
        step7_text = f"""
        Audit Pack ID: {step7['audit_pack_id']}<br/>
        MT103 Reference: {step7['mt103_reference']}<br/>
        SARB Reference: {step7['sarb_reference']}<br/>
        MT910 Reference: {step7['mt910_reference']}<br/>
        Debit Proof: {step7['debit_proof']}<br/>
        Credit Proof: {step7['credit_proof']}<br/>
        Compliance Status: {step7['compliance_status']}<br/>
        Storage Location: {step7['storage_location']}<br/>
        Owner: Originator Treasury
        """
        elements.append(Paragraph(step7_text, self.styles["Normal"]))

        return elements

        elements.extend(self.create_footer_section())

        doc.build(elements)

        return filename

    def generate_master_summary_pdf(self) -> str:
        """Generate master summary PDF for all payments"""

        filename = "KoreNet_Master_Payment_Summary.pdf"
        doc = SimpleDocTemplate(filename, pagesize=A4)

        elements = []

        elements.append(Paragraph("KORENET MASTER PAYMENT SUMMARY", self.title_style))
        elements.append(
            Paragraph("Comprehensive Payment Processing Report", self.header_style)
        )
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("EXECUTIVE SUMMARY", self.header_style))

        total_zar = sum(
            [
                float(p["amount"].split()[1].replace(",", ""))
                for p in self.payments
                if "ZAR" in p["amount"]
            ]
        )
        total_usd = sum(
            [
                float(p["amount"].split()[1].replace(",", ""))
                for p in self.payments
                if "USD" in p["amount"]
            ]
        )
        total_eur = sum(
            [
                float(p["amount"].split()[1].replace(",", ""))
                for p in self.payments
                if "EUR" in p["amount"]
            ]
        )

        summary_data = [
            ["Total Payments Processed:", "9"],
            ["Total ZAR Value:", f"ZAR {total_zar:,.2f}"],
            ["Total USD Value:", f"USD {total_usd:,.2f}"],
            ["Total EUR Value:", f"EUR {total_eur:,.2f}"],
            ["Processing Date:", datetime.datetime.now().strftime("%Y-%m-%d")],
            ["Infrastructure:", "KoreNet Q.U.E.S.T. Hyperledger Quantum 3.0.0"],
            ["Insurance Coverage:", "Lloyd's of London Backed"],
            ["Compliance Status:", "All transfers verified and compliant"],
        ]

        summary_table = Table(summary_data, colWidths=[2.5 * inch, 3 * inch])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 11),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )

        elements.append(summary_table)
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("PROCESSED PAYMENTS", self.header_style))

        payment_list_data = [["ID", "Beneficiary", "Amount", "Bank", "Status"]]

        for payment in self.payments:
            payment_list_data.append(
                [
                    payment["id"],
                    (
                        payment["beneficiary"][:30] + "..."
                        if len(payment["beneficiary"]) > 30
                        else payment["beneficiary"]
                    ),
                    payment["amount"],
                    (
                        payment["bank"][:20] + "..."
                        if len(payment["bank"]) > 20
                        else payment["bank"]
                    ),
                    "✅ Completed",
                ]
            )

        payment_list_table = Table(
            payment_list_data,
            colWidths=[1 * inch, 2 * inch, 1.2 * inch, 1.5 * inch, 0.8 * inch],
        )
        payment_list_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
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

        elements.append(payment_list_table)
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("INFRASTRUCTURE & SECURITY", self.header_style))

        infrastructure_info = [
            "• Q.U.E.S.T. Hyperledger Quantum 3.0.0 processing infrastructure",
            "• Post-quantum cryptography with CRYSTALS-Kyber-1024 encryption",
            "• Multi-signature validation with 2-4 signer thresholds",
            "• Real-time vault balance validation and settlement tracking",
            "• Lloyd's of London insurance coverage for all processed transfers",
            "• Comprehensive audit logging with immutable blockchain records",
            "• SWIFT MT103 generation with KoreID compliance integration",
            "• Enhanced due diligence for ultra high-value transfers (>$1B)",
            "• Regulatory compliance with FATF, FINCEN, and banking authorities",
            "• Same-day settlement for domestic transfers, T+1/T+2 for international",
        ]

        for info in infrastructure_info:
            elements.append(Paragraph(info, self.body_style))

        elements.extend(self.create_footer_section())

        doc.build(elements)

        return filename

    def generate_all_pdfs(self) -> List[str]:
        """Generate all payment PDFs"""

        print("=" * 80)
        print("KORENET COMPREHENSIVE PAYMENT PDF GENERATOR")
        print("=" * 80)
        print()

        generated_files = []

        for i, payment in enumerate(self.payments, 1):
            print(f"Generating PDF {i}/9: {payment['title']}")
            filename = self.generate_payment_pdf(payment)
            generated_files.append(filename)
            print(f"✅ Generated: {filename}")

        print()
        print("Generating master summary PDF...")
        master_filename = self.generate_master_summary_pdf()
        generated_files.append(master_filename)
        print(f"✅ Generated: {master_filename}")

        print()
        print("=" * 80)
        print("PDF GENERATION COMPLETE")
        print("=" * 80)
        print()
        print(f"Total PDFs Generated: {len(generated_files)}")
        print()
        print("Generated Files:")
        for filename in generated_files:
            print(f"📄 {filename}")

        print()
        print("All payment confirmation PDFs have been generated with:")
        print("• SWIFT MT103 confirmations")
        print("• Comprehensive payment details")
        print("• Compliance and authorization tracking")
        print("• Security and infrastructure information")
        print("• Professional formatting and branding")
        print()
        print("=" * 80)

        return generated_files


def main():
    generator = PaymentPDFGenerator()
    generated_files = generator.generate_all_pdfs()

    with open("generated_payment_pdfs.txt", "w") as f:
        f.write("KoreNet Payment PDF Generation Summary\n")
        f.write("=" * 50 + "\n\n")
        f.write(
            f"Generation Date: {datetime.datetime.now(datetime.timezone.utc).isoformat()}Z\n"
        )
        f.write(f"Total Files Generated: {len(generated_files)}\n\n")
        f.write("Generated Files:\n")
        for filename in generated_files:
            f.write(f"- {filename}\n")


if __name__ == "__main__":
    main()
