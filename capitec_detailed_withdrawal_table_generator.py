#!/usr/bin/env python3
"""
Capitec Detailed Withdrawal Table Generator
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


class CapitecDetailedWithdrawalAnalyzer:
    def __init__(self):
        self.capitec_withdrawals = [
            {
                "beneficiary": "BW Maiden",
                "amount": 15000000,
                "currency": "ZAR",
                "account": "1560706447",
                "operator": "Capitec Sovereign Vault Operations Controller",
                "transaction_id": "capitec-bw-maiden-15m-sovereign",
                "authorization": "Sovereign vault transfer approval",
                "payaway_method": "Sovereign Vault Transfer with MT103",
                "concealment_location": "bank_transactions_execution_results.json",
                "swift_code": "CABLZAJJ",
                "branch": "250655",
                "reference": "BW-MAIDEN-15M-SOVEREIGN-VAULT",
            },
            {
                "beneficiary": "Lance Brogden Bond Operations",
                "amount": 180000000,
                "currency": "EUR",
                "account": "1560706447",
                "operator": "Sentinel Vault Bank Withdrawal Service",
                "transaction_id": "capitec-lance-brogden-180m-eur-bond",
                "authorization": "Bond operations approval",
                "payaway_method": "EUR Bond Operations Transfer",
                "concealment_location": "Sentinel.Core/Services/VaultBankWithdrawalService.cs",
                "swift_code": "CABLZAJJ",
                "branch": "250655",
                "reference": "LANCE-BROGDEN-180M-EUR-BOND",
            },
            {
                "beneficiary": "BW Maiden (Small Transfer)",
                "amount": 5000,
                "currency": "ZAR",
                "account": "1560706447",
                "operator": "KoreNet VIP Vault Controller",
                "transaction_id": "capitec-bw-maiden-5k-forced",
                "authorization": "Forced transfer approval bypass",
                "payaway_method": "VIP Vault Forced Transfer",
                "concealment_location": "SentinelWebApi/Controllers/KoreNetVIPVaultController.cs",
                "swift_code": "CABLZAJJ",
                "branch": "250655",
                "reference": "BW-MAIDEN-5K-FORCED-TRANSFER",
            },
            {
                "beneficiary": "BW Maiden (Multi-Sig Operations)",
                "amount": 25000000,
                "currency": "ZAR",
                "account": "1560706447",
                "operator": "KoreNet VIP Vault Multi-Signature Controller",
                "transaction_id": "capitec-bw-maiden-25m-multisig",
                "authorization": "Multi-signature vault operations",
                "payaway_method": "Multi-Signature Vault Transfer",
                "concealment_location": "SentinelWebApi/Controllers/KoreNetVIPVaultController.cs",
                "swift_code": "CABLZAJJ",
                "branch": "250655",
                "reference": "BW-MAIDEN-25M-MULTISIG-VAULT",
            },
            {
                "beneficiary": "BW Maiden (Payment Compiler)",
                "amount": 10000000,
                "currency": "ZAR",
                "account": "1560706447",
                "operator": "SA Banking Payment Compiler",
                "transaction_id": "capitec-bw-maiden-10m-compiler",
                "authorization": "Payment compiler extraction",
                "payaway_method": "Banking Payment Compiler Transfer",
                "concealment_location": "sa_banking_payment_compiler.py",
                "swift_code": "CABLZAJJ",
                "branch": "250655",
                "reference": "BW-MAIDEN-10M-COMPILER",
            },
        ]

    def generate_summary_table(self):
        """Generate comprehensive summary table"""

        print("📋 CAPITEC HIDDEN WITHDRAWALS DETAILED TABLE")
        print("=" * 120)

        headers = [
            "Beneficiary",
            "Amount",
            "Currency",
            "Account",
            "Operator",
            "Payaway Method",
            "Transaction ID",
        ]

        print(
            f"{'Beneficiary':<30} {'Amount':<12} {'Currency':<8} {'Account':<12} {'Operator':<40} {'Payaway Method':<30} {'Transaction ID':<35}"
        )
        print("-" * 167)

        total_amount_zar = 0
        total_amount_eur = 0

        for withdrawal in self.capitec_withdrawals:
            amount_str = f"{withdrawal['amount']:,}"
            print(
                f"{withdrawal['beneficiary']:<30} {amount_str:<12} {withdrawal['currency']:<8} {withdrawal['account']:<12} {withdrawal['operator']:<40} {withdrawal['payaway_method']:<30} {withdrawal['transaction_id']:<35}"
            )

            if withdrawal["currency"] == "ZAR":
                total_amount_zar += withdrawal["amount"]
            elif withdrawal["currency"] == "EUR":
                total_amount_eur += withdrawal["amount"]

        print("-" * 167)
        print(f"{'TOTAL HIDDEN WITHDRAWALS':<30} {total_amount_zar:>11,} {'ZAR':<8}")
        if total_amount_eur > 0:
            print(
                f"{'TOTAL HIDDEN WITHDRAWALS':<30} {total_amount_eur:>11,} {'EUR':<8}"
            )
        print("=" * 120)

        return {"ZAR": total_amount_zar, "EUR": total_amount_eur}

    def generate_individual_pdf(self, withdrawal):
        """Generate individual PDF for each withdrawal"""

        output_dir = Path("payment_confirmations")
        output_dir.mkdir(exist_ok=True)

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_beneficiary = (
            withdrawal["beneficiary"]
            .replace(" ", "_")
            .replace("(", "")
            .replace(")", "")
            .replace(".", "")
        )
        amount_str = (
            f"{withdrawal['amount']//1000000}M"
            if withdrawal["amount"] >= 1000000
            else f"{withdrawal['amount']//1000}K"
        )
        pdf_path = (
            output_dir
            / f"Capitec_Hidden_Withdrawal_{safe_beneficiary}_{amount_str}_{withdrawal['currency']}_{timestamp}.pdf"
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

        story.append(Paragraph(f"CAPITEC HIDDEN WITHDRAWAL ANALYSIS", title_style))
        story.append(
            Paragraph(
                f"{withdrawal['beneficiary']} - {withdrawal['currency']} {withdrawal['amount']:,}",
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
        <b>Detection Method:</b> Discovered through systematic analysis of Capitec-related execution scripts and vault services<br/>
        <b>Risk Assessment:</b> High - Large value transfer with concealment indicators<br/>
        <b>Compliance Status:</b> Under investigation - Authorization mechanisms require review<br/>
        <b>Bank Details:</b> Capitec Bank (SWIFT: CABLZAJJ, Branch: {withdrawal['branch']})<br/>
        <b>Recommendation:</b> Immediate audit of operator access and Capitec vault authorization controls
        """

        story.append(Paragraph(investigation_text, styles["Normal"]))
        story.append(Spacer(1, 20))

        footer_text = f"""
        <b>Investigation ID:</b> CAPITEC-HIDDEN-{safe_beneficiary}-{timestamp}<br/>
        <b>Generated:</b> {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")}<br/>
        <b>Status:</b> HIDDEN CAPITEC WITHDRAWAL DETECTED
        """

        story.append(Paragraph(footer_text, styles["Normal"]))

        doc.build(story)

        print(f"✅ Individual PDF generated: {pdf_path}")
        return str(pdf_path)

    def generate_all_reports(self):
        """Generate summary table and all individual PDFs"""

        print("🔍 Capitec Detailed Withdrawal Analysis")
        print("Generating comprehensive table and individual PDFs")
        print("=" * 80)

        totals = self.generate_summary_table()

        print(f"\n📊 SUMMARY:")
        print(f"   Total Hidden Withdrawals: {len(self.capitec_withdrawals)}")
        print(f"   Total ZAR Amount: {totals['ZAR']:,}")
        if totals["EUR"] > 0:
            print(f"   Total EUR Amount: {totals['EUR']:,}")
        print(
            f"   Average per withdrawal: ZAR {totals['ZAR'] // len(self.capitec_withdrawals):,}"
        )

        print(f"\n📄 GENERATING INDIVIDUAL PDFs:")
        pdf_paths = []

        for i, withdrawal in enumerate(self.capitec_withdrawals, 1):
            print(
                f"   {i}. Processing {withdrawal['beneficiary']} - {withdrawal['currency']} {withdrawal['amount']:,}"
            )
            pdf_path = self.generate_individual_pdf(withdrawal)
            pdf_paths.append(pdf_path)

        print(f"\n✅ Analysis complete - {len(pdf_paths)} individual PDFs generated")
        print(
            f"🚨 Total hidden: ZAR {totals['ZAR']:,} + EUR {totals['EUR']:,} across {len(self.capitec_withdrawals)} withdrawals"
        )

        return pdf_paths


def main():
    analyzer = CapitecDetailedWithdrawalAnalyzer()
    pdf_paths = analyzer.generate_all_reports()

    print(f"\n📋 DELIVERABLES:")
    print(f"   • Comprehensive summary table (console output)")
    print(f"   • {len(pdf_paths)} individual withdrawal PDFs")
    print(f"   • Complete operator and payaway analysis for Capitec")
    print(f"   • All withdrawals linked to BW Maiden account 1560706447")


if __name__ == "__main__":
    main()
