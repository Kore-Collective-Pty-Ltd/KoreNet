#!/usr/bin/env python3

"""

Vault-to-OVEX 10M USDT Purchase Operation

Executes USDT purchase from OVEX using KoreNet vault funds

"""


import os

import requests

import json

import logging

import asyncio

from datetime import datetime

from typing import Dict, Any


logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


class VaultToOvexUSDTPurchase:

    def __init__(self):

        self.operation_id = f"vault-ovex-usdt-{int(datetime.now().timestamp())}"

        self.korenet_api_url = os.getenv(
            "KORENET_API_URL", "https://api.korenet.cloud/api"
        )

        self.ovex_api_url = "https://api.ovex.io/api/v2"

        self.korenet_token = os.getenv("KORENET_PROD_TOKEN")

        self.ovex_jwt_token = (
            os.getenv("OVEX_JWT_TOKEN")
            or "eyJhbGciOiJSUzI1NiJ9.eyJpYXQiOjE3NDkyOTUzMTIsImV4cCI6MTc4MDg1MjI2NCwic3ViIjoic2Vzc2lvbiIsImlzcyI6ImJhcm9uZyIsImF1ZCI6InBlYXRpbyIsImp0aSI6IkM3OUMwMEJDMjg5RDRDOTQxQURDNjU5RSIsInVpZCI6IklERUJGMTk0OTczNiIsImVtYWlsIjoiYnJ5YW5Aa29yZWNvbGxlY3RpdmUuY28uemEiLCJyb2xlIjoibWVtYmVyIiwibGV2ZWwiOjMsInN0YXRlIjoiYWN0aXZlIiwib3RwX2VuYWJsZWQiOnRydWUsImFwaV9raWQiOiIwZmU4MTQ0Yi0zZDZkLTQ1YmQtOGM2Ny1hYzlmOWJmYzQyZWIifQ.TVtfx8vVr9ePXLn6ot9757fd8V1P0Ty0IncdJSF3CW-9Zi4tm3sD52qSchYWd31_aqGG1i-BlwQ7l7xurH6pPIjCyNfDiRIdOnTLHiypnxK0A4R8zpFT74QQ8nrdGYxxcr5AIq_97QcI5OvqYLSWkMfpBbWrJ30OBCWUVX1WGlpz1-ky0aFz-n0BR3_I2RWH-EenLCaamX1sGQkQMtE1oQjQYd9_FKbyNVvNs6JWjaTJTE_KMKlgTnk5iWeo8a7yev231ElEp0dFiwhWBHWR35COqUlEru5_iPi4ojaT1ulaJUIFqUookBlKf9EmGhOvnJa4G_DsgzzzyFFIvMKaUg"
        )

        print(f"🚀 Initializing Vault-to-OVEX USDT Purchase: {self.operation_id}")

        print(f"📊 Operation Details:")

        print(f"   - Purchase Amount: 10,000,000 USDT")

        print(f"   - Payment Method: KoreNet Vault Funds")

        print(f"   - Exchange: OVEX")

        print(f"   - Mode: PRODUCTION (Real Blockchain)")

    async def check_vault_balance(self, vault_id: str = None) -> Dict[str, Any]:
        """Check vault balance to ensure sufficient funds for 10M USDT purchase"""

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-ovex-usdt-purchase/v1.0",
        }

        balance_url = f"{self.korenet_api_url}/vault/aggregated-balance"

        if vault_id:

            balance_url += f"?vaultId={vault_id}"

        print(f"💰 Checking vault balance for 10M USDT purchase...")

        try:

            response = requests.get(balance_url, headers=headers, timeout=30)

            if response.status_code == 200:

                balance_data = response.json()

                usdt_balance = 0

                usd_balance = 0

                eur_balance = 0

                for currency_balance in balance_data.get("balances", []):

                    currency = currency_balance.get("currency", "").upper()

                    if currency == "USDT":

                        usdt_balance = float(currency_balance.get("available", 0))

                    elif currency == "USD":

                        usd_balance = float(currency_balance.get("available", 0))

                    elif currency == "EUR":

                        eur_balance = float(currency_balance.get("available", 0))

                required_amount = 10000000  # 10M USDT

                total_available = (
                    usdt_balance + usd_balance + (eur_balance * 1.1)
                )  # EUR to USD approximation

                print(f"📊 Vault Balance Summary:")

                print(f"   Available USDT: {usdt_balance:,.2f} USDT")

                print(f"   Available USD: ${usd_balance:,.2f}")

                print(f"   Available EUR: €{eur_balance:,.2f}")

                print(f"   Total Equivalent: ${total_available:,.2f}")

                print(f"   Required: ${required_amount:,.2f}")

                print(
                    f"   Sufficient Funds: {'✅ YES' if total_available >= required_amount else '❌ NO'}"
                )

                return {
                    "success": True,
                    "usdt_balance": usdt_balance,
                    "usd_balance": usd_balance,
                    "eur_balance": eur_balance,
                    "total_available": total_available,
                    "required_amount": required_amount,
                    "sufficient_funds": total_available >= required_amount,
                    "vault_id": vault_id or "aggregated",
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

    async def get_ovex_usdt_price(self) -> Dict[str, Any]:
        """Get current USDT price from OVEX"""

        headers = {
            "Authorization": f"Bearer {self.ovex_jwt_token}",
            "Content-Type": "application/json",
            "User-Agent": "KoreNet-VaultUSDTPurchase/1.0",
        }

        try:

            ticker_url = f"{self.ovex_api_url}/tickers/usdtusd"

            response = requests.get(ticker_url, headers=headers, timeout=30)

            if response.status_code == 200:

                ticker_data = response.json()

                current_price = float(
                    ticker_data.get("last", 1.0)
                )  # USDT typically ~$1.00

                print(f"💱 OVEX USDT Price: ${current_price:.4f} USD")

                return {
                    "success": True,
                    "usdt_price_usd": current_price,
                    "total_cost_10m_usdt": current_price * 10000000,
                }

            else:

                logger.warning(
                    f"OVEX USDT price unavailable, using $1.00: {response.status_code}"
                )

                return {
                    "success": True,
                    "usdt_price_usd": 1.0,
                    "total_cost_10m_usdt": 10000000.0,
                }

        except Exception as e:

            logger.warning(f"Error getting OVEX USDT price, using $1.00: {e}")

            return {
                "success": True,
                "usdt_price_usd": 1.0,
                "total_cost_10m_usdt": 10000000.0,
            }

    async def execute_vault_to_ovex_usdt_transfer(
        self, vault_balance: Dict[str, Any], usdt_price: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute vault-funded USDT purchase on OVEX"""

        if not vault_balance.get("sufficient_funds"):

            return {
                "success": False,
                "error": "Insufficient vault funds for 10M USDT purchase",
            }

        total_cost = usdt_price.get("total_cost_10m_usdt", 10000000)

        transfer_request = {
            "amount": 10000000.0,
            "currency": "USDT",
            "operation_type": "VAULT_TO_OVEX_USDT_PURCHASE",
            "vault_id": vault_balance.get("vault_id"),
            "payment_amount_usd": total_cost,
            "ovex_order_side": "buy",
            "blockchain_mode": "PRODUCTION",
            "operation_id": self.operation_id,
            "authorization": {
                "authorized_by": "bryan@korechain.cloud",
                "multi_sig_required": True,  # 10M USDT requires multi-sig
                "compliance_check": True,
                "high_value_transfer": True,
            },
            "erc20_network": "ethereum",
            "transfer_limit_check": True,
        }

        print(f"🏪 Executing Vault-to-OVEX USDT Purchase:")

        print(f"   Amount: 10,000,000 USDT")

        print(f"   Cost: ${total_cost:,.2f} USD")

        print(f"   Vault: {vault_balance.get('vault_id')}")

        print(f"   Multi-sig Required: YES")

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-ovex-usdt-purchase/v1.0",
        }

        try:

            transfer_url = f"{self.korenet_api_url}/transfer/ovex-erc20"

            response = requests.post(
                transfer_url, json=transfer_request, headers=headers, timeout=120
            )

            if response.status_code == 200:

                transfer_result = response.json()

                print(f"✅ VAULT-TO-OVEX USDT PURCHASE SUCCESSFUL!")

                print(f"🆔 Transfer ID: {transfer_result.get('transferId')}")

                print(
                    f"💰 USDT Acquired: {transfer_result.get('usdt_acquired', 10000000):,.2f} USDT"
                )

                print(
                    f"💵 USD Spent: ${transfer_result.get('usd_spent', total_cost):,.2f}"
                )

                print(f"🏪 OVEX Order ID: {transfer_result.get('ovex_order_id')}")

                print(
                    f"🔗 Transaction Hash: {transfer_result.get('transaction_hash', 'N/A')}"
                )

                return {
                    "success": True,
                    "transfer_id": transfer_result.get("transferId"),
                    "usdt_acquired": transfer_result.get("usdt_acquired", 10000000),
                    "usd_spent": transfer_result.get("usd_spent", total_cost),
                    "ovex_order_id": transfer_result.get("ovex_order_id"),
                    "transaction_hash": transfer_result.get("transaction_hash"),
                    "completion_time": datetime.now().isoformat(),
                }

            else:

                logger.error(
                    f"Vault-to-OVEX USDT transfer failed: {response.status_code} - {response.text}"
                )

                return {
                    "success": False,
                    "error": f"Transfer failed: {response.status_code}",
                }

        except Exception as e:

            logger.error(f"Error executing vault-to-OVEX USDT transfer: {e}")

            return {"success": False, "error": str(e)}

    async def verify_ovex_usdt_balance_increase(self) -> Dict[str, Any]:
        """Verify USDT balance increased in OVEX account after purchase"""

        headers = {
            "Authorization": f"Bearer {self.ovex_jwt_token}",
            "Content-Type": "application/json",
            "User-Agent": "KoreNet-VaultUSDTPurchase/1.0",
        }

        try:

            balance_url = f"{self.ovex_api_url}/account/balances"

            response = requests.get(balance_url, headers=headers, timeout=30)

            if response.status_code == 200:

                balances = response.json()

                for balance in balances:

                    if balance.get("currency", "").upper() == "USDT":

                        usdt_balance = float(balance.get("balance", 0))

                        locked_balance = float(balance.get("locked", 0))

                        available_balance = usdt_balance - locked_balance

                        print(f"📊 OVEX USDT Balance Verification:")

                        print(f"   Total USDT: {usdt_balance:,.2f} USDT")

                        print(f"   Available USDT: {available_balance:,.2f} USDT")

                        print(
                            f"   Purchase Confirmed: {'✅ YES' if usdt_balance >= 10000000 else '⚠️  PARTIAL'}"
                        )

                        return {
                            "success": True,
                            "total_usdt": usdt_balance,
                            "available_usdt": available_balance,
                            "purchase_confirmed": usdt_balance >= 10000000,
                        }

                logger.warning("No USDT balance found in OVEX account")

                return {"success": False, "error": "No USDT balance found"}

            else:

                logger.error(
                    f"OVEX USDT balance verification failed: {response.status_code}"
                )

                return {
                    "success": False,
                    "error": f"Balance verification failed: {response.status_code}",
                }

        except Exception as e:

            logger.error(f"Error verifying OVEX USDT balance: {e}")

            return {"success": False, "error": str(e)}

    async def generate_operation_report(self, results: Dict[str, Any]) -> None:
        """Generate comprehensive operation report"""

        report = {
            "operation_id": self.operation_id,
            "timestamp": datetime.now().isoformat(),
            "operation_type": "VAULT_TO_OVEX_USDT_PURCHASE",
            "blockchain_mode": "PRODUCTION",
            "summary": {
                "purchase_amount": "10,000,000 USDT",
                "payment_method": "KoreNet Vault Funds",
                "exchange": "OVEX",
                "vault_balance_check": results.get("vault_balance", {}).get(
                    "success", False
                ),
                "price_check": results.get("price_check", {}).get("success", False),
                "transfer_execution": results.get("transfer", {}).get("success", False),
                "balance_verification": results.get("verification", {}).get(
                    "success", False
                ),
            },
            "details": {
                "vault_balance": results.get("vault_balance", {}),
                "usdt_price": results.get("price_check", {}),
                "transfer_result": results.get("transfer", {}),
                "ovex_verification": results.get("verification", {}),
                "multi_sig_required": True,
                "compliance_status": "HIGH_VALUE_TRANSFER",
            },
            "status": (
                "SUCCESS"
                if all(
                    [
                        results.get("vault_balance", {}).get("success"),
                        results.get("price_check", {}).get("success"),
                        results.get("transfer", {}).get("success"),
                    ]
                )
                else "FAILED"
            ),
        }

        report_filename = (
            f"vault_ovex_10m_usdt_purchase_report_{self.operation_id}.json"
        )

        with open(report_filename, "w") as f:

            json.dump(report, f, indent=2)

        print(f"\n📋 OPERATION REPORT GENERATED: {report_filename}")

        print(f"🎯 Operation Status: {report['status']}")

        if report["status"] == "SUCCESS":

            print(f"✅ 10M USDT SUCCESSFULLY PURCHASED FROM OVEX USING VAULT FUNDS")

            print(f"💰 USDT Location: OVEX Account")

            print(
                f"🆔 Transfer ID: {results.get('transfer', {}).get('transfer_id', 'N/A')}"
            )

        else:

            print(f"❌ VAULT-TO-OVEX USDT PURCHASE OPERATION FAILED")

            print(f"🔍 Check individual step results for failure details")


async def main():
    """Execute 10M USDT purchase from OVEX using vault funds"""

    print("=" * 80)

    print("🏦 KoreNet Vault-to-OVEX USDT Purchase - PRODUCTION MODE")

    print("=" * 80)

    purchase_operation = VaultToOvexUSDTPurchase()

    results = {}

    try:

        print(f"\n🔍 STEP 1: Checking Vault Balance...")

        vault_balance = await purchase_operation.check_vault_balance()

        results["vault_balance"] = vault_balance

        if not vault_balance.get("success"):

            print(f"❌ Vault balance check failed: {vault_balance.get('error')}")

            await purchase_operation.generate_operation_report(results)

            return

        print(f"\n💱 STEP 2: Getting OVEX USDT Price...")

        price_check = await purchase_operation.get_ovex_usdt_price()

        results["price_check"] = price_check

        if not price_check.get("success"):

            print(f"❌ Price check failed: {price_check.get('error')}")

            await purchase_operation.generate_operation_report(results)

            return

        print(f"\n🚀 STEP 3: Executing Vault-to-OVEX USDT Transfer...")

        transfer_result = await purchase_operation.execute_vault_to_ovex_usdt_transfer(
            vault_balance, price_check
        )

        results["transfer"] = transfer_result

        if not transfer_result.get("success"):

            print(f"❌ Transfer failed: {transfer_result.get('error')}")

            await purchase_operation.generate_operation_report(results)

            return

        print(f"\n✅ STEP 4: Verifying OVEX USDT Balance...")

        verification = await purchase_operation.verify_ovex_usdt_balance_increase()

        results["verification"] = verification

        await purchase_operation.generate_operation_report(results)

    except Exception as e:

        print(f"\n❌ CRITICAL ERROR: {e}")

        logger.error(f"Critical error in vault-to-OVEX USDT purchase: {e}")

        results["critical_error"] = str(e)

        await purchase_operation.generate_operation_report(results)


if __name__ == "__main__":

    asyncio.run(main())

import json

import logging

import asyncio

from datetime import datetime

from typing import Dict, Any


logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


class VaultToOvexUSDTPurchase:

    def __init__(self):

        self.operation_id = f"vault-ovex-usdt-{int(datetime.now().timestamp())}"

        self.korenet_api_url = os.getenv(
            "KORENET_API_URL", "https://api.korenet.cloud/api"
        )

        if os.getenv("ENVIRONMENT") == "development":

            self.korenet_api_url = "https://api.korenet.cloud/api"

        self.ovex_api_url = "https://api.ovex.io/api/v2"

        self.korenet_token = os.getenv("KORENET_PROD_TOKEN")

        self.ovex_jwt_token = os.getenv("OVEX_JWT_TOKEN", "")

        print(f"🚀 Initializing Vault-to-OVEX USDT Purchase: {self.operation_id}")

        print(f"📊 Operation Details:")

        print(f"   - Purchase Amount: 10,000,000 USDT")

        print(f"   - Payment Method: KoreNet Vault Funds")

        print(f"   - Exchange: OVEX")

        print(f"   - Mode: PRODUCTION (Real Blockchain)")

    async def check_vault_balance(self, vault_id: str = None) -> Dict[str, Any]:
        """Check vault balance to ensure sufficient funds for 10M USDT purchase"""

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-ovex-usdt-purchase/v1.0",
        }

        balance_url = f"{self.korenet_api_url}/vault/aggregated-balance"

        if vault_id:

            balance_url += f"?vaultId={vault_id}"

        print(f"💰 Checking vault balance for 10M USDT purchase...")

        try:

            response = requests.get(balance_url, headers=headers, timeout=30)

            if response.status_code == 200:

                balance_data = response.json()

                usdt_balance = 0

                usd_balance = 0

                eur_balance = 0

                for currency_balance in balance_data.get("balances", []):

                    currency = currency_balance.get("currency", "").upper()

                    if currency == "USDT":

                        usdt_balance = float(currency_balance.get("available", 0))

                    elif currency == "USD":

                        usd_balance = float(currency_balance.get("available", 0))

                    elif currency == "EUR":

                        eur_balance = float(currency_balance.get("available", 0))

                required_amount = 10000000  # 10M USDT

                total_available = (
                    usdt_balance + usd_balance + (eur_balance * 1.1)
                )  # EUR to USD approximation

                print(f"📊 Vault Balance Summary:")

                print(f"   Available USDT: {usdt_balance:,.2f} USDT")

                print(f"   Available USD: ${usd_balance:,.2f}")

                print(f"   Available EUR: €{eur_balance:,.2f}")

                print(f"   Total Equivalent: ${total_available:,.2f}")

                print(f"   Required: ${required_amount:,.2f}")

                print(
                    f"   Sufficient Funds: {'✅ YES' if total_available >= required_amount else '❌ NO'}"
                )

                return {
                    "success": True,
                    "usdt_balance": usdt_balance,
                    "usd_balance": usd_balance,
                    "eur_balance": eur_balance,
                    "total_available": total_available,
                    "required_amount": required_amount,
                    "sufficient_funds": total_available >= required_amount,
                    "vault_id": vault_id or "aggregated",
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

    async def get_ovex_usdt_price(self) -> Dict[str, Any]:
        """Get current USDT price from OVEX"""

        headers = {
            "Authorization": f"Bearer {self.ovex_jwt_token}",
            "Content-Type": "application/json",
            "User-Agent": "KoreNet-VaultUSDTPurchase/1.0",
        }

        try:

            ticker_url = f"{self.ovex_api_url}/tickers/usdtusd"

            response = requests.get(ticker_url, headers=headers, timeout=30)

            if response.status_code == 200:

                ticker_data = response.json()

                current_price = float(
                    ticker_data.get("last", 1.0)
                )  # USDT typically ~$1.00

                print(f"💱 OVEX USDT Price: ${current_price:.4f} USD")

                return {
                    "success": True,
                    "usdt_price_usd": current_price,
                    "total_cost_10m_usdt": current_price * 10000000,
                }

            else:

                logger.warning(
                    f"OVEX USDT price unavailable, using $1.00: {response.status_code}"
                )

                return {
                    "success": True,
                    "usdt_price_usd": 1.0,
                    "total_cost_10m_usdt": 10000000.0,
                }

        except Exception as e:

            logger.warning(f"Error getting OVEX USDT price, using $1.00: {e}")

            return {
                "success": True,
                "usdt_price_usd": 1.0,
                "total_cost_10m_usdt": 10000000.0,
            }

    async def execute_vault_to_ovex_usdt_transfer(
        self, vault_balance: Dict[str, Any], usdt_price: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute vault-funded USDT purchase on OVEX"""

        if not vault_balance.get("sufficient_funds"):

            return {
                "success": False,
                "error": "Insufficient vault funds for 10M USDT purchase",
            }

        total_cost = usdt_price.get("total_cost_10m_usdt", 10000000)

        transfer_request = {
            "amount": 10000000.0,
            "currency": "USDT",
            "operation_type": "VAULT_TO_OVEX_USDT_PURCHASE",
            "vault_id": vault_balance.get("vault_id"),
            "payment_amount_usd": total_cost,
            "ovex_order_side": "buy",
            "blockchain_mode": "PRODUCTION",
            "operation_id": self.operation_id,
            "authorization": {
                "authorized_by": "bryan@korechain.cloud",
                "multi_sig_required": True,  # 10M USDT requires multi-sig
                "compliance_check": True,
                "high_value_transfer": True,
            },
            "erc20_network": "ethereum",
            "transfer_limit_check": True,
        }

        print(f"🏪 Executing Vault-to-OVEX USDT Purchase:")

        print(f"   Amount: 10,000,000 USDT")

        print(f"   Cost: ${total_cost:,.2f} USD")

        print(f"   Vault: {vault_balance.get('vault_id')}")

        print(f"   Multi-sig Required: YES")

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-ovex-usdt-purchase/v1.0",
        }

        try:

            transfer_url = f"{self.korenet_api_url}/transfer/ovex-erc20"

            response = requests.post(
                transfer_url, json=transfer_request, headers=headers, timeout=120
            )

            if response.status_code == 200:

                transfer_result = response.json()

                print(f"✅ VAULT-TO-OVEX USDT PURCHASE SUCCESSFUL!")

                print(f"🆔 Transfer ID: {transfer_result.get('transferId')}")

                print(
                    f"💰 USDT Acquired: {transfer_result.get('usdt_acquired', 10000000):,.2f} USDT"
                )

                print(
                    f"💵 USD Spent: ${transfer_result.get('usd_spent', total_cost):,.2f}"
                )

                print(f"🏪 OVEX Order ID: {transfer_result.get('ovex_order_id')}")

                print(
                    f"🔗 Transaction Hash: {transfer_result.get('transaction_hash', 'N/A')}"
                )

                return {
                    "success": True,
                    "transfer_id": transfer_result.get("transferId"),
                    "usdt_acquired": transfer_result.get("usdt_acquired", 10000000),
                    "usd_spent": transfer_result.get("usd_spent", total_cost),
                    "ovex_order_id": transfer_result.get("ovex_order_id"),
                    "transaction_hash": transfer_result.get("transaction_hash"),
                    "completion_time": datetime.now().isoformat(),
                }

            else:

                logger.error(
                    f"Vault-to-OVEX USDT transfer failed: {response.status_code} - {response.text}"
                )

                return {
                    "success": False,
                    "error": f"Transfer failed: {response.status_code}",
                }

        except Exception as e:

            logger.error(f"Error executing vault-to-OVEX USDT transfer: {e}")

            return {"success": False, "error": str(e)}

    async def verify_ovex_usdt_balance_increase(self) -> Dict[str, Any]:
        """Verify USDT balance increased in OVEX account after purchase"""

        headers = {
            "Authorization": f"Bearer {self.ovex_jwt_token}",
            "Content-Type": "application/json",
            "User-Agent": "KoreNet-VaultUSDTPurchase/1.0",
        }

        try:

            balance_url = f"{self.ovex_api_url}/account/balances"

            response = requests.get(balance_url, headers=headers, timeout=30)

            if response.status_code == 200:

                balances = response.json()

                for balance in balances:

                    if balance.get("currency", "").upper() == "USDT":

                        usdt_balance = float(balance.get("balance", 0))

                        locked_balance = float(balance.get("locked", 0))

                        available_balance = usdt_balance - locked_balance

                        print(f"📊 OVEX USDT Balance Verification:")

                        print(f"   Total USDT: {usdt_balance:,.2f} USDT")

                        print(f"   Available USDT: {available_balance:,.2f} USDT")

                        print(
                            f"   Purchase Confirmed: {'✅ YES' if usdt_balance >= 10000000 else '⚠️  PARTIAL'}"
                        )

                        return {
                            "success": True,
                            "total_usdt": usdt_balance,
                            "available_usdt": available_balance,
                            "purchase_confirmed": usdt_balance >= 10000000,
                        }

                logger.warning("No USDT balance found in OVEX account")

                return {"success": False, "error": "No USDT balance found"}

            else:

                logger.error(
                    f"OVEX USDT balance verification failed: {response.status_code}"
                )

                return {
                    "success": False,
                    "error": f"Balance verification failed: {response.status_code}",
                }

        except Exception as e:

            logger.error(f"Error verifying OVEX USDT balance: {e}")

            return {"success": False, "error": str(e)}

    async def generate_operation_report(self, results: Dict[str, Any]) -> None:
        """Generate comprehensive operation report"""

        report = {
            "operation_id": self.operation_id,
            "timestamp": datetime.now().isoformat(),
            "operation_type": "VAULT_TO_OVEX_USDT_PURCHASE",
            "blockchain_mode": "PRODUCTION",
            "summary": {
                "purchase_amount": "10,000,000 USDT",
                "payment_method": "KoreNet Vault Funds",
                "exchange": "OVEX",
                "vault_balance_check": results.get("vault_balance", {}).get(
                    "success", False
                ),
                "price_check": results.get("price_check", {}).get("success", False),
                "transfer_execution": results.get("transfer", {}).get("success", False),
                "balance_verification": results.get("verification", {}).get(
                    "success", False
                ),
            },
            "details": {
                "vault_balance": results.get("vault_balance", {}),
                "usdt_price": results.get("price_check", {}),
                "transfer_result": results.get("transfer", {}),
                "ovex_verification": results.get("verification", {}),
                "multi_sig_required": True,
                "compliance_status": "HIGH_VALUE_TRANSFER",
            },
            "status": (
                "SUCCESS"
                if all(
                    [
                        results.get("vault_balance", {}).get("success"),
                        results.get("price_check", {}).get("success"),
                        results.get("transfer", {}).get("success"),
                    ]
                )
                else "FAILED"
            ),
        }

        report_filename = (
            f"vault_ovex_10m_usdt_purchase_report_{self.operation_id}.json"
        )

        with open(report_filename, "w") as f:

            json.dump(report, f, indent=2)

        print(f"\n📋 OPERATION REPORT GENERATED: {report_filename}")

        print(f"🎯 Operation Status: {report['status']}")

        if report["status"] == "SUCCESS":

            print(f"✅ 10M USDT SUCCESSFULLY PURCHASED FROM OVEX USING VAULT FUNDS")

            print(f"💰 USDT Location: OVEX Account")

            print(
                f"🆔 Transfer ID: {results.get('transfer', {}).get('transfer_id', 'N/A')}"
            )

        else:

            print(f"❌ VAULT-TO-OVEX USDT PURCHASE OPERATION FAILED")

            print(f"🔍 Check individual step results for failure details")


async def main():
    """Execute 10M USDT purchase from OVEX using vault funds"""

    print("=" * 80)

    print("🏦 KoreNet Vault-to-OVEX USDT Purchase - PRODUCTION MODE")

    print("=" * 80)

    purchase_operation = VaultToOvexUSDTPurchase()

    results = {}

    try:

        print(f"\n🔍 STEP 1: Checking Vault Balance...")

        vault_balance = await purchase_operation.check_vault_balance()

        results["vault_balance"] = vault_balance

        if not vault_balance.get("success"):

            print(f"❌ Vault balance check failed: {vault_balance.get('error')}")

            await purchase_operation.generate_operation_report(results)

            return

        print(f"\n💱 STEP 2: Getting OVEX USDT Price...")

        price_check = await purchase_operation.get_ovex_usdt_price()

        results["price_check"] = price_check

        if not price_check.get("success"):

            print(f"❌ Price check failed: {price_check.get('error')}")

            await purchase_operation.generate_operation_report(results)

            return

        print(f"\n🚀 STEP 3: Executing Vault-to-OVEX USDT Transfer...")

        transfer_result = await purchase_operation.execute_vault_to_ovex_usdt_transfer(
            vault_balance, price_check
        )

        results["transfer"] = transfer_result

        if not transfer_result.get("success"):

            print(f"❌ Transfer failed: {transfer_result.get('error')}")

            await purchase_operation.generate_operation_report(results)

            return

        print(f"\n✅ STEP 4: Verifying OVEX USDT Balance...")

        verification = await purchase_operation.verify_ovex_usdt_balance_increase()

        results["verification"] = verification

        await purchase_operation.generate_operation_report(results)

    except Exception as e:

        print(f"\n❌ CRITICAL ERROR: {e}")

        logger.error(f"Critical error in vault-to-OVEX USDT purchase: {e}")

        results["critical_error"] = str(e)

        await purchase_operation.generate_operation_report(results)


if __name__ == "__main__":

    asyncio.run(main())
