#!/usr/bin/env python3
"""
Server-side Sovereign Vault Creation using kubectl exec
Bypasses API routing issues by executing vault creation directly from KoreNet pods
"""

import subprocess
import json
import time
import uuid
from datetime import datetime
import os


def run_kubectl_command(command):
    """Execute kubectl command and return output"""
    try:
        result = subprocess.run(
            command, shell=True, capture_output=True, text=True, timeout=300
        )
        return result.stdout.strip(), result.stderr.strip(), result.returncode
    except subprocess.TimeoutExpired:
        return "", "Command timed out", 1


def get_korenet_api_pod():
    """Get the name of a running korenet-api pod"""
    cmd = "kubectl get pods -n default | grep korenet-api | grep Running | head -1 | awk '{print $1}'"
    stdout, stderr, code = run_kubectl_command(cmd)
    if code == 0 and stdout:
        return stdout
    return None


def generate_jwt_token_server_side(pod_name):
    """Generate JWT token using server-side Python inside the pod"""
    jwt_payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int(time.time()) + 172800,  # 48 hours
        "iat": int(time.time()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "transfers.read,transfers.write,korevault.write",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION",
    }

    jwt_script = f"""
import jwt
import json
import time
from datetime import datetime, timedelta

payload = {json.dumps(jwt_payload)}
secret = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"

token = jwt.encode(payload, secret, algorithm="HS256")
print(token)
"""

    cmd = f'kubectl exec {pod_name} -- python3 -c "{jwt_script}"'
    stdout, stderr, code = run_kubectl_command(cmd)

    if code == 0 and stdout:
        return stdout.strip()
    else:
        print(f"JWT generation failed: {stderr}")
        return None


def create_sasfin_vault_server_side(pod_name, jwt_token):
    """Create Kore_Sasfin sovereign perpetual vault"""
    print("Creating Kore_Sasfin sovereign perpetual vault...")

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

    vault_script = f"""
import requests
import json
import sys

url = "http://localhost:80/api/vault/create-sasfin-vault"
headers = {{
    "Authorization": "Bearer {jwt_token}",
    "Content-Type": "application/json"
}}
payload = {json.dumps(vault_payload)}

try:
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    print(f"Status Code: {{response.status_code}}")
    print(f"Response: {{response.text}}")
    
    if response.status_code == 200 or response.status_code == 201:
        result = response.json()
        print(f"SUCCESS: Kore_Sasfin vault created with ID: {{result.get('vaultId', 'Unknown')}}")
        sys.exit(0)
    else:
        print(f"FAILED: {{response.status_code}} - {{response.text}}")
        sys.exit(1)
except Exception as e:
    print(f"ERROR: {{str(e)}}")
    sys.exit(1)
"""

    cmd = f'kubectl exec {pod_name} -- python3 -c "{vault_script}"'
    stdout, stderr, code = run_kubectl_command(cmd)

    print(f"Sasfin vault creation output: {stdout}")
    if stderr:
        print(f"Sasfin vault creation errors: {stderr}")

    return code == 0


def create_capitec_vault_server_side(pod_name, jwt_token):
    """Create Kore_Capitec sovereign perpetual vault"""
    print("Creating Kore_Capitec sovereign perpetual vault...")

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
            "minimumBalance": 100000.00,  # 100K ZAR minimum
        },
        "jurisdiction": "South Africa",
        "regulatoryCompliance": True,
        "blockchainMode": "PRODUCTION",
    }

    vault_script = f"""
import requests
import json
import sys

url = "http://localhost:80/api/institutional-vault/create-capitec-vault"
headers = {{
    "Authorization": "Bearer {jwt_token}",
    "Content-Type": "application/json"
}}
payload = {json.dumps(vault_payload)}

try:
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    print(f"Status Code: {{response.status_code}}")
    print(f"Response: {{response.text}}")
    
    if response.status_code == 200 or response.status_code == 201:
        result = response.json()
        print(f"SUCCESS: Kore_Capitec vault created with ID: {{result.get('vaultId', 'Unknown')}}")
        sys.exit(0)
    else:
        print(f"FAILED: {{response.status_code}} - {{response.text}}")
        sys.exit(1)
except Exception as e:
    print(f"ERROR: {{str(e)}}")
    sys.exit(1)
"""

    cmd = f'kubectl exec {pod_name} -- python3 -c "{vault_script}"'
    stdout, stderr, code = run_kubectl_command(cmd)

    print(f"Capitec vault creation output: {stdout}")
    if stderr:
        print(f"Capitec vault creation errors: {stderr}")

    return code == 0


def pair_mastercard_with_vault(pod_name, jwt_token):
    """Pair Mastercard with Kore_Capitec vault"""
    print("Pairing Mastercard with Kore_Capitec vault...")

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

    card_script = f"""
import requests
import json
import sys

url = "http://localhost:80/api/vault/pair-card"
headers = {{
    "Authorization": "Bearer {jwt_token}",
    "Content-Type": "application/json"
}}
payload = {json.dumps(card_payload)}

try:
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    print(f"Status Code: {{response.status_code}}")
    print(f"Response: {{response.text}}")
    
    if response.status_code == 200 or response.status_code == 201:
        result = response.json()
        print(f"SUCCESS: Mastercard paired with vault")
        sys.exit(0)
    else:
        print(f"FAILED: {{response.status_code}} - {{response.text}}")
        sys.exit(1)
except Exception as e:
    print(f"ERROR: {{str(e)}}")
    sys.exit(1)
"""

    cmd = f'kubectl exec {pod_name} -- python3 -c "{card_script}"'
    stdout, stderr, code = run_kubectl_command(cmd)

    print(f"Card pairing output: {stdout}")
    if stderr:
        print(f"Card pairing errors: {stderr}")

    return code == 0


def create_joint_escrow(pod_name, jwt_token):
    """Create 1B ZAR joint escrow between vaults"""
    print("Creating 1B ZAR joint escrow between vaults...")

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

    escrow_script = f"""
import requests
import json
import sys

url = "http://localhost:80/api/escrow/create-joint-escrow"
headers = {{
    "Authorization": "Bearer {jwt_token}",
    "Content-Type": "application/json"
}}
payload = {json.dumps(escrow_payload)}

try:
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    print(f"Status Code: {{response.status_code}}")
    print(f"Response: {{response.text}}")
    
    if response.status_code == 200 or response.status_code == 201:
        result = response.json()
        print(f"SUCCESS: Joint escrow created with ID: {{result.get('escrowId', 'Unknown')}}")
        sys.exit(0)
    else:
        print(f"FAILED: {{response.status_code}} - {{response.text}}")
        sys.exit(1)
except Exception as e:
    print(f"ERROR: {{str(e)}}")
    sys.exit(1)
"""

    cmd = f'kubectl exec {pod_name} -- python3 -c "{escrow_script}"'
    stdout, stderr, code = run_kubectl_command(cmd)

    print(f"Joint escrow creation output: {stdout}")
    if stderr:
        print(f"Joint escrow creation errors: {stderr}")

    return code == 0


def execute_t0_drawdown(pod_name, jwt_token):
    """Execute T+0 immediate drawdown of 100K ZAR"""
    print("Executing T+0 immediate drawdown of 100,000 ZAR...")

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

    drawdown_script = f"""
import requests
import json
import sys

url = "http://localhost:80/api/vault/execute-drawdown"
headers = {{
    "Authorization": "Bearer {jwt_token}",
    "Content-Type": "application/json"
}}
payload = {json.dumps(drawdown_payload)}

try:
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    print(f"Status Code: {{response.status_code}}")
    print(f"Response: {{response.text}}")
    
    if response.status_code == 200 or response.status_code == 201:
        result = response.json()
        print(f"SUCCESS: T+0 drawdown executed with transaction ID: {{result.get('transactionId', 'Unknown')}}")
        sys.exit(0)
    else:
        print(f"FAILED: {{response.status_code}} - {{response.text}}")
        sys.exit(1)
except Exception as e:
    print(f"ERROR: {{str(e)}}")
    sys.exit(1)
"""

    cmd = f'kubectl exec {pod_name} -- python3 -c "{drawdown_script}"'
    stdout, stderr, code = run_kubectl_command(cmd)

    print(f"T+0 drawdown output: {stdout}")
    if stderr:
        print(f"T+0 drawdown errors: {stderr}")

    return code == 0


def create_bridge_connections(pod_name, jwt_token):
    """Create bridge connections to Vale, Investec, and Bank of China"""
    print("Creating bridge connections...")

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

    bridge_script = f"""
import requests
import json
import sys

url = "http://localhost:80/api/bridge/create-multi-bridge"
headers = {{
    "Authorization": "Bearer {jwt_token}",
    "Content-Type": "application/json"
}}
payload = {json.dumps(bridge_payload)}

try:
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    print(f"Status Code: {{response.status_code}}")
    print(f"Response: {{response.text}}")
    
    if response.status_code == 200 or response.status_code == 201:
        result = response.json()
        print(f"SUCCESS: Bridge connections created")
        sys.exit(0)
    else:
        print(f"FAILED: {{response.status_code}} - {{response.text}}")
        sys.exit(1)
except Exception as e:
    print(f"ERROR: {{str(e)}}")
    sys.exit(1)
"""

    cmd = f'kubectl exec {pod_name} -- python3 -c "{bridge_script}"'
    stdout, stderr, code = run_kubectl_command(cmd)

    print(f"Bridge creation output: {stdout}")
    if stderr:
        print(f"Bridge creation errors: {stderr}")

    return code == 0


def main():
    """Main execution function"""
    print("=== Sovereign Perpetual Vaults Creation - Server-Side Execution ===")
    print(f"Execution started at: {datetime.now()}")

    pod_name = get_korenet_api_pod()
    if not pod_name:
        print("ERROR: No running korenet-api pod found")
        return False

    print(f"Using pod: {pod_name}")

    jwt_token = generate_jwt_token_server_side(pod_name)
    if not jwt_token:
        print("ERROR: Failed to generate JWT token")
        return False

    print("JWT token generated successfully")

    success_count = 0
    total_operations = 6

    operations = [
        (
            "Create Kore_Sasfin Vault",
            lambda: create_sasfin_vault_server_side(pod_name, jwt_token),
        ),
        (
            "Create Kore_Capitec Vault",
            lambda: create_capitec_vault_server_side(pod_name, jwt_token),
        ),
        (
            "Pair Mastercard with Vault",
            lambda: pair_mastercard_with_vault(pod_name, jwt_token),
        ),
        ("Create Joint Escrow", lambda: create_joint_escrow(pod_name, jwt_token)),
        ("Execute T+0 Drawdown", lambda: execute_t0_drawdown(pod_name, jwt_token)),
        (
            "Create Bridge Connections",
            lambda: create_bridge_connections(pod_name, jwt_token),
        ),
    ]

    for operation_name, operation_func in operations:
        print(f"\n--- {operation_name} ---")
        try:
            if operation_func():
                print(f"✅ {operation_name} completed successfully")
                success_count += 1
            else:
                print(f"❌ {operation_name} failed")
        except Exception as e:
            print(f"❌ {operation_name} failed with exception: {str(e)}")

    print(f"\n=== Execution Summary ===")
    print(f"Completed: {success_count}/{total_operations} operations")
    print(f"Success Rate: {(success_count/total_operations)*100:.1f}%")
    print(f"Execution finished at: {datetime.now()}")

    if success_count == total_operations:
        print("🎉 All sovereign perpetual vault operations completed successfully!")
        return True
    else:
        print("⚠️  Some operations failed. Check logs above for details.")
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
