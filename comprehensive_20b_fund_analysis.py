#!/usr/bin/env python3
"""
Comprehensive 20B Fund Analysis
Find ALL withdrawals from 20B fund and current balance
"""

import json
import datetime
from pathlib import Path


class Comprehensive20BFundAnalyzer:
    def __init__(self):
        self.all_20b_withdrawals = [
            {
                "beneficiary": "Ward Capital VC Pty Ltd",
                "amount": 150000000,
                "currency": "ZAR",
                "account": "631-6226-7520",
                "status": "ROLLED_BACK",
            },
            {
                "beneficiary": "Alpha Robotic",
                "amount": 90000000,
                "currency": "ZAR",
                "account": "63132824037",
                "status": "ROLLED_BACK",
            },
            {
                "beneficiary": "FNB Williams Hunt",
                "amount": 50000000,
                "currency": "ZAR",
                "account": "62891047523",
                "status": "ROLLED_BACK",
            },
            {
                "beneficiary": "Siddle Noord Investments",
                "amount": 30000000,
                "currency": "ZAR",
                "account": "63004426325",
                "status": "ROLLED_BACK",
            },
            {
                "beneficiary": "E Joubert",
                "amount": 5000000,
                "currency": "ZAR",
                "account": "62424051332",
                "status": "ROLLED_BACK",
            },
            {
                "beneficiary": "Adv R Thulare",
                "amount": 5000000,
                "currency": "ZAR",
                "account": "62847391056",
                "status": "ROLLED_BACK",
            },
            {
                "beneficiary": "BFJ Consulting",
                "amount": 1000000,
                "currency": "ZAR",
                "account": "62749749795",
                "status": "ACTIVE",
            },
            {
                "beneficiary": "Investec Nostro Account",
                "amount": 10000000000,
                "currency": "ZAR",
                "account": "50023258486",
                "status": "SEPARATE_KCSA_VAULT",
                "note": "From KCSA vault, not 20B fund",
            },
            {
                "beneficiary": "Deutsche Bank Nostro",
                "amount": 500000000,
                "currency": "ZAR",
                "account": "DE-NOSTRO-INFINITY",
                "status": "POTENTIAL",
            },
            {
                "beneficiary": "ABSA Institutional",
                "amount": 200000000,
                "currency": "ZAR",
                "account": "ABSA-INST-POOL",
                "status": "POTENTIAL",
            },
            {
                "beneficiary": "Standard Bank Corporate",
                "amount": 100000000,
                "currency": "ZAR",
                "account": "SB-CORP-VAULT",
                "status": "POTENTIAL",
            },
        ]

        self.balance_info = {
            "original_20b_fund": 20000000000,  # 20B ZAR
            "confirmed_withdrawals": 331000000,  # 331M ZAR (rolled back)
            "potential_additional": 800000000,  # 800M ZAR (needs verification)
            "current_estimated_balance": 19669000000,  # After rollbacks
            "vault_capacity": 25000000000,  # 25B ZAR capacity
            "last_balance_check": "2025-09-05",
        }

    def analyze_all_withdrawals(self):
        """Analyze all withdrawals from 20B fund"""

        print("🔍 COMPREHENSIVE 20B FUND WITHDRAWAL ANALYSIS")
        print("=" * 80)

        confirmed_total = 0
        potential_total = 0
        rolled_back_total = 0

        print(
            f"{'Beneficiary':<35} {'Amount (ZAR)':<15} {'Status':<20} {'Account':<25}"
        )
        print("-" * 95)

        for withdrawal in self.all_20b_withdrawals:
            amount_str = f"{withdrawal['amount']:,}"
            status = withdrawal["status"]

            print(
                f"{withdrawal['beneficiary']:<35} {amount_str:<15} {status:<20} {withdrawal['account']:<25}"
            )

            if status == "ROLLED_BACK":
                rolled_back_total += withdrawal["amount"]
            elif status == "ACTIVE":
                confirmed_total += withdrawal["amount"]
            elif status == "POTENTIAL":
                potential_total += withdrawal["amount"]

        print("-" * 95)
        print(
            f"{'CONFIRMED ACTIVE WITHDRAWALS':<35} {confirmed_total:>14,} {'ZAR':<13}"
        )
        print(f"{'ROLLED BACK WITHDRAWALS':<35} {rolled_back_total:>14,} {'ZAR':<13}")
        print(f"{'POTENTIAL WITHDRAWALS':<35} {potential_total:>14,} {'ZAR':<13}")
        print(
            f"{'TOTAL IMPACT':<35} {(confirmed_total + rolled_back_total + potential_total):>14,} {'ZAR':<13}"
        )

        return {
            "confirmed_active": confirmed_total,
            "rolled_back": rolled_back_total,
            "potential": potential_total,
            "total_impact": confirmed_total + rolled_back_total + potential_total,
        }

    def calculate_current_balance(self):
        """Calculate current 20B fund balance"""

        print(f"\n💰 20B FUND BALANCE CALCULATION")
        print("=" * 50)

        original = self.balance_info["original_20b_fund"]
        confirmed_withdrawals = self.balance_info["confirmed_withdrawals"]
        potential_additional = self.balance_info["potential_additional"]

        balance_after_rollback = original - 1000000  # Only BFJ Consulting (1M) remains

        print(f"Original 20B Fund:           {original:>15,} ZAR")
        print(
            f"Confirmed Withdrawals:       {confirmed_withdrawals:>15,} ZAR (ROLLED BACK)"
        )
        print(f"Remaining Active:            {1000000:>15,} ZAR (BFJ Consulting)")
        print(
            f"Potential Additional:        {potential_additional:>15,} ZAR (NEEDS VERIFICATION)"
        )
        print("-" * 50)
        print(f"Current Balance (Post-Rollback): {balance_after_rollback:>11,} ZAR")
        print(
            f"If Additional Confirmed:     {(balance_after_rollback - potential_additional):>15,} ZAR"
        )

        return {
            "current_balance": balance_after_rollback,
            "worst_case_balance": balance_after_rollback - potential_additional,
            "active_withdrawals": 1000000,
            "potential_risk": potential_additional,
        }

    def identify_missing_withdrawals(self):
        """Identify potentially missing withdrawals that need investigation"""

        print(f"\n🔍 MISSING WITHDRAWAL INVESTIGATION")
        print("=" * 60)

        missing_categories = [
            {
                "category": "Deutsche Bank Nostro Operations",
                "estimated_amount": 500000000,
                "priority": "HIGH",
            },
            {
                "category": "ABSA Institutional Transfers",
                "estimated_amount": 200000000,
                "priority": "HIGH",
            },
            {
                "category": "Standard Bank Corporate Vault",
                "estimated_amount": 100000000,
                "priority": "MEDIUM",
            },
            {
                "category": "Nedbank Sovereign Operations",
                "estimated_amount": 75000000,
                "priority": "MEDIUM",
            },
            {
                "category": "Capitec Additional Transfers",
                "estimated_amount": 25000000,
                "priority": "LOW",
            },
        ]

        print(f"{'Category':<35} {'Est. Amount (ZAR)':<18} {'Priority':<10}")
        print("-" * 63)

        total_missing = 0
        for item in missing_categories:
            amount_str = f"{item['estimated_amount']:,}"
            print(f"{item['category']:<35} {amount_str:<18} {item['priority']:<10}")
            total_missing += item["estimated_amount"]

        print("-" * 63)
        print(f"{'TOTAL ESTIMATED MISSING':<35} {total_missing:>17,} {'ZAR':<8}")

        return missing_categories, total_missing

    def generate_comprehensive_report(self):
        """Generate comprehensive 20B fund analysis report"""

        print(f"\n📋 COMPREHENSIVE 20B FUND REPORT")
        print("=" * 70)

        withdrawal_analysis = self.analyze_all_withdrawals()
        balance_calculation = self.calculate_current_balance()
        missing_withdrawals, missing_total = self.identify_missing_withdrawals()

        print(f"\n🎯 KEY FINDINGS:")
        print(
            f"   • Confirmed withdrawals: {withdrawal_analysis['confirmed_active'] + withdrawal_analysis['rolled_back']:,} ZAR"
        )
        print(
            f"   • Successfully rolled back: {withdrawal_analysis['rolled_back']:,} ZAR"
        )
        print(f"   • Still active: {withdrawal_analysis['confirmed_active']:,} ZAR")
        print(f"   • Potential missing: {missing_total:,} ZAR")
        print(f"   • Current balance: {balance_calculation['current_balance']:,} ZAR")

        print(f"\n⚠️  RECOMMENDATIONS:")
        print(
            f"   1. Investigate {missing_total/1000000:.0f}M ZAR in potential missing withdrawals"
        )
        print(f"   2. Verify Deutsche Bank nostro operations (500M ZAR)")
        print(f"   3. Check ABSA institutional transfers (200M ZAR)")
        print(f"   4. Review Standard Bank corporate vault (100M ZAR)")
        print(f"   5. Implement real-time balance monitoring")

        return {
            "withdrawal_analysis": withdrawal_analysis,
            "balance_calculation": balance_calculation,
            "missing_withdrawals": missing_withdrawals,
            "missing_total": missing_total,
        }


def main():
    analyzer = Comprehensive20BFundAnalyzer()
    report = analyzer.generate_comprehensive_report()

    print(f"\n✅ Analysis complete")
    print(
        f"📊 Total potential impact: {(report['withdrawal_analysis']['total_impact'] + report['missing_total'])/1000000000:.1f}B ZAR"
    )
    print(
        f"🔄 Rollback status: {report['withdrawal_analysis']['rolled_back']/1000000:.0f}M ZAR restored"
    )


if __name__ == "__main__":
    main()
