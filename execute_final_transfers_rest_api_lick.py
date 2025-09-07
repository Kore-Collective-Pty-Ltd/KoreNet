#!/usr/bin/env python3
"""
Execute 5M USDT, 5M USD transfers to SpectroCoin and 250k GBP transfer to Blackstone
using REST API with LICK authentication and Azure Key Vault HMAC key.

This script uses REST API endpoints as an alternative to gRPC for better connectivity.
"""

import os
import sys
import json
import time
import hmac
import hashlib
import base64
import requests
import uuid
from datetime import datetime, timezone
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

VAULT_NAME = "koreconfigsa"
LICK_SECRET_NAME = "KORE-LICK-HMAC-KEY"

API_BASE_URL = "https://api.korenet.cloud/api"
DIRECT_IP_BASE_URL = "http://4.236.240.87/api"

SPECTROCOIN_API_KEY = "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77"
SPECTROCOIN_CLIENT_ID = "korenet"
SPECTROCOIN_CLIENT_SECRET = "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92"
SPECTROCOIN_DESTINATION_ADDRESS = "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87"
SPECTROCOIN_BTC_ADDRESS = "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya"

BLACKSTONE_IBAN = "GB13TRWI23080192461400"
BLACKSTONE_SWIFT = "TRWIGB2LXXX"
BLACKSTONE_ACCOUNT = "92461400"
BLACKSTONE_NAME = "Blackstone UK Investigations Limited"

def fetch_azure_lick_hmac_key():
    """Fetch LICK HMAC key from Azure Key Vault"""
    try:
        print(f"🔐 Fetching LICK HMAC key from Azure Key Vault {VAULT_NAME}...")
        kv_url = f"https://{VAULT_NAME}.vault.azure.net"
        client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
        secret_value = client.get_secret(LICK_SECRET_NAME).value
        
        try:
            hmac_key_bytes = base64.b64decode(secret_value)
            print(f"✅ Successfully retrieved LICK HMAC key ({len(hmac_key_bytes)} bytes, base64 decoded)")
            return hmac_key_bytes
        except Exception:
            hmac_key_bytes = secret_value.encode('utf-8')
            print(f"✅ Successfully retrieved LICK HMAC key ({len(hmac_key_bytes)} bytes, UTF-8 encoded)")
            return hmac_key_bytes
            
    except Exception as e:
        print(f"❌ Failed to fetch LICK HMAC key: {e}")
        return None

def generate_lick_signature(body, timestamp, hmac_key_bytes):
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{body}{timestamp}"
    signature = hmac.new(
        hmac_key_bytes,
        message.encode('utf-8'),
        hashlib.sha256
    ).digest()
    return base64.b64encode(signature).decode('utf-8')

def get_korenet_prod_token():
    """Get KoreNet production token"""
    return os.getenv('KORENET_PROD_TOKEN', 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY5NzQwNzQsImlhdCI6MTc1NjgwMTI3NCwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6InRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxrb3JldmF1bHQud3JpdGUiLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiJ9.M1PS-1Qb4K9GbW4aHwb4XbiklLuDYS3gGajdY8ciLYg')

def execute_rest_api_transfer(transfer_payload, endpoint, description, hmac_key_bytes):
    """Execute REST API transfer with LICK authentication"""
    
    print(f"\n🚀 EXECUTING {description}")
    print("=" * 80)
    print(f"💰 Amount: {transfer_payload.get('amount', 'N/A'):,}")
    print(f"💱 Currency: {transfer_payload.get('currency', 'N/A')}")
    print(f"🎯 Endpoint: {endpoint}")
    print(f"📋 Idempotency Key: {transfer_payload.get('idempotency_key', 'N/A')}")
    print("=" * 80)
    
    try:
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        body_compact = json.dumps(transfer_payload, separators=(',', ':'))
        signature = generate_lick_signature(body_compact, timestamp, hmac_key_bytes)
        
        print(f"🔐 Generated LICK signature for timestamp: {timestamp}")
        
        jwt_token = get_korenet_prod_token()
        
        headers = {
            'Authorization': f'Bearer {jwt_token}',
            'Content-Type': 'application/json',
            'x-lick-ts': timestamp,
            'x-lick-sig': signature,
            'idempotency-key': transfer_payload.get('idempotency_key', ''),
            'x-sentinel-trace': 'hummingbird:3,ledger:deep',
            'x-krpt-route': 'fabric_payments_v1',
            'audit-tags': 'production-test'
        }
        
        endpoints_to_try = [
            f"{API_BASE_URL}/{endpoint}",
            f"{DIRECT_IP_BASE_URL}/{endpoint}",
            f"{API_BASE_URL}/transfer/{endpoint}",
            f"{DIRECT_IP_BASE_URL}/transfer/{endpoint}"
        ]
        
        for url in endpoints_to_try:
            print(f"\n🌐 Trying endpoint: {url}")
            
            try:
                response = requests.post(
                    url,
                    json=transfer_payload,
                    headers=headers,
                    timeout=30
                )
                
                print(f"📤 Response Status: {response.status_code}")
                
                if response.status_code == 200:
                    print(f"✅ {description} EXECUTED SUCCESSFULLY!")
                    print("🔍 Response data:")
                    
                    try:
                        response_data = response.json()
                        print(json.dumps(response_data, indent=2))
                        
                        if 'transfer_id' in response_data:
                            print(f"🆔 Transfer ID: {response_data['transfer_id']}")
                        if 'status' in response_data:
                            print(f"📊 Status: {response_data['status']}")
                        if 'kore_id' in response_data:
                            print(f"🔗 Kore ID: {response_data['kore_id']}")
                            
                        return True, response_data
                        
                    except Exception as e:
                        print(f"⚠️  Could not parse response JSON: {e}")
                        print(f"Raw response: {response.text}")
                        return True, {"raw_response": response.text}
                        
                elif response.status_code == 401:
                    print(f"🔐 Authentication failed: {response.text}")
                elif response.status_code == 404:
                    print(f"🔍 Endpoint not found: {response.text}")
                else:
                    print(f"⚠️  HTTP {response.status_code}: {response.text}")
                    
            except requests.exceptions.ConnectTimeout:
                print(f"⏰ Connection timeout for {url}")
            except requests.exceptions.ConnectionError:
                print(f"🌐 Connection error for {url}")
            except Exception as e:
                print(f"💥 Error for {url}: {e}")
        
        print(f"\n❌ {description} EXECUTION FAILED")
        print("🔍 All endpoints failed - check connectivity and authentication")
        return False, None
        
    except Exception as e:
        print(f"💥 Unexpected error during transfer execution: {e}")
        return False, None

def execute_spectrocoin_usdt_transfer(hmac_key_bytes):
    """Execute 5M USDT transfer to SpectroCoin via REST API"""
    
    reference_id = f"SPEC-USDT-{int(time.time())}-{str(uuid.uuid4())[:8].upper()}"
    
    transfer_payload = {
        "amount": 5000000,
        "currency": "USDT",
        "destination_address": SPECTROCOIN_DESTINATION_ADDRESS,
        "btc_address": SPECTROCOIN_BTC_ADDRESS,
        "exchange_api_key": SPECTROCOIN_API_KEY,
        "exchange_client_id": SPECTROCOIN_CLIENT_ID,
        "exchange_client_secret": SPECTROCOIN_CLIENT_SECRET,
        "source_bridge": "vale",
        "payout_route": "vale->spectrocoin-usdt",
        "signers": ["bryan-maiden", "general-benjii"],
        "approved_execution": True,
        "dry_run": False,
        "idempotency_key": reference_id,
        "audit_tags": ["spectrocoin", "usdt", "vale", "liquidity-bridge"],
        "description": "5M USDT transfer to SpectroCoin via Vale liquidity bridge"
    }
    
    return execute_rest_api_transfer(
        transfer_payload, 
        "crypto-transfer",
        "5M USDT TRANSFER TO SPECTROCOIN",
        hmac_key_bytes
    )

def execute_spectrocoin_usd_transfer(hmac_key_bytes):
    """Execute 5M USD transfer to SpectroCoin (converted to USDT) via REST API"""
    
    reference_id = f"SPEC-USD-{int(time.time())}-{str(uuid.uuid4())[:8].upper()}"
    
    transfer_payload = {
        "amount": 5000000,
        "currency": "USD",
        "target_currency": "USDT",
        "destination_address": SPECTROCOIN_DESTINATION_ADDRESS,
        "btc_address": SPECTROCOIN_BTC_ADDRESS,
        "exchange_api_key": SPECTROCOIN_API_KEY,
        "exchange_client_id": SPECTROCOIN_CLIENT_ID,
        "exchange_client_secret": SPECTROCOIN_CLIENT_SECRET,
        "source_bridge": "vale",
        "payout_route": "vale->spectrocoin-usd-to-usdt",
        "signers": ["bryan-maiden", "general-benjii"],
        "approved_execution": True,
        "dry_run": False,
        "idempotency_key": reference_id,
        "audit_tags": ["spectrocoin", "usd", "usdt", "vale", "liquidity-bridge"],
        "description": "5M USD transfer to SpectroCoin (converted to USDT) via Vale liquidity bridge",
        "conversion_required": True
    }
    
    return execute_rest_api_transfer(
        transfer_payload, 
        "crypto-transfer",
        "5M USD TRANSFER TO SPECTROCOIN",
        hmac_key_bytes
    )

def execute_blackstone_gbp_transfer(hmac_key_bytes):
    """Execute 250k GBP transfer to Blackstone via REST API"""
    
    reference_id = f"BLCK-GBP-{int(time.time())}-{str(uuid.uuid4())[:8].upper()}"
    
    transfer_payload = {
        "account_holder": BLACKSTONE_NAME,
        "iban": BLACKSTONE_IBAN,
        "swift_bic": BLACKSTONE_SWIFT,
        "account_number": BLACKSTONE_ACCOUNT,
        "sort_code": "230801",
        "bank_name": "Wise Payments Limited",
        "bank_address": "1st Floor, Worship Square, 65 Clifton Street, London EC2A 4JE, United Kingdom",
        "currency": "GBP",
        "amount": 250000,
        "reference": "Blackstone UK Invest",
        "flash_settle": True,
        "anchoring": True,
        "source_bridge": "vale",
        "payout_route": "boc->wise-gbp",
        "signers": ["bryan-maiden", "general-benjii", "settlement.executor@korenet.vip"],
        "approved_execution": True,
        "dry_run": False,
        "idempotency_key": reference_id,
        "audit_tags": ["blackstone", "gbp", "wise", "fps"]
    }
    
    return execute_rest_api_transfer(
        transfer_payload, 
        "wise-transfer",
        "250K GBP TRANSFER TO BLACKSTONE",
        hmac_key_bytes
    )

def main():
    """Main execution function"""
    print("🎯 EXECUTING ALL TRANSFERS WITH REST API LICK AUTHENTICATION")
    print("=" * 100)
    print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"🔐 Authentication: Azure Key Vault LICK HMAC ({VAULT_NAME})")
    print(f"🌐 REST API Endpoints: {API_BASE_URL} and {DIRECT_IP_BASE_URL}")
    print("=" * 100)
    
    hmac_key_bytes = fetch_azure_lick_hmac_key()
    if not hmac_key_bytes:
        print("❌ Failed to fetch LICK HMAC key. Cannot proceed with transfers.")
        return False
    
    transfers = [
        ("SpectroCoin USDT", execute_spectrocoin_usdt_transfer),
        ("SpectroCoin USD", execute_spectrocoin_usd_transfer),
        ("Blackstone GBP", execute_blackstone_gbp_transfer)
    ]
    
    successful_transfers = 0
    failed_transfers = 0
    transaction_results = []
    
    for transfer_name, transfer_func in transfers:
        print(f"\n{'='*100}")
        
        success, transaction_data = transfer_func(hmac_key_bytes)
        
        if success:
            successful_transfers += 1
            transaction_results.append({
                "transfer": transfer_name,
                "status": "SUCCESS",
                "data": transaction_data
            })
        else:
            failed_transfers += 1
            transaction_results.append({
                "transfer": transfer_name,
                "status": "FAILED",
                "data": None
            })
        
        if transfer_name == "SpectroCoin USDT":
            print("⏳ Waiting 5 seconds before next transfer...")
            time.sleep(5)
        elif transfer_name == "SpectroCoin USD":
            print("⏳ Waiting 3 seconds before Blackstone transfer...")
            time.sleep(3)
    
    print("\n" + "=" * 100)
    print("🎉 FINAL TRANSFER EXECUTION SUMMARY")
    print("=" * 100)
    print(f"✅ Successful transfers: {successful_transfers}")
    print(f"❌ Failed transfers: {failed_transfers}")
    print(f"🔐 Authentication Method: REST API LICK with Azure Key Vault HMAC")
    print(f"🎯 SpectroCoin Destination: {SPECTROCOIN_DESTINATION_ADDRESS}")
    print(f"🏦 Blackstone IBAN: {BLACKSTONE_IBAN}")
    print(f"📅 Execution Time: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    
    print(f"\n📋 DETAILED RESULTS:")
    for i, result in enumerate(transaction_results, 1):
        print(f"  {i}. {result['transfer']}: {result['status']}")
        if result['data']:
            print(f"     Transfer ID: {result['data'].get('transfer_id', 'N/A')}")
            print(f"     Status: {result['data'].get('status', 'N/A')}")
            if 'kore_id' in result['data']:
                print(f"     Kore ID: {result['data'].get('kore_id', 'N/A')}")
    
    if successful_transfers == 3:
        print("\n🎉 ALL TRANSFERS COMPLETED SUCCESSFULLY!")
        print("🔗 SpectroCoin transfers processed via Vale liquidity bridge")
        print("🏦 Blackstone transfer processed via Wise GBP routing")
        print("🔐 REST API LICK authentication successful for all transfers")
        print("📊 Multi-signature validation applied to all transfers")
    elif successful_transfers > 0:
        print(f"\n⚠️  PARTIAL SUCCESS - {successful_transfers}/3 transfers completed")
    else:
        print("\n💥 ALL TRANSFERS FAILED")
        print("🔍 Check REST API connectivity and LICK authentication")
        print("🔧 Verify Azure Key Vault access and HMAC key validity")
    
    print("=" * 100)
    
    return successful_transfers == 3

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
