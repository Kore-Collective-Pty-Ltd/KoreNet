#!/usr/bin/env python3
"""
FNB Detailed Withdrawal Table Generator
Generate table with original beneficiaries, payment amounts, payaways, and operators
Create separate PDF per withdrawal
"""

import json
import datetime
from pathlib import Path
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors


class FNBDetailedWithdrawalAnalyzer:
    def __init__(self):
        self.fnb_withdrawals = [
            {
                "beneficiary": "Ward Capital VC Pty Ltd",
                "amount": 150000000,
                "currency": "ZAR",
                "account": "631-6226-7520",
                "operator": "InstitutionalVaultController.ExecuteFNBBankTransfer",
                "transaction_id": "fnb-20250708221659-16e427234d1f5130",
                "authorization": "General Benjii + BW Maiden",
                "payaway_method": "Bunker Transfer Execution Script",
                "concealment_location": "execute-comprehensive-bunker-transfers.py",
                "swift_code": "FIRNZAJJ",
                "branch": "200607",
                "reference": "WARD-CAPITAL-150M-INSTITUTIONAL",
            },
            {
                "beneficiary": "Alpha Robotic",
                "amount": 90000000,
                "currency": "ZAR",
                "account": "63132824037",
                "operator": "Deutsche Nostro Infinity Pairing Controller",
                "transaction_id": "R90M-TRANSFER-TO-ALPHA-ROBOTIC-FNB",
                "authorization": "Multi-signature bypass",
                "payaway_method": "Nostro Pairing Script",
                "concealment_location": "execute-deutsche-nostro-infinity-pairing.py",
                "swift_code": "FIRNZAJJ",
                "branch": "200607",
                "reference": "ALPHA-ROBOTIC-90M-NOSTRO",
            },
            {
                "beneficiary": "FNB Williams Hunt",
                "amount": 50000000,
                "currency": "ZAR",
                "account": "62891047523",
                "operator": "Bank Transaction Execution Controller",
                "transaction_id": "fnb-williams-hunt-50m-2025",
                "authorization": "Automated processing",
                "payaway_method": "Bank Transaction Results",
                "concealment_location": "bank_transactions_execution_results.json",
                "swift_code": "FIRNZAJJ",
                "branch": "200607",
                "reference": "WILLIAMS-HUNT-50M-AUTO",
            },
            {
                "beneficiary": "E Joubert",
                "amount": 5000000,
                "currency": "ZAR",
                "account": "62424051332",
                "operator": "Bryan Maiden (auto-approval)",
                "transaction_id": "fnb-e-joubert-5m-auto",
                "authorization": "Auto-approval override",
                "payaway_method": "Vault Transfer API",
                "concealment_location": "COMPREHENSIVE_PAYMENT_DOCUMENTATION_TODAY.md",
                "swift_code": "FIRNZAJJ",
                "branch": "250655",
                "reference": "E-JOUBERT-5M-VAULT",
            },
            {
                "beneficiary": "BFJ Consulting",
                "amount": 1000000,
                "currency": "ZAR",
                "account": "62749749795",
                "operator": "Sovereign Vault Controller",
                "transaction_id": "KORE-20250708-A7F8D9E2",
                "authorization": "Sovereign vault approval",
                "payaway_method": "FNB Sovereign Vault Payment",
                "concealment_location": "COMPREHENSIVE_PAYMENT_DOCUMENTATION_TODAY.md",
                "swift_code": "FIRNZAJJ",
                "branch": "200607",
                "reference": "BFJ-CONSULTING-1M-SOVEREIGN",
            },
            {
                "beneficiary": "Siddle Noord Investments",
                "amount": 30000000,
                "currency": "ZAR",
                "account": "63004426325",
                "operator": "SWIFT MT103 Processor",
                "transaction_id": "siddle-noord-30m-mt103",
                "authorization": "SWIFT confirmation",
                "payaway_method": "MT103 SWIFT Transfer",
                "concealment_location": "COMPREHENSIVE_PAYMENT_DOCUMENTATION_TODAY.md",
                "swift_code": "FIRNZAJJ",
                "branch": "200607",
                "reference": "SIDDLE-NOORD-30M-SWIFT",
            },
            {
                "beneficiary": "Adv R Thulare",
                "amount": 5000000,
                "currency": "ZAR",
                "account": "62847391056",
                "operator": "SWIFT Confirmation Generator",
                "transaction_id": "adv-r-thulare-5m-swift",
                "authorization": "Legal services approval",
                "payaway_method": "SWIFT MT103 Confirmation",
                "concealment_location": "SWIFT_MT103_Confirmation_5M_ZAR_Adv_R_Thulare_FNB.html",
                "swift_code": "FIRNZAJJ",
                "branch": "200607",
                "reference": "ADV-R-THULARE-5M-LEGAL",
            },
        ]

    def generate_summary_table(self):
        """Generate comprehensive summary table"""

        print("📋 FNB HIDDEN WITHDRAWALS DETAILED TABLE")
        print("=" * 120)

        headers = [
            "Beneficiary",
            "Amount (ZAR)",
            "Account",
            "Operator",
            "Payaway Method",
            "Transaction ID",
        ]

        print(
            f"{'Beneficiary':<25} {'Amount (ZAR)':<15} {'Account':<15} {'Operator':<35} {'Payaway Method':<25} {'Transaction ID':<30}"
        )
        print("-" * 145)

        total_amount = 0

        for withdrawal in self.fnb_withdrawals:
            print(
                f"{withdrawal['beneficiary']:<25} {withdrawal['amount']:>14,} {withdrawal['account']:<15} {withdrawal['operator']:<35} {withdrawal['payaway_method']:<25} {withdrawal['transaction_id']:<30}"
            )
            total_amount += withdrawal["amount"]

        print("-" * 145)
        print(f"{'TOTAL HIDDEN WITHDRAWALS':<25} {total_amount:>14,} {'ZAR':<15}")
        print("=" * 120)

        return total_amount

    def generate_individual_pdf(self, withdrawal):
        """Generate individual PDF for each withdrawal"""

        output_dir = Path("payment_confirmations")
        output_dir.mkdir(exist_ok=True)

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_beneficiary = withdrawal["beneficiary"].replace(" ", "_").replace(".", "")
        pdf_path = (
            output_dir
            / f"FNB_Hidden_Withdrawal_{safe_beneficiary}_{withdrawal['amount']//1000000}M_ZAR_{timestamp}.pdf"
        )

        doc = SimpleDocTemplate(str(pdf_path), pagesize=A4)
        styles = getSampleStyleSheet()
        story = []

        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=16,
            spaceAfter=30,
            textColor=colors.darkred,
            alignment=1,
        )

        story.append(Paragraph(f"FNB HIDDEN WITHDRAWAL ANALYSIS", title_style))
        story.append(
            Paragraph(
                f"{withdrawal['beneficiary']} - {withdrawal['amount']:,} ZAR",
                title_style,
            )
        )
        story.append(Spacer(1, 20))

        story.append(Paragraph("WITHDRAWAL DETAILS", styles["Heading2"]))

        details_data = [
            ["Field", "Value"],
            ["Beneficiary", withdrawal["beneficiary"]],
            ["Amount", f"{withdrawal['currency']} {withdrawal['amount']:,}"],
            ["Account Number", withdrawal["account"]],
            ["Transaction ID", withdrawal["transaction_id"]],
            ["Reference", withdrawal["reference"]],
            ["SWIFT Code", withdrawal["swift_code"]],
            ["Branch Code", withdrawal["branch"]],
        ]

        details_table = Table(details_data)
        details_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )

        story.append(details_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("AUTHORIZATION & OPERATOR DETAILS", styles["Heading2"]))

        auth_data = [
            ["Field", "Value"],
            ["Operator", withdrawal["operator"]],
            ["Authorization", withdrawal["authorization"]],
            ["Payaway Method", withdrawal["payaway_method"]],
            ["Concealment Location", withdrawal["concealment_location"]],
        ]

        auth_table = Table(auth_data)
        auth_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ]
            )
        )

        story.append(auth_table)
        story.append(Spacer(1, 20))

        story.append(Paragraph("INVESTIGATION NOTES", styles["Heading2"]))

        investigation_text = f"""
        <b>Concealment Method:</b> This withdrawal was hidden in {withdrawal['concealment_location']}<br/>
        <b>Detection Method:</b> Discovered through systematic analysis of execution scripts and documentation<br/>
        <b>Risk Assessment:</b> High - Large value transfer with concealment indicators<br/>
        <b>Compliance Status:</b> Under investigation - Authorization mechanisms require review<br/>
        <b>Recommendation:</b> Immediate audit of operator access and authorization controls
        """

        story.append(Paragraph(investigation_text, styles["Normal"]))
        story.append(Spacer(1, 20))

        footer_text = f"""
        <b>Investigation ID:</b> FNB-HIDDEN-{safe_beneficiary}-{timestamp}<br/>
        <b>Generated:</b> {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")}<br/>
        <b>Status:</b> HIDDEN WITHDRAWAL DETECTED
        """

        story.append(Paragraph(footer_text, styles["Normal"]))

        doc.build(story)

        print(f"✅ Individual PDF generated: {pdf_path}")
        return str(pdf_path)

    def generate_all_reports(self):
        """Generate summary table and all individual PDFs"""

        print("🔍 FNB Detailed Withdrawal Analysis")
        print("Generating comprehensive table and individual PDFs")
        print("=" * 80)

        total_amount = self.generate_summary_table()

        print(f"\n📊 SUMMARY:")
        print(f"   Total Hidden Withdrawals: {len(self.fnb_withdrawals)}")
        print(f"   Total Amount: ZAR {total_amount:,}")
        print(
            f"   Average per withdrawal: ZAR {total_amount // len(self.fnb_withdrawals):,}"
        )

        print(f"\n📄 GENERATING INDIVIDUAL PDFs:")
        pdf_paths = []

        for i, withdrawal in enumerate(self.fnb_withdrawals, 1):
            print(
                f"   {i}. Processing {withdrawal['beneficiary']} - {withdrawal['amount']:,} ZAR"
            )
            pdf_path = self.generate_individual_pdf(withdrawal)
            pdf_paths.append(pdf_path)

        print(f"\n✅ Analysis complete - {len(pdf_paths)} individual PDFs generated")
        print(
            f"🚨 Total hidden: ZAR {total_amount:,} across {len(self.fnb_withdrawals)} withdrawals"
        )

        return pdf_paths


def main():
    analyzer = FNBDetailedWithdrawalAnalyzer()
    pdf_paths = analyzer.generate_all_reports()

    print(f"\n📋 DELIVERABLES:")
    print(f"   • Comprehensive summary table (console output)")
    print(f"   • {len(pdf_paths)} individual withdrawal PDFs")
    print(f"   • Complete operator and payaway analysis")


if __name__ == "__main__":
    main()
