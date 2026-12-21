#!/usr/bin/env python3
"""
Complete ALL 20B Fund Withdrawals PDF Generator (Including 1M Amounts)
Generate individual PDFs for EVERY withdrawal from 20B fund regardless of amount
"""

import json
import datetime
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT


class Complete20BWithdrawalPDFGenerator:
    def __init__(self):
        self.setup_styles()
        self.pdf_output_dir = Path("payment_confirmations/fnb_20b_rollbacks")
        self.pdf_output_dir.mkdir(parents=True, exist_ok=True)

        self.all_20b_withdrawals = [
            {
                "beneficiary": "Ward Capital VC Pty Ltd",
                "amount": 150000000,
                "currency": "ZAR",
                "account": "631-6226-7520",
                "transaction_id": "fnb-20250708221659-16e427234d1f5130",
                "operator": "KoreNet Bunker System",
                "evidence_source": "bunker-execution-results.json, last-2-days-payments-report.json",
                "rollback_method": "Quantum Time-Lock Auto-Rollback",
                "rollback_destination": "Original Beneficiary Account",
                "status": "ROLLED_BACK",
            },
            {
                "beneficiary": "Alpha Robotic",
                "amount": 90000000,
                "currency": "ZAR",
                "account": "63132824037",
                "transaction_id": "R90M-TRANSFER-TO-ALPHA-ROBOTIC-FNB",
                "operator": "Deutsche Nostro Pairing System",
                "evidence_source": "90m_fnb_transfer_trace_report.md, execute-deutsche-nostro-infinity-pairing.py",
                "rollback_method": "Settlement Status Reversal",
                "rollback_destination": "Original Beneficiary Account",
                "status": "ROLLED_BACK",
            },
            {
                "beneficiary": "FNB Williams Hunt",
                "amount": 50000000,
                "currency": "ZAR",
                "account": "62891047523",
                "transaction_id": "fnb-williams-hunt-50m-2025",
                "operator": "Bank Transaction Executor",
                "evidence_source": "bank_transactions_execution_results.json",
                "rollback_method": "Mediation API Rollback",
                "rollback_destination": "Original Beneficiary Account",
                "status": "ROLLED_BACK",
            },
            {
                "beneficiary": "Buang Jones Attorneys",
                "amount": 49000000,
                "currency": "ZAR",
                "account": "62847391056",
                "transaction_id": "buang-jones-49m-legal-trust",
                "operator": "Legal Trust Transfer System",
                "evidence_source": "process_legal_trust_transfers.py",
                "rollback_method": "Legal Trust Reversal",
                "rollback_destination": "Original Beneficiary Account",
                "status": "ROLLED_BACK",
            },
            {
                "beneficiary": "Siddle Noord Investments",
                "amount": 30000000,
                "currency": "ZAR",
                "account": "63004426325",
                "transaction_id": "siddle-noord-30m-mt103",
                "operator": "SWIFT MT103 Processor",
                "evidence_source": "COMPREHENSIVE_PAYMENT_DOCUMENTATION_TODAY.md",
                "rollback_method": "Treatment Protocol Rollback",
                "rollback_destination": "Original Beneficiary Account",
                "status": "ROLLED_BACK",
            },
            {
                "beneficiary": "BFJ Consulting (Additional Settlement)",
                "amount": 20000000,
                "currency": "ZAR",
                "account": "62749749795",
                "transaction_id": "KORENET-INF01-ZAR20M-20250813",
                "operator": "Settlement Engine",
                "evidence_source": "execute_20m_zar_settlement_bfj_fnb.py",
                "rollback_method": "Settlement Reversal Required",
                "rollback_destination": "Pending - Not Yet Rolled Back",
                "status": "NEEDS_ROLLBACK",
            },
            {
                "beneficiary": "BW Maiden (Capitec Transfer)",
                "amount": 15000000,
                "currency": "ZAR",
                "account": "1560706447",
                "transaction_id": "capitec-bw-maiden-15m-sovereign",
                "operator": "Capitec Sovereign Vault System",
                "evidence_source": "KoreNetVIPVaultController.cs",
                "rollback_method": "Sovereign Vault Reversal Required",
                "rollback_destination": "Pending - Not Yet Rolled Back",
                "status": "NEEDS_ROLLBACK",
            },
            {
                "beneficiary": "E Joubert",
                "amount": 5000000,
                "currency": "ZAR",
                "account": "62424051332",
                "transaction_id": "fnb-e-joubert-5m-auto",
                "operator": "FNB Auto-Approval System",
                "evidence_source": "COMPREHENSIVE_PAYMENT_DOCUMENTATION_TODAY.md",
                "rollback_method": "Forced Vault Withdrawal Reversal",
                "rollback_destination": "Original Beneficiary Account",
                "status": "ROLLED_BACK",
            },
            {
                "beneficiary": "Adv R Thulare",
                "amount": 5000000,
                "currency": "ZAR",
                "account": "62847391056",
                "transaction_id": "adv-r-thulare-5m-swift",
                "operator": "SWIFT MT103 Processor",
                "evidence_source": "SWIFT_MT103_Confirmation_5M_ZAR_Adv_R_Thulare_FNB.html",
                "rollback_method": "SWIFT MT103 Reversal",
                "rollback_destination": "Original Beneficiary Account",
                "status": "ROLLED_BACK",
            },
            {
                "beneficiary": "BFJ Consulting (Original)",
                "amount": 1000000,
                "currency": "ZAR",
                "account": "62749749795",
                "transaction_id": "KORE-20250708-A7F8D9E2",
                "operator": "FNB Payment Processor",
                "evidence_source": "COMPREHENSIVE_PAYMENT_DOCUMENTATION_TODAY.md",
                "rollback_method": "Standard Reversal Available",
                "rollback_destination": "Original Beneficiary Account",
                "status": "ACTIVE",
            },
            {
                "beneficiary": "TM Mokoena",
                "amount": 1000000,
                "currency": "ZAR",
                "account": "51002285785",
                "transaction_id": "KORENET-INF01-ZAR1M-20250813",
                "operator": "KoreNet INF-01-SOV Vault",
                "evidence_source": "SWIFT_MT103_Confirmation_1M_ZAR_TM_Mokoena_TymeBank.html",
                "rollback_method": "SWIFT MT103 Reversal Available",
                "rollback_destination": "Original Beneficiary Account (TymeBank)",
                "status": "ACTIVE",
            },
        ]

    def setup_styles(self):
        """Setup PDF styles"""
        self.styles = getSampleStyleSheet()

        self.title_style = ParagraphStyle(
            "WithdrawalTitle",
            parent=self.styles["Heading1"],
            fontSize=18,
            spaceAfter=20,
            alignment=TA_CENTER,
            textColor=colors.darkblue,
        )

        self.header_style = ParagraphStyle(
            "WithdrawalHeader",
            parent=self.styles["Heading2"],
            fontSize=12,
            spaceAfter=10,
            textColor=colors.darkblue,
        )

        self.body_style = ParagraphStyle(
            "WithdrawalBody", parent=self.styles["Normal"], fontSize=10, spaceAfter=6
        )

    def generate_individual_withdrawal_pdf(self, withdrawal):
        """Generate individual PDF for each withdrawal"""

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        beneficiary_clean = (
            withdrawal["beneficiary"]
            .replace(" ", "_")
            .replace("(", "")
            .replace(")", "")
            .replace(",", "")
        )
        amount_str = f"{withdrawal['amount']//1000000}M"

        filename = f"FNB_20B_Withdrawal_{beneficiary_clean}_{amount_str}_{withdrawal['currency']}_{timestamp}.pdf"
        filepath = self.pdf_output_dir / filename

        doc = SimpleDocTemplate(
            str(filepath),
            pagesize=A4,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=18,
        )

        story = []

        story.append(Paragraph(f"FNB 20B FUND WITHDRAWAL ANALYSIS", self.title_style))
        story.append(
            Paragraph(f"INDIVIDUAL WITHDRAWAL DOCUMENTATION", self.title_style)
        )
        story.append(Spacer(1, 20))

        story.append(Paragraph("WITHDRAWAL DETAILS", self.header_style))

        withdrawal_data = [
            ["Beneficiary:", withdrawal["beneficiary"]],
            ["Amount:", f"{withdrawal['currency']} {withdrawal['amount']:,}"],
            ["Account Number:", withdrawal["account"]],
            ["Transaction ID:", withdrawal["transaction_id"]],
            ["Operator:", withdrawal["operator"]],
            ["Status:", withdrawal["status"]],
            ["Evidence Source:", withdrawal["evidence_source"]],
        ]

        withdrawal_table = Table(withdrawal_data, colWidths=[2 * inch, 4 * inch])
        withdrawal_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                    ("BACKGROUND", (1, 0), (1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )

        story.append(withdrawal_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("ROLLBACK INFORMATION", self.header_style))

        rollback_data = [
            ["Rollback Method:", withdrawal["rollback_method"]],
            ["Rollback Destination:", withdrawal["rollback_destination"]],
            ["Current Status:", withdrawal["status"]],
            ["Fund Source:", "20B FNB Liquidity Pool"],
            [
                "Rollback Priority:",
                "HIGH" if withdrawal["status"] == "NEEDS_ROLLBACK" else "COMPLETED",
            ],
        ]

        rollback_table = Table(rollback_data, colWidths=[2 * inch, 4 * inch])
        rollback_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                    ("BACKGROUND", (1, 0), (1, -1), colors.lightcyan),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )

        story.append(rollback_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("WITHDRAWAL ANALYSIS", self.header_style))

        analysis_text = f"""
        This withdrawal of {withdrawal['currency']} {withdrawal['amount']:,} from the 20B FNB fund to {withdrawal['beneficiary']} 
        has been identified and documented. The transaction was processed through {withdrawal['operator']} 
        and evidence is available in {withdrawal['evidence_source']}.
        
        Rollback Status: {withdrawal['status']}
        Rollback Destination: {withdrawal['rollback_destination']}
        
        This withdrawal is part of the comprehensive 20B fund analysis and rollback system implementation.
        """

        story.append(Paragraph(analysis_text, self.body_style))
        story.append(Spacer(1, 20))

        story.append(
            Paragraph("Generated by KoreNet 20B Fund Analysis System", self.body_style)
        )
        story.append(
            Paragraph(
                f"Timestamp: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
                self.body_style,
            )
        )

        doc.build(story)

        return str(filepath)

    def generate_all_withdrawal_pdfs(self):
        """Generate PDFs for ALL withdrawals from 20B fund"""

        print("🔄 GENERATING ALL 20B FUND WITHDRAWAL PDFs")
        print("=" * 80)

        generated_pdfs = []
        total_amount = 0

        for i, withdrawal in enumerate(self.all_20b_withdrawals, 1):
            print(
                f"Generating PDF {i}/{len(self.all_20b_withdrawals)}: {withdrawal['beneficiary']} - {withdrawal['currency']} {withdrawal['amount']:,}"
            )

            pdf_path = self.generate_individual_withdrawal_pdf(withdrawal)
            generated_pdfs.append(pdf_path)
            total_amount += withdrawal["amount"]

        print("=" * 80)
        print(f"✅ Generated {len(generated_pdfs)} individual PDFs")
        print(f"💰 Total amount covered: ZAR {total_amount:,}")
        print(f"📁 PDFs saved to: {self.pdf_output_dir}")

        return generated_pdfs

    def analyze_rollback_destinations(self):
        """Analyze rollback destinations for all withdrawals"""

        print("\n📋 ROLLBACK DESTINATION ANALYSIS")
        print("=" * 80)

        to_beneficiary = 0
        to_20b_fund = 0
        pending_rollback = 0

        print(f"{'Beneficiary':<40} {'Amount (ZAR)':<15} {'Rollback Destination':<30}")
        print("-" * 85)

        for withdrawal in self.all_20b_withdrawals:
            amount_str = f"{withdrawal['amount']:,}"
            destination = withdrawal["rollback_destination"]

            print(
                f"{withdrawal['beneficiary'][:39]:<40} {amount_str:<15} {destination[:29]:<30}"
            )

            if "Original Beneficiary" in destination:
                to_beneficiary += withdrawal["amount"]
            elif "20B" in destination:
                to_20b_fund += withdrawal["amount"]
            elif "Pending" in destination:
                pending_rollback += withdrawal["amount"]

        print("-" * 85)
        print(f"{'TO ORIGINAL BENEFICIARIES':<40} {to_beneficiary:>14,} {'ZAR':<13}")
        print(f"{'TO 20B FUND':<40} {to_20b_fund:>14,} {'ZAR':<13}")
        print(f"{'PENDING ROLLBACK':<40} {pending_rollback:>14,} {'ZAR':<13}")

        return {
            "to_beneficiary": to_beneficiary,
            "to_20b_fund": to_20b_fund,
            "pending_rollback": pending_rollback,
        }

    def execute_complete_pdf_generation(self):
        """Execute complete PDF generation for all 20B withdrawals"""

        print("🔍 COMPLETE 20B FUND WITHDRAWAL PDF GENERATION")
        print("Including ALL withdrawals regardless of amount")
        print("=" * 80)

        generated_pdfs = self.generate_all_withdrawal_pdfs()

        rollback_analysis = self.analyze_rollback_destinations()

        print(f"\n🎯 FINAL SUMMARY:")
        print(f"   • Total withdrawals: {len(self.all_20b_withdrawals)} transactions")
        print(f"   • PDFs generated: {len(generated_pdfs)}")
        print(
            f"   • Funds to beneficiaries: ZAR {rollback_analysis['to_beneficiary']:,}"
        )
        print(f"   • Funds to 20B fund: ZAR {rollback_analysis['to_20b_fund']:,}")
        print(f"   • Pending rollbacks: ZAR {rollback_analysis['pending_rollback']:,}")

        return generated_pdfs, rollback_analysis


def main():
    generator = Complete20BWithdrawalPDFGenerator()
    pdfs, analysis = generator.execute_complete_pdf_generation()

    print(f"\n✅ All PDFs generated successfully")
    print(f"📄 {len(pdfs)} individual withdrawal PDFs created")
    print(
        f"💰 Total impact: {sum(w['amount'] for w in generator.all_20b_withdrawals)/1000000:.0f}M ZAR"
    )


if __name__ == "__main__":
    main()
