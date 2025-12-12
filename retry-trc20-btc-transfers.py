#!/usr/bin/env python3

"""

Retry TRC20 USDT and Bitcoin Transfers

Executes the original transfers requested by Bryan using existing validator infrastructure

"""


import requests

import json

import time

import os

from datetime import datetime

import os


TRANSFERS = [
    {
        "type": "USDT_TRC20",
        "amount": 1000,
        "currency": "USDT",
        "network": "tron",
        "to_address": "TAxS8rphbqN8GDDvETFkdzXGbrKe79kjFZ",
        "from_vault": "KCSA_PRODUCTION_VAULT",
        "description": "1000 USDT TRC20 from production FRP validator to wallet",
    },
    {
        "type": "BITCOIN",
        "amount": 2,
        "currency": "BTC",
        "network": "bitcoin",
        "to_address": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        "from_vault": "KCSA_PRODUCTION_VAULT",
        "description": "2 BTC from production and vault KCSA",
    },
]


BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")

if BASE_URL.endswith("/api") or BASE_URL.endswith("/api/"):

    BASE_URL = BASE_URL.rsplit("/api", 1)[0]

if os.getenv("ENVIRONMENT") == "development":

    BASE_URL = "https://api.korenet.cloud"


def execute_tron_validator_transfer(transfer):
    """Execute TRC20 USDT transfer using TronValidatorService"""

    print(f"🔄 Executing TRC20 USDT Transfer")

    print(f"   Amount: {transfer['amount']} {transfer['currency']}")

    print(f"   To Address: {transfer['to_address']}")

    print(f"   Network: {transfer['network']}")

    try:

        payload = {
            "network": "tron",
            "currency": "usdt",
            "toAddress": transfer["to_address"],
            "amount": transfer["amount"],
            "fromVaultId": "12345678-1234-5678-9abc-123456789012",  # KCSA vault
            "useProduction": True,
            "blockchainMode": "PRODUCTION",
        }

        response = requests.post(
            f"{BASE_URL}/api/validator/execute-transaction",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:

            result = response.json()

            if result.get("success"):

                print(f"✅ TRC20 Transfer Successful")

                print(f"   Transaction Hash: {result.get('transactionHash')}")

                print(f"   Network: {result.get('network')}")

                print(f"   Status: {result.get('status')}")

                return result

            else:

                print(f"❌ TRC20 Transfer Failed: {result.get('error')}")

                return None

        else:

            print(f"❌ TRC20 API Error: HTTP {response.status_code}")

            print(f"   Response: {response.text}")

            return None

    except Exception as e:

        print(f"❌ TRC20 Transfer Exception: {str(e)}")

        return None


def execute_bitcoin_validator_transfer(transfer):
    """Execute Bitcoin transfer using Bitcoin validator infrastructure"""

    print(f"🔄 Executing Bitcoin Transfer")

    print(f"   Amount: {transfer['amount']} {transfer['currency']}")

    print(f"   To Address: {transfer['to_address']}")

    print(f"   Network: {transfer['network']}")

    try:

        payload = {
            "network": "bitcoin",
            "currency": "btc",
            "toAddress": transfer["to_address"],
            "amount": transfer["amount"],
            "fromVaultId": "12345678-1234-5678-9abc-123456789012",  # KCSA vault
            "useProduction": True,
            "blockchainMode": "PRODUCTION",
        }

        response = requests.post(
            f"{BASE_URL}/api/validator/execute-transaction",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:

            result = response.json()

            if result.get("success"):

                print(f"✅ Bitcoin Transfer Successful")

                print(f"   Transaction Hash: {result.get('transactionHash')}")

                print(f"   Network: {result.get('network')}")

                print(f"   Status: {result.get('status')}")

                return result

            else:

                print(f"❌ Bitcoin Transfer Failed: {result.get('error')}")

                return None

        else:

            print(f"❌ Bitcoin API Error: HTTP {response.status_code}")

            print(f"   Response: {response.text}")

            return None

    except Exception as e:

        print(f"❌ Bitcoin Transfer Exception: {str(e)}")

        return None


def execute_legacy_crypto_transfer(transfer):
    """Fallback to legacy crypto transfer endpoint"""

    print(f"🔄 Executing Legacy Crypto Transfer")

    print(f"   Type: {transfer['type']}")

    print(f"   Amount: {transfer['amount']} {transfer['currency']}")

    try:

        payload = {
            "currency": transfer["currency"].lower(),
            "amount": transfer["amount"],
            "toAddress": transfer["to_address"],
            "fromVaultId": "12345678-1234-5678-9abc-123456789012",
            "network": transfer["network"],
            "useProductionMode": True,
        }

        response = requests.post(
            f"{BASE_URL}/api/transfer/crypto-transfer-legacy",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:

            result = response.json()

            print(f"✅ Legacy Transfer Successful")

            print(f"   Transaction Hash: {result.get('transactionHash')}")

            print(f"   Status: {result.get('status')}")

            return result

        else:

            print(f"❌ Legacy Transfer Error: HTTP {response.status_code}")

            return None

    except Exception as e:

        print(f"❌ Legacy Transfer Exception: {str(e)}")

        return None


def check_validator_health():
    """Check if validators are healthy before executing transfers"""

    print("🔍 Checking Validator Health")

    print("=" * 40)

    try:

        response = requests.get(f"{BASE_URL}/api/validator/health", timeout=10)

        if response.status_code == 200:

            health = response.json()

            print(f"✅ Validator Health Check Passed")

            print(f"   Total Validators: {health.get('totalValidators', 'Unknown')}")

            print(
                f"   Healthy Validators: {health.get('healthyValidators', 'Unknown')}"
            )

            print(f"   Tron Validator: {health.get('tronValidator', 'Unknown')}")

            print(f"   Bitcoin Validator: {health.get('bitcoinValidator', 'Unknown')}")

            return True

        else:

            print(f"❌ Validator Health Check Failed: HTTP {response.status_code}")

            return False

    except Exception as e:

        print(f"❌ Validator Health Check Exception: {str(e)}")

        return False


def main():
    """Main function to retry TRC20 and Bitcoin transfers"""

    print("🚀 KoreNet TRC20 and Bitcoin Transfer Retry System")

    print("=" * 60)

    print("Retrying original transfers requested by Bryan")

    print("=" * 60)

    if not check_validator_health():

        print("⚠️ Validator health check failed, proceeding with caution...")

    results = []

    for i, transfer in enumerate(TRANSFERS, 1):

        print(f"\n📋 Transfer {i}/{len(TRANSFERS)}: {transfer['description']}")

        print("=" * 50)

        result = None

        if transfer["type"] == "USDT_TRC20":

            result = execute_tron_validator_transfer(transfer)

        elif transfer["type"] == "BITCOIN":

            result = execute_bitcoin_validator_transfer(transfer)

        if not result:

            print("🔄 Trying legacy transfer endpoint...")

            result = execute_legacy_crypto_transfer(transfer)

        if result:

            results.append(
                {
                    "transfer": transfer,
                    "result": result,
                    "status": "SUCCESS",
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        else:

            results.append(
                {
                    "transfer": transfer,
                    "result": None,
                    "status": "FAILED",
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        if i < len(TRANSFERS):

            print("⏳ Waiting 3 seconds before next transfer...")

            time.sleep(3)

    print("\n📈 Transfer Retry Summary")

    print("=" * 50)

    successful = [r for r in results if r["status"] == "SUCCESS"]

    failed = [r for r in results if r["status"] == "FAILED"]

    print(f"✅ Successful Transfers: {len(successful)}")

    print(f"❌ Failed Transfers: {len(failed)}")

    if successful:

        print(f"\n🎯 Successful Transfer Details:")

        for result in successful:

            transfer = result["transfer"]

            tx_hash = result["result"].get("transactionHash", "N/A")

            print(
                f"   • {transfer['amount']} {transfer['currency']} to {transfer['to_address']}"
            )

            print(f"     Transaction Hash: {tx_hash}")

            print(f"     Network: {transfer['network']}")

            print(f"     Status: {result['status']}")

            print()

    if failed:

        print(f"\n❌ Failed Transfer Details:")

        for result in failed:

            transfer = result["transfer"]

            print(
                f"   • {transfer['amount']} {transfer['currency']} to {transfer['to_address']}"
            )

            print(f"     Network: {transfer['network']}")

            print(f"     Status: FAILED")

            print()

    print(f"🏁 Transfer Retry Complete!")

    print(f"   Timestamp: {datetime.utcnow().isoformat()}Z")

    print(f"   Total Processed: {len(results)}")

    print(
        f"   Success Rate: {len(successful)}/{len(results)} ({len(successful)/len(results)*100:.1f}%)"
    )


if __name__ == "__main__":

    main()

#!/usr/bin/env python3

"""

Retry TRC20 USDT and Bitcoin Transfers

Executes the original transfers requested by Bryan using existing validator infrastructure

"""


import requests

import json

import time

from datetime import datetime


TRANSFERS = [
    {
        "type": "USDT_TRC20",
        "amount": 1000,
        "currency": "USDT",
        "network": "tron",
        "to_address": "TAxS8rphbqN8GDDvETFkdzXGbrKe79kjFZ",
        "from_vault": "KCSA_PRODUCTION_VAULT",
        "description": "1000 USDT TRC20 from production FRP validator to wallet",
    },
    {
        "type": "BITCOIN",
        "amount": 2,
        "currency": "BTC",
        "network": "bitcoin",
        "to_address": "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh",
        "from_vault": "KCSA_PRODUCTION_VAULT",
        "description": "2 BTC from production and vault KCSA",
    },
]


import os

BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")

if BASE_URL.endswith("/api") or BASE_URL.endswith("/api/"):

    BASE_URL = BASE_URL.rsplit("/api", 1)[0]

if os.getenv("ENVIRONMENT") == "development":

    BASE_URL = "https://api.korenet.cloud"


def execute_tron_validator_transfer(transfer):
    """Execute TRC20 USDT transfer using TronValidatorService"""

    print(f"🔄 Executing TRC20 USDT Transfer")

    print(f"   Amount: {transfer['amount']} {transfer['currency']}")

    print(f"   To Address: {transfer['to_address']}")

    print(f"   Network: {transfer['network']}")

    try:

        payload = {
            "network": "tron",
            "currency": "usdt",
            "toAddress": transfer["to_address"],
            "amount": transfer["amount"],
            "fromVaultId": "12345678-1234-5678-9abc-123456789012",  # KCSA vault
            "useProduction": True,
            "blockchainMode": "PRODUCTION",
        }

        response = requests.post(
            f"{BASE_URL}/api/validator/execute-transaction",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:

            result = response.json()

            if result.get("success"):

                print(f"✅ TRC20 Transfer Successful")

                print(f"   Transaction Hash: {result.get('transactionHash')}")

                print(f"   Network: {result.get('network')}")

                print(f"   Status: {result.get('status')}")

                return result

            else:

                print(f"❌ TRC20 Transfer Failed: {result.get('error')}")

                return None

        else:

            print(f"❌ TRC20 API Error: HTTP {response.status_code}")

            print(f"   Response: {response.text}")

            return None

    except Exception as e:

        print(f"❌ TRC20 Transfer Exception: {str(e)}")

        return None


def execute_bitcoin_validator_transfer(transfer):
    """Execute Bitcoin transfer using Bitcoin validator infrastructure"""

    print(f"🔄 Executing Bitcoin Transfer")

    print(f"   Amount: {transfer['amount']} {transfer['currency']}")

    print(f"   To Address: {transfer['to_address']}")

    print(f"   Network: {transfer['network']}")

    try:

        payload = {
            "network": "bitcoin",
            "currency": "btc",
            "toAddress": transfer["to_address"],
            "amount": transfer["amount"],
            "fromVaultId": "12345678-1234-5678-9abc-123456789012",  # KCSA vault
            "useProduction": True,
            "blockchainMode": "PRODUCTION",
        }

        response = requests.post(
            f"{BASE_URL}/api/validator/execute-transaction",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:

            result = response.json()

            if result.get("success"):

                print(f"✅ Bitcoin Transfer Successful")

                print(f"   Transaction Hash: {result.get('transactionHash')}")

                print(f"   Network: {result.get('network')}")

                print(f"   Status: {result.get('status')}")

                return result

            else:

                print(f"❌ Bitcoin Transfer Failed: {result.get('error')}")

                return None

        else:

            print(f"❌ Bitcoin API Error: HTTP {response.status_code}")

            print(f"   Response: {response.text}")

            return None

    except Exception as e:

        print(f"❌ Bitcoin Transfer Exception: {str(e)}")

        return None


def execute_legacy_crypto_transfer(transfer):
    """Fallback to legacy crypto transfer endpoint"""

    print(f"🔄 Executing Legacy Crypto Transfer")

    print(f"   Type: {transfer['type']}")

    print(f"   Amount: {transfer['amount']} {transfer['currency']}")

    try:

        payload = {
            "currency": transfer["currency"].lower(),
            "amount": transfer["amount"],
            "toAddress": transfer["to_address"],
            "fromVaultId": "12345678-1234-5678-9abc-123456789012",
            "network": transfer["network"],
            "useProductionMode": True,
        }

        response = requests.post(
            f"{BASE_URL}/api/transfer/crypto-transfer-legacy",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )

        if response.status_code == 200:

            result = response.json()

            print(f"✅ Legacy Transfer Successful")

            print(f"   Transaction Hash: {result.get('transactionHash')}")

            print(f"   Status: {result.get('status')}")

            return result

        else:

            print(f"❌ Legacy Transfer Error: HTTP {response.status_code}")

            return None

    except Exception as e:

        print(f"❌ Legacy Transfer Exception: {str(e)}")

        return None


def check_validator_health():
    """Check if validators are healthy before executing transfers"""

    print("🔍 Checking Validator Health")

    print("=" * 40)

    try:

        response = requests.get(f"{BASE_URL}/api/validator/health", timeout=10)

        if response.status_code == 200:

            health = response.json()

            print(f"✅ Validator Health Check Passed")

            print(f"   Total Validators: {health.get('totalValidators', 'Unknown')}")

            print(
                f"   Healthy Validators: {health.get('healthyValidators', 'Unknown')}"
            )

            print(f"   Tron Validator: {health.get('tronValidator', 'Unknown')}")

            print(f"   Bitcoin Validator: {health.get('bitcoinValidator', 'Unknown')}")

            return True

        else:

            print(f"❌ Validator Health Check Failed: HTTP {response.status_code}")

            return False

    except Exception as e:

        print(f"❌ Validator Health Check Exception: {str(e)}")

        return False


def main():
    """Main function to retry TRC20 and Bitcoin transfers"""

    print("🚀 KoreNet TRC20 and Bitcoin Transfer Retry System")

    print("=" * 60)

    print("Retrying original transfers requested by Bryan")

    print("=" * 60)

    if not check_validator_health():

        print("⚠️ Validator health check failed, proceeding with caution...")

    results = []

    for i, transfer in enumerate(TRANSFERS, 1):

        print(f"\n📋 Transfer {i}/{len(TRANSFERS)}: {transfer['description']}")

        print("=" * 50)

        result = None

        if transfer["type"] == "USDT_TRC20":

            result = execute_tron_validator_transfer(transfer)

        elif transfer["type"] == "BITCOIN":

            result = execute_bitcoin_validator_transfer(transfer)

        if not result:

            print("🔄 Trying legacy transfer endpoint...")

            result = execute_legacy_crypto_transfer(transfer)

        if result:

            results.append(
                {
                    "transfer": transfer,
                    "result": result,
                    "status": "SUCCESS",
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        else:

            results.append(
                {
                    "transfer": transfer,
                    "result": None,
                    "status": "FAILED",
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        if i < len(TRANSFERS):

            print("⏳ Waiting 3 seconds before next transfer...")

            time.sleep(3)

    print("\n📈 Transfer Retry Summary")

    print("=" * 50)

    successful = [r for r in results if r["status"] == "SUCCESS"]

    failed = [r for r in results if r["status"] == "FAILED"]

    print(f"✅ Successful Transfers: {len(successful)}")

    print(f"❌ Failed Transfers: {len(failed)}")

    if successful:

        print(f"\n🎯 Successful Transfer Details:")

        for result in successful:

            transfer = result["transfer"]

            tx_hash = result["result"].get("transactionHash", "N/A")

            print(
                f"   • {transfer['amount']} {transfer['currency']} to {transfer['to_address']}"
            )

            print(f"     Transaction Hash: {tx_hash}")

            print(f"     Network: {transfer['network']}")

            print(f"     Status: {result['status']}")

            print()

    if failed:

        print(f"\n❌ Failed Transfer Details:")

        for result in failed:

            transfer = result["transfer"]

            print(
                f"   • {transfer['amount']} {transfer['currency']} to {transfer['to_address']}"
            )

            print(f"     Network: {transfer['network']}")

            print(f"     Status: FAILED")

            print()

    print(f"🏁 Transfer Retry Complete!")

    print(f"   Timestamp: {datetime.utcnow().isoformat()}Z")

    print(f"   Total Processed: {len(results)}")

    print(
        f"   Success Rate: {len(successful)}/{len(results)} ({len(successful)/len(results)*100:.1f}%)"
    )


if __name__ == "__main__":

    main()
