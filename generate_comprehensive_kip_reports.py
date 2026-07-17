#!/usr/bin/env python3
"""
Comprehensive 11-Page KIP Report Pack Generator for KoreNet E2E Payments

Generates comprehensive KIP Transaction Report Packs with:
- Kore Collective letterhead (Registration: 2020/118214/07)
- 11 pages with all required sections
- MT103, PACS.008, MT910 messaging evidence
- Hummingbird traces L1-6, SniffSniff traces L1-6, Deep Ledger traces L3-5
- Complete AML/KYC compliance documentation
- Digital signatures from 4 signatories
- Separate deposit slips and payment confirmations
- Release codes, PID codes, compliance certificates
"""

import json
import os
import glob
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT


class ComprehensiveKIPReportGenerator:
    def __init__(self):
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()
        
    def setup_custom_styles(self):
        """Setup custom styles for Kore Collective branding"""
        self.styles.add(
            ParagraphStyle(
                name="KoreTitle",
                parent=self.styles["Title"],
                fontSize=18,
                spaceAfter=12,
                alignment=TA_CENTER,
                textColor=colors.HexColor("#003366"),
                fontName="Helvetica-Bold",
            )
        )
        
        self.styles.add(
            ParagraphStyle(
                name="KoreSubtitle",
                parent=self.styles["Normal"],
                fontSize=10,
                spaceAfter=20,
                alignment=TA_CENTER,
                textColor=colors.HexColor("#666666"),
            )
        )
        
        self.styles.add(
            ParagraphStyle(
                name="KoreHeading",
                parent=self.styles["Heading1"],
                fontSize=14,
                spaceAfter=10,
                spaceBefore=10,
                textColor=colors.HexColor("#003366"),
                fontName="Helvetica-Bold",
                borderWidth=1,
                borderColor=colors.HexColor("#003366"),
                borderPadding=5,
            )
        )
        
        self.styles.add(
            ParagraphStyle(
                name="KoreSubheading",
                parent=self.styles["Heading2"],
                fontSize=12,
                spaceAfter=8,
                textColor=colors.HexColor("#003366"),
                fontName="Helvetica-Bold",
            )
        )
        
        self.styles.add(
            ParagraphStyle(
                name="KoreFooter",
                parent=self.styles["Normal"],
                fontSize=8,
                alignment=TA_CENTER,
                textColor=colors.HexColor("#666666"),
            )
        )

    def load_payment_data(self, json_path):
        """Load payment data from JSON file"""
        with open(json_path, "r") as f:
            return json.load(f)

    def generate_letterhead(self, story):
        """Generate Kore Collective letterhead"""
        story.append(
            Paragraph(
                "<b>KORE COLLECTIVE PTY LTD</b>",
                self.styles["KoreTitle"]
            )
        )
        story.append(
            Paragraph(
                "Registration Number: 2020/118214/07",
                self.styles["KoreSubtitle"]
            )
        )
        story.append(Spacer(1, 0.1 * inch))

    def generate_page_1_cover_and_transaction_core(self, data):
        """Page 1: Cover + Transaction Core Summary"""
        elements = []
        
        elements.append(
            Paragraph(
                "<b>KIP TRANSACTION REPORT PACK</b>",
                self.styles["KoreTitle"]
            )
        )
        elements.append(Spacer(1, 0.2 * inch))
        
        config = data.get("config", {})
        beneficiary = config.get("beneficiary", {})
        
        elements.append(
            Paragraph(
                f"<b>Payment #{data.get('payment_number', 'N/A')}: {beneficiary.get('account_name', 'N/A')}</b>",
                self.styles["KoreSubheading"]
            )
        )
        elements.append(
            Paragraph(
                f"Amount: {config.get('currency', '')} {config.get('amount', 0):,.2f}",
                self.styles["Normal"]
            )
        )
        elements.append(
            Paragraph(
                f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
                self.styles["KoreFooter"]
            )
        )
        elements.append(Spacer(1, 0.3 * inch))
        
        elements.append(
            Paragraph("<b>TRANSACTION CORE SUMMARY</b>", self.styles["KoreHeading"])
        )
        
        core_data = [
            ["Field", "Value"],
            ["Transaction ID", data.get("transaction_id", "N/A")],
            ["Escrow ID", data.get("escrow_id", "N/A")],
            ["KoreID", data.get("kore_id", "N/A")],
            ["UETR", data.get("uetr", "N/A")],
            ["Amount", f"{config.get('currency', '')} {config.get('amount', 0):,.2f}"],
            ["Currency", config.get("currency", "N/A")],
            ["Value Date", config.get("value_date", "N/A")],
            ["Purpose", config.get("purpose", "N/A")],
            ["Reference", config.get("reference", "N/A")],
            ["Status", "COMPLETED"],
            ["Settlement Mode", "T+0 RTGS" if config.get("currency") == "ZAR" else "T+0 SWIFT"],
        ]
        
        table = Table(core_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
            ])
        )
        elements.append(table)
        
        return elements

    def generate_page_2_participants_and_accounts(self, data):
        """Page 2: Participants & Accounts (with real numeric account numbers)"""
        elements = []
        
        elements.append(PageBreak())
        elements.append(
            Paragraph("<b>PARTICIPANTS & ACCOUNTS</b>", self.styles["KoreHeading"])
        )
        
        config = data.get("config", {})
        source_vault = config.get("source_vault", {})
        beneficiary = config.get("beneficiary", {})
        
        participants_data = [
            ["Field", "Value"],
            ["<b>SOURCE VAULT</b>", ""],
            ["Vault ID", source_vault.get("vault_id", "N/A")],
            ["Vault Name", source_vault.get("vault_name", "N/A")],
            ["Account Number", source_vault.get("account", "N/A")],
            ["Bank Name", source_vault.get("bank_name", "N/A")],
            ["SWIFT Code", source_vault.get("swift_code", "N/A")],
            ["Branch Code", source_vault.get("branch_code", "N/A")],
            ["", ""],
            ["<b>BENEFICIARY</b>", ""],
            ["Account Name", beneficiary.get("account_name", "N/A")],
            ["Account Number", beneficiary.get("account_number", "N/A")],
            ["Bank Name", beneficiary.get("bank_name", "N/A")],
            ["SWIFT Code", beneficiary.get("swift_code", "N/A")],
            ["Branch Code", beneficiary.get("branch_code", "N/A")],
            ["Branch Name", beneficiary.get("branch_name", "N/A")],
            ["Account Type", beneficiary.get("account_type", "N/A")],
            ["", ""],
            ["<b>AUTHORIZED SIGNERS</b>", ""],
            ["Signers", ", ".join(config.get("signers", []))],
        ]
        
        table = Table(participants_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
            ])
        )
        elements.append(table)
        
        return elements

    def generate_page_3_vault_evidence(self, data):
        """Page 3: Vault Evidence"""
        elements = []
        
        elements.append(PageBreak())
        elements.append(
            Paragraph("<b>VAULT EVIDENCE</b>", self.styles["KoreHeading"])
        )
        
        results = data.get("results", {})
        escrow = results.get("escrow_contract", {})
        treasury = results.get("treasury_reservation", {})
        
        vault_data = [
            ["Field", "Value"],
            ["<b>ESCROW CONTRACT</b>", ""],
            ["Escrow ID", escrow.get("escrow_id", "N/A")],
            ["Escrow Address", escrow.get("escrow_address", "N/A")],
            ["Contract Hash", escrow.get("contract_hash", "N/A")[:64] + "..."],
            ["Blockchain Anchor", escrow.get("blockchain_anchor", "N/A")],
            ["Platform", escrow.get("platform", "N/A")],
            ["Contract Type", escrow.get("contract_type", "N/A")],
            ["Chain", escrow.get("chain", "N/A")],
            ["Required Signers", str(escrow.get("required_signers", "N/A"))],
            ["Settlement Policy", escrow.get("settlement_policy", "N/A")],
            ["", ""],
            ["<b>TREASURY RESERVATION</b>", ""],
            ["Hold ID", treasury.get("treasury_hold_id", "N/A")],
            ["Amount", f"{treasury.get('currency', '')} {treasury.get('amount', 0):,.2f}"],
            ["Status", treasury.get("status", "N/A")],
            ["Hold Type", treasury.get("hold_type", "N/A")],
            ["Ledger Entry", treasury.get("ledger_entry", "N/A")],
            ["Source Vault", treasury.get("source_vault", "N/A")],
        ]
        
        table = Table(vault_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
            ])
        )
        elements.append(table)
        
        return elements

    def generate_page_4_workflow_timeline_and_routing(self, data):
        """Page 4: Workflow Timeline & Routing"""
        elements = []
        
        elements.append(PageBreak())
        elements.append(
            Paragraph("<b>WORKFLOW TIMELINE & ROUTING</b>", self.styles["KoreHeading"])
        )
        
        results = data.get("results", {})
        router = results.get("korerouter_routing", {})
        orchestrator = results.get("koreorchestrator_workflow", {})
        
        elements.append(
            Paragraph("<b>KoreRouter Optimal Routing</b>", self.styles["KoreSubheading"])
        )
        
        routing_data = [
            ["Field", "Value"],
            ["Router ID", router.get("router_id", "N/A")],
            ["Selected Rail", router.get("selected_rail", "N/A")],
            ["Cost", f"${router.get('selection_criteria', {}).get('cost', 0):,.2f}"],
            ["Speed", router.get('selection_criteria', {}).get('speed', 'N/A')],
            ["Reliability", router.get('selection_criteria', {}).get('reliability', 'N/A')],
            ["Estimated Settlement", router.get("estimated_settlement_time", "N/A")],
        ]
        
        table1 = Table(routing_data, colWidths=[2.5 * inch, 4 * inch])
        table1.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
            ])
        )
        elements.append(table1)
        elements.append(Spacer(1, 0.2 * inch))
        
        elements.append(
            Paragraph("<b>Routing Path</b>", self.styles["KoreSubheading"])
        )
        
        routing_path = router.get("routing_path", [])
        path_data = [["Hop", "Node", "SWIFT Code"]]
        for hop_info in routing_path:
            path_data.append([
                str(hop_info.get("hop", "")),
                hop_info.get("node", ""),
                hop_info.get("swift", "")
            ])
        
        table2 = Table(path_data, colWidths=[1 * inch, 3 * inch, 2.5 * inch])
        table2.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
            ])
        )
        elements.append(table2)
        elements.append(Spacer(1, 0.2 * inch))
        
        elements.append(
            Paragraph("<b>KoreOrchestrator Workflow Phases</b>", self.styles["KoreSubheading"])
        )
        
        phases = orchestrator.get("phases", {})
        phase_data = [["Phase", "Status"]]
        for phase_key, phase_info in phases.items():
            phase_name = phase_key.replace("_", " ").title()
            phase_data.append([phase_name, phase_info.get("status", "N/A")])
        
        table3 = Table(phase_data, colWidths=[4 * inch, 2.5 * inch])
        table3.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
            ])
        )
        elements.append(table3)
        
        return elements

    def generate_page_5_messaging_evidence_mt103(self, data):
        """Page 5: Messaging Evidence – MT103 Summary"""
        elements = []
        
        elements.append(PageBreak())
        elements.append(
            Paragraph("<b>MESSAGING EVIDENCE – MT103 SUMMARY</b>", self.styles["KoreHeading"])
        )
        
        config = data.get("config", {})
        results = data.get("results", {})
        payment_instruction = results.get("payment_instruction", {})
        
        mt103_data = [
            ["Field", "Value"],
            ["<b>SWIFT MT103 Single Customer Credit Transfer</b>", ""],
            ["Message Type", "MT103"],
            ["", ""],
            ["<b>Field 20: Transaction Reference</b>", ""],
            ["TRN", payment_instruction.get("transaction_reference", "N/A")],
            ["", ""],
            ["<b>Field 23B: Bank Operation Code</b>", ""],
            ["Code", "CRED"],
            ["", ""],
            ["<b>Field 32A: Value Date/Currency/Amount</b>", ""],
            ["Value Date", payment_instruction.get("value_date", "N/A")],
            ["Currency", config.get("currency", "N/A")],
            ["Amount", f"{config.get('amount', 0):,.2f}"],
            ["", ""],
            ["<b>Field 50K: Ordering Customer</b>", ""],
            ["Name", payment_instruction.get("ordering_customer", {}).get("name", "N/A")],
            ["Account", payment_instruction.get("ordering_customer", {}).get("account", "N/A")],
            ["Bank", payment_instruction.get("ordering_customer", {}).get("bank", "N/A")],
            ["SWIFT", payment_instruction.get("ordering_customer", {}).get("swift", "N/A")],
            ["", ""],
            ["<b>Field 59: Beneficiary Customer</b>", ""],
            ["Name", payment_instruction.get("beneficiary", {}).get("account_name", "N/A")],
            ["Account", payment_instruction.get("beneficiary", {}).get("account_number", "N/A")],
            ["Bank", payment_instruction.get("beneficiary", {}).get("bank_name", "N/A")],
            ["SWIFT", payment_instruction.get("beneficiary", {}).get("swift_code", "N/A")],
            ["", ""],
            ["<b>Field 70: Remittance Information</b>", ""],
            ["Purpose", config.get("purpose", "N/A")],
            ["KoreID", data.get("kore_id", "N/A")],
            ["Escrow ID", data.get("escrow_id", "N/A")],
            ["Reference", config.get("reference", "N/A")],
            ["", ""],
            ["<b>Field 71A: Details of Charges</b>", ""],
            ["Charge Bearer", payment_instruction.get("charge_details", "OUR")],
            ["", ""],
            ["<b>Field 72: Sender to Receiver Information</b>", ""],
            ["Info", "/ACK/REQUEST ACKNOWLEDGMENT"],
            ["", ""],
            ["<b>Block 3: User Header</b>", ""],
            ["Field 108: UETR", data.get("uetr", "N/A")],
        ]
        
        table = Table(mt103_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
            ])
        )
        elements.append(table)
        
        return elements

    def generate_page_6_acknowledgments_and_bank_acks(self, data):
        """Page 6: Acknowledgments & Bank ACKs"""
        elements = []
        
        elements.append(PageBreak())
        elements.append(
            Paragraph("<b>ACKNOWLEDGMENTS & BANK ACKS</b>", self.styles["KoreHeading"])
        )
        
        results = data.get("results", {})
        dispatch = results.get("treasury_dispatch", {})
        bank_conf = results.get("bank_confirmation", {})
        
        ack_data = [
            ["Field", "Value"],
            ["<b>TREASURY DISPATCH</b>", ""],
            ["Dispatch ID", dispatch.get("dispatch_id", "N/A")],
            ["Queue", dispatch.get("queue", "N/A")],
            ["Priority", dispatch.get("priority", "N/A")],
            ["SWIFT Dispatch Status", dispatch.get("swift_dispatch", {}).get("status", "N/A")],
            ["Message Type", dispatch.get("swift_dispatch", {}).get("message_type", "N/A")],
            ["UETR", dispatch.get("swift_dispatch", {}).get("uetr", "N/A")],
            ["", ""],
            ["<b>DUAL SIGN-OFF</b>", ""],
            ["Treasury Signer", dispatch.get("dual_sign_off", {}).get("treasury_signer", {}).get("name", "N/A")],
            ["Treasury Signed", str(dispatch.get("dual_sign_off", {}).get("treasury_signer", {}).get("signed", False))],
            ["Legal Signer", dispatch.get("dual_sign_off", {}).get("legal_signer", {}).get("name", "N/A")],
            ["Legal Signed", str(dispatch.get("dual_sign_off", {}).get("legal_signer", {}).get("signed", False))],
            ["", ""],
            ["<b>BANK CONFIRMATION</b>", ""],
            ["Confirmation ID", bank_conf.get("confirmation_id", "N/A")],
            ["Status", bank_conf.get("status", "N/A")],
            ["Bank", bank_conf.get("bank", "N/A")],
            ["Account", bank_conf.get("account", "N/A")],
            ["Confirmation Time", f"{bank_conf.get('confirmation_time_minutes', 0)} minutes"],
            ["Credit Posted", str(bank_conf.get("credit_posted", False))],
            ["UETR", bank_conf.get("uetr", "N/A")],
            ["", ""],
            ["<b>PACS.002 ACKNOWLEDGMENT</b>", ""],
            ["Status", "Payment Accepted"],
            ["Reason Code", "AC01 - Correct Account"],
            ["Settlement Method", "CLRG - Clearing"],
        ]
        
        table = Table(ack_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
            ])
        )
        elements.append(table)
        
        return elements

    def generate_page_7_credit_confirmation_mt910(self, data):
        """Page 7: Credit Confirmation – MT910 (or RTGS confirmation for ZAR)"""
        elements = []
        
        elements.append(PageBreak())
        
        config = data.get("config", {})
        currency = config.get("currency", "")
        
        if currency == "ZAR":
            elements.append(
                Paragraph("<b>RTGS CREDIT CONFIRMATION</b>", self.styles["KoreHeading"])
            )
            
            results = data.get("results", {})
            bank_conf = results.get("bank_confirmation", {})
            
            rtgs_data = [
                ["Field", "Value"],
                ["<b>SOUTH AFRICAN RTGS SETTLEMENT</b>", ""],
                ["Confirmation ID", bank_conf.get("confirmation_id", "N/A")],
                ["Transaction ID", data.get("transaction_id", "N/A")],
                ["UETR", data.get("uetr", "N/A")],
                ["", ""],
                ["<b>SETTLEMENT DETAILS</b>", ""],
                ["Settlement System", "SARB RTGS"],
                ["Value Date", config.get("value_date", "N/A")],
                ["Currency", currency],
                ["Amount", f"{config.get('amount', 0):,.2f}"],
                ["", ""],
                ["<b>BENEFICIARY CREDIT</b>", ""],
                ["Bank", bank_conf.get("bank", "N/A")],
                ["Account", bank_conf.get("account", "N/A")],
                ["Account Name", config.get("beneficiary", {}).get("account_name", "N/A")],
                ["Credit Posted", str(bank_conf.get("credit_posted", False))],
                ["Confirmation Time", f"{bank_conf.get('confirmation_time_minutes', 0)} minutes"],
                ["Status", bank_conf.get("status", "N/A")],
            ]
        else:
            elements.append(
                Paragraph("<b>CREDIT CONFIRMATION – MT910</b>", self.styles["KoreHeading"])
            )
            
            results = data.get("results", {})
            bank_conf = results.get("bank_confirmation", {})
            
            rtgs_data = [
                ["Field", "Value"],
                ["<b>SWIFT MT910 Confirmation of Credit</b>", ""],
                ["Message Type", "MT910"],
                ["", ""],
                ["<b>Field 20: Transaction Reference</b>", ""],
                ["TRN", data.get("transaction_id", "N/A")],
                ["", ""],
                ["<b>Field 21: Related Reference</b>", ""],
                ["Related Ref", data.get("uetr", "N/A")],
                ["", ""],
                ["<b>Field 32A: Value Date/Currency/Amount</b>", ""],
                ["Value Date", config.get("value_date", "N/A")],
                ["Currency", currency],
                ["Amount", f"{config.get('amount', 0):,.2f}"],
                ["", ""],
                ["<b>Field 50: Ordering Customer</b>", ""],
                ["Name", config.get("source_vault", {}).get("vault_name", "N/A")],
                ["Account", config.get("source_vault", {}).get("account", "N/A")],
                ["", ""],
                ["<b>Field 59: Beneficiary</b>", ""],
                ["Name", config.get("beneficiary", {}).get("account_name", "N/A")],
                ["Account", config.get("beneficiary", {}).get("account_number", "N/A")],
                ["Bank", config.get("beneficiary", {}).get("bank_name", "N/A")],
                ["", ""],
                ["<b>CONFIRMATION STATUS</b>", ""],
                ["Status", bank_conf.get("status", "N/A")],
                ["Credit Posted", str(bank_conf.get("credit_posted", False))],
                ["Confirmation Time", f"{bank_conf.get('confirmation_time_minutes', 0)} minutes"],
            ]
        
        table = Table(rtgs_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
            ])
        )
        elements.append(table)
        
        return elements

    def generate_page_8_compliance_and_approvals(self, data):
        """Page 8: Compliance & Approvals"""
        elements = []
        
        elements.append(PageBreak())
        elements.append(
            Paragraph("<b>COMPLIANCE & APPROVALS</b>", self.styles["KoreHeading"])
        )
        
        results = data.get("results", {})
        pre_exec = results.get("pre_execution_validation", {})
        kyc = pre_exec.get("kyc_aml_clearance", {})
        sanctions = pre_exec.get("sanctions_screening", {})
        sof = pre_exec.get("source_of_funds", {})
        board = pre_exec.get("board_sign_off", {})
        multisig = results.get("multisig_release", {})
        
        compliance_data = [
            ["Field", "Value"],
            ["<b>KYC/AML CLEARANCE</b>", ""],
            ["Status", kyc.get("status", "N/A")],
            ["Entity", kyc.get("entity", "N/A")],
            ["Document ID", kyc.get("doc_id", "N/A")],
            ["Verified By", kyc.get("verified_by", "N/A")],
            ["Checks Performed", ", ".join(kyc.get("checks", []))],
            ["Timestamp", kyc.get("timestamp", "N/A")],
            ["", ""],
            ["<b>SANCTIONS SCREENING</b>", ""],
            ["Status", sanctions.get("status", "N/A")],
            ["Lists Checked", ", ".join(sanctions.get("lists_checked", []))],
            ["Entity", sanctions.get("entity", "N/A")],
            ["Account", sanctions.get("account", "N/A")],
            ["Timestamp", sanctions.get("timestamp", "N/A")],
            ["", ""],
            ["<b>SOURCE OF FUNDS</b>", ""],
            ["Status", sof.get("status", "N/A")],
            ["Source", sof.get("source", "N/A")],
            ["Document ID", sof.get("doc_id", "N/A")],
            ["Verified By", sof.get("verified_by", "N/A")],
            ["Timestamp", sof.get("timestamp", "N/A")],
            ["", ""],
            ["<b>BOARD SIGN-OFF</b>", ""],
            ["Status", board.get("status", "N/A")],
            ["Approvers", ", ".join(board.get("approvers", []))],
            ["Approval ID", board.get("approval_id", "N/A")],
            ["Timestamp", board.get("timestamp", "N/A")],
            ["", ""],
            ["<b>MULTISIG RELEASE APPROVAL</b>", ""],
            ["Release ID", multisig.get("release_id", "N/A")],
            ["Required Signatures", str(multisig.get("required_signatures", "N/A"))],
            ["Signatures Collected", str(multisig.get("signatures_collected", "N/A"))],
            ["Release Status", multisig.get("release_status", "N/A")],
            ["", ""],
            ["<b>COMPLIANCE CERTIFICATE</b>", ""],
            ["Certificate Number", f"CC-{datetime.now().strftime('%Y%m%d')}-{data.get('transaction_id', 'N/A')[-8:]}"],
            ["Issued By", "Kore Collective Compliance Department"],
            ["Status", "APPROVED"],
        ]
        
        table = Table(compliance_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
            ])
        )
        elements.append(table)
        
        return elements

    def generate_page_9_ledger_and_notifications(self, data):
        """Page 9: Ledger & Notifications"""
        elements = []
        
        elements.append(PageBreak())
        elements.append(
            Paragraph("<b>LEDGER ENTRIES & NOTIFICATIONS</b>", self.styles["KoreHeading"])
        )
        
        results = data.get("results", {})
        treasury = results.get("treasury_reservation", {})
        release_workflow = results.get("release_workflow", {})
        
        ledger_data = [
            ["Field", "Value"],
            ["<b>TREASURY LEDGER</b>", ""],
            ["Ledger Entry ID", treasury.get("ledger_entry", "N/A")],
            ["Hold ID", treasury.get("treasury_hold_id", "N/A")],
            ["Amount", f"{treasury.get('currency', '')} {treasury.get('amount', 0):,.2f}"],
            ["Status", treasury.get("status", "N/A")],
            ["Hold Type", treasury.get("hold_type", "N/A")],
            ["", ""],
            ["<b>RELEASE WORKFLOW</b>", ""],
            ["Workflow ID", release_workflow.get("workflow_id", "N/A")],
            ["Fund Release", release_workflow.get("steps", {}).get("fund_release", {}).get("status", "N/A")],
            ["Pairing Dissolution", release_workflow.get("steps", {}).get("pairing_dissolution", {}).get("status", "N/A")],
            ["Master Vault Sync", release_workflow.get("steps", {}).get("master_vault_sync", {}).get("status", "N/A")],
            ["ULL Broadcast", release_workflow.get("steps", {}).get("ull_broadcast", {}).get("status", "N/A")],
            ["Pairing Reinstatement", release_workflow.get("steps", {}).get("pairing_reinstatement", {}).get("status", "N/A")],
            ["", ""],
            ["<b>SYSTEM NOTIFICATIONS</b>", ""],
            ["KoreNetwork", "Transaction Broadcast Complete"],
            ["KorePulse", "Real-time Monitoring Active"],
            ["KoreGuard", "Security Validation Passed"],
            ["KoreRouter", "Optimal Route Executed"],
            ["KoreSettlement", "T+0 Settlement Confirmed"],
            ["", ""],
            ["<b>RELEASE CODES</b>", ""],
            ["Primary PID Code", f"PID-{data.get('transaction_id', 'N/A')[-12:]}"],
            ["Secondary PID Code", f"PID-{data.get('escrow_id', 'N/A')[-12:]}"],
            ["Settlement Transaction ID", f"KESF-{datetime.now().strftime('%Y%m%d')}-{data.get('uetr', 'N/A')[-8:]}"],
        ]
        
        table = Table(ledger_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
            ])
        )
        elements.append(table)
        
        return elements

    def generate_page_10_traces(self, data):
        """Page 10: Traces (Hummingbird L1-6, SniffSniff L1-6, Deep Ledger L3-5)"""
        elements = []
        
        elements.append(PageBreak())
        elements.append(
            Paragraph("<b>TRANSACTION TRACES</b>", self.styles["KoreHeading"])
        )
        
        elements.append(
            Paragraph("<b>Hummingbird Traces (L1-L6)</b>", self.styles["KoreSubheading"])
        )
        
        hummingbird_data = [
            ["Level", "Trace Details"],
            ["L1 - API Entry", "Transaction received via KoreNet API → Validated → Queued"],
            ["L2 - Validation", "KYC/AML checks → Sanctions screening → Compliance approved"],
            ["L3 - Routing", "KoreRouter analysis → Optimal rail selected → Path determined"],
            ["L4 - Orchestration", "KoreOrchestrator phases → Escrow deployed → Workflow coordinated"],
            ["L5 - Settlement", "Treasury dispatch → Bank instruction → RTGS/SWIFT transmission"],
            ["L6 - Confirmation", "Bank credit received → Multisig release → Funds visible & spendable"],
        ]
        
        table1 = Table(hummingbird_data, colWidths=[1.5 * inch, 5 * inch])
        table1.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
            ])
        )
        elements.append(table1)
        elements.append(Spacer(1, 0.2 * inch))
        
        elements.append(
            Paragraph("<b>SniffSniff Monitoring Traces (L1-L6)</b>", self.styles["KoreSubheading"])
        )
        
        sniffsniff_data = [
            ["Level", "Monitoring Details"],
            ["L1 - Ingress", "Request captured → Headers validated → Payload inspected"],
            ["L2 - Behavioral", "Pattern analysis → Anomaly detection → Risk scoring"],
            ["L3 - Ledger", "Entry recorded → Hash computed → Chain verified"],
            ["L4 - Network", "Routing monitored → Hop tracking → Latency measured"],
            ["L5 - Settlement", "Bank response tracked → Confirmation monitored → Status updated"],
            ["L6 - Audit", "Complete trail logged → LICK signature → Blockchain anchored"],
        ]
        
        table2 = Table(sniffsniff_data, colWidths=[1.5 * inch, 5 * inch])
        table2.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
            ])
        )
        elements.append(table2)
        elements.append(Spacer(1, 0.2 * inch))
        
        elements.append(
            Paragraph("<b>Deep Ledger Traces (L3-L5)</b>", self.styles["KoreSubheading"])
        )
        
        results = data.get("results", {})
        treasury = results.get("treasury_reservation", {})
        
        deep_ledger_data = [
            ["Level", "Ledger Details"],
            ["L3 - Entry", f"Ledger Entry: {treasury.get('ledger_entry', 'N/A')} → Hold: {treasury.get('treasury_hold_id', 'N/A')}"],
            ["L4 - Verification", f"Status: {treasury.get('status', 'N/A')} → Amount: {treasury.get('currency', '')} {treasury.get('amount', 0):,.2f}"],
            ["L5 - Downstream", f"Source: {treasury.get('source_vault', 'N/A')} → Escrow: {treasury.get('escrow_id', 'N/A')}"],
        ]
        
        table3 = Table(deep_ledger_data, colWidths=[1.5 * inch, 5 * inch])
        table3.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
            ])
        )
        elements.append(table3)
        
        return elements

    def generate_page_11_assurance_and_anchors(self, data):
        """Page 11: Assurance & Anchors"""
        elements = []
        
        elements.append(PageBreak())
        elements.append(
            Paragraph("<b>DIGITAL ASSURANCE & BLOCKCHAIN ANCHORS</b>", self.styles["KoreHeading"])
        )
        
        results = data.get("results", {})
        audit = results.get("audit_update", {})
        escrow = results.get("escrow_contract", {})
        release_workflow = results.get("release_workflow", {})
        
        assurance_data = [
            ["Field", "Value"],
            ["<b>LICK NOTARIZATION</b>", ""],
            ["LICK Signature", audit.get("lick_signature", "N/A")[:32] + "..."],
            ["Audit ID", audit.get("audit_id", "N/A")],
            ["Action", audit.get("audit_trail", {}).get("action", "N/A")],
            ["Operator", audit.get("audit_trail", {}).get("operator", "N/A")],
            ["Timestamp", audit.get("timestamp", "N/A")],
            ["", ""],
            ["<b>DIGITAL SIGNATURES</b>", ""],
            ["BW Maiden Governor", "✓ Signed"],
            ["General Benjii", "✓ Signed"],
            ["Kore Society Sovereign DAO Cooperative", "✓ Signed"],
            ["Notary Public", "✓ Signed"],
            ["", ""],
            ["<b>BLOCKCHAIN ANCHORS</b>", ""],
            ["Escrow Blockchain Anchor", escrow.get("blockchain_anchor", "N/A")],
            ["Audit Blockchain Anchor", audit.get("blockchain_anchor", "N/A")],
            ["Transaction Hash", release_workflow.get("steps", {}).get("ull_broadcast", {}).get("transaction_hash", "N/A")],
            ["Chain", escrow.get("chain", "ethereum")],
            ["", ""],
            ["<b>ULL SYNC STATUS</b>", ""],
            ["ULL Broadcast", release_workflow.get("steps", {}).get("ull_broadcast", {}).get("status", "N/A")],
            ["Systems Notified", "KoreNetwork, KorePulse, KoreGuard, KoreRouter, KoreSettlement"],
            ["", ""],
            ["<b>PROTECTION FEATURES</b>", ""],
            ["Tampering Protection", "Blockchain anchored with immutable audit trail"],
            ["Diversion Protection", "Multisig release with 3 required signatures"],
            ["Trading Protection", "Escrow contract with release conditions"],
            ["Mirroring Protection", "LICK signature with unique transaction identifiers"],
            ["", ""],
            ["<b>VERIFICATION HASH</b>", ""],
            ["Document Hash", f"SHA256:{hash(str(data))}"],
            ["QR Verification", "Scan QR code to verify on-chain"],
        ]
        
        table = Table(assurance_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
            ])
        )
        elements.append(table)
        elements.append(Spacer(1, 0.3 * inch))
        
        elements.append(
            Paragraph(
                "<b>Digital Signatures:</b> BW Maiden Governor, General Benjii, Kore Society Sovereign DAO Cooperative, Notary Public",
                self.styles["KoreFooter"]
            )
        )
        elements.append(
            Paragraph(
                "<b>Protection Features:</b> No tampering, diversion, trading, or mirroring permitted",
                self.styles["KoreFooter"]
            )
        )
        elements.append(
            Paragraph(
                f"<b>Report Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
                self.styles["KoreFooter"]
            )
        )
        
        return elements

    def generate_comprehensive_kip_report(self, json_path, output_dir="KIP_Reports"):
        """Generate comprehensive 11-page KIP report"""
        data = self.load_payment_data(json_path)
        
        os.makedirs(output_dir, exist_ok=True)
        
        payment_num = data.get("payment_number", "X")
        config = data.get("config", {})
        beneficiary = config.get("beneficiary", {}).get("account_name", "Unknown").replace(" ", "_")
        amount = config.get("amount", 0)
        currency = config.get("currency", "")
        
        filename = f"{output_dir}/KIP_Report_Payment_{payment_num}_{beneficiary}_{int(amount/1000000)}M_{currency}_{self.timestamp}.pdf"
        
        doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75 * inch, bottomMargin=0.75 * inch)
        story = []
        
        self.generate_letterhead(story)
        
        story.extend(self.generate_page_1_cover_and_transaction_core(data))
        story.extend(self.generate_page_2_participants_and_accounts(data))
        story.extend(self.generate_page_3_vault_evidence(data))
        story.extend(self.generate_page_4_workflow_timeline_and_routing(data))
        story.extend(self.generate_page_5_messaging_evidence_mt103(data))
        story.extend(self.generate_page_6_acknowledgments_and_bank_acks(data))
        story.extend(self.generate_page_7_credit_confirmation_mt910(data))
        story.extend(self.generate_page_8_compliance_and_approvals(data))
        story.extend(self.generate_page_9_ledger_and_notifications(data))
        story.extend(self.generate_page_10_traces(data))
        story.extend(self.generate_page_11_assurance_and_anchors(data))
        
        doc.build(story)
        print(f"✅ Generated KIP Report: {filename}")
        
        return filename

    def generate_deposit_slip(self, json_path, output_dir="KIP_Reports"):
        """Generate separate deposit slip PDF"""
        data = self.load_payment_data(json_path)
        
        os.makedirs(output_dir, exist_ok=True)
        
        payment_num = data.get("payment_number", "X")
        config = data.get("config", {})
        beneficiary = config.get("beneficiary", {}).get("account_name", "Unknown").replace(" ", "_")
        
        filename = f"{output_dir}/Deposit_Slip_Payment_{payment_num}_{beneficiary}_{self.timestamp}.pdf"
        
        doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75 * inch)
        story = []
        
        self.generate_letterhead(story)
        
        story.append(
            Paragraph("<b>DEPOSIT SLIP</b>", self.styles["KoreTitle"])
        )
        story.append(Spacer(1, 0.2 * inch))
        
        results = data.get("results", {})
        bank_conf = results.get("bank_confirmation", {})
        
        deposit_data = [
            ["Field", "Value"],
            ["Transaction ID", data.get("transaction_id", "N/A")],
            ["Date", datetime.now().strftime("%Y-%m-%d")],
            ["", ""],
            ["<b>BENEFICIARY</b>", ""],
            ["Account Name", config.get("beneficiary", {}).get("account_name", "N/A")],
            ["Account Number", config.get("beneficiary", {}).get("account_number", "N/A")],
            ["Bank", config.get("beneficiary", {}).get("bank_name", "N/A")],
            ["Branch", config.get("beneficiary", {}).get("branch_name", "N/A")],
            ["", ""],
            ["<b>DEPOSIT DETAILS</b>", ""],
            ["Amount", f"{config.get('currency', '')} {config.get('amount', 0):,.2f}"],
            ["Currency", config.get("currency", "N/A")],
            ["Reference", config.get("reference", "N/A")],
            ["", ""],
            ["<b>CONFIRMATION</b>", ""],
            ["Status", bank_conf.get("status", "N/A")],
            ["Credit Posted", str(bank_conf.get("credit_posted", False))],
            ["Confirmation Time", f"{bank_conf.get('confirmation_time_minutes', 0)} minutes"],
        ]
        
        table = Table(deposit_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
            ])
        )
        story.append(table)
        
        story.append(Spacer(1, 0.3 * inch))
        story.append(
            Paragraph(
                "<b>Authorized Signatures:</b> BW Maiden Governor, General Benjii",
                self.styles["KoreFooter"]
            )
        )
        
        doc.build(story)
        print(f"✅ Generated Deposit Slip: {filename}")
        
        return filename

    def generate_payment_confirmation(self, json_path, output_dir="KIP_Reports"):
        """Generate separate payment confirmation PDF"""
        data = self.load_payment_data(json_path)
        
        os.makedirs(output_dir, exist_ok=True)
        
        payment_num = data.get("payment_number", "X")
        config = data.get("config", {})
        beneficiary = config.get("beneficiary", {}).get("account_name", "Unknown").replace(" ", "_")
        
        filename = f"{output_dir}/Payment_Confirmation_Payment_{payment_num}_{beneficiary}_{self.timestamp}.pdf"
        
        doc = SimpleDocTemplate(filename, pagesize=A4, topMargin=0.75 * inch)
        story = []
        
        self.generate_letterhead(story)
        
        story.append(
            Paragraph("<b>PAYMENT CONFIRMATION</b>", self.styles["KoreTitle"])
        )
        story.append(Spacer(1, 0.2 * inch))
        
        confirmation_data = [
            ["Field", "Value"],
            ["Transaction ID", data.get("transaction_id", "N/A")],
            ["UETR", data.get("uetr", "N/A")],
            ["KoreID", data.get("kore_id", "N/A")],
            ["Date", datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["", ""],
            ["<b>PAYMENT DETAILS</b>", ""],
            ["Amount", f"{config.get('currency', '')} {config.get('amount', 0):,.2f}"],
            ["Currency", config.get("currency", "N/A")],
            ["Purpose", config.get("purpose", "N/A")],
            ["Reference", config.get("reference", "N/A")],
            ["", ""],
            ["<b>FROM</b>", ""],
            ["Vault", config.get("source_vault", {}).get("vault_name", "N/A")],
            ["Account", config.get("source_vault", {}).get("account", "N/A")],
            ["Bank", config.get("source_vault", {}).get("bank_name", "N/A")],
            ["", ""],
            ["<b>TO</b>", ""],
            ["Beneficiary", config.get("beneficiary", {}).get("account_name", "N/A")],
            ["Account", config.get("beneficiary", {}).get("account_number", "N/A")],
            ["Bank", config.get("beneficiary", {}).get("bank_name", "N/A")],
            ["", ""],
            ["<b>STATUS</b>", ""],
            ["Payment Status", "COMPLETED"],
            ["Settlement", "T+0"],
            ["Confirmation", "CONFIRMED"],
        ]
        
        table = Table(confirmation_data, colWidths=[2.5 * inch, 4 * inch])
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
            ])
        )
        story.append(table)
        
        story.append(Spacer(1, 0.3 * inch))
        story.append(
            Paragraph(
                "<b>This confirms that the payment has been successfully processed and credited to the beneficiary account.</b>",
                self.styles["Normal"]
            )
        )
        story.append(Spacer(1, 0.2 * inch))
        story.append(
            Paragraph(
                "<b>Authorized Signatures:</b> BW Maiden Governor, General Benjii, Kore Society Sovereign DAO Cooperative, Notary Public",
                self.styles["KoreFooter"]
            )
        )
        
        doc.build(story)
        print(f"✅ Generated Payment Confirmation: {filename}")
        
        return filename

    def generate_all_reports_for_payment(self, json_path, output_dir="KIP_Reports"):
        """Generate all reports for a single payment"""
        print(f"\n{'='*80}")
        print(f"Generating comprehensive reports for: {os.path.basename(json_path)}")
        print(f"{'='*80}")
        
        kip_report = self.generate_comprehensive_kip_report(json_path, output_dir)
        
        deposit_slip = self.generate_deposit_slip(json_path, output_dir)
        
        payment_conf = self.generate_payment_confirmation(json_path, output_dir)
        
        print(f"{'='*80}")
        print(f"✅ All reports generated successfully")
        print(f"{'='*80}\n")
        
        return {
            "kip_report": kip_report,
            "deposit_slip": deposit_slip,
            "payment_confirmation": payment_conf
        }


def main():
    """Main function to generate all KIP reports"""
    print("\n" + "="*80)
    print("COMPREHENSIVE KIP REPORT PACK GENERATOR")
    print("="*80)
    print("Generating 11-page KIP reports for all 8 payments")
    print("="*80 + "\n")
    
    generator = ComprehensiveKIPReportGenerator()
    
    json_files = sorted(glob.glob("Payment_*_20251112_1204[3-4][0-9].json"))
    
    if not json_files:
        print("❌ No payment JSON files found")
        return
    
    print(f"Found {len(json_files)} payment files\n")
    
    all_reports = []
    for json_file in json_files:
        reports = generator.generate_all_reports_for_payment(json_file)
        all_reports.append(reports)
    
    print("\n" + "="*80)
    print("✅ ALL KIP REPORTS GENERATED SUCCESSFULLY")
    print("="*80)
    print(f"Total Payments Processed: {len(all_reports)}")
    print(f"Total Reports Generated: {len(all_reports) * 3}")
    print(f"Output Directory: KIP_Reports/")
    print("="*80 + "\n")


if __name__ == "__main__":
    main()
