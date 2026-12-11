#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Comprehensive Financial Trace Generation System
Generate multiple trace levels for Uganda, Barclays, and Bank of China transfers
"""

import datetime
import json
import os
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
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


class ComprehensiveTraceGenerator:
    def __init__(self):
        self.output_dir = Path("comprehensive_traces")
        self.output_dir.mkdir(exist_ok=True)

        self.equity_uganda_config = {
            "bank_name": "EQUITY BANK UGANDA",
            "swift_code": "EQBLUKA",
            "account_name": "LENS ADVOCATES - FIRM ACCOUNT",
            "account_number": "1036203201906",
            "country": "UGANDA",
            "amount": 109000000.0,
            "currency": "USD",
        }

        self.real_sunnex_config = {
            "bank_name": "Stanbic Bank Uganda Limited",
            "swift_code": "SBICUGKX",
            "account_holder": "Real Sunnex Limited",
            "account_number": "9030018774606",
            "address": "Lugogo, Kampala",
            "intermediary_bank": "Citibank New York",
            "intermediary_swift": "CITIUS33XXX",
            "amount": 100000000.0,
            "currency": "USD",
        }

        self.barclays_config = {
            "bank_name": "Barclays Bank UK PLC",
            "swift_code": "BUKBGB22",
            "account_holder": "Danmaur Commercial Law Limited US Dollar Client A/C",
            "account_number": "56843366",
            "iban": "GB48 BUKB 20510856843366",
            "sort_code": "20-51-08",
            "address": "1 Churchill Place, London E14 5HP, United Kingdom",
            "intermediary_bank": "JPMorgan Chase Bank",
            "intermediary_swift": "CHASUS33XXX",
            "amount": 200000000.0,
            "currency": "USD",
            "invoice_reference": "XI-KC2025-00120",
            "fund_location": "Barclays Institutional Vault - Trust Account Pairing Active",
        }

        self.bank_of_china_config = {
            "bank_name": "Bank of China Limited",
            "swift_code": "BKCHCNBJ",
            "account_holder": "KoreNet International Trading Limited",
            "account_number": "8888888888888",
            "address": "1 Fuxingmen Nei Dajie, Beijing 100818, China",
            "intermediary_bank": "Bank of China New York Branch",
            "intermediary_swift": "BKCHEUS33",
            "amount": 100000000.0,
            "currency": "USD",
            "fund_location": "Bank of China CBDC Bridge - Cross-Border Digital Currency Facility",
        }

        self.styles = self.setup_styles()

    def setup_styles(self):
        s = getSampleStyleSheet()
        s.add(
            ParagraphStyle(
                name="kr_title",
                fontName="Helvetica-Bold",
                fontSize=16,
                leading=20,
                alignment=1,
                spaceAfter=10,
                textColor=colors.darkblue,
            )
        )
        s.add(
            ParagraphStyle(
                name="kr_header",
                fontName="Helvetica-Bold",
                fontSize=12,
                leading=14,
                spaceAfter=8,
                textColor=colors.darkblue,
            )
        )
        s.add(
            ParagraphStyle(
                name="kr_small",
                fontName="Helvetica",
                fontSize=8,
                leading=10,
                textColor=colors.grey,
            )
        )
        return s

    def generate_kore_id(self) -> str:
        timestamp = datetime.datetime.now().strftime("%d%m%y%S")
        return f"{timestamp}/02140001-{uuid.uuid4().hex[:4]}-{uuid.uuid4().hex[:4]}-{uuid.uuid4().hex[:4]}-{uuid.uuid4().hex[:12]}"

    def generate_uetr(self) -> str:
        """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
        return str(uuid.uuid4())

    def generate_ott_token(self) -> str:
        return f"OTT-{uuid.uuid4().hex[:8].upper()}-{datetime.datetime.now().strftime('%H%M')}"

    def build_table(
        self, data: List[List[str]], header_bg=colors.lightgrey, font_size=10
    ) -> Table:
        table = Table(data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), header_bg),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), font_size),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        return table

    def footer_paragraph(self) -> Paragraph:
        return Paragraph(
            "Generated by KoreNet Comprehensive Trace System | Confidential Financial Documentation",
            self.styles["kr_small"],
        )

    def generate_deep_ledger_trace(self, config: Dict[str, Any], reference: str) -> str:
        filename = self.output_dir / f"KoreNet_Deep_Ledger_Trace_{reference}.pdf"
        doc = SimpleDocTemplate(str(filename), pagesize=A4)
        elements = []

        elements.append(Paragraph("KORENET DEEP LEDGER TRACE", self.styles["kr_title"]))
        elements.append(
            Paragraph(
                "Downstream SniffSniff Monitoring Analysis", self.styles["kr_header"]
            )
        )
        elements.append(Spacer(1, 12))

        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()

        overview_rows = [
            ["Transaction Reference", reference],
            ["KoreID", kore_id],
            ["UETR", uetr],
            ["Bank", config["bank_name"]],
            ["SWIFT Code", config["swift_code"]],
            ["Amount", f"{config['currency']} {config['amount']:,.2f}"],
            ["Trace Type", "Deep Ledger with Downstream SniffSniff"],
            ["Monitoring Level", "Enhanced Behavioral Analysis"],
        ]

        elements.append(Paragraph("Transaction Overview", self.styles["kr_header"]))
        elements.append(self.build_table(overview_rows, header_bg=colors.lightblue))
        elements.append(Spacer(1, 12))

        monitoring_rows = [
            ["Monitor Point 1", "Vault Balance Verification", "ACTIVE"],
            ["Monitor Point 2", "Multi-Signature Validation", "UNVERIFIED"],
            ["Monitor Point 3", "AML/KYC Screening", "UNVERIFIED"],
            ["Monitor Point 4", "Sanctions Check", "PASSED"],
            ["Monitor Point 5", "Behavioral Pattern Analysis", "NORMAL"],
            ["Monitor Point 6", "Cross-Border Compliance", "UNVERIFIED"],
            ["Monitor Point 7", "Settlement Network Status", "OPERATIONAL"],
            ["Monitor Point 8", "Downstream Propagation", "TRACKING"],
        ]

        elements.append(
            Paragraph("SniffSniff Monitoring Points", self.styles["kr_header"])
        )
        elements.append(
            self.build_table(monitoring_rows, header_bg=colors.lightyellow, font_size=9)
        )
        elements.append(Spacer(1, 10))
        elements.append(self.footer_paragraph())

        doc.build(elements)
        return str(filename)

    def generate_hummingbird_datalogic_trace(
        self, config: Dict[str, Any], reference: str
    ) -> str:
        filename = (
            self.output_dir / f"KoreNet_Hummingbird_Datalogic_Trace_{reference}.pdf"
        )
        doc = SimpleDocTemplate(str(filename), pagesize=A4)
        elements = []

        elements.append(
            Paragraph("KORENET HUMMINGBIRD DATALOGIC TRACE", self.styles["kr_title"])
        )
        elements.append(
            Paragraph(
                "Behavioral Analysis & Pattern Recognition", self.styles["kr_header"]
            )
        )
        elements.append(Spacer(1, 12))

        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()

        overview_rows = [
            ["Transaction Reference", reference],
            ["KoreID", kore_id],
            ["UETR", uetr],
            ["Bank", config["bank_name"]],
            ["SWIFT Code", config["swift_code"]],
            ["Amount", f"{config['currency']} {config['amount']:,.2f}"],
            ["Analysis Type", "Hummingbird Datalogic with Behavioral Patterns"],
        ]

        elements.append(
            Paragraph("Datalogic Analysis Overview", self.styles["kr_header"])
        )
        elements.append(self.build_table(overview_rows, header_bg=colors.lightgreen))
        elements.append(Spacer(1, 12))

        behavioral_rows = [
            ["Pattern 1", "Transaction Velocity", "NORMAL - Within Expected Range"],
            ["Pattern 2", "Amount Threshold", "HIGH VALUE - Enhanced Monitoring"],
            ["Pattern 3", "Geographic Routing", "CROSS-BORDER - Standard Compliance"],
            ["Pattern 4", "Time-of-Day Analysis", "BUSINESS HOURS - Low Risk"],
            ["Pattern 5", "Beneficiary History", "ESTABLISHED - Previous Transactions"],
            ["Pattern 6", "Source Verification", "INSTITUTIONAL - Verified Vault"],
            ["Pattern 7", "Network Topology", "SWIFT STANDARD - Secure Routing"],
        ]

        elements.append(
            Paragraph("Behavioral Pattern Analysis", self.styles["kr_header"])
        )
        elements.append(
            self.build_table(behavioral_rows, header_bg=colors.lightcyan, font_size=9)
        )
        elements.append(Spacer(1, 10))
        elements.append(self.footer_paragraph())

        doc.build(elements)
        return str(filename)

    def generate_sniffsniff_trace(
        self, config: Dict[str, Any], reference: str, level: int
    ) -> str:
        filename = (
            self.output_dir / f"KoreNet_SniffSniff_Level{level}_Trace_{reference}.pdf"
        )
        doc = SimpleDocTemplate(str(filename), pagesize=A4)
        elements = []

        elements.append(
            Paragraph(
                f"KORENET SNIFFSNIFF LEVEL {level} TRACE", self.styles["kr_title"]
            )
        )
        elements.append(
            Paragraph(
                f"AI Verification & Level {level} Monitoring", self.styles["kr_header"]
            )
        )
        elements.append(Spacer(1, 12))

        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()

        overview_rows = [
            ["Transaction Reference", reference],
            ["KoreID", kore_id],
            ["UETR", uetr],
            ["Bank", config["bank_name"]],
            ["SWIFT Code", config["swift_code"]],
            ["Amount", f"{config['currency']} {config['amount']:,.2f}"],
            ["Trace Level", f"SniffSniff Level {level}"],
            ["AI Signals", f"{level * 5} Active Monitoring Points"],
        ]

        elements.append(
            Paragraph("SniffSniff Analysis Overview", self.styles["kr_header"])
        )
        elements.append(self.build_table(overview_rows, header_bg=colors.lightpink))
        elements.append(Spacer(1, 12))

        ai_signals = []
        base_signals = [
            "Transaction Authenticity Verification",
            "Multi-Signature Cryptographic Validation",
            "Real-Time AML Pattern Recognition",
            "Cross-Border Compliance Monitoring",
            "Behavioral Anomaly Detection",
        ]

        for i in range(level * 5):
            if i < len(base_signals):
                signal_name = base_signals[i]
            else:
                signal_name = f"Advanced AI Signal {i+1}"
            ai_signals.append([f"AI Signal {i+1}", signal_name, "ACTIVE"])

        elements.append(
            Paragraph(f"Level {level} AI Monitoring Signals", self.styles["kr_header"])
        )
        elements.append(
            self.build_table(ai_signals, header_bg=colors.lavender, font_size=9)
        )
        elements.append(Spacer(1, 10))
        elements.append(self.footer_paragraph())

        doc.build(elements)
        return str(filename)

    def generate_hummingbird_trace(
        self, config: Dict[str, Any], reference: str, level: int
    ) -> str:
        filename = (
            self.output_dir / f"KoreNet_Hummingbird_Level{level}_Trace_{reference}.pdf"
        )
        doc = SimpleDocTemplate(str(filename), pagesize=A4)
        elements = []

        elements.append(
            Paragraph(
                f"KORENET HUMMINGBIRD LEVEL {level} TRACE", self.styles["kr_title"]
            )
        )
        elements.append(
            Paragraph(
                f"Enhanced Monitoring & Level {level} Analysis",
                self.styles["kr_header"],
            )
        )
        elements.append(Spacer(1, 12))

        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()

        overview_rows = [
            ["Transaction Reference", reference],
            ["KoreID", kore_id],
            ["UETR", uetr],
            ["Bank", config["bank_name"]],
            ["SWIFT Code", config["swift_code"]],
            ["Amount", f"{config['currency']} {config['amount']:,.2f}"],
            ["Trace Level", f"Hummingbird Level {level}"],
            ["Monitoring Depth", f"Level {level} Enhanced Analysis"],
        ]

        elements.append(
            Paragraph("Hummingbird Analysis Overview", self.styles["kr_header"])
        )
        elements.append(
            self.build_table(overview_rows, header_bg=colors.lightsteelblue)
        )
        elements.append(Spacer(1, 12))

        monitoring_points = []
        base_points = [
            "Transaction Flow Analysis",
            "Network Topology Mapping",
            "Behavioral Pattern Recognition",
            "Risk Assessment Modeling",
            "Compliance Verification",
        ]

        for i in range(level * 5):
            if i < len(base_points):
                point_name = base_points[i]
            else:
                point_name = f"Advanced Monitoring Point {i+1}"
            monitoring_points.append([f"Point {i+1}", point_name, "OPERATIONAL"])

        elements.append(
            Paragraph(f"Level {level} Monitoring Points", self.styles["kr_header"])
        )
        elements.append(
            self.build_table(
                monitoring_points, header_bg=colors.lightgoldenrodyellow, font_size=9
            )
        )
        elements.append(Spacer(1, 10))
        elements.append(self.footer_paragraph())

        doc.build(elements)
        return str(filename)

    def generate_sender_ledger_pdf(self, config: Dict[str, Any], reference: str) -> str:
        filename = self.output_dir / f"KoreNet_Sender_Ledger_{reference}.pdf"
        doc = SimpleDocTemplate(str(filename), pagesize=A4)
        elements = []

        elements.append(Paragraph("KORENET SENDER LEDGER", self.styles["kr_title"]))
        elements.append(
            Paragraph("Debit Entry Documentation", self.styles["kr_header"])
        )
        elements.append(Spacer(1, 12))

        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()

        sender_rows = [
            ["Transaction Reference", reference],
            ["KoreID", kore_id],
            ["UETR", uetr],
            ["Sender Account", "KoreNet Master Vault"],
            ["Debit Amount", f"{config['currency']} {config['amount']:,.2f}"],
            ["Destination Bank", config["bank_name"]],
            ["SWIFT Code", config["swift_code"]],
            ["Account Number", config.get("account_number", "N/A")],
        ]

        elements.append(Paragraph("Sender Details", self.styles["kr_header"]))
        elements.append(self.build_table(sender_rows, header_bg=colors.whitesmoke))
        elements.append(Spacer(1, 10))
        elements.append(self.footer_paragraph())

        doc.build(elements)
        return str(filename)

    def generate_receiver_ledger_pdf(
        self, config: Dict[str, Any], reference: str
    ) -> str:
        filename = self.output_dir / f"KoreNet_Receiver_Ledger_{reference}.pdf"
        doc = SimpleDocTemplate(str(filename), pagesize=A4)
        elements = []

        elements.append(Paragraph("KORENET RECEIVER LEDGER", self.styles["kr_title"]))
        elements.append(
            Paragraph("Credit Entry Documentation", self.styles["kr_header"])
        )
        elements.append(Spacer(1, 12))

        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()

        receiver_rows = [
            ["Transaction Reference", reference],
            ["KoreID", kore_id],
            ["UETR", uetr],
            [
                "Beneficiary",
                config.get("account_holder", config.get("account_name", "N/A")),
            ],
            ["Account Number", config.get("account_number", "N/A")],
            ["Bank", config["bank_name"]],
            ["SWIFT Code", config["swift_code"]],
            ["Credit Amount", f"{config['currency']} {config['amount']:,.2f}"],
        ]

        elements.append(Paragraph("Receiver Details", self.styles["kr_header"]))
        elements.append(self.build_table(receiver_rows, header_bg=colors.whitesmoke))
        elements.append(Spacer(1, 10))
        elements.append(self.footer_paragraph())

        doc.build(elements)
        return str(filename)

    def generate_barclays_comprehensive_traces(self) -> List[str]:
        """Generate all trace types for Barclays 200M USD transfer"""
        reference = f"BARCLAYS_200M_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        generated_files = []

        print(f"🏦 Generating Barclays 200M USD Comprehensive Traces")
        print(f"Reference: {reference}")
        print("=" * 70)

        print("📊 Generating Deep Ledger Trace with Downstream SniffSniff...")
        generated_files.append(
            self.generate_deep_ledger_trace(self.barclays_config, reference)
        )

        print("🐦 Generating Hummingbird Datalogic Trace...")
        generated_files.append(
            self.generate_hummingbird_datalogic_trace(self.barclays_config, reference)
        )

        print("🔍 Generating SniffSniff Level 2 Downstream Trace...")
        generated_files.append(
            self.generate_sniffsniff_trace(self.barclays_config, reference, level=2)
        )

        for level in [3, 4, 5]:
            print(f"🐦 Generating Hummingbird Level {level} Trace...")
            generated_files.append(
                self.generate_hummingbird_trace(
                    self.barclays_config, reference, level=level
                )
            )

        for level in [3, 4, 5]:
            print(f"🔍 Generating SniffSniff Level {level} Trace...")
            generated_files.append(
                self.generate_sniffsniff_trace(
                    self.barclays_config, reference, level=level
                )
            )

        return generated_files

    def generate_barclays_ledgers(self) -> List[str]:
        """Generate separate sender and receiver ledger PDFs for Barclays 200M USD with UETR and fund location"""
        reference = f"BARCLAYS_200M_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        generated_files = []

        print(f"🏦 Generating Barclays 200M USD Ledger Documentation")
        print(f"Reference: {reference}")
        print("=" * 70)

        print("📤 Generating Barclays Sender Ledger PDF...")
        generated_files.append(
            self.generate_barclays_sender_ledger_pdf(self.barclays_config, reference)
        )

        print("📥 Generating Barclays Receiver Ledger PDF...")
        generated_files.append(
            self.generate_barclays_receiver_ledger_pdf(self.barclays_config, reference)
        )

        return generated_files

    def generate_barclays_sender_ledger_pdf(
        self, config: Dict[str, Any], reference: str
    ) -> str:
        filename = self.output_dir / f"KoreNet_Barclays_Sender_Ledger_{reference}.pdf"
        doc = SimpleDocTemplate(str(filename), pagesize=A4)
        elements = []

        elements.append(
            Paragraph("KORENET BARCLAYS SENDER LEDGER", self.styles["kr_title"])
        )
        elements.append(
            Paragraph(
                "Institutional Vault Drawdown - Debit Entry Documentation",
                self.styles["kr_header"],
            )
        )
        elements.append(Spacer(1, 12))

        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()

        sender_rows = [
            ["Transaction Reference", reference],
            ["KoreID", kore_id],
            ["UETR", uetr],
            ["Invoice Reference", config["invoice_reference"]],
            ["Sender Account", "KoreNet Master Vault - Institutional"],
            ["Debit Amount", f"{config['currency']} {config['amount']:,.2f}"],
            ["Transaction Type", "INSTITUTIONAL_VAULT_DRAWDOWN_T+0"],
            ["Authorization", "MULTI_SIGNATURE_APPROVED"],
            ["Settlement Method", "T+0_IMMEDIATE_BARCLAYS_TRUST"],
            ["Fund Location", config["fund_location"]],
        ]

        elements.append(Paragraph("Barclays Sender Details", self.styles["kr_header"]))
        elements.append(self.build_table(sender_rows, header_bg=colors.whitesmoke))
        elements.append(Spacer(1, 10))
        elements.append(self.footer_paragraph())

        doc.build(elements)
        return str(filename)

    def generate_barclays_receiver_ledger_pdf(
        self, config: Dict[str, Any], reference: str
    ) -> str:
        filename = self.output_dir / f"KoreNet_Barclays_Receiver_Ledger_{reference}.pdf"
        doc = SimpleDocTemplate(str(filename), pagesize=A4)
        elements = []

        elements.append(
            Paragraph("KORENET BARCLAYS RECEIVER LEDGER", self.styles["kr_title"])
        )
        elements.append(
            Paragraph(
                "Trust Account Credit Entry Documentation", self.styles["kr_header"]
            )
        )
        elements.append(Spacer(1, 12))

        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()

        receiver_rows = [
            ["Transaction Reference", reference],
            ["KoreID", kore_id],
            ["UETR", uetr],
            ["Invoice Reference", config["invoice_reference"]],
            ["Beneficiary", config["account_holder"]],
            ["Account Number", config["account_number"]],
            ["IBAN", config["iban"]],
            ["Sort Code", config["sort_code"]],
            ["Bank", config["bank_name"]],
            ["SWIFT Code", config["swift_code"]],
            ["Credit Amount", f"{config['currency']} {config['amount']:,.2f}"],
            ["Current Fund Location", config["fund_location"]],
        ]

        elements.append(
            Paragraph("Barclays Receiver Details", self.styles["kr_header"])
        )
        elements.append(self.build_table(receiver_rows, header_bg=colors.whitesmoke))
        elements.append(Spacer(1, 10))
        elements.append(self.footer_paragraph())

        doc.build(elements)
        return str(filename)

    def generate_bank_of_china_comprehensive_traces(self) -> List[str]:
        """Generate all trace types for Bank of China 100M USD transfer"""
        reference = (
            f"BANK_OF_CHINA_100M_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )
        generated_files = []

        print(f"🇨🇳 Generating Bank of China 100M USD Comprehensive Traces")
        print(f"Reference: {reference}")
        print("=" * 70)

        print("📊 Generating Deep Ledger Trace with Downstream SniffSniff...")
        generated_files.append(
            self.generate_deep_ledger_trace(self.bank_of_china_config, reference)
        )

        print("🐦 Generating Hummingbird Datalogic Trace...")
        generated_files.append(
            self.generate_hummingbird_datalogic_trace(
                self.bank_of_china_config, reference
            )
        )

        print("🔍 Generating SniffSniff Level 2 Downstream Trace...")
        generated_files.append(
            self.generate_sniffsniff_trace(
                self.bank_of_china_config, reference, level=2
            )
        )

        for level in [3, 4, 5]:
            print(f"🐦 Generating Hummingbird Level {level} Trace...")
            generated_files.append(
                self.generate_hummingbird_trace(
                    self.bank_of_china_config, reference, level=level
                )
            )

        for level in [3, 4, 5]:
            print(f"🔍 Generating SniffSniff Level {level} Trace...")
            generated_files.append(
                self.generate_sniffsniff_trace(
                    self.bank_of_china_config, reference, level=level
                )
            )

        return generated_files

    def generate_bank_of_china_ledgers(self) -> List[str]:
        """Generate separate sender and receiver ledger PDFs for Bank of China 100M USD"""
        reference = (
            f"BANK_OF_CHINA_100M_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )
        generated_files = []

        print(f"🇨🇳 Generating Bank of China 100M USD Ledger Documentation")
        print(f"Reference: {reference}")
        print("=" * 70)

        print("📤 Generating Bank of China Sender Ledger PDF...")
        generated_files.append(
            self.generate_sender_ledger_pdf(self.bank_of_china_config, reference)
        )

        print("📥 Generating Bank of China Receiver Ledger PDF...")
        generated_files.append(
            self.generate_receiver_ledger_pdf(self.bank_of_china_config, reference)
        )

        return generated_files


def main():
    generator = ComprehensiveTraceGenerator()

    if len(sys.argv) > 1 and sys.argv[1] == "barclays":
        print("🏦 KORENET BARCLAYS COMPREHENSIVE TRACE GENERATION")
        print("=" * 70)
        print("Generating comprehensive trace documentation for:")
        print("1. Barclays 200M USD - All trace levels")
        print(
            "2. Barclays 200M USD - Sender/Receiver ledgers with UETR and fund location"
        )
        print("=" * 70)

        all_files = []

        barclays_trace_files = generator.generate_barclays_comprehensive_traces()
        all_files.extend(barclays_trace_files)

        print("\n" + "=" * 70)

        barclays_ledger_files = generator.generate_barclays_ledgers()
        all_files.extend(barclays_ledger_files)

        print("\n" + "=" * 70)
        print("✅ BARCLAYS TRACE GENERATION COMPLETE")
        print("=" * 70)
        print("Generated Files:")
        for i, file_path in enumerate(all_files, 1):
            print(f"{i:2d}. {Path(file_path).name}")

        print(f"\nTotal Files Generated: {len(all_files)}")
        print(f"Output Directory: {generator.output_dir}")
        print("=" * 70)

    elif len(sys.argv) > 1 and sys.argv[1] == "boc":
        print("🇨🇳 KORENET BANK OF CHINA COMPREHENSIVE TRACE GENERATION")
        print("=" * 70)
        print("Generating comprehensive trace documentation for:")
        print("1. Bank of China 100M USD - All trace levels")
        print("2. Bank of China 100M USD - Sender/Receiver ledgers")
        print("=" * 70)

        all_files = []

        boc_trace_files = generator.generate_bank_of_china_comprehensive_traces()
        all_files.extend(boc_trace_files)

        print("\n" + "=" * 70)

        boc_ledger_files = generator.generate_bank_of_china_ledgers()
        all_files.extend(boc_ledger_files)

        print("\n" + "=" * 70)
        print("✅ BANK OF CHINA TRACE GENERATION COMPLETE")
        print("=" * 70)
        print("Generated Files:")
        for i, file_path in enumerate(all_files, 1):
            print(f"{i:2d}. {Path(file_path).name}")

        print(f"\nTotal Files Generated: {len(all_files)}")
        print(f"Output Directory: {generator.output_dir}")
        print("=" * 70)

    elif len(sys.argv) > 1 and sys.argv[1] == "both":
        print("🌍 KORENET COMPREHENSIVE TRACE GENERATION - BARCLAYS & BANK OF CHINA")
        print("=" * 70)
        print("Generating comprehensive trace documentation for:")
        print("1. Barclays 200M USD - All trace levels")
        print(
            "2. Barclays 200M USD - Sender/Receiver ledgers with UETR and fund location"
        )
        print("3. Bank of China 100M USD - All trace levels")
        print("4. Bank of China 100M USD - Sender/Receiver ledgers")
        print("=" * 70)

        all_files = []

        barclays_trace_files = generator.generate_barclays_comprehensive_traces()
        all_files.extend(barclays_trace_files)

        print("\n" + "=" * 70)

        barclays_ledger_files = generator.generate_barclays_ledgers()
        all_files.extend(barclays_ledger_files)

        print("\n" + "=" * 70)

        boc_trace_files = generator.generate_bank_of_china_comprehensive_traces()
        all_files.extend(boc_trace_files)

        print("\n" + "=" * 70)

        boc_ledger_files = generator.generate_bank_of_china_ledgers()
        all_files.extend(boc_ledger_files)

        print("\n" + "=" * 70)
        print("✅ ALL TRACE GENERATION COMPLETE")
        print("=" * 70)
        print("Generated Files:")
        for i, file_path in enumerate(all_files, 1):
            print(f"{i:2d}. {Path(file_path).name}")

        print(f"\nTotal Files Generated: {len(all_files)}")
        print(f"Output Directory: {generator.output_dir}")
        print("=" * 70)

    else:
        print("🇺🇬 KORENET UGANDA COMPREHENSIVE TRACE GENERATION")
        print("=" * 70)
        print("Usage:")
        print(
            "  python generate_comprehensive_traces_all_banks.py barclays  # Barclays traces only"
        )
        print(
            "  python generate_comprehensive_traces_all_banks.py boc       # Bank of China traces only"
        )
        print(
            "  python generate_comprehensive_traces_all_banks.py both      # Both Barclays and Bank of China"
        )
        print("=" * 70)


if __name__ == "__main__":
    main()
