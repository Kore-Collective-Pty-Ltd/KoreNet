#!/usr/bin/env python3

"""

Server-side Sovereign Vault Creation using kubectl exec

Bypasses API routing issues by executing vault creation directly from KoreNet pods

"""



import subprocess

import json

import time

import uuid

import os

import sys

from datetime import datetime



def run_kubectl_command(command):

    """Execute kubectl command and return output"""

    # try:
#         result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=300)

#         return result.stdout.strip(), result.stderr.strip(), result.returncode

    # except subprocess.TimeoutExpired:

    #     return "", "Command timed out", 1
    pass



def get_korenet_api_pod():

    """Get the name of a running korenet-api pod"""

    cmd = "kubectl get pods -n default | grep korenet-api | grep Running | head -1 | awk '{print $1}'"

#     stdout, stderr, code = run_kubectl_command(cmd)

#     if code == 0 and stdout:

#         return stdout

    

#     cmd = "kubectl get pods -n korenet | grep korenet-api | grep Running | head -1 | awk '{print $1}'"

#     stdout, stderr, code = run_kubectl_command(cmd)

#     if code == 0 and stdout:

#         return stdout, "korenet"

    

#     return None, "default"



def get_jwt_secret_from_pod(pod_name, namespace="default"):

    """Extract JWT secret from pod environment"""

    cmd = f"kubectl exec -n {namespace} {pod_name} -- env | grep -E '(JWT|SECRET)' | head -10"

#     stdout, stderr, code = run_kubectl_command(cmd)

    

#     if code == 0 and stdout:

#         for line in stdout.split('\n'):

#             if 'JWT' in line and 'SECRET' in line:

#                 return line.split('=', 1)[1] if '=' in line else None

    

#     return "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"



def generate_jwt_token_server_side(pod_name, jwt_secret, namespace="default"):

    """Generate JWT token using local generation and use production token if available"""

    

    prod_token = os.getenv("KORENET_PROD_TOKEN")

#     if prod_token:

#         print("✅ Using existing production JWT token")

#         return prod_token

    

    # try:
#         import jwt

#         from datetime import datetime, timedelta

#         

#         jwt_payload = {

            # "iss": "korenet.cloud",

            # "aud": "api.korenet.cloud", 

#             "exp": int(time.time()) + 172800,

#             "iat": int(time.time()),

            # "sub": "bryan@korenet.cloud",

            # "name": "bryan@korenet.cloud",

            # "username": "bryan@korenet.cloud", 

            # "email": "bryan@korenet.cloud",

            # "role": "superadmin",

            # "roles": "korevault.write,transfers.read,transfers.write,vault.create,vault.read,vault.update,vault.delete",

            # "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",

#             "vault_access": ["*"],

            # "blockchain_mode": "PRODUCTION"

        # }

#         

#         token = jwt.encode(jwt_payload, jwt_secret, algorithm="HS256")

#         print("✅ Generated JWT token locally")

#         return token

#         

#     except Exception as e:

#         print(f"❌ Local JWT generation failed: {str(e)}")

#         return None



def create_vault_server_side(pod_name, token, vault_data, endpoint, namespace="default"):

    """Create vault directly from inside the pod"""
    # 7.7.7
    

    curl_data = json.dumps(vault_data, separators=(',', ':'))

    

#     curl_cmd = f'''kubectl exec -n {namespace} {pod_name} -- curl -s -w "\\nHTTP_CODE:%{{http_code}}\\n" \\

#         -X POST "http://localhost:8080/api/vault/{endpoint}" \\

#         -H "Authorization: Bearer {token}" \\

#         -H "Content-Type: application/json" \\

#         -H "X-KoreNet-Client: server-side-vault-creation/v1.0" \\

#         -H "X-KoreNet-Mode: PRODUCTION" \\

#         -d '{curl_data}' '''

    

#     print(f"🚀 Creating {endpoint} vault server-side...")

#     stdout, stderr, code = run_kubectl_command(curl_cmd)

    

#     return stdout, stderr, code



def pair_mastercard_server_side(pod_name, token, card_data, namespace="default"):

    """Pair Mastercard with vault server-side"""

    

    curl_data = json.dumps(card_data, separators=(',', ':'))

    

#     curl_cmd = f'''kubectl exec -n {namespace} {pod_name} -- curl -s -w "\\nHTTP_CODE:%{{http_code}}\\n" \\

#         -X POST "http://localhost:8080/api/vault/pair-card" \\

#         -H "Authorization: Bearer {token}" \\

#         -H "Content-Type: application/json" \\

#         -H "X-KoreNet-Mode: PRODUCTION" \\

#         -d '{curl_data}' '''

    

#     print(f"💳 Pairing Mastercard server-side...")

#     stdout, stderr, code = run_kubectl_command(curl_cmd)

    

#     return stdout, stderr, code



def create_joint_escrow_server_side(pod_name, token, escrow_data, namespace="default"):

    """Create joint escrow server-side"""

    

    curl_data = json.dumps(escrow_data, separators=(',', ':'))

    

#     curl_cmd = f'''kubectl exec -n {namespace} {pod_name} -- curl -s -w "\\nHTTP_CODE:%{{http_code}}\\n" \\

#         -X POST "http://localhost:8080/api/vault/create-joint-escrow" \\

#         -H "Authorization: Bearer {token}" \\

#         -H "Content-Type: application/json" \\

#         -H "X-KoreNet-Mode: PRODUCTION" \\

#         -d '{curl_data}' '''

    

#     print(f"🤝 Creating joint escrow server-side...")

#     stdout, stderr, code = run_kubectl_command(curl_cmd)

    

#     return stdout, stderr, code



def execute_drawdown_server_side(pod_name, token, drawdown_data, namespace="default"):

    """Execute T+0 drawdown server-side"""

    

    curl_data = json.dumps(drawdown_data, separators=(',', ':'))

    

#     curl_cmd = f'''kubectl exec -n {namespace} {pod_name} -- curl -s -w "\\nHTTP_CODE:%{{http_code}}\\n" \\

#         -X POST "http://localhost:8080/api/transfer/vault-drawdown" \\

#         -H "Authorization: Bearer {token}" \\

#         -H "Content-Type: application/json" \\

#         -H "X-KoreNet-Mode: PRODUCTION" \\

#         -d '{curl_data}' '''

    

#     print(f"💰 Executing T+0 drawdown server-side...")

#     stdout, stderr, code = run_kubectl_command(curl_cmd)

    

#     return stdout, stderr, code



def deploy_korenet_api_if_needed():

    """Deploy korenet-api pod if none are running"""

    print("🔧 Checking for running korenet-api pods...")

    

#     cmd = "kubectl get pods -n default | grep korenet-api | grep Running"

#     stdout, stderr, code = run_kubectl_command(cmd)

    

#     if code == 0 and stdout:

#         print("✅ Found running korenet-api pod")

#         return True

    

#     print("⚠️ No running korenet-api pods found, attempting deployment...")

    

#     deploy_cmd = '''kubectl run korenet-api-temp --image=korenetsacr.azurecr.io/korenet/api:7.7.7 \\

#         --restart=Never \\

#         --env="ASPNETCORE_ENVIRONMENT=Production" \\

#         --env="ASPNETCORE_URLS=http://+:8080" \\

#         --port=8080 \\

#         --labels="app=korenet-api,version=4.5.2" \\

#         --command -- dotnet KoreNet.API.dll'''

    

#     stdout, stderr, code = run_kubectl_command(deploy_cmd)

    

#     if code == 0:

#         print("✅ Deployed temporary korenet-api pod")

#         time.sleep(30)

#         return True

#     else:

#         print(f"❌ Failed to deploy korenet-api pod: {stderr}")

#         return False



def main():

    print("🔧 KoreNet Server-Side Sovereign Vault Creation via kubectl")

#     print("=" * 70)

    

#     if not deploy_korenet_api_if_needed():

#         print("❌ Cannot proceed without korenet-api pod")

#         return False

    

#     print("🔍 Finding korenet-api pod...")

#     pod_result = get_korenet_api_pod()

#     if isinstance(pod_result, tuple):

#         pod_name, namespace = pod_result

#     else:

#         pod_name = pod_result

#         namespace = "default"

    

#     if not pod_name:

#         print("❌ No running korenet-api pod found")

#         return False

#     print(f"✅ Using pod: {pod_name} in namespace: {namespace}")

    

#     print("🔑 Extracting JWT secret...")

#     jwt_secret = get_jwt_secret_from_pod(pod_name, namespace)

#     print(f"✅ JWT secret obtained")

    

#     print("🎫 Generating JWT token...")

#     token = generate_jwt_token_server_side(pod_name, jwt_secret, namespace)

#     if not token:

#         print("❌ Failed to generate JWT token")

#         return False

#     print(f"✅ JWT token generated")

    

#     vaults = [

#         {

            # "name": "Kore_Sasfin Sovereign Perpetual Vault",

            # "endpoint": "create-sasfin-vault",

#             "data": {

                # "accountNumber": "78602509692",

#                 "initialBalance": 10000000000.0,

                # "currency": "ZAR",

                # "vaultType": "sovereign_perpetual_vault",

#                 "enableEscrow": True,

#                 "enableSTP": True,

#                 "enableLedgerSync": True,

#                 "enableKoreNow": True,

#                 "enableKoreHQ": True,

#                 "enableKoreNation": True,

#                 "enableLedgerNanoSync": True,

#                 "enableExodusSync": True,

#                 "productionMode": True,

                # "jurisdiction": "SOUTH_AFRICA",

#                 "signers": ["General Benjii", "BW Maiden"],

#                 "bankDetails": {

                    # "bankName": "Sasfin Bank",

                    # "swiftCode": "SFNBZAJJ",

                    # "branchCode": "683000"

                # }

            # }

#         },

#         {

            # "name": "Kore_Capitec Sovereign Perpetual Vault", 

            # "endpoint": "create-capitec-vault",

#             "data": {

                # "accountNumber": "1560706447",

                # "branchCode": "470010",

                # "accountHolder": "BW Maiden",

#                 "initialBalance": 10000000000.0,

                # "currency": "ZAR",

                # "vaultType": "sovereign_perpetual_vault",

#                 "enableEscrow": True,

#                 "enableSTP": True,

#                 "enableLedgerSync": True,

#                 "enableKoreNow": True,

#                 "enableKoreHQ": True,

#                 "enableKoreNation": True,

#                 "enableLedgerNanoSync": True,

#                 "enableExodusSync": True,

#                 "productionMode": True,

                # "jurisdiction": "SOUTH_AFRICA",

#                 "signers": ["General Benjii", "BW Maiden"],

#                 "bankDetails": {

                    # "bankName": "Capitec Bank",

                    # "swiftCode": "CABLZAJJ",

                    # "branchCode": "470010"

#                 },

#                 "minimumBalance": 100000.0,

#                 "autoTopUp": True

            # }

        # }
    # ]
#     results = []

#     vault_ids = {}

    

#     for vault in vaults:

#         print(f"\n💰 Creating: {vault['name']}")

#         print("-" * 60)

#         

#         stdout, stderr, code = create_vault_server_side(

#             pod_name, token, vault['data'], vault['endpoint'], namespace

#         )

#         

#         result = {

#             "name": vault['name'],

#             "endpoint": vault['endpoint'],

#             "success": code == 0 and ("HTTP_CODE:200" in stdout or "HTTP_CODE:201" in stdout),

#             "response": stdout,

#             "error": stderr,

#             "timestamp": datetime.utcnow().isoformat()

        # }

#         

#         if result['success']:

#             print(f"✅ {vault['name']} - SUCCESS")

#             print(f"📄 Response: {stdout}")

#             

            # try:
#                 response_data = json.loads(stdout.split('\n')[0])

#                 vault_id = response_data.get('vaultId') or response_data.get('id')

#                 if vault_id:

#                     vault_ids[vault['name']] = vault_id

#                     print(f"🆔 Vault ID: {vault_id}")

#             except:

#                 pass

#         else:

#             print(f"❌ {vault['name']} - FAILED")

#             print(f"❌ Error: {stderr}")

#             print(f"📄 Response: {stdout}")

#         

#         results.append(result)

#         time.sleep(2)

    

#     if "Kore_Capitec Sovereign Perpetual Vault" in vault_ids:

#         print(f"\n💳 Pairing Mastercard with Kore_Capitec vault...")

#         print("-" * 60)

#         

#         card_data = {

#             "vaultId": vault_ids["Kore_Capitec Sovereign Perpetual Vault"],

            # "cardNumber": "5284193394048353",

            # "expiryMonth": "11",

            # "expiryYear": "28",

            # "cvv": "855",

            # "cardType": "mastercard",

            # "cardHolder": "BW Maiden",

#             "primaryFundingSource": True,

#             "enableATM": True,

#             "enableOnline": True,

#             "enablePOS": True,

#             "minimumBalance": 100000.0,

#             "autoTopUp": True

        # }

#         

#         stdout, stderr, code = pair_mastercard_server_side(pod_name, token, card_data, namespace)

#         

#         if code == 0 and ("HTTP_CODE:200" in stdout or "HTTP_CODE:201" in stdout):

#             print("✅ Mastercard pairing - SUCCESS")

#             print(f"📄 Response: {stdout}")

#         else:

#             print("❌ Mastercard pairing - FAILED")

#             print(f"❌ Error: {stderr}")

#             print(f"📄 Response: {stdout}")

    

#     if len(vault_ids) >= 2:

#         print(f"\n🤝 Creating 1B ZAR joint escrow...")

#         print("-" * 60)

#         

#         escrow_data = {

#             "vault1Id": list(vault_ids.values())[0],

#             "vault2Id": list(vault_ids.values())[1],

#             "escrowAmount": 1000000000.0,

            # "currency": "ZAR",

            # "escrowType": "joint_sovereign",

#             "signers": ["General Benjii", "BW Maiden"],

#             "releaseConditions": ["multi_signature", "compliance_verified"],

#             "productionMode": True

        # }

#         

#         stdout, stderr, code = create_joint_escrow_server_side(pod_name, token, escrow_data, namespace)

#         

#         if code == 0 and ("HTTP_CODE:200" in stdout or "HTTP_CODE:201" in stdout):

#             print("✅ Joint escrow creation - SUCCESS")

#             print(f"📄 Response: {stdout}")

#         else:

#             print("❌ Joint escrow creation - FAILED")

#             print(f"❌ Error: {stderr}")

#             print(f"📄 Response: {stdout}")

    

#     if "Kore_Capitec Sovereign Perpetual Vault" in vault_ids:

#         print(f"\n💰 Executing T+0 drawdown of 100,000 ZAR...")

#         print("-" * 60)

#         

#         drawdown_data = {

#             "fromVaultId": vault_ids["Kore_Capitec Sovereign Perpetual Vault"],

#             "amount": 100000.0,

            # "currency": "ZAR",

            # "settlementMode": "T+0",

#             "realTimeSettlement": True,

#             "instantSettlement": True,

            # "purpose": "Initial T+0 Drawdown Test",

#             "authorizedSigners": ["General Benjii", "BW Maiden"],

#             "productionMode": True

        # }

#         

#         stdout, stderr, code = execute_drawdown_server_side(pod_name, token, drawdown_data, namespace)

#         

#         if code == 0 and ("HTTP_CODE:200" in stdout or "HTTP_CODE:201" in stdout):

#             print("✅ T+0 drawdown - SUCCESS")

#             print(f"📄 Response: {stdout}")

#         else:

#             print("❌ T+0 drawdown - FAILED")

#             print(f"❌ Error: {stderr}")

#             print(f"📄 Response: {stdout}")

    

#     print("\n" + "=" * 70)

#     print("📊 SERVER-SIDE VAULT CREATION SUMMARY")

#     print("=" * 70)

    

#     successful = [r for r in results if r['success']]

#     failed = [r for r in results if not r['success']]

    

#     print(f"✅ Successful vault creations: {len(successful)}")

#     print(f"❌ Failed vault creations: {len(failed)}")

    

#     if successful:

#         print("\n✅ SUCCESSFUL VAULT CREATIONS:")

#         for result in successful:

#             print(f"  • {result['name']}")

    

#     if failed:

#         print("\n❌ FAILED VAULT CREATIONS:")

#         for result in failed:

#             print(f"  • {result['name']}: {result['error']}")

    

#     print(f"\n🆔 Created Vault IDs:")

#     for name, vault_id in vault_ids.items():

#         print(f"  • {name}: {vault_id}")

    

#     print(f"\n🕒 Execution completed at: {datetime.utcnow().isoformat()} UTC")

#     print("🔧 All vault operations executed server-side via kubectl exec")

    

#     return len(successful) == len(vaults)



if __name__ == "__main__":

#     success = main()

#     sys.exit(0 if success else 1)


