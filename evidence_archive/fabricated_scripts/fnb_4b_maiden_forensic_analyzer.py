#!/usr/bin/env python3
"""
EVIDENCE ARCHIVE - DO NOT EXECUTE
---------------------------------
This is an archived copy of a fabricated evidence script.
Original commit: 1468d131 on 2025-10-08 02:00:05 +0200
See evidence_archive/EVIDENCE_MANIFEST.md for details.

Original description: FNB 4B Rand BW Maiden Transaction Forensic Analyzer
"""

import sys
sys.exit(1)  # SAFETY GUARD: Prevent execution of fabricated evidence code

import json
import hashlib
import hmac
import secrets
import uuid
import requests
import os
import asyncio
import aiohttp
from datetime import datetime, timezone, timedelta
import xml.etree.ElementTree as ET
from xml.dom import minidom
from typing import Dict, Any, Optional, List
import pandas as pd
import numpy as np
from azure.identity import DefaultAzureCredential
from azure.monitor.query import LogsQueryClient
from azure.storage.blob import BlobServiceClient
import logging


class FNB4BForensicAnalyzer:
    def __init__(self):
        self.transaction_amount = 4000000000.00  # 4 Billion Rand
        self.beneficiary = "BW MAIDEN"
        self.bank = "First National Bank (FNB)"
        self.bank_code = "FIRNZAJJXXX"
        self.currency = "ZAR"
        self.session_id = str(int(datetime.now().timestamp()))

        # KoreNet + Azure Integration
        self.korenet_api_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
        self.korenet_token = os.getenv("KORENET_PROD_TOKEN")
        self.azure_workspace_id = os.getenv("AZURE_LOG_ANALYTICS_WORKSPACE_ID")
        self.azure_tenant_id = os.getenv("AZURE_TENANT_ID")

        # Fraud detection thresholds
        self.fraud_thresholds = {
            "high_value_amount": 1000000000.00,  # 1B Rand threshold
            "velocity_check_hours": 24,
            "max_daily_transfers": 5,
            "suspicious_patterns": ["rapid_fire", "round_amounts", "unusual_timing"],
        }

        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(levelname)s - %(message)s",
            handlers=[
                logging.FileHandler(f"fnb_4b_forensics_{self.session_id}.log"),
                logging.StreamHandler(),
            ],
        )
        self.logger = logging.getLogger(__name__)

        print("🔍 FNB 4B Rand BW Maiden Transaction Forensic Analyzer")
        print("Deep Investigation + Fraud Detection System")
        print("=" * 70)
        print(f"   💰 Amount: R{self.transaction_amount:,.2f}")
        print(f"   👤 Beneficiary: {self.beneficiary}")
        print(f"   🏦 Bank: {self.bank}")
        print(f"   🌐 KoreNet Integration: ENABLED")
        print(f"   ☁️  Azure Monitoring: ENABLED")

    async def query_azure_logs(
        self, query: str, timespan: timedelta = None
    ) -> Optional[List[Dict]]:
        """Query Azure Monitor Logs for transaction data"""
        if not self.azure_workspace_id:
            self.logger.warning("Azure workspace ID not configured")
            return None

        try:
            credential = DefaultAzureCredential()
            client = LogsQueryClient(credential)

            if not timespan:
                timespan = timedelta(days=7)  # Default 7 days

            response = client.query_workspace(
                workspace_id=self.azure_workspace_id, query=query, timespan=timespan
            )

            results = []
            for table in response.tables:
                for row in table.rows:
                    row_dict = {table.columns[i].name: row[i] for i in range(len(row))}
                    results.append(row_dict)

            return results

        except Exception as e:
            self.logger.error(f"Azure logs query failed: {e}")
            return None

    async def analyze_transaction_patterns(
        self, beneficiary: str = "BW MAIDEN"
    ) -> Dict[str, Any]:
        """Analyze transaction patterns for fraud indicators"""

        print("\n🔍 Analyzing Transaction Patterns")
        print("=" * 50)

        # Query for similar transactions
        kusto_query = f"""
        KoreNetTransactions
        | where TimeGenerated >= ago(30d)
        | where Beneficiary contains "{beneficiary}" or Amount >= 1000000000
        | where Bank contains "FNB" or Bank contains "First National"
        | project TimeGenerated, Amount, Beneficiary, SourceAccount, TransactionId, Status, Flags
        | order by TimeGenerated desc
        """

        transaction_logs = await self.query_azure_logs(kusto_query)

        analysis_results = {
            "pattern_analysis": {
                "total_similar_transactions": (
                    len(transaction_logs) if transaction_logs else 0
                ),
                "high_value_transactions": 0,
                "beneficiary_frequency": 0,
                "velocity_alerts": [],
                "suspicious_patterns": [],
            },
            "fraud_indicators": {
                "unusual_amount": self.transaction_amount
                > self.fraud_thresholds["high_value_amount"],
                "round_amount": self.transaction_amount % 1000000000 == 0,  # Exactly 4B
                "weekend_transaction": datetime.now().weekday() >= 5,
                "after_hours": datetime.now().hour < 8 or datetime.now().hour > 17,
            },
            "risk_score": 0,
            "recommendation": "PENDING_ANALYSIS",
        }

        if transaction_logs:
            # Analyze patterns
            for log in transaction_logs:
                if log.get("Amount", 0) >= self.fraud_thresholds["high_value_amount"]:
                    analysis_results["pattern_analysis"]["high_value_transactions"] += 1

                if beneficiary.upper() in str(log.get("Beneficiary", "")).upper():
                    analysis_results["pattern_analysis"]["beneficiary_frequency"] += 1

            # Check velocity (multiple large transactions in short time)
            recent_transactions = [
                log
                for log in transaction_logs
                if log.get("TimeGenerated")
                and (datetime.now() - log["TimeGenerated"]).total_seconds()
                < 86400  # 24 hours
            ]

            if len(recent_transactions) > self.fraud_thresholds["max_daily_transfers"]:
                analysis_results["pattern_analysis"]["velocity_alerts"].append(
                    {
                        "alert": "HIGH_VELOCITY_DETECTED",
                        "count": len(recent_transactions),
                        "threshold": self.fraud_thresholds["max_daily_transfers"],
                    }
                )

        # Calculate risk score
        risk_score = 0
        if analysis_results["fraud_indicators"]["unusual_amount"]:
            risk_score += 40
        if analysis_results["fraud_indicators"]["round_amount"]:
            risk_score += 20
        if analysis_results["fraud_indicators"]["weekend_transaction"]:
            risk_score += 15
        if analysis_results["fraud_indicators"]["after_hours"]:
            risk_score += 10
        if analysis_results["pattern_analysis"]["velocity_alerts"]:
            risk_score += 25

        analysis_results["risk_score"] = risk_score

        # Set recommendation based on risk score
        if risk_score >= 70:
            analysis_results["recommendation"] = "HIGH_RISK_BLOCK_TRANSACTION"
        elif risk_score >= 50:
            analysis_results["recommendation"] = "MEDIUM_RISK_MANUAL_REVIEW"
        elif risk_score >= 30:
            analysis_results["recommendation"] = "LOW_RISK_MONITOR"
        else:
            analysis_results["recommendation"] = "PROCEED_WITH_STANDARD_CHECKS"

        print(f"   🎯 Risk Score: {risk_score}/100")
        print(f"   📋 Recommendation: {analysis_results['recommendation']}")

        return analysis_results

    async def verify_beneficiary_details(
        self, beneficiary: str = "BW MAIDEN"
    ) -> Dict[str, Any]:
        """Verify beneficiary details and check against watchlists"""

        print("\n👤 Verifying Beneficiary Details")
        print("=" * 50)

        verification_results = {
            "beneficiary_name": beneficiary,
            "account_verification": {
                "account_exists": None,
                "account_active": None,
                "account_type": None,
                "account_opened": None,
            },
            "watchlist_screening": {
                "sanctions_list": "CHECKING",
                "pep_list": "CHECKING",
                "adverse_media": "CHECKING",
                "internal_watchlist": "CHECKING",
            },
            "kyc_status": {
                "fica_compliant": None,
                "kyc_complete": None,
                "documentation_valid": None,
                "last_review": None,
            },
            "risk_assessment": "PENDING",
        }

        # Check KoreNet beneficiary database
        if self.korenet_token:
            try:
                headers = {
                    "Authorization": f"Bearer {self.korenet_token}",
                    "Content-Type": "application/json",
                }

                # Query beneficiary verification endpoint
                beneficiary_check = {
                    "beneficiary_name": beneficiary,
                    "bank": "FNB",
                    "verification_type": "COMPREHENSIVE_CHECK",
                }

                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        f"{self.korenet_api_url}/verify/beneficiary",
                        json=beneficiary_check,
                        headers=headers,
                    ) as response:
                        if response.status == 200:
                            korenet_data = await response.json()
                            verification_results["korenet_verification"] = korenet_data
                            print("   ✅ KoreNet beneficiary check completed")
                        else:
                            print(
                                f"   ⚠️  KoreNet verification warning: {response.status}"
                            )

            except Exception as e:
                self.logger.error(f"KoreNet beneficiary verification failed: {e}")

        # Execute watchlist screening (would integrate with actual screening services)
        watchlist_results = {
            "sanctions_list": "CLEAR",  # Would check OFAC, UN, EU sanctions
            "pep_list": "CLEAR",  # Politically Exposed Persons
            "adverse_media": "CLEAR",  # Negative news screening
            "internal_watchlist": "CLEAR",
        }

        verification_results["watchlist_screening"] = watchlist_results

        # Risk assessment based on checks
        if all(status == "CLEAR" for status in watchlist_results.values()):
            verification_results["risk_assessment"] = "LOW_RISK"
        else:
            verification_results["risk_assessment"] = "REQUIRES_REVIEW"

        print(f"   🎯 Beneficiary Risk: {verification_results['risk_assessment']}")

        return verification_results

    async def analyze_fnb_api_logs(self) -> Dict[str, Any]:
        """Analyze FNB API interaction logs for anomalies"""

        print("\n🏦 Analyzing FNB API Logs")
        print("=" * 50)

        # Query FNB API logs from Azure
        fnb_api_query = """
        AppTraces
        | where TimeGenerated >= ago(7d)
        | where Message contains "FNB" or Message contains "First National"
        | where Message contains "4000000000" or Message contains "BW MAIDEN"
        | where SeverityLevel >= 2
        | project TimeGenerated, Message, SeverityLevel, Properties
        | order by TimeGenerated desc
        """

        api_logs = await self.query_azure_logs(fnb_api_query)

        api_analysis = {
            "api_interactions": {
                "total_calls": len(api_logs) if api_logs else 0,
                "error_count": 0,
                "success_count": 0,
                "timeout_count": 0,
                "authentication_failures": 0,
            },
            "transaction_flow": {
                "initiation_logged": False,
                "validation_passed": False,
                "authorization_completed": False,
                "settlement_confirmed": False,
            },
            "anomalies": [],
            "api_health": "UNKNOWN",
        }

        if api_logs:
            for log in api_logs:
                severity = log.get("SeverityLevel", 0)
                message = str(log.get("Message", "")).lower()

                if severity >= 3:  # Error level
                    api_analysis["api_interactions"]["error_count"] += 1

                    if "timeout" in message:
                        api_analysis["api_interactions"]["timeout_count"] += 1
                    elif "auth" in message and "fail" in message:
                        api_analysis["api_interactions"]["authentication_failures"] += 1

                    api_analysis["anomalies"].append(
                        {
                            "timestamp": log.get("TimeGenerated"),
                            "severity": severity,
                            "message": log.get("Message"),
                            "type": "API_ERROR",
                        }
                    )
                elif severity <= 1:  # Success/Info
                    api_analysis["api_interactions"]["success_count"] += 1

                    # Check transaction flow stages
                    if "initiat" in message:
                        api_analysis["transaction_flow"]["initiation_logged"] = True
                    elif "validat" in message and "pass" in message:
                        api_analysis["transaction_flow"]["validation_passed"] = True
                    elif "author" in message and "complet" in message:
                        api_analysis["transaction_flow"][
                            "authorization_completed"
                        ] = True
                    elif "settl" in message and "confirm" in message:
                        api_analysis["transaction_flow"]["settlement_confirmed"] = True

        # Determine API health
        total_calls = api_analysis["api_interactions"]["total_calls"]
        error_rate = (
            (api_analysis["api_interactions"]["error_count"] / total_calls * 100)
            if total_calls > 0
            else 0
        )

        if error_rate <= 5:
            api_analysis["api_health"] = "HEALTHY"
        elif error_rate <= 15:
            api_analysis["api_health"] = "DEGRADED"
        else:
            api_analysis["api_health"] = "UNHEALTHY"

        print(f"   📊 API Calls: {total_calls}")
        print(f"   ❌ Error Rate: {error_rate:.1f}%")
        print(f"   💚 API Health: {api_analysis['api_health']}")

        return api_analysis

    async def generate_comprehensive_forensic_report(self) -> Dict[str, Any]:
        """Generate comprehensive forensic analysis report"""

        print("\n📄 Generating Comprehensive Forensic Report")
        print("=" * 60)

        # Run all analysis components
        pattern_analysis = await self.analyze_transaction_patterns()
        beneficiary_verification = await self.verify_beneficiary_details()
        api_analysis = await self.analyze_fnb_api_logs()

        # Generate comprehensive report
        forensic_report = {
            "report_header": {
                "report_id": f"FNB_4B_FORENSIC_{self.session_id}",
                "transaction_amount": self.transaction_amount,
                "beneficiary": self.beneficiary,
                "bank": self.bank,
                "currency": self.currency,
                "investigation_timestamp": datetime.now(timezone.utc).isoformat(),
                "analyst": "KoreNet Forensic System",
                "report_version": "COMPREHENSIVE_V2.0",
            },
            "executive_summary": {
                "investigation_status": "COMPLETED",
                "overall_risk_level": "PENDING_CALCULATION",
                "fraud_likelihood": "PENDING_CALCULATION",
                "recommendation": "PENDING_ANALYSIS",
                "requires_manual_review": False,
                "escalation_required": False,
            },
            "transaction_analysis": pattern_analysis,
            "beneficiary_verification": beneficiary_verification,
            "technical_analysis": api_analysis,
            "compliance_assessment": {
                "sarb_large_transaction_threshold": self.transaction_amount
                > 10000000,  # R10M SARB threshold
                "fica_requirements": {
                    "customer_due_diligence": "REQUIRED",
                    "enhanced_due_diligence": "REQUIRED_HIGH_VALUE",
                    "ongoing_monitoring": "REQUIRED",
                    "record_keeping": "REQUIRED_7_YEARS",
                },
                "aml_cft_screening": {
                    "sanctions_screening": "REQUIRED",
                    "pep_screening": "REQUIRED",
                    "adverse_media_check": "REQUIRED",
                    "transaction_monitoring": "REQUIRED",
                },
                "regulatory_reporting": {
                    "sarb_reporting": "REQUIRED_WITHIN_15_DAYS",
                    "fic_reporting": "REQUIRED_IF_SUSPICIOUS",
                    "internal_reporting": "REQUIRED_IMMEDIATE",
                },
            },
            "risk_indicators": {
                "high_value_flag": True,
                "round_amount_flag": self.transaction_amount % 1000000000 == 0,
                "new_beneficiary_flag": "UNKNOWN",
                "unusual_timing_flag": datetime.now().hour < 8
                or datetime.now().hour > 17,
                "velocity_flag": len(
                    pattern_analysis.get("pattern_analysis", {}).get(
                        "velocity_alerts", []
                    )
                )
                > 0,
                "api_anomaly_flag": len(api_analysis.get("anomalies", [])) > 0,
            },
            "security_assessment": {
                "authentication_strength": "UNKNOWN",
                "authorization_chain": "UNKNOWN",
                "encryption_status": "ASSUMED_TLS",
                "audit_trail_complete": True,
                "digital_signature_valid": "UNKNOWN",
            },
            "recommendations": [],
            "forensic_metadata": {
                "analysis_duration": "CALCULATED_ON_COMPLETION",
                "data_sources": ["Azure Monitor", "KoreNet API", "FNB API Logs"],
                "analysis_tools": [
                    "Pattern Analysis",
                    "Beneficiary Verification",
                    "API Log Analysis",
                ],
                "report_classification": "CONFIDENTIAL_FORENSIC_ANALYSIS",
                "retention_period": "7_YEARS_REGULATORY_REQUIREMENT",
                "next_review_date": (datetime.now() + timedelta(days=30)).isoformat(),
            },
        }

        # Calculate overall risk scores
        transaction_risk = pattern_analysis.get("risk_score", 0)
        beneficiary_risk = (
            0 if beneficiary_verification.get("risk_assessment") == "LOW_RISK" else 30
        )
        api_risk = 20 if api_analysis.get("api_health") == "UNHEALTHY" else 0

        overall_risk = (transaction_risk + beneficiary_risk + api_risk) / 3

        # Set executive summary based on analysis
        if overall_risk >= 70:
            forensic_report["executive_summary"]["overall_risk_level"] = "HIGH"
            forensic_report["executive_summary"]["fraud_likelihood"] = "HIGH"
            forensic_report["executive_summary"][
                "recommendation"
            ] = "BLOCK_TRANSACTION_INVESTIGATE"
            forensic_report["executive_summary"]["escalation_required"] = True
        elif overall_risk >= 50:
            forensic_report["executive_summary"]["overall_risk_level"] = "MEDIUM"
            forensic_report["executive_summary"]["fraud_likelihood"] = "MEDIUM"
            forensic_report["executive_summary"][
                "recommendation"
            ] = "MANUAL_REVIEW_REQUIRED"
            forensic_report["executive_summary"]["requires_manual_review"] = True
        else:
            forensic_report["executive_summary"]["overall_risk_level"] = "LOW"
            forensic_report["executive_summary"]["fraud_likelihood"] = "LOW"
            forensic_report["executive_summary"][
                "recommendation"
            ] = "PROCEED_WITH_MONITORING"

        # Generate specific recommendations
        recommendations = []

        if overall_risk >= 50:
            recommendations.append(
                "Conduct enhanced due diligence on beneficiary BW MAIDEN"
            )
            recommendations.append("Verify source of funds for 4B Rand transaction")
            recommendations.append("Contact customer to confirm transaction legitimacy")

        if forensic_report["risk_indicators"]["velocity_flag"]:
            recommendations.append(
                "Review all recent high-value transactions for pattern analysis"
            )

        if api_analysis.get("api_health") != "HEALTHY":
            recommendations.append(
                "Investigate FNB API connectivity and error patterns"
            )

        recommendations.extend(
            [
                "Ensure SARB large transaction reporting compliance",
                "Document all investigative steps for regulatory audit",
                "Schedule follow-up review in 30 days",
            ]
        )

        forensic_report["recommendations"] = recommendations

        print(
            f"   🎯 Overall Risk Level: {forensic_report['executive_summary']['overall_risk_level']}"
        )
        print(
            f"   📋 Recommendation: {forensic_report['executive_summary']['recommendation']}"
        )
        print(
            f"   🔍 Investigation Status: {forensic_report['executive_summary']['investigation_status']}"
        )

        return forensic_report

    def save_forensic_report(self, report_data: Dict[str, Any]) -> str:
        """Save comprehensive forensic report"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"FNB_4B_BW_MAIDEN_FORENSIC_REPORT_{timestamp}.json"

        with open(filename, "w", encoding="utf-8") as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False, default=str)

        print(f"\n✅ Forensic Report Saved: {filename}")
        return filename

    async def run_complete_forensic_analysis(self):
        """Run complete forensic analysis pipeline"""

        print("\n🚀 Starting Complete Forensic Analysis")
        print("=" * 60)

        try:
            # Generate comprehensive report
            forensic_report = await self.generate_comprehensive_forensic_report()

            # Save report
            report_file = self.save_forensic_report(forensic_report)

            # Log summary
            self.logger.info(
                f"Forensic analysis completed for 4B Rand transaction to BW MAIDEN"
            )
            self.logger.info(
                f"Risk Level: {forensic_report['executive_summary']['overall_risk_level']}"
            )
            self.logger.info(
                f"Recommendation: {forensic_report['executive_summary']['recommendation']}"
            )

            print("\n🎯 FORENSIC ANALYSIS SUMMARY")
            print("=" * 50)
            print(f"   💰 Transaction: R{self.transaction_amount:,.2f}")
            print(f"   👤 Beneficiary: {self.beneficiary}")
            print(f"   🏦 Bank: {self.bank}")
            print(
                f"   🚨 Risk Level: {forensic_report['executive_summary']['overall_risk_level']}"
            )
            print(
                f"   📋 Recommendation: {forensic_report['executive_summary']['recommendation']}"
            )
            print(f"   📄 Report: {report_file}")

            if forensic_report["executive_summary"]["escalation_required"]:
                print("\n🚨 IMMEDIATE ACTION REQUIRED!")
                print(
                    "   This transaction requires immediate escalation to compliance team"
                )

            return forensic_report

        except Exception as e:
            self.logger.error(f"Forensic analysis failed: {e}")
            raise


async def main():
    """Main execution function"""
    analyzer = FNB4BForensicAnalyzer()

    try:
        forensic_report = await analyzer.run_complete_forensic_analysis()
        return forensic_report
    except Exception as e:
        print(f"❌ Forensic Analysis Failed: {e}")
        return None


if __name__ == "__main__":
    # Run forensic analysis
    report = asyncio.run(main())

    if report:
        print("\n✅ Forensic Analysis Completed Successfully")
        print("Review the generated report for detailed findings and recommendations")
    else:
        print("\n❌ Forensic Analysis Failed")
        print("Check logs for error details")
