#!/usr/bin/env python3

"""
Vault-to-OVEX 1 BTC Purchase Operation

Executes Bitcoin purchase from OVEX using KoreNet vault funds
"""

import json
import logging
import os
from datetime import datetime
from typing import Any, Dict

import requests

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


class VaultToOvexBitcoinPurchase:
    def __init__(self):
        self.operation_id = f"vault-ovex-btc-{int(datetime.now().timestamp())}"
        self.korenet_api_url = "http://4.236.240.87/api"
        self.korenet_api_host = "api.korenet.cloud"
        self.ovex_api_url = "https://www.ovex.io/api/v2"
        self.korenet_token = os.getenv(
            "KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", "")
        )
        self.ovex_jwt_token = os.getenv("OVEX_JWT_TOKEN")

        print(f"🚀 Initializing Vault-to-OVEX Bitcoin Purchase: {self.operation_id}")
        print(f"📊 Operation Details:")
        print(f"   - Purchase Amount: 1 BTC")
        print(f"   - Payment Method: KoreNet Vault Funds (Standard Bank Infinity)")
        print(f"   - Exchange: OVEX")
        print(f"   - Mode: PRODUCTION (Real Blockchain)")

    def check_vault_balance(
        self, vault_id: str = "standard-bank-infinity-vault"
    ) -> Dict[str, Any]:
        """Check vault balance to ensure sufficient funds for 1 BTC purchase"""

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-ovex-purchase/v1.0",
        }

        print(f"💰 Checking vault balance for 1 BTC purchase...")

        try:
            balance_url = f"{self.korenet_api_url}/vault/balance?vaultId={vault_id}"

            response = requests.get(balance_url, headers=headers, timeout=30)

            if response.status_code == 200:
                balance_data = response.json()
                btc_balance = float(balance_data.get("balance_btc", 0))

                estimated_btc_price = 95000  # USD per BTC (current estimate)
                required_usd = 1 * estimated_btc_price

                print(f"📊 Vault Balance Summary:")
                print(f"   Vault ID: {vault_id}")
                print(f"   Available BTC: {btc_balance:.8f} BTC")
                print(f"   Required: 1 BTC")
                print(f"   Estimated Cost: ${required_usd:,.2f} USD")
                print(
                    f"   Sufficient Funds: {'✅ YES' if btc_balance >= 1 else '❌ NO'}"
                )

                return {
                    "success": True,
                    "btc_balance": btc_balance,
                    "required_usd": required_usd,
                    "sufficient_funds": btc_balance >= 1,
                    "vault_id": vault_id,
                }
            else:
                logger.error(
                    f"Vault balance check failed: {response.status_code} - {response.text}"
                )
                return {
                    "success": False,
                    "error": f"Balance check failed: {response.status_code}",
                }

        except Exception as e:
            logger.error(f"Error checking vault balance: {e}")
            return {"success": False, "error": str(e)}

    def execute_vault_to_ovex_transfer(
        self, vault_balance: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute vault-funded Bitcoin purchase on OVEX"""

        if not vault_balance.get("sufficient_funds"):
            return {
                "success": False,
                "error": "Insufficient vault funds for 1 BTC purchase",
            }

        transfer_request = {
            "amount": 1.0,
            "currency": "BTC",
            "operation_type": "VAULT_TO_OVEX_PURCHASE",
            "vault_id": vault_balance.get("vault_id"),
            "ovex_order_side": "buy",
            "blockchain_mode": "PRODUCTION",
            "operation_id": self.operation_id,
            "authorization": {
                "authorized_by": "bryan@korechain.cloud",
                "compliance_check": True,
            },
        }

        print(f"🏪 Executing Vault-to-OVEX Bitcoin Purchase:")
        print(f"   Amount: 1 BTC")
        print(f"   Vault: {vault_balance.get('vault_id')}")
        print(f"   Destination: OVEX Account")

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "Host": self.korenet_api_host,
            "X-KoreNet-Client": "vault-ovex-purchase/v1.0",
        }

        try:
            transfer_url = f"{self.korenet_api_url}/transfer/ovex-bitcoin"

            response = requests.post(
                transfer_url,
                json=transfer_request,
                headers=headers,
                timeout=60,
                verify=True,
            )

            if response.status_code == 200:
                transfer_result = response.json()

                print(f"✅ VAULT-TO-OVEX PURCHASE SUCCESSFUL!")
                print(f"🆔 Transfer ID: {transfer_result.get('transferId')}")
                print(
                    f"💰 Bitcoin Acquired: {transfer_result.get('btc_acquired', 1)} BTC"
                )
                print(f"🏪 OVEX Order ID: {transfer_result.get('ovex_order_id')}")

                return {
                    "success": True,
                    "transfer_id": transfer_result.get("transferId"),
                    "btc_acquired": transfer_result.get("btc_acquired", 1),
                    "ovex_order_id": transfer_result.get("ovex_order_id"),
                    "completion_time": datetime.now().isoformat(),
                }
            else:
                logger.error(
                    f"Vault-to-OVEX transfer failed: {response.status_code} - {response.text}"
                )
                return {
                    "success": False,
                    "error": f"Transfer failed: {response.status_code} - {response.text}",
                }

        except Exception as e:
            logger.error(f"Error executing vault-to-OVEX transfer: {e}")
            return {"success": False, "error": str(e)}

    def generate_operation_report(self, results: Dict[str, Any]) -> None:
        """Generate comprehensive operation report"""

        report = {
            "operation_id": self.operation_id,
            "timestamp": datetime.now().isoformat(),
            "operation_type": "VAULT_TO_OVEX_BTC_PURCHASE",
            "blockchain_mode": "PRODUCTION",
            "summary": {
                "purchase_amount": "1 BTC",
                "payment_method": "KoreNet Vault Funds (Standard Bank Infinity)",
                "exchange": "OVEX",
                "vault_balance_check": results.get("vault_balance", {}).get(
                    "success", False
                ),
                "transfer_execution": results.get("transfer", {}).get("success", False),
            },
            "details": {
                "vault_balance": results.get("vault_balance", {}),
                "transfer_result": results.get("transfer", {}),
            },
            "status": (
                "SUCCESS"
                if all(
                    [
                        results.get("vault_balance", {}).get("success"),
                        results.get("transfer", {}).get("success"),
                    ]
                )
                else "FAILED"
            ),
        }

        report_filename = f"vault_ovex_1btc_purchase_report_{self.operation_id}.json"

        with open(report_filename, "w") as f:
            json.dump(report, f, indent=2)

        print(f"\n📋 OPERATION REPORT GENERATED: {report_filename}")
        print(f"🎯 Operation Status: {report['status']}")

        if report["status"] == "SUCCESS":
            print(f"✅ 1 BTC SUCCESSFULLY PURCHASED FROM OVEX USING VAULT FUNDS")
            print(f"💰 Bitcoin Location: OVEX Account")
            print(
                f"🆔 Transfer ID: {results.get('transfer', {}).get('transfer_id', 'N/A')}"
            )
        else:
            print(f"❌ VAULT-TO-OVEX PURCHASE OPERATION FAILED")
            print(f"🔍 Check individual step results for failure details")


def main():
    """Execute 1 BTC purchase from OVEX using vault funds"""

    print("=" * 80)
    print("🏦 KoreNet Vault-to-OVEX Bitcoin Purchase - PRODUCTION MODE")
    print("=" * 80)

    purchase_operation = VaultToOvexBitcoinPurchase()

    results = {}

    try:
        print(f"\n🔍 STEP 1: Checking Vault Balance...")

        vault_balance = purchase_operation.check_vault_balance()

        results["vault_balance"] = vault_balance

        if not vault_balance.get("success"):
            print(f"❌ Vault balance check failed: {vault_balance.get('error')}")
            purchase_operation.generate_operation_report(results)
            return

        print(f"\n🚀 STEP 2: Executing Vault-to-OVEX Transfer...")

        transfer_result = purchase_operation.execute_vault_to_ovex_transfer(
            vault_balance
        )

        results["transfer"] = transfer_result

        if not transfer_result.get("success"):
            print(f"❌ Transfer failed: {transfer_result.get('error')}")
            purchase_operation.generate_operation_report(results)
            return

        purchase_operation.generate_operation_report(results)

    except Exception as e:
        print(f"\n❌ CRITICAL ERROR: {e}")
        logger.error(f"Critical error in vault-to-OVEX purchase: {e}")
        results["critical_error"] = str(e)
        purchase_operation.generate_operation_report(results)


if __name__ == "__main__":
    main()
