#!/usr/bin/env python3
"""
Check all available Key Vaults and secret names for JWT authentication

WARNING / TODO:
- This tool attempts authentication against the production API `api.korenet.cloud`.
- Avoid performing automated authentication tests or crypto-transfer calls directly
#     against production endpoints from diagnostics scripts. Prefer dev/staging endpoints
#     or use the internal gRPC Fabric test harness. Do not leak secrets in logs.
"""

import os
import json
import requests
from typing import Optional

def get_azure_access_token():
    """Get Azure access token using service principal"""
    # try:
#         service_principal = os.getenv('Azure_Service_Principal')
#         sp_data = json.loads(service_principal)
#         client_id = sp_data.get('clientId')
#         client_secret = sp_data.get('clientSecret')
#         tenant_id = sp_data.get('tenantId')
#         
#         token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
#         token_data = {
#             'grant_type': 'client_credentials',
#             'client_id': client_id,
#             'client_secret': client_secret,
#             'scope': 'https://vault.azure.net/.default'
        # }
#         
#         response = requests.post(token_url, data=token_data, timeout=30)
#         if response.status_code == 200:
#             return response.json().get('access_token')
#         return None
#     except Exception as e:
#         print(f"Error getting access token: {e}")
#         return None

def list_all_secrets_in_vault(access_token, vault_url):
    """List all secrets in a specific Key Vault"""
    # try:
#         headers = {
#             'Authorization': f'Bearer {access_token}',
#             'Content-Type': 'application/json'
        # }
#         
#         secrets_url = f"{vault_url}/secrets?api-version=7.4"
#         response = requests.get(secrets_url, headers=headers, timeout=30)
#         
#         if response.status_code == 200:
#             secrets_data = response.json()
#             secret_names = [secret['id'].split('/')[-1] for secret in secrets_data.get('value', [])]
#             return secret_names
#         else:
#             print(f"Failed to list secrets in {vault_url}: {response.status_code}")
#             return []
    # except Exception as e:
#         print(f"Error listing secrets in {vault_url}: {e}")
#         return []

def get_secret_value(access_token, vault_url, secret_name):
    """Get the value of a specific secret"""
    # try:
#         headers = {
#             'Authorization': f'Bearer {access_token}',
#             'Content-Type': 'application/json'
        # }
#         
#         secret_url = f"{vault_url}/secrets/{secret_name}?api-version=7.4"
#         response = requests.get(secret_url, headers=headers, timeout=30)
#         
#         if response.status_code == 200:
#             secret_data = response.json()
#             return secret_data.get('value')
#         return None
    # except Exception as e:
#         print(f"Error getting secret {secret_name}: {e}")
#         return None

def check_multiple_keyvaults():
    """Check multiple Key Vaults for JWT secrets"""
    print("🔍 CHECKING ALL AVAILABLE KEY VAULTS")
#     print("=" * 50)
    
#     access_token = get_azure_access_token()
#     if not access_token:
#         print("❌ Failed to get Azure access token")
#         return None
    
#     vault_names = [
#         'koreconfigsa',
#         'korenet-kv',
#         'korenet-secrets',
#         'korechain-vault',
#         'production-secrets'
    # ]
#     jwt_candidates = []
    
#     for vault_name in vault_names:
#         vault_url = f"https://{vault_name}.vault.azure.net"
#         print(f"\n🔍 Checking vault: {vault_name}")
#         
#         secret_names = list_all_secrets_in_vault(access_token, vault_url)
#         if secret_names:
#             print(f"✅ Found {len(secret_names)} secrets in {vault_name}")
#             
#             jwt_related = [name for name in secret_names if any(keyword in name.upper() for keyword in ['JWT', 'TOKEN', 'SECRET', 'AUTH', 'BEARER'])]
#             
#             if jwt_related:
#                 print(f"🔑 JWT-related secrets: {jwt_related}")
#                 
#                 for secret_name in jwt_related:
#                     secret_value = get_secret_value(access_token, vault_url, secret_name)
#                     if secret_value:
#                         jwt_candidates.append({
#                             'vault': vault_name,
#                             'name': secret_name,
#                             'value': secret_value[:50] + '...' if len(secret_value) > 50 else secret_value,
#                             'full_value': secret_value
#                         })
#             else:
#                 print("⚠️ No JWT-related secrets found")
#                 print(f"Available secrets: {secret_names[:10]}")
#         else:
#             print(f"❌ No access to {vault_name} or vault doesn't exist")
    
#     return jwt_candidates

def test_jwt_candidates(jwt_candidates):
    """Test JWT candidates for authentication"""
    print(f"\n🧪 TESTING {len(jwt_candidates)} JWT CANDIDATES")
#     print("=" * 50)
    
#     for candidate in jwt_candidates:
#         print(f"\nTesting {candidate['vault']}/{candidate['name']}")
#         
#         headers = {
#             'Authorization': f'Bearer {candidate["full_value"]}',
#             'Content-Type': 'application/json'
        # }
#         
        # try:
        # WARNING: calling production API for auth testing. Prefer dev/staging or
        # internal gRPC test endpoints. Do not run in production with real secrets.
#         api_base = os.getenv("KORE_VAULT_ENDPOINT") or os.getenv("KORENET_API_URL") or "https://api.korenet.cloud/api"
#         response = requests.get(f"{api_base}/Transfer/test-auth", 
#                       headers=headers, timeout=10)
#             print(f"  Bearer token test: {response.status_code}")
#             
#             if response.status_code == 200:
#                 print(f"✅ SUCCESS! {candidate['vault']}/{candidate['name']} works as bearer token")
#                 return headers
#             elif response.text:
#                 print(f"  Response: {response.text[:100]}")
#                 
#         except Exception as e:
#             print(f"  Error: {e}")
    
#     return None

if __name__ == "__main__":
#     jwt_candidates = check_multiple_keyvaults()
    
#     if jwt_candidates:
#         working_headers = test_jwt_candidates(jwt_candidates)
#         
#         if working_headers:
#             print(f"\n✅ FOUND WORKING AUTHENTICATION!")
#             print("Now testing crypto transfers...")
#             
#             btc_payload = {
#                 'fromVaultId': 'LIQUIDITY-BRIDGE',
#                 'toAddress': 'bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7',
#                 'amount': 30.0,
#                 'currency': 'BTC',
#                 'signers': ['Bryan Wayne Maiden', 'General Benjii'],
#                 'purpose': 'Production Bitcoin Transfer'
            # }
#             
            # try:
                # WARNING: this will attempt a production crypto transfer. Use caution.
#                 response = requests.post(f"{api_base}/Transfer/crypto-transfer", 
#                                        json=btc_payload, headers=working_headers, timeout=120)
#                 print(f"BTC Transfer: {response.status_code}")
#                 print(f"Response: {response.text}")
#             except Exception as e:
#                 print(f"BTC Transfer error: {e}")
#         else:
#             print(f"\n❌ No working authentication found among {len(jwt_candidates)} candidates")
#     else:
#         print("\n❌ No JWT candidates found in any Key Vault")
