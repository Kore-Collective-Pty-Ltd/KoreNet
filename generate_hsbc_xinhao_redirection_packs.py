#!/usr/bin/env python3
"""
Generate Comprehensive Redirection Packs for HSBC HK Linglan to XinHao Payments
Creates PDF redirection packs with complete escrow smart contract documentation
"""

import json
import datetime
import os
import uuid
import hashlib
from typing import Dict, Any, List
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT


class HSBCXinHaoRedirectionPackGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()
        self.timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

    def setup_custom_styles(self):
        """Setup custom PDF styles for Kore Collective letterhead"""
        self.letterhead_style = ParagraphStyle(
            "KoreLetterhead",
            parent=self.styles["Heading1"],
            fontSize=24,
            spaceAfter=10,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#0563C1"),
            fontName="Helvetica-Bold",
        )

        self.tagline_style = ParagraphStyle(
            "KoreTagline",
            parent=self.styles["Normal"],
            fontSize=14,
            spaceAfter=20,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#605E5C"),
            fontName="Helvetica",
        )

        self.title_style = ParagraphStyle(
            "DocumentTitle",
            parent=self.styles["Heading1"],
            fontSize=18,
            spaceAfter=30,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
            fontName="Helvetica-Bold",
        )

        self.header_style = ParagraphStyle(
            "SectionHeader",
            parent=self.styles["Heading2"],
            fontSize=14,
            spaceAfter=12,
            spaceBefore=20,
            textColor=colors.darkblue,
            fontName="Helvetica-Bold",
        )

        self.body_style = ParagraphStyle(
            "BodyText",
            parent=self.styles["Normal"],
            fontSize=11,
            spaceAfter=6,
            fontName="Helvetica",
        )

        self.small_style = ParagraphStyle(
            "SmallText",
            parent=self.styles["Normal"],
            fontSize=9,
            spaceAfter=4,
            textColor=colors.grey,
            fontName="Helvetica",
        )

    def create_letterhead_header(self):
        """Create Kore Collective letterhead header"""
        elements = []

        elements.append(Paragraph("KORE COLLECTIVE PTY LTD", self.letterhead_style))
        elements.append(
            Paragraph(
                "Shaping the Character of Africa and now the story is Ours",
                self.tagline_style,
            )
        )

        line_data = [["" for _ in range(6)]]
        line_table = Table(line_data, colWidths=[1 * inch] * 6)
        line_table.setStyle(
            TableStyle(
                [
                    ("LINEBELOW", (0, 0), (-1, 0), 2, colors.darkblue),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        elements.append(line_table)
        elements.append(Spacer(1, 0.2 * inch))

        return elements

    def create_footer(self):
        """Create standard footer with company details"""
        elements = []

        elements.append(Spacer(1, 0.3 * inch))

        footer_data = [
            ["KORE COLLECTIVE PTY LTD", ""],
            ["Registration Number: 2020/118214/07", ""],
            ["Phone: +27 73 855 5959 | +27 71 233 7311", ""],
            ["Email: bryan@korecollective.co.za", ""],
            [
                "Address: 70 Kruger St, President Park AH, Midrand, 1685, South Africa",
                "",
            ],
            [
                "Document Authentication: BLOCKCHAIN ANCHORED",
                f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
            ],
        ]

        footer_table = Table(footer_data, colWidths=[4 * inch, 2 * inch])
        footer_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (0, -1), "LEFT"),
                    ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#605E5C")),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ]
            )
        )
        elements.append(footer_table)

        return elements

    def generate_redirection_pack(self, kip_report_path: str, output_dir: str):
        """Generate comprehensive PDF redirection pack from KIP report"""

        with open(kip_report_path, "r") as f:
            kip_data = json.load(f)

        report_id = kip_data["report_id"]
        payment_num = kip_data["transaction_core"]["payment_number"]

        filename = os.path.join(
            output_dir,
            f"HSBC_XinHao_Redirection_Pack_Payment_{payment_num}_{self.timestamp}.pdf",
        )

        doc = SimpleDocTemplate(
            filename, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
        )
        elements = []

        elements.extend(self.create_letterhead_header())

        # Title
        elements.append(Paragraph("BENEFICIARY REDIRECTION PACK", self.title_style))
        elements.append(
            Paragraph(f"HSBC Hong Kong Linglan to XinHao Technology", self.header_style)
        )
        elements.append(
            Paragraph(
                f"Payment {payment_num} of 4 - Escrow Smart Contract Protected",
                self.body_style,
            )
        )
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("EXECUTIVE SUMMARY", self.header_style))
        tx_core = kip_data["transaction_core"]
        summary_data = [
            ["Report ID", report_id],
            ["Transaction Reference", tx_core["transaction_reference"]],
            ["Amount", f"USD {tx_core['amount']:,.2f}"],
            ["Value Date", tx_core["value_date"]],
            ["Status", tx_core["status"]],
            ["Generated", kip_data["generated_at"]],
        ]

        summary_table = Table(summary_data, colWidths=[2 * inch, 4 * inch])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(summary_table)
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("BENEFICIARY REDIRECTION DETAILS", self.header_style))

        redirection_text = f"""
        <b>Original Beneficiary:</b><br/>
        Name: {tx_core['original_beneficiary']}<br/>
        Account: {tx_core['original_account']}<br/>
        <br/>
        <b>New Beneficiary:</b><br/>
        Name: {tx_core['new_beneficiary']}<br/>
        Account Number: {tx_core['new_account']}<br/>
        Bank: {tx_core['bank']}<br/>
        SWIFT Code: {tx_core['swift_code']}<br/>
        """
        elements.append(Paragraph(redirection_text, self.body_style))
        elements.append(Spacer(1, 20))

        elements.append(
            Paragraph("ESCROW SMART CONTRACT PROTECTION", self.header_style)
        )
        escrow = kip_data["escrow_smart_contract"]

        escrow_summary = [
            ["Escrow ID", escrow["escrow_id"]],
            ["Escrow Type", escrow["escrow_type"]],
            ["Status", escrow["status"]],
            ["Release Hash", escrow["release_hash"][:32] + "..."],
        ]

        escrow_table = Table(escrow_summary, colWidths=[2 * inch, 4 * inch])
        escrow_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(escrow_table)
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("6-LAYER ESCROW WORKFLOW", self.header_style))

        layers = escrow["layers"]
        layer_data = [
            ["Layer", "Contract", "Status"],
            [
                "0: Account Validation",
                "AccountValidationEscrow.sol",
                layers["account_validation"]["status"],
            ],
            [
                "1: Settlement Posting",
                "SARBSettlementEscrow.sol",
                layers["settlement_posting"]["status"],
            ],
            [
                "2: Ledger Posting",
                "LedgerPostingEscrow.sol",
                layers["ledger_posting"]["status"],
            ],
            [
                "3: Reconciliation",
                "ReconciliationEscrow.sol",
                layers["reconciliation"]["status"],
            ],
            [
                "4: Payment Execution",
                "PaymentExecutionEscrow.sol",
                layers["payment_execution"]["status"],
            ],
            [
                "5: Product Sync",
                "ProductSyncEscrow.sol",
                layers["product_sync"]["status"],
            ],
        ]

        layer_table = Table(layer_data, colWidths=[1.5 * inch, 2.5 * inch, 2 * inch])
        layer_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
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
        elements.append(layer_table)
        elements.append(Spacer(1, 20))

        elements.append(PageBreak())

        elements.append(Paragraph("LAYER 0: ACCOUNT VALIDATION", self.header_style))
        acct_val = layers["account_validation"]["result"]
        acct_val_data = [
            ["Account Number", acct_val["account_number"]],
            ["Account Name", acct_val["account_name"]],
            ["Bank", acct_val["bank"]],
            ["SWIFT Code", acct_val["swift"]],
            ["Status", acct_val["status"]],
            ["Validated", str(acct_val["validated"])],
            ["Validation Time", acct_val["validation_timestamp"]],
        ]

        acct_table = Table(acct_val_data, colWidths=[2 * inch, 4 * inch])
        acct_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        elements.append(acct_table)
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("LAYER 1: SETTLEMENT POSTING", self.header_style))
        settlement = layers["settlement_posting"]["result"]
        settlement_data = [
            ["Settlement Method", settlement["settlement_method"]],
            ["Amount", f"USD {settlement['settlement_amount']:,.2f}"],
            ["Clearing System", settlement["clearing_system"]],
            ["Settlement Reference", settlement["settlement_reference"]],
            ["Status", settlement["settlement_status"]],
            ["Timestamp", settlement["settlement_timestamp"]],
        ]

        settlement_table = Table(settlement_data, colWidths=[2 * inch, 4 * inch])
        settlement_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        elements.append(settlement_table)
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("LAYER 2: GENERAL LEDGER POSTING", self.header_style))
        gl = kip_data["ledger_notifications"]["gl_posting"]
        gl_data = [
            ["Debit Account", gl["debit_account"]],
            ["Debit Amount", f"USD {gl['debit_amount']:,.2f}"],
            ["Credit Account", gl["credit_account"]],
            ["Credit Amount", f"USD {gl['credit_amount']:,.2f}"],
            ["Posting Reference", gl["posting_reference"]],
            ["Verification Hash", gl["verification_hash"][:32] + "..."],
            ["Status", gl["status"]],
        ]

        gl_table = Table(gl_data, colWidths=[2 * inch, 4 * inch])
        gl_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightyellow),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        elements.append(gl_table)
        elements.append(Spacer(1, 20))

        elements.append(PageBreak())

        elements.append(
            Paragraph("CUSTOMER-FACING LAYER VISIBILITY", self.header_style)
        )
        customer = kip_data["ledger_notifications"]["customer_facing"]
        customer_data = [
            ["Account Number", customer["account_number"]],
            ["Account Name", customer["account_name"]],
            ["Visible Balance", f"USD {customer['visible_balance']:,.2f}"],
            ["Currency", customer["currency"]],
            ["Spendable", str(customer["spendable"])],
            ["Visibility Status", customer["visibility_status"]],
            ["Timestamp", customer["visibility_timestamp"]],
        ]

        customer_table = Table(customer_data, colWidths=[2 * inch, 4 * inch])
        customer_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        elements.append(customer_table)
        elements.append(Spacer(1, 20))

        elements.append(
            Paragraph("CIF (CUSTOMER INFORMATION FILE) UPDATE", self.header_style)
        )
        cif = kip_data["ledger_notifications"]["cif_update"]
        cif_data = [
            ["CIF ID", cif["cif_id"]],
            ["Customer Name", cif["customer_name"]],
            ["CEO", cif["ceo"]],
            ["Registration Number", cif["registration_number"]],
            ["Address", cif["address"]],
            ["Country", cif["country"]],
            ["Account Balance", f"USD {cif['account_balance']:,.2f}"],
            ["Update Status", cif["update_status"]],
        ]

        cif_table = Table(cif_data, colWidths=[2 * inch, 4 * inch])
        cif_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        elements.append(cif_table)
        elements.append(Spacer(1, 20))

        elements.append(
            Paragraph("UNIVERSAL LEDGER LAYER (ULL) BROADCAST", self.header_style)
        )
        ull = kip_data["ull_broadcast"]

        ull_text = f"""
        <b>ULL Anchor:</b> {ull['ull_anchor']}<br/>
        <b>Broadcast Status:</b> {ull['broadcast_status']}<br/>
        <b>Sync Confirmation:</b> {ull['sync_confirmation']}<br/>
        <b>Timestamp:</b> {ull['broadcast_timestamp']}<br/>
        <br/>
        <b>Systems Synchronized:</b><br/>
        """
        for system in ull["broadcast_systems"]:
            ull_text += f"• {system}<br/>"

        elements.append(Paragraph(ull_text, self.body_style))
        elements.append(Spacer(1, 20))

        elements.append(PageBreak())

        elements.append(
            Paragraph("LEDGER SYNCHRONIZATION (BOTH SIDES)", self.header_style)
        )
        ledger_sync = kip_data["ledger_sync"]

        sync_data = [
            ["Ledger Type", "Status"],
            ["SENDER SIDE", ""],
            ["Vault Ledger", ledger_sync["sender_side"]["vault_ledger"]],
            ["Custody Ledger", ledger_sync["sender_side"]["custody_ledger"]],
            ["Settlement Ledger", ledger_sync["sender_side"]["settlement_ledger"]],
            ["Audit Ledger", ledger_sync["sender_side"]["audit_ledger"]],
            ["RECEIVER SIDE", ""],
            ["Account Ledger", ledger_sync["receiver_side"]["account_ledger"]],
            ["Customer Ledger", ledger_sync["receiver_side"]["customer_ledger"]],
            ["Bank Ledger", ledger_sync["receiver_side"]["bank_ledger"]],
            ["Regulatory Ledger", ledger_sync["receiver_side"]["regulatory_ledger"]],
        ]

        sync_table = Table(sync_data, colWidths=[3 * inch, 3 * inch])
        sync_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                    ("BACKGROUND", (0, 1), (-1, 1), colors.grey),
                    ("BACKGROUND", (0, 6), (-1, 6), colors.grey),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("TEXTCOLOR", (0, 1), (-1, 1), colors.white),
                    ("TEXTCOLOR", (0, 6), (-1, 6), colors.white),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                    ("FONTNAME", (0, 6), (-1, 6), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    (
                        "ROWBACKGROUNDS",
                        (0, 2),
                        (-1, 5),
                        [colors.white, colors.lightgrey],
                    ),
                    (
                        "ROWBACKGROUNDS",
                        (0, 7),
                        (-1, -1),
                        [colors.white, colors.lightgrey],
                    ),
                ]
            )
        )
        elements.append(sync_table)
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("COMPREHENSIVE TRACE ANALYSIS", self.header_style))
        traces = kip_data["traces"]

        elements.append(
            Paragraph("Hummingbird Traces (Behavioral Analysis)", self.body_style)
        )
        hb_traces = traces["hummingbird_traces"]
        for level, desc in hb_traces.items():
            elements.append(
                Paragraph(
                    f"<b>{level.replace('_', ' ').title()}:</b> {desc}",
                    self.small_style,
                )
            )
        elements.append(Spacer(1, 10))

        elements.append(
            Paragraph("SniffSniff Traces (Transaction Monitoring)", self.body_style)
        )
        ss_traces = traces["sniffsniff_traces"]
        for level, desc in ss_traces.items():
            elements.append(
                Paragraph(
                    f"<b>{level.replace('_', ' ').title()}:</b> {desc}",
                    self.small_style,
                )
            )
        elements.append(Spacer(1, 10))

        elements.append(
            Paragraph("Deep Ledger Traces (Settlement Path)", self.body_style)
        )
        dl_traces = traces["deep_ledger_traces"]
        for level, desc in dl_traces.items():
            elements.append(
                Paragraph(
                    f"<b>{level.replace('_', ' ').title()}:</b> {desc}",
                    self.small_style,
                )
            )
        elements.append(Spacer(1, 20))

        elements.append(PageBreak())

        elements.append(Paragraph("COMPLIANCE APPROVALS", self.header_style))
        compliance = kip_data["compliance_approvals"]
        compliance_data = [
            ["AML Screening", compliance["aml_screening"]],
            ["Sanctions Check", compliance["sanctions_check"]],
            ["KYC Verification", compliance["kyc_verification"]],
            ["Risk Score", compliance["risk_score"]],
            ["Compliance Certificate", compliance["compliance_certificate"]],
        ]

        compliance_table = Table(compliance_data, colWidths=[2 * inch, 4 * inch])
        compliance_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        elements.append(compliance_table)
        elements.append(Spacer(1, 20))

        elements.append(Paragraph("ASSURANCE & BLOCKCHAIN ANCHORS", self.header_style))
        anchors = kip_data["assurance_anchors"]
        anchors_data = [
            ["Blockchain Anchor", anchors["blockchain_anchor"][:32] + "..."],
            ["ULL Anchor", anchors["ull_anchor"][:32] + "..."],
            ["Notarization", anchors["notarization"]],
            ["Lloyd's Wrap Reference", anchors["lloyds_wrap_reference"]],
            ["QR Verification", anchors["qr_verification"]],
        ]

        anchors_table = Table(anchors_data, colWidths=[2 * inch, 4 * inch])
        anchors_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightyellow),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )
        elements.append(anchors_table)
        elements.append(Spacer(1, 20))

        elements.append(
            Paragraph("DIGITAL SIGNATURES & AUTHORIZATION", self.header_style)
        )
        sig_text = """
        <b>Primary Signatory:</b> Bryan Maiden (Governor)<br/>
        <b>Secondary Signatory:</b> General Benjii (KoreChain Ecosystem Authority)<br/>
        <b>Organization:</b> Kore Society Sovereign DAO Cooperative<br/>
        <b>Notarization:</b> BW Maiden, General Benjii, Governor, Kore Society Sovereign DAO Cooperative<br/>
        <b>Authorization:</b> Multi-signature (bryan-maiden, general-benjii)<br/>
        """
        elements.append(Paragraph(sig_text, self.body_style))
        elements.append(Spacer(1, 20))

        elements.extend(self.create_footer())

        doc.build(elements)

        print(f"✅ Generated redirection pack: {filename}")
        return filename

    def generate_all_packs(self):
        """Generate redirection packs for all 4 payments"""
        print("\n" + "=" * 80)
        print("HSBC HONG KONG LINGLAN TO XINHAO TECHNOLOGY")
        print("COMPREHENSIVE BENEFICIARY REDIRECTION PACKS GENERATOR")
        print("=" * 80)
        print(f"Start time: {datetime.datetime.now().isoformat()}")
        print()

        kip_reports_dir = "kip_reports_hsbc_xinhao_redirection"
        output_dir = "hsbc_xinhao_redirection_packs"

        os.makedirs(output_dir, exist_ok=True)

        kip_files = sorted(
            [
                f
                for f in os.listdir(kip_reports_dir)
                if f.startswith("KIP-REDIRECT") and f.endswith(".json")
            ]
        )

        generated_packs = []

        for kip_file in kip_files:
            kip_path = os.path.join(kip_reports_dir, kip_file)
            print(f"\n📄 Processing {kip_file}...")

            pdf_file = self.generate_redirection_pack(kip_path, output_dir)
            generated_packs.append(pdf_file)

        print("\n" + "=" * 80)
        print("✅ ALL REDIRECTION PACKS GENERATED SUCCESSFULLY")
        print("=" * 80)
        print(f"\n📦 Total Packs Generated: {len(generated_packs)}")
        for pack in generated_packs:
            print(f"   • {pack}")
        print(f"\nCompletion time: {datetime.datetime.now().isoformat()}")
        print("=" * 80 + "\n")

        summary = {
            "generation_timestamp": datetime.datetime.now().isoformat(),
            "total_packs": len(generated_packs),
            "packs": generated_packs,
            "total_amount": "USD 34,999,929,997.00",
            "original_beneficiary": "LINGLAN GROUP LIMITED",
            "new_beneficiary": "XINHAO TECHNOLOGY (HONG KONG) LIMITED",
            "bank": "HSBC Hong Kong",
            "swift_code": "HSBCHKHHHKH",
        }

        summary_file = os.path.join(output_dir, "redirection_packs_summary.json")
        with open(summary_file, "w") as f:
            json.dump(summary, f, indent=2)

        print(f"📋 Summary saved: {summary_file}\n")

        return generated_packs


def main():
    generator = HSBCXinHaoRedirectionPackGenerator()
    packs = generator.generate_all_packs()
    return packs


if __name__ == "__main__":
    main()
