#!/usr/bin/env python3

import hmac
import hashlib
import base64
import subprocess
import json
import uuid
import requests
import time
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient
from datetime import datetime

VAULT_NAME = "koreconfigsa"
SECRET_NAME = "KORE-LICK-HMAC-KEY"

KORENET_API_BASE = "https://api.korenet.cloud/api"
FABRIC_API_BASE = "https://fabric.korenet.cloud"

def fetch_lick_hmac_key():
    """Fetch LICK HMAC key from Azure Key Vault"""
    try:
        kv_url = f"https://{VAULT_NAME}.vault.azure.net"
        client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
        secret_value = client.get_secret(SECRET_NAME).value
        
        try:
            return base64.b64decode(secret_value)  # secret stored as base64
        except Exception:
            return secret_value.encode()  # secret stored as plain string
            
    except Exception as e:
        print(f"❌ Failed to fetch LICK HMAC key from Azure Key Vault: {e}")
        return None

def generate_signature(body: str, timestamp: str, encoding: str) -> str:
    """Generate LICK signature for API authentication"""
    key = fetch_lick_hmac_key()
    if not key:
        return None
        
    signing_string = body + timestamp
    sig_bytes = hmac.new(key, signing_string.encode(), hashlib.sha256).digest()
    
    if encoding == "base64":
        return base64.b64encode(sig_bytes).decode()
    return sig_bytes.hex()  # default hex

def execute_lick_api_call(endpoint_url: str, body_dict: dict, description: str):
    """Execute API call with LICK authentication"""
    print(f"\n🚀 EXECUTING {description}")
    print("-" * 60)
    
    body = json.dumps(body_dict, separators=(',', ':'))  # compact JSON
    ts = str(int(datetime.utcnow().timestamp()))  # current UNIX timestamp

    sentinel_trace = str(uuid.uuid4())
    krpt_route = "fabric-prod-route-01"
    idempotency_key = str(uuid.uuid4())
    audit_tags = "production-transfer"

    for encoding in ["hex", "base64"]:
        print(f"\n🔐 Trying {encoding.upper()} signature encoding...")
        
        sig = generate_signature(body, ts, encoding)
        if not sig:
            print(f"❌ Failed to generate {encoding} signature")
            continue

        headers = {
            "Content-Type": "application/json",
            "x-lick-ts": ts,
            "x-lick-sig": sig,
            "x-sentinel-trace": sentinel_trace,
            "x-krpt-route": krpt_route,
            "idempotency_key": idempotency_key,
            "audit_tags": audit_tags
        }

        try:
            print(f"📡 Calling {endpoint_url}")
            print(f"🔑 Signature ({encoding}): {sig[:20]}...")
            print(f"🆔 Trace ID: {sentinel_trace}")
            
            response = requests.post(
                endpoint_url,
                headers=headers,
                data=body,
                timeout=30
            )
            
            print(f"📡 Response Status: {response.status_code}")
            
            if response.status_code == 200:
                print(f"✅ {description} SUCCESSFUL!")
                try:
                    response_data = response.json()
                    print(f"📄 Response: {json.dumps(response_data, indent=2)}")
                    if 'transactionId' in response_data:
                        print(f"🆔 Transaction ID: {response_data['transactionId']}")
                    return True, response_data
                except:
                    print(f"📄 Response: {response.text}")
                    return True, response.text
            else:
                print(f"❌ {description} FAILED: {response.status_code}")
                print(f"📄 Response: {response.text}")
                if 'WWW-Authenticate' in response.headers:
                    print(f"🔐 WWW-Authenticate: {response.headers['WWW-Authenticate']}")
                
                if encoding == "hex":
                    continue
                else:
                    return False, response.text
                    
        except Exception as e:
            print(f"❌ {description} ERROR: {e}")
            if encoding == "hex":
                continue
            else:
                return False, str(e)
    
    return False, "All signature encodings failed"

def execute_5m_usdt_spectrocoin_transfer():
    """Execute 5M USDT transfer to SpectroCoin via Vale liquidity bridge"""
    
    payload = {
        "amount": 5000000,
        "currency": "USDT",
        "sourceType": "liquidity_bridge",
        "sourceId": "vale-liquidity-bridge",
        "destinationType": "external_exchange",
        "destinationId": "spectrocoin",
        "destinationAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "exchangeApiKey": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
        "clientId": "korenet",
        "clientSecret": "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92",
        "btcAddress": "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya",
        "reference": f"SPECTROCOIN-USDT-{int(time.time())}",
        "signers": ["bryan-maiden", "general-benjii"],
        "priority": "high",
        "compliance": {
            "amlCheck": True,
            "sanctionsCheck": True,
            "kycVerified": True
        }
    }
    
    endpoint = f"{KORENET_API_BASE}/transfer/crypto-transfer"
    return execute_lick_api_call(endpoint, payload, "5M USDT TRANSFER TO SPECTROCOIN")

def execute_5m_usd_spectrocoin_transfer():
    """Execute 5M USD transfer to SpectroCoin (converted to USDT) via Vale liquidity bridge"""
    
    payload = {
        "amount": 5000000,
        "currency": "USD",
        "targetCurrency": "USDT",
        "sourceType": "liquidity_bridge", 
        "sourceId": "vale-liquidity-bridge",
        "destinationType": "external_exchange",
        "destinationId": "spectrocoin",
        "destinationAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "exchangeApiKey": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
        "clientId": "korenet",
        "clientSecret": "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92",
        "btcAddress": "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya",
        "reference": f"SPECTROCOIN-USD-{int(time.time())}",
        "signers": ["bryan-maiden", "general-benjii"],
        "priority": "high",
        "compliance": {
            "amlCheck": True,
            "sanctionsCheck": True,
            "kycVerified": True
        }
    }
    
    endpoint = f"{KORENET_API_BASE}/transfer/crypto-transfer"
    return execute_lick_api_call(endpoint, payload, "5M USD TRANSFER TO SPECTROCOIN")

def execute_250k_gbp_blackstone_transfer():
    """Execute 250k GBP transfer to Blackstone UK Investigations via Wise"""
    
    payload = {
        "amount": 250000,
        "currency": "GBP",
        "sourceType": "liquidity_bridge",
        "sourceId": "vale-liquidity-bridge", 
        "destinationType": "wise_transfer",
        "destinationId": "blackstone-uk-investigations",
        "beneficiaryName": "Blackstone UK Investigations Limited",
        "beneficiaryIban": "GB13TRWI23080192461400",
        "beneficiarySwift": "TRWIGB2LXXX",
        "beneficiaryAccount": "92461400",
        "beneficiaryBankName": "Wise Payments Limited",
        "reference": f"BLACKSTONE-GBP-{int(time.time())}",
        "signers": ["bryan-maiden", "general-benjii"],
        "priority": "high",
        "compliance": {
            "amlCheck": True,
            "sanctionsCheck": True,
            "kycVerified": True
        }
    }
    
    endpoints = [
        f"{KORENET_API_BASE}/transfer/wise-transfer",
        f"{KORENET_API_BASE}/transfer/bank-transfer",
        f"{FABRIC_API_BASE}/wise/transfer"
    ]
    
    for endpoint in endpoints:
        print(f"\n🔄 Trying endpoint: {endpoint}")
        success, response = execute_lick_api_call(endpoint, payload, "250K GBP TRANSFER TO BLACKSTONE")
        if success:
            return success, response
    
    return False, "All Wise transfer endpoints failed"

def main():
    """Execute all transfers with LICK authentication"""
    print("🎯 EXECUTING ALL TRANSFERS WITH LICK AUTHENTICATION")
    print("=" * 80)
    print(f"⏰ Started at: {datetime.utcnow().isoformat()}Z")
    print()
    
    print("🔐 Testing Azure Key Vault LICK HMAC key retrieval...")
    lick_hmac_key = fetch_lick_hmac_key()
    if not lick_hmac_key:
        print("❌ Failed to retrieve LICK HMAC key from Azure Key Vault")
        print("💥 Cannot proceed without LICK authentication key")
        return False
    
    print(f"✅ Successfully retrieved LICK HMAC key ({len(lick_hmac_key)} bytes)")
    print()
    
    results = {}
    
    success, response = execute_5m_usdt_spectrocoin_transfer()
    results["5M USDT"] = "✅ SUCCESS" if success else "❌ FAILED"
    
    success, response = execute_5m_usd_spectrocoin_transfer()
    results["5M USD"] = "✅ SUCCESS" if success else "❌ FAILED"
    
    success, response = execute_250k_gbp_blackstone_transfer()
    results["250K GBP"] = "✅ SUCCESS" if success else "❌ FAILED"
    
    print("\n" + "=" * 80)
    print("🎉 FINAL TRANSFER EXECUTION SUMMARY")
    print("=" * 80)
    for transfer, status in results.items():
        print(f"   {transfer}: {status}")
    
    all_successful = all("SUCCESS" in status for status in results.values())
    
    if all_successful:
        print("\n🎉 ALL TRANSFERS COMPLETED SUCCESSFULLY!")
        print("✅ SpectroCoin transfers executed via Vale liquidity bridge")
        print("✅ Blackstone transfer executed via Wise payments")
        print("✅ All transactions authenticated with LICK signatures")
    else:
        print("\n💥 SOME TRANSFERS FAILED!")
        print("❌ Check authentication or endpoint issues")
    
    print(f"\n⏰ Completed at: {datetime.utcnow().isoformat()}Z")
    
    return all_successful

if __name__ == "__main__":
    success = main()
    if success:
        print(f"\n🎉 TRANSFER EXECUTION SUCCESSFUL!")
    else:
        print(f"\n💥 TRANSFER EXECUTION FAILED - CHECK LOGS ABOVE")
