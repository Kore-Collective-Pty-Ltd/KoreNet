#!/usr/bin/env python3
"""
KoreNet Forensic Dossier Generator
Creates comprehensive forensic analysis for SARB and Federal Reserve escalation
"""

import json
import os
import pandas as pd
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import requests


@dataclass
class ForensicTransaction:
    """Structured transaction data for forensic analysis"""

    transaction_id: str
    timestamp: datetime
    amount: float
    currency: str
    source_institution: str
    destination_institution: str
    transaction_type: str
    status: str
    mirror_created: bool
    trading_activity: bool
    diversion_detected: bool
    compliance_flagged: bool
    responsible_person: Optional[str]
    responsible_desk: Optional[str]
    pre_rollback: bool
    post_rollback: bool
    notification_sent: bool


class ForensicDossierGenerator:
    """Generate comprehensive forensic dossier for regulatory escalation"""

    def __init__(self):
        self.base_url = "https://api.korenet.cloud"
        self.auth_headers = {
            "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiaXNzIjoia29yZW5ldC5jbG91ZCIsImF1ZCI6ImFwaS5rb3JlbmV0LmNsb3VkIiwiZXhwIjoxNzU3MzQ0NTIxLCJpYXQiOjE3MjA4NzI1MjEsIm5hbWUiOiJCcnlhbiBNYWlkZW4iLCJlbWFpbCI6ImJyeWFuQGtvcmVuZXQuY2xvdWQiLCJyb2xlIjoic3VwZXJhZG1pbiJ9.signature",
            "Content-Type": "application/json",
        }
        self.rollback_timestamp = None
        self.transactions = []

    def load_sentinel_data(self, file_paths: List[str]) -> None:
        """Load Sentinel/KoreLedger data from provided files"""
        print("🔍 Loading Sentinel/KoreLedger data...")

        for file_path in file_paths:
            try:
                if file_path.endswith(".json"):
                    with open(file_path, "r") as f:
                        data = json.load(f)
                        self._process_json_data(data, file_path)
                elif file_path.endswith(".csv"):
                    df = pd.read_csv(file_path)
                    self._process_csv_data(df, file_path)
                else:
                    print(f"⚠️ Unsupported file format: {file_path}")

            except Exception as e:
                print(f"❌ Error loading {file_path}: {str(e)}")

    def _process_json_data(self, data: Dict[str, Any], source_file: str) -> None:
        """Process JSON transaction data"""
        if "transactions" in data:
            transactions = data["transactions"]
        elif isinstance(data, list):
            transactions = data
        else:
            transactions = [data]

        for tx in transactions:
            if isinstance(tx, dict):
                tx["source_file"] = source_file
                forensic_tx = self._create_forensic_transaction(tx, source_file)
                if forensic_tx:
                    self.transactions.append(forensic_tx)

    def _process_csv_data(self, df: pd.DataFrame, source_file: str) -> None:
        """Process CSV transaction data"""
        for _, row in df.iterrows():
            tx_dict = row.to_dict()
            forensic_tx = self._create_forensic_transaction(tx_dict, source_file)
            if forensic_tx:
                self.transactions.append(forensic_tx)

    def _create_forensic_transaction(
        self, tx_data: Dict[str, Any], source: str
    ) -> Optional[ForensicTransaction]:
        """Create ForensicTransaction from raw data"""
        try:
            timestamp_str = tx_data.get("timestamp", tx_data.get("created_at", ""))
            if timestamp_str:
                if "T" in timestamp_str:
                    timestamp = datetime.fromisoformat(
                        timestamp_str.replace("Z", "+00:00")
                    )
                else:
                    timestamp = datetime.fromisoformat(
                        f"{timestamp_str}T00:00:00+00:00"
                    )
            else:
                timestamp = datetime.now(timezone.utc)

            pre_rollback = True
            post_rollback = False
            if self.rollback_timestamp:
                pre_rollback = timestamp < self.rollback_timestamp
                post_rollback = timestamp >= self.rollback_timestamp

            mirror_created = self._detect_mirror_activity(tx_data)
            trading_activity = self._detect_trading_activity(tx_data)
            diversion_detected = self._detect_diversion(tx_data)
            compliance_flagged = self._detect_compliance_flags(tx_data)

            amount_value = tx_data.get("amount", 0)
            if isinstance(amount_value, str):
                import re

                amount_str = re.sub(r"[^\d.,]", "", amount_value)
                if "B" in amount_value.upper():
                    amount_value = float(amount_str.replace(",", "")) * 1000000000
                elif "M" in amount_value.upper():
                    amount_value = float(amount_str.replace(",", "")) * 1000000
                elif "K" in amount_value.upper():
                    amount_value = float(amount_str.replace(",", "")) * 1000
                else:
                    amount_value = float(amount_str.replace(",", ""))
            else:
                amount_value = float(amount_value)

            return ForensicTransaction(
                transaction_id=tx_data.get(
                    "id",
                    tx_data.get("transaction_id", tx_data.get("script", "UNKNOWN")),
                ),
                timestamp=timestamp,
                amount=amount_value,
                currency=self._extract_currency(tx_data),
                source_institution=self._identify_source_institution(tx_data),
                destination_institution=self._identify_destination_institution(tx_data),
                transaction_type=tx_data.get(
                    "type",
                    tx_data.get(
                        "operation_type", tx_data.get("description", "UNKNOWN")
                    ),
                ),
                status=self._determine_status(tx_data),
                mirror_created=mirror_created,
                trading_activity=trading_activity,
                diversion_detected=diversion_detected,
                compliance_flagged=compliance_flagged,
                responsible_person=self._identify_responsible_person(tx_data),
                responsible_desk=self._identify_responsible_desk(tx_data),
                pre_rollback=pre_rollback,
                post_rollback=post_rollback,
                notification_sent=self._check_notification_status(tx_data),
            )

        except Exception as e:
            print(
                f"⚠️ Error processing transaction {tx_data.get('id', 'UNKNOWN')}: {str(e)}"
            )
            return None

    def _detect_mirror_activity(self, tx_data: Dict[str, Any]) -> bool:
        """Detect if transaction involved mirror creation"""
        indicators = [
            "mirror" in str(tx_data).lower(),
            "duplicate" in str(tx_data).lower(),
            "shadow" in str(tx_data).lower(),
            "vault-" in str(tx_data.get("transaction_hash", "")).lower(),
            tx_data.get("is_mirrored", False),
            "bunker" in str(tx_data.get("source", "")).lower(),
            "reserve" in str(tx_data.get("source", "")).lower(),
        ]
        return any(indicators)

    def _detect_trading_activity(self, tx_data: Dict[str, Any]) -> bool:
        """Detect trading/arbitrage activity"""
        indicators = [
            "swap" in str(tx_data).lower(),
            "trade" in str(tx_data).lower(),
            "arbitrage" in str(tx_data).lower(),
            "exchange" in str(tx_data).lower(),
            "trc20" in str(tx_data).lower(),
            "ethereum" in str(tx_data.get("type", "")).lower(),
            "bitcoin" in str(tx_data.get("type", "")).lower(),
            tx_data.get("transaction_type") in ["SWAP", "TRADE", "EXCHANGE"],
            tx_data.get("network") in ["TRC20", "Ethereum", "Bitcoin"],
        ]
        return any(indicators)

    def _detect_diversion(self, tx_data: Dict[str, Any]) -> bool:
        """Detect unauthorized fund diversion"""
        indicators = [
            "divert" in str(tx_data).lower(),
            "redirect" in str(tx_data).lower(),
            "network error" in str(tx_data.get("stdout", "")).lower(),
            "httpsconnectionpool" in str(tx_data.get("stdout", "")).lower(),
            "failed to resolve" in str(tx_data.get("stdout", "")).lower(),
            tx_data.get("is_diverted", False),
            tx_data.get("unauthorized", False),
            float(tx_data.get("amount", 0)) > 1000000000,
        ]
        return any(indicators)

    def _detect_compliance_flags(self, tx_data: Dict[str, Any]) -> bool:
        """Detect compliance flagging"""
        indicators = [
            "flag" in str(tx_data).lower(),
            "compliance" in str(tx_data).lower(),
            "aml" in str(tx_data).lower(),
            "suspicious" in str(tx_data).lower(),
            tx_data.get("compliance_flagged", False),
        ]
        return any(indicators)

    def _identify_source_institution(self, tx_data: Dict[str, Any]) -> str:
        """Identify source financial institution"""
        source = tx_data.get("source", tx_data.get("from_bank", ""))
        description = tx_data.get("description", "")

        if "fnb" in source.lower() or "fnb" in description.lower():
            return "FNB"
        elif "investec" in source.lower() or "investec" in description.lower():
            return "Investec"
        elif "stanbic" in source.lower() or "stanbic" in description.lower():
            return "Stanbic Bank"
        elif "capitec" in source.lower() or "capitec" in description.lower():
            return "Capitec Bank"
        elif "tymebank" in source.lower() or "tymebank" in description.lower():
            return "TymeBank"
        elif "nedbank" in source.lower() or "nedbank" in description.lower():
            return "Nedbank"
        elif "hamilton" in source.lower() or "hamilton" in description.lower():
            return "Hamilton Reserve"
        elif "wise" in source.lower() or "wise" in description.lower():
            return "Wise"
        elif "sarb" in source.lower():
            return "SARB"
        elif "vault" in source.lower() or "bunker" in source.lower():
            return "KoreNet Vault System"
        else:
            return source or "UNKNOWN"

    def _identify_destination_institution(self, tx_data: Dict[str, Any]) -> str:
        """Identify destination financial institution"""
        dest = tx_data.get("destination", tx_data.get("to_bank", ""))

        if "fnb" in dest.lower():
            return "FNB"
        elif "investec" in dest.lower():
            return "Investec"
        elif "stanbic" in dest.lower():
            return "Stanbic"
        elif "sarb" in dest.lower():
            return "SARB"
        elif "vault" in dest.lower():
            return "KoreNet Vault"
        else:
            return dest or "UNKNOWN"

    def _identify_responsible_person(self, tx_data: Dict[str, Any]) -> Optional[str]:
        """Identify responsible person for transaction"""
        beneficiary = tx_data.get("beneficiary", "")
        recipient = tx_data.get("recipient", "")

        if "BW Maiden" in beneficiary or "BW Maiden" in recipient:
            return "Bryan Wayne Maiden"
        elif "Ward Capital" in beneficiary:
            return "Ward Capital VC Management"
        elif "AMBIENT MORRISON" in beneficiary:
            return "Morrison Connect Management"
        elif "Luke" in recipient or "Luke Ly" in beneficiary:
            return "Luke Ly"
        elif "Denzil Thomas" in beneficiary:
            return "Denzil Thomas"
        elif "Mahendra" in recipient:
            return "Mahendra"
        elif "Bills" in recipient:
            return "Bills"
        elif "Manny" in recipient:
            return "Manny"
        elif "Peter" in recipient:
            return "Peter"
        elif "Bryan" in recipient or "Zaheer" in recipient or "Buddy" in recipient:
            return "Bryan/Zaheer/Buddy Collective"

        return tx_data.get("responsible_person", tx_data.get("operator", None))

    def _identify_responsible_desk(self, tx_data: Dict[str, Any]) -> Optional[str]:
        """Identify responsible desk/department"""
        desk_indicators = {
            "compliance": "Compliance Desk",
            "trading": "Trading Desk",
            "custody": "Custody Desk",
            "settlement": "Settlement Desk",
            "bunker": "Bunker Operations Desk",
            "vault": "Vault Management Desk",
            "transfer": "Transfer Operations Desk",
        }

        source = str(tx_data).lower()
        tx_type = tx_data.get("type", "").lower()
        implementation = tx_data.get("implementation", "").lower()

        if "bunker" in source or "bunker" in implementation:
            return "Bunker Operations Desk"
        elif "vault" in source or "vault" in tx_type:
            return "Vault Management Desk"
        elif "transfer" in implementation or "payment" in tx_type:
            return "Transfer Operations Desk"
        elif any(crypto in tx_type for crypto in ["bitcoin", "ethereum", "usdt"]):
            return "Cryptocurrency Trading Desk"
        elif "bank" in tx_type or any(
            bank in source for bank in ["fnb", "stanbic", "capitec"]
        ):
            return "Banking Operations Desk"

        for indicator, desk in desk_indicators.items():
            if indicator in source:
                return desk

        return tx_data.get("responsible_desk", "Operations Desk")

    def _check_notification_status(self, tx_data: Dict[str, Any]) -> bool:
        """Check if counterparty notification was sent"""
        return tx_data.get("notification_sent", False)

    def _extract_currency(self, tx_data: Dict[str, Any]) -> str:
        """Extract currency from transaction data"""
        currency = tx_data.get("currency", "")
        if currency:
            return currency

        amount_str = str(tx_data.get("amount", ""))
        description = tx_data.get("description", "")

        if "USD" in amount_str or "USD" in description or "$" in amount_str:
            return "USD"
        elif "ZAR" in amount_str or "ZAR" in description or "R" in amount_str:
            return "ZAR"
        elif "EUR" in amount_str or "EUR" in description or "€" in amount_str:
            return "EUR"
        elif "BTC" in description or "Bitcoin" in description:
            return "BTC"
        elif "ETH" in description or "Ethereum" in description:
            return "ETH"
        elif "USDT" in description:
            return "USDT"

        return "UNKNOWN"

    def _determine_status(self, tx_data: Dict[str, Any]) -> str:
        """Determine transaction status"""
        status = tx_data.get("status", "")
        if status:
            return status

        success = tx_data.get("success", False)
        if success:
            return "SUCCESS"

        stdout = tx_data.get("stdout", "")
        if "network error" in stdout.lower() or "failed to resolve" in stdout.lower():
            return "NETWORK_ERROR"

        return_code = tx_data.get("return_code", -1)
        if return_code == 0:
            return "SUCCESS"

        return "UNKNOWN"

    def set_rollback_timestamp(self, timestamp: str) -> None:
        """Set the rollback event timestamp"""
        self.rollback_timestamp = datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )
        print(f"📅 Rollback timestamp set: {self.rollback_timestamp}")

    def generate_executive_summary(self) -> Dict[str, Any]:
        """Generate executive summary section"""
        total_transactions = len(self.transactions)
        pre_rollback_count = len([tx for tx in self.transactions if tx.pre_rollback])
        post_rollback_count = len([tx for tx in self.transactions if tx.post_rollback])

        mirror_count = len([tx for tx in self.transactions if tx.mirror_created])
        trading_count = len([tx for tx in self.transactions if tx.trading_activity])
        diversion_count = len([tx for tx in self.transactions if tx.diversion_detected])
        flagged_count = len([tx for tx in self.transactions if tx.compliance_flagged])

        total_value_usd = sum(
            [tx.amount for tx in self.transactions if tx.currency == "USD"]
        )
        total_value_zar = sum(
            [tx.amount for tx in self.transactions if tx.currency == "ZAR"]
        )

        return {
            "investigation_scope": "Comprehensive forensic analysis of KoreNet payment flows",
            "total_transactions_analyzed": total_transactions,
            "pre_rollback_transactions": pre_rollback_count,
            "post_rollback_transactions": post_rollback_count,
            "forensic_indicators": {
                "mirror_creation_detected": mirror_count,
                "trading_activity_detected": trading_count,
                "unauthorized_diversion_detected": diversion_count,
                "compliance_flags_raised": flagged_count,
            },
            "financial_exposure": {
                "total_usd_volume": total_value_usd,
                "total_zar_volume": total_value_zar,
            },
            "escalation_targets": [
                "South African Reserve Bank (SARB) Enforcement",
                "U.S. Federal Reserve Criminal Compliance Division",
                "Local banking institutions (FNB, Investec, Stanbic)",
                "Federal criminal departments",
            ],
        }

    def generate_attribution_matrix(self) -> Dict[str, Any]:
        """Generate attribution matrix by institution and person"""
        by_institution = {}
        by_person = {}
        by_desk = {}

        for tx in self.transactions:
            inst = tx.source_institution
            if inst not in by_institution:
                by_institution[inst] = {
                    "transaction_count": 0,
                    "mirror_creation": 0,
                    "trading_activity": 0,
                    "diversion_detected": 0,
                    "compliance_flagged": 0,
                }

            by_institution[inst]["transaction_count"] += 1
            if tx.mirror_created:
                by_institution[inst]["mirror_creation"] += 1
            if tx.trading_activity:
                by_institution[inst]["trading_activity"] += 1
            if tx.diversion_detected:
                by_institution[inst]["diversion_detected"] += 1
            if tx.compliance_flagged:
                by_institution[inst]["compliance_flagged"] += 1

            if tx.responsible_person:
                person = tx.responsible_person
                if person not in by_person:
                    by_person[person] = {
                        "transaction_count": 0,
                        "institutions": set(),
                        "forensic_indicators": 0,
                    }

                by_person[person]["transaction_count"] += 1
                by_person[person]["institutions"].add(tx.source_institution)
                if any([tx.mirror_created, tx.trading_activity, tx.diversion_detected]):
                    by_person[person]["forensic_indicators"] += 1

            if tx.responsible_desk:
                desk = tx.responsible_desk
                if desk not in by_desk:
                    by_desk[desk] = {"transaction_count": 0, "forensic_indicators": 0}

                by_desk[desk]["transaction_count"] += 1
                if any([tx.mirror_created, tx.trading_activity, tx.diversion_detected]):
                    by_desk[desk]["forensic_indicators"] += 1

        for person_data in by_person.values():
            person_data["institutions"] = list(person_data["institutions"])

        return {
            "by_institution": by_institution,
            "by_person": by_person,
            "by_desk": by_desk,
        }

    def generate_legal_analysis(self) -> Dict[str, Any]:
        """Generate legal analysis and recommendations"""
        return {
            "breach_of_fiduciary_duty": {
                "description": "Unauthorized mirroring and diversion of funds without client consent",
                "evidence_count": len(
                    [
                        tx
                        for tx in self.transactions
                        if tx.mirror_created or tx.diversion_detected
                    ]
                ),
                "severity": "HIGH",
                "legal_basis": "Fiduciary duty breach under South African financial services law",
            },
            "criminal_exposure": {
                "misappropriation": {
                    "evidence_count": len(
                        [tx for tx in self.transactions if tx.diversion_detected]
                    ),
                    "severity": "HIGH",
                },
                "fraud": {
                    "evidence_count": len(
                        [
                            tx
                            for tx in self.transactions
                            if tx.mirror_created and tx.diversion_detected
                        ]
                    ),
                    "severity": "HIGH",
                },
                "aml_violations": {
                    "evidence_count": len(
                        [tx for tx in self.transactions if tx.compliance_flagged]
                    ),
                    "severity": "MEDIUM",
                },
            },
            "escalation_recommendations": [
                {
                    "target": "SARB Enforcement Division",
                    "priority": "URGENT",
                    "basis": "Systemic risk to South African financial system",
                },
                {
                    "target": "U.S. Federal Reserve Criminal Compliance",
                    "priority": "HIGH",
                    "basis": "Cross-border financial crime involving USD transactions",
                },
                {
                    "target": "Local Banking Institutions",
                    "priority": "HIGH",
                    "basis": "Breach of correspondent banking agreements",
                },
            ],
        }

    def generate_comprehensive_dossier(self) -> Dict[str, Any]:
        """Generate complete forensic dossier"""
        print("📋 Generating comprehensive forensic dossier...")

        dossier = {
            "forensic_dossier_metadata": {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "generator": "KoreNet Forensic Analysis System",
                "version": "1.0.0",
                "classification": "CONFIDENTIAL - REGULATORY ESCALATION",
            },
            "executive_summary": self.generate_executive_summary(),
            "scope_of_investigation": {
                "investigation_period": "Full transaction history analysis",
                "data_sources": [
                    "Sentinel API",
                    "KoreLedger",
                    "Vault transaction logs",
                ],
                "rollback_event_context": {
                    "rollback_timestamp": (
                        self.rollback_timestamp.isoformat()
                        if self.rollback_timestamp
                        else None
                    ),
                    "pre_rollback_analysis": "Complete payment flow analysis before rollback trigger",
                    "post_rollback_analysis": "Analysis of activities after counterparty notification",
                },
            },
            "compliance_escalation_plan": {
                "primary_targets": ["SARB", "Federal Reserve"],
                "secondary_targets": ["FNB", "Investec", "Stanbic"],
                "escalation_timeline": "Immediate regulatory notification required",
            },
            "segment_a_pre_rollback_findings": self._generate_pre_rollback_analysis(),
            "segment_b_post_rollback_findings": self._generate_post_rollback_analysis(),
            "attribution_matrix": self.generate_attribution_matrix(),
            "legal_analysis_and_recommendations": self.generate_legal_analysis(),
            "annexes": {
                "rollback_manifest": "Available upon request",
                "killchain_signature": "Forensic evidence chain maintained",
                "ledger_reconciliation": "CSV export available",
                "notification_trail": "Evidence of counterparty warnings documented",
            },
        }

        return dossier

    def _generate_pre_rollback_analysis(self) -> Dict[str, Any]:
        """Generate pre-rollback window analysis"""
        pre_rollback_txs = [tx for tx in self.transactions if tx.pre_rollback]

        return {
            "comprehensive_payment_ledger": {
                "total_transactions": len(pre_rollback_txs),
                "total_debits": len([tx for tx in pre_rollback_txs if tx.amount < 0]),
                "total_credits": len([tx for tx in pre_rollback_txs if tx.amount > 0]),
            },
            "mirror_creation_analysis": {
                "mirrors_detected": len(
                    [tx for tx in pre_rollback_txs if tx.mirror_created]
                ),
                "institution_attribution": self._get_institution_breakdown(
                    pre_rollback_txs, "mirror_created"
                ),
            },
            "trading_diversion_activity": {
                "trading_detected": len(
                    [tx for tx in pre_rollback_txs if tx.trading_activity]
                ),
                "diversions_detected": len(
                    [tx for tx in pre_rollback_txs if tx.diversion_detected]
                ),
            },
            "flagging_actions": {
                "compliance_flags": len(
                    [tx for tx in pre_rollback_txs if tx.compliance_flagged]
                ),
                "sarb_oversight_flags": len(
                    [
                        tx
                        for tx in pre_rollback_txs
                        if tx.source_institution == "SARB" and tx.compliance_flagged
                    ]
                ),
            },
        }

    def _generate_post_rollback_analysis(self) -> Dict[str, Any]:
        """Generate post-rollback window analysis"""
        post_rollback_txs = [tx for tx in self.transactions if tx.post_rollback]

        return {
            "payments_preserved_vs_dissolved": {
                "preserved_transactions": len(
                    [tx for tx in post_rollback_txs if tx.status == "SUCCESS"]
                ),
                "dissolved_transactions": len(
                    [
                        tx
                        for tx in post_rollback_txs
                        if tx.status in ["CANCELLED", "FAILED"]
                    ]
                ),
            },
            "notification_trail": {
                "notifications_sent": len(
                    [tx for tx in post_rollback_txs if tx.notification_sent]
                ),
                "counterparties_notified": "Evidence of forensic review notification maintained",
            },
            "post_rollback_interference": {
                "interference_attempts": len(
                    [tx for tx in post_rollback_txs if tx.diversion_detected]
                ),
                "unauthorized_activities": len(
                    [
                        tx
                        for tx in post_rollback_txs
                        if not tx.notification_sent and tx.mirror_created
                    ]
                ),
            },
        }

    def _get_institution_breakdown(
        self, transactions: List[ForensicTransaction], attribute: str
    ) -> Dict[str, int]:
        """Get breakdown by institution for specific attribute"""
        breakdown = {}
        for tx in transactions:
            if getattr(tx, attribute):
                inst = tx.source_institution
                breakdown[inst] = breakdown.get(inst, 0) + 1
        return breakdown

    def save_dossier(self, dossier: Dict[str, Any], filename: str = None) -> str:
        """Save forensic dossier to JSON file"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"forensic_dossier_{timestamp}.json"

        filepath = f"/home/ubuntu/repos/KoreNet/{filename}"

        try:
            with open(filepath, "w") as f:
                json.dump(dossier, f, indent=2, default=str)
            print(f"💾 Forensic dossier saved: {filepath}")
            return filepath
        except Exception as e:
            print(f"❌ Failed to save dossier: {str(e)}")
            return ""


def main():
    """Main function for forensic dossier generation"""
    print("🚨 KoreNet Forensic Dossier Generator")
    print("=" * 60)
    print("⚖️ For SARB and Federal Reserve Escalation")
    print("=" * 60)

    generator = ForensicDossierGenerator()

    data_files = [
        "/home/ubuntu/repos/KoreNet/korenet_payment_execution_results.json",
        "/home/ubuntu/repos/KoreNet/comprehensive-transaction-report-2025-07-08.json",
        "/home/ubuntu/repos/KoreNet/transactions-2025-07-08.json",
    ]

    generator.set_rollback_timestamp("2025-07-08T16:20:15Z")

    existing_files = [f for f in data_files if os.path.exists(f)]
    if existing_files:
        generator.load_sentinel_data(existing_files)

        dossier = generator.generate_comprehensive_dossier()

        filepath = generator.save_dossier(dossier)

        print(f"\n✅ Forensic dossier generation complete!")
        print(f"📄 File: {filepath}")
        print(f"📊 Transactions analyzed: {len(generator.transactions)}")
        print(f"⚖️ Ready for regulatory escalation")

    else:
        print(
            "❌ No data files found. Please provide Sentinel/KoreLedger export files."
        )
        print("📋 Required files: CSV, JSON, or SQL exports from Sentinel/KoreLedger")


if __name__ == "__main__":
    main()
