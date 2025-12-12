#!/usr/bin/env python3

"""

KoreNet Vault Cryptocurrency Balance Checker

Comprehensive vault balance verification for all cryptocurrencies and fiat currencies

"""


import os

import requests

import json

import logging

from datetime import datetime

from typing import Dict, Any, List


logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


class VaultCryptoBalanceChecker:

    def __init__(self):

        self.operation_id = f"vault-balance-check-{int(datetime.now().timestamp())}"

        self.korenet_api_url = os.getenv(
            "KORENET_API_URL", "https://api.korenet.cloud/api"
        )

        self.korenet_token = os.getenv("KORENET_PROD_TOKEN")

        print(f"🏦 KoreNet Vault Cryptocurrency Balance Checker")

        print(f"📊 Operation ID: {self.operation_id}")

        print(f"🔗 API Endpoint: {self.korenet_api_url}")

        print(
            f"🔐 Authentication: {'✅ Token Available' if self.korenet_token else '❌ No Token'}"
        )

    async def get_aggregated_vault_balance(self) -> Dict[str, Any]:
        """Get aggregated balance across all vaults"""

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-balance-checker/v1.0",
        }

        try:

            balance_url = f"{self.korenet_api_url}/vault/aggregated-balance"

            print(f"🔍 Checking aggregated vault balances...")

            response = requests.get(balance_url, headers=headers, timeout=30)

            if response.status_code == 200:

                balance_data = response.json()

                print(f"✅ Successfully retrieved aggregated vault balances")

                balances = balance_data.get("balances", [])

                paired_wallets = balance_data.get("paired_wallet_balances", [])

                total_usd_value = balance_data.get("total_usd_value", 0)

                return {
                    "success": True,
                    "balances": balances,
                    "paired_wallets": paired_wallets,
                    "total_usd_value": total_usd_value,
                    "vault_count": balance_data.get("vault_count", 0),
                    "timestamp": datetime.now().isoformat(),
                }

            else:

                logger.error(
                    f"Aggregated balance check failed: {response.status_code} - {response.text}"
                )

                return {
                    "success": False,
                    "error": f"API request failed: {response.status_code}",
                }

        except Exception as e:

            logger.error(f"Error getting aggregated vault balance: {e}")

            return {"success": False, "error": str(e)}

    async def get_individual_vault_balances(
        self, vault_ids: List[str] = None
    ) -> Dict[str, Any]:
        """Get individual vault balances for specific vault IDs"""

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-balance-checker/v1.0",
        }

        individual_balances = {}

        if not vault_ids:

            try:

                vaults_url = f"{self.korenet_api_url}/vault/list"

                response = requests.get(vaults_url, headers=headers, timeout=30)

                if response.status_code == 200:

                    vaults_data = response.json()

                    vault_ids = [
                        vault.get("id") for vault in vaults_data.get("vaults", [])
                    ]

                else:

                    logger.warning(
                        f"Could not retrieve vault list: {response.status_code}"
                    )

                    return {"success": False, "error": "Could not retrieve vault list"}

            except Exception as e:

                logger.error(f"Error getting vault list: {e}")

                return {"success": False, "error": str(e)}

        print(f"🔍 Checking {len(vault_ids)} individual vault balances...")

        for vault_id in vault_ids:

            try:

                balance_url = f"{self.korenet_api_url}/vault/{vault_id}/balance"

                response = requests.get(balance_url, headers=headers, timeout=30)

                if response.status_code == 200:

                    vault_balance = response.json()

                    individual_balances[vault_id] = vault_balance

                    print(f"✅ Retrieved balance for vault {vault_id}")

                else:

                    logger.warning(
                        f"Failed to get balance for vault {vault_id}: {response.status_code}"
                    )

                    individual_balances[vault_id] = {
                        "error": f"Failed: {response.status_code}"
                    }

            except Exception as e:

                logger.error(f"Error getting balance for vault {vault_id}: {e}")

                individual_balances[vault_id] = {"error": str(e)}

        return {
            "success": True,
            "individual_balances": individual_balances,
            "vault_count": len(vault_ids),
            "timestamp": datetime.now().isoformat(),
        }

    async def get_paired_wallet_balances(self) -> Dict[str, Any]:
        """Get balances for paired external wallets"""

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-balance-checker/v1.0",
        }

        try:

            paired_wallets_url = f"{self.korenet_api_url}/vault/paired-wallets"

            print(f"🔍 Checking paired wallet balances...")

            response = requests.get(paired_wallets_url, headers=headers, timeout=30)

            if response.status_code == 200:

                paired_data = response.json()

                print(f"✅ Successfully retrieved paired wallet balances")

                return {
                    "success": True,
                    "paired_wallets": paired_data.get("paired_wallets", []),
                    "total_paired_value": paired_data.get("total_usd_value", 0),
                    "wallet_count": len(paired_data.get("paired_wallets", [])),
                    "timestamp": datetime.now().isoformat(),
                }

            else:

                logger.error(
                    f"Paired wallet balance check failed: {response.status_code} - {response.text}"
                )

                return {
                    "success": False,
                    "error": f"API request failed: {response.status_code}",
                }

        except Exception as e:

            logger.error(f"Error getting paired wallet balances: {e}")

            return {"success": False, "error": str(e)}

    def format_balance_summary(self, aggregated_data: Dict[str, Any]) -> None:
        """Format and display comprehensive balance summary"""

        if not aggregated_data.get("success"):

            print(f"❌ Balance summary unavailable: {aggregated_data.get('error')}")

            return

        print(f"\n" + "=" * 80)

        print(f"💰 KORENET VAULT CRYPTOCURRENCY BALANCE SUMMARY")

        print(f"=" * 80)

        total_usd = aggregated_data.get("total_usd_value", 0)

        print(f"💵 Total Portfolio Value: ${total_usd:,.2f} USD")

        print(f"🏦 Active Vaults: {aggregated_data.get('vault_count', 0)}")

        balances = aggregated_data.get("balances", [])

        if balances:

            print(f"\n📊 CURRENCY BREAKDOWN:")

            print(f"-" * 60)

            sorted_balances = sorted(
                balances, key=lambda x: float(x.get("usd_value", 0)), reverse=True
            )

            for balance in sorted_balances:

                currency = balance.get("currency", "UNKNOWN")

                amount = float(balance.get("balance", 0))

                available = float(balance.get("available", 0))

                locked = float(balance.get("locked", 0))

                usd_value = float(balance.get("usd_value", 0))

                if currency in ["BTC"]:

                    amount_str = f"{amount:.8f} {currency}"

                    available_str = f"{available:.8f}"

                    locked_str = f"{locked:.8f}"

                elif currency in ["ETH"]:

                    amount_str = f"{amount:.6f} {currency}"

                    available_str = f"{available:.6f}"

                    locked_str = f"{locked:.6f}"

                elif currency in ["USDT", "USDC", "USD", "EUR", "ZAR"]:

                    amount_str = f"{amount:,.2f} {currency}"

                    available_str = f"{available:,.2f}"

                    locked_str = f"{locked:,.2f}"

                else:

                    amount_str = f"{amount:,.4f} {currency}"

                    available_str = f"{available:,.4f}"

                    locked_str = f"{locked:,.4f}"

                print(f"💎 {currency:>6}: {amount_str:>20} (${usd_value:>12,.2f})")

                print(f"    Available: {available_str:>15} | Locked: {locked_str:>15}")

                print()

        paired_wallets = aggregated_data.get("paired_wallets", [])

        if paired_wallets:

            print(f"🔗 PAIRED EXTERNAL WALLETS:")

            print(f"-" * 60)

            for wallet in paired_wallets:

                address = wallet.get("address", "Unknown")

                currency = wallet.get("currency", "Unknown")

                balance = float(wallet.get("balance", 0))

                usd_value = float(wallet.get("usd_value", 0))

                display_address = (
                    address[:10] + "..." + address[-10:]
                    if len(address) > 25
                    else address
                )

                print(f"🔗 {currency} Wallet: {display_address}")

                print(f"    Balance: {balance:.8f} {currency} (${usd_value:,.2f})")

                print()

    async def generate_balance_report(self, results: Dict[str, Any]) -> None:
        """Generate comprehensive balance report"""

        report = {
            "operation_id": self.operation_id,
            "timestamp": datetime.now().isoformat(),
            "operation_type": "VAULT_CRYPTO_BALANCE_CHECK",
            "blockchain_mode": "PRODUCTION",
            "summary": {
                "aggregated_balance_check": results.get("aggregated", {}).get(
                    "success", False
                ),
                "individual_balance_check": results.get("individual", {}).get(
                    "success", False
                ),
                "paired_wallet_check": results.get("paired_wallets", {}).get(
                    "success", False
                ),
                "total_usd_value": results.get("aggregated", {}).get(
                    "total_usd_value", 0
                ),
                "vault_count": results.get("aggregated", {}).get("vault_count", 0),
            },
            "details": {
                "aggregated_balances": results.get("aggregated", {}),
                "individual_balances": results.get("individual", {}),
                "paired_wallets": results.get("paired_wallets", {}),
                "api_connectivity": results.get("api_available", False),
            },
            "status": (
                "SUCCESS" if results.get("aggregated", {}).get("success") else "FAILED"
            ),
        }

        report_filename = f"vault_crypto_balance_report_{self.operation_id}.json"

        with open(report_filename, "w") as f:

            json.dump(report, f, indent=2)

        print(f"\n📋 BALANCE REPORT GENERATED: {report_filename}")

        print(f"🎯 Operation Status: {report['status']}")


async def main():
    """Execute comprehensive vault cryptocurrency balance check"""

    print("=" * 80)

    print("🏦 KoreNet Vault Cryptocurrency Balance Check - PRODUCTION MODE")

    print("=" * 80)

    balance_checker = VaultCryptoBalanceChecker()

    results = {}

    try:

        print(f"\n🔍 STEP 1: Checking Aggregated Vault Balances...")

        aggregated_balance = await balance_checker.get_aggregated_vault_balance()

        results["aggregated"] = aggregated_balance

        if aggregated_balance.get("success"):

            balance_checker.format_balance_summary(aggregated_balance)

        else:

            print(
                f"❌ Aggregated balance check failed: {aggregated_balance.get('error')}"
            )

        print(f"\n🔍 STEP 2: Checking Individual Vault Balances...")

        individual_balances = await balance_checker.get_individual_vault_balances()

        results["individual"] = individual_balances

        if individual_balances.get("success"):

            print(
                f"✅ Retrieved balances for {individual_balances.get('vault_count', 0)} individual vaults"
            )

        else:

            print(
                f"❌ Individual balance check failed: {individual_balances.get('error')}"
            )

        print(f"\n🔍 STEP 3: Checking Paired Wallet Balances...")

        paired_wallet_balances = await balance_checker.get_paired_wallet_balances()

        results["paired_wallets"] = paired_wallet_balances

        if paired_wallet_balances.get("success"):

            print(
                f"✅ Retrieved balances for {paired_wallet_balances.get('wallet_count', 0)} paired wallets"
            )

        else:

            print(
                f"❌ Paired wallet balance check failed: {paired_wallet_balances.get('error')}"
            )

        await balance_checker.generate_balance_report(results)

        if aggregated_balance.get("success"):

            total_value = aggregated_balance.get("total_usd_value", 0)

            vault_count = aggregated_balance.get("vault_count", 0)

            print(f"\n✅ VAULT BALANCE CHECK COMPLETE")

            print(f"💰 Total Portfolio Value: ${total_value:,.2f} USD")

            print(f"🏦 Active Vaults: {vault_count}")

            print(f"🔗 Paired Wallets: {paired_wallet_balances.get('wallet_count', 0)}")

        else:

            print(f"\n❌ VAULT BALANCE CHECK FAILED")

            print(f"🔍 Check API connectivity and authentication")

    except Exception as e:

        print(f"\n❌ CRITICAL ERROR: {e}")

        logger.error(f"Critical error in vault balance check: {e}")

        results["critical_error"] = str(e)

        await balance_checker.generate_balance_report(results)


if __name__ == "__main__":

    import asyncio

    asyncio.run(main())

    def __init__(self):

        self.operation_id = f"vault-balance-check-{int(datetime.now().timestamp())}"

        self.korenet_api_url = os.getenv(
            "KORENET_API_URL", "https://api.korenet.cloud/api"
        )

        if os.getenv("ENVIRONMENT") == "development":

            self.korenet_api_url = "https://api.korenet.cloud/api"

        self.korenet_token = os.getenv("KORENET_PROD_TOKEN")

        print(f"🏦 KoreNet Vault Cryptocurrency Balance Checker")

        print(f"📊 Operation ID: {self.operation_id}")

        print(f"🔗 API Endpoint: {self.korenet_api_url}")

        print(
            f"🔐 Authentication: {'✅ Token Available' if self.korenet_token else '❌ No Token'}"
        )

    async def get_aggregated_vault_balance(self) -> Dict[str, Any]:
        """Get aggregated balance across all vaults"""

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-balance-checker/v1.0",
        }

        try:

            balance_url = f"{self.korenet_api_url}/vault/aggregated-balance"

            print(f"🔍 Checking aggregated vault balances...")

            response = requests.get(balance_url, headers=headers, timeout=30)

            if response.status_code == 200:

                balance_data = response.json()

                print(f"✅ Successfully retrieved aggregated vault balances")

                balances = balance_data.get("balances", [])

                paired_wallets = balance_data.get("paired_wallet_balances", [])

                total_usd_value = balance_data.get("total_usd_value", 0)

                return {
                    "success": True,
                    "balances": balances,
                    "paired_wallets": paired_wallets,
                    "total_usd_value": total_usd_value,
                    "vault_count": balance_data.get("vault_count", 0),
                    "timestamp": datetime.now().isoformat(),
                }

            else:

                logger.error(
                    f"Aggregated balance check failed: {response.status_code} - {response.text}"
                )

                return {
                    "success": False,
                    "error": f"API request failed: {response.status_code}",
                }

        except Exception as e:

            logger.error(f"Error getting aggregated vault balance: {e}")

            return {"success": False, "error": str(e)}

    async def get_individual_vault_balances(
        self, vault_ids: List[str] = None
    ) -> Dict[str, Any]:
        """Get individual vault balances for specific vault IDs"""

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-balance-checker/v1.0",
        }

        individual_balances = {}

        if not vault_ids:

            try:

                vaults_url = f"{self.korenet_api_url}/vault/list"

                response = requests.get(vaults_url, headers=headers, timeout=30)

                if response.status_code == 200:

                    vaults_data = response.json()

                    vault_ids = [
                        vault.get("id") for vault in vaults_data.get("vaults", [])
                    ]

                else:

                    logger.warning(
                        f"Could not retrieve vault list: {response.status_code}"
                    )

                    return {"success": False, "error": "Could not retrieve vault list"}

            except Exception as e:

                logger.error(f"Error getting vault list: {e}")

                return {"success": False, "error": str(e)}

        print(f"🔍 Checking {len(vault_ids)} individual vault balances...")

        for vault_id in vault_ids:

            try:

                balance_url = f"{self.korenet_api_url}/vault/{vault_id}/balance"

                response = requests.get(balance_url, headers=headers, timeout=30)

                if response.status_code == 200:

                    vault_balance = response.json()

                    individual_balances[vault_id] = vault_balance

                    print(f"✅ Retrieved balance for vault {vault_id}")

                else:

                    logger.warning(
                        f"Failed to get balance for vault {vault_id}: {response.status_code}"
                    )

                    individual_balances[vault_id] = {
                        "error": f"Failed: {response.status_code}"
                    }

            except Exception as e:

                logger.error(f"Error getting balance for vault {vault_id}: {e}")

                individual_balances[vault_id] = {"error": str(e)}

        return {
            "success": True,
            "individual_balances": individual_balances,
            "vault_count": len(vault_ids),
            "timestamp": datetime.now().isoformat(),
        }

    async def get_paired_wallet_balances(self) -> Dict[str, Any]:
        """Get balances for paired external wallets"""

        headers = {
            "Authorization": f"Bearer {self.korenet_token}",
            "Content-Type": "application/json",
            "X-KoreNet-Client": "vault-balance-checker/v1.0",
        }

        try:

            paired_wallets_url = f"{self.korenet_api_url}/vault/paired-wallets"

            print(f"🔍 Checking paired wallet balances...")

            response = requests.get(paired_wallets_url, headers=headers, timeout=30)

            if response.status_code == 200:

                paired_data = response.json()

                print(f"✅ Successfully retrieved paired wallet balances")

                return {
                    "success": True,
                    "paired_wallets": paired_data.get("paired_wallets", []),
                    "total_paired_value": paired_data.get("total_usd_value", 0),
                    "wallet_count": len(paired_data.get("paired_wallets", [])),
                    "timestamp": datetime.now().isoformat(),
                }

            else:

                logger.error(
                    f"Paired wallet balance check failed: {response.status_code} - {response.text}"
                )

                return {
                    "success": False,
                    "error": f"API request failed: {response.status_code}",
                }

        except Exception as e:

            logger.error(f"Error getting paired wallet balances: {e}")

            return {"success": False, "error": str(e)}

    def format_balance_summary(self, aggregated_data: Dict[str, Any]) -> None:
        """Format and display comprehensive balance summary"""

        if not aggregated_data.get("success"):

            print(f"❌ Balance summary unavailable: {aggregated_data.get('error')}")

            return

        print(f"\n" + "=" * 80)

        print(f"💰 KORENET VAULT CRYPTOCURRENCY BALANCE SUMMARY")

        print(f"=" * 80)

        total_usd = aggregated_data.get("total_usd_value", 0)

        print(f"💵 Total Portfolio Value: ${total_usd:,.2f} USD")

        print(f"🏦 Active Vaults: {aggregated_data.get('vault_count', 0)}")

        balances = aggregated_data.get("balances", [])

        if balances:

            print(f"\n📊 CURRENCY BREAKDOWN:")

            print(f"-" * 60)

            sorted_balances = sorted(
                balances, key=lambda x: float(x.get("usd_value", 0)), reverse=True
            )

            for balance in sorted_balances:

                currency = balance.get("currency", "UNKNOWN")

                amount = float(balance.get("balance", 0))

                available = float(balance.get("available", 0))

                locked = float(balance.get("locked", 0))

                usd_value = float(balance.get("usd_value", 0))

                if currency in ["BTC"]:

                    amount_str = f"{amount:.8f} {currency}"

                    available_str = f"{available:.8f}"

                    locked_str = f"{locked:.8f}"

                elif currency in ["ETH"]:

                    amount_str = f"{amount:.6f} {currency}"

                    available_str = f"{available:.6f}"

                    locked_str = f"{locked:.6f}"

                elif currency in ["USDT", "USDC", "USD", "EUR", "ZAR"]:

                    amount_str = f"{amount:,.2f} {currency}"

                    available_str = f"{available:,.2f}"

                    locked_str = f"{locked:,.2f}"

                else:

                    amount_str = f"{amount:,.4f} {currency}"

                    available_str = f"{available:,.4f}"

                    locked_str = f"{locked:,.4f}"

                print(f"💎 {currency:>6}: {amount_str:>20} (${usd_value:>12,.2f})")

                print(f"    Available: {available_str:>15} | Locked: {locked_str:>15}")

                print()

        paired_wallets = aggregated_data.get("paired_wallets", [])

        if paired_wallets:

            print(f"🔗 PAIRED EXTERNAL WALLETS:")

            print(f"-" * 60)

            for wallet in paired_wallets:

                address = wallet.get("address", "Unknown")

                currency = wallet.get("currency", "Unknown")

                balance = float(wallet.get("balance", 0))

                usd_value = float(wallet.get("usd_value", 0))

                display_address = (
                    address[:10] + "..." + address[-10:]
                    if len(address) > 25
                    else address
                )

                print(f"🔗 {currency} Wallet: {display_address}")

                print(f"    Balance: {balance:.8f} {currency} (${usd_value:,.2f})")

                print()

    async def generate_balance_report(self, results: Dict[str, Any]) -> None:
        """Generate comprehensive balance report"""

        report = {
            "operation_id": self.operation_id,
            "timestamp": datetime.now().isoformat(),
            "operation_type": "VAULT_CRYPTO_BALANCE_CHECK",
            "blockchain_mode": "PRODUCTION",
            "summary": {
                "aggregated_balance_check": results.get("aggregated", {}).get(
                    "success", False
                ),
                "individual_balance_check": results.get("individual", {}).get(
                    "success", False
                ),
                "paired_wallet_check": results.get("paired_wallets", {}).get(
                    "success", False
                ),
                "total_usd_value": results.get("aggregated", {}).get(
                    "total_usd_value", 0
                ),
                "vault_count": results.get("aggregated", {}).get("vault_count", 0),
            },
            "details": {
                "aggregated_balances": results.get("aggregated", {}),
                "individual_balances": results.get("individual", {}),
                "paired_wallets": results.get("paired_wallets", {}),
                "api_connectivity": results.get("api_available", False),
            },
            "status": (
                "SUCCESS" if results.get("aggregated", {}).get("success") else "FAILED"
            ),
        }

        report_filename = f"vault_crypto_balance_report_{self.operation_id}.json"

        with open(report_filename, "w") as f:

            json.dump(report, f, indent=2)

        print(f"\n📋 BALANCE REPORT GENERATED: {report_filename}")

        print(f"🎯 Operation Status: {report['status']}")


async def main():
    """Execute comprehensive vault cryptocurrency balance check"""

    print("=" * 80)

    print("🏦 KoreNet Vault Cryptocurrency Balance Check - PRODUCTION MODE")

    print("=" * 80)

    balance_checker = VaultCryptoBalanceChecker()

    results = {}

    try:

        print(f"\n🔍 STEP 1: Checking Aggregated Vault Balances...")

        aggregated_balance = await balance_checker.get_aggregated_vault_balance()

        results["aggregated"] = aggregated_balance

        if aggregated_balance.get("success"):

            balance_checker.format_balance_summary(aggregated_balance)

        else:

            print(
                f"❌ Aggregated balance check failed: {aggregated_balance.get('error')}"
            )

        print(f"\n🔍 STEP 2: Checking Individual Vault Balances...")

        individual_balances = await balance_checker.get_individual_vault_balances()

        results["individual"] = individual_balances

        if individual_balances.get("success"):

            print(
                f"✅ Retrieved balances for {individual_balances.get('vault_count', 0)} individual vaults"
            )

        else:

            print(
                f"❌ Individual balance check failed: {individual_balances.get('error')}"
            )

        print(f"\n🔍 STEP 3: Checking Paired Wallet Balances...")

        paired_wallet_balances = await balance_checker.get_paired_wallet_balances()

        results["paired_wallets"] = paired_wallet_balances

        if paired_wallet_balances.get("success"):

            print(
                f"✅ Retrieved balances for {paired_wallet_balances.get('wallet_count', 0)} paired wallets"
            )

        else:

            print(
                f"❌ Paired wallet balance check failed: {paired_wallet_balances.get('error')}"
            )

        await balance_checker.generate_balance_report(results)

        if aggregated_balance.get("success"):

            total_value = aggregated_balance.get("total_usd_value", 0)

            vault_count = aggregated_balance.get("vault_count", 0)

            print(f"\n✅ VAULT BALANCE CHECK COMPLETE")

            print(f"💰 Total Portfolio Value: ${total_value:,.2f} USD")

            print(f"🏦 Active Vaults: {vault_count}")

            print(f"🔗 Paired Wallets: {paired_wallet_balances.get('wallet_count', 0)}")

        else:

            print(f"\n❌ VAULT BALANCE CHECK FAILED")

            print(f"🔍 Check API connectivity and authentication")

    except Exception as e:

        print(f"\n❌ CRITICAL ERROR: {e}")

        logger.error(f"Critical error in vault balance check: {e}")

        results["critical_error"] = str(e)

        await balance_checker.generate_balance_report(results)


if __name__ == "__main__":

    import asyncio

    asyncio.run(main())
