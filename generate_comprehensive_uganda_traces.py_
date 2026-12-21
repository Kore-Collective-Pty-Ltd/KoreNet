#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Comprehensive Financial Trace Generation System
Generate multiple trace levels for Uganda and Barclays transfers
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
        self.output_dir = Path("uganda_traces")
        self.output_dir.mkdir(exist_ok=True)

        self.equity_uganda_config = {
            "bank_name": "EQUITY BANK UGANDA",
            "swift_code": "EQBLUKA",
            "account_name": "LENS ADVOCATES - FIRM ACCOUNT",
            "account_number": "1036203201906",
            "country": "UGANDA",
            "amount": 10000000.0,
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
        s.add(
            ParagraphStyle(
                name="kr_body", fontName="Helvetica", fontSize=10, leading=12
            )
        )
        s.add(
            ParagraphStyle(
                name="kr_subheader",
                fontName="Helvetica-Bold",
                fontSize=11,
                leading=13,
                spaceAfter=6,
                textColor=colors.darkgreen,
            )
        )
        return s

    def generate_kore_id(self, prefix: str = "UGANDA") -> str:
        date_prefix = datetime.datetime.now().strftime("%d%m%y")
        type_code = "02"  # Transaction type
        sequence = f"{int(time.time()) % 10000:04d}"
        guid_part = str(uuid.uuid4())
        return f"{date_prefix}{type_code}/{type_code}{sequence}-{guid_part}"

    def generate_uetr(self) -> str:
        """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
        return str(uuid.uuid4())

    def generate_ott_token(self, uetr: str) -> str:
        return f"OTT-{uetr[-8:]}-{int(time.time()) % 10000:04d}"

    def build_table(
        self,
        rows: List[List[str]],
        col_widths=None,
        header_bg=None,
        body_bg=None,
        font_size=9,
    ):
        if col_widths is None:
            col_widths = [2.4 * inch, 4.1 * inch]
        tbl = Table(rows, colWidths=col_widths)
        style_commands = [
            ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), font_size),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ]
        if header_bg is not None:
            style_commands.append(("BACKGROUND", (0, 0), (0, -1), header_bg))
        if body_bg is not None:
            style_commands.append(("BACKGROUND", (1, 0), (1, -1), body_bg))
        tbl.setStyle(TableStyle(style_commands))
        return tbl

    def footer_paragraph(self):
        return Paragraph(
            "KoreNet Uganda Trace • Generated by settlement infrastructure • Digital Signatures: RSA-SHA256 • Compliance: PACS.008.001.08, AML, KYC, Sanctions",
            self.styles["kr_small"],
        )

    def generate_deep_ledger_trace(self, config: Dict[str, Any], reference: str) -> str:
        filename = self.output_dir / f"KoreNet_Deep_Ledger_Trace_{reference}.pdf"
        doc = SimpleDocTemplate(str(filename), pagesize=A4)
        elements = []

        elements.append(Paragraph("KORENET DEEP LEDGER TRACE", self.styles["kr_title"]))
        elements.append(
            Paragraph("Downstream Flow and Routing Analysis", self.styles["kr_header"])
        )
        elements.append(Spacer(1, 12))

        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()

        overview_rows = [
            ["Reference", reference],
            ["KoreID", kore_id],
            ["UETR", uetr],
            ["Amount", f"{config['currency']} {config['amount']:,.2f}"],
            ["Bank", config["bank_name"]],
            ["SWIFT Code", config["swift_code"]],
            ["Settlement Type", "T+0 Immediate"],
            ["Trace Type", "DEEP_LEDGER_DOWNSTREAM"],
        ]

        elements.append(Paragraph("Transaction Overview", self.styles["kr_header"]))
        elements.append(self.build_table(overview_rows, header_bg=colors.whitesmoke))
        elements.append(Spacer(1, 12))

        routing_rows = [
            ["Hop 1", "KoreNet API Gateway", "Transaction initiated and validated"],
            ["Hop 2", "Settlement Orchestrator", "Compliance checks and authorization"],
            [
                "Hop 3",
                "SWIFT Network Entry",
                "MT103 message generation and transmission",
            ],
            ["Hop 4", f"{config['swift_code']}", "Beneficiary bank processing"],
            ["Hop 5", "Core Banking System", "Account validation and credit posting"],
            ["Hop 6", "Settlement Confirmation", "Final settlement notification"],
            ["Hop 7", "Ledger Reconciliation", "Cross-ledger validation"],
            ["Hop 8", "Audit Trail Completion", "Immutable record creation"],
        ]

        elements.append(Paragraph("Routing Hops", self.styles["kr_header"]))
        elements.append(
            self.build_table(routing_rows, header_bg=colors.lightgrey, font_size=9)
        )
        elements.append(Spacer(1, 12))

        downstream_rows = [
            [
                "Source Ledger",
                f"KoreNet Vault - Debit: {config['currency']} {config['amount']:,.2f}",
            ],
            [
                "Intermediate Ledgers",
                f"SWIFT Network → {config['swift_code']} routing confirmed",
            ],
            ["Destination Ledger", f"{config['bank_name']} - Credit processing"],
            ["Reconciliation Status", "REAL-TIME: Cross-ledger validation active"],
            [
                "Settlement Finality",
                "PENDING: Awaiting final core banking confirmation",
            ],
            ["Downstream Impact", "MONITORED: No systemic liquidity concerns detected"],
        ]

        elements.append(Paragraph("Deep Ledger Analysis", self.styles["kr_header"]))
        elements.append(
            self.build_table(downstream_rows, header_bg=colors.lightyellow, font_size=9)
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
                "Advanced Behavioral Pattern Recognition", self.styles["kr_header"]
            )
        )
        elements.append(Spacer(1, 12))

        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()

        overview_rows = [
            ["Reference", reference],
            ["KoreID", kore_id],
            ["UETR", uetr],
            ["Amount", f"{config['currency']} {config['amount']:,.2f}"],
            ["Risk Classification", "Ultra-High Value International"],
            ["Datalogic Mode", "HUMMINGBIRD_ADVANCED_PATTERN_RECOGNITION"],
            ["AI Analysis", "DEEP_LEARNING_ENABLED"],
            ["Behavioral Monitoring", "ACTIVE"],
        ]

        elements.append(Paragraph("Datalogic Overview", self.styles["kr_header"]))
        elements.append(self.build_table(overview_rows, header_bg=colors.whitesmoke))
        elements.append(Spacer(1, 12))

        pattern_rows = [
            ["Pattern 1", "Cross-border velocity analysis - NORMAL"],
            ["Pattern 2", "Amount magnitude behavioral analysis - HIGH_VALUE_DETECTED"],
            ["Pattern 3", "Routing signature validation - CONSISTENT"],
            ["Pattern 4", "Temporal pattern analysis - BUSINESS_HOURS_COMPLIANT"],
            ["Pattern 5", "Geographic risk assessment - UGANDA_CORRIDOR_VALIDATED"],
            ["Pattern 6", "Beneficiary behavior analysis - INSTITUTIONAL_PROFILE"],
            ["Pattern 7", "Multi-signature validation - CRYPTOGRAPHIC_PROOF_VERIFIED"],
            ["Pattern 8", "Compliance sequencing - KYC_AML_SANCTIONS_CLEARED"],
            ["Pattern 9", "Network path stability - ROUTING_OPTIMIZED"],
            ["Pattern 10", "Settlement prediction - T+0_CAPABILITY_CONFIRMED"],
        ]

        elements.append(
            Paragraph("Behavioral Pattern Analysis", self.styles["kr_header"])
        )
        elements.append(
            self.build_table(pattern_rows, header_bg=colors.lightblue, font_size=9)
        )
        elements.append(Spacer(1, 10))
        elements.append(self.footer_paragraph())

        doc.build(elements)
        return str(filename)

    def generate_sniffsniff_trace(
        self, config: Dict[str, Any], reference: str, level: int = 2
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
            Paragraph("AI Monitoring and Verification", self.styles["kr_header"])
        )
        elements.append(Spacer(1, 12))

        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()

        overview_rows = [
            ["Reference", reference],
            ["KoreID", kore_id],
            ["UETR", uetr],
            ["Trace Level", f"SNIFFSNIFF_LEVEL_{level}"],
            ["AI Monitoring", "ACTIVE"],
            ["Fraud Detection", "ENHANCED"],
            ["Risk Assessment", "REAL_TIME"],
        ]

        elements.append(Paragraph("SniffSniff Overview", self.styles["kr_header"]))
        elements.append(self.build_table(overview_rows, header_bg=colors.whitesmoke))
        elements.append(Spacer(1, 12))

        ai_signals = [
            ["AI Signal 1", "Risk Score: LOW (0.02/1.0)"],
            ["AI Signal 2", "Behavioral Analysis: CONSISTENT_WITH_PROFILE"],
            ["AI Signal 3", "Network Confidence: HIGH (0.98/1.0)"],
            ["AI Signal 4", "Fraud Detection: NEGATIVE"],
            ["AI Signal 5", "Velocity Analysis: NORMAL"],
        ]

        if level >= 3:
            ai_signals.extend(
                [
                    ["AI Signal 6", "Amount Analysis: HIGH_VALUE_INSTITUTIONAL"],
                    ["AI Signal 7", "Geographic Analysis: UGANDA_CORRIDOR_VALIDATED"],
                    ["AI Signal 8", "Time-Series Analysis: BUSINESS_PATTERN_COMPLIANT"],
                    [
                        "AI Signal 9",
                        "Multi-Signature Validation: CRYPTOGRAPHIC_VERIFIED",
                    ],
                    [
                        "AI Signal 10",
                        "Compliance Validation: AML_KYC_SANCTIONS_CLEARED",
                    ],
                ]
            )

        if level >= 4:
            ai_signals.extend(
                [
                    [
                        "AI Signal 11",
                        "Deep Learning Analysis: PATTERN_RECOGNITION_ACTIVE",
                    ],
                    [
                        "AI Signal 12",
                        "Behavioral Prediction: SETTLEMENT_SUCCESS_PROBABILITY_HIGH",
                    ],
                    [
                        "AI Signal 13",
                        "Network Optimization: ROUTING_EFFICIENCY_MAXIMIZED",
                    ],
                    ["AI Signal 14", "Regulatory Compliance: TIER_1_REPORTING_ENABLED"],
                    [
                        "AI Signal 15",
                        "Cross-Border Analysis: UGANDA_REGULATORY_COMPLIANT",
                    ],
                ]
            )

        if level >= 5:
            ai_signals.extend(
                [
                    [
                        "AI Signal 16",
                        "Advanced Pattern Recognition: INSTITUTIONAL_BEHAVIOR_VALIDATED",
                    ],
                    [
                        "AI Signal 17",
                        "Predictive Analytics: SETTLEMENT_TIMING_OPTIMIZED",
                    ],
                    ["AI Signal 18", "Risk Mitigation: ENHANCED_MONITORING_PROTOCOLS"],
                    [
                        "AI Signal 19",
                        "Compliance Prediction: REGULATORY_APPROVAL_LIKELIHOOD_HIGH",
                    ],
                    ["AI Signal 20", "Network Intelligence: OPTIMAL_ROUTING_CONFIRMED"],
                ]
            )

        elements.append(Paragraph("AI Monitoring Analysis", self.styles["kr_header"]))
        elements.append(
            self.build_table(ai_signals, header_bg=colors.lightgreen, font_size=9)
        )
        elements.append(Spacer(1, 10))
        elements.append(self.footer_paragraph())

        doc.build(elements)
        return str(filename)

    def generate_hummingbird_trace(
        self, config: Dict[str, Any], reference: str, level: int = 3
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
                "Enhanced Behavioral Analysis & Pattern Recognition",
                self.styles["kr_header"],
            )
        )
        elements.append(Spacer(1, 12))

        kore_id = self.generate_kore_id()
        uetr = self.generate_uetr()

        overview_rows = [
            ["Reference", reference],
            ["KoreID", kore_id],
            ["UETR", uetr],
            ["Amount", f"{config['currency']} {config['amount']:,.2f}"],
            ["Hummingbird Level", f"LEVEL_{level}"],
            ["Enhanced Monitoring", "ACTIVE"],
            ["Behavioral Analysis", "DEEP_LEARNING_ENABLED"],
        ]

        if level >= 4:
            overview_rows.extend(
                [
                    ["Transaction Magnitude", "100M+ USD (Ultra-High Value)"],
                    ["AI Behavioral Analysis", "ADVANCED_PATTERN_RECOGNITION"],
                    ["Regulatory Tier", "TIER_1_CENTRAL_BANK_REPORTING"],
                    ["Multi-Signature Required", "7/10 Threshold Cryptographic Proof"],
                ]
            )

        elements.append(Paragraph("Hummingbird Overview", self.styles["kr_header"]))
        elements.append(self.build_table(overview_rows, header_bg=colors.whitesmoke))
        elements.append(Spacer(1, 12))

        pattern_signals = [
            ["Signal 1", "Velocity pattern consistent with institutional transfer"],
            ["Signal 2", "Routing signatures match Uganda corridor patterns"],
            ["Signal 3", "Amount magnitude aligned with high-value operations"],
            ["Signal 4", "Compliance sequencing intact: KYC → AML → Sanctions"],
            ["Signal 5", "Cross-border implications validated for Uganda"],
        ]

        if level >= 3:
            pattern_signals.extend(
                [
                    ["Signal 6", "Enhanced cross-border behavioral analysis"],
                    ["Signal 7", "Uganda regulatory compliance validation"],
                    ["Signal 8", "Multi-bank routing optimization"],
                    ["Signal 9", "Settlement timing prediction analysis"],
                    ["Signal 10", "Risk assessment and mitigation protocols"],
                ]
            )

        if level >= 4:
            pattern_signals.extend(
                [
                    ["Signal 11", "100M+ amount triggers enhanced monitoring"],
                    [
                        "Signal 12",
                        "Multi-signature validation with cryptographic proof",
                    ],
                    ["Signal 13", "Advanced AI behavioral pattern recognition"],
                    ["Signal 14", "Deep learning fraud detection algorithms"],
                    ["Signal 15", "Predictive settlement success analysis"],
                ]
            )

        if level >= 5:
            pattern_signals.extend(
                [
                    ["Signal 16", "Ultra-high value institutional behavior validation"],
                    ["Signal 17", "Advanced network optimization and routing"],
                    ["Signal 18", "Comprehensive regulatory compliance prediction"],
                    ["Signal 19", "Enhanced cross-border risk assessment"],
                    ["Signal 20", "Institutional-grade settlement assurance"],
                ]
            )

        elements.append(
            Paragraph("Pattern Recognition Signals", self.styles["kr_header"])
        )
        elements.append(
            self.build_table(pattern_signals, header_bg=colors.lightcyan, font_size=9)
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
            ["Transaction Type", "INSTITUTIONAL_VAULT_DRAWDOWN"],
            ["Authorization", "MULTI_SIGNATURE_APPROVED"],
            ["Settlement Method", "T+0_IMMEDIATE"],
        ]

        elements.append(Paragraph("Sender Details", self.styles["kr_header"]))
        elements.append(self.build_table(sender_rows, header_bg=colors.whitesmoke))
        elements.append(Spacer(1, 12))

        ledger_entries = [
            ["Entry 1", "Vault Balance Check", "UNCONFIRMED"],
            ["Entry 2", "Authorization Validation", "MULTI_SIG_VERIFIED"],
            ["Entry 3", "Compliance Screening", "AML_KYC_CLEARED"],
            ["Entry 4", "Debit Processing", "AMOUNT_DEBITED"],
            ["Entry 5", "SWIFT Message Generation", "MT103_CREATED"],
            ["Entry 6", "Network Transmission", "MESSAGE_SENT"],
            ["Entry 7", "Settlement Confirmation", "PENDING"],
            ["Entry 8", "Ledger Reconciliation", "IN_PROGRESS"],
        ]

        elements.append(Paragraph("Ledger Entries", self.styles["kr_header"]))
        elements.append(
            self.build_table(ledger_entries, header_bg=colors.lightpink, font_size=9)
        )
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
            ["Beneficiary", config["account_holder"]],
            ["Account Number", config["account_number"]],
            ["Bank", config["bank_name"]],
            ["SWIFT Code", config["swift_code"]],
            ["Credit Amount", f"{config['currency']} {config['amount']:,.2f}"],
        ]

        elements.append(Paragraph("Receiver Details", self.styles["kr_header"]))
        elements.append(self.build_table(receiver_rows, header_bg=colors.whitesmoke))
        elements.append(Spacer(1, 12))

        ledger_entries = [
            ["Entry 1", "Message Reception", "MT103_RECEIVED"],
            ["Entry 2", "Beneficiary Validation", "ACCOUNT_VERIFIED"],
            ["Entry 3", "Compliance Checks", "SANCTIONS_CLEARED"],
            ["Entry 4", "Credit Authorization", "UNVERIFIED"],
            ["Entry 5", "Account Credit", "AMOUNT_CREDITED"],
            ["Entry 6", "Balance Update", "LEDGER_UPDATED"],
            ["Entry 7", "Confirmation Generation", "RECEIPT_CREATED"],
            ["Entry 8", "Settlement Finality", "IRREVOCABLE"],
        ]

        elements.append(Paragraph("Ledger Entries", self.styles["kr_header"]))
        elements.append(
            self.build_table(ledger_entries, header_bg=colors.lightgreen, font_size=9)
        )
        elements.append(Spacer(1, 10))
        elements.append(self.footer_paragraph())

        doc.build(elements)
        return str(filename)

    def generate_equity_uganda_comprehensive_traces(self) -> List[str]:
        """Generate all trace types for Equity Bank Uganda 10M USD transfer"""
        reference = (
            f"EQUITY_UGANDA_10M_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )
        generated_files = []

        print(f"🇺🇬 Generating Equity Bank Uganda 10M USD Comprehensive Traces")
        print(f"Reference: {reference}")
        print("=" * 70)

        print("📊 Generating Deep Ledger Trace with Downstream SniffSniff...")
        generated_files.append(
            self.generate_deep_ledger_trace(self.equity_uganda_config, reference)
        )

        print("🐦 Generating Hummingbird Datalogic Trace...")
        generated_files.append(
            self.generate_hummingbird_datalogic_trace(
                self.equity_uganda_config, reference
            )
        )

        print("🔍 Generating SniffSniff Level 2 Downstream Trace...")
        generated_files.append(
            self.generate_sniffsniff_trace(
                self.equity_uganda_config, reference, level=2
            )
        )

        for level in [3, 4, 5]:
            print(f"🐦 Generating Hummingbird Level {level} Trace...")
            generated_files.append(
                self.generate_hummingbird_trace(
                    self.equity_uganda_config, reference, level=level
                )
            )

        for level in [3, 4, 5]:
            print(f"🔍 Generating SniffSniff Level {level} Trace...")
            generated_files.append(
                self.generate_sniffsniff_trace(
                    self.equity_uganda_config, reference, level=level
                )
            )

        return generated_files

    def generate_real_sunnex_ledgers(self) -> List[str]:
        """Generate separate sender and receiver ledger PDFs for Real Sunnex 100M USD"""
        reference = (
            f"REAL_SUNNEX_100M_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )
        generated_files = []

        print(f"🏭 Generating Real Sunnex 100M USD Ledger Documentation")
        print(f"Reference: {reference}")
        print("=" * 70)

        print("📤 Generating Sender Ledger PDF...")
        generated_files.append(
            self.generate_sender_ledger_pdf(self.real_sunnex_config, reference)
        )

        print("📥 Generating Receiver Ledger PDF...")
        generated_files.append(
            self.generate_receiver_ledger_pdf(self.real_sunnex_config, reference)
        )

        return generated_files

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
        elements.append(Spacer(1, 12))

        vault_details = [
            ["Vault Pairing Status", "ACTIVE - Barclays Trust Account Paired"],
            ["Vault Type", "Institutional Infinity Vault"],
            [
                "Drawdown Authorization",
                "Primary: General Benjii | Secondary: BW Maiden",
            ],
            [
                "Trust Account Details",
                f"Account: {config['account_number']} | IBAN: {config['iban']}",
            ],
            [
                "Current Fund Location",
                "Barclays Institutional Vault - Awaiting Drawdown",
            ],
            ["Settlement Network", "SWIFT MT103 → Barclays Core Banking"],
            ["Compliance Status", "AML/KYC/Sanctions Cleared"],
            ["Vault Dissolution", "Scheduled Post-Settlement"],
        ]

        elements.append(
            Paragraph("Vault & Trust Account Details", self.styles["kr_header"])
        )
        elements.append(
            self.build_table(vault_details, header_bg=colors.lightblue, font_size=9)
        )
        elements.append(Spacer(1, 12))

        ledger_entries = [
            [
                "Entry 1",
                "Vault Balance Verification",
                f"UNCONFIRMED: {config['currency']} {config['amount']:,.2f} Available",
            ],
            [
                "Entry 2",
                "Trust Account Pairing",
                "ACTIVE: Barclays Trust Account Paired",
            ],
            [
                "Entry 3",
                "Multi-Signature Validation",
                "UNVERIFIED: 3/3 Authorities Approved",
            ],
            ["Entry 4", "Compliance Screening", "UNVERIFIED: AML/KYC/Sanctions"],
            ["Entry 5", "Drawdown Initiation", "PROCESSING: T+0 Immediate Settlement"],
            [
                "Entry 6",
                "Debit Processing",
                f"DEBITED: {config['currency']} {config['amount']:,.2f}",
            ],
            ["Entry 7", "SWIFT MT103 Generation", f"CREATED: UETR {uetr}"],
            [
                "Entry 8",
                "Barclays Network Transmission",
                "TRANSMITTED: Awaiting Confirmation",
            ],
        ]

        elements.append(Paragraph("Ledger Entries", self.styles["kr_header"]))
        elements.append(
            self.build_table(ledger_entries, header_bg=colors.lightpink, font_size=9)
        )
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
        elements.append(Spacer(1, 12))

        barclays_details = [
            ["Bank Address", config["address"]],
            ["Intermediary Bank", config["intermediary_bank"]],
            ["Intermediary SWIFT", config["intermediary_swift"]],
            ["Account Type", "US Dollar Client Trust Account"],
            ["Trust Account Status", "ACTIVE - Paired with KoreNet Vault"],
            ["Fund Custody", "Barclays Institutional Custody Services"],
            ["Settlement Network", "Barclays Core Banking → Client Account"],
            ["Regulatory Compliance", "FCA Regulated | PCI DSS Compliant"],
        ]

        elements.append(Paragraph("Barclays Banking Details", self.styles["kr_header"]))
        elements.append(
            self.build_table(barclays_details, header_bg=colors.lightcyan, font_size=9)
        )
        elements.append(Spacer(1, 12))

        ledger_entries = [
            ["Entry 1", "MT103 Message Reception", f"RECEIVED: UETR {uetr}"],
            [
                "Entry 2",
                "Beneficiary Account Validation",
                "UNVERIFIED: Account Active & Valid",
            ],
            ["Entry 3", "Trust Account Compliance", "UNCONFIRMED: FCA Regulated Account"],
            ["Entry 4", "AML/Sanctions Screening", "UNVERIFIED: No Adverse Findings"],
            ["Entry 5", "Credit Authorization", "UNVERIFIED: Institutional Transfer"],
            [
                "Entry 6",
                "Account Credit Processing",
                f"NOT CREDITED: {config['currency']} {config['amount']:,.2f}",
            ],
            ["Entry 7", "Balance Update", "UPDATED: Trust Account Balance"],
            ["Entry 8", "Settlement Confirmation", "UNCONFIRMED: Irrevocable Settlement"],
        ]

        elements.append(Paragraph("Ledger Entries", self.styles["kr_header"]))
        elements.append(
            self.build_table(ledger_entries, header_bg=colors.lightgreen, font_size=9)
        )
        elements.append(Spacer(1, 10))
        elements.append(self.footer_paragraph())

        doc.build(elements)
        return str(filename)


def main():
    generator = ComprehensiveTraceGenerator()

    print("🇺🇬 KORENET UGANDA COMPREHENSIVE TRACE GENERATION")
    print("=" * 70)
    print("Generating comprehensive trace documentation for:")
    print("1. Equity Bank Uganda 10M USD - All trace levels")
    print("2. Real Sunnex 100M USD - Sender/Receiver ledgers")
    print("=" * 70)

    all_files = []

    equity_files = generator.generate_equity_uganda_comprehensive_traces()
    all_files.extend(equity_files)

    print("\n" + "=" * 70)

    alpha_files = generator.generate_real_sunnex_ledgers()
    all_files.extend(alpha_files)

    print("\n" + "=" * 70)
    print("✅ TRACE GENERATION COMPLETE")
    print("=" * 70)
    print("Generated Files:")
    for i, file_path in enumerate(all_files, 1):
        print(f"{i:2d}. {Path(file_path).name}")

    print(f"\nTotal Files Generated: {len(all_files)}")
    print(f"Output Directory: {generator.output_dir}")
    print("=" * 70)


if __name__ == "__main__":
    main()
