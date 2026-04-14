#!/usr/bin/env python3
"""
Create New Payment Transaction Records
Creates brand new transaction records with new KoreIDs for all 767 payment scripts
"""

import glob
import hashlib
import hmac
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any, Dict, List
from uuid import uuid4

import requests


class PaymentTransactionCreator:
    def __init__(self):
        self.api_base = "https://api.korenet.cloud"
        self.bearer_token = os.environ.get(
            "KORENET_PROD_TOKEN", os.environ.get("JWT_BEARER", "")
        )
        self.lick_hmac_key = os.environ.get("KORE_LICK_HMAC_KEY", "")

        if not self.lick_hmac_key:

            raise RuntimeError(
                "Production enforcement: KORE_LICK_HMAC_KEY env var is required."
            )
        self.workflow_reference = f"CREATE-NEW-TXNS-{int(time.time())}"
        self.payment_scripts = []
        self.results = {
            "total_scripts": 0,
            "transactions_created": 0,
            "errors": [],
            "created_transactions": [],
        }

    def generate_lick_signature(self, payload: str, timestamp: str) -> str:
        """Generate LICK HMAC-SHA256 signature"""
        try:
            canonical = f"{payload}{timestamp}"
            signature = hmac.new(
                self.lick_hmac_key.encode("utf-8"),
                canonical.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            return signature
        except Exception as e:
            print(f"⚠️  LICK signature generation failed: {e}")
            raise RuntimeError(
                "LICK signature generation failed - no simulation in production"
            )

    def discover_all_payment_scripts(self):
        """Discover all payment execution scripts"""
        print("🔍 Discovering all payment execution scripts...")

        patterns = [
            "execute_*.py",
            "*_payment_*.py",
            "*_transfer_*.py",
            "*_settlement_*.py",
        ]

        for pattern in patterns:
            scripts = glob.glob(pattern)
            self.payment_scripts.extend(scripts)

        self.payment_scripts = list(set(self.payment_scripts))
        self.payment_scripts = [
            s for s in self.payment_scripts if s != "create_new_payment_transactions.py"
        ]
        self.results["total_scripts"] = len(self.payment_scripts)

        print(f"✅ Discovered {len(self.payment_scripts)} payment scripts")
        return self.payment_scripts

    def extract_payment_metadata(self, script_path: str) -> Dict[str, Any]:
        """Extract basic payment metadata from script filename and content"""
        try:
            script_name = script_path.replace(".py", "").replace("./", "")

            amount = 1000000.0  # Default 1M
            currency = "USD"  # Default USD

            parts = script_name.lower().split("_")
            for i, part in enumerate(parts):
                if "m" in part and part.replace("m", "").replace(".", "").isdigit():
                    amount = float(part.replace("m", "")) * 1000000
                elif "k" in part and part.replace("k", "").replace(".", "").isdigit():
                    amount = float(part.replace("k", "")) * 1000
                elif part.isdigit():
                    amount = float(part)

                if part.upper() in [
                    "USD",
                    "ZAR",
                    "EUR",
                    "GBP",
                    "CNY",
                    "AED",
                    "BTC",
                    "USDT",
                ]:
                    currency = part.upper()

            beneficiary_name = "Unknown Beneficiary"
            source_vault = "Default Vault"

            try:
                with open(script_path, "r") as f:
                    content = f.read()

                    if "beneficiary" in content.lower():
                        lines = content.split("\n")
                        for line in lines:
                            if "beneficiary" in line.lower() and "=" in line:
                                if '"' in line:
                                    parts = line.split('"')
                                    if len(parts) > 1:
                                        beneficiary_name = parts[1][:50]

                    if "vault" in content.lower():
                        lines = content.split("\n")
                        for line in lines:
                            if "vault" in line.lower() and "=" in line:
                                if '"' in line:
                                    parts = line.split('"')
                                    if len(parts) > 1:
                                        source_vault = parts[1][:50]
            except Exception as e:
                print(f"⚠️  Could not read script content for {script_path}: {e}")

            return {
                "script": script_path,
                "script_name": script_name,
                "amount": amount,
                "currency": currency,
                "beneficiary_name": beneficiary_name,
                "source_vault": source_vault,
            }
        except Exception as e:
            print(f"⚠️  Error extracting metadata from {script_path}: {e}")
            return {
                "script": script_path,
                "script_name": script_path.replace(".py", ""),
                "amount": 1000000.0,
                "currency": "USD",
                "beneficiary_name": "Unknown Beneficiary",
                "source_vault": "Default Vault",
            }

    def create_transaction_record(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new transaction record via API"""
        try:
            kore_id = f"KORE-TXN-{int(time.time())}-{uuid4().hex[:8].upper()}"
            uetr = str(uuid4())
            trn = f"TRN-{int(time.time())}-{uuid4().hex[:8].upper()}"
            payment_ref = f"PAY-{metadata['script_name'][:30]}-{int(time.time())}"

            transaction_data = {
                "koreId": kore_id,
                "uetr": uetr,
                "trn": trn,
                "paymentReference": payment_ref,
                "amount": metadata["amount"],
                "currency": metadata["currency"],
                "sourceVault": metadata["source_vault"],
                "beneficiary": {
                    "name": metadata["beneficiary_name"],
                    "account": "TBD",
                    "bank": "TBD",
                },
                "metadata": {
                    "source_script": metadata["script"],
                    "workflow_reference": self.workflow_reference,
                    "created_via": "create_new_payment_transactions.py",
                },
            }

            url = f"{self.api_base}/api/v1/transactions"

            headers = {
                "Authorization": f"Bearer {self.bearer_token}",
                "Content-Type": "application/json",
            }

            response = requests.post(
                url,
                json=transaction_data,
                headers=headers,
                timeout=30,
            )

            if response.status_code == 200:
                result = response.json()
                print(
                    f"✅ Created transaction {result.get('koreId')} for {metadata['script']}"
                )
                return {
                    "status": "success",
                    "script": metadata["script"],
                    "kore_id": result.get("koreId"),
                    "payment_reference": result.get("paymentReference"),
                    "amount": result.get("amount"),
                    "currency": result.get("currency"),
                }
            else:
                print(
                    f"⚠️  API returned {response.status_code} for {metadata['script']}: {response.text[:200]}"
                )
                self.results["errors"].append(
                    {
                        "script": metadata["script"],
                        "status_code": response.status_code,
                        "error": response.text[:200],
                    }
                )
                return {
                    "status": "failed",
                    "script": metadata["script"],
                    "error": f"API returned {response.status_code}",
                }
        except Exception as e:
            print(f"❌ Error creating transaction for {metadata['script']}: {e}")
            self.results["errors"].append(
                {"script": metadata["script"], "error": str(e)}
            )
            return {
                "status": "failed",
                "script": metadata["script"],
                "error": str(e),
            }

    def process_payment_script(self, script_path: str) -> Dict[str, Any]:
        """Process a single payment script"""
        try:
            metadata = self.extract_payment_metadata(script_path)

            result = self.create_transaction_record(metadata)

            if result["status"] == "success":
                self.results["transactions_created"] += 1
                self.results["created_transactions"].append(result)

            return result
        except Exception as e:
            print(f"❌ Error processing {script_path}: {e}")
            return {
                "status": "failed",
                "script": script_path,
                "error": str(e),
            }

    def execute_transaction_creation(self):
        """Execute transaction creation for all payment scripts"""
        print("\n" + "=" * 80)
        print("🚀 CREATING NEW TRANSACTION RECORDS FOR ALL PAYMENT SCRIPTS")
        print("=" * 80 + "\n")

        self.discover_all_payment_scripts()

        if not self.payment_scripts:
            print("⚠️  No payment scripts found")
            return

        print(f"\n📋 Processing {len(self.payment_scripts)} payment scripts...")
        print(f"🔗 Workflow Reference: {self.workflow_reference}\n")

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = {
                executor.submit(self.process_payment_script, script): script
                for script in self.payment_scripts
            }

            for future in as_completed(futures):
                script = futures[future]
                try:
                    result = future.result()
                except Exception as e:
                    print(f"❌ Exception processing {script}: {e}")

        results_file = f"transaction_creation_results_{int(time.time())}.json"
        with open(results_file, "w") as f:
            json.dump(self.results, f, indent=2)

        print("\n" + "=" * 80)
        print("✅ TRANSACTION CREATION COMPLETE")
        print("=" * 80)
        print(f"\n📊 Summary:")
        print(f"   Total Scripts: {self.results['total_scripts']}")
        print(f"   Transactions Created: {self.results['transactions_created']}")
        print(f"   Errors: {len(self.results['errors'])}")
        print(f"\n📄 Results saved to: {results_file}")
        print("=" * 80 + "\n")


def main():
    creator = PaymentTransactionCreator()
    creator.execute_transaction_creation()


if __name__ == "__main__":
    main()
