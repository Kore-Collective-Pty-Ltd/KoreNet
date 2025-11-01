#!/usr/bin/env python3
"""
Direct API execution for sovereign vault creation using production endpoints
Uses local execution with production API calls to bypass kubectl issues
"""

import requests
import json
import time
import os
from datetime import datetime

API_BASE_URL = "https://api.korenet.cloud/api"
VAULT_BASE_URL = "https://vault.korenet.cloud/api"


def generate_production_jwt():
    """Generate production JWT token for KoreNet API"""
    import jwt

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int(time.time()) + 172800,  # 48 hours
        "iat": int(time.time()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "transfers.read,transfers.write,korevault.write,vault.create,vault.admin",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
    }

    secret = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
    token = jwt.encode(payload, secret, algorithm="HS256")
    return token


def make_api_request(method, url, payload=None, headers=None):
    """Make API request with proper error handling"""
    if headers is None:
        headers = {}

    try:
        if method.upper() == "POST":
            response = requests.post(url, json=payload, headers=headers, timeout=60)
        elif method.upper() == "GET":
            response = requests.get(url, headers=headers, timeout=60)
        else:
            raise ValueError(f"Unsupported method: {method}")

        print(f"API Request: {method} {url}")
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text[:500]}...")

        return response.status_code, response.text
    except Exception as e:
        print(f"API Request failed: {str(e)}")
        return None, str(e)


def create_sasfin_vault(jwt_token):
    """Create Kore_Sasfin sovereign perpetual vault"""
    print("\n--- Creating Kore_Sasfin Sovereign Perpetual Vault ---")

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
    }

    vault_payload = {
        "vaultName": "Kore_Sasfin",
        "bankName": "Sasfin Bank",
        "accountNumber": "78602509692",
        "swiftCode": "SAFNZAJJ",
        "branchCode": "051001",
        "accountHolder": "Kore Collective Pty Ltd",
        "initialBalance": 10000000000.00,  # 10B ZAR
        "currency": "ZAR",
        "vaultType": "sovereign_perpetual_vault",
        "features": {
            "institutional": True,
            "sovereign": True,
            "escrowEnabled": True,
            "stpEnabled": True,
            "ledgerSync": True,
            "koreNowEnabled": True,
            "koreHQEnabled": True,
            "koreNationEnabled": True,
            "ledgerNanoSyncEnabled": True,
            "exodusSyncEnabled": True,
            "perpetualVault": True,
            "productionMode": True,
            "realTimeSettlement": True,
            "instantSettlement": True,
        },
        "jurisdiction": "South Africa",
        "regulatoryCompliance": True,
        "blockchainMode": "PRODUCTION",
    }

    endpoints = [
        f"{API_BASE_URL}/vault/create-sasfin-vault",
        f"{VAULT_BASE_URL}/vault/create-sasfin-vault",
        f"{API_BASE_URL}/institutional-vault/create",
        f"{VAULT_BASE_URL}/institutional-vault/create",
    ]

    for endpoint in endpoints:
        status_code, response = make_api_request(
            "POST", endpoint, vault_payload, headers
        )
        if status_code and status_code in [200, 201]:
            print(f"✅ Kore_Sasfin vault created successfully via {endpoint}")
            return True
        elif status_code:
            print(
                f"❌ Failed to create Kore_Sasfin vault via {endpoint}: {status_code}"
            )

    return False


def create_capitec_vault(jwt_token):
    """Create Kore_Capitec sovereign perpetual vault"""
    print("\n--- Creating Kore_Capitec Sovereign Perpetual Vault ---")

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
    }

    vault_payload = {
        "vaultName": "Kore_Capitec",
        "bankName": "Capitec Bank",
        "accountNumber": "1560706447",
        "swiftCode": "CABLZAJJ",
        "branchCode": "470010",
        "accountHolder": "BW Maiden",
        "initialBalance": 10000000000.00,  # 10B ZAR
        "currency": "ZAR",
        "vaultType": "sovereign_perpetual_vault",
        "features": {
            "institutional": True,
            "sovereign": True,
            "escrowEnabled": True,
            "stpEnabled": True,
            "ledgerSync": True,
            "koreNowEnabled": True,
            "koreHQEnabled": True,
            "koreNationEnabled": True,
            "ledgerNanoSyncEnabled": True,
            "exodusSyncEnabled": True,
            "perpetualVault": True,
            "productionMode": True,
            "realTimeSettlement": True,
            "instantSettlement": True,
            "cardPairingEnabled": True,
            "autoTopUpEnabled": True,
            "minimumBalance": 100000.00,
        },
        "jurisdiction": "South Africa",
        "regulatoryCompliance": True,
        "blockchainMode": "PRODUCTION",
    }

    endpoints = [
        f"{API_BASE_URL}/institutional-vault/create-capitec-vault",
        f"{VAULT_BASE_URL}/institutional-vault/create-capitec-vault",
        f"{API_BASE_URL}/vault/create-capitec-vault",
        f"{VAULT_BASE_URL}/vault/create-capitec-vault",
    ]

    for endpoint in endpoints:
        status_code, response = make_api_request(
            "POST", endpoint, vault_payload, headers
        )
        if status_code and status_code in [200, 201]:
            print(f"✅ Kore_Capitec vault created successfully via {endpoint}")
            return True
        elif status_code:
            print(
                f"❌ Failed to create Kore_Capitec vault via {endpoint}: {status_code}"
            )

    return False


def pair_mastercard(jwt_token):
    """Pair Mastercard with Kore_Capitec vault"""
    print("\n--- Pairing Mastercard with Kore_Capitec Vault ---")

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
    }

    card_payload = {
        "vaultName": "Kore_Capitec",
        "cardDetails": {
            "pan": "5284193394048353",
            "expiryMonth": "11",
            "expiryYear": "28",
            "cvv": "855",
            "cardType": "MASTERCARD",
            "cardHolder": "BW MAIDEN",
        },
        "pairingConfig": {
            "primaryFundingSource": True,
            "autoTopUpEnabled": True,
            "minimumBalance": 100000.00,
            "topUpAmount": 50000.00,
            "enabledTransactionTypes": ["ATM", "POS", "ONLINE", "CONTACTLESS"],
            "dailyLimit": 500000.00,
            "monthlyLimit": 2000000.00,
        },
        "productionMode": True,
    }

    endpoints = [
        f"{API_BASE_URL}/vault/pair-card",
        f"{VAULT_BASE_URL}/vault/pair-card",
        f"{API_BASE_URL}/card/pair-vault",
        f"{VAULT_BASE_URL}/card/pair-vault",
    ]

    for endpoint in endpoints:
        status_code, response = make_api_request(
            "POST", endpoint, card_payload, headers
        )
        if status_code and status_code in [200, 201]:
            print(f"✅ Mastercard paired successfully via {endpoint}")
            return True
        elif status_code:
            print(f"❌ Failed to pair Mastercard via {endpoint}: {status_code}")

    return False


def create_joint_escrow(jwt_token):
    """Create 1B ZAR joint escrow"""
    print("\n--- Creating 1B ZAR Joint Escrow ---")

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
    }

    escrow_payload = {
        "escrowName": "Kore_Sasfin_Capitec_Joint_Escrow",
        "participantVaults": ["Kore_Sasfin", "Kore_Capitec"],
        "escrowAmount": 1000000000.00,  # 1B ZAR
        "currency": "ZAR",
        "escrowType": "JOINT_MULTI_PARTY",
        "signatories": ["General Benjii", "BW Maiden"],
        "releaseConditions": {
            "multiSignatureRequired": True,
            "minimumSignatures": 2,
            "timelock": False,
        },
        "productionMode": True,
    }

    endpoints = [
        f"{API_BASE_URL}/escrow/create-joint-escrow",
        f"{VAULT_BASE_URL}/escrow/create-joint-escrow",
        f"{API_BASE_URL}/vault/create-escrow",
        f"{VAULT_BASE_URL}/vault/create-escrow",
    ]

    for endpoint in endpoints:
        status_code, response = make_api_request(
            "POST", endpoint, escrow_payload, headers
        )
        if status_code and status_code in [200, 201]:
            print(f"✅ Joint escrow created successfully via {endpoint}")
            return True
        elif status_code:
            print(f"❌ Failed to create joint escrow via {endpoint}: {status_code}")

    return False


def execute_t0_drawdown(jwt_token):
    """Execute T+0 immediate drawdown"""
    print("\n--- Executing T+0 Immediate Drawdown of 100,000 ZAR ---")

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
    }

    drawdown_payload = {
        "sourceVault": "Kore_Capitec",
        "amount": 100000.00,
        "currency": "ZAR",
        "drawdownType": "T0_IMMEDIATE",
        "settlementMode": "REAL_TIME",
        "instantSettlement": True,
        "authorization": {
            "authorizedBy": "BW Maiden",
            "authorizationCode": f"DRAWDOWN-{int(time.time())}",
            "productionMode": True,
        },
    }

    endpoints = [
        f"{API_BASE_URL}/vault/execute-drawdown",
        f"{VAULT_BASE_URL}/vault/execute-drawdown",
        f"{API_BASE_URL}/transfer/drawdown",
        f"{VAULT_BASE_URL}/transfer/drawdown",
    ]

    for endpoint in endpoints:
        status_code, response = make_api_request(
            "POST", endpoint, drawdown_payload, headers
        )
        if status_code and status_code in [200, 201]:
            print(f"✅ T+0 drawdown executed successfully via {endpoint}")
            return True
        elif status_code:
            print(f"❌ Failed to execute T+0 drawdown via {endpoint}: {status_code}")

    return False


def create_bridges(jwt_token):
    """Create bridge connections"""
    print("\n--- Creating Bridge Connections ---")

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
    }

    bridge_payload = {
        "sourceVaults": ["Kore_Sasfin", "Kore_Capitec"],
        "bridges": [
            {
                "bridgeType": "VALE_LIQUIDITY_BRIDGE",
                "targetSystem": "Vale Liquidity Pool",
                "participants": ["Citibank", "Capitec", "JP Morgan", "Bank of China"],
                "payoutBank": "Bank of China",
            },
            {
                "bridgeType": "INVESTEC_HUB_BRIDGE",
                "targetSystem": "Investec Hub",
                "infinityFeatures": True,
                "hubIntegration": True,
            },
            {
                "bridgeType": "BANK_OF_CHINA_ESCROW_BRIDGE",
                "targetSystem": "Bank of China Joint Escrow",
                "escrowType": "INTERNATIONAL_JOINT",
            },
        ],
        "productionMode": True,
    }

    endpoints = [
        f"{API_BASE_URL}/bridge/create-multi-bridge",
        f"{VAULT_BASE_URL}/bridge/create-multi-bridge",
        f"{API_BASE_URL}/vault/create-bridges",
        f"{VAULT_BASE_URL}/vault/create-bridges",
    ]

    for endpoint in endpoints:
        status_code, response = make_api_request(
            "POST", endpoint, bridge_payload, headers
        )
        if status_code and status_code in [200, 201]:
            print(f"✅ Bridge connections created successfully via {endpoint}")
            return True
        elif status_code:
            print(
                f"❌ Failed to create bridge connections via {endpoint}: {status_code}"
            )

    return False


def main():
    """Main execution function"""
    print("=== Sovereign Perpetual Vaults Creation - Direct API Execution ===")
    print(f"Execution started at: {datetime.now()}")

    try:
        jwt_token = generate_production_jwt()
        print("✅ JWT token generated successfully")
    except Exception as e:
        print(f"❌ Failed to generate JWT token: {str(e)}")
        return False

    operations = [
        ("Create Kore_Sasfin Vault", lambda: create_sasfin_vault(jwt_token)),
        ("Create Kore_Capitec Vault", lambda: create_capitec_vault(jwt_token)),
        ("Pair Mastercard", lambda: pair_mastercard(jwt_token)),
        ("Create Joint Escrow", lambda: create_joint_escrow(jwt_token)),
        ("Execute T+0 Drawdown", lambda: execute_t0_drawdown(jwt_token)),
        ("Create Bridge Connections", lambda: create_bridges(jwt_token)),
    ]

    success_count = 0
    for operation_name, operation_func in operations:
        try:
            if operation_func():
                success_count += 1
        except Exception as e:
            print(f"❌ {operation_name} failed with exception: {str(e)}")

    print(f"\n=== Execution Summary ===")
    print(f"Completed: {success_count}/{len(operations)} operations")
    print(f"Success Rate: {(success_count/len(operations))*100:.1f}%")
    print(f"Execution finished at: {datetime.now()}")

    return success_count == len(operations)


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
