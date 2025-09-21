#!/usr/bin/env python3
"""Execute comprehensive card resync via direct API calls using production JWT"""

import requests
import json
import uuid
from datetime import datetime, timezone
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def fetch_jwt_token_from_azure():
    """Fetch JWT token from koreconfigsa Azure Key Vault"""
    try:
        vault_name = "koreconfigsa"
        secret_name = "JWT-API-KEY"
        kv_url = f"https://{vault_name}.vault.azure.net"
        client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
        secret_value = client.get_secret(secret_name).value
        print(f"âœ… Retrieved JWT token from Azure Key Vault ({len(secret_value)} chars)")
        return secret_value
    except Exception as e:
        print(f"âŒ Failed to fetch JWT token: {e}")
        return None

def execute_direct_api_call(endpoint, payload, description):
    """Execute direct API call with production JWT"""
    print(f"\nðŸ”„ {description}")
    print(f"ðŸ“ Endpoint: {endpoint}")
    
    token = fetch_jwt_token_from_azure()
    if not token:
        return False
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Production-Mode": "true",
        "X-Disable-Simulation": "true",
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "fabric-prod-route-01",
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": "direct-api-production-execution"
    }
    
    print(f"ðŸ“¦ Payload: {json.dumps(payload, indent=2)}")
    
    try:
        api_endpoints = [
            f"https://api.korenet.cloud{endpoint}",
            f"https://4.236.240.87{endpoint}"
        ]
        
        for api_url in api_endpoints:
            try:
                print(f"ðŸ”— Trying: {api_url}")
                response = requests.post(
                    api_url,
                    headers=headers,
                    json=payload,
                    timeout=60,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                    verify=False
                )
                
                print(f"ðŸ“Š Status: {response.status_code}")
                if response.text:
                    try:
                        response_json = response.json()
                        print(f"ðŸ“„ Response: {json.dumps(response_json, indent=2)}")
                    except:
                        print(f"ðŸ“„ Response: {response.text}")
                
                if response.status_code == 200:
                    print(f"âœ… {description} - SUCCESS")
                    return True
                elif response.status_code in [400, 401, 404]:
                    print(f"âš ï¸ {description} - API Error: {response.status_code}")
                    continue
                else:
                    print(f"âš ï¸ {description} - Unexpected status: {response.status_code}")
                    continue
                    
            except requests.exceptions.RequestException as e:
                print(f"âŒ Connection failed to {api_url}: {e}")
                continue
        
        print(f"âŒ {description} - All endpoints failed")
        return False
        
    except Exception as e:
        print(f"âŒ {description} - Exception: {e}")
        return False

def execute_comprehensive_card_resync():
    """Execute comprehensive card resync operations via direct API calls"""
    print("ðŸš€ KoreNet Direct API Card Resync Execution")
    print("=" * 70)
    
    operations = []
    
    capitec_pairing = {
        "endpoint": "/api/transfer/pair-bank-account",
        "payload": {
            "vaultId": "KV-CAPITEC-ZAR-1M",
            "bankAccountId": "1053597150",
            "bankName": "Capitec Bank",
            "accountNumber": "1053597150",
            "accountHolder": "KoreNet Vault Custody",
            "swiftCode": "CABLZAJJ"
        },
        "description": "Capitec Card Pairing"
    }
    operations.append(capitec_pairing)
    
    card_loading = {
        "endpoint": "/api/KoreNow/process-payment",
        "payload": {
            "koreId": f"KORE-CARD-LOAD-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
            "amount": 1000000,
            "currency": "ZAR",
            "targetAccount": "1053597150",
            "reference": "1M ZAR card loading production",
            "accountHolder": "KoreNet Vault Custody",
            "bankName": "Capitec Bank",
            "swiftCode": "CABLZAJJ",
            "settlementMode": "T+0",
            "productionMode": True,
            "disableSimulation": True
        },
        "description": "1M ZAR Card Loading"
    }
    operations.append(card_loading)
    
    account_transfer = {
        "endpoint": "/api/transfer/nostro-transfer",
        "payload": {
            "sourceVaultId": "KV-MASTER-ZAR-500B",
            "destinationVaultId": "KV-CAPITEC-ZAR-1M",
            "amount": 1000000,
            "currency": "ZAR",
            "reference": "T+0 settlement transfer production",
            "signers": ["bryan-maiden"],
            "settlementMode": "T+0",
            "productionMode": True
        },
        "description": "1M ZAR Account Transfer with T+0 Settlement"
    }
    operations.append(account_transfer)
    
    vault_transfer = {
        "endpoint": "/api/transfer/vault-to-vault",
        "payload": {
            "fromVaultId": "KV-MASTER-ZAR-500B",
            "toVaultId": "KV-CAPITEC-ZAR-1M",
            "amount": 1000000,
            "currency": "ZAR",
            "signers": ["bryan-maiden"],
            "reference": "Vault-to-vault production transfer",
            "productionMode": True
        },
        "description": "Vault-to-Vault Transfer"
    }
    operations.append(vault_transfer)
    
    results = []
    for operation in operations:
        success = execute_direct_api_call(
            operation["endpoint"],
            operation["payload"],
            operation["description"]
        )
        results.append((operation["description"], success))
    
    print("\n" + "=" * 70)
    print("ðŸ“Š DIRECT API EXECUTION RESULTS")
    print("=" * 70)
    
    successful_operations = 0
    for description, success in results:
        status = "âœ… SUCCESS" if success else "âŒ FAILED"
        print(f"{description}: {status}")
        if success:
            successful_operations += 1
    
    print(f"\nðŸŽ¯ Overall Result: {successful_operations}/{len(results)} operations successful")
    
    if successful_operations > 0:
        print("âœ… Some operations executed successfully in production mode")
        print("ðŸ”„ Card resync operations partially completed")
    else:
        print("âŒ All operations failed - infrastructure may need attention")
        print("ðŸ’¡ Consider alternative execution methods or infrastructure fixes")
    
    return successful_operations > 0

if __name__ == "__main__":
    execute_comprehensive_card_resync()
